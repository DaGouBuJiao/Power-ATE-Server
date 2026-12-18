"""WinUSB 直调传输层 (Windows 专属, 绕过 pyusb/libusb)

直接 ctypes 调用微软 WinUSB API (winusb.dll) + SetupAPI 枚举设备路径。
- 每设备实例独立句柄, 跨设备并发安全 → 无需全局 USB 锁 (修复11 的 0xc0000374
  libusb native 堆损坏根源消除, libusb Windows backend 全局单 context 竞态不再存在)
- 每设备实例自持轻量 RLock: 同设备多线程操作保持原子 (flush+send+read 不交错)
- USBTMC 协议帧构造/解析在驱动层, 本层只做传输 (bulk read/write/pipe reset)

关键实现要点 (2026-08 实机验证):
- CreateFile 必须带 FILE_FLAG_OVERLAPPED, 否则 WinUsb_Initialize 失败 err=6
- OVERLAPPED 句柄下所有 ReadPipe/WritePipe/ControlTransfer 必须传 OVERLAPPED 结构
  (lpOverlapped=NULL 时报 87/31); 超时由 WaitForSingleObject 控制, 超时后 AbortPipe
- 传输完成后的实际字节数必须经 GetOverlappedResult 获取! LengthTransferred 参数
  在异步完成路径下不更新 (保持 0), 曾导致"写成功 0 字节/读 ZLP"假象
- 端点 PipeID 即端点地址, 必须经 ControlTransfer GET_DESCRIPTOR 动态解析
  (IT7324: IN=0x82; SDM3065X: IN=0x81; Chroma66205: IN=0x86, 无行业约定)

平台: 仅 win32。非 Windows 平台 connect 返回失败, 调用方应回退 libusb 路径
(macOS 保持原 pyusb 实现)。
"""
import ctypes
import logging
import re
import sys
import threading
from ctypes import wintypes

_WIN = sys.platform == 'win32'

# 传输层错误日志 (低层传输不依赖应用层日志, 避免耦合; WARNING 及以上
# 在未配置 handler 时走 Python 兜底输出到 stderr, 服务端控制台可见)
_wlog = logging.getLogger('winusb_transport').warning

# ---- 异常定义 (驱动层 except 用) ----
class WinUsbTimeoutError(Exception):
    """传输超时 (对应 pyusb USBTimeoutError 语义, 驱动归一化为 'TIMEOUT')"""


class WinUsbError(Exception):
    """传输错误 (对应 pyusb USBError 语义, 驱动归一化为 'ERROR')"""


