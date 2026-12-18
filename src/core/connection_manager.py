# -*- coding: utf-8 -*-
"""统一连接管理器 — 管理所有仪器的连接生命周期、健康检查、自动重连

解决核心问题:
  1. 重连仅 3 次后放弃 → 无限重连 + 指数退避 (5s→15s→30s→60s→120s→300s)
  2. 测试期间断连无自动恢复 → 健康检查线程每 30s 探活, DEGRADED 自动触发重连
  3. USB 句柄泄漏导致重新连接失败 → connect_one 先释放旧句柄再连接
  4. 测试线程与 API 端点竞态 → 全局 RLock 保护状态读写

线程安全: 所有状态读写通过 self._lock (RLock) 保护。
"""
import inspect
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.instruments.base.instrument_base import DeviceState
from src.instruments.client import create_instrument_client, device_contract_for
from src.instruments.comm_adapter.serial_ports import SERIAL_DISCOVERY_LOCK, serial_port_key
from src.core.testing.device_sessions import DeviceSession

try:
    from src.utils.logger import log as _log
except Exception:
    def _log(msg):
        pass


class ConnectionManager:
    """统一连接管理器

    生命周期:
        register() → connect_all() → [健康检查线程运行] → disconnect_all()

    状态流转:
        DISCONNECTED → CONNECTING → CONNECTED → DEGRADED → RECONNECTING → CONNECTED
                                                       ↑_______↓ (无限循环)
    """

    def __init__(self, engine=None):
        self._engine = engine  # TestEngine 引用（用于访问仪器实例）
        self._devices = {}  # name -> {'dev', 'state', 'thread', 'last_error', 'retry_count', 'meas_fail_count', 'manual_disconnect', 'config'}
        self._lock = threading.RLock()
        self._health_check_interval = 30  # 秒
        self._health_thread = None
        self._running = False
        self._on_state_change = None  # 状态变更回调 (name, state) -> None
        self._paused_health_checks = set()  # 暂停健康检查的设备名 (PD测试期间避免干扰)
        # 正在执行 connect_all: 健康检查本轮跳过, 不与连接抢全局 USB 锁。
        # 用标志而不是 _stop_health_check(): 后者存在竞态 —— 线程若尚在 sleep(30),
        # is_alive() 仍为 True, _start_health_check() 会直接 return 而不重置 _running,
        # 线程醒来后会 break 退出 -> 健康检查永久停止。
        self._connecting = False
        # 修复166续45 (#16): 长睡可中断 (main.py:798-806 Event.wait 同款模式)。
        # _reconnect_wake: disconnect_one/stop 唤醒退避中的重连线程, 使其立即复查
        # manual_disconnect/暂停状态并退出 — 原 time.sleep(最长300s) 不可中断,
        # 睡醒后无条件 connect_one 会与新建重连线程同设备并发抢连接。
        self._reconnect_wake = threading.Event()
        # _hc_wake: _stop_health_check 唤醒 30s 周期睡, join 真正等得到退出
        self._hc_wake = threading.Event()

    # ----------------------------------------------------------------
    #  注册
    # ----------------------------------------------------------------

    def register(self, name, device):
        """注册仪器

        Args:
            name: 仪器名称 (如 'IT7324', 'IT8514B+', 'Chroma66205')
            device: 仪器实例 (需有 connect/disconnect 方法)
        """
        with self._lock:
            self._devices[name] = {
                'dev': device,
                'state': DeviceState.DISCONNECTED,
                'thread': None,
                'last_error': None,
                'retry_count': 0,         # 重连退避索引 (仅 _reconnect_loop 使用)
                'meas_fail_count': 0,     # 测量连续失败计数 (仅 track_meas_result 使用)
                # Registration does not select a device. Only an explicit
                # connect_one/connect_all request enables its automatic recovery.
                'manual_disconnect': True,
                'config': {},  # 仪器参数缓存（AC电压/负载电流等，用于重连后恢复）
                'session': DeviceSession(),
            }

    # ----------------------------------------------------------------
    #  连接 / 断开
    # ----------------------------------------------------------------

    def connect_all(self, *, exclude=()):
        """连接所有已注册仪器（并行），返回 [(name, ok, info), ...]

        使用线程池并行连接所有仪器，大幅缩短"全部连接"响应时间。
        exclude 中的仪器不参与本次连接，保留其连接状态与自动恢复选择。
        连接完成后自动启动健康检查线程。
        """
        results = []
        excluded = frozenset(exclude)
        names = [name for name in self._device_names() if name not in excluded]
        if not names:
            self._start_health_check()
            return results
        # Explicit connection only: prepare circular third-party imports on this
        # thread before any of the per-device workers can enter them cold.
        try:
            from src.instruments.comm_adapter.usb_backend import prepare_usb_runtime
            prepare_usb_runtime()
        except Exception as exc:
            _log('CM: USB runtime initialization failed: %s' % exc)
        # A missing USB dependency must not suppress independent serial/TCP devices.
        try:
            import importlib
            importlib.import_module('serial.tools.list_ports')
        except Exception as exc:
            _log('CM: serial runtime initialization failed: %s' % exc)
        self._connecting = True
        try:
            with ThreadPoolExecutor(max_workers=len(names), thread_name_prefix='conn') as executor:
                future_to_name = {executor.submit(self.connect_one, name): name for name in names}
                for future in as_completed(future_to_name):
                    name = future_to_name[future]
                    try:
                        ok, info = future.result()
                        results.append((name, ok, info))
                    except Exception as e:
                        results.append((name, False, str(e)))
        finally:
            self._connecting = False
        # 按 names 原始顺序排序结果
        name_order = {name: i for i, name in enumerate(names)}
        results.sort(key=lambda x: name_order.get(x[0], 999))
        # 启动健康检查线程
        self._start_health_check()
        return results

    def connect_one(self, name, force=False, automatic=False, cancel_event=None):
        """Serialize one device while leaving other devices independently connectable."""
        with self._lock:
            info = self._devices.get(name)
            if info is None:
                return False, '%s not registered' % name
            session = info['session']
            if not automatic:
                session.invalidate()
                info['manual_disconnect'] = False
            generation = session.generation
        with session.operation_lock:
            with self._lock:
                if not session.current(generation):
                    return False, 'Connection request was superseded'
                if automatic and info['manual_disconnect']:
                    return False, 'Device was manually disconnected'
            attempt = {'opened': False}
            serial_names = ('IT8514B+', 'KM003C', 'SHX', 'IT8512BG+_2',
                            'IT8512BG+_3', 'IT8512BG+_4', 'KM003C_2', 'KM003C_3', 'KM003C_4')
            if name in serial_names:
                with SERIAL_DISCOVERY_LOCK:
                    bindings = getattr(self._engine, 'serial_port_bindings', {})
                    port = getattr(info['dev'], 'port', None) or bindings.get(name)
                    if name not in ('IT8514B+', 'KM003C', 'SHX') and not port:
                        with self._lock:
                            info['manual_disconnect'] = True
                        return False, 'Serial binding required'
                    with self._lock:
                        others = [(other_name, other['dev']) for other_name, other in self._devices.items()
                                  if other_name != name and other_name in serial_names]
                    bound = [(other_name, getattr(dev, 'port', None) or bindings.get(other_name))
                             for other_name, dev in others]
                    if port and any(p and serial_port_key(port) == serial_port_key(p) for _, p in bound):
                        with self._lock:
                            info['manual_disconnect'] = True
                        return False, 'Serial port is already bound to another instrument'
                    if not port and any(p and (other_name.startswith('IT8512BG+_') or other_name.startswith('KM003C_'))
                                        for other_name, p in bound):
                        with self._lock:
                            info['manual_disconnect'] = True
                        return False, 'Automatic serial discovery disabled while other serial bindings exist'
                    result = self._connect_one_locked(name, force=force, generation=generation,
                                                      attempt=attempt, serial_port=port)
            else:
                result = self._connect_one_locked(name, force=force, generation=generation,
                                                  attempt=attempt)
            with self._lock:
                cancelled = not session.current(generation) or info['manual_disconnect']
                stopped_open = (cancel_event is not None and cancel_event.is_set()
                                and attempt['opened'])
                if stopped_open:
                    # Preserve an already healthy session, but never retain a
                    # newly opened transport after its owning test was stopped.
                    session.invalidate()
                    info['manual_disconnect'] = True
                    cancelled = True
            if cancelled:
                try:
                    info['dev'].disconnect()
                finally:
                    self._force_release_handles(info['dev'], name)
                with self._lock:
                    info['state'] = DeviceState.DISCONNECTED
                self._notify_state_change(name, DeviceState.DISCONNECTED)
                return False, ('Connection was cancelled by test stop' if stopped_open
                               else 'Connection was cancelled by disconnect')
            return result

    def _connect_one_locked(self, name, force=False, generation=None, attempt=None, serial_port=None):
        """连接单台仪器

        先释放旧句柄 (防止 USB/串口泄漏)，再执行连接。
        成功后自动恢复缓存的仪器参数 (AC电压/负载电流等)。

        force=True 跳过"已连接且在线"短路, 强制走完整 close+open。
        (实机: KM003C USB 重插后 Windows 句柄失效, WriteFile 报
         ERROR_BAD_COMMAND(22), 但 _connected 标志仍 True 且设备在总线上,
         _probe_alive 判"在线"使短路把自动重连变成 no-op, 死句柄永不自愈。
         调用方已用真实 IO 探活判定失效时, 必须 force 重开。)

        线程安全: 锁粒度仅保护 _devices 字典的读写,
        仪器连接本身 (dev.connect) 不加锁, 允许并行连接不同仪器。

        Returns:
            (ok: bool, info: str)
        """
        # 阶段1: 获取设备引用并设置 CONNECTING 状态 (锁内, 快速)
        with self._lock:
            dev_info = self._devices.get(name)
            if not dev_info:
                return False, f'{name} not registered'
            dev = dev_info['dev']
            dev_info['state'] = DeviceState.CONNECTING
            self._notify_state_change(name, DeviceState.CONNECTING)

        # 阶段1.5: 已连接短路 — 设备已连接且真实在线时跳过强制重连
        # (实测: 已连接时点"全部连接"仍走 dispose+reset 全流程需 3~4s;
        #  短路后毫秒级返回。连接语义不变: 探活失败仍走完整重连兜底)
        # 真实性判据 _probe_alive: 有 query 设备实时 *IDN? (短超时);
        # 串口驱动优先使用只读会话探活，不能以重新枚举后的设备存在性证明旧句柄有效。
        # force=True 跳过本短路: 调用方已用真实 IO 证实句柄失效
        # (如 KM003C 重插后 WriteFile 报 ERROR_BAD_COMMAND), 标志/总线判据均不可信。
        if (not force and getattr(dev, '_connected', False)
                and self._probe_alive(name, dev)):
            with self._lock:
                if not dev_info['session'].current(generation):
                    return False, 'Connection request was superseded'
                dev_info['state'] = DeviceState.CONNECTED
                dev_info['meas_fail_count'] = 0
            self._notify_state_change(name, DeviceState.CONNECTED)
            _log("CM.connect_one: %s 已连接且在线, 跳过重连" % name)
            return True, 'already connected'

        # 阶段2: 释放旧句柄 + 仪器连接 (锁外, 耗时操作)
        # Windows 主链路已 WinUSB 直调 (无全局锁, 跨设备可并行连接);
        # 非 Windows libusb 回退路径仍由驱动自锁串行。
        if getattr(dev, '_connected', False):
            try:
                _log("CM.connect_one: 释放 %s 旧句柄" % name)
                dev.disconnect()
            except Exception as e:
                _log("CM.connect_one: 释放 %s 旧句柄异常: %s" % (name, e))
        # 完整释放旧句柄后由驱动重新 claim；不在连接管理层复位 USB 设备。
        self._force_release_handles(dev, name)
        try:
            # Some drivers clear their target when closing the old handle.
            # Reopen the same port checked above, without rediscovering a peer.
            if serial_port:
                dev.port = serial_port
            if attempt is not None:
                attempt['opened'] = True
            if device_contract_for(dev) is not None:
                result = create_instrument_client(dev).connect()
                ok, info = result.ok, result.message
            else:
                ok, info = dev.connect()
                if type(ok) is not bool:
                    ok, info = False, 'Invalid connect response'
        except Exception as e:
            ok, info = False, str(e)

        # 阶段3: 更新连接结果状态 (锁内, 快速)
        with self._lock:
            dev_info = self._devices.get(name)
            if dev_info is None:
                return ok, info
            if not dev_info['session'].current(generation):
                return False, 'Connection request was superseded'
            if ok:
                dev_info['state'] = DeviceState.CONNECTED
                dev_info['retry_count'] = 0
                dev_info['meas_fail_count'] = 0
                dev_info['last_error'] = None
            else:
                dev_info['state'] = DeviceState.DISCONNECTED
                dev_info['last_error'] = info
            self._notify_state_change(name, dev_info['state'])

        # 恢复仪器参数 (_restore_config 锁内仅取快照, set_* IO 在锁外)
        if ok:
            if self._restore_config(name) is False:
                try:
                    dev.disconnect()
                finally:
                    self._force_release_handles(dev, name)
                with self._lock:
                    dev_info['state'] = DeviceState.DISCONNECTED
                self._notify_state_change(name, DeviceState.DISCONNECTED)
                return False, 'Cached parameter restoration failed'

        return ok, info

    def _probe_alive(self, name, dev, timeout_ms=600):
        """短路探活: 验证设备当前时刻真实在线, 返回 True 才允许"已连接短路"

        判据 (与 _health_check_loop 探活语义对齐):
          - 有 query 方法 (USBTMC/TCP 设备): 实时发 *IDN? (短超时),
            非空且无 ERROR 即视为在线
          - 显式 probe_connection: 驱动提供有界、无输出副作用的会话检查
          - 其他无 query 设备: 连接标志及可用的 USB 总线存在性兼容检查
        任何异常 → False (宁走完整重连, 不静默短路)
        """
        try:
            if inspect.getattr_static(dev, 'probe_connection', None) is not None:
                probe = getattr(dev, 'probe_connection')
                return callable(probe) and probe(timeout=timeout_ms / 1000.0) is True
            if hasattr(dev, 'query'):
                resp = self._hc_idn_query(dev, timeout_ms=timeout_ms)
                text = str(resp).strip().upper() if resp is not None else ''
                return bool(text) and not any(marker in text for marker in ('ERROR', 'TIMEOUT'))
            if not getattr(dev, '_connected', False):
                return False
            vid, pid = self._get_usb_vid_pid(dev)
            if not (vid and pid):
                return True  # 非 USB 设备 (物理串口): 与健康检查判据一致
            if sys.platform == 'win32':
                # WinUSB: SetupAPI 存在性检查 (无锁, 跨设备并发安全)
                from src.instruments.comm_adapter.winusb_transport import usb_device_exists
                return usb_device_exists(vid, pid)
            from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, prepare_usb_runtime
            prepare_usb_runtime()
            import usb.core
            with USB_XFER_LOCK:
                return usb.core.find(idVendor=vid, idProduct=pid) is not None
        except Exception as e:
            _log("CM._probe_alive: %s 探活异常, 走完整重连: %s" % (name, e))
            return False

    def _check_session_health(self, name, dev):
        """Probe a selected idle session; discard results superseded during I/O."""
        with self._lock:
            info = self._devices.get(name)
            if (not self._running or info is None or info['dev'] is not dev
                    or info['state'] != DeviceState.CONNECTED
                    or info['manual_disconnect'] or name in self._paused_health_checks):
                return
            session, generation = info['session'], info['session'].generation
        # Never queue health I/O behind a connect/disconnect or task-owned session.
        if not session.operation_lock.acquire(blocking=False):
            return
        try:
            def current():
                return (self._running and self._devices.get(name) is info
                        and session.current(generation) and not info['manual_disconnect']
                        and info['state'] == DeviceState.CONNECTED
                        and name not in self._paused_health_checks)

            with self._lock:
                if not current():
                    return
            try:
                alive = dev.probe_connection(timeout=0.6)
            except Exception as error:
                _log('CM: %s session probe failed: %s' % (name, error))
                alive = False
            with self._lock:
                # Lock contention is inconclusive; it must not disconnect a
                # healthy instrument that is serving a measurement reader.
                if current() and alive is not True and alive is not None:
                    self._mark_degraded(name, 'health check: session probe failed')
        finally:
            session.operation_lock.release()

    def disconnect_all(self):
        """断开所有仪器并停止健康检查"""
        self._stop_health_check()
        outcomes = [self.disconnect_one(name) for name in self._device_names()]
        return all(outcomes)

    def disconnect_one(self, name):
        """断开单台仪器

        若设备已标记为断开 (_connected/connected 为 False),
        跳过 dev.disconnect() 调用, 仅做句柄释放和状态清理。
        避免与 test_engine.disconnect_all 的手动断开重复调用。
        """
        with self._lock:
            dev_info = self._devices.get(name)
            if not dev_info:
                return False
            dev = dev_info['dev']
            session = dev_info['session']
            session.invalidate()
            generation = session.generation
            # 先保存重连线程引用 (锁内读取, 锁外 join; 避免在锁内阻塞等待线程退出)
            thread = dev_info.get('thread')
            dev_info['state'] = DeviceState.DISCONNECTED
            dev_info['thread'] = None
            # 标记用户主动断开: 健康检查/自动重连不得自动拉回 (P0-A 修复区分语义)
            dev_info['manual_disconnect'] = True
        # 修复93: 阻塞 IO (dev.disconnect/句柄释放, 串口 close 可挂起数秒) 移出锁 —
        # 原实现在持锁期间执行, 健康检查线程/get_state 等全部被阻塞, 且该锁并不
        # 保护设备本身 (重连线程的 connect_one 在锁外), 句柄竞态依然存在;
        # 锁内仅做状态快照, 设备级互斥交由驱动自锁
        ok = True
        with session.operation_lock:
            with self._lock:
                if not session.current(generation):
                    return False
            if (getattr(dev, '_connected', False) or getattr(dev, 'connected', False)
                    or (name == 'SmartPlug' and getattr(dev, '_client', None) is not None)):
                try:
                    if device_contract_for(dev) is not None:
                        ok = create_instrument_client(dev).disconnect().ok
                    else:
                        ok = dev.disconnect() is not False
                except Exception:
                    ok = False
            self._force_release_handles(dev, name)
            self._notify_state_change(name, DeviceState.DISCONNECTED)
        # 修复166续45 (#16): 唤醒退避中的重连线程 — 醒来发现 manual_disconnect=True
        # 立即退出 (原实现最长 300s 不可中断, join(1) 等不到, 睡醒还会无条件重连)
        self._reconnect_wake.set()
        if thread and thread is not threading.current_thread() and thread.is_alive():
            thread.join(timeout=5)
            ok &= not thread.is_alive()
        return bool(ok)

    # ----------------------------------------------------------------
    #  强制句柄释放 (防止 USB/串口/TCP 泄漏)
    # ----------------------------------------------------------------

    @staticmethod
    def _get_handle(dev, attr):
        """从 dev 或其 transport 获取句柄"""
        handle = getattr(dev, attr, None)
        if handle is None:
            transport = getattr(dev, 'transport', None)
            if transport is not None:
                handle = getattr(transport, attr, None)
        return handle

    @staticmethod
    def _null_handle(dev, attr):
        """将 dev 及其 transport 上的属性置空"""
        for obj in (dev, getattr(dev, 'transport', None)):
            if obj is not None and hasattr(obj, attr):
                try:
                    setattr(obj, attr, None)
                except Exception:
                    pass

    def _force_release_handles(self, dev, name=''):
        """强制释放底层传输句柄 (USB/串口/TCP)，防止泄漏。
        支持 standalone 驱动和 transport 模式。

        USB 仅释放句柄和本实例的接口 claim，不复位或重新枚举设备。
        """
        # --- USBTMC 设备 ---
        # Windows: 驱动已用 WinUSB 直调 (winusb_transport), dispose 即完全释放句柄,
        # 无需全局 USB 锁 (WinUSB 句柄级并发安全, 根治 libusb 堆损坏 0xc0000374);
        # reopen 语义已实机验证: dispose+connect 即可重连, 无需端口复位 (2026-08)。
        # 非 Windows: 精确释放 driver 的接口 lease，裸 PyUSB 仅 dispose。
        usb_dev = self._get_handle(dev, 'dev')
        if usb_dev is not None:
            cleanup_usb = getattr(dev, '_cleanup_usb', None)
            if callable(cleanup_usb):
                try:
                    cleanup_usb()
                    _log("CM: %s 强制释放 USB 句柄 (driver cleanup)" % name)
                except Exception:
                    pass
            elif callable(getattr(usb_dev, 'dispose', None)):
                try:
                    usb_dev.dispose()
                    _log("CM: %s 强制释放 USB 句柄 (transport)" % name)
                except Exception:
                    pass
            else:
                from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, prepare_usb_runtime
                with USB_XFER_LOCK:
                    try:
                        prepare_usb_runtime()
                        import usb.util
                        usb.util.dispose_resources(usb_dev)
                        _log("CM: %s 强制释放 USB 句柄 (libusb)" % name)
                    except Exception:
                        pass
            self._null_handle(dev, 'dev')

        # --- 串口设备 ---
        ser = self._get_handle(dev, 'ser')
        if ser is not None:
            # 修复166: 驱动已提供 _safe_close (如 SH-X 的 FTDI 后台 close) 时
            # 不再重复同步 close — disconnect_one/connect_one 已调 dev.disconnect()
            # 启动后台 close, 再同步 close 同一句柄会与后台线程竞争,
            # 致 FTDI 句柄计数混乱滞留 (打开同端口永久 PermissionError 自锁)。
            safe_close = getattr(dev, '_safe_close', None)
            if callable(safe_close):
                # 持驱动锁调用: 本方法在 CM 锁外执行, 须与驱动的
                # connect/read 操作互斥, 防"关闭中的句柄被并发使用"
                dev_lock = getattr(dev, 'lock', None)
                try:
                    if dev_lock is not None:
                        with dev_lock:
                            safe_close()
                    else:
                        safe_close()
                    _log("CM: %s 强制释放串口句柄 (safe_close)" % name)
                except Exception:
                    pass
            else:
                try:
                    ser.close()
                    _log("CM: %s 强制释放串口句柄" % name)
                except Exception:
                    pass
            self._null_handle(dev, 'ser')

        # --- PDDecoy 嵌套串口 (_drv.ser) ---
        # PDDecoy 的串口句柄在 _drv.ser 而非 dev.ser, 需单独释放
        drv = getattr(dev, '_drv', None)
        if drv is not None:
            nested_ser = getattr(drv, 'ser', None)
            if nested_ser is not None:
                try:
                    nested_ser.close()
                    _log("CM: %s 强制释放嵌套串口句柄 (_drv.ser)" % name)
                except Exception:
                    pass
                try:
                    setattr(drv, 'ser', None)
                except Exception:
                    pass

        # --- TCP 设备 ---
        sock = self._get_handle(dev, 'sock')
        if sock is not None:
            try:
                sock.close()
                _log("CM: %s 强制释放 TCP 句柄" % name)
            except Exception:
                pass
            self._null_handle(dev, 'sock')

    # ----------------------------------------------------------------
    #  状态查询
    # ----------------------------------------------------------------

    def get_device(self, name):
        """获取仪器实例"""
        with self._lock:
            info = self._devices.get(name)
            return info['dev'] if info else None

    def get_state(self, name):
        """获取仪器状态 (DeviceState)"""
        with self._lock:
            info = self._devices.get(name)
            return info['state'] if info else DeviceState.DISCONNECTED

    def _snapshot(self, name):
        """#19: 单次 with self._lock 内原子取 (state, dev) 快照。

        消除健康检查循环原 get_state/get_device 两次独立取锁之间的 TOCTOU
        (两次取锁之间另一线程可能变更状态甚至替换 dev → 探活所用 dev 与
        判定分支的 state 错配)。
        条目缺失语义与 get_state+get_device 拼接完全等价:
        get_state 缺失返回 DISCONNECTED, get_device 缺失返回 None
        → (DeviceState.DISCONNECTED, None)。
        """
        with self._lock:
            info = self._devices.get(name)
            if not info:
                return DeviceState.DISCONNECTED, None
            return info['state'], info['dev']

    def get_all_states(self):
        """获取所有仪器状态 {name: 'CONNECTED', ...}"""
        with self._lock:
            return {name: info['state'].name for name, info in self._devices.items()}

    def is_connected(self, name):
        """检查仪器是否已连接"""
        return self.get_state(name) == DeviceState.CONNECTED

    def get_last_error(self, name):
        """获取仪器最近错误信息"""
        with self._lock:
            info = self._devices.get(name)
            return info['last_error'] if info else None

    # ----------------------------------------------------------------
    #  参数缓存 (重连后恢复)
    # ----------------------------------------------------------------

    def save_config(self, name, **kwargs):
        """缓存仪器参数（用于重连后恢复）

        示例:
            cm.save_config('IT7324', v=110, f=60, output=True)
            cm.save_config('IT8514B+', current=5.0, output=True)
        """
        with self._lock:
            info = self._devices.get(name)
            if info:
                info['config'].update(kwargs)

    def get_config(self, name):
        """获取缓存的仪器参数"""
        with self._lock:
            info = self._devices.get(name)
            return dict(info['config']) if info else {}

    def _restore_config(self, name):
        """重连后恢复仪器参数

        根据仪器名称匹配恢复逻辑:
            - IT7324 / Chroma61602: 恢复 AC 电压/频率/输出
            - IT8514B+: 恢复负载电流/输出

        #18: 锁内仅取 (dev, config 副本) 快照, 白名单匹配与 set_* 秒级
        USB/串口 IO 全部移到锁外执行 — 原实现在全局锁内直接写设备,
        get_state/健康检查等所有锁读者被整段阻塞。
        (save_config 生产零调用者, 属潜伏缺陷预防修, 一旦出现调用者即生效)
        """
        with self._lock:
            info = self._devices.get(name)
            if not info or not info['config']:
                return
            dev = info['dev']
            cfg = dict(info['config'])  # 副本: 锁外读取, 防与 save_config 并发 update
            session, generation = info['session'], info['session'].generation
        def command(method, *args):
            with self._lock:
                if info['manual_disconnect'] or not session.current(generation):
                    raise RuntimeError('Restore was cancelled by disconnect')
            if device_contract_for(dev) is not None:
                result = create_instrument_client(dev).command(method, *args)
                if not result.ok:
                    raise RuntimeError(result.message)
            else:
                result = getattr(dev, method)(*args)
                if result is False or (isinstance(result, tuple) and result and result[0] is False):
                    raise RuntimeError('Parameter write was refused')
        try:
            if name in ('IT7324', 'Chroma61602') and 'v' in cfg:
                command('set_vf', cfg['v'], cfg.get('f', 60))
                command('set_output', False)
            elif name == 'IT8514B+' and 'current' in cfg:
                command('set_current', cfg['current'])
                command('set_output', False)
            _log("CM._restore_config: %s 参数已恢复" % name)
            return True
        except Exception as e:
            _log("CM._restore_config: %s 恢复参数异常: %s" % (name, e))
            return False

    # ----------------------------------------------------------------
    #  健康检查 (后台守护线程, 每 30s)
    # ----------------------------------------------------------------

    # #17: 探活重试退避序列 (秒) — 4 次尝试, 第 1/2/3 次失败后分别睡
    _HC_RETRY_BACKOFFS = (0.5, 1, 2)

    def _start_health_check(self):
        """启动健康检查线程"""
        if self._health_thread and self._health_thread.is_alive():
            # 修复93: 线程存活但 _running 已被 _stop_health_check 置 False
            # (stop 后 join 超时, 线程仍在 30s 睡眠中) — 必须重新置位, 否则线程
            # 睡醒后 `while self._running` 退出且无人重启, 断连自动重连/DEGRADED
            # 探测静默失效 (disconnect_all→connect_all 路径必踩)
            if not self._running:
                self._running = True
            return
        self._running = True
        self._health_thread = threading.Thread(target=self._health_check_loop, daemon=True)
        self._health_thread.start()

    def _stop_health_check(self):
        """停止健康检查 (join 等待线程退出)

        线程每轮在 sleep(30s) 中无法被中断, join 使用有限超时 (1s):
        超时后保留引用不置 None, 线程醒来发现 _running=False 会自行退出;
        此期间 _start_health_check 由 is_alive 存活检测兜底, 不会启动双线程。
        """
        self._running = False
        self._hc_wake.set()  # 修复166续45: 唤醒 30s 周期睡, join 真正等得到退出
        thread = self._health_thread
        if thread and thread.is_alive():
            thread.join(timeout=3)
            if thread.is_alive():
                return  # 极端情况仍在睡: 保留引用, 由 start 的存活检测兜底
        self._health_thread = None

    def _hc_idn_query(self, dev, timeout_ms=600):
        """#17: 健康探活 *IDN? 查询 — 仅对毫秒口径 timeout 的驱动传短超时 600ms。

        各驱动 query 签名 timeout 口径核实 (2026-08):
          - it7324.py:114 / chroma66205.py:105 / sdm3065x.py:177 /
            usbtmc_transport.py:162: 默认 3000 → 毫秒 (pyusb/WinUSB read 口径)
          - chroma61602.py: 默认 2000 → 毫秒 (deadline 轮询)
          - siglent_sds.py:301 / tcp_transport.py:185: 默认 None → 秒 (内部决定)
        启发式判据: 签名 timeout 默认值为数值且 >= 1000 才认定毫秒口径、
        传 timeout=600; 秒口径/None/无该参数/签名不可读时不传, 沿用驱动
        默认 — 对秒口径驱动盲传 600 会被当成 600 秒, 比不传更糟。
        TypeError 兜底: inspect 误判而驱动实际不收 timeout 关键字时,
        降级为默认参数调用, 探活本身绝不裸抛。
        """
        kwargs = {}
        try:
            param = inspect.signature(dev.query).parameters.get('timeout')
            default = param.default if param is not None else inspect.Parameter.empty
            if isinstance(default, (int, float)) and not isinstance(default, bool) and default >= 1000:
                kwargs['timeout'] = timeout_ms
        except Exception:
            kwargs = {}
        if kwargs:
            try:
                return dev.query('*IDN?', **kwargs)
            except TypeError as e:
                _log("CM._hc_idn_query: %s 未接受 timeout 短超时参数, 回退驱动默认: %s"
                     % (type(dev).__name__, e))
        return dev.query('*IDN?')

    def _health_check_loop(self):
        """健康检查循环（每 30s 探活一次）

        对每台 CONNECTED 的仪器:
            - 有 query 方法: 发 *IDN? 探活
            - 无 query 方法: 检查 _connected 标志
        探活失败 → 标记 DEGRADED → 自动触发重连
        对 DEGRADED 的仪器: 自动触发重连
        """
        while self._running:
            # 修复166续45: 可中断周期睡 (stop 时 _hc_wake.set 立即退出)
            self._hc_wake.wait(self._health_check_interval)
            self._hc_wake.clear()
            if not self._running:
                break
            # connect_all 进行中: 跳过本轮, 避免与连接抢全局 USB 锁把连接拖慢
            if self._connecting:
                continue
            # 快照暂停列表 (必须在 USB 审计之前, 避免暂停的设备被误判为 DEGRADED)
            with self._lock:
                paused = set(self._paused_health_checks)
            # USB 设备审计 (检测设备消失/重新枚举, 跳过已暂停的设备)
            self._usb_device_audit(paused)
            for name in self._device_names():
                if name in paused:
                    continue  # 跳过暂停的设备 (如PD测试期间的KM003C) — 必须在重试段之前早退 (高风险区4)
                # #19: 单次取锁原子快照 (state, dev), 替代原 get_state/get_device
                # 两次独立取锁 (两次之间 dev 可能被替换/状态可能被改 → TOCTOU)
                state, dev = self._snapshot(name)
                if state == DeviceState.CONNECTED:
                    if dev is None:
                        continue
                    # 健康检查: 优先用 *IDN? 探活, 无 query 方法则检查 _connected 标志
                    if inspect.getattr_static(dev, 'probe_connection', None) is not None:
                        self._check_session_health(name, dev)
                    elif hasattr(dev, 'query'):
                        try:
                            # #17: 4 次尝试, 失败间隔退避 [0.5, 1, 2]s, 且毫秒口径
                            # query 传短超时 600ms (驱动默认 3000ms, 固件忙 NAK 时
                            # 单次不应等满): MJPEG流/测量线程高占用全局USB锁时,
                            # 仪器固件忙(如SCDP收尾)对新命令NAK可持续数秒,
                            # 原"2次尝试+固定0.5s"窗口过窄致频繁断联-重连 (实机踩坑)。
                            # 最坏预算 4×0.6s查询 + 3.5s退避 ≈ 6s/台, 仍远低于 30s 周期。
                            # timeout 口径判定与不传兜底见 _hc_idn_query。
                            _hc_ok = False
                            for _hc_try in range(4):
                                resp = self._hc_idn_query(dev)
                                text = str(resp).strip().upper() if resp is not None else ''
                                if text and not any(marker in text for marker in ('ERROR', 'TIMEOUT')):
                                    _hc_ok = True
                                    break
                                if _hc_try < 3:
                                    time.sleep(self._HC_RETRY_BACKOFFS[_hc_try])
                            if not _hc_ok:
                                self._mark_degraded(name, 'health check: *IDN? 失败(含 4 次退避重试)')
                        except Exception as e:
                            self._mark_degraded(name, 'health check: %s' % e)
                    else:
                        # 兼容没有显式会话探活接口的设备。
                        if not getattr(dev, '_connected', False):
                            self._mark_degraded(name, 'health check: _connected=False')
                elif state == DeviceState.DEGRADED:
                    # 自动触发重连
                    self._start_reconnect(name)
                elif state == DeviceState.DISCONNECTED:
                    # 重连失败留下的状态 (P0-A): 自动触发重连, 否则设备永久失联;
                    # 用户手动断开(manual_disconnect)不自动拉回
                    with self._lock:
                        _info = self._devices.get(name)
                        _manual = bool(_info and _info.get('manual_disconnect'))
                    if not _manual:
                        self._start_reconnect(name)

    def _usb_device_audit(self, paused=None):
        """定期审计 USB 设备列表，检测设备消失/重新枚举。

        对已注册的 USBTMC 设备，检查其 USB VID/PID 是否仍在总线上。
        如果设备从 USB 总线消失且状态为 CONNECTED，标记为 DEGRADED。
        
        Args:
            paused: set, 已暂停健康检查的设备名称集合 (如PD测试期间的KM003C)
        """
        if paused is None:
            paused = set()
        try:
            if sys.platform == 'win32':
                # WinUSB: SetupAPI 全枚举 (无锁, 跨设备并发安全)
                from src.instruments.comm_adapter.winusb_transport import find_all_usb_devices
                devices = find_all_usb_devices()  # [(vid, pid), ...]
            else:
                from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, prepare_usb_runtime
                prepare_usb_runtime()
                import usb.core
                with USB_XFER_LOCK:
                    devices = [(d.idVendor, d.idProduct) for d in usb.core.find(find_all=True)]
        except Exception:
            return
        # 收集需要检查的设备 (锁内快照, 跳过已暂停的设备)
        to_check = []
        with self._lock:
            for name, info in self._devices.items():
                if name in paused:
                    continue  # 跳过暂停的设备 (如PD测试期间的KM003C)
                dev = info['dev']
                vid, pid = self._get_usb_vid_pid(dev)
                if vid and pid and info['state'] == DeviceState.CONNECTED:
                    to_check.append((name, vid, pid))
        # 锁外检查 (避免长时间持锁)
        for name, vid, pid in to_check:
            found = any(v == vid and p == pid for v, p in devices)
            if not found:
                self._mark_degraded(name, 'USB device disappeared')

    def _get_usb_vid_pid(self, dev):
        """从仪器实例提取 USB VID/PID。

        检查顺序:
          1. 仪器直接属性 (vid/pid)
          2. pyusb 设备对象的 idVendor/idProduct (standalone 驱动)

        TCP 模式设备 (如 SiglentSDS 网线 LXI 连接) 返回 (None, None):
        不参与 USB 总线审计, 否则会因 USB 口未接/无对应 PID 被误判
        "USB device disappeared" 触发无休止的降级-重连循环 (实机踩坑)。

        Returns:
            (vid, pid) 或 (None, None)
        """
        # TCP 传输激活中的设备: 走网络不走 USB, 跳过 USB 审计
        tcp = getattr(dev, '_tcp', None)
        if tcp is not None and getattr(tcp, 'connected', False):
            return None, None
        # 1) 直接属性 (实例属性或类常量: IT7324/SDM3065X/Chroma66205/SDS 的 VID/PID)
        vid = getattr(dev, 'vid', None) or getattr(type(dev), 'VID', None)
        pid = getattr(dev, 'pid', None) or getattr(type(dev), 'PID', None)
        if vid and pid:
            return vid, pid
        # 2) 传输层实例 (standalone 驱动: IT7324/Chroma66205/SDM3065X 的 self.dev,
        #    WinUsbTransport 或 pyusb 设备对象, 均暴露 vid/pid 或 idVendor/idProduct)
        # (续73 #7: 原 "transport 模式" 分支已删 — USBTMCTransport 类随死代码
        #  一并移除后, 全库无任何代码给 dev.transport 赋非 None 值, 分支永不命中)
        usb_dev = getattr(dev, 'dev', None)
        if usb_dev is not None:
            try:
                vid = getattr(usb_dev, 'vid', None) or getattr(usb_dev, 'idVendor', None)
                pid = getattr(usb_dev, 'pid', None) or getattr(usb_dev, 'idProduct', None)
                if vid and pid:
                    return vid, pid
            except Exception:
                pass
        return None, None

    def _mark_degraded(self, name, error):
        """标记设备为降级状态 (通信异常但未断开, 待重连)"""
        changed = False
        with self._lock:
            info = self._devices.get(name)
            if info and info['state'] == DeviceState.CONNECTED:
                info['state'] = DeviceState.DEGRADED
                info['last_error'] = error
                changed = True
                _log("CM: %s → DEGRADED (%s)" % (name, error))
        if changed:
            # 仅状态实际变更时通知前端, 避免重复回调 (如已 DEGRADED 再次标记)
            self._notify_state_change(name, DeviceState.DEGRADED)

    # ----------------------------------------------------------------
    #  自动重连 (无限重连, 指数退避)
    # ----------------------------------------------------------------

    def _start_reconnect(self, name):
        """启动重连线程 (无限重连，指数退避)

        如果已有重连线程在运行则跳过。用户手动断开(manual_disconnect)不自动重连。
        """
        with self._lock:
            info = self._devices.get(name)
            if not info:
                return
            if name in self._paused_health_checks:
                return  # 健康检查暂停中的设备 (如PD测试期间的KM003C) 不自动重连
            if info.get('manual_disconnect'):
                return  # 用户手动断开, 不自动重连
            if info['state'] == DeviceState.RECONNECTING:
                return  # 已在重连中
            if info['thread'] and info['thread'].is_alive():
                return
            info['state'] = DeviceState.RECONNECTING
            info['thread'] = threading.Thread(
                target=self._reconnect_loop, args=(name,), daemon=True
            )
            info['thread'].start()
            _log("CM: %s → RECONNECTING (启动重连线程)" % name)
            self._notify_state_change(name, DeviceState.RECONNECTING)

    def _reconnect_loop(self, name):
        """重连循环（无限重连，指数退避 5s→15s→30s→60s→120s→300s）

        退避达到上限 300s 后持续以 300s 间隔重试, 永不放弃。
        重连成功后自动恢复仪器参数并退出循环。
        """
        delays = [5, 15, 30, 60, 120, 300]
        # KM003C: 立即重连, 不等指数退避 (PD测试中频繁断连需要快速恢复)
        if name == 'KM003C':
            delays = [0, 2, 5, 10, 20, 30]
        # #23: 本线程退避游标 — 首轮从共享 retry_count 读取, 之后只递增不回读。
        # 原实现每轮回读 info['retry_count']: 睡期间另一线程 connect_one 成功
        # 会把它清零 (:177), 本线程继续失败时退避序列误从 5s 重新起步。
        # 仍每轮回写共享值: 供本线程退出后新拉起的重连线程续接游标。
        _local_retry = None
        while self._running:
            current_state = self.get_state(name)
            # 重连失败会置 DISCONNECTED (connect_one): 必须继续重试, 否则指数退避
            # 形同虚设、设备永久失联 (P0-A)。用户手动断开(manual_disconnect)除外。
            if current_state not in (DeviceState.RECONNECTING, DeviceState.DEGRADED,
                                     DeviceState.DISCONNECTED):
                # 已恢复或其他状态变更, 退出
                return
            with self._lock:
                info = self._devices.get(name)
                if not info:
                    return
                if info.get('manual_disconnect'):
                    return  # 用户手动断开, 停止自动重连
                if name in self._paused_health_checks:
                    # 修复166: 测试期间 (老化/PD) 健康检查已暂停 — 重连线程必须
                    # 同步退出, 否则与测试线程并发抢串口 (实测: 老化期间重连线程
                    # 持续打开 COM5 与温度采集竞争, 致 SH-X 连接失败)。
                    # 测试结束 resume 后, 健康检查的 DISCONNECTED/DEGRADED 分支会重新拉起。
                    return
                if _local_retry is None:
                    _local_retry = info['retry_count']
                delay = delays[min(_local_retry, len(delays) - 1)]
                _local_retry += 1
                info['retry_count'] = _local_retry
            _log("CM: %s 重连尝试 #%d (等待 %ds)..." % (name, _local_retry, delay))
            # 修复166续45 (#16): Event.wait 替代不可中断 sleep; disconnect_one/stop
            # set 唤醒。clear 可能吞掉"计算 delay 之后、clear 之前"的 set, 但睡醒后
            # 的复查兜底 (最坏多等一轮 delay, 不再有睡醒无条件重连)
            self._reconnect_wake.clear()
            self._reconnect_wake.wait(delay)
            if not self._running:
                return
            # 修复166续45 (#16): 睡期间用户手动断开/测试暂停 → 退出, 不碰 connect_one
            # (原睡醒无条件 connect_one: 与 disconnect→再降级新拉线程同设备并发,
            #  且成功路径会吃掉 manual_disconnect 标志, 用户断开被复活)
            with self._lock:
                info = self._devices.get(name)
                if not info or info.get('manual_disconnect') or name in self._paused_health_checks:
                    return
            # 尝试连接 — force 跳过"已连接短路": 本线程只在
            # RECONNECTING/DEGRADED/DISCONNECTED 时运行, 设备已判定不健康,
            # 而短路判据(_connected 标志/总线存在性)对 USB 重插后的死句柄不可信
            # (与 KM003C 死句柄 no-op 重连同源, 见 connect_one docstring)
            ok, info_str = self.connect_one(name, force=True, automatic=True)
            if ok:
                _log("CM: %s 重连成功 (尝试 #%d)" % (name, _local_retry))
                return  # 重连成功 (connect_one 已将共享 retry_count 清零)
            # 失败继续重试 (无限); 下一轮 delay 用本地游标, 不受睡期间清零影响
            _log("CM: %s 重连失败 #%d: %s" % (name, _local_retry, info_str))

    # ----------------------------------------------------------------
    #  辅助方法
    # ----------------------------------------------------------------

    def _device_names(self):
        """获取设备名称列表 (快照)"""
        with self._lock:
            return list(self._devices.keys())

    def _notify_state_change(self, name, state):
        """状态变更回调"""
        if self._on_state_change:
            try:
                self._on_state_change(name, state)
            except Exception:
                pass

    def set_state_change_callback(self, callback):
        """设置状态变更回调

        Args:
            callback: (name: str, state: DeviceState) -> None
        """
        self._on_state_change = callback

    # ----------------------------------------------------------------
    #  健康检查暂停/恢复 (PD测试期间避免KM003C被误判DEGRADED)
    # ----------------------------------------------------------------

    def pause_health_check(self, name):
        """暂停指定设备的健康检查 (PD测试期间避免干扰导致DEGRADED)

        暂停后, 健康检查线程将跳过该设备的探活,
        避免测试中途发送命令导致KM003C串口竞争或误判断连。
        """
        with self._lock:
            self._paused_health_checks.add(name)
        # 修复166续45 (#16): 唤醒退避中的重连线程立即复查 (暂停中会退出),
        # 不等睡满 delay — 测试即将使用该设备, 避免醒晚了与测试线程抢串口
        self._reconnect_wake.set()
        _log("CM: %s 健康检查已暂停" % name)

    def resume_health_check(self, name):
        """恢复指定设备的健康检查"""
        with self._lock:
            self._paused_health_checks.discard(name)
        _log("CM: %s 健康检查已解除暂停" % name)

    # ----------------------------------------------------------------
    #  测量结果跟踪 (供 TestEngine 调用, 替代旧 _track_meas_result)
    # ----------------------------------------------------------------

    _MEAS_FAIL_THRESHOLD = 5  # 连续失败阈值

    def track_meas_result(self, name, success):
        """跟踪测量成功/失败, 连续失败超阈值时标记 DEGRADED 并触发重连

        供 TestEngine 测量循环调用, 替代旧的 _track_meas_result。
        异常不向上传播, 保证测量循环稳定。

        Args:
            name: 设备名称
            success: 本次测量是否成功
        """
        try:
            with self._lock:
                info = self._devices.get(name)
                if not info:
                    return
                # 健康检查暂停中的设备 (如PD测试期间的KM003C) 不计数不标记:
                # 暂停期间测量失败多因测试自身操作引起, 不应触发 DEGRADED/重连
                if name in self._paused_health_checks:
                    return
                if success:
                    # A late sample cannot resurrect a transport invalidated by I/O
                    # or a manual disconnect. Only a new connection can reopen it.
                    if info['manual_disconnect'] or not getattr(info['dev'], '_connected', True):
                        return
                    info['meas_fail_count'] = 0
                    # 设备恢复正常通信
                    if info['state'] in (DeviceState.DEGRADED, DeviceState.RECONNECTING):
                        info['state'] = DeviceState.CONNECTED
                        info['last_error'] = None
                        _log("CM: %s 通信恢复 → CONNECTED" % name)
                        self._notify_state_change(name, DeviceState.CONNECTED)
                    return
                # 连续失败计数 (独立于重连退避 retry_count, 避免相互干扰)
                retry = info['meas_fail_count'] + 1
                info['meas_fail_count'] = retry
                if retry >= self._MEAS_FAIL_THRESHOLD and info['state'] == DeviceState.CONNECTED:
                    info['state'] = DeviceState.DEGRADED
                    info['last_error'] = '连续测量失败 %d 次' % retry
                    dev = info['dev']
                    if hasattr(dev, '_connected'):
                        dev._connected = False
                    _log("CM: %s 连续失败 %d 次 → DEGRADED" % (name, retry))
                    self._notify_state_change(name, DeviceState.DEGRADED)
            # 锁外触发重连 (避免死锁)
            if self.get_state(name) == DeviceState.DEGRADED:
                self._start_reconnect(name)
        except Exception:
            pass  # 断连感知本身不能崩溃测量循环
