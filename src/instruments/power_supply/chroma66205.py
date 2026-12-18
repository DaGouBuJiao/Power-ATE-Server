"""Chroma 66205 功率计驱动 (USBTMC 协议, WinUSB 直调传输层)"""
from src.instruments.protocols.scpi import matches_identity
import threading, time
import math
import re
import sys
from src.instruments.comm_adapter.winusb_transport import (
    WinUsbTransport, WinUsbTimeoutError as WinUsbTimeoutError, WinUsbError as WinUsbError)
if sys.platform != 'win32':
    from src.instruments.comm_adapter.libusb_transport import LibUsbTransport as WinUsbTransport
from src.instruments.comm_adapter.usbtmc_transport import (
    build_out_frame, next_btag)

# 兼容两套 VID/PID: 文档记录 0x2A4D/0x1620 (Chroma ATE), 驱动历史值
# 0x0A69/0x087D —— 现场实测真值为 0x0A69/0x087D, 任一命中即可连接
VID_PID_CANDIDATES = ((0x2A4D, 0x1620), (0x0A69, 0x087D))


class Chroma66205:
    VID = 0x0A69  # 实测值 (兼容候选见 VID_PID_CANDIDATES)
    PID = 0x087D

    def __init__(self):
        self.dev = None
        self.bTag = 1
        # 驱动级锁: 仅保证协议序列 (flush+send+read) 同设备原子。跨设备无竞争,
        # 无需全局 USB 锁 (历史: libusb 跨设备并发堆损坏 0xc0000374 -> 全局 RLock
        # -> 本方案 WinUSB 句柄级并发安全; 传输层另有句柄自锁)
        self.lock = threading.RLock()
        self._connected = False

    def _cleanup_usb(self):
        with self.lock:
            if self.dev is not None:
                try:
                    self.dev.dispose()
                except Exception:
                    pass
            self.dev = None
            self._connected = False

    def connect(self):
        with self.lock:
            if self._connected and self.dev is not None:
                return True, "already connected"

            self._cleanup_usb()

            found = None
            for _vid, _pid in VID_PID_CANDIDATES:
                t = WinUsbTransport(_vid, _pid)
                ok, _err = t.connect()
                if ok:
                    found = t
                    break
            if found is None:
                return False, "66205 not found"
            self.dev = found

            try:
                if self.write("*CLS") != 'OK':
                    self._cleanup_usb()
                    return False, 'connect 初始化写失败: *CLS'
                idn = self.query("*IDN?", timeout=1500)
                if matches_identity(idn, 'CHROMA', ('66205',)):
                    self._connected = True
                    if self.write("SYST:REM") != 'OK':
                        self._cleanup_usb()
                        return False, 'connect 初始化写失败: SYST:REM'
                    time.sleep(0.02)
                    return True, idn

                self._cleanup_usb()
                return False, "IDN failed: %s" % (idn or 'empty')

            except Exception as e:
                self._cleanup_usb()
                return False, "connect error: %s" % str(e)

    def _flush(self, deadline=None):
        if self.dev is None:
            return
        for _ in range(3):
            try:
                self.dev.read(512, timeout=min(80, deadline.milliseconds()) if deadline is not None else 80)
            except Exception:
                break

    def _send_out_frame(self, msg):
        self.dev.write(build_out_frame(self.bTag, msg))
        self.bTag = next_btag(self.bTag)
        time.sleep(0.05)

    def write(self, cmd):
        with self.lock:
            if self.dev is None:
                return 'ERROR'  # 修复93: 归一化标记, 无设备不再静默返回 None
            self._flush()
            try:
                self._send_out_frame(cmd.encode('ascii'))
                return 'OK'
            except Exception as _e:
                # 修复93: 断开类错误置 _connected=False (调用方 connect 的
                # *CLS/SYST:REM、set_integration、disconnect 的 SYST:LOC 可感知
                # 写失败; 原 `pass` 让配置命令丢失无任何告警)
                try:
                    from src.instruments.comm_adapter.winusb_transport import WinUsbError as _WE
                    if isinstance(_e, _WE):
                        self._connected = False
                except Exception:
                    pass
                return 'ERROR'  # 异常归一化: 不裸抛, 避免上层在锁外重试/重连

    def query(self, cmd, timeout=3000, **response_bounds):
        """Legacy marker API over a single-budget typed USBTMC transaction."""
        from src.instruments.comm_adapter.byte_transport import UsbByteTransport
        from src.instruments.comm_adapter.deadline import Deadline
        from src.instruments.protocols.usbtmc import query_text
        from src.instruments.results import ResultCode
        with self.lock:
            if self.dev is None:
                return 'ERROR'
            try:
                deadline = Deadline(max(float(timeout), 0) / 1000)
                if deadline.expired:
                    return 'TIMEOUT'
                self._flush(deadline)
                result, self.bTag = query_text(
                    UsbByteTransport(self.dev), cmd, self.bTag, deadline, **response_bounds)
                if result.ok:
                    return result.value
                return 'TIMEOUT' if result.code is ResultCode.TIMEOUT else 'ERROR'
            except Exception:
                return 'ERROR'

    def read_current_harmonics(self):
        """Acquire input current and aggregate measurements from one new 66205 snapshot."""
        # 66205 User Manual, section 14-23. Request the whole response even
        # when the application displays only the first 40 orders.
        line_filter = self._integration_token('FILT?')
        if line_filter == 'BW500':
            raise ValueError('功率计启用了 500 Hz 输入滤波，请关闭该滤波或选用 5500 Hz，再测至 40 次谐波')
        if line_filter not in ('OFF', 'BW5500'):
            raise ValueError('功率计输入滤波状态读取失败')
        raw = self.query('MEAS:HARM:ARR?', timeout=15000, read_size=16384,
                         max_transfers=8, max_message_size=32768)
        if raw == 'TIMEOUT':
            raise TimeoutError('功率计谐波采样超时')
        if raw == 'ERROR':
            raise ValueError('功率计谐波数据传输失败或响应不完整')
        return _parse_current_harmonics(raw)

    def read_power(self):
        return self._safe_float("FETC? W", timeout=3000)

    def set_integration(self, on):
        # Chroma's official 66205 IVI driver uses INTEG ON/OFF and INTEG?.
        # A successful USB write alone does not acknowledge a SCPI setting.
        with self.lock:
            stopped = True
            if not on:
                trigger_ack = self.write('TRIG OFF') == 'OK'
                stopped = self.read_integration_state() == 'STOP' and trigger_ack
            accepted = self.write('INTEG ' + ('ON' if on else 'OFF')) == 'OK'
            actual = self._integration_token('INTEG?') == ('ON' if on else 'OFF')
            return stopped and accepted and actual

    def set_integration_time(self, seconds):
        """Set an integer-second window and verify the actual device setting."""
        try:
            if isinstance(seconds, bool) or not math.isfinite(float(seconds)):
                return False
            if float(seconds) != int(float(seconds)):
                return False
            seconds = int(float(seconds))
            if not 1 <= seconds <= 3600:
                return False
            with self.lock:
                return (self.write('INTEG:TIME %d' % seconds) == 'OK'
                        and self._integration_token('INTEG:TIME?') == str(seconds))
        except (TypeError, ValueError, OverflowError):
            return False

    def _integration_token(self, command):
        raw = self.query(command)
        if not isinstance(raw, str) or raw in ('ERROR', 'TIMEOUT'):
            return None
        raw = raw.strip()
        # SCPI header-on and header-off responses are both legitimate.
        if raw.startswith(':'):
            raw = raw.rsplit(' ', 1)[-1]
        return raw.upper()

    def read_integration_settings(self):
        with self.lock:
            enabled = self._integration_token('INTEG?')
            mode = self._integration_token('INTEG:MODE?')
            smart = self._integration_token('INTEG:SMAR?')
            duration = self._integration_token('INTEG:TIME?')
            trigger_mode = self._integration_token('TRIG:MODE?')
            trigger_state = self._integration_token('TRIG?')
        if (enabled not in ('ON', 'OFF') or smart not in ('ON', 'OFF') or mode not in ('NORMAL', 'CONTINUE')
                or trigger_mode not in ('NONE', 'INTEGRATION', 'INRUSH', 'LIMIT')
                or trigger_state not in ('STOP', 'FINISH', 'RUNNING')):
            return None
        try:
            seconds = int(duration)
        except (ValueError, TypeError):
            return None
        if not 0 <= seconds <= 35999999:
            return None
        return {'enabled': enabled == 'ON', 'mode': mode, 'smart': smart == 'ON', 'seconds': seconds,
                'trigger_mode': trigger_mode, 'trigger_state': trigger_state}

    def read_integration_state(self):
        state = self._integration_token('TRIG?')
        return state if state in ('STOP', 'RUNNING', 'FINISH') else None

    def start_integration_window(self):
        with self.lock:
            success = False
            try:
                if not self.set_integration(True):
                    return False
                self._integration_started_at = time.monotonic()
                acknowledged = self.write('TRIG ON') == 'OK'
                success = self.read_integration_state() in ('RUNNING', 'FINISH') and acknowledged
                return success
            finally:
                if not success:
                    self.stop_integration_window()

    def stop_integration_window(self):
        with self.lock:
            return self.set_integration(False)

    def configure_integration(self, seconds):
        """One complete window, Smart Range enabled; every setting is read back."""
        with self.lock:
            if not self.stop_integration_window() or not self.set_integration_time(seconds):
                return False
            if any(self.write(cmd) != 'OK' for cmd in ('INTEG:MODE NORMAL', 'INTEG:SMAR ON', 'TRIG:MODE INTEGRATION')):
                return False
            settings = self.read_integration_settings()
            # Selecting the trigger mode may enable INTEG on real 66205 firmware.
            # Ready still requires STOP; start separately confirms ON and running.
            return (settings is not None and type(settings.get('enabled')) is bool
                    and settings == {'enabled': settings['enabled'], 'mode': 'NORMAL', 'smart': True,
                                     'seconds': int(seconds), 'trigger_mode': 'INTEGRATION',
                                     'trigger_state': 'STOP'})

    def restore_integration_settings(self, settings):
        """Restore the validated snapshot; failed restoration is never success."""
        if (not isinstance(settings, dict) or type(settings.get('enabled')) is not bool
                or type(settings.get('smart')) is not bool or settings.get('mode') not in ('NORMAL', 'CONTINUE')
                or type(settings.get('seconds')) is not int or not 0 <= settings['seconds'] <= 35999999
                or settings.get('trigger_mode') not in ('NONE', 'INTEGRATION', 'INRUSH', 'LIMIT')
                or settings.get('trigger_state') not in ('STOP', 'FINISH')):
            return False
        with self.lock:
            if not self.stop_integration_window():
                return False
            commands = ('INTEG:TIME %d' % settings['seconds'], 'INTEG:MODE ' + settings['mode'],
                        'INTEG:SMAR ' + ('ON' if settings['smart'] else 'OFF'), 'TRIG:MODE ' + settings['trigger_mode'])
            acknowledgements = [self.write(cmd) == 'OK' for cmd in commands]
            enabled_ack = self.set_integration(settings['enabled'])
            expected = dict(settings, trigger_state='STOP')
            actual = self.read_integration_settings()
            return all(acknowledgements) and enabled_ack and actual == expected

    def read_pf(self):
        return self._safe_float("FETC:POW:PFAC?")

    def read_thd(self):
        return self._safe_float("FETC:CURR:THD?", timeout=3000)

    def _safe_float(self, cmd, timeout=2000):
        v = self.query(cmd, timeout=timeout)
        if v and v != 'TIMEOUT' and 'ERROR' not in v:
            try:
                return float(v)
            except Exception:
                pass
        return None

    def read_vrms(self):
        return self._safe_float("FETC:VOLT:RMS?")

    def read_irms(self):
        return self._safe_float("FETC:CURR:RMS?")

    def read_freq(self):
        return self._safe_float("FETC:FREQ?")

    def read_apparent_power(self):
        return self._safe_float("FETC:POW:APP?")

    def read_reactive_power(self):
        return self._safe_float("FETC:POW:REAC?")

    def read_all_batch(self):
        """已停用: 实测 66205 的 FETC? 返回25字段且顺序与旧假设(V,I,P,S,Q,PF,F)不符
        (实测 [0]=Vrms [1]=Vpk+ [2]=Vpk- ..., 旧映射把 Vpk+ 当 Irms、Vpk- 当 P,
        导致 /api/pwr/measure 显示 i_rms≈√2·Vrms、pin 为负值)。
        统一走 read_all 的逐项查询回退路径, 字段语义有保证。"""
        return None

    def read_all_fetch(self, with_thd=False):
        """批量读取全部测量字段 (手册 5-15 FETCh? 带参数形式)。

        一次 USB 往返按参数顺序返回: V,I,W,PF,VA,VAR,FREQ[,THDI],
        彻底规避裸 FETC? 25 字段固定顺序的错位风险 (字段顺序跟随参数,
        实测 0.22s vs 逐项 1.50s, 6.8x 提速)。

        Returns:
            dict {pin,v_rms,i_rms,pf,freq,apparent,reactive,thd} 或 None(任一关键字段失败)
        """
        cmd = 'FETC? V,I,W,PF,VA,VAR,FREQ' + (',THDI' if with_thd else '')
        raw = self.query(cmd, timeout=4000)
        if not raw or raw in ('TIMEOUT', 'ERROR', ''):
            return None
        parts = [x.strip() for x in raw.replace('\n', ',').replace('\r', ',').split(',') if x.strip() != '']
        if len(parts) < 7:
            return None
        try:
            vals = [float(x) for x in parts[:8]]
        except (ValueError, TypeError):
            return None
        # 手册: -1 积分未完成 / -2 范围变化 / -3 无效数据 -> 视为失败
        for v in vals:
            if v in (-1.0, -2.0, -3.0):
                return None
        return {
            'pin': vals[2],          # W
            'v_rms': vals[0],        # V
            'i_rms': vals[1],        # I
            'pf': vals[3],           # PF
            'apparent': vals[4],     # VA
            'reactive': vals[5],     # VAR
            'freq': vals[6],         # FREQ
            'thd': vals[7] if with_thd and len(vals) > 7 else None,
        }

    def read_all(self):
        """空载保护: pin <= 1W 时不读 THD/PF (避免失真值)
        优先批量读取 (FETCh? 带参数, 6.8x 提速; 修复84 批量带 THD,
        消除单独 read_thd 的 1 次额外往返), 失败回退逐项查询。"""
        batch = self.read_all_fetch(with_thd=True)
        if batch is None:
            # THD 积分未完成(-1)等导致整批失败时, 降级为无 THD 批量 (仍单次往返)
            batch = self.read_all_fetch()
        if batch is not None and batch.get('pin') is not None:
            pin = batch.get('pin')
            v_rms = batch.get('v_rms')
            i_rms = batch.get('i_rms')
            freq = batch.get('freq')
            apparent = batch.get('apparent')
            reactive = batch.get('reactive')
        else:
            pin = self.read_power()
            v_rms = self.read_vrms()
            i_rms = self.read_irms()
            freq = self.read_freq()
            apparent = self.read_apparent_power()
            reactive = self.read_reactive_power()
        thd = pf = None
        if pin is not None and pin > 1.0:
            if batch is not None and batch.get('pf') is not None:
                pf = batch.get('pf')
            else:
                pf = self.read_pf()
            if batch is not None and batch.get('thd') is not None:
                thd = batch.get('thd')
            else:
                thd = self.read_thd()
        return {
            'pin': pin, 'v_rms': v_rms, 'i_rms': i_rms,
            'thd': thd, 'pf': pf, 'freq': freq,
            'apparent': apparent, 'reactive': reactive,
        }

    def reset_usb(self):
        # 持锁: 传输层重开 (dispose+connect) 与并发传输互斥
        with self.lock:
            if not self._connected or self.dev is None:
                return
            self._flush()
            self.bTag = 1
            try:
                resp = self.query("*IDN?", timeout=1000)
                if resp and resp not in ('TIMEOUT', '') and 'ERROR' not in resp:
                    return
            except Exception:
                pass
            try:
                ok, _ = self.dev.reset()  # dispose + connect (对齐 pyusb dev.reset)
                self.bTag = 1
                if ok:
                    self.query("*IDN?", timeout=2000)
            except Exception:
                pass

    def disconnect(self):
        """Confirm safety/local commands, then release resources even on failure."""
        with self.lock:
            success = True
            try:
                if self._connected and self.dev is not None:
                    for command in ('SYST:LOC',):
                        try:
                            if self.write(command) != 'OK':
                                success = False
                        except Exception:
                            success = False
            finally:
                self._cleanup_usb()
                self._connected = False
            return success


