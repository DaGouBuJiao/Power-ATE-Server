"""SDM3065X 万用表驱动 (USBTMC 协议, 直接 pyusb 实现)
VID=0xF4EC, PID=0x1203 (Siglent SDM3065X)
"""
from src.instruments.protocols.scpi import matches_identity
import time
from src.instruments.comm_adapter.usbtmc_transport import (
    build_out_frame, build_in_request_frame, next_btag)


def _drv_log(msg):
    """统一走 src.utils.logger (带 run-id 前缀); logger 不可达时静默降级。"""
    try:
        from src.utils.logger import log
        log(msg)
    except Exception:
        pass


class SDM3065X:
    VID = 0xF4EC
    PID = 0x1203

    def __init__(self):
        from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK
        self.dev = self.ep_out = self.ep_in = None
        self._usb_lease = None
        self.bTag = 1
        # 全局 USB 传输锁(RLock, 所有 pyusb 驱动共享):
        # 1) reset/cleanup 与传输互斥 (修复9, 同设备竞争)
        # 2) 跨设备传输串行化 (修复11, libusb backend 跨设备并发堆损坏 0xc0000374)
        self.lock = USB_XFER_LOCK
        self._connected = False
        self._fail_count = 0
        self._read_only_session = False

    def _cleanup_usb(self):
        with self.lock:
            if self.dev is not None:
                if self._usb_lease is not None:
                    self._usb_lease.dispose()
                else:
                    try:
                        import usb.util
                        usb.util.dispose_resources(self.dev)
                    except Exception: pass
            self._usb_lease = None
            self.dev = self.ep_in = self.ep_out = None
            self._connected = False
            self._read_only_session = False

    @staticmethod
    def _is_disconnect_error(e):
        msg = str(e)
        return 'No device' in msg or 'could not access' in msg or 'Entity not found' in msg

    def connect(self, read_only=False):
        """Open a session; read_only=True skips initialization for IDN inspection.

        The explicit identification session also skips SYST:LOC on disconnect.
        This option is not a command sandbox; callers must only issue reads.
        """
        from src.instruments.comm_adapter.usb_backend import get_backend, prepare_usb_runtime
        try:
            prepare_usb_runtime()
            import usb.core, usb.util
        except Exception as exc:
            return False, 'PyUSB runtime initialization failed: %s' % exc
        from src.instruments.comm_adapter.usb_interfaces import (
            active_configuration, find_bulk_interface, UsbInterfaceLease)

        # 整个连接流程持锁: 重连(cleanup+重新claim)与并发测量/探活互斥
        with self.lock:
            if self.dev is not None:
                self._cleanup_usb()

            try:
                backend = get_backend()
                if backend is None:
                    return False, 'libusb-1.0 backend unavailable'
                self.dev = usb.core.find(idVendor=self.VID, idProduct=self.PID, backend=backend)
                if not self.dev:
                    return False, "SDM3065X not found (VID=0x%04X PID=0x%04X)" % (self.VID, self.PID)
                cfg = active_configuration(self.dev)
                intf, self.ep_out, self.ep_in = find_bulk_interface(cfg, 0xFE, 3)
                self._usb_lease = UsbInterfaceLease(self.dev, intf)
                self._usb_lease.claim()

                self.bTag = 1
                self._connected = True
                self._read_only_session = bool(read_only)
                if not read_only:
                    if self.write("*CLS") != 'OK':
                        self._cleanup_usb()
                        return False, 'connect initialization failed: *CLS'
                    time.sleep(0.1)
                idn = self.query("*IDN?", timeout=1500)
                if matches_identity(idn, 'SIGLENT', ('SDM3065X',)):
                    if read_only:
                        return True, idn.strip()
                    for command in ('CONF:VOLT:DC AUTO', 'SYST:REM'):
                        if self.write(command) != 'OK':
                            self._cleanup_usb()
                            return False, 'connect initialization failed: ' + command
                        time.sleep(0.05)
                    return True, idn.strip()
                last_err = "IDN failed: %s" % (idn or 'empty')
                self._cleanup_usb()
            except Exception as e:
                from src.instruments.comm_adapter.libusb_transport import _transport_error
                last_err = str(_transport_error(e))
                self._cleanup_usb()
            return False, last_err

    def _flush(self, deadline=None):
        for _ in range(3):
            try:
                self.ep_in.read(512, timeout=min(80, deadline.milliseconds()) if deadline is not None else 80)
            except Exception:
                break

    def _clear_stall(self):
        if self.dev is None: return
        try: self.dev.clear_halt(self.ep_in)
        except Exception: pass
        try: self.dev.clear_halt(self.ep_out)
        except Exception: pass

    def _reset_endpoint(self):
        # 必须持锁: clear_halt/flush 与并发 bulk 传输同时操作同一句柄会堆损坏
        with self.lock:
            self._clear_stall()
            self._flush()
            self.bTag = 1

    def _send_usbtmc(self, msg):
        # 帧构造统一至 usbtmc_transport 纯函数 (#33 续56); 传输体仍 pyusb 不动
        p = build_out_frame(self.bTag, msg)
        try:
            if self.ep_out is not None:
                self.ep_out.write(p)
            else:
                self.dev.write(p)
            self.bTag = next_btag(self.bTag)
            time.sleep(0.05)
            return True
        except Exception as e:
            if self._is_disconnect_error(e):
                self._connected = False
            self._clear_stall()
            return False

    def _send_in_req(self):
        h2 = build_in_request_frame(self.bTag, 512)
        try:
            if self.ep_out is not None:
                self.ep_out.write(h2)
            else:
                self.dev.write(h2)
            self.bTag = next_btag(self.bTag)
            time.sleep(0.08)
            return True
        except Exception as e:
            if self._is_disconnect_error(e):
                self._connected = False
            self._clear_stall()
            return False

    def write(self, cmd):
        # 修复166续56 #30: 归一化返回 'OK'/'ERROR' (对齐 it7324/chroma66205) —
        # 旧实现失败全静默 (未连接时连 None 都不给), 上层无法感知配置写丢失。
        # 全库调用点均在本文件内 (connect 序列/SYST:LOC), 无外部契约破坏。
        with self.lock:
            if not self._connected or self.ep_out is None:
                return 'ERROR'
            self._flush()
            return 'OK' if self._send_usbtmc(cmd.encode('ascii')) else 'ERROR'

    def query(self, cmd, timeout=3000):
        from src.instruments.comm_adapter.byte_transport import EndpointByteTransport, UsbByteTransport
        from src.instruments.comm_adapter.deadline import Deadline
        from src.instruments.protocols.usbtmc import query_text
        from src.instruments.results import ResultCode
        with self.lock:
            if not self._connected or (self.ep_out is None and self.dev is None):
                return 'ERROR'
            try:
                deadline = Deadline(max(float(timeout), 0) / 1000)
                if deadline.expired:
                    return 'TIMEOUT'
                self._flush(deadline)
                wire = (EndpointByteTransport(self.ep_out, self.ep_in) if self.ep_out is not None
                        else UsbByteTransport(self.dev))
                result, self.bTag = query_text(wire, cmd, self.bTag, deadline)
                if result.ok:
                    return result.value
                if self._is_disconnect_error(result.message):
                    self._connected = False
                if result.code is ResultCode.TRANSPORT_ERROR:
                    self._clear_stall()
                return 'TIMEOUT' if result.code is ResultCode.TIMEOUT else 'ERROR'
            except Exception:
                return 'ERROR'

    def _safe_query(self, cmd, timeout=3000):
        for _ in range(3):
            resp = self.query(cmd, timeout=timeout)
            if resp and resp not in ('TIMEOUT', '', 'ERROR'):
                self._fail_count = 0
                return resp
            time.sleep(0.1)
        self._reset_endpoint()
        return None

    def read_voltage(self):
        resp = self._safe_query("READ?")
        if resp:
            try:
                return float(resp.strip())
            except ValueError:
                return None
        self._fail_count += 1
        if self._fail_count >= 5:
            self._reset_endpoint()
            self._fail_count = 0
        return None

    def disconnect(self):
        with self.lock:
            success = True
            try:
                if self._connected and not self._read_only_session:
                    success = self.write('SYST:LOC') == 'OK'
            except Exception:
                success = False
            finally:
                self._cleanup_usb()
            return success
