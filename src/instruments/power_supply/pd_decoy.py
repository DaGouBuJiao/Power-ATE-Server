# -*- coding: utf-8 -*-
"""PD 诱骗器驱动 (KM003C 协议)
通过 KM003C 虚拟串口 (VID=5FC9, 2000000) 控制 PD/QC/UFCS/FCP/SCP/AFC 协议诱骗电压。
"""

import time
import math
import re
import threading
import traceback
from contextlib import contextmanager
from src.instruments.protocols import km003c
from src.instruments.comm_adapter.serial_ports import (
    stable_serial_port, SERIAL_DISCOVERY_LOCK, serial_open_kwargs)


def _dlog(msg):
    """PD 驱动私有日志: 统一委托 src.utils.logger (函数内惰性 import, 同 it7324._drv_log 先例;
    run-id 由 logger 按线程自动附加 [run=<id>], 目标文件 src/km003c_debug.log 带 5MB 轮转)。
    logger 不可达时静默降级, 不得影响串口协议路径。"""
    try:
        from src.utils.logger import log
        log(msg)
    except Exception:
        pass

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None


def _positive_pd_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


def _select_test_pdo(pdos, voltage, load_current):
    """Prefer a capable contract, but do not use its rating as a load limit."""
    fixed, pps, advertised = [], [], []
    for row in pdos or []:
        if not isinstance(row, dict):
            continue
        kind, low, high = row.get('type'), row.get('vmin'), row.get('vmax')
        if not _positive_pd_number(low):
            continue
        matches = (kind in ('Fixed', 'EPR') and abs(low - voltage) < 0.5 or
                   kind == 'PPS' and _positive_pd_number(high) and low <= voltage <= high)
        if not matches:
            continue
        current = row.get('imax')
        valid = _positive_pd_number(current) and math.isfinite(current * 1000)
        advertised.append('%s %s' % (kind, '%gA' % current if valid else '电流缺失或无效'))
        if valid and int(current * 1000) >= 1:
            (fixed if kind in ('Fixed', 'EPR') else pps).append(row)
    for candidates in (fixed, pps):
        capable = [row for row in candidates if int(row['imax'] * 1000) / 1000 >= load_current]
        if capable:
            return max(capable, key=lambda row: row['imax']), None
    # Overload/OCP testing intentionally draws more than the advertised rating.
    # Request a valid advertised contract and leave the load setpoint untouched.
    for candidates in (fixed, pps):
        if candidates:
            return max(candidates, key=lambda row: row['imax']), None
    return None, '充电器 PDO 不支持 %gV/%gA；公布能力：%s' % (
        voltage, load_current, '、'.join(advertised) or '没有覆盖该电压的有效 PDO')


def _pd_current_echo_error(voltage, required_current, current_ma):
    if _positive_pd_number(current_ma):
        amperes = current_ma / 1000
        if amperes >= required_current:
            return None
        echoed = '%gA' % amperes
    else:
        echoed = '缺失或无效（%s）' % type(current_ma).__name__
    return 'PD%gV协商电流至少%gA，请求回显电流%s，未确认本次协商' % (
        voltage, required_current, echoed)


def _wait_or_abort(seconds, is_aborted):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if is_aborted():
            return False
        time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
    return not is_aborted()