def _parse_current_harmonics(raw):
    # TRAN:SEP 0 uses commas within groups and semicolons between groups.
    # TRAN:SEP 1 uses semicolons throughout. Both have identical field offsets.
    raw = re.sub(r'^:?(?:FETCH|MEASURE):(?:SCALAR:)?HARMONIC:ARRAY\s+', '', raw.strip(), flags=re.I)
    groups = raw.split(';')
    scalar_count = 10
    # The manual specifies 12 arrays of 101 values. The deployed 66205 also
    # returns a layout with 14 arrays of 102 values. I(k) is still array 2,
    # indexed from DC at 0 through the fundamental at 1.
    layouts = {13: 101, 15: 102}
    flattened_sizes = {scalar_count + (group_count - 1) * size: size
                       for group_count, size in layouts.items()}
    if len(groups) in layouts:
        group_size = layouts[len(groups)]
        groups = [group.split(',') for group in groups]
        if tuple(map(len, groups)) != (scalar_count,) + (group_size,) * (len(groups) - 1):
            raise ValueError('功率计谐波数据结构不完整')
        fields, current = groups[0], groups[2]
    elif len(groups) in flattened_sizes:
        group_size = flattened_sizes[len(groups)]
        fields = groups[:scalar_count]
        current_start = scalar_count + group_size
        current = groups[current_start:current_start + group_size]
    else:
        raise ValueError('功率计谐波数据结构不完整')
    try:
        input_voltage, input_current, pin = map(float, fields[:3])
        thdi = float(fields[8])
        currents = [float(value) for value in current[1:41]]
    except ValueError as exc:
        raise ValueError('功率计谐波数据含无效数值') from exc
    if not all(math.isfinite(value) for value in (input_voltage, input_current, pin, thdi, *currents)):
        raise ValueError('功率计谐波数据缺失或超量程')
    if (input_voltage <= 0 or input_current <= 0 or pin <= 0 or thdi < 0
            or currents[0] <= 0 or any(value < 0 for value in currents)):
        raise ValueError('功率计谐波数据无效，需确认输入信号与量程')
    # The full array's PF slot reports displacement PF on observed 66205
    # firmware. True PF uses the simultaneous total RMS voltage and current.
    apparent_power = input_voltage * input_current
    if not math.isfinite(apparent_power) or apparent_power <= 0 or pin > apparent_power * 1.00001:
        raise ValueError('功率计输入有功功率与视在功率不一致')
    pf = min(1.0, pin / apparent_power)
    percentages = [100 * (value / currents[0]) for value in currents]
    if not all(map(math.isfinite, percentages)):
        raise ValueError('功率计谐波数据无效，基波幅值过低')
    harmonics = [{'order': order, 'current_a': value, 'percent_fundamental': percent}
                 for order, (value, percent) in enumerate(zip(currents, percentages), 1)]
    return dict(input_rms_v=input_voltage, input_rms_a=input_current, pin_w=pin, pf=pf,
                thdi_pct=thdi, harmonics=harmonics)