if _WIN:
    _kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    _setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
    _winusb = ctypes.WinDLL('winusb', use_last_error=True)

    # ---- 常量 ----
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    FILE_SHARE_READ = 0x1
    FILE_SHARE_WRITE = 0x2
    OPEN_EXISTING = 3
    FILE_ATTRIBUTE_NORMAL = 0x80
    FILE_FLAG_OVERLAPPED = 0x40000000
    DIGCF_PRESENT = 0x2
    DIGCF_DEVICEINTERFACE = 0x10
    ERROR_IO_PENDING = 997
    ERROR_SEM_TIMEOUT = 121
    WAIT_OBJECT_0 = 0
    WAIT_TIMEOUT = 258
    USB_ENDPOINT_DIRECTION_IN = 0x80

    class GUID(ctypes.Structure):
        _fields_ = [
            ('Data1', wintypes.DWORD),
            ('Data2', wintypes.WORD),
            ('Data3', wintypes.WORD),
            ('Data4', ctypes.c_ubyte * 8),
        ]

    # GUID_DEVINTERFACE_USB_DEVICE (A5DCBF10-6530-11D2-901F-00C04FB951ED)
    GUID_DEVINTERFACE_USB_DEVICE = GUID(
        0xA5DCBF10, 0x6530, 0x11D2, (0x90, 0x1F, 0x00, 0xC0, 0x4F, 0xB9, 0x51, 0xED))

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _fields_ = [
            ('cbSize', wintypes.DWORD),
            ('InterfaceClassGuid', GUID),
            ('Flags', wintypes.DWORD),
            ('Reserved', ctypes.POINTER(wintypes.ULONG)),
        ]

    class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
        _fields_ = [
            ('cbSize', wintypes.DWORD),
            ('DevicePath', wintypes.WCHAR * 1),
        ]

    class USB_INTERFACE_DESCRIPTOR(ctypes.Structure):
        _fields_ = [
            ('bLength', ctypes.c_ubyte),
            ('bDescriptorType', ctypes.c_ubyte),
            ('bInterfaceNumber', ctypes.c_ubyte),
            ('bAlternateSetting', ctypes.c_ubyte),
            ('bNumEndpoints', ctypes.c_ubyte),
            ('bInterfaceClass', ctypes.c_ubyte),
            ('bInterfaceSubClass', ctypes.c_ubyte),
            ('bInterfaceProtocol', ctypes.c_ubyte),
            ('iInterface', ctypes.c_ubyte),
        ]

    class WINUSB_PIPE_INFORMATION_EX(ctypes.Structure):
        """QueryPipeEx 返回: 端点类型/地址/最大包长 (对齐 winusbio.h:
        PipeType DWORD + PipeId UCHAR + MaximumPacketSize USHORT + Interval UCHAR,
        sizeof=12)。旧实现 MaximumPacketSize 误用 c_ubyte, Python 结构仅 8 字节,
        API 写入 12 字节 -> 4 字节堆越界写 (0xc0000374 同类内存破坏隐患)。"""
        _fields_ = [
            ('PipeType', wintypes.DWORD),   # USBD_PIPE_TYPE (enum = int)
            ('PipeId', ctypes.c_ubyte),
            ('MaximumPacketSize', wintypes.USHORT),
            ('Interval', ctypes.c_ubyte),
        ]

    USBD_PIPE_TYPE_BULK = 2

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [
            ('Internal', ctypes.c_void_p),
            ('InternalHigh', ctypes.c_void_p),
            ('Offset', wintypes.DWORD),
            ('OffsetHigh', wintypes.DWORD),
            ('hEvent', wintypes.HANDLE),
        ]

    # ---- SetupAPI ----
    _setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    _setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
    _setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
    _setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), wintypes.DWORD,
        ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
    _setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
    _setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p]
    _setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL
    _setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]

    # ---- WinUSB ----
    _winusb.WinUsb_Initialize.restype = wintypes.BOOL
    _winusb.WinUsb_Initialize.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HANDLE)]
    _winusb.WinUsb_Free.restype = wintypes.BOOL
    _winusb.WinUsb_Free.argtypes = [wintypes.HANDLE]
    _winusb.WinUsb_QueryInterfaceSettings.restype = wintypes.BOOL
    _winusb.WinUsb_QueryInterfaceSettings.argtypes = [
        wintypes.HANDLE, ctypes.c_ubyte, ctypes.POINTER(USB_INTERFACE_DESCRIPTOR)]
    _winusb.WinUsb_ReadPipe.restype = wintypes.BOOL
    _winusb.WinUsb_ReadPipe.argtypes = [
        wintypes.HANDLE, ctypes.c_ubyte, ctypes.c_void_p, wintypes.ULONG,
        ctypes.POINTER(wintypes.ULONG), ctypes.c_void_p]
    _winusb.WinUsb_WritePipe.restype = wintypes.BOOL
    _winusb.WinUsb_WritePipe.argtypes = [
        wintypes.HANDLE, ctypes.c_ubyte, ctypes.c_void_p, wintypes.ULONG,
        ctypes.POINTER(wintypes.ULONG), ctypes.c_void_p]
    _winusb.WinUsb_ResetPipe.restype = wintypes.BOOL
    _winusb.WinUsb_ResetPipe.argtypes = [wintypes.HANDLE, ctypes.c_ubyte]
    _winusb.WinUsb_AbortPipe.restype = wintypes.BOOL
    _winusb.WinUsb_AbortPipe.argtypes = [wintypes.HANDLE, ctypes.c_ubyte]
    _winusb.WinUsb_QueryPipeEx.restype = wintypes.BOOL
    _winusb.WinUsb_QueryPipeEx.argtypes = [
        wintypes.HANDLE, ctypes.c_ubyte, ctypes.c_ubyte,
        ctypes.POINTER(WINUSB_PIPE_INFORMATION_EX)]

    # ---- kernel32 ----
    _kernel32.CreateFileW.restype = wintypes.HANDLE
    _kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CreateEventW.restype = wintypes.HANDLE
    _kernel32.CreateEventW.argtypes = [
        ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    _kernel32.WaitForSingleObject.restype = wintypes.DWORD
    _kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _kernel32.GetOverlappedResult.restype = wintypes.BOOL
    _kernel32.GetOverlappedResult.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]

    _VIDPID_RE = re.compile(r'vid_([0-9a-f]{4})&pid_([0-9a-f]{4})', re.IGNORECASE)

    def _get_last_error():
        return ctypes.get_last_error()

    def _usb_device_paths():
        """SetupAPI 枚举全部 USB 设备接口路径 -> [(vid, pid, path)] (仅 WinUSB/可打开接口)"""
        out = []
        hinfo = _setupapi.SetupDiGetClassDevsW(
            ctypes.byref(GUID_DEVINTERFACE_USB_DEVICE), None, None,
            DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
        if hinfo == wintypes.HANDLE(-1).value or not hinfo:
            return out
        try:
            idx = 0
            while True:
                ifd = SP_DEVICE_INTERFACE_DATA()
                ifd.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
                if not _setupapi.SetupDiEnumDeviceInterfaces(
                        hinfo, None, ctypes.byref(GUID_DEVINTERFACE_USB_DEVICE), idx,
                        ctypes.byref(ifd)):
                    break
                idx += 1
                need = wintypes.DWORD(0)
                _setupapi.SetupDiGetDeviceInterfaceDetailW(
                    hinfo, ctypes.byref(ifd), None, 0, ctypes.byref(need), None)
                if not need.value:
                    continue
                buf = ctypes.create_string_buffer(need.value)
                detail_p = ctypes.cast(
                    buf, ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W))
                detail_p.contents.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W)
                if not _setupapi.SetupDiGetDeviceInterfaceDetailW(
                        hinfo, ctypes.byref(ifd), detail_p, need.value,
                        ctypes.byref(need), None):
                    continue
                # DevicePath 是变长宽字符串, 结构内 WCHAR[1] 仅占位,
                # 用 wstring_at 按字段偏移读取 (ctypes 属性访问只取首字符)
                path = ctypes.wstring_at(
                    ctypes.addressof(detail_p.contents)
                    + SP_DEVICE_INTERFACE_DETAIL_DATA_W.DevicePath.offset)
                m = _VIDPID_RE.search(path)
                if not m:
                    continue
                out.append((int(m.group(1), 16), int(m.group(2), 16), path))
        finally:
            _setupapi.SetupDiDestroyDeviceInfoList(hinfo)
        return out

    def find_usb_device_path(vid, pid):
        for v, p, path in _usb_device_paths():
            if v == vid and p == pid:
                return path
        return None

    def usb_device_exists(vid, pid):
        return find_usb_device_path(vid, pid) is not None

    def find_all_usb_devices():
        """审计用: 返回当前存在的全部 USB 设备 (vid, pid) 列表"""
        return [(v, p) for v, p, _ in _usb_device_paths()]