class _KM003CDriver:
    """KM003C 串口协议驱动 (线程安全, 自包含)。"""

    VID_POWERZ = "5FC9"
    DEFAULT_BAUDRATE = 115200  # 7/7成功验证的波特率，2000000导致响应丢失/乱码
    # 修复166续76 (backlog #25): 单响应累计字节上限 — send_cmd 此前只有时间上限
    # (read_timeout 窗口), 固件垃圾可能在窗口内灌出数 MB 数据撑爆内存; 超限截断判错。
    MAX_RESPONSE_BYTES = 64 * 1024

    # KM003C 会异步插播的状态行 (实测: busy / cc disconnect 等), 解析前过滤
    ASYNC_LINES = ("busy", "cc disconnect", "cc attach", "attach", "detach")
    PD_ENTRY_SIGNAL = re.compile(r"(?:cc[12]?[ \t]+)?attach|ready")
    PD_ENTRY_STOP = re.compile(rf"^[ \t]*(?:{PD_ENTRY_SIGNAL.pattern})[ \t]*\r?\n|\berror\b", re.M)
    PD_CC_DISCONNECT = re.compile(r"cc[12]?\s+(?:disconnect|detach)", re.I)

    def __init__(self, log_cb=None, on_connection_lost=None):
        self.ser = None
        self.lock = threading.Lock()
        self._lifecycle_lock = threading.RLock()
        self.log_cb = log_cb or (lambda m: None)
        self.pdm_opened = False
        self._close_thread = None
        self._close_error = None
        self._connection_error = None
        self._on_connection_lost = on_connection_lost
        self._last_req_err = 0  # 最近一次 pd req 回显错误码 (0=无/成功, -2=无效pos)
        # 修复166续77 (backlog #38): 让出式停止标志 —— stop_test() 经 abort() 置位,
        # send_cmd/entry_pd/entry_fcp 的长等待点检测到即判错返回。目的: 收敛
        # "持串口锁睡 8s×重试" 的最坏窗口 (entry pd read_timeout=8.0×3), 用户按
        # 停止后串口不再被测试线程独占数十秒。串口独占语义不变: 等待仍在同一
        # 临界区内, 只是被停止时提前判错返回, 不拆锁、不无锁轮询 (复核驳回方案)。
        # 标志不复位单次消费 (实机实测: 消费后同一停止窗口的下一轮协商重试又白等
        # 40s), 而由 _test_cleanup (测试终了) 与 _launch_loop (新测试启动) 统一清零;
        # 空闲态 stop_test 不置位 (见 engine.stop_test 的 running 守卫), 人工命令不受影响。
        self._abort = False

    def abort(self):
        """置位停止标志 (test_engine.stop_test 调用; 无锁 bool, GIL 下原子)。"""
        self._abort = True

    def clear_abort(self):
        """清停止标志 (测试终了 _test_cleanup / 新测试 _launch_loop 调用)。"""
        self._abort = False

    def _is_aborted(self):
        """长等待点检测: 不复位, 置位状态持续到清理/下次启动。"""
        return self._abort

    def _send_and_log(self, cmd, wait=0.0, read_timeout=2.0, settle=0.12, stop_on=None):
        """Send command, log request/response. Returns lines."""
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, wait=wait, read_timeout=read_timeout,
                                 settle=settle, stop_on=stop_on)
        for l in lines:
            self.log_cb("<< %s" % l)
        return lines

    @classmethod
    def list_ports(cls):
        if not serial:
            return []
        out = []
        for p in serial.tools.list_ports.comports():
            hwid = (p.hwid or "").upper()
            out.append({
                "device": stable_serial_port(p.device),
                "description": p.description or "",
                "hwid": p.hwid or "",
                "is_powerz": cls.VID_POWERZ in hwid or "POWER" in (p.description or "").upper(),
            })
        return out

    @classmethod
    def find_port(cls):
        for p in cls.list_ports():
            if p["is_powerz"]:
                return p["device"]
        return None

    def is_connected(self):
        return self._connection_error is None and self.ser is not None and self.ser.is_open

    @property
    def connection_error(self):
        return self._connection_error

    def _invalidate_connection(self, error):
        """Reject further I/O, retaining the failed handle for explicit cleanup."""
        if self._connection_error is None:
            self._connection_error = error
        self.pdm_opened = False

    @contextmanager
    def _session_io(self):
        # Notify the facade only after releasing the serial lock. Other facade
        # callers acquire their RLock before this lock, so the reverse order
        # would deadlock when a legacy low-level call loses its connection.
        error = None
        try:
            with self.lock:
                try:
                    yield
                except OSError as exc:
                    self._invalidate_connection(exc)
                    raise
                finally:
                    error = self._connection_error
        finally:
            if error is not None and self._on_connection_lost is not None:
                self._on_connection_lost(error)

    def probe_connection(self, timeout=0.5):
        """Check this OS serial handle without sending a firmware command.

        This detects stale serial handles, not a silent PD firmware engine.
        Lock contention exhausts the budget without invalidating a busy session.
        Return True/False for a checked handle, or None for lock contention.
        """
        try:
            budget = float(timeout)
        except (TypeError, ValueError, OverflowError):
            return False
        if not math.isfinite(budget) or budget <= 0:
            return False
        deadline = time.monotonic() + budget
        if not self.lock.acquire(timeout=budget):
            return None
        error = None
        try:
            if time.monotonic() >= deadline:
                return None
            if self._connection_error is not None:
                return False
            try:
                if self.ser is None or not self.ser.is_open:
                    raise ConnectionError('KM003C serial handle is closed or unavailable')
                # pyserial uses TIOCINQ/ClearCommError on the existing handle;
                # enumeration and is_open alone cannot detect USB re-enumeration.
                _ = self.ser.in_waiting
                return True
            except OSError as exc:
                self._invalidate_connection(exc)
                error = self._connection_error
                return False
        finally:
            self.lock.release()
            if error is not None and self._on_connection_lost is not None:
                self._on_connection_lost(error)

    def connect(self, port, baudrate=DEFAULT_BAUDRATE):
        with self._lifecycle_lock:
            return self._connect_locked(port, baudrate)

    def _connect_locked(self, port, baudrate):
        port = stable_serial_port(port)
        _dlog("DRV.connect START port=%s baud=%d" % (port, baudrate))
        if not self.wait_close(timeout=5.0):
            raise TimeoutError('Previous KM003C serial close has not completed')
        if self.ser is not None and not self.close(wait=True):
            raise OSError('Previous KM003C serial close failed')
        with self.lock:
            last_err = None
            max_attempts = 6
            for attempt in range(max_attempts):
                try:
                    _dlog("DRV.connect: 第%d次尝试打开 %s" % (attempt + 1, port))
                    with SERIAL_DISCOVERY_LOCK:
                        self.ser = serial.Serial(port, baudrate=baudrate, timeout=2,
                                                 write_timeout=2, **serial_open_kwargs())
                    _dlog("DRV.connect: 打开成功, is_open=%s" % self.ser.is_open)
                    break
                except Exception as e:
                    last_err = e
                    is_perm = 'PermissionError' in type(e).__name__ or 'denied' in str(e).lower() or '拒绝' in str(e)
                    _dlog("DRV.connect: 第%d次失败: %s: %s%s" % (
                        attempt + 1, type(e).__name__, e,
                        " (串口被占用)" if is_perm else ""))
                    if attempt < max_attempts - 1:
                        wait = 1.0 if is_perm else 0.5 * (attempt + 1)
                        _dlog("DRV.connect: 等待%.1fs后重试" % wait)
                        time.sleep(wait)
            else:
                _dlog("DRV.connect: 全部%d次重试失败, 抛出异常: %s" % (max_attempts, last_err))
                raise last_err
            try:
                self.ser.dtr = False
                self.ser.rts = False
                self.ser.reset_input_buffer()
                self.ser.reset_output_buffer()
            except Exception as e:
                _dlog("DRV.connect: DTR/RTS设置异常: %s" % e)
            self.pdm_opened = False
            self._connection_error = None
        _dlog("DRV.connect END OK")
        return True

    def close(self, wait=False):
        with self._lifecycle_lock:
            return self._close_locked(wait)

    def _close_locked(self, wait):
        t = None
        with self.lock:
            _dlog("DRV.close START is_open=%s wait=%s" % (
                self.ser.is_open if self.ser else 'N/A', wait))
            ser_to_close = self.ser
            self.ser = None
            self.pdm_opened = False
            if ser_to_close and ser_to_close.is_open:
                self._close_error = None
                if self._connection_error is None:
                    try:
                        ser_to_close.write(b"pdm close\r\n")
                        _dlog("DRV.close: pdm close 命令已发送")
                    except Exception as e:
                        _dlog("DRV.close: pdm close 写入异常: %s" % e)
                def _bg_close(s, lock):
                    t0 = time.time()
                    try:
                        s.close()
                        _dlog("DRV.close: 后台 ser.close() 完成, 耗时%.2fs" % (time.time() - t0))
                    except Exception as e:
                        self._close_error = str(e)
                        _dlog("DRV.close: 后台 ser.close() 异常: %s" % e)
                t = threading.Thread(target=_bg_close, args=(ser_to_close, self.lock), daemon=True)
                self._close_thread = t
                t.start()
        # 状态切换/写命令/启动线程均在锁内完成 (消除与 send_cmd 的关闭窗口竞态);
        # join 放锁外执行, 避免持锁等待后台 close 线程 (后者需持锁执行 s.close, 会互相等待)
        if t is not None:
            if wait:
                t.join(timeout=8.0)
                if t.is_alive():
                    _dlog("DRV.close: 警告: 后台 close 超时8s仍在运行")
                else:
                    _dlog("DRV.close: 后台 close 已完成, 串口已释放")
                    self._close_thread = None
            else:
                t.join(timeout=0.3)
                if t.is_alive():
                    _dlog("DRV.close: 后台 close 仍在进行, 不阻塞主线程")
        _dlog("DRV.close END (wait=%s)" % wait)
        return not (self._close_thread and self._close_thread.is_alive()) and self._close_error is None

    def wait_close(self, timeout=8.0):
        thread = self._close_thread
        if thread is not None:
            thread.join(timeout=timeout)
            if thread.is_alive():
                return False
            self._close_thread = None
        return self._close_error is None

    def write_cmd_checked(self, cmd):
        """Write one command without waiting for a protocol response.

        Success means only that the serial transport accepted every byte.
        """
        with self._session_io():
            if self._is_aborted():
                return False, '操作已取消'
            if not self.is_connected():
                return False, '串口未连接'
            data = (cmd + '\r\n').encode('utf-8')
            try:
                self.ser.reset_input_buffer()
                count = self.ser.write(data)
            except Exception as exc:
                if isinstance(exc, OSError):
                    self._invalidate_connection(exc)
                return False, '串口写入失败: %s' % exc
            if count != len(data):
                return False, '串口写入不完整'
            if self._is_aborted():
                return False, '操作已取消'
            return True, None

    def send_cmd(self, cmd, wait=0.0, read_timeout=2.0, settle=0.12, stop_on=None):
        with self._session_io():
            # Cancellation must prevent the *next* protocol write as well as
            # shorten the current read. The previous guard ran only after write.
            if self._is_aborted():
                return [], b""
            if not self.is_connected():
                return [], b""
            try:
                self.ser.reset_input_buffer()
                self.ser.write((cmd + "\r\n").encode("utf-8"))
            except Exception as e:
                if isinstance(e, OSError):
                    self._invalidate_connection(e)
                self.log_cb("发送失败: %s" % e)
                return [], b""
            if not _wait_or_abort(wait, self._is_aborted):
                return [], b""
            response = b""
            deadline = time.monotonic() + read_timeout
            last_data = 0.0
            while time.monotonic() < deadline:
                # 修复166续77 (#38): 测试停止时提前判错返回 — 持锁时长从最长
                # read_timeout(8s) 收敛到一个轮询周期; 持续标志不复位 (消费式实测
                # 会漏拦同一停止窗口的下一轮重试), 由清理/下次启动统一清零
                if self._is_aborted():
                    self.log_cb("send_cmd(%s): 已取消 (测试停止)" % cmd)
                    _dlog("DRV.send_cmd: aborted_by_stop cmd=%s" % cmd)
                    return [], b""
                if self.ser.in_waiting > 0:
                    response += self.ser.read(self.ser.in_waiting)
                    # 修复166续76: 累计字节超限 → 判错返回 (与"未连接/发送失败"同一约定
                    # ([], b""), 不裸抛异常、不返回垃圾部分行), 锁随 return 正常释放
                    if len(response) > self.MAX_RESPONSE_BYTES:
                        return self._resp_overflow(cmd, response)
                    last_data = time.monotonic()
                    if stop_on:
                        try:
                            txt = response.decode("utf-8", errors="replace").lower()
                            complete = (stop_on.search(txt) if isinstance(stop_on, re.Pattern)
                                        else any(k in txt for k in stop_on))
                            if complete:
                                time.sleep(0.05)
                                if self.ser.in_waiting:
                                    response += self.ser.read(self.ser.in_waiting)
                                    # 修复166续76: stop_on 尾部排空同样计入上限
                                    if len(response) > self.MAX_RESPONSE_BYTES:
                                        return self._resp_overflow(cmd, response)
                                break
                        except OSError:
                            raise
                        except Exception:
                            pass
                else:
                    if response and (time.monotonic() - last_data) > settle:
                        break
                    time.sleep(0.02)
            text = response.decode("utf-8", errors="replace")
            lines = [l.strip().strip("\r") for l in text.split("\n")
                     if l.strip().strip("\r") and l.strip().strip("\r") != cmd.strip()]
            return lines, response

    def _resp_overflow(self, cmd, response):
        """修复166续76 (backlog #25): 累计字节超限的判错出口。
        记日志并构造与 send_cmd 既有失败约定一致的返回值 ([], b"")。"""
        self.log_cb("send_cmd(%s): 累计响应%d字节超上限%d, 截断判错 (垃圾洪泛保护)" % (
            cmd, len(response), self.MAX_RESPONSE_BYTES))
        _dlog("DRV.send_cmd: 响应洪泛超限 cmd=%s len=%d cap=%d" % (
            cmd, len(response), self.MAX_RESPONSE_BYTES))
        return [], b""

    def open_pdm(self):
        recovered_busy = False
        for attempt in range(3):
            if self._is_aborted():
                self.pdm_opened = False
                return False, []
            self.log_cb(">> pdm open" + (" (retry %d)" % attempt if attempt else ""))
            lines, _ = self.send_cmd("pdm open", 0, 2.5)
            for l in lines:
                self.log_cb("<< %s" % l)
            if any(re.search(r'\b(?:error|failed|failure|denied|invalid|unknown)\b', l, re.I) for l in lines):
                self.pdm_opened = False
                return False, lines
            if any("busy" in l.lower() for l in lines):
                self.pdm_opened = False
                if attempt == 1 and not recovered_busy:
                    # Real firmware may emit the entry/version banner followed
                    # by busy on every open. Repeating open cannot release its
                    # old module state. Exit once, then require a fresh ACK.
                    if self._is_aborted():
                        return False, lines
                    self.log_cb("pdm open: 持续busy，退出旧PDM模块后重试一次")
                    close_lines = self.close_pdm()
                    if (not close_lines or any(re.search(
                            r'\b(?:busy|error|failed|failure|denied|invalid|unknown)\b', l, re.I)
                            for l in close_lines)):
                        return False, close_lines or ['pdm close 未取得响应，未继续启动']
                    recovered_busy = True
                    time.sleep(0.25)
                    continue
                if attempt < 2:
                    self.log_cb("pdm open: 设备busy, 等待0.5s后重试")
                    time.sleep(0.5)
                    continue
                self.pdm_opened = False
                return False, lines
            # PDM 已激活时固件对 pdm open 的三种响应, 均视为成功:
            #   1. 首次激活: "pdm mode entry" + "ver1.0"
            #   2. reset 后未退出: 裸 "ok"
            #   3. 已激活且有输出: "ready:xxxxxmV,xxxmA" 状态行 (实测 18:44 场景)
            ok = any("pdm" in l.lower() or "ver" in l.lower()
                     or "entry" in l.lower() or "ready" in l.lower()
                     or l.strip().lower() == "ok" for l in lines)
            self.pdm_opened = ok
            return ok, lines
        # 修复93: 3 次 busy 落出循环 — 原不可达死代码 (pdm_opened=True 报成功)
        # 语义陷阱: 若循环被改动将误报成功, 显式失败
        self.pdm_opened = False
        return False, lines

    def close_pdm(self):
        lines = self._send_and_log("pdm close", 0, 1.5)
        self.pdm_opened = False
        return lines

    def set_pd(self, pd_type=0, em=0, sink=None):
        # sink参数可选: None=不传(兼容7/7成功格式), 0=3A PPS, 1=5A PPS
        if sink is not None:
            cmd = "pdm set type=%d,em=%d,sink=%d" % (pd_type, em, sink)
        else:
            cmd = "pdm set type=%d,em=%d" % (pd_type, em)
        return self._send_and_log(cmd, 0, 1.5)

    def entry_pd(self, retries=3):
        all_lines = []
        probed_ack = False
        for attempt in range(retries):
            if self._is_aborted():
                break
            retry_after = time.monotonic() + 2.0
            self.log_cb(">> entry pd (尝试 %d/%d)" % (attempt + 1, retries))
            # Keep reading during the former blind retry delay. The next write
            # clears the serial buffer and would discard a late attach event.
            lines, _ = self.send_cmd("entry pd", 0, 8.0, settle=4.0, stop_on=self.PD_ENTRY_STOP)
            all_lines.extend(lines)
            for l in lines:
                self.log_cb("<< %s" % l)
            if self._is_aborted():
                break
            pdos, mp = self.parse_pdos(lines)
            if pdos:
                return True, pdos, mp, all_lines
            low = [l.lower() for l in lines]
            if any(self.PD_ENTRY_SIGNAL.fullmatch(line) for line in low):
                # Give the source time to populate PDOs after attach/ready.
                if not _wait_or_abort(0.4, self._is_aborted):
                    break
                pdos, mp = self.get_pdo()
                if self._is_aborted():
                    break
                # The caller may retry capability reads after confirmed entry.
                return True, pdos, mp, all_lines
            if self.pdm_opened and not probed_ack and low and all(line == "ok" for line in low):
                probed_ack = True
                self.log_cb("entry pd 仅收到命令确认，读取一次当前 PDO")
                pdos, mp = self.get_pdo(retries=1)
                if self._is_aborted():
                    break
                if pdos:
                    return True, pdos, mp, all_lines
            if attempt + 1 < retries:
                self.log_cb("entry pd 未收到 CC 接入或有效 PDO，等待重试")
                if not _wait_or_abort(retry_after - time.monotonic(), self._is_aborted):
                    break
        return False, [], 0, all_lines

    def get_pdo(self, *, retries=8):
        if not self.pdm_opened:
            self.log_cb(">> pd pdo (跳过: PDM 未打开)")
            return [], 0
        self.log_cb(">> pd pdo")
        pdos, mp = [], 0
        for attempt in range(retries):
            if self._is_aborted():
                return [], 0
            lines, _ = self.send_cmd("pd pdo", 0, 2.0, settle=0.5,
                                     stop_on=["Fixed:", "PPS:", "EPR:", "AVS:"])
            for l in lines:
                self.log_cb("<< %s" % l)
            pdos, mp = self.parse_pdos(lines)
            if pdos:
                break
            if any("max power 0w" in l.lower() for l in lines):
                self.log_cb("充电器无 PDO (max power 0W), 停止重试")
                break
            if attempt + 1 < retries and not _wait_or_abort(0.03, self._is_aborted):
                return [], 0
        return pdos, mp

    def request_fixed(self, pos, cur_ma):
        """请求固定电压档。返回 (ok, mv, ma, err_code)。

        err_code: 0=成功或无非错误行; 其他为 KM003C 回显的 req error 码
        (实测: -2=无效 ObjectPosition, 1=间歇性失败)。
        """
        cmd = "pd req=%d,cur=%d" % (pos, cur_ma)
        self.log_cb(">> %s" % cmd)
        for attempt in range(2):
            lines, _ = self.send_cmd(cmd, 0, 4.0, settle=0.4, stop_on=["req", "error"])
            for l in lines:
                self.log_cb("<< %s" % l)
            ok, mv, ma = self._parse_req(lines)
            if ok:
                return ok, mv, ma, self._last_req_err
            if attempt == 0:
                self.log_cb("诱骗失败, 0.3s 后重试...")
                time.sleep(0.3)
        return ok, mv, ma, self._last_req_err

    def request_pps(self, pos, volt_mv, cur_ma):
        cmd = "pd req=%d,volt=%d,cur=%d" % (pos, volt_mv, cur_ma)
        self.log_cb(">> %s" % cmd)
        for attempt in range(2):
            lines, _ = self.send_cmd(cmd, 0, 4.0, settle=0.4, stop_on=["req", "error"])
            for l in lines:
                self.log_cb("<< %s" % l)
            ok, mv, ma = self._parse_req(lines)
            if ok:
                return ok, mv, ma, self._last_req_err
            if attempt == 0:
                self.log_cb("PPS诱骗失败, 0.3s 后重试...")
                time.sleep(0.3)
        return ok, mv, ma, self._last_req_err

    def status(self):
        self.log_cb(">> pd status")
        lines, _ = self.send_cmd("pd status", 0, 1.5, settle=0.3)
        for l in lines:
            self.log_cb("<< %s" % l)
        mv, ma = km003c.parse_status(lines) or (0, 0)
        return mv, ma, lines

    def reset(self):
        lines = self._send_and_log("reset", 0, 1.5)
        self.pdm_opened = False
        return lines

    # ---- QC2.0/3.0 ----

    def entry_qc(self):
        lines = self._send_and_log("entry qc", 0, 4.0, settle=0.5, stop_on=["ok", "error"])
        ok, err = self._parse_qc_response(lines)
        if not ok:
            self.log_cb("entry_qc 失败: %s" % err)
        return ok, lines

    def qc_request(self, voltage_v):
        cmd = "qc %dV" % int(voltage_v)
        self.log_cb(">> %s" % cmd)
        # QC 20V需要稍长超时(充电器调压慢), 优化: 缩短settle和timeout
        timeout = 4.0 if int(voltage_v) >= 20 else 3.0
        lines, _ = self.send_cmd(cmd, 0, timeout, settle=0.2, stop_on=["ready", "error"])
        for l in lines:
            self.log_cb("<< %s" % l)
        ok, err = self._parse_qc_response(lines)
        if not ok:
            self.log_cb("qc_request(%dV) 失败: %s" % (voltage_v, err))
        return ok, lines

    def qc3_set_voltage(self, voltage_mv):
        cmd = "qc3 volt=%d" % int(voltage_mv)
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 4.0, settle=0.5, stop_on=["ready", "error"])
        for l in lines:
            self.log_cb("<< %s" % l)
        ok, err = self._parse_qc_response(lines)
        if not ok:
            self.log_cb("qc3_set_voltage(%dmV) 失败: %s" % (voltage_mv, err))
        return ok, lines

    def qc3_inc(self, steps=1):
        cmd = "qc3 inc=%d" % int(steps)
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 2.0, settle=0.3, stop_on=["ready", "error"])
        for l in lines:
            self.log_cb("<< %s" % l)
        ok, _ = self._parse_qc_response(lines)
        return ok, lines

    def qc3_dec(self, steps=1):
        cmd = "qc3 dec=%d" % int(steps)
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 2.0, settle=0.3, stop_on=["ready", "error"])
        for l in lines:
            self.log_cb("<< %s" % l)
        ok, _ = self._parse_qc_response(lines)
        return ok, lines

    # ---- UFCS ----

    def entry_ufcs(self):
        lines = self._send_and_log("entry ufcs", 0, 4.0, settle=1.0, stop_on=["ok", "error"])
        ok, err = self._parse_qc_response(lines)
        if not ok:
            self.log_cb("entry_ufcs 失败: %s" % err)
        return ok, lines

    def ufcs_get_pdo(self):
        self.log_cb(">> ufcs pdo")
        parsed = []
        total_power = 0
        lines = []
        for attempt in range(3):
            lines, raw = self.send_cmd("ufcs pdo", 0, 4.0, settle=1.0,
                                       stop_on=["ready", "error", "output", "capabilities", "num"])
            _dlog("ufcs_get_pdo attempt %d: lines=%s raw=%r" % (
                attempt + 1, lines, raw[:300] if raw else b""))
            for l in lines:
                self.log_cb("<< %s" % l)
            ok, err = self._parse_qc_response(lines)
            if not ok:
                self.log_cb("ufcs_get_pdo attempt %d 失败: %s" % (attempt + 1, err))
                if attempt < 2:
                    time.sleep(0.5)
                    continue
                return ok, lines, [], 0
            total_power = 0
            for l in lines:
                m = re.match(r'maw\s+power\s+([\d.]+)\s*W', l, re.I)
                if m:
                    total_power = float(m.group(1))
                    break
            parsed = []
            for l in lines:
                p = self._parse_ufcs_pdo_line(l)
                if p:
                    parsed.append(p)
            if parsed:
                break
            self.log_cb("ufcs_get_pdo: 命令成功但未解析到PDO (lines=%s)，重试..." % (
                lines[:5] if lines else []))
            if attempt < 2:
                time.sleep(0.5)
        if not parsed:
            # 3 次尝试均成功但未解析到 PDO: 判定失败, 避免调用方误判协商成功
            self.log_cb("ufcs_get_pdo: 3次尝试均未解析到 PDO, 判定失败")
            return False, lines, [], 0
        return True, lines, parsed, total_power

    @staticmethod
    def _parse_ufcs_pdo_line(line):
        return km003c.parse_ufcs_pdo_line(line)

    def ufcs_request(self, pos, volt_mv, cur_ma):
        cmd = "ufcs req=%d,volt=%d,cur=%d" % (int(pos), int(volt_mv), int(cur_ma))
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 4.0, settle=0.5, stop_on=["ready", "error"])
        for l in lines:
            self.log_cb("<< %s" % l)
        ok, err = self._parse_qc_response(lines)
        if not ok:
            self.log_cb("ufcs_request(pos=%d,volt=%dmV,cur=%dmA) 失败: %s" % (
                pos, volt_mv, cur_ma, err))
        return ok, lines

    # ---- FCP ----

    def entry_fcp(self, retries=3):
        """进入 FCP 协议: 先 pdm set type=1,em=0 (FCP 必须用 type=1!), 再 entry fcp"""
        all_lines = []
        for attempt in range(retries):
            # 修复166续77 (#38): 同 entry_pd, 重试间隙响应停止
            if self._is_aborted():
                self.log_cb("entry fcp: 已取消 (测试停止)")
                return False, all_lines
            self.log_cb(">> entry fcp (尝试 %d/%d)" % (attempt + 1, retries))
            # FCP 必须使用 pdm_type=1
            self._send_and_log("pdm set type=1,em=0", 0, 1.5)
            time.sleep(0.15)
            lines, _ = self.send_cmd("entry fcp", 0, 8.0, settle=1.0,
                                     stop_on=["ok", "error", "ready", "attach"])
            all_lines.extend(lines)
            for l in lines:
                self.log_cb("<< %s" % l)
            clean = self.strip_async(lines)
            ok, err = self._parse_qc_response(clean)
            if ok:
                return True, all_lines
            if any("busy" in l.lower() for l in lines) and attempt < retries - 1:
                self.log_cb("entry_fcp: 设备busy, 等待0.5s后重试")
                time.sleep(0.5)
                continue
            self.log_cb("entry_fcp 失败(尝试 %d): %s" % (attempt + 1, err))
            if attempt < retries - 1:
                time.sleep(1.0)
        return False, all_lines

    def fcp_request(self, voltage_v):
        """FCP 电压请求: fcp <voltage>V (如 fcp 9V, fcp 12V)"""
        cmd = "fcp %dV" % int(voltage_v)
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 6.0, settle=0.6, stop_on=["ready", "error", "req"])
        for l in lines:
            self.log_cb("<< %s" % l)
        return lines

    # ---- SCP ----

    def entry_scp(self, retries=3):
        """进入 SCP 协议: 先 pdm set type=0,em=0, 再 entry scp"""
        all_lines = []
        for attempt in range(retries):
            self.log_cb(">> entry scp (尝试 %d/%d)" % (attempt + 1, retries))
            self._send_and_log("pdm set type=0,em=0", 0, 1.5)
            time.sleep(0.15)
            lines, _ = self.send_cmd("entry scp", 0, 8.0, settle=1.0,
                                     stop_on=["ok", "error", "ready", "attach"])
            all_lines.extend(lines)
            for l in lines:
                self.log_cb("<< %s" % l)
            clean = self.strip_async(lines)
            ok, err = self._parse_qc_response(clean)
            if ok:
                return True, all_lines
            if any("busy" in l.lower() for l in lines) and attempt < retries - 1:
                self.log_cb("entry_scp: 设备busy, 等待0.5s后重试")
                time.sleep(0.5)
                continue
            self.log_cb("entry_scp 失败(尝试 %d): %s" % (attempt + 1, err))
            if attempt < retries - 1:
                time.sleep(1.0)
        return False, all_lines

    def scp_request(self, volt_mv, cur_ma):
        """SCP 电压/电流请求: scp volt=<mV>,cur=<mA> (如 scp volt=11000,cur=5000)"""
        cmd = "scp volt=%d,cur=%d" % (int(volt_mv), int(cur_ma))
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 6.0, settle=0.6, stop_on=["ready", "error", "req", "scp"])
        for l in lines:
            self.log_cb("<< %s" % l)
        return lines

    def scp_status(self):
        """查询 SCP 状态: scp status"""
        self.log_cb(">> scp status")
        lines, _ = self.send_cmd("scp status", 0, 2.0, settle=0.4)
        for l in lines:
            self.log_cb("<< %s" % l)
        return lines

    # ---- AFC ----

    def entry_afc(self, retries=3):
        """进入 AFC 协议: 先 pdm set type=0,em=0, 再 entry afc"""
        all_lines = []
        for attempt in range(retries):
            self.log_cb(">> entry afc (尝试 %d/%d)" % (attempt + 1, retries))
            self._send_and_log("pdm set type=0,em=0", 0, 1.5)
            time.sleep(0.15)
            lines, _ = self.send_cmd("entry afc", 0, 8.0, settle=1.0,
                                     stop_on=["ok", "error", "ready", "attach"])
            all_lines.extend(lines)
            for l in lines:
                self.log_cb("<< %s" % l)
            clean = self.strip_async(lines)
            ok, err = self._parse_qc_response(clean)
            if ok:
                return True, all_lines
            if any("busy" in l.lower() for l in lines) and attempt < retries - 1:
                self.log_cb("entry_afc: 设备busy, 等待0.5s后重试")
                time.sleep(0.5)
                continue
            self.log_cb("entry_afc 失败(尝试 %d): %s" % (attempt + 1, err))
            if attempt < retries - 1:
                time.sleep(1.0)
        return False, all_lines

    def afc_request(self, voltage_v):
        """AFC 电压请求: afc <voltage>V (如 afc 9V, afc 12V)"""
        cmd = "afc %dV" % int(voltage_v)
        self.log_cb(">> %s" % cmd)
        lines, _ = self.send_cmd(cmd, 0, 6.0, settle=0.6, stop_on=["ready", "error", "req"])
        for l in lines:
            self.log_cb("<< %s" % l)
        return lines

    @classmethod
    def strip_async(cls, lines):
        """过滤 KM003C 异步状态行 (busy/cc disconnect/cc attach 等), 返回干净行列表。"""
        return [l for l in lines if l.strip().lower() not in cls.ASYNC_LINES]

    def _parse_req(self, lines):
        self._last_req_err = 0
        for l in lines:
            m = re.search(r"req error\s*(-?\d+)", l, re.IGNORECASE)
            if m:
                self._last_req_err = int(m.group(1))
        req_mv, req_ma, req_ok = 0, 0, False
        ready_mv, ready_ma, ready_ok = 0, 0, False
        for l in lines:
            m = re.search(r"req:(\d+)mV,(\d+)mA", l, re.IGNORECASE)
            if m:
                req_mv, req_ma, req_ok = int(m.group(1)), int(m.group(2)), True
                continue
            m = re.search(r"ready:(\d+)mV,(\d+)mA", l, re.IGNORECASE)
            if m:
                ready_mv, ready_ma, ready_ok = int(m.group(1)), int(m.group(2)), True
            # 注: 不再接受不含参数的宽松 ready 匹配, 避免状态行误判为协商成功 (P1)
        if any("error" in l.lower() for l in lines):
            return False, 0, 0
        if req_ok:
            return True, req_mv, req_ma
        if ready_ok:
            return True, ready_mv, ready_ma
        return False, 0, 0

    def _parse_qc_response(self, lines):
        if not lines:
            return False, "无响应 (设备可能未连接或命令未执行)"
        for l in lines:
            low = l.lower()
            if "error" in low or "fail" in low or "disconnect" in low:
                return False, "命令失败: %s" % l
        return True, None

    @staticmethod
    def parse_ready_mv(lines):
        return km003c.parse_ready_mv(lines)

    @staticmethod
    def parse_pdos(lines):
        return km003c.parse_pdos(lines)

    @staticmethod
    def find_fixed_pdo(pdos, voltage_v):
        return km003c.find_fixed_pdo(pdos, voltage_v)

    @staticmethod
    def find_pps_pdo(pdos, voltage_v):
        return km003c.find_pps_pdo(pdos, voltage_v)


