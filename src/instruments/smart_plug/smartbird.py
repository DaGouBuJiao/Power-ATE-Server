# -*- coding: utf-8 -*-
"""智能插座驱动 — 武汉智鸟科技 GemeOpen 系列 (实测型号 GSPM1B2, 兼容 GSPM1B)。

设备为 ESP 系 WiFi 计量插座, 官方支持"自定义 MQTT 服务器"二次开发 (固件配置门户
/api/mqtt/save 写入 broker/凭据/主题, 见 communicaton.md 修复166续94)。协议:
  - 控制: 向 cmd 主题发 JSON {"key":0|1,"messageId":"...","type":"event"}
          (key=0 断电 / 1 通电, 设备立即切换继电器)
  - 回显/上报: 设备在 status 主题发布 controller-event(回显 messageId)、
          device-timer-interval/task(周期自动上报 key/onState 与电压电流功率电量)
连接形态: 设备与本机各自出公网连同一 broker (跨 VLAN, 桌面端无入站依赖)。

配置存工程根 .smartplug_config.json (gitignored, 含 broker 主题与凭据)。
"""
import json
import math
import os
import threading
import time
from contextlib import nullcontext
from src.runtime_paths import config_path

try:
    import paho.mqtt.client as mqtt
    _PAHA_IMPORT_ERR = None
except Exception as _e:  # 缺库时 connect 显式返回失败, 不阻断其他仪器
    mqtt = None
    _PAHA_IMPORT_ERR = str(_e)

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CONFIG_FILE = config_path('.smartplug_config.json', legacy=os.path.join(_PROJECT_ROOT, '.smartplug_config.json'))


def _plog(msg):
    """统一日志 (与 shx._shx_log 同款, 自动附带 run-id)。"""
    try:
        from src.utils.logger import log as _log
        _log('[SmartPlug] ' + msg)
    except Exception:
        pass


