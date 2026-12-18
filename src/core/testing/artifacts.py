"""Run artifacts and bounded diagnostic profiling."""
import json
import os
import threading
import time
from pathlib import Path
from src.runtime_paths import data_path
from src.core.testing.commands import _run_test_command, _TestStopped
from src.core.testing.failures import failure_reason, remember_failure, report_failure, screenshot_file
from src.core.testing.single_io import check_running

_PROJECT_ROOT = str(Path(__file__).resolve().parents[3])

_PERF_LOG_DIR = data_path('outputs', legacy=os.path.join(_PROJECT_ROOT, 'outputs'))

class _PerfProfiler:
    """效率测试性能分析器: 记录每个测试点的详细时间分解和中间测量数据"""
    def __init__(self):
        self.enabled = False
        self._points = []       # 每个测试点的详细数据
        self._current = None    # 当前点数据
        self._t0 = None         # 全局起始时间

    def start(self):
        self.enabled = True
        self._points = []
        self._t0 = time.time()

    def begin_point(self, n, ac_v, ac_f, pd_v, cur):
        self._current = {
            'n': n, 'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pd_v, 'cur': cur,
            't_start': time.time() - self._t0,
            'phases': {},       # 各阶段耗时
            'samples': [],      # 所有中间采样 (含未入选窗口的)
            'window_resets': 0,
            'total_samples': 0,
        }

    def log_phase(self, name, duration):
        if self._current:
            self._current['phases'][name] = round(duration, 4)

    def log_sample(self, eff, pin, pout, iout, vout, accepted, reason=''):
        if self._current:
            self._current['total_samples'] += 1
            # 安全限制: 每点最多记录50个样本, 防止内存累积
            if len(self._current['samples']) < 50:
                self._current['samples'].append({
                    't': round(time.time() - self._t0, 3),
                    'eff': round(eff, 4) if eff is not None else None,
                    'pin': round(pin, 4) if pin is not None else None,
                    'pout': round(pout, 4) if pout is not None else None,
                    'iout': round(iout, 4) if iout is not None else None,
                    'vout': round(vout, 4) if vout is not None else None,
                    'accepted': accepted,
                    'reason': reason,
                })

    def log_window_reset(self):
        if self._current:
            self._current['window_resets'] += 1

    def end_point(self, result_ok):
        if self._current:
            self._current['t_end'] = time.time() - self._t0
            self._current['duration'] = round(self._current['t_end'] - self._current['t_start'], 3)
            self._current['result_ok'] = result_ok
            self._points.append(self._current)
            self._current = None

    def save(self, filename=None):
        if not self._points:
            return None
        os.makedirs(_PERF_LOG_DIR, exist_ok=True)
        if not filename:
            filename = 'eff_perf_%s.json' % time.strftime('%Y%m%d_%H%M%S')
        path = os.path.join(_PERF_LOG_DIR, filename)
        summary = {
            'total_points': len(self._points),
            'total_time': round(time.time() - self._t0, 2),
            'avg_per_point': round((time.time() - self._t0) / len(self._points), 3) if self._points else 0,
            'points': self._points,
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=1)
        return path

_perf = _PerfProfiler()

_SCREENSHOT_BASE = data_path('screenshots', legacy=os.path.join(_PROJECT_ROOT, 'screenshots'))

_SCREENSHOT_SUBDIRS = ['ripple', 'dynamic', 'short', 'short_power', 'vds', 'zvs', 'cs', 'freecombo', 'waveform']

def clear_screenshots(subdir=None):
    """清空截图目录。subdir=None 清空所有子目录; subdir='ripple' 只清空对应子目录"""
    if subdir:
        subdirs = [subdir] if subdir in _SCREENSHOT_SUBDIRS else []
    else:
        subdirs = _SCREENSHOT_SUBDIRS
    for sd in subdirs:
        d = os.path.join(_SCREENSHOT_BASE, sd)
        if os.path.isdir(d):
            for f in os.listdir(d):
                try:
                    os.remove(os.path.join(d, f))
                except OSError:
                    pass
        else:
            os.makedirs(d, exist_ok=True)

def shot_path(subdir, fname):
    """拼接截图完整路径: shot_path('ripple', 'ripple_xxx.png')"""
    d = os.path.join(_SCREENSHOT_BASE, subdir)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, fname)


def capture_stopped_screenshot(engine, save_path, *, report_errors=True, already_frozen=False):
    """Save the frozen point before publishing its record, then resume AUTO.

    The driver may return a different extension (BMP without Pillow), or None
    after a failed transfer. Only an actual, nonempty saved file is publishable.
    Capture failure does not change the validity of the point's measurements.
    already_frozen is internal to the owning waveform flow after acknowledged
    STOP and real frozen-frame validation; generic callers still stop and wait.
    """
    reports_before = getattr(engine, '_screenshot_failures_reported', 0)
    operation = '示波器冻结截图失败'
    reason = '截图驱动未返回保存文件路径'
    try:
        if already_frozen:
            check_running(engine)
        else:
            _run_test_command(engine, engine.scope.write, 'STOP', energize=False)
            time.sleep(0.4)
        operation = '示波器截图保存失败'
        actual_path = (engine.scope_get_screenshot(save_path) if report_errors else
                       engine.scope_get_screenshot(save_path, report_errors=False))
        actual_path, reason = screenshot_file(actual_path)
        if actual_path is not None:
            return actual_path, 'ready'
        reason = failure_reason(engine, 'screenshot', reason)
    except _TestStopped:
        raise
    except Exception as error:
        reason = str(error)
    finally:
        try:
            _run_test_command(engine, engine.scope.set_trigger_mode, 'AUTO', energize=False)
        except Exception as error:
            report_failure(engine, '示波器 AUTO 恢复失败', '%s: %s: %s' % (
                os.path.basename(save_path), type(error).__name__, error), phase='cleanup')
            engine._emit('status', '截图结束后恢复示波器 AUTO 失败，请检查示波器状态')
    remember_failure(engine, 'screenshot', reason)
    if report_errors and getattr(engine, '_screenshot_failures_reported', 0) == reports_before:
        report_failure(engine, operation, '%s: %s' % (os.path.basename(save_path), reason), phase='capture')
    engine._emit('status', '截图保存失败，测量数据已保留')
    return None, 'failed'

_conn_log_lock = threading.Lock()
