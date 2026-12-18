# -*- coding: utf-8 -*-
"""
DPI Awareness 模块 (跨平台)

macOS 由系统统一管理 Retina 缩放，无需应用侧干预；Windows 侧保留原 DPI 设置
逻辑以备后续跨平台运行。本模块在非 Windows 平台上为 no-op。
"""

import sys

# 标记进程级 DPI 是否已设置
dpi_already_set = False


def set_dpi_awareness():
    """设置进程级 DPI awareness (仅 Windows 生效，其他平台为 no-op)"""
    global dpi_already_set
    if sys.platform != 'win32':
        # macOS/Linux 由系统/窗口管理器统一处理 DPI，无需设置
        return
    try:
        import ctypes
        try:
            # Win10 1703+: Per-Monitor V2 (最佳, 各显示器独立缩放)
            ctypes.windll.user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            ctypes.windll.user32.SetProcessDpiAwarenessContext.restype = ctypes.c_int
            if ctypes.windll.user32.SetProcessDpiAwarenessContext(-4):
                dpi_already_set = True
            else:
                raise OSError()
        except (AttributeError, OSError):
            try:
                # Win 8.1+: Per-Monitor
                ctypes.windll.shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
                ctypes.windll.shcore.SetProcessDpiAwareness.restype = ctypes.c_long
                if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
                    dpi_already_set = True
            except (AttributeError, OSError):
                # Vista+: System DPI aware (最终回退)
                ctypes.windll.user32.SetProcessDPIAware.restype = ctypes.c_int
                if ctypes.windll.user32.SetProcessDPIAware():
                    dpi_already_set = True
    except Exception:
        pass


# 模块导入时立即执行 (Windows 下必须在任何窗口创建之前)
set_dpi_awareness()