class SmartPlug:
    """计量智能插座 (MQTT 客户端形态)。无 ser/dev/sock 属性, CM 的 USB 审计/句柄
    释放路径自然跳过; 无 query 方法, CM 健康检查只读 is_connected 标志。"""

    # 设备周期性自动上报 (默认 ~15s 一档), 超此秒数无任何上报视为设备离线
    STALE_S = 60
    BROKER_WAIT_S = 10
    ONLINE_WAIT_S = 20  # A fresh periodic report can take the normal ~15s interval.

    def __init__(self, config_path=None):
        self._cfg_path = config_path or CONFIG_FILE
        self._client = None
        self._broker_connected = False
        self._lock = threading.Lock()
        self._broker_ready = threading.Event()
        self._broker_error = None
        self._report_seq = 0
        self._key_report_seq = 0
        self._key_report_time = None
        self._alert = None
        self._recovery_cancel = threading.Event()
        self._disconnect_requests = 0
        self._recovering = False
        # Callbacks keep using the state lock while a command waits for its echo.
        self._control_lock = threading.RLock()
        self._echo = threading.Event()
        self._echo_key = None
        self._expect_mid = None   # 必须在 __init__ 定义: 首条周期上报可能先于任何 switch 到达,
                                  # 否则 _on_message 读属性抛 AttributeError 被 paho 线程吞掉丢状态
        self._last_mid = 0
        self._state = {
            'on': None, 'voltage': None, 'current': None, 'power': None,
            'energy': None, 'signal': None, 'mac': '', 'version': '',
            'last_msg_ts': 0.0,
        }

    # ---- 配置 ----
    @classmethod
    def config_exists(cls, config_path=None):
        return os.path.isfile(config_path or CONFIG_FILE)

    def _load_cfg(self):
        with open(self._cfg_path, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
        for k in ('broker', 'port', 'client_id', 'cmd_topic', 'status_topic'):
            if not cfg.get(k):
                raise ValueError('smartplug config missing key: %s' % k)
        return cfg

    # ---- MQTT ----
    def _build_client(self, cfg):
        # clientId 追加进程级随机后缀: broker 按 MQTT 规范"同名互踢", 诊断脚本/
        # 重启残留会话等第二连接会导致主服务被反复踢下线 (实测 broker_connected 抖动)。
        # 业务寻址全靠固定 topic, 不依赖 clientId。
        import uuid as _uuid
        cid = '%s-%s' % (cfg['client_id'], _uuid.uuid4().hex[:6])
        if hasattr(mqtt, 'CallbackAPIVersion'):   # paho-mqtt >= 2.x
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        else:                                      # paho-mqtt 1.x
            client = mqtt.Client(client_id=cid)
        if cfg.get('username'):
            client.username_pw_set(cfg['username'], cfg.get('password') or None)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=2, max_delay=30)
        return client

    def _on_connect(self, client, userdata, flags, rc, *args):
        # v2 的 rc 是 ReasonCode, v1 是 int; 两者成功值均按等价语义判断
        try:
            ok = (int(rc) == 0)
        except (TypeError, ValueError):
            ok = getattr(rc, 'is_failure', True) is False
        with self._lock:
            if client is not self._client:
                return
            self._broker_connected = ok
            self._broker_error = None if ok else 'MQTT broker 拒绝连接 (CONNACK=%s)' % rc
        if ok:
            try:
                result = client.subscribe(self._cfg['status_topic'], qos=1)
                error = ('MQTT 状态订阅失败 (rc=%s)' % result[0]
                         if isinstance(result, tuple) and result[0] != mqtt.MQTT_ERR_SUCCESS else None)
            except Exception as exc:
                error = 'MQTT 状态订阅异常 (%s)' % type(exc).__name__
            if error:
                with self._lock:
                    if client is self._client:
                        self._broker_error = error
            _plog('MQTT broker 已确认连接')
        with self._lock:
            if client is self._client:
                self._broker_ready.set()

    def _on_disconnect(self, client, userdata, *args):
        reason = args[1] if len(args) > 1 else (args[0] if args else None)
        reason = getattr(reason, 'value', reason)
        with self._lock:
            if client is not self._client:
                return
            connected = self._broker_connected
            self._broker_connected = False
            if connected or not self._broker_error:
                self._broker_error = 'MQTT broker 连接断开 (rc=%s)' % reason
            self._broker_ready.set()

    def _on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload.decode('utf-8', 'replace'))
        except Exception:
            return
        if not isinstance(data, dict) or getattr(msg, 'retain', False):
            return
        with self._lock:
            if client is not self._client or not self._broker_connected:
                return
            s = self._state
            # 注意: 只映射 key (当前开关态)。报文常同时带 onState —— 那是
            # "断电后来电默认状态"的设置值 (setting-on-state 语义), 恒为出厂 1,
            # 误映射会把开关态永远污染成 1 (实机 off 后快照仍 on=1, 2026-09-04)。
            for k_src, k_dst in (('key', 'on'), ('voltage', 'voltage'),
                                 ('current', 'current'), ('power', 'power'),
                                 ('energy', 'energy'), ('signal', 'signal'),
                                 ('mac', 'mac'), ('version', 'version')):
                if k_src in data and data[k_src] is not None:
                    s[k_dst] = data[k_src]
            s['last_msg_ts'] = time.time()
            self._report_seq += 1
            if data.get('key') is not None:
                self._key_report_seq = self._report_seq
                self._key_report_time = time.monotonic()
            mid = str(data.get('messageId') or '')
            if mid and mid == self._expect_mid:
                self._echo_key = data.get('key')
                self._echo.set()

    # ---- 连接生命周期 (CM 契约: connect() -> (bool, str)) ----
    def connect(self, *, cancel_event=None):
        if cancel_event is not None and cancel_event.is_set():
            return False, '智能插座连接已取消'
        # A background reconnect must not queue behind a long recovery and
        # reopen its session after a pending disconnect has finished.
        if not self._control_lock.acquire(blocking=False):
            return False, '插座操作进行中，请稍候'
        try:
            with self._lock:
                if self._disconnect_requests:
                    return False, '智能插座连接已取消'
                self._recovery_cancel.clear()
            return self._connect_locked(cancel_event)
        finally:
            self._control_lock.release()

    def _connect_locked(self, cancel_event=None):
        if self._recovery_cancelled(cancel_event):
            return False, '智能插座连接已取消'
        if mqtt is None:
            return False, 'MQTT 库不可用 (pip install paho-mqtt): %s' % _PAHA_IMPORT_ERR
        if not os.path.isfile(self._cfg_path):
            return False, '智能插座未配置 (缺少 .smartplug_config.json)'
        try:
            self._cfg = self._load_cfg()
        except Exception as e:
            return False, '配置无效: %s' % e
        if self._client is not None:
            self._teardown()
        with self._lock:
            self._broker_ready.clear()
            self._broker_error = None
            self._state['last_msg_ts'] = 0.0
            self._state['mac'] = ''
            self._key_report_time = None
        try:
            c = self._build_client(self._cfg)
            # Install identity before loop_start: it may deliver CONNACK immediately.
            with self._lock:
                self._client = c
            # Paho bounds the synchronous socket connect; the subsequent
            # handshake/report waits also observe cancellation every 100ms.
            c.connect_timeout = min(5.0, self.BROKER_WAIT_S)
            c.connect(self._cfg['broker'], int(self._cfg['port']), 30)
            if self._recovery_cancelled(cancel_event):
                self._teardown()
                return False, '智能插座连接已取消'
            c.loop_start()
        except Exception as e:
            self._teardown()
            return False, 'MQTT broker 连接失败 (%s, errno=%s)' % (type(e).__name__, getattr(e, 'errno', None))
        deadline = time.monotonic() + self.BROKER_WAIT_S
        while not self._broker_ready.is_set() and time.monotonic() < deadline:
            if self._recovery_cancelled(cancel_event):
                self._teardown()
                return False, '智能插座连接已取消'
            self._recovery_wait(deadline - time.monotonic())
        if self._recovery_cancelled(cancel_event):
            self._teardown()
            return False, '智能插座连接已取消'
        acknowledged = self._broker_ready.is_set()
        with self._lock:
            error = self._broker_error
            broker_ok = self._broker_connected
        if not acknowledged or error or not broker_ok:
            self._teardown()
            return False, error or 'MQTT 握手超时 (%s 秒内未收到 CONNACK)' % self.BROKER_WAIT_S
        deadline = time.monotonic() + self.ONLINE_WAIT_S
        while time.monotonic() < deadline:
            if self._recovery_cancelled(cancel_event):
                self._teardown()
                return False, '智能插座连接已取消'
            with self._lock:
                if not self._broker_connected:
                    error = self._broker_error or 'MQTT broker 连接断开'
                    break
                if self._state['last_msg_ts'] > 0 and self._state['mac']:
                    return True, 'MQTT 已连接，收到插座的新状态上报'
            self._recovery_wait(deadline - time.monotonic())
        if self._recovery_cancelled(cancel_event):
            self._teardown()
            return False, '智能插座连接已取消'
        with self._lock:
            broker_ok = self._broker_connected
        # Broker reachability and device liveness are separate facts. Keep a
        # subscribed observer for force_reconnect, which needs it to see the
        # device's fresh report after rebuilding its subscription. This still
        # returns False and never treats retained/cached telemetry as online.
        if not broker_ok:
            self._teardown()
        return False, error or 'MQTT 已连接，但 %s 秒内未收到插座的新状态上报 (检查插座供电与配网)' % self.ONLINE_WAIT_S

    def _teardown(self):
        with self._control_lock:
            return self._teardown_locked()

    def _teardown_locked(self):
        with self._lock:
            client, self._client = self._client, None
            self._broker_connected = False
        success = True
        if client is not None:
            for operation in (client.loop_stop, client.disconnect):
                try:
                    operation()
                except Exception:
                    success = False
        return success

    def disconnect(self):
        # Signal without acquiring the control lock: a recovery waiter must
        # release its temporary MQTT client before normal teardown can proceed.
        with self._lock:
            self._disconnect_requests += 1
            self._recovery_cancel.set()
        try:
            return self._teardown()
        finally:
            with self._lock:
                self._disconnect_requests -= 1

    def is_connected(self):
        """设备级在线 = broker 已连 + 近期有上报 (与 CM 无 query 设备的 _connected 语义对齐)。"""
        if not self._broker_connected:
            return False
        last = self._state.get('last_msg_ts') or 0
        return (time.time() - last) < self.STALE_S

    @property
    def _connected(self):
        # CM 探活契约 (connection_manager.py:613): 无 query 方法的设备凭 _connected
        # 标志判在线。插座状态是推导值 (broker+上报新鲜度), 缺此属性时 getattr
        # 默认 False → 每 30s 假 DEGRADED 重连循环 (实机 2026-09-04 复现)。
        return self.is_connected()

    @_connected.setter
    def _connected(self, value):
        # CM 测量失败追踪路径 (record_measurement_failure) 会 setattr 该标志;
        # 插座无测量循环参与, 外部写入一律忽略 (真值只由上报时间戳推导)。
        pass

    # ---- 控制 ----
    def switch(self, on, timeout=8.0, *, cancel_event=None, publish_lock=None):
        """Confirm the relay command, optionally under a cancellable task lease.

        ``publish_lock`` covers only the nonblocking MQTT publish and cancellation
        check. A task may cancel its echo wait immediately without waiting for a
        slow reply, and an accepted cancellation cannot later publish a new ON.
        """
        with self._control_lock:
            return self._switch_locked(on, timeout, cancel_event, publish_lock)

    def _switch_locked(self, on, timeout, cancel_event=None, publish_lock=None):
        if cancel_event is not None and cancel_event.is_set():
            return False, '插座操作已取消'
        if self._client is None:
            return False, '未连接 (先 connect 或执行 /api/connect)'
        with self._lock:
            client = self._client
            if not self._broker_connected:
                return False, 'MQTT 链路未连接，请先重新连接智能插座'
        key = 1 if on else 0
        candidate = int(time.strftime('%Y%m%d%H%M%S') + str(int(time.time() * 1000) % 10000).rjust(4, '0'))
        self._last_mid = max(candidate, self._last_mid + 1)
        mid = str(self._last_mid)
        self._expect_mid = mid
        self._echo.clear()
        self._echo_key = None
        try:
            info = json.dumps({'key': key, 'messageId': mid, 'type': 'event'})
            with publish_lock if publish_lock is not None else nullcontext():
                if cancel_event is not None and cancel_event.is_set():
                    self._expect_mid = None
                    return False, '插座操作已取消'
                with self._lock:
                    if client is not self._client or not self._broker_connected:
                        self._expect_mid = None
                        return False, 'MQTT 链路未连接，请先重新连接智能插座'
                    sent_at = time.time()
                    sent_seq = self._report_seq
                r = client.publish(self._cfg['cmd_topic'], info, qos=1)
            if r.rc != mqtt.MQTT_ERR_SUCCESS:
                self._expect_mid = None
                return False, 'MQTT 发布失败 rc=%s' % r.rc
        except Exception as e:
            self._expect_mid = None
            return False, 'MQTT 发布异常: %s' % e
        if cancel_event is None:
            got = self._echo.wait(timeout)
        else:
            deadline = time.monotonic() + max(0.0, timeout)
            got = self._echo.is_set()
            while not got and not cancel_event.is_set() and time.monotonic() < deadline:
                got = self._echo.wait(min(0.1, max(0.0, deadline - time.monotonic())))
        self._expect_mid = None
        if cancel_event is not None and cancel_event.is_set():
            return False, '插座操作已取消（已发送的指令不能撤回）'
        want_name = '通电' if on else '断电'
        with self._lock:
            current = client is self._client and self._broker_connected
        if got and self._echo_key == key and current:
            self.clear_alert()
            _plog('%s成功 (回显 key=%d)' % (want_name, key))
            return True, want_name
        # 回显超时/不匹配时, 以最近一次状态上报兜底判定
        with self._lock:
            st_ok = (client is self._client and self._broker_connected
                     and self._state.get('on') == key
                     and self._key_report_seq > sent_seq
                     and self._state.get('last_msg_ts', 0) >= sent_at)
        if st_ok:
            self.clear_alert()
            _plog('%s成功 (状态上报确认)' % want_name)
            return True, want_name
        return False, '设备未响应 %s 指令 (未收到本次指令后的新状态确认，请检查插座在线)' % want_name

    def power_cycle(self, off_sec=10.0):
        """整机断电重上电 (治示波器 LXI 卡死/驱动僵尸)。阻塞 off_sec+回显时长。"""
        with self._control_lock:
            return self._power_cycle_locked(off_sec)

    def _power_cycle_locked(self, off_sec):
        ok, info = self.switch(False)
        if not ok:
            return False, '断电失败: ' + info
        time.sleep(max(1.0, float(off_sec)))
        ok2, info2 = self.switch(True)
        if not ok2:
            return False, '已断电但重上电失败 (需现场处理): ' + info2
        return True, '整机重启完成 (断电 %ds)' % int(off_sec)

    def force_reconnect(self, hold_s=3.0, wait_report_s=90.0, *, cancel_event=None):
        """Rebuild the device's MQTT subscription without switching its relay.

        A short-lived client claims the *device* ID, never the controller ID.
        Only a fresh live report received after releasing that ID confirms
        recovery; telemetry does not itself confirm a later relay command.
        """
        try:
            hold_s, wait_report_s = float(hold_s), float(wait_report_s)
        except (TypeError, ValueError):
            return False, '重连等待时间必须为有效数值'
        if not (math.isfinite(hold_s) and 0 <= hold_s <= 10
                and math.isfinite(wait_report_s) and 0 < wait_report_s <= 90):
            return False, '占名时间须在 0~10 秒，状态等待时间须在 0~90 秒内'
        if mqtt is None:
            return False, 'MQTT 库不可用，无法重建插座通信'
        if not self._control_lock.acquire(blocking=False):
            return False, '插座操作进行中，请稍候'
        try:
            with self._lock:
                self._recovering = True
            return self._force_reconnect_locked(hold_s, wait_report_s, cancel_event)
        finally:
            with self._lock:
                self._recovering = False
            self._control_lock.release()

    def _recovery_cancelled(self, cancel_event):
        return self._recovery_cancel.is_set() or bool(cancel_event and cancel_event.is_set())

    def _recovery_wait(self, seconds):
        # Short interruptible waits also observe an optional scheduler shutdown.
        self._recovery_cancel.wait(min(0.1, max(0.0, seconds)))

    def _force_reconnect_locked(self, hold_s, wait_report_s, cancel_event):
        try:
            cfg = self._load_cfg()
        except Exception as exc:
            return False, '智能插座配置读取失败 (%s)' % type(exc).__name__
        cid = cfg.get('plug_client_id') or cfg.get('mac')
        if not isinstance(cid, str) or not cid.strip():
            return False, '配置缺 plug_client_id/mac，无法重建插座通信'
        cid = cid.strip()
        with self._lock:
            observer = self._client
            connected = self._broker_connected
        actual_id = getattr(observer, '_client_id', None)
        if isinstance(actual_id, bytes):
            actual_id = actual_id.decode('utf-8', 'replace')
        if cid in (cfg.get('client_id'), actual_id):
            return False, '设备 client_id 与本机相同，拒绝占名重连'
        if observer is None or not connected:
            return False, '本机 MQTT 链路未连接，请先重新连接智能插座'
        if self._recovery_cancelled(cancel_event):
            return False, '插座通信重连已取消'

        ready = threading.Event()
        released = threading.Event()
        acknowledged = {'ok': False}
        temporary = None
        failure = None
        cleanup_ok = True

        def on_connect(client, userdata, flags, rc, *args):
            try:
                acknowledged['ok'] = int(rc) == 0
            except (TypeError, ValueError):
                acknowledged['ok'] = getattr(rc, 'is_failure', True) is False
            ready.set()

        def on_disconnect(client, userdata, *args):
            released.set()

        try:
            if hasattr(mqtt, 'CallbackAPIVersion'):
                temporary = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid,
                                        reconnect_on_failure=False)
            else:
                temporary = mqtt.Client(client_id=cid, reconnect_on_failure=False)
            if cfg.get('username'):
                temporary.username_pw_set(cfg['username'], cfg.get('password') or None)
            temporary.on_connect = on_connect
            temporary.on_disconnect = on_disconnect
            # Paho bounds the socket connect. Never create a helper daemon that
            # could claim the device ID after this operation has already ended.
            temporary.connect_timeout = min(5.0, self.BROKER_WAIT_S)
            temporary.connect(cfg['broker'], int(cfg['port']), 30)
            temporary.loop_start()
            deadline = time.monotonic() + self.BROKER_WAIT_S
            while not ready.is_set() and time.monotonic() < deadline:
                if self._recovery_cancelled(cancel_event):
                    failure = '插座通信重连已取消'
                    break
                self._recovery_wait(deadline - time.monotonic())
            if failure is None and not (ready.is_set() and acknowledged['ok']):
                failure = '占名 MQTT 握手失败或超时'
            if failure is None:
                _plog('命令通道恢复：已临时占用设备连接，等待释放')
                deadline = time.monotonic() + hold_s
                while not released.is_set() and time.monotonic() < deadline:
                    if self._recovery_cancelled(cancel_event):
                        failure = '插座通信重连已取消'
                        break
                    self._recovery_wait(deadline - time.monotonic())
        except Exception as exc:
            failure = '占名连接失败 (%s, errno=%s)' % (type(exc).__name__, getattr(exc, 'errno', None))
        finally:
            if temporary is not None:
                # Disconnect before stopping the loop so it cannot reconnect
                # using the device ID while teardown waits for its worker.
                for operation in (temporary.disconnect, temporary.loop_stop):
                    try:
                        operation()
                    except Exception:
                        cleanup_ok = False
        if not cleanup_ok:
            return False, '占名连接释放失败，插座通信恢复未确认'
        if failure:
            return False, failure
        # Reports sent during occupation are not evidence that firmware has
        # reconnected afterwards. A new key-bearing report must reach the same
        # observer session after the temporary connection is fully released.
        with self._lock:
            before = self._report_seq
        deadline = time.monotonic() + wait_report_s
        while time.monotonic() < deadline:
            if self._recovery_cancelled(cancel_event):
                return False, '插座通信重连已取消'
            with self._lock:
                current = observer is self._client and self._broker_connected
                fresh = self._key_report_seq > before and bool(self._state.get('mac'))
            if not current:
                return False, '本机 MQTT 链路已断开，插座通信恢复未确认'
            if fresh:
                _plog('命令通道恢复：释放连接后已收到设备新状态')
                return True, '插座已重新上报状态，通信重连完成'
            self._recovery_wait(deadline - time.monotonic())
        return False, '占名释放后 %.0f 秒内未见设备重新上报' % wait_report_s

    def set_alert(self, message):
        with self._lock:
            self._alert = str(message) if message else None

    def clear_alert(self):
        with self._lock:
            self._alert = None

    # ---- 状态快照 (/api/plug/status 与 /api/status 用) ----
    def snapshot(self):
        with self._lock:
            s = dict(self._state)
            alert = self._alert
            recovering = self._recovering
            key_report_time = self._key_report_time
        connected = self.is_connected()
        relay_known = (connected and key_report_time is not None
                       and time.monotonic() - key_report_time < self.STALE_S
                       and type(s.get('on')) in (int, bool) and s.get('on') in (0, 1))
        return {
            'enabled': True,
            'connected': connected,
            'relay_known': relay_known,
            'broker_connected': bool(self._broker_connected),
            'on': s.get('on'),
            'voltage': s.get('voltage'),
            'current': s.get('current'),
            'power': s.get('power'),
            'energy': s.get('energy'),
            'signal': s.get('signal'),
            'mac': s.get('mac'),
            'version': s.get('version'),
            'last_report': s.get('last_msg_ts') or None,
            'alert': alert,
            'recovering': recovering,
        }
