"""IT7324 AC Source 驱动 (USBTMC 协议, WinUSB 直调传输层)
VID=0xFFFF, PID=0x7300
"""
from src.instruments.protocols.scpi import matches_identity
import time
import sys
from src.instruments.comm_adapter.winusb_transport import (
    WinUsbTransport, WinUsbTimeoutError)
if sys.platform != 'win32':
    from src.instruments.comm_adapter.libusb_transport import LibUsbTransport as WinUsbTransport
from src.instruments.comm_adapter.usbtmc_transport import (
    build_out_frame, next_btag)


def _drv_log(msg):
    """统一走 src.utils.logger (带 run-id 前缀); logger 不可达时静默降级。"""
    try:
        from src.utils.logger import log
        log(msg)
    except Exception:
        pass


class IT7324:
    VID = 0xFFFF
    PID = 0x7300

    def __init__(self):
        self.dev = WinUsbTransport(self.VID, self.PID)
        self.bTag = 1
        # 设备级轻量锁 (仅同设备操作原子; 跨设备无竞争, 无需全局 USB 锁。
        # 历史: libusb backend 跨设备并发堆损坏 0xc0000374 -> 全局 RLock -> 本方案
        # WinUSB 句柄级并发安全, 锁随传输层下沉到单设备实例)
        self.lock = self.dev.lock
        self._connected = False

    def _cleanup_usb(self):
        with self.lock:
            if self.dev is not None:
                try:
                    self.dev.dispose()
                except Exception:
                    pass
            # pyusb 时代 dev.reset() 是设备级复位; WinUSB 栈下句柄完全释放
            # (WinUsb_Free+CloseHandle) 后重开即可, 由 connect 重新建立
            self._connected = False

    def connect(self):
        with self.lock:
            if self._connected and self.dev is not None:
                return True, "already connected"

            self._cleanup_usb()
            if self.dev is None:
                # 句柄可能已被 ConnectionManager._force_release_handles 置空, 重建
                self.dev = WinUsbTransport(self.VID, self.PID)
                # 修复93: 不在此重绑定 self.lock — 锁内换锁会让并发线程读到新锁、
                # 与持旧锁线程不同步 (两个 connect 上下文各持一把锁)。self.lock
                # 继续引用旧锁对象 (仍存活), 设备级并发由 WinUsbTransport 内部
                # 自锁兜底, write/query 的锁仅做粗粒度互斥。

            ok, err = self.dev.connect()
            if not ok:
                return False, err

            try:
                if self.write("*CLS") != 'OK':
                    self._cleanup_usb()
                    return False, 'connect 初始化写失败: *CLS'
                time.sleep(0.02)
                idn = self.query("*IDN?", timeout=1500)
                if matches_identity(idn, 'ITECH', ('IT7324',)):
                    for command in ('SYST:REM', 'OUTP OFF'):
                        if self.write(command) != 'OK':
                            self._cleanup_usb()
                            return False, 'connect 初始化写失败: ' + command
                        time.sleep(0.02)
                    self._connected = True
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
        # 帧构造统一至 usbtmc_transport 纯函数 (#33 续56, 逐字节等价有单测锁)
        self.dev.write(build_out_frame(self.bTag, msg))
        self.bTag = next_btag(self.bTag)
        time.sleep(0.05)

    def write(self, cmd):
        with self.lock:
            if self.dev is None:
                # 修复93: 归一化 (AGENTS.md 高风险区7) — 无设备返回 'ERROR',
                # 不裸抛 RuntimeError (健康检查/测量线程会被打崩)
                return 'ERROR'
            # 写路径不做 _flush: 命令-响应严格配对, 写后不读; 残留缓冲由下一次
            # query 的 _flush 清理 (每次 query 固定省 80ms 超时读, AC 控制按钮提速)
            try:
                self._send_out_frame(cmd.encode('ascii'))
                return 'OK'
            except WinUsbTimeoutError:
                return 'TIMEOUT'
            except Exception:
                return 'ERROR'

    def query(self, cmd, timeout=3000):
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
                result, self.bTag = query_text(UsbByteTransport(self.dev), cmd, self.bTag, deadline)
                if result.ok:
                    return result.value
                return 'TIMEOUT' if result.code is ResultCode.TIMEOUT else 'ERROR'
            except Exception:
                return 'ERROR'

    def set_vf(self, v, f):
        # 单次锁获取内连续两次写: 同设备操作原子 (设备级锁, 无跨设备竞争,
        # 面板缓存线程/测量线程的等锁开销已随全局锁消失)
        with self.lock:
            r1 = self.write("SOUR:VOLT %.1f" % v)
            time.sleep(0.05)
            r2 = self.write("SOUR:FREQ %.2f" % f)
        time.sleep(0.05)
        # 修复166续56 #28: 写返回值不再被丢弃 — FREQ 写失败时电压/频率失步曾
        # 完全无人知。记日志并返回 bool; 全库 20+ 调用点均为语句调用 (忽略返回
        # 值), 向后兼容, 失败重试仍归上层测试流程语义, 驱动不自动重发。
        if r1 != 'OK' or r2 != 'OK':
            _drv_log('[IT7324] set_vf(%sV/%sHz) 部分写失败: VOLT=%s FREQ=%s'
                     % (v, f, r1, r2))
            return False
        return True

    def set_output(self, on):
        r = self.write("OUTP %s" % ("ON" if on else "OFF"))
        time.sleep(0.1)
        if r != 'OK':
            _drv_log('[IT7324] set_output(%s) 写失败: %s' % (on, r))
            return False
        return True

    @staticmethod
    def _pv(raw):
        """量测响应 → float; 归一化标记 ('' / None / 'TIMEOUT' / 'ERROR') 或
        垃圾响应 → None (逐通道独立, 不再三值连坐)。"""
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    def measure_vi(self):
        # 修复166续56 #26: 旧实现任一通道失败 → 三值全 None (成功的两通道被
        # 连带丢弃, 且 TIMEOUT/ERROR/垃圾响应不可区分)。改为逐值解析: 失败通道
        # 单独 None, 失败类别按原生命名记日志。调用方 (test_engine :477/:2167/
        # :2561 等) 本就逐值判 None, 契约不变。
        if not self._connected or self.dev is None:
            return None, None, None
        out = []
        for name, cmd in (('V', 'MEAS:VOLT?'), ('I', 'MEAS:CURR?'), ('P', 'MEAS:POW?')):
            raw = self.query(cmd)
            val = self._pv(raw)
            if val is None:
                reason = raw if raw in ('TIMEOUT', 'ERROR', '') else 'garbage'
                _drv_log('[IT7324] measure %s 失败 (%s: %r)' % (name, reason, raw))
            out.append(val)
        return out[0], out[1], out[2]

    def disconnect(self):
        """Confirm safety/local commands, then release resources even on failure."""
        with self.lock:
            success = True
            try:
                if self._connected and self.dev is not None:
                    for command in ('OUTP OFF', 'SYST:LOC'):
                        try:
                            if self.write(command) != 'OK':
                                success = False
                        except Exception:
                            success = False
            finally:
                self._cleanup_usb()
                self._connected = False
            return success
