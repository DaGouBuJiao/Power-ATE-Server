"""Chroma 61602 AC Source 驱动 (RS232 SCPI 协议)
串口: 自动检测或可配置, 19200, 8N1, 需 RS232 交叉线

异常归一化 (改进清单 #29 / AGENTS.md 高风险区7):
write/query 的失败返回值必须是恰 'ERROR' (设备/协议错误) 或 'TIMEOUT' (读/写超时),
不得裸抛异常、不得在返回值中携带异常详情 (详情走日志)、不得返回 None/'' 等其他标记。
"""
import time, threading
from src.instruments.comm_adapter.serial_ports import (
    stable_serial_port, SERIAL_DISCOVERY_LOCK, serial_open_kwargs)

# 归一化失败标记集合 (与 SDM3065X/Chroma66205/IT7324 等驱动一致)
_FAIL_MARKERS = ('ERROR', 'TIMEOUT')


def _is_failure_marker(text):
    """显式判定归一化失败标记: 空串、恰等于标记、以标记开头均视为失败。

    修复: 原 `'TIMEOUT' not in idn and 'ERROR' not in idn` 子串判断脆弱 ——
    正常响应内容若恰好包含这两个字样会被误判为失败; 显式判定只认
    等于/前缀命中, 不再误伤合法 IDN。
    """
    t = (text or '').strip()
    if not t:
        return True
    return any(t == m or t.startswith(m) for m in _FAIL_MARKERS)


def _is_serial_timeout(exc):
    """区分 pyserial 写超时 (SerialTimeoutException) 与一般设备/协议错误"""
    try:
        import serial
        return isinstance(exc, serial.SerialTimeoutException)
    except Exception:
        return False


def _is_expected_identity(text):
    """The 61600 family manual's IDN example uses 61600; 61602 is also reported."""
    fields = str(text).strip().split(',')
    return (len(fields) >= 2 and 'CHROMA' in fields[0].upper()
            and fields[1].strip().upper() in ('61600', '61602'))


def _drv_log(msg):
    """Chroma61602 驱动调试日志: 写入统一日志 (km003c_debug.log), 任何异常静默忽略。"""
    try:
        from src.utils.logger import log as _log
        _log('[Chroma61602] ' + msg)
    except Exception:
        pass


