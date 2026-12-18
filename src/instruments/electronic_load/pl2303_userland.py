# -*- coding: utf-8 -*-
"""PL2303 用户态驱动 (pyusb 实现) — PL2303 USB-转串口芯片的纯用户态驱动"""
import struct
import threading
import time
from src.instruments.comm_adapter.deadline import Deadline

PL2303_VID = 0x067B
PL2303_KNOWN_PIDS = (
    0x2303, 0x23a3, 0x23b1, 0x23b2, 0x23c3,
    0x23d3, 0x23e3, 0x23f3, 0x2423, 0x6095,
)


class Pl2303Serial:

    def __init__(self, port=None, baudrate=9600, bytesize=8, parity='N',
                 stopbits=1, timeout=1, write_timeout=1,
                 vendor=None, product=None):
        self._baudrate = int(baudrate)
        self._bytesize = int(bytesize)
        self._parity = (parity or 'N').upper()
        self._stopbits = stopbits
        self._timeout = timeout
        self._write_timeout = write_timeout
        self._vid = int(vendor) if vendor else PL2303_VID
        self._pid = int(product) if product else None
        self._dev = None
        self._usb_lease = None
        self._ep_out = None
        self._ep_in = None
        self._ep_int = None
        # 全局 USB 传输锁: 与其他 pyusb 驱动共享, 避免 libusb 跨设备并发堆损坏 (修复11)
        from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK
        self._lock = USB_XFER_LOCK
        self._pending = b''
        self._closed = False
        self.is_open = False
        # 状态字段锁: 保护 is_open/_pending/_ep_*/_dev/_closed 并发读写,
        # 与全局 USB 传输锁 (self._lock) 分层: 短持锁取状态, bulk 传输仍走细粒度 USB 锁
        self._state_lock = threading.Lock()
        self._open()

    def _find_device(self):
        from src.instruments.comm_adapter.usb_backend import prepare_usb_runtime
        prepare_usb_runtime()
        import usb.core
        from src.instruments.comm_adapter.usb_backend import get_backend
        if self._pid:
            return usb.core.find(idVendor=self._vid, idProduct=self._pid, backend=get_backend())
        for pid in PL2303_KNOWN_PIDS:
            dev = usb.core.find(idVendor=self._vid, idProduct=pid, backend=get_backend())
            if dev:
                self._pid = pid
                return dev
        return None

    def _open(self):
        from src.instruments.comm_adapter.usb_backend import prepare_usb_runtime
        prepare_usb_runtime()
        import usb.core, usb.util
        from src.instruments.comm_adapter.usb_interfaces import (
            active_configuration, find_bulk_interface, UsbInterfaceLease)
        # 全程持全局 USB 锁: 枚举/claim/ctrl_transfer 与其他 pyusb 设备并发传输互斥 (修复12)
        with self._lock:
            ok = False
            try:
                dev = self._find_device()
                if not dev:
                    raise IOError("PL2303 device not found (VID=0x%04X)" % self._vid)
                self._dev = dev
                cfg = active_configuration(dev)
                intf, self._ep_out, self._ep_in = find_bulk_interface(cfg)
                for ep in intf:
                    attrib = ep.bmAttributes
                    addr = ep.bEndpointAddress
                    direction = usb.util.endpoint_direction(addr)
                    if usb.util.endpoint_type(attrib) == usb.util.ENDPOINT_TYPE_BULK:
                        if direction == usb.util.ENDPOINT_OUT:
                            self._ep_out = ep
                        elif direction == usb.util.ENDPOINT_IN:
                            self._ep_in = ep
                    elif usb.util.endpoint_type(attrib) == usb.util.ENDPOINT_TYPE_INTR and direction == usb.util.ENDPOINT_IN:
                        self._ep_int = ep
                if not self._ep_out or not self._ep_in:
                    raise IOError("PL2303: missing bulk endpoints (out=%s in=%s)"
                                  % (self._ep_out is not None, self._ep_in is not None))
                self._usb_lease = UsbInterfaceLease(dev, intf)
                self._usb_lease.claim()

                try:
                    dev.ctrl_transfer(0x40, 0x00, 0x0008, 0)
                except Exception:
                    pass
                try:
                    dev.ctrl_transfer(0x40, 0x00, 0x0009, 0)
                except Exception:
                    pass
                self._set_line_coding(self._baudrate, self._bytesize, self._parity, self._stopbits)
                try:
                    dev.ctrl_transfer(0x40, 0x01, 0x0303, 0)
                except Exception:
                    pass
                for _ in range(3):
                    try:
                        self._ep_in.read(64, timeout=20)
                    except Exception:
                        break
                with self._state_lock:
                    self.is_open = True
                    self._closed = False
                ok = True
            finally:
                if not ok:
                    # 打开中途失败 (get_active_configuration/端点枚举/line coding 等):
                    # 释放已占用的 USB 资源, 否则 __init__ 中断后调用方拿不到对象,
                    # 句柄/接口残留直至进程退出 (USB 泄漏, 重连必然失败)
                    try:
                        if self._usb_lease is not None:
                            self._usb_lease.dispose()
                        elif self._dev is not None:
                            usb.util.dispose_resources(self._dev)
                    except Exception:
                        pass
                    with self._state_lock:
                        self._dev = None
                        self._usb_lease = None
                        self._ep_out = None
                        self._ep_in = None
                        self._ep_int = None
                        self.is_open = False

    def _set_line_coding(self, baudrate, bytesize, parity, stopbits):
        stop_val = {1: 0, 1.5: 1, 2: 2}.get(stopbits, 0)
        par_val = {'N': 0, 'O': 1, 'E': 2, 'M': 3, 'S': 4}.get(parity, 0)
        data = struct.pack('<IBBB', int(baudrate), stop_val, par_val, int(bytesize))
        try:
            self._dev.ctrl_transfer(0x21, 0x20, 0, 0, data)
            return
        except Exception:
            pass
        try:
            self._dev.ctrl_transfer(0x40, 0x01, 0, 0, data)
        except Exception as e:
            raise IOError("PL2303 set_line_coding failed: %s" % e)

    @property
    def timeout(self):
        return self._timeout

    @timeout.setter
    def timeout(self, value):
        self._timeout = value

    @property
    def write_timeout(self):
        return self._write_timeout

    @write_timeout.setter
    def write_timeout(self, value):
        self._write_timeout = value

    @property
    def in_waiting(self):
        with self._state_lock:
            if not self.is_open:
                return 0
            if self._pending:
                return len(self._pending)
            ep_in = self._ep_in
        if ep_in is None:
            return 0
        try:
            with self._lock:
                data = ep_in.read(512, timeout=1)
            if data:
                with self._state_lock:
                    if not self.is_open:
                        return 0
                    self._pending += bytes(data)
                    return len(self._pending)
        except Exception:
            pass
        return 0

    def reset_input_buffer(self):
        with self._state_lock:
            self._pending = b''
            if not self.is_open:
                return
            ep_in = self._ep_in
        if ep_in is None:
            return
        for _ in range(5):
            try:
                with self._lock:
                    ep_in.read(64, timeout=10)
            except Exception:
                break

    def reset_output_buffer(self):
        pass

    def write(self, data):
        with self._state_lock:
            if not self.is_open:
                raise IOError("PL2303: port not open")
            ep_out = self._ep_out
        if ep_out is None:
            raise IOError("PL2303: port not open")
        data = bytes(data)
        deadline = Deadline(self._write_timeout or 1, clock=time.monotonic)
        with self._lock:
            try:
                off = 0
                total = len(data)
                while off < total:
                    chunk = data[off:off + 256]
                    n = ep_out.write(chunk, timeout=deadline.milliseconds())
                    if type(n) is not int or n <= 0 or n > len(chunk):
                        raise IOError("PL2303 invalid write count: %r" % n)
                    off += n
                return total
            except Exception as e:
                raise IOError("PL2303 write error: %s" % e)

    def read(self, size=1):
        with self._state_lock:
            if not self.is_open or size <= 0:
                return b''
            pending = self._pending
            self._pending = b''
        result = b''
        if pending:
            take = min(size, len(pending))
            result = pending[:take]
            with self._state_lock:
                self._pending = pending[take:]
            if len(result) >= size:
                return result
        read_timeout = self._timeout
        deadline = Deadline(read_timeout, clock=time.monotonic) if read_timeout else None
        while len(result) < size:
            remaining = size - len(result)
            if deadline is not None:
                try:
                    remain_ms = deadline.milliseconds()
                except TimeoutError:
                    break
            elif read_timeout == 0:
                # timeout=0: 非阻塞语义, 单次 1ms 读尝试后即返回 (不再走 100ms 阻塞读)
                remain_ms = 1
            else:
                remain_ms = 100
            with self._state_lock:
                if not self.is_open:
                    break
                ep_in = self._ep_in
            if ep_in is None:
                break
            try:
                # 细粒度持锁: 仅包裹单次 bulk read, 避免长轮询占用全局 USB 锁阻塞其他设备
                with self._lock:
                    data = ep_in.read(max(remaining, 64), timeout=remain_ms)
                if data:
                    chunk = bytes(data)
                    if len(chunk) > remaining:
                        result += chunk[:remaining]
                        with self._state_lock:
                            self._pending = chunk[remaining:] + self._pending
                    else:
                        result += chunk
                    if len(result) >= size:
                        break
                if read_timeout == 0:
                    break  # Nonblocking reads make one native attempt even for an empty reply.
            except Exception:
                if deadline is None or deadline.expired:
                    break
                time.sleep(min(0.005, deadline.remaining))
        return result

    def flush(self):
        pass

    def close(self):
        with self._state_lock:
            if self._closed:
                return
            self._closed = True
            self.is_open = False
            dev = self._dev
        # 持全局 USB 锁: dispose 与其他 pyusb 设备并发传输互斥 (修复12)
        with self._lock:
            try:
                if dev:
                    dev.ctrl_transfer(0x40, 0x01, 0x0000, 0)
            except Exception:
                pass
            try:
                import usb.util
                if self._usb_lease is not None:
                    self._usb_lease.dispose()
                elif dev is not None:
                    usb.util.dispose_resources(dev)
            except Exception:
                pass
            with self._state_lock:
                self._dev = None
                self._usb_lease = None
                self._ep_out = None
                self._ep_in = None
                self._ep_int = None


def find_pl2303():
    from src.instruments.comm_adapter.usb_backend import get_backend, USB_XFER_LOCK, prepare_usb_runtime
    prepare_usb_runtime()
    import usb.core
    out = []
    # 持全局 USB 锁枚举 (修复12)
    with USB_XFER_LOCK:
        for pid in PL2303_KNOWN_PIDS:
            if usb.core.find(idVendor=PL2303_VID, idProduct=pid, backend=get_backend()):
                out.append((PL2303_VID, pid))
    return out