else:

    def find_usb_device_path(vid, pid):
        return None

    def usb_device_exists(vid, pid):
        return False

    def find_all_usb_devices():
        return []


class WinUsbTransport:
    """单台 USBTMC 设备的 WinUSB 传输层 (Windows 专属)。

    用法 (驱动层):
        self.dev = WinUsbTransport(vid, pid)
        self.lock = self.dev.lock      # 同设备原子操作锁 (轻量 RLock)
        ok, err = self.dev.connect()   # 枚举+打开+初始化+动态取 bulk pipe
        data = self.dev.read(512, timeout=3000)   # 超时抛 WinUsbTimeoutError
        self.dev.write(frame)          # 失败抛 WinUsbError
        self.dev.dispose()             # WinUsb_Free + CloseHandle
        self.dev.reset()               # dispose + connect (替代 pyusb dev.reset())
    """

    def __init__(self, vid, pid):
        self.vid = vid
        self.pid = pid
        self.lock = threading.RLock()
        self._path = None
        self._dev_handle = None      # CreateFile 句柄
        self._handle = None          # WINUSB_INTERFACE_HANDLE
        self.pipe_in = None          # bulk IN PipeID (= 端点地址)
        self.pipe_out = None         # bulk OUT PipeID (= 端点地址)
        # 超时且取消未完成的事件句柄 (驱动可能仍在引用, 不能立即关闭),
        # 延迟到 dispose() 统一收口, 防 UAF/0xc0000374
        self._leaked_events = []

    # ---- 连接/释放 ----
    def _probe_alive(self):
        """轻量探活: 已有句柄发 80ms 短超时读, 无 WinUsbError 视为可用。

        修复93: 设备物理拔插后旧句柄失效, connect() 原逻辑直接报成功导致后续
        read/write 持续 WinUsbError 直到 dispose/reset。读超时 (TIMEOUT) 视为
        存活 (设备安静期无数据属正常), 仅 WinUsbError 判失效。
        """
        try:
            if self._handle is None:
                return False
            buf = (ctypes.c_ubyte * 1)()
            self._io('read', self.pipe_in, buf, 1, 80)
            return True
        except WinUsbTimeoutError:
            return True  # 超时 = 句柄仍有效, 只是无数据
        except Exception:
            return False

    def connect(self):
        """建立传输: 返回 (True, '') 或 (False, 错误原因)"""
        if not _WIN:
            return False, "WinUSB transport only supported on Windows"
        with self.lock:
            if self._handle is not None:
                # 修复93: 设备物理拔插后旧句柄失效, 原逻辑直接报成功导致后续
                # read/write 持续 WinUsbError 直到 dispose/reset — 加轻量探活
                # (短超时空读), 失效则关闭句柄重开
                if self._probe_alive():
                    return True, ''
                self._close_handles()
            path = find_usb_device_path(self.vid, self.pid)
            if not path:
                return False, "%04X:%04X not found (WinUSB)" % (self.vid, self.pid)
            self._path = path
            # 必须 FILE_FLAG_OVERLAPPED (实机: 缺失时 WinUsb_Initialize 失败 err=6)
            h = _kernel32.CreateFileW(
                path, GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
                FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED, None)
            if h == wintypes.HANDLE(-1).value or not h:
                err = _get_last_error()
                return False, "CreateFile failed: %s" % err
            self._dev_handle = h
            wh = wintypes.HANDLE()
            if not _winusb.WinUsb_Initialize(h, ctypes.byref(wh)):
                err = _get_last_error()
                self._close_handles()
                return False, "WinUsb_Initialize failed: %s" % err
            self._handle = wh.value
            iface = USB_INTERFACE_DESCRIPTOR()
            if not _winusb.WinUsb_QueryInterfaceSettings(self._handle, 0, ctypes.byref(iface)):
                err = _get_last_error()
                self.dispose()
                return False, "QueryInterfaceSettings failed: %s" % err
            try:
                self._query_pipes()
            except WinUsbError as e:
                self.dispose()
                return False, "endpoint query failed: %s" % e
            return True, ''

    def _query_pipes(self):
        """遍历接口端点, 经 WinUsb_QueryPipeEx 解析 bulk IN/OUT PipeID。

        WinUSB 的 PipeID 即端点地址。实测三台仪器端点无行业约定:
        IT7324 IN=0x82 / SDM3065X IN=0x81 / Chroma66205 IN=0x86,
        必须按描述符解析。
        注: 不依赖 ControlTransfer (实测 WinUsb_ControlTransfer 在
        USBTMC 设备上 GetOverlappedResult 失败 err=31)。
        """
        iface = USB_INTERFACE_DESCRIPTOR()
        if not _winusb.WinUsb_QueryInterfaceSettings(self._handle, 0, ctypes.byref(iface)):
            raise WinUsbError(
                "QueryInterfaceSettings failed: %s" % _get_last_error())
        pipe_in = pipe_out = None
        for idx in range(iface.bNumEndpoints):
            info = WINUSB_PIPE_INFORMATION_EX()
            if not _winusb.WinUsb_QueryPipeEx(
                    self._handle, 0, idx, ctypes.byref(info)):
                _wlog('QueryPipeEx(idx=%d) 失败: %s' % (idx, _get_last_error()))
                break
            if info.PipeType == USBD_PIPE_TYPE_BULK:
                if info.PipeId & USB_ENDPOINT_DIRECTION_IN:
                    pipe_in = info.PipeId
                else:
                    pipe_out = info.PipeId
        if pipe_in is None or pipe_out is None:
            raise WinUsbError(
                "bulk endpoints not found (bNumEndpoints=%s)" % iface.bNumEndpoints)
        self.pipe_in = pipe_in
        self.pipe_out = pipe_out

    def _close_handles(self):
        if self._handle is not None:
            try:
                _winusb.WinUsb_Free(self._handle)
            except Exception as e:
                _wlog('WinUsb_Free 异常: %s' % e)
            self._handle = None
        if self._dev_handle is not None:
            try:
                _kernel32.CloseHandle(self._dev_handle)
            except Exception as e:
                _wlog('CloseHandle 异常: %s' % e)
            self._dev_handle = None
        # 收口超时路径延迟关闭的泄漏事件句柄 (设备句柄已释放, 驱动不再引用)
        for ev in self._leaked_events:
            try:
                _kernel32.CloseHandle(ev)
            except Exception as e:
                _wlog('CloseHandle(泄漏事件) 异常: %s' % e)
        self._leaked_events = []

    def dispose(self):
        """释放句柄 (对齐 pyusb dispose_resources 语义, 幂等)"""
        with self.lock:
            self._close_handles()

    def reset(self):
        """重新初始化 (对齐 pyusb dev.reset() 语义: dispose + connect)"""
        with self.lock:
            self.dispose()
            return self.connect()

    # ---- 传输 ----
    def _io(self, kind, pipe_id, buf, size, timeout):
        """ReadPipe/WritePipe OVERLAPPED 传输, 返回实际字节数。

        关键: 完成后必须 GetOverlappedResult 取字节数 (LengthTransferred 参数
        在异步路径下不更新, 曾导致"写成功 0 字节/读 ZLP"假象, 2026-08 实测)。
        超时: WaitForSingleObject 超时后 AbortPipe 取消挂起传输。
        """
        ev = _kernel32.CreateEventW(None, True, False, None)
        if not ev:
            raise WinUsbError("CreateEventW failed: %s" % _get_last_error())
        ov = OVERLAPPED()
        ov.hEvent = ev
        transferred = wintypes.ULONG(0)
        if kind == 'read':
            r = _winusb.WinUsb_ReadPipe(
                self._handle, pipe_id, buf, size,
                ctypes.byref(transferred), ctypes.byref(ov))
        else:
            r = _winusb.WinUsb_WritePipe(
                self._handle, pipe_id, buf, size,
                ctypes.byref(transferred), ctypes.byref(ov))
        err = _get_last_error()
        if not r and err != ERROR_IO_PENDING:
            _kernel32.CloseHandle(ev)
            if err == ERROR_SEM_TIMEOUT:
                raise WinUsbTimeoutError("%s timeout (err=%s)" % (kind, err))
            raise WinUsbError("%s failed: %s" % (kind, err))
        # 仅当调用失败且确为 IO_PENDING 才进等待分支: 调用成功 (r=True) 时
        # GetLastError 残留 997 不得误入超时/AbortPipe 路径 (否则会误杀已完成 IO)
        if not r and err == ERROR_IO_PENDING:
            w = _kernel32.WaitForSingleObject(ev, max(int(timeout), 1))
            if w != WAIT_OBJECT_0:
                # 超时: AbortPipe 取消挂起传输后必须等它真正完成再关闭事件句柄。
                # 否则驱动完成取消时会访问已关闭的事件句柄 -> winusb 内部堆损坏
                # 0xc0000374 (2026-08-06 服务态实测崩溃: 健康检查/面板缓存并发高频
                # 请求放大读超时频率 -> AbortPipe 竞态复现; 直连压测 0 超时不触发)
                try:
                    _winusb.WinUsb_AbortPipe(self._handle, pipe_id)
                except Exception as e:
                    _wlog('%s 超时 AbortPipe 异常: %s' % (kind, e))
                # 等待取消完成: AbortPipe 后挂起 IO 被取消, 事件被置位 (通常毫秒级)
                w2 = _kernel32.WaitForSingleObject(ev, 5000)
                n2 = wintypes.DWORD(0)
                try:
                    _kernel32.GetOverlappedResult(
                        self._dev_handle, ctypes.byref(ov), ctypes.byref(n2), False)
                except Exception as e:
                    _wlog('%s 取消确认 GetOverlappedResult 异常: %s' % (kind, e))
                if w2 == WAIT_OBJECT_0:
                    # 取消已完成, 事件句柄可安全关闭
                    _kernel32.CloseHandle(ev)
                else:
                    # 设备长时间无响应, 取消仍未完成: 直接关闭 ev 会让驱动在完成
                    # 取消时访问已关闭句柄 (UAF / 0xc0000374 复发)。宁可泄漏,
                    # 延迟到 dispose() 统一收口。
                    _wlog('%s 超时且取消未完成 (wait2=%s), 事件句柄延迟到 dispose 关闭'
                          % (kind, w2))
                    self._leaked_events.append(ev)
                raise WinUsbTimeoutError("%s timeout (wait=%s)" % (kind, w))
        n = wintypes.DWORD(0)
        if not _kernel32.GetOverlappedResult(
                self._dev_handle, ctypes.byref(ov), ctypes.byref(n), False):
            err = _get_last_error()
            _kernel32.CloseHandle(ev)
            if err == ERROR_SEM_TIMEOUT:
                raise WinUsbTimeoutError("%s timeout (err=%s)" % (kind, err))
            raise WinUsbError("GetOverlappedResult failed: %s" % err)
        _kernel32.CloseHandle(ev)
        return n.value

    def read(self, size, timeout=3000):
        """bulk IN 读一次传输; 超时抛 WinUsbTimeoutError, 其他错误抛 WinUsbError"""
        with self.lock:
            if self._handle is None or self.pipe_in is None:
                raise WinUsbError("WinUSB handles not available, device not connected")
            buf = ctypes.create_string_buffer(size)
            n = self._io('read', self.pipe_in, buf, size, timeout)
            return buf.raw[:n]

    def write(self, data, timeout=3000):
        """bulk OUT 写; 超时抛 WinUsbTimeoutError, 其他错误抛 WinUsbError"""
        with self.lock:
            if self._handle is None or self.pipe_out is None:
                raise WinUsbError("WinUSB handles not available, device not connected")
            buf = ctypes.create_string_buffer(data, len(data))
            n = self._io('write', self.pipe_out, buf, len(data), max(int(timeout), 1))
            if n != len(data):
                raise WinUsbError("write short: %s/%s" % (n, len(data)))

    def reset_pipe(self, pipe_id=None):
        """复位 pipe (对齐 pyusb _clear_stall 语义)"""
        with self.lock:
            if self._handle is None:
                raise WinUsbError("WinUSB handles not available, device not connected")
            for pid in ([pipe_id] if pipe_id is not None else [self.pipe_in, self.pipe_out]):
                if pid is None:
                    continue
                try:
                    _winusb.WinUsb_ResetPipe(self._handle, pid)
                except Exception as e:
                    _wlog('ResetPipe(%02X) 异常: %s' % (pid, e))

    def abort(self):
        """中止所有挂起传输"""
        with self.lock:
            if self._handle is None:
                return
            for pid in (self.pipe_in, self.pipe_out):
                if pid is None:
                    continue
                try:
                    _winusb.WinUsb_AbortPipe(self._handle, pid)
                except Exception as e:
                    _wlog('AbortPipe(%02X) 异常: %s' % (pid, e))
