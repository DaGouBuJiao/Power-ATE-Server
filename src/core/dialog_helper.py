# -*- coding: utf-8 -*-
"""
跨线程原生文件保存对话框辅助模块
================================
Flask 在后台 daemon 线程运行, PyQt5 主事件循环在主线程。
GUI 对话框 (QFileDialog) 必须在主线程执行, 本模块用信号 + threading.Event
实现 Flask 线程 → 主线程的安全调用。

使用方式:
  1. main.py 启动 WebEngine 前 (主线程, QApplication 创建后) 调用 init_save_dialog_helper()
  2. Flask 路由中调用 ask_save_filename() 获取用户选择的保存路径
"""
import os
import threading

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QFileDialog

from src.core import app_state as st


class _SaveDialogHelper(QObject):
    """在主线程执行保存对话框, 结果通过 Event + 共享变量返回给调用线程。"""

    # 信号参数: (default_path, default_filter, result_holder, done_event)
    _request = pyqtSignal(str, str, object, object)

    def __init__(self):
        super().__init__()
        # AutoConnection: 跨线程自动用 QueuedConnection, 槽在主线程执行
        self._request.connect(self._on_request)

    def _on_request(self, default_path, default_filter, result_holder, done_event):
        try:
            path, _ = QFileDialog.getSaveFileName(
                None,
                '选择保存位置',
                default_path,
                default_filter or 'CSV 文件 (*.csv);;所有文件 (*)'
            )
            result_holder['path'] = path
        except Exception as e:
            result_holder['error'] = str(e)
        finally:
            done_event.set()


_helper = None


def init_save_dialog_helper():
    """在主线程初始化对话框辅助器 (必须在 QApplication 创建后调用一次)。

    Returns:
        _SaveDialogHelper 实例
    """
    global _helper
    if _helper is None:
        _helper = _SaveDialogHelper()
    return _helper


def ask_save_filename(default_name='export.csv', default_dir=None, default_filter=None, timeout=300):
    """从任意线程调用, 在主线程弹出原生保存对话框, 返回用户选择的路径或 None。

    Args:
        default_name: 默认文件名 (如 '效率测试数据_20260702_193512.csv')
        default_dir:  默认目录 (None 时用桌面)
        default_filter: 文件过滤器 (如 'CSV 文件 (*.csv);;所有文件 (*)')
        timeout: 等待用户操作的最长时间 (秒), 超时返回 None

    Returns:
        str: 用户选择的完整路径; None: 用户取消或超时或未初始化
    """
    if st.headless_server_mode:
        return None
    if _helper is None:
        return None
    if not default_dir:
        default_dir = os.path.join(os.path.expanduser('~'), 'Desktop')
    default_path = os.path.join(default_dir, default_name)
    result_holder = {}
    done_event = threading.Event()
    _helper._request.emit(default_path, default_filter or '', result_holder, done_event)
    if not done_event.wait(timeout=timeout):
        return None  # 超时
    if 'error' in result_holder:
        return None
    return result_holder.get('path') or None