class PDDecoy:
    """KM003C PD/QC/UFCS/FCP/SCP/AFC 诱骗器驱动"""

    VOLTAGE_MIN = 5.0
    VOLTAGE_MAX = 48.0
    EPR_VOLTAGE_THRESHOLD = 20.0
    EM_SPR = 1
    EM_EPR = 2
    DEFAULT_CUR_MA = 3000
    # 修复166续76 (backlog #37): 电压设置缓存有效期窗口 (秒) — 连接不断而充电器自行
    # 保护跌压时, 永久有效的缓存会让 set_voltage 命中缓存、电压永不重设;
    # 距最近一次缓存写入超过该窗口即视为失同步, 走完整设置路径。
    VOLTAGE_CACHE_TTL_S = 30.0
    NO_LOAD_VBUS_THRESHOLD_V = 0.8
    NO_LOAD_CC_TIMEOUT_S = 15.0
    NO_LOAD_CC_SAMPLE_INTERVAL_S = 0.5
    NO_LOAD_CC_STABLE_SAMPLES = 3
    PROTOCOL_PD = 'pd'
    PROTOCOL_QC = 'qc'
    PROTOCOL_UFCS = 'ufcs'
    PROTOCOL_FCP = 'fcp'
    PROTOCOL_SCP = 'scp'
    PROTOCOL_AFC = 'afc'

    # 协议定义: entry 命令名 + pdm_type (FCP 必须用 type=1!)
    PROTO_DEFS = {
        'PD':   {'entry': 'pd',   'pdm_type': 0},
        'QC':   {'entry': 'qc',   'pdm_type': 0},
        'UFCS': {'entry': 'ufcs', 'pdm_type': 0},
        'FCP':  {'entry': 'fcp',  'pdm_type': 1},   # FCP 必须用 type=1!
        'SCP':  {'entry': 'scp',  'pdm_type': 0},
        'AFC':  {'entry': 'afc',  'pdm_type': 0},
    }

    # 支持的协议列表 (小写常量 -> 大写 PROTO_DEFS key)
    _PROTO_KEY_MAP = {
        'pd': 'PD', 'qc': 'QC', 'ufcs': 'UFCS',
        'fcp': 'FCP', 'scp': 'SCP', 'afc': 'AFC',
    }

    def __init__(self):
        self._drv = _KM003CDriver(log_cb=_dlog, on_connection_lost=self._connection_lost)
        self.connected = False
        self._connected = False
        self.port = None
        self._voltage = 0.0
        self._pdos = []
        self._max_power = 0
        self._pdm_ready = False
        self._last_em = 0
        self._lock = threading.RLock()
        self._current_protocol = self.PROTOCOL_PD
        self._pdo_imax_hist = {}  # {电压: 历史最大imax} 降级模式检测基准
        self._pos_map = {}  # {电压V: 固件ObjectPosition} EPR偏移修正缓存, 协商成功后失效

    @property
    def connection_error(self):
        """Original transport failure, retained until a new serial session opens."""
        return getattr(self._drv, 'connection_error', None)

    def _connection_lost(self, error):
        with self._lock:
            # A delayed notification must not invalidate a freshly opened session.
            if self._drv.connection_error is not error:
                return
            self.connected = self._connected = False
            self._pdm_ready = False
            self._pdos = []
            self._max_power = 0
            self._voltage = 0.0
            self._last_em = 0
            self._pdo_imax_hist = {}
            self._pos_map = {}

    def probe_connection(self, timeout=0.5):
        """Check the current OS serial handle; None means the session was busy.

        No protocol command is sent and firmware responsiveness is not implied.
        One budget covers both the facade lock and the serial lock.
        """
        try:
            budget = float(timeout)
        except (TypeError, ValueError, OverflowError):
            return False
        if not math.isfinite(budget) or budget <= 0:
            return False
        deadline = time.monotonic() + budget
        if not self._lock.acquire(timeout=budget):
            return None
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            return self._drv.probe_connection(timeout=remaining)
        finally:
            self._lock.release()

    # ---- 修复166续77 (backlog #38): 让出式停止的门面委托 ----
    # abort 标志在底层 _KM003CDriver (send_cmd/entry_* 长等待点所在地);
    # test_engine 只接触 PDDecoy 门面实例, 经此两方法透传。
    def abort(self):
        self._drv.abort()

    def clear_abort(self):
        self._drv.clear_abort()

    # ---- 修复166续76 (backlog #37): 带时间戳的电压缓存 ----
    # _voltage 改为 property: 每次写入自动打 time.monotonic() 时间戳 (_voltage_ts),
    # 无需逐一改动全部写入点 (connect/disconnect/reset/set_protocol/各 set_voltage_*
    # 成功写入, 以及 test_engine/bp_pd 直接赋值 self.pd._voltage 的外部写入均自动覆盖)。
    # 锁语义不变: property 不引入新锁, 值与时间戳的成对读写仍全部发生在既有
    # self._lock (RLock) 临界区内, 与原裸属性一致, 不产生新的竞态窗口。
    @property
    def _voltage(self):
        return self._voltage_value

    @_voltage.setter
    def _voltage(self, value):
        self._voltage_value = value
        self._voltage_ts = time.monotonic()

    def connect(self, port=None):
        with self._lock:
            _dlog("=" * 60)
            _dlog("PD.connect START port=%s, 当前状态 connected=%s drv.is_connected=%s" % (
                port, self.connected, self._drv.is_connected()))
            if not serial:
                _dlog("PD.connect FAIL: pyserial 未安装")
                self.connected = False
                self._connected = False
                self.port = None
                return False, "缺少 pyserial 库, 请安装: pip install pyserial"
            port = port or self.port
            if not port:
                _dlog("PD.connect: port=None, 开始自动检测")
                port = _KM003CDriver.find_port()
                if not port:
                    all_ports = _KM003CDriver.list_ports()
                    _dlog("PD.connect: 未找到 POWER-Z, 当前所有串口: %s" % all_ports)
                    # 复位连接状态: 防止此前已连接时残留 True, 上层误判仍连接
                    self.connected = False
                    self._connected = False
                    self.port = None
                    return False, "未找到 POWER-Z (KM003C) 设备, 请检查 USB 连接"
                _dlog("PD.connect: 自动检测到端口 %s" % port)
            if self._drv.is_connected():
                _dlog("PD.connect: 旧串口仍开着, 先调用 _drv.close(wait=True)")
                try:
                    self._drv.close(wait=True)
                except Exception as e:
                    _dlog("PD.connect: 旧串口关闭异常: %s\n%s" % (e, traceback.format_exc()))
            else:
                self._drv.wait_close(timeout=8.0)
            try:
                _dlog("PD.connect: 调用 _drv.connect(%s)" % port)
                self._drv.connect(port)
                self.connected = True
                self._connected = True
                self.port = port
                self._pdm_ready = False
                self._pdos = []
                self._voltage = 0.0
                self._last_em = 0
                self._pdo_imax_hist = {}  # 重连可能更换充电器, 重置降级检测基准
                _dlog("PD.connect END OK, port=%s" % port)
                return True, "KM003C 已连接 (%s)" % port
            except Exception as e:
                self.connected = False
                self._connected = False
                err_str = str(e)
                _dlog("PD.connect END FAIL: %s: %s\n%s" % (type(e).__name__, e, traceback.format_exc()))
                if 'PermissionError' in type(e).__name__ or 'denied' in err_str.lower() or '拒绝' in err_str:
                    return False, "串口 %s 被占用，请等待几秒后重试或重新拔插 KM003C" % port
                return False, "连接失败: %s" % e

    def disconnect(self, wait=False):
        with self._lock:
            success = True
            try:
                if self._drv.is_connected() or getattr(self._drv, 'ser', None) is not None:
                    success = self._drv.close(wait=wait)
                elif wait:
                    success = self._drv.wait_close(timeout=8.0)
            except Exception as exc:
                _dlog('PD disconnect failed: %s' % exc)
                success = False
            finally:
                self.connected = self._connected = False
                self.port = None
                self._pdm_ready = False
                self._pdos = []
                self._voltage = 0.0
                self._current_protocol = self.PROTOCOL_PD
                self._last_em = 0
            return success

    def _firmware_frozen(self):
        """KM003C 固件卡死检测: pd status 完全无响应 (0字节) 判为卡死。

        卡死指纹 (2026-08-11 实机事故): 串口命令壳存活 (pdm open/close 有应答),
        但 PD 引擎对 pd status/entry pd/reset 全部 0 字节响应;
        正常固件 pd status 必回状态行 (ready:xxxmV,xxxmA 等)。
        用于区分"固件卡死"与"CC未连接": 前者误导用户排查接线,
        实际需拔插 USB 断电复位 (communicaton.md 修复63/64)。
        """
        try:
            lines, _ = self._drv.send_cmd('pd status', 0, 1.5, settle=0.3)
        except Exception:
            return True
        return not lines

    def _ensure_pdm_ready(self, target_voltage=None, force=False):
        """确保 PDM 就绪并完成 PD 协商。

        官方协议完整序列 (匹配 KM003C 官方文档):
          1. reset        - 复位协议触发, 恢复至 pdm open 初始状态
          2. close_pdm -> open_pdm - 启动协议触发模块
          3. set_pd(type, em, sink) - 配置PD协议 (三参数: type/em/sink)
          4. entry_pd     - 进入PD协议触发; 返回 ready 代表握手成功
          5. (get_pdo)    - 读取 PDO 列表 (entry 未附带时补充读取)
        """
        need_em = 2 if (target_voltage is not None and target_voltage > 20.0) else 1
        _t0 = time.time()  # 修复81: 协商序列计时起点 (定位首次上电/AC切换 5V 慢)
        if force:
            self._pdm_ready = False
            self._pdos = []
        if self._pdm_ready and self._pdos:
            if self._last_em == need_em:
                return True, None
            if self._last_em == 2 and need_em == 1:
                return True, None
            if self._last_em == 1 and need_em == 2:
                self._pdm_ready = False
                self._pdos = []
        if not self._pdm_ready:
            _dlog("=" * 50)
            _dlog("_ensure_pdm_ready: 开始PD协商序列 (target=%.1fV, need_em=%d, force=%s)" % (
                target_voltage if target_voltage else 0, need_em, force))
            if self._drv.pdm_opened:
                # PDM已打开, 只需切换em参数并重新entry
                # 不执行close_pdm! close会触发CC disconnect导致充电器重置到3A降级模式,
                # 28V EPR PDO丢失 (7/7成功时PDM全新未打开, close是空操作;
                # 多次协商后PDM已打开, close触发真实PD detach → 充电器不广播EPR PDO)
                _dlog("_ensure_pdm_ready: PDM已打开, 跳过close/open, 直接切换em=%d" % need_em)
            else:
                # PDM未打开(首次协商), 直接open_pdm启动协议触发模块
                # 跳过close_pdm: PDM未打开时close是空操作且会触发CC disconnect,
                # 导致充电器重置到3A降级模式, 28V EPR PDO丢失
                # 注意: 不执行reset! reset会触发cc disconnect且47%概率无响应,
                # 破坏PD链路稳定性(7/7成功序列无reset, 7/19加reset后全部失败)
                _dlog("_ensure_pdm_ready: [1/3] open_pdm (跳过close避免CC disconnect)")
                ok, open_lines = self._drv.open_pdm()
                _dlog("_ensure_pdm_ready: open_pdm 响应: %s (ok=%s)" % (
                    open_lines[:5] if open_lines else "(无响应)", ok))
                if not ok:
                    _dlog("_ensure_pdm_ready: pdm open 失败! 响应: %s" % (
                        open_lines if open_lines else "(无响应)"))
                    return False, "pdm open 失败"
                time.sleep(0.15)
        # [2/3] set_pd - 配置PD协议 (type/em 双参数, 兼容7/7成功格式)
        _dlog("_ensure_pdm_ready: [2/3] set_pd type=0,em=%d" % need_em)
        if need_em >= 2:  # EPR mode needs sink=1 (5A PPS)
            set_lines = self._drv.set_pd(0, need_em, sink=1)
        else:
            set_lines = self._drv.set_pd(0, need_em)
        _dlog("_ensure_pdm_ready: set_pd 响应: %s" % (
            set_lines[:3] if set_lines else "(无响应)"))
        if need_em >= 2:
            time.sleep(1.0)  # EPR mode switch needs longer settle
        else:
            time.sleep(0.2)
        # [3/3] entry_pd - 进入PD协议触发; 返回 ready 代表握手成功
        _dlog("_ensure_pdm_ready: [3/3] entry_pd (retries=3)")
        _t_entry = time.time()
        ok, pdos, mp, entry_lines = self._drv.entry_pd(retries=3)
        _dlog("_ensure_pdm_ready: entry_pd 耗时 %.2fs, 结果 ok=%s, PDO数=%d, max_power=%dW" % (
            time.time() - _t_entry, ok, len(pdos) if pdos else 0, mp))
        _dlog("_ensure_pdm_ready: entry_pd 完整响应(%d行): %s" % (
            len(entry_lines), entry_lines[:10] if entry_lines else "(无响应)"))
        if self._drv._is_aborted():
            return False, "PD 协商已取消"
        if not ok and not pdos:
            _dlog("_ensure_pdm_ready: PD协商失败! 完整响应: %s" % (
                entry_lines if entry_lines else "(无响应)"))
            # 卡死指纹区分: entry_pd 全空响应且 pd status 也 0 字节 → 固件卡死,
            # 报明确复位指引, 不再误报 "CC 未连接" 误导接线排查 (修复64)
            if not entry_lines and self._firmware_frozen():
                _dlog("_ensure_pdm_ready: 命中固件卡死指纹 (entry/pd status 均无响应)")
                return False, ("KM003C 固件卡死 (命令无响应)。"
                               "请拔掉 KM003C USB 线和充电器侧 C-to-C 线, "
                               "等待 10 秒后重新插回 (断电复位)")
            if any(_KM003CDriver.PD_CC_DISCONNECT.fullmatch(line) for line in entry_lines):
                return False, "PD 协商失败 (CC 未连接，KM003C 报告 CC 断开)，请检查充电器是否接在 KM003C 输入口"
            return False, "PD 协商失败 (未收到 CC 接入或就绪信号，也未读到有效 PDO)，请检查 DUT 供电和 KM003C 输入端连接"
        if not pdos:
            _dlog("_ensure_pdm_ready: entry_pd未返回PDO, 2s后尝试get_pdo...")
            if not _wait_or_abort(2.0, self._drv._is_aborted):
                return False, "PD 协商已取消"
            pdos, mp = self._drv.get_pdo()
            if self._drv._is_aborted():
                return False, "PD 协商已取消"
            _dlog("_ensure_pdm_ready: get_pdo 结果: PDO数=%d, max_power=%dW" % (
                len(pdos) if pdos else 0, mp))
            if not pdos:
                _dlog("_ensure_pdm_ready: KM003C 报告接入或就绪，但未读到有效 PDO")
                return False, "KM003C 报告接入或就绪，但未读到有效 PDO。请检查 DUT 是否在该端口广播 USB-PD 档位"
        self._pdos = pdos
        self._max_power = mp
        self._pdm_ready = True
        self._last_em = need_em
        self._pos_map = {}  # PDO 列表变化, 清空 pos 修正缓存
        _dlog("_ensure_pdm_ready: PD协商成功! PDO数=%d, max_power=%dW, 协商总耗时 %.2fs" % (
            len(pdos), mp, time.time() - _t0))
        for i, p in enumerate(pdos[:5], 1):
            _dlog("_ensure_pdm_ready: PDO#%d: %s" % (i, p))
        if need_em >= 2:
            # EPR 协商完成后充电器链路需稳定时间: 实测协商后立即请求 EPR 档
            # (28V→36V 切换 73ms 间隔) 会 req error 1 瞬态失败, 稳定后同切换成功
            time.sleep(1.5)
            _dlog("_ensure_pdm_ready: EPR 协商完成, 已等待 1.5s 稳定")
        return True, None

    def _request_fixed_auto(self, target_v, display_pos, cur_ma, max_tries=3):
        """请求固定/EPR 电压档, 自动修正 ObjectPosition 偏移。

        实测 (PD3.1 240W 充电器): 充电器宣告 10 个 PDO 但 pd pdo 只显示 9 行
        (第 7 个隐藏), 固件 ObjectPosition 在 EPR 区相对显示序号偏移 +1:
        显示 pos 7/8/9 (28/36/48V) 实际固件 pos 为 8/9/10, 直接按显示 pos 请求
        会输出错误档位 (请求36V→28V) 或 req error -2 (请求28V)。
        策略: 先按显示 pos 请求, 回显电压与目标不符时用回显电压反推偏移修正;
        req error -2 (无效pos) 时向 +1 方向搜索。修正结果缓存, 后续请求零试错。
        另外实测: EPR 协商完成后立即请求 EPR 档会 req error 1 瞬态失败
        (链路稳定后同请求成功), 故 err==1 时按 0.5/2/5s 退避重试。
        返回 (ok, mv, ma)。
        """
        mv_target = int(target_v * 1000)
        cached = self._pos_map.get(target_v)
        if cached:
            ok, mv, ma, _ = self._drv.request_fixed(cached, cur_ma)
            if ok and abs(mv - mv_target) < 500:
                return True, mv, ma
        for attempt in range(max_tries):
            pos = display_pos
            tried = set()
            while True:
                # pos 上界: 固件对超界 pos 持续回 -2 时防止无限递增死循环
                # (EPR 隐藏 PDO 偏移最多 +1, 留 +2 余量)
                if pos < 1 or pos > len(self._pdos) + 2 or pos in tried:
                    break
                tried.add(pos)
                ok, mv, ma, err = self._drv.request_fixed(pos, cur_ma)
                if not ok:
                    if err == -2:
                        pos += 1  # 无效 ObjectPosition: 向 +1 搜索隐藏 PDO 后的档位
                        continue
                    break  # err==1 或未知: pos 已正确, 退出搜索进入退避重试
                if abs(mv - mv_target) < 500:
                    self._pos_map[target_v] = pos
                    return True, mv, ma
                # 回显电压 ≠ 目标: 偏移量 = 当前 pos - 回显电压对应的显示 pos
                p_prime = next((p["pos"] for p in self._pdos
                                if abs(p["vmin"] * 1000 - mv) < 500), None)
                if p_prime:
                    pos = pos + (pos - p_prime)
                else:
                    pos += 1
            if attempt < max_tries - 1:
                delay = (0.5, 2.0, 5.0)[attempt]
                _dlog("PD请求(%.0fV)瞬态失败, %.1fs后重试 (%d/%d)..." % (
                    target_v, delay, attempt + 1, max_tries - 1))
                time.sleep(delay)
        return False, 0, 0

    def set_voltage(self, voltage, force=False, required_current=None, *, request_retries=3):
        # 协议分派与 PD 请求全部纳入同一把锁: 消除锁外读 _current_protocol
        # 与串口请求的竞态 (set_protocol 可并发修改协议状态, 分派到不同分支)
        with self._lock:
            if type(request_retries) is not int or not 0 <= request_retries <= 3:
                return None, 'PD请求重试次数必须是0~3的整数'
            if self._current_protocol == self.PROTOCOL_QC:
                v = float(voltage)
                if v in [5, 9, 12, 20]:
                    return self.set_voltage_qc(v)
                return self.set_voltage_qc3(int(v * 1000))
            elif self._current_protocol == self.PROTOCOL_UFCS:
                return 0, 'UFCS请使用 set_voltage_ufcs() 方法'
            elif self._current_protocol == self.PROTOCOL_FCP:
                return 0, 'FCP请使用 set_voltage_fcp() 方法'
            elif self._current_protocol == self.PROTOCOL_SCP:
                return 0, 'SCP请使用 set_voltage_scp() 方法'
            elif self._current_protocol == self.PROTOCOL_AFC:
                return 0, 'AFC请使用 set_voltage_afc() 方法'

            v = float(voltage)
            if v < self.VOLTAGE_MIN or v > self.VOLTAGE_MAX:
                return None, "电压 %.1fV 超出范围 (%.0f~%.0fV)" % (v, self.VOLTAGE_MIN, self.VOLTAGE_MAX)

            if not self.connected:
                return None, "KM003C 未连接"
            if required_current is not None and not _positive_pd_number(required_current):
                return None, 'PD所需电流必须为有限正数'
            # required_current is the test load, not the PD contract current.
            # Refresh/select an actual PDO without clamping or rejecting the load.
            if required_current is None and not force and abs(self._voltage - v) < 0.01 and self._voltage > 0:
                # 修复166续76 (backlog #37): 缓存命中前校验 30s 有效期窗 —
                # 超窗视为缓存失同步 (如充电器自行保护跌压而连接未断), 落入完整设置路径;
                # 成功重设后 _voltage 写入会重新打时间戳 (property setter)
                if time.monotonic() - self._voltage_ts >= self.VOLTAGE_CACHE_TTL_S:
                    _dlog("set_voltage: 缓存电压%.2fV 已超%.0fs有效期窗, 走完整设置路径重设" % (
                        v, self.VOLTAGE_CACHE_TTL_S))
                else:
                    return int(self._voltage * 1000), None

            if required_current is not None and (not self._pdos or not self._drv.pdm_opened):
                # A closed/unknown PDM session cannot certify cached capabilities.
                self._pdm_ready = False
                self._pdos = []
            ok, err = self._ensure_pdm_ready(target_voltage=v, force=force)
            if not ok:
                return None, err

            selected = None
            if required_current is not None:
                selected, err = _select_test_pdo(self._pdos, v, required_current)
                if err:
                    return None, err
            if required_current is not None:
                pdo = selected if selected['type'] in ('Fixed', 'EPR') else None
            else:
                pdo = _KM003CDriver.find_fixed_pdo(self._pdos, v)
            if pdo:
                # 降级模式检测: 充电器 CC disconnect 后可能重置到降级档(如100W: 20V/5A→3A, EPR丢失)。
                # 用同会话历史最大 imax 对比判定, 避免硬编码5A阈值误判原生小功率充电器(如65W: 20V/3.25A为正常满配)
                _imax_now = pdo.get("imax", 0)
                _imax_hist = self._pdo_imax_hist.get(v, 0)
                if v >= 20.0 and _imax_hist > 0 and _imax_now < _imax_hist - 0.1:
                    _dlog("PDO电流声明变化: %.0fV/%.1fA (历史%.1fA)，按当前PDO协商，测试负载不变" % (
                        v, _imax_now, _imax_hist))
                if _imax_now > _imax_hist:
                    self._pdo_imax_hist[v] = _imax_now
                cur_ma = int(pdo["imax"] * 1000)
                if required_current is not None and required_current > cur_ma / 1000:
                    _dlog('PD%gV协商电流%gA，测试负载%gA超过PDO声明，保留测试设定' % (
                        v, cur_ma / 1000, required_current))
                if required_current is not None:
                    # A voltage-only position cache may identify a weaker PDO.
                    self._pos_map.pop(v, None)
                # 自动修正 ObjectPosition 偏移 (EPR 区实测 +1), 失败时重试
                if request_retries == 0:
                    ok, mv, ma = self._request_fixed_auto(v, pdo["pos"], cur_ma, max_tries=1)
                else:
                    ok, mv, ma = self._request_fixed_auto(v, pdo["pos"], cur_ma)
                if not ok:
                    # 重试最多3次, 每次间隔2秒
                    for retry in range(request_retries):
                        _dlog("PD请求失败(Fixed #%d %.0fV), 等待2秒后重试 (%d/3)..." % (
                            pdo["pos"], v, retry + 1))
                        time.sleep(2.0)
                        ok, mv, ma = self._request_fixed_auto(v, pdo["pos"], cur_ma)
                        if ok:
                            break
                if ok:
                    if required_current is not None:
                        err = _pd_current_echo_error(v, min(required_current, cur_ma / 1000), ma)
                        if err:
                            self._pos_map.pop(v, None)
                            return None, err
                    self._voltage = v
                    return mv, None
                return None, "Fixed PDO #%d (%.0fV) 请求失败" % (pdo["pos"], v)

            pdo = selected if required_current is not None else _KM003CDriver.find_pps_pdo(self._pdos, v)
            if pdo:
                cur_ma = int(pdo["imax"] * 1000)
                if required_current is not None and required_current > cur_ma / 1000:
                    _dlog('PPS%gV协商电流%gA，测试负载%gA超过PDO声明，保留测试设定' % (
                        v, cur_ma / 1000, required_current))
                # PPS PDO请求可能间歇性失败, 添加重试
                ok, mv, ma, _ = self._drv.request_pps(pdo["pos"], int(v * 1000), cur_ma)
                if not ok:
                    # 重试最多3次, 每次间隔2秒
                    for retry in range(request_retries):
                        _dlog("PD请求失败(PPS #%d %.0fV), 等待2秒后重试 (%d/3)..." % (
                            pdo["pos"], v, retry + 1))
                        time.sleep(2.0)
                        ok, mv, ma, _ = self._drv.request_pps(pdo["pos"], int(v * 1000), cur_ma)
                        if ok:
                            break
                if ok:
                    if required_current is not None:
                        err = _pd_current_echo_error(v, min(required_current, cur_ma / 1000), ma)
                        if err:
                            return None, err
                    self._voltage = v
                    return mv, None
                return None, "PPS PDO #%d (%.0fV) 请求失败" % (pdo["pos"], v)

            return None, "充电器 PDO 不支持 %.0fV" % v

    def reset(self):
        with self._lock:
            try:
                if self.connected:
                    self._drv.reset()
            except Exception:
                pass
            self._pdm_ready = False
            self._pdos = []
            self._voltage = 0.0
            self._current_protocol = self.PROTOCOL_PD

    def reset_checked(self):
        """Reset and independently confirm default VBUS, without inventing ACK.

        KM003C's documented reset command restores the PDM initial state and
        does not specify an acknowledgement. Both serial reads use the existing
        1.5 second timeout; an absent/invalid status is never a confirmed reset.
        The caller must clear its own cancellation flag before cleanup begins.
        """
        with self._lock:
            if not self.connected:
                return False, 'KM003C 未连接，无法核验复位输出'
            try:
                lines = self._drv.reset()
                errors = [line for line in lines
                          if re.search(r'\b(?:error|failed|failure)\b', line, re.I)]
                if errors:
                    return False, 'KM003C 复位命令失败: ' + '; '.join(errors[:3])
                _, _, status_lines = self._drv.status()
                measured = km003c.parse_status(status_lines)
                if measured is None:
                    return False, 'KM003C 复位后 status 无有效响应，默认输出尚未确认'
                mv, ma = measured
                if any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in (mv, ma)):
                    return False, 'KM003C 复位后状态包含无效或非有限数值'
                if not 0 <= mv <= 5500 or ma < 0:
                    return False, 'KM003C 复位后仍为 %.3fV，尚未恢复默认输出' % (mv / 1000)
            except Exception as exc:
                return False, 'KM003C 复位核验异常: %s: %s' % (type(exc).__name__, exc)
            self._pdm_ready = False
            self._pdos = []
            self._voltage = 0.0
            self._current_protocol = self.PROTOCOL_PD
            return True, None

    @property
    def current_protocol(self):
        return self._current_protocol

    def _pdm_init(self, proto_key, em=0):
        """完全重置并进入指定协议 (参考代码 _pdm_init)。

        流程: reset -> pdm open -> pdm set type=<pdm_type>,em=<em> -> entry <proto> -> sleep
        QC sleep 1.5s, 其他 sleep 0.8s (实测 QC 过早发命令会被固件吞掉)

        注意: FCP/SCP/AFC 的 entry 方法内部也会发送 pdm set type,
        这里的 set_pd 与 entry 内部的 set 重复但无害 (幂等)。
        FCP 必须使用 pdm_type=1, 这是硬性要求!

        Returns: (ok, error_msg)
        """
        pdm_type = self.PROTO_DEFS.get(proto_key, {}).get("pdm_type", 0)
        # 1. reset
        self._drv.reset()
        time.sleep(0.3)
        # 2. pdm open
        ok, _ = self._drv.open_pdm()
        if not ok:
            return False, "%s协议切换失败: pdm open 失败" % proto_key
        time.sleep(0.25)
        # 3. pdm set type (每个协议都发送; FCP 必须用 type=1)
        self._drv.set_pd(pdm_type, em)
        time.sleep(0.15)
        # 4. entry <proto>
        if proto_key == "QC":
            ok, lines = self._drv.entry_qc()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return False, "QC协议切换失败: %s (可能充电器不支持QC协议)" % err_detail
        elif proto_key == "UFCS":
            ok, lines = self._drv.entry_ufcs()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return False, "UFCS协议切换失败: %s (可能充电器不支持UFCS协议)" % err_detail
        elif proto_key == "FCP":
            ok, lines = self._drv.entry_fcp()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return False, "FCP协议切换失败: %s (可能充电器不支持FCP协议)" % err_detail
        elif proto_key == "SCP":
            ok, lines = self._drv.entry_scp()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return False, "SCP协议切换失败: %s (可能充电器不支持SCP协议)" % err_detail
        elif proto_key == "AFC":
            ok, lines = self._drv.entry_afc()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return False, "AFC协议切换失败: %s (可能充电器不支持AFC协议)" % err_detail
        # QC needs its documented-in-this-driver entry settling interval before
        # the first voltage command; an early command may be acknowledged only.
        time.sleep(1.5 if proto_key == 'QC' else 0.8)
        return True, None

    def set_protocol(self, protocol):
        with self._lock:
            if not self.connected:
                return False, "KM003C 未连接"
            if self._current_protocol == protocol:
                return True, None
            proto_key = self._PROTO_KEY_MAP.get(protocol)
            if not proto_key:
                return False, "不支持的协议: %s" % protocol
            # 清除旧协议状态
            self._pdm_ready = False
            self._pdos = []
            self._max_power = 0
            self._last_em = 0
            self._voltage = 0.0
            if proto_key == "PD":
                # PD: reset 后标记需要重新协商, entry pd 由 _ensure_pdm_ready 处理
                self._drv.reset()
                time.sleep(0.3)
            else:
                # QC/UFCS/FCP/SCP/AFC: 完整 _pdm_init (reset -> pdm open -> set type -> entry)
                ok, err = self._pdm_init(proto_key, em=0)
                if not ok:
                    return False, err
            self._current_protocol = protocol
            return True, None

    def _ensure_protocol_ready(self, entry_fn, label):
        if not self._drv.pdm_opened:
            _dlog("_ensure_%s_ready: PDM未打开, 重新打开PDM并进入%s模式" % (label, label))
            self._drv.close_pdm()
            time.sleep(0.3)
            ok, _ = self._drv.open_pdm()
            if not ok:
                return False, "PDM打开失败"
            time.sleep(0.3)
            ok, _ = entry_fn()
            if not ok:
                return False, "%s模式进入失败" % label
        return True, None

    def _ensure_qc_ready(self):
        return self._ensure_protocol_ready(self._drv.entry_qc, "QC")

    def _ensure_ufcs_ready(self):
        return self._ensure_protocol_ready(self._drv.entry_ufcs, "UFCS")

    def _ensure_fcp_ready(self):
        return self._ensure_protocol_ready(self._drv.entry_fcp, "FCP")

    def _ensure_scp_ready(self):
        return self._ensure_protocol_ready(self._drv.entry_scp, "SCP")

    def _ensure_afc_ready(self):
        return self._ensure_protocol_ready(self._drv.entry_afc, "AFC")

    def _set_verified_voltage(self, request_fn, target_v, label, recover_fn):
        """ACK only authorizes ADC verification; it never supplies a measurement."""
        actual_mv, reason = 0, None
        self._voltage = 0.0
        for attempt in range(2):
            if self._drv._is_aborted():
                return actual_mv, '%s 电压请求已取消' % label
            ok, lines = request_fn()
            errors = [line for line in (lines or [])
                      if any(word in line.lower() for word in ('error', 'fail', 'busy'))]
            if ok and not errors:
                actual_mv, reason = self._wait_measured_voltage(target_v, label)
                if not reason:
                    if self._drv._is_aborted():
                        return actual_mv, '%s 电压请求已取消' % label
                    self._voltage = actual_mv / 1000.0
                    return actual_mv, None
            else:
                reason = '%s 请求%gV失败: %s' % (
                    label, target_v, '; '.join(errors or (lines or [])[:3]) or '无应答')
            if self._drv._is_aborted():
                return actual_mv, '%s 电压请求已取消' % label
            if attempt == 0:
                ok, error = recover_fn()
                if not ok:
                    return actual_mv, '%s 重新握手失败: %s' % (label, error)
        return actual_mv, reason

    def set_voltage_qc(self, voltage_v):
        v = float(voltage_v)
        if v not in [5, 9, 12, 20]:
            return 0, "QC2.0 仅支持 5/9/12/20V"
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接"
            if self._current_protocol != self.PROTOCOL_QC:
                ok, err = self.set_protocol(self.PROTOCOL_QC)
                if not ok:
                    return 0, err
            ok, err = self._ensure_qc_ready()
            if not ok:
                return 0, err
            actual_mv, reason = 0, None
            for attempt in range(2):
                if self._drv._is_aborted():
                    return actual_mv, 'QC2.0 电压请求已取消'
                ok, lines = self._drv.qc_request(v)
                if ok:
                    # QC's bare "ready" is an acknowledgement, not a voltage
                    # measurement. ``pd status`` is silent in QC mode on this
                    # firmware. Verify the independent USB ADC instead.
                    actual_mv, reason = self._wait_qc_voltage(v)
                    if not reason:
                        self._voltage = v
                        return actual_mv, None
                else:
                    reason = 'QC2.0 请求%dV失败: %s' % (v, '; '.join(lines[:3]) or '无应答')
                self._voltage = 0.0
                if self._drv._is_aborted():
                    return actual_mv, 'QC2.0 电压请求已取消'
                if attempt == 0:
                    _dlog('QC2.0 %dV未建立，重新握手后重试: %s' % (v, reason))
                    ok, error = self._pdm_init('QC')
                    if not ok:
                        return actual_mv, 'QC2.0 重新握手失败: %s' % error
            if v != 5 and not self._drv._is_aborted():
                # entry qc supports QC2/QC3; some sources expose the target
                # through the QC3 adjustable command rather than QC2 fixed.
                _dlog('QC2.0 %gV未建立，尝试QC3可调请求' % v)
                ok, lines = self._drv.qc3_set_voltage(int(v * 1000))
                if ok:
                    actual_mv, qc3_reason = self._wait_qc_voltage(v)
                    if not qc3_reason:
                        self._voltage = v
                        return actual_mv, None
                    reason = qc3_reason
                else:
                    reason += '；QC3请求失败: %s' % ('; '.join(lines[:3]) or '无应答')
            return actual_mv, reason

    def _wait_qc_voltage(self, target_v, timeout_s=3.0):
        return self._wait_measured_voltage(target_v, 'QC2.0', timeout_s)

    def _wait_measured_voltage(self, target_v, label, timeout_s=3.0, *, before_v=None, delta_v=None):
        """Require two fresh ADC samples in the configured ±20% output band."""
        deadline = time.monotonic() + timeout_s
        last_mv, stable, read_error = 0, 0, None
        while time.monotonic() < deadline:
            if self._drv._is_aborted():
                return last_mv, '%s 电压核验已取消' % label
            try:
                measured = self.read_live_measurement().get('voltage_v')
                if self._drv._is_aborted():
                    return last_mv, '%s 电压核验已取消' % label
                if isinstance(measured, bool) or not isinstance(measured, (int, float)) or not math.isfinite(measured) or measured <= 0:
                    raise RuntimeError('USB ADC无有效电压')
                last_mv = int(round(measured * 1000))
                read_error = None
                matches = target_v is None or abs(measured - target_v) <= target_v * 0.20
                if before_v is not None:
                    # A step needs evidence of the requested change, not merely
                    # another sample inside the broad absolute voltage band.
                    matches = matches and abs((measured - before_v) - delta_v) <= max(0.1, abs(delta_v) * 0.20)
                stable = stable + 1 if matches else 0
                if stable >= 2:
                    _dlog('%s USB ADC确认实际%.3fV' % (label, measured))
                    return last_mv, None
            except Exception as error:
                stable = 0
                read_error = '%s: %s' % (type(error).__name__, error)
            time.sleep(min(0.15, max(0, deadline - time.monotonic())))
        if read_error:
            return last_mv, '%s USB ADC核验失败: %s' % (label, read_error)
        return last_mv, '%s 请求%gV但实际%.3fV，未建立目标电压' % (label, target_v or 0, last_mv / 1000.0)

    def _qc3_full_recovery(self):
        self._drv.send_cmd("reset", 0, 2.0, settle=0.3)
        self._voltage = 0.0
        time.sleep(0.5)
        self._drv.open_pdm()
        time.sleep(0.15)
        _, eq_lines = self._drv.entry_qc()
        eq_mv, _ = _KM003CDriver.parse_ready_mv(eq_lines)
        if eq_mv > 0:
            self._voltage = eq_mv / 1000.0

    def set_voltage_qc3(self, voltage_mv):
        vm = int(voltage_mv)
        if vm < 3600 or vm > 20000:
            return 0, "QC3.0 电压 %dmV 超出范围 (3600-20000mV)" % vm
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接"
            if self._current_protocol != self.PROTOCOL_QC:
                ok, err = self.set_protocol(self.PROTOCOL_QC)
                if not ok:
                    return 0, err
            ok, err = self._ensure_qc_ready()
            if not ok:
                return 0, err
            return self._set_verified_voltage(
                lambda: self._drv.qc3_set_voltage(vm), vm / 1000.0,
                'QC3.0', lambda: self._pdm_init('QC'))

    def _qc3_step(self, steps, step_fn, label):
        s = int(steps)
        if s <= 0:
            return 0, "steps 必须 > 0"
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接"
            if self._current_protocol != self.PROTOCOL_QC:
                ok, err = self.set_protocol(self.PROTOCOL_QC)
                if not ok:
                    return 0, err
            ok, err = self._ensure_qc_ready()
            if not ok:
                return 0, err
            before_mv, reason = self._wait_measured_voltage(None, 'QC3.0 步进前')
            self._voltage = 0.0
            if reason:
                return before_mv, reason
            if self._drv._is_aborted():
                return before_mv, 'QC3.0 步进已取消'
            ok, lines = step_fn(s)
            errors = [line for line in (lines or [])
                      if any(word in line.lower() for word in ('error', 'fail', 'busy'))]
            if not ok or errors:
                return 0, 'QC3.0 %s失败: %s' % (label, '; '.join(errors) or '无有效应答')
            before_v = before_mv / 1000.0
            delta_v = s * (0.2 if label == '递增' else -0.2)
            actual_mv, reason = self._wait_measured_voltage(
                before_v + delta_v, 'QC3.0 ' + label,
                before_v=before_v, delta_v=delta_v)
            if not reason:
                if self._drv._is_aborted():
                    return actual_mv, 'QC3.0 步进已取消'
                self._voltage = actual_mv / 1000.0
            return actual_mv, reason

    def qc3_inc(self, steps=1):
        return self._qc3_step(steps, self._drv.qc3_inc, "递增")

    def qc3_dec(self, steps=1):
        return self._qc3_step(steps, self._drv.qc3_dec, "递减")

    def set_voltage_ufcs(self, pos, volt_mv, cur_ma):
        p = int(pos)
        vm = int(volt_mv)
        cm = int(cur_ma)
        if p < 1:
            return 0, "pos 必须 >= 1"
        if vm <= 0:
            return 0, "volt_mv 必须 > 0"
        if cm <= 0:
            return 0, "cur_ma 必须 > 0"
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接"
            if self._current_protocol != self.PROTOCOL_UFCS:
                ok, err = self.set_protocol(self.PROTOCOL_UFCS)
                if not ok:
                    return 0, err
            ok, err = self._ensure_ufcs_ready()
            if not ok:
                return 0, err
            return self._set_verified_voltage(
                lambda: self._drv.ufcs_request(p, vm, cm), vm / 1000.0,
                'UFCS', lambda: self._pdm_init('UFCS'))

    def set_voltage_fcp(self, voltage_v):
        """FCP 电压请求 (5/9/12V)。返回 (actual_mv, error_msg, raw_str)。"""
        v = int(voltage_v)
        if v not in [5, 9, 12]:
            return 0, "FCP 仅支持 5/9/12V", ""
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接", ""
            if self._current_protocol != self.PROTOCOL_FCP:
                ok, err = self.set_protocol(self.PROTOCOL_FCP)
                if not ok:
                    return 0, err, ""
            ok, err = self._ensure_fcp_ready()
            if not ok:
                return 0, err, ""
            time.sleep(0.3)
            lines = self._drv.fcp_request(v)
            actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
            clean = _KM003CDriver.strip_async(lines)
            raw_str = "; ".join(clean) if clean else ""
            # FCP: 收到 ready/req 即握手成功; 设备完全静默 = 不支持
            low = " ".join(l.lower() for l in clean)
            has_ready = "ready" in low or "req" in low
            if not has_ready and actual_mv == 0:
                # FCP 首包可能延迟, 重试一次
                time.sleep(1.0)
                lines = self._drv.fcp_request(v)
                actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                clean = _KM003CDriver.strip_async(lines)
                raw_str = "; ".join(clean) if clean else ""
                low = " ".join(l.lower() for l in clean)
                has_ready = "ready" in low or "req" in low
            if not has_ready and actual_mv == 0:
                return 0, "FCP %dV 无响应 (可能充电器不支持FCP或该电压)" % v, raw_str
            time.sleep(0.5)
            status_mv, _, _ = self._drv.status()
            if status_mv > 0:
                actual_mv = status_mv
            if actual_mv > 0:
                self._voltage = actual_mv / 1000.0
                return actual_mv, None, raw_str
            # FCP 可能只回裸 ready 无 VBUS 尾包
            self._voltage = v
            return int(v * 1000), None, raw_str

    def set_voltage_scp(self, volt_mv, cur_ma):
        """SCP 电压/电流请求。返回 (actual_mv, error_msg, raw_str)。"""
        vm = int(volt_mv)
        cm = int(cur_ma)
        if vm <= 0:
            return 0, "volt_mv 必须 > 0", ""
        if cm <= 0:
            return 0, "cur_ma 必须 > 0", ""
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接", ""
            if self._current_protocol != self.PROTOCOL_SCP:
                ok, err = self.set_protocol(self.PROTOCOL_SCP)
                if not ok:
                    return 0, err, ""
            ok, err = self._ensure_scp_ready()
            if not ok:
                return 0, err, ""
            time.sleep(0.3)
            lines = self._drv.scp_request(vm, cm)
            actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
            clean = _KM003CDriver.strip_async(lines)
            raw_str = "; ".join(clean) if clean else ""
            # SCP: 响应含 scp: 协议数据或 VBUS 尾包 = 支持; 静默 = 不支持
            low = " ".join(l.lower() for l in clean)
            has_data = "scp:" in low or "ready" in low or "req" in low or actual_mv > 0
            if not has_data:
                time.sleep(1.0)
                lines = self._drv.scp_request(vm, cm)
                actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                clean = _KM003CDriver.strip_async(lines)
                raw_str = "; ".join(clean) if clean else ""
                low = " ".join(l.lower() for l in clean)
                has_data = "scp:" in low or "ready" in low or "req" in low or actual_mv > 0
            if not has_data:
                return 0, "SCP %dmV/%dmA 无响应 (可能充电器不支持SCP)" % (vm, cm), raw_str
            time.sleep(0.5)
            status_mv, _, _ = self._drv.status()
            if status_mv > 0:
                actual_mv = status_mv
            if actual_mv > 0:
                self._voltage = actual_mv / 1000.0
                return actual_mv, None, raw_str
            self._voltage = vm / 1000.0
            return vm, None, raw_str

    def set_voltage_afc(self, voltage_v):
        """AFC 电压请求 (5/9/12V)。返回 (actual_mv, error_msg, raw_str)。"""
        v = int(voltage_v)
        if v not in [5, 9, 12]:
            return 0, "AFC 仅支持 5/9/12V", ""
        with self._lock:
            if not self.connected:
                return 0, "KM003C 未连接", ""
            if self._current_protocol != self.PROTOCOL_AFC:
                ok, err = self.set_protocol(self.PROTOCOL_AFC)
                if not ok:
                    return 0, err, ""
            ok, err = self._ensure_afc_ready()
            if not ok:
                return 0, err, ""
            time.sleep(0.3)
            lines = self._drv.afc_request(v)
            actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
            clean = _KM003CDriver.strip_async(lines)
            raw_str = "; ".join(clean) if clean else ""
            # AFC: 收到 ready/req 即握手成功; 设备完全静默 = 不支持
            low = " ".join(l.lower() for l in clean)
            has_ready = "ready" in low or "req" in low
            if not has_ready and actual_mv == 0:
                time.sleep(1.0)
                lines = self._drv.afc_request(v)
                actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                clean = _KM003CDriver.strip_async(lines)
                raw_str = "; ".join(clean) if clean else ""
                low = " ".join(l.lower() for l in clean)
                has_ready = "ready" in low or "req" in low
            if not has_ready and actual_mv == 0:
                return 0, "AFC %dV 无响应 (可能充电器不支持AFC或该电压)" % v, raw_str
            time.sleep(0.5)
            status_mv, _, _ = self._drv.status()
            if status_mv > 0:
                actual_mv = status_mv
            if actual_mv > 0:
                self._voltage = actual_mv / 1000.0
                return actual_mv, None, raw_str
            # AFC 可能只回裸 ready 无 VBUS 尾包
            self._voltage = v
            return int(v * 1000), None, raw_str

    def read_pd_capabilities(self):
        """Read fresh PD PDOs; cached capabilities are never returned here."""
        with self._lock:
            if not self.connected:
                return None, 'KM003C 未连接', 0
            if self._drv._is_aborted():
                return None, 'PD能力读取已取消', 0
            ok, error = self._ensure_pdm_ready()
            if not ok:
                return None, 'PD初始化失败: %s' % error, 0
            if self._drv._is_aborted():
                return None, 'PD能力读取已取消', 0
            rows, total = self._drv.get_pdo()
            if self._drv._is_aborted():
                return None, 'PD能力读取已取消', 0
            if not rows:
                return None, 'PD能力读取未收到有效PDO', 0
            return [dict(row) for row in rows], None, total

    def get_ufcs_pdo(self):
        with self._lock:
            if not self.connected:
                return None, "KM003C 未连接", 0
            if self._current_protocol != self.PROTOCOL_UFCS:
                ok, err = self.set_protocol(self.PROTOCOL_UFCS)
                if not ok:
                    return None, err, 0
            ok, err = self._ensure_ufcs_ready()
            if not ok:
                return None, err, 0
            ok, lines, parsed, total_power = self._drv.ufcs_get_pdo()
            if not ok:
                err_detail = "; ".join(lines[:3]) if lines else "无响应"
                return None, "获取UFCS PDO失败: %s" % err_detail, 0
            for i, p in enumerate(parsed, 1):
                if p['pos'] == 0:
                    p['pos'] = i
            return parsed, None, total_power

    def detect_protocols(self):
        """自动检测充电器支持的协议 — 逐协议真实握手验证。

        检测流程 (参考代码 _detect_work):
          PD:   pd pdo 读到档位 = 支持
          UFCS: ufcs pdo 读到 Num 档位 = 支持
          QC:   请求 9V, VBUS 实测升到 7.5~10.5V = 支持
          FCP:  请求 9V 回 ready = 支持; 设备静默 = 不支持
          SCP:  响应含 scp: 协议数据或 VBUS = 支持
          AFC:  请求 9V 回 ready = 支持; 设备静默 = 不支持

        返回 (detected_list, details_dict, error_msg)。
        全程约 30~60 秒, 调用方需持锁。
        """
        detected = []
        details = {}
        with self._lock:
            if not self.connected:
                return [], {}, "KM003C 未连接"
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'

            # ── PD: 读 PDO ──
            try:
                _dlog("detect: [1/6] 检测 PD...")
                self._drv.reset()
                time.sleep(0.3)
                ok, _ = self._drv.open_pdm()
                if ok:
                    time.sleep(0.25)
                    self._drv.set_pd(0, 1)  # em=1 SPR
                    time.sleep(0.15)
                    ok, pdos, mp, _ = self._drv.entry_pd(retries=2)
                    if not ok and not pdos:
                        time.sleep(1.0)
                        pdos, mp = self._drv.get_pdo()
                    if pdos:
                        detected.append("PD")
                        details["PD"] = {"supported": True,
                                          "pdo_count": len(pdos), "max_power": mp}
                    else:
                        details["PD"] = {"supported": False}
                else:
                    details["PD"] = {"supported": False, "error": "pdm open 失败"}
            except Exception as e:
                _dlog("detect: PD 探测异常: %s" % e)
                details["PD"] = {"supported": False, "error": str(e)}

            # ── UFCS: 读 PDO ──
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            try:
                _dlog("detect: [2/6] 检测 UFCS...")
                ok, err = self._pdm_init("UFCS")
                if ok:
                    ok_u, lines, parsed, total_power = self._drv.ufcs_get_pdo()
                    if ok_u and parsed:
                        detected.append("UFCS")
                        details["UFCS"] = {"supported": True,
                                            "pdo_count": len(parsed),
                                            "max_power": total_power}
                    else:
                        details["UFCS"] = {"supported": False}
                else:
                    details["UFCS"] = {"supported": False, "error": err}
            except Exception as e:
                _dlog("detect: UFCS 探测异常: %s" % e)
                details["UFCS"] = {"supported": False, "error": str(e)}

            # ── QC: 请求 9V, VBUS 升到 7.5-10.5V = 支持 ──
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            try:
                _dlog("detect: [3/6] 检测 QC...")
                ok, err = self._pdm_init("QC")
                if ok:
                    ok_qc, lines = self._drv.qc_request(9)
                    actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                    if actual_mv == 0:
                        time.sleep(1.0)
                        ok_qc, lines = self._drv.qc_request(9)
                        actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                    if actual_mv > 0 and 7500 <= actual_mv <= 10500:
                        detected.append("QC")
                        details["QC"] = {"supported": True,
                                          "voltage_v": round(actual_mv / 1000.0, 2)}
                    else:
                        details["QC"] = {"supported": False, "actual_mv": actual_mv}
                else:
                    details["QC"] = {"supported": False, "error": err}
            except Exception as e:
                _dlog("detect: QC 探测异常: %s" % e)
                details["QC"] = {"supported": False, "error": str(e)}

            # ── FCP: 请求 9V, 收到 ready = 支持; 静默 = 不支持 ──
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            try:
                _dlog("detect: [4/6] 检测 FCP...")
                ok, err = self._pdm_init("FCP")
                if ok:
                    lines = self._drv.fcp_request(9)
                    actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                    clean = _KM003CDriver.strip_async(lines)
                    low = " ".join(l.lower() for l in clean)
                    has_ready = "ready" in low or "req" in low or actual_mv > 0
                    if not has_ready:
                        time.sleep(1.0)
                        lines = self._drv.fcp_request(9)
                        actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                        clean = _KM003CDriver.strip_async(lines)
                        low = " ".join(l.lower() for l in clean)
                        has_ready = "ready" in low or "req" in low or actual_mv > 0
                    if has_ready:
                        detected.append("FCP")
                        details["FCP"] = {"supported": True,
                                           "voltage_v": round(actual_mv / 1000.0, 2) if actual_mv else 9.0}
                    else:
                        details["FCP"] = {"supported": False}
                else:
                    details["FCP"] = {"supported": False, "error": err}
            except Exception as e:
                _dlog("detect: FCP 探测异常: %s" % e)
                details["FCP"] = {"supported": False, "error": str(e)}

            # ── SCP: 请求 9V/2A, 有协议数据 = 支持 ──
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            try:
                _dlog("detect: [5/6] 检测 SCP...")
                ok, err = self._pdm_init("SCP")
                if ok:
                    lines = self._drv.scp_request(9000, 2000)
                    actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                    clean = _KM003CDriver.strip_async(lines)
                    low = " ".join(l.lower() for l in clean)
                    has_data = "scp:" in low or "ready" in low or "req" in low or actual_mv > 0
                    if not has_data:
                        time.sleep(1.0)
                        lines = self._drv.scp_request(9000, 2000)
                        actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                        clean = _KM003CDriver.strip_async(lines)
                        low = " ".join(l.lower() for l in clean)
                        has_data = "scp:" in low or "ready" in low or "req" in low or actual_mv > 0
                    if has_data:
                        detected.append("SCP")
                        details["SCP"] = {"supported": True,
                                          "voltage_v": round(actual_mv / 1000.0, 2) if actual_mv else 9.0}
                    else:
                        details["SCP"] = {"supported": False}
                else:
                    details["SCP"] = {"supported": False, "error": err}
            except Exception as e:
                _dlog("detect: SCP 探测异常: %s" % e)
                details["SCP"] = {"supported": False, "error": str(e)}

            # ── AFC: 请求 9V, 收到 ready = 支持; 静默 = 不支持 ──
            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            try:
                _dlog("detect: [6/6] 检测 AFC...")
                ok, err = self._pdm_init("AFC")
                if ok:
                    lines = self._drv.afc_request(9)
                    actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                    clean = _KM003CDriver.strip_async(lines)
                    low = " ".join(l.lower() for l in clean)
                    has_ready = "ready" in low or "req" in low or actual_mv > 0
                    if not has_ready:
                        time.sleep(1.0)
                        lines = self._drv.afc_request(9)
                        actual_mv, _ = _KM003CDriver.parse_ready_mv(lines)
                        clean = _KM003CDriver.strip_async(lines)
                        low = " ".join(l.lower() for l in clean)
                        has_ready = "ready" in low or "req" in low or actual_mv > 0
                    if has_ready:
                        detected.append("AFC")
                        details["AFC"] = {"supported": True,
                                          "voltage_v": round(actual_mv / 1000.0, 2) if actual_mv else 9.0}
                    else:
                        details["AFC"] = {"supported": False}
                else:
                    details["AFC"] = {"supported": False, "error": err}
            except Exception as e:
                _dlog("detect: AFC 探测异常: %s" % e)
                details["AFC"] = {"supported": False, "error": str(e)}

            if self._drv._is_aborted():
                return detected, details, '协议检测已取消'
            # A successful protocol probe does not prove that restoring the
            # default output succeeded. Preserve the probe data on cleanup fail.
            reset_ok, reset_error = self.reset_checked()
            if not reset_ok:
                return detected, details, '协议检测收尾失败: ' + reset_error

            _dlog("detect: 完成, 检测到协议: %s" % detected)
            return detected, details, None

    def get_status(self):
        with self._lock:
            if not self.connected:
                return 0, 0, (str(self.connection_error) if self.connection_error is not None
                              else "KM003C 未连接")
            _, _, lines = self._drv.status()
            measured = km003c.parse_status(lines)
            if measured is None:
                return 0, 0, (str(self.connection_error) if self.connection_error is not None
                              else "KM003C status response unavailable or invalid")
            return measured[0], measured[1], None

    def read_live_measurement(self):
        """Read the independent USB ADC; never interpret missing data as zero."""
        from src.instruments.power_supply.km003c_adc import read_adc
        with self._lock:
            if not self.connected:
                raise RuntimeError('KM003C 未连接')
            # Resolve the selected CDC port to its USB serial identity; never
            # select the first USB device when multiple meters are present.
            serial_number = None
            if self.port:
                from serial.tools import list_ports
                from src.instruments.comm_adapter.serial_ports import serial_port_key
                matches = [p for p in list_ports.comports()
                           if serial_port_key(p.device) == serial_port_key(self.port)]
                if len(matches) == 1:
                    serial_number = getattr(matches[0], 'serial_number', None)
            return read_adc(serial_number) if serial_number else read_adc()

    def prepare_cc_for_startup(self, protocol):
        """Request Type-C/PD entry; this does not establish physical attachment.

        PD entry is used for both PD and UFCS to request the initial Type-C
        supply. UFCS negotiation remains a separate operation after VBUS rises.
        """
        with self._lock:
            if str(protocol).strip().upper() not in ('PD', 'UFCS'):
                return False, '不支持的启动协议'
            if not self.connected or self._drv._is_aborted():
                return False, 'KM003C 未连接或操作已取消'
            self._current_protocol = ''
            self._pdm_ready = False
            self._pdos = []
            self._max_power = 0
            self._voltage = 0.0
            self._last_em = 0
            self._pos_map = {}
            self._pdo_imax_hist = {}
            if not self._drv.pdm_opened:
                ok, _ = self._drv.open_pdm()
                if not ok:
                    return False, 'pdm open 未确认'
            lines = self._drv.set_pd(0, 1)
            if not lines or any(re.search(r'\b(?:busy|error|failed|failure|denied|invalid|unknown)\b', line, re.I) for line in lines):
                return False, 'pdm set 未确认'
            if not any(re.search(r'\b(?:ok|success)\b', line, re.I) for line in lines):
                return False, 'pdm set 响应未确认成功'
            ok, error = self._drv.write_cmd_checked('entry pd')
            if not ok:
                return False, error
            # Track the requested module, not attachment. A later UFCS entry
            # must not be skipped because the previous run cached "ufcs" while
            # this startup request actually selected PD/Type-C attachment.
            self._current_protocol = self.PROTOCOL_PD
            return True, '启动请求已发送，等待 DUT 输出；尚未确认 CC 接入或协议握手'

    def release_cc_for_no_load(self):
        """Exit the trigger module and confirm sustained low VBUS by USB ADC.

        The documented command is ``pdm close``. Firmware responses alone do
        not prove that the charger stopped outputting voltage, so only real
        ADC samples can complete this operation. CDC/USB stay open; no reset
        or negotiation command is sent. The caller must first turn the load
        off and establish the intended AC input.
        """
        with self._lock:
            if not self.connected:
                raise RuntimeError('KM003C 未连接，不能释放CC')
            if self._drv._is_aborted():
                raise RuntimeError('KM003C CC释放已取消')
            begin = time.monotonic()
            deadline = begin + self.NO_LOAD_CC_TIMEOUT_S
            try:
                lines = self._drv.close_pdm()
            finally:
                # A close attempt invalidates every cached output contract,
                # including when the transport or subsequent readback fails.
                self._pdm_ready = False
                self._pdos = []
                self._max_power = 0
                self._voltage = 0.0
                self._last_em = 0
                self._pos_map = {}
                self._pdo_imax_hist = {}
            for line in lines or []:
                if any(token in line.lower() for token in ('error', 'fail', 'busy')):
                    raise RuntimeError('KM003C 退出协议触发失败: %s' % line)
            stable, attempts, last = [], 0, None
            while time.monotonic() < deadline:
                if self._drv._is_aborted():
                    raise RuntimeError('KM003C CC释放已取消')
                sample = self.read_live_measurement()
                voltage = sample.get('voltage_v') if isinstance(sample, dict) else None
                if type(voltage) not in (int, float) or not math.isfinite(voltage):
                    raise RuntimeError('KM003C CC释放后未取得有效USB电压读数')
                attempts += 1
                last = voltage
                observed = dict(sample, elapsed_s=round(time.monotonic() - begin, 3),
                                observed_at=time.time())
                if abs(voltage) <= self.NO_LOAD_VBUS_THRESHOLD_V:
                    stable.append(observed)
                else:
                    stable = []
                if self._drv._is_aborted():
                    raise RuntimeError('KM003C CC释放已取消')
                if len(stable) >= self.NO_LOAD_CC_STABLE_SAMPLES and time.monotonic() <= deadline:
                    evidence = {
                        'method': 'pdm_close_vbus_verified', 'status': 'verified',
                        'source': 'km003c_usb_adc', 'command': 'pdm close',
                        'threshold_v': self.NO_LOAD_VBUS_THRESHOLD_V,
                        'voltage_v': voltage, 'samples': stable,
                        'stable_sample_count': len(stable), 'attempt_count': attempts,
                        'completed_at': time.time(),
                    }
                    return True, '', evidence
                wait_until = min(deadline, time.monotonic() + self.NO_LOAD_CC_SAMPLE_INTERVAL_S)
                while time.monotonic() < wait_until:
                    if self._drv._is_aborted():
                        raise RuntimeError('KM003C CC释放已取消')
                    remaining = wait_until - time.monotonic()
                    if remaining <= 0:
                        break
                    time.sleep(min(0.05, remaining))
            raise TimeoutError('释放CC后VBUS未持续降至±%.1fV内（最后读数%sV）' % (
                self.NO_LOAD_VBUS_THRESHOLD_V, '未知' if last is None else '%.3f' % last))

    @staticmethod
    def list_ports():
        ports = _KM003CDriver.list_ports()
        return [(p["device"], p["description"] + (" [POWER-Z]" if p["is_powerz"] else ""))
                for p in ports]

    @staticmethod
    def find_port():
        return _KM003CDriver.find_port()