class Chroma61602:
    def __init__(self, port=None, baud=19200):
        self.port = port
        self.baud = baud
        self.ser = None
        self.lock = threading.RLock()
        self._connected = False

    def _scan_port(self):
        with SERIAL_DISCOVERY_LOCK:
            return self._scan_port_locked()

    def _scan_port_locked(self):
        try:
            import serial
            import serial.tools.list_ports
        except ImportError:
            return None
        for p in serial.tools.list_ports.comports():
            if 'Bluetooth' in (p.description or '') or 'Bluetooth' in (p.device or ''):
                continue
            device = stable_serial_port(p.device)
            s = None
            try:
                s = serial.Serial(device, self.baud, bytesize=8, parity='N',
                                  stopbits=1, timeout=1, write_timeout=1,
                                  **serial_open_kwargs())
                time.sleep(0.3)
                s.reset_input_buffer()
                s.write(b'*IDN?\n')
                s.flush()
                time.sleep(0.5)
                resp = b''
                deadline = time.time() + 1.0
                while time.time() < deadline:
                    if s.in_waiting > 0:
                        resp += s.read(s.in_waiting)
                    if b'\n' in resp:
                        break
                    time.sleep(0.02)
                text = resp.decode('ascii', errors='replace').strip()
                if _is_expected_identity(text):
                    return device
            except Exception:
                continue
            finally:
                if s is not None:
                    try: s.close()
                    except Exception: pass
        return None

    def _cleanup_serial(self):
        if self.ser:
            try: self.ser.close()
            except Exception: pass
            self.ser = None
        self._connected = False

    def connect(self):
        with self.lock, SERIAL_DISCOVERY_LOCK:
            if self._connected and self.ser is not None:
                return True, 'already connected'
            self._cleanup_serial()
            return self._connect_serial()

    def _connect_serial(self):
        import serial
        if not self.port:
            self.port = self._scan_port()
            if not self.port:
                return False, "Chroma 61602 not found (无匹配串口设备)"
        try:
            self.port = stable_serial_port(self.port)
            self.ser = serial.Serial(
                self.port, self.baud, bytesize=8, parity='N',
                stopbits=1, timeout=2, write_timeout=2, **serial_open_kwargs()
            )
            time.sleep(0.3)
            self.ser.reset_input_buffer()
            idn = self.query("*IDN?")
            if not _is_failure_marker(idn):
                if not _is_expected_identity(idn):
                    self._cleanup_serial()
                    return False, 'Unexpected instrument identity (expected Chroma 61602/61600 family)'
                self._connected = True
                for command in ('SYST:REM', 'OUTP OFF'):
                    if self.write(command) != 'OK':
                        self._cleanup_serial()
                        return False, 'connect 初始化写失败: ' + command
                    time.sleep(0.1)
                return True, idn.strip()
            self._cleanup_serial()
            txt = (idn or '').strip()
            reason = " (query=%s)" % txt if txt in _FAIL_MARKERS else ""
            return False, "No response from 61602 on %s%s" % (self.port, reason)
        except Exception as e:
            self._cleanup_serial()
            return False, str(e)

    def write(self, cmd):
        """发送命令, 归一化返回恰 'OK' / 'TIMEOUT' / 'ERROR' (改进清单 #29)。

        既有调用方 (set_vf/set_output/connect/disconnect 及
        connection_manager._restore_config) 均忽略返回值 (原恒为 None),
        新增字符串返回值向后兼容, 不破坏按 None 判断的调用方。
        """
        with self.lock:
            if not self._connected or self.ser is None:
                _drv_log('write(%r) -> ERROR (未连接/串口未就绪)' % cmd)
                return 'ERROR'  # 归一化: 无设备不再静默返回 None
            try:
                self.ser.reset_input_buffer()
                self.ser.write((cmd + '\n').encode('ascii'))
                self.ser.flush()
                time.sleep(0.08)
                return 'OK'
            except Exception as e:
                self._connected = False
                marker = 'TIMEOUT' if _is_serial_timeout(e) else 'ERROR'
                _drv_log('write(%r) -> %s: %s' % (cmd, marker, e))
                return marker

    def query(self, cmd, timeout=2000):
        """Legacy text API over the shared typed serial transport (timeout in ms)."""
        from src.instruments.comm_adapter.byte_transport import SerialByteTransport
        from src.instruments.results import ResultCode
        with self.lock:
            if self.ser is None:
                _drv_log('query(%r) -> ERROR (serial handle unavailable)' % cmd)
                return 'ERROR'
            result = SerialByteTransport(self.ser, self.lock).query_line(cmd, max(float(timeout), 0) / 1000)
            if result.ok:
                return result.value
            marker = 'TIMEOUT' if result.code is ResultCode.TIMEOUT else 'ERROR'
            _drv_log('query(%r) -> %s: %s' % (cmd, marker, result.message))
            return marker

    def set_vf(self, v, f):
        with self.lock:
            voltage = self.write("SOUR:VOLT:AC %.1f" % v)
            time.sleep(0.15)
            frequency = self.write("SOUR:FREQ %.2f" % f)
        time.sleep(0.2)
        return voltage == frequency == 'OK'

    def set_output(self, on):
        result = self.write("OUTP %s" % ("ON" if on else "OFF"))
        time.sleep(0.3)
        return result == 'OK'

    def measure_vi(self):
        """Return RMS voltage/current and real power; failed channels are None.

        Chroma 61601-61604 manual 7.6.2.1 defines these AC measurement trees.
        """
        if not self._connected or self.ser is None:
            return None, None, None
        values = []
        for command in ('MEAS:VOLT:ACDC?', 'MEAS:CURR:AC?', 'MEAS:POW:AC?'):
            raw = self.query(command)
            try:
                values.append(float(raw))
            except (ValueError, TypeError):
                values.append(None)
        return tuple(values)

    def disconnect(self):
        """Confirm safety/local commands, then release resources even on failure."""
        with self.lock:
            success = True
            try:
                if self._connected and self.ser is not None:
                    for command in ('OUTP OFF', 'SYST:LOC'):
                        try:
                            if self.write(command) != 'OK':
                                success = False
                        except Exception:
                            success = False
            finally:
                self._cleanup_serial()
                self._connected = False
            return success

    def _disconnect_serial(self):
        if self.ser:
            try:
                self.write("OUTP OFF")
                time.sleep(0.02)
            except Exception:
                pass
            try:
                self.write("SYST:LOC")
                time.sleep(0.02)
            except Exception:
                pass
            self._cleanup_serial()
        self._connected = False
