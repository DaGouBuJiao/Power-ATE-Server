"""USB backend 共享模块 (跨平台): Windows → WinUSB 直调; 非 Windows → libusb 回退

平台分发 (2026-08, WinUSB 直调方案):
- win32: IT7324/Chroma66205/SDS5034X 走 winusb_transport (ctypes 直调 WinUSB),
  不加载 pyusb/libusb (崩溃源物理隔离, 根治 libusb 跨设备并发堆损坏 0xc0000374)。
  ⚠ SDM3065X 尚未迁移: 仍走 libusb (usb.core) + USB_XFER_LOCK 全局锁串行兜底
  (与 pl2303_userland 共享 libusb 后端), 属修复11 未根治路径 — 在完成万用表
  WinUSB 迁移前不得按此注释"放心"移除全局锁 (修复93 修正失实注释)。
- 非 win32 (macOS/Linux): 保留原 libusb 路径与全局 USB 传输锁。
- 非 win32 (macOS/Linux): 保留原 libusb 路径与全局 USB 传输锁。
"""
import os
import sys
import threading
import ctypes.util
import importlib

if sys.platform != 'win32':
    # 全局 USB 传输锁: libusb 跨设备并发传输不安全 (0xc0000374, communicaton.md 修复11)。
    # 仅非 Windows 平台定义 (macOS/Linux 回退路径), Windows 主链路不再使用。
    USB_XFER_LOCK = threading.RLock()
else:
    # Windows 兼容桩: 仅 pl2303_userland (IT8514B 回退路径) 引用。
    # 主链路已全部 WinUSB 直调 (每设备句柄并发安全), 此锁无跨设备共享需求。
    USB_XFER_LOCK = threading.RLock()

_LIB_DIRS = []
if getattr(sys, '_MEIPASS', None):
    _LIB_DIRS.append(sys._MEIPASS)
    _internal_dir = os.path.join(sys._MEIPASS, '_internal')
    if os.path.isdir(_internal_dir):
        _LIB_DIRS.append(_internal_dir)
_LIB_DIRS.append(os.path.dirname(os.path.abspath(__file__)))

if sys.platform == 'darwin':
    _LIB_CANDIDATES = ['libusb-1.0.dylib', 'libusb-1.0.0.dylib']
    _SYS_LIB_DIRS = ['/opt/homebrew/lib', '/usr/local/lib', '/usr/lib']
elif sys.platform == 'win32':
    _LIB_CANDIDATES = ['libusb-1.0.dll']
    _SYS_LIB_DIRS = []
else:
    _LIB_CANDIDATES = ['libusb-1.0.so', 'libusb-1.0.so.0']
    _SYS_LIB_DIRS = ['/usr/lib', '/usr/lib/x86_64-linux-gnu', '/lib']

_backend = None
_backend_lock = threading.Lock()
_usb_runtime_ready = False


def prepare_usb_runtime():
    """Finish PyUSB's circular package imports before concurrent device access.

    Importing usb.core and usb.util concurrently can expose the partially
    initialized core through usb.__init__/legacy. This loads Python modules
    only, without finding/opening devices or loading a native backend.
    """
    global _usb_runtime_ready
    with USB_XFER_LOCK:
        if not _usb_runtime_ready:
            for module in ('usb.core', 'usb.util', 'usb.backend.libusb1'):
                importlib.import_module(module)
            _usb_runtime_ready = True


def _find_dll(name):
    if sys.platform == 'win32':
        try:
            import libusb_package
            p = libusb_package.find_library(name)
            if p and os.path.exists(p):
                return p
        except ImportError:
            pass
    for d in _LIB_DIRS:
        if not d:
            continue
        for cand in _LIB_CANDIDATES:
            p = os.path.join(d, cand)
            if os.path.exists(p):
                return p
    for d in _SYS_LIB_DIRS:
        for cand in _LIB_CANDIDATES:
            p = os.path.join(d, cand)
            if os.path.exists(p):
                return p
    if sys.platform != 'win32':
        # Respect the dynamic loader's multiarch paths (including aarch64).
        return ctypes.util.find_library(name) or ctypes.util.find_library('usb-1.0')
    return None


def get_backend():
    """返回 pyusb backend。Windows 主链路不调用 (仪器已走 WinUSB 直调);
    仅 pl2303_userland 回退路径调用, 惰性加载 (调用前不 import pyusb/libusb)。"""
    global _backend
    if _backend is not None:
        return _backend
    # Every caller uses this lock order, including callers already doing USB I/O.
    with USB_XFER_LOCK:
        prepare_usb_runtime()
        with _backend_lock:
            if _backend is not None:
                return _backend
            import usb.backend.libusb1
            _backend = usb.backend.libusb1.get_backend(find_library=_find_dll)
    return _backend
