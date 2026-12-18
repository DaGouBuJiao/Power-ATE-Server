"""Optional Qt desktop shell; server imports never load Qt."""
import os
import sys
import time
from src.utils.logger import log as _log
from src.runtime_paths import ensure_parent, log_path

def run_webengine_browser(url, title="电源效率测试工具 v3.0", *, runtime=None):
    if runtime is None:
        import src.main as runtime
    st = runtime.st
    _timing = runtime._timing
    _TIMING = runtime._TIMING
    _BASE = runtime._BASE
    from PyQt5.QtCore import QUrl
    from PyQt5.QtWidgets import QApplication, QMainWindow
    from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings

    import PyQt5
    _plugin_path = os.path.join(os.path.dirname(PyQt5.__file__), 'Qt5', 'plugins', 'platforms')
    if os.path.isdir(_plugin_path):
        os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = _plugin_path

    qa = QApplication.instance() or QApplication(sys.argv)
    qa.setApplicationName(title)

    try:
        from src.core.dialog_helper import init_save_dialog_helper
        init_save_dialog_helper()
    except Exception as e:
        print('[WARN] 保存对话框辅助器初始化失败: %s' % e)

    class _BrowserWindow(QMainWindow):
        def __init__(self, url, title):
            super().__init__()
            self.setWindowTitle(title)
            self.resize(1366, 900)
            self.setMinimumSize(800, 500)
            self.view = QWebEngineView()
            self.setCentralWidget(self.view)
            settings = self.view.settings()
            settings.setAttribute(QWebEngineSettings.JavascriptEnabled, True)
            settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
            settings.setAttribute(QWebEngineSettings.ScrollAnimatorEnabled, True)
            # 修复166续6: 关闭后台节流 — 窗口切后台时 Chromium 深度冻结页面,
            # 切回前台恢复异常会触发整页重载; 关闭后后台保持轻量运行, 不冻结
            # (CSS/JS 动画等后台继续执行, 开销很小)。
            try:
                settings.setAttribute(QWebEngineSettings.BackgroundThrottlingEnabled, False)
            except Exception:
                pass
            # 渲染进程终止日志 (诊断切前台整页重载疑因: 崩溃/杀死时留痕)
            try:
                self.view.page().renderProcessTerminated.connect(
                    lambda reason, status: _log('[WebEngine] renderProcessTerminated reason=%s status=%s' % (reason, status)))
            except Exception:
                pass
            self.view.setUrl(QUrl(url))

        def closeEvent(self, event):
            try:
                st.engine.disconnect_all()
            except Exception:
                pass
            super().closeEvent(event)

    win = _BrowserWindow(url, title)
    try:
        screen = qa.primaryScreen().availableGeometry()
        win.move(max(0, (screen.width() - win.width()) // 2),
                 max(0, (screen.height() - win.height()) // 2))
    except Exception:
        pass
    win.show()
    win.raise_()
    win.activateWindow()

    _timing('webengine_msgloop_start')
    try:
        with open(ensure_parent(log_path('_startup_timing.log', legacy=os.path.join(_BASE, '_startup_timing.log'))), 'a', encoding='utf-8') as f:
            f.write('--- Launch %s ---\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
            for lbl, t in _TIMING:
                f.write('  %-25s %6.3fs\n' % (lbl, t))
            f.write('\n')
    except Exception as _e:
        _log("startup timing log error: %s" % _e)

    qa.exec_()

