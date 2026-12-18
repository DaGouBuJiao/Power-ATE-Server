"""Keep an operation's original failure across value-returning retry boundaries.

Transient attempts do not change task counters. The caller that declares the
operation failed emits its retained reason once; successful retries clear it.
"""
import inspect
import os
import stat
import threading


_lock = threading.RLock()


class ReportedFailure(RuntimeError):
    """The failing step already emitted its operation and original reason."""


def remember_failure(engine, operation, reason):
    with _lock:
        values = getattr(engine, '_operation_failures', None)
        if not isinstance(values, dict):
            values = engine._operation_failures = {}
        values[str(operation)] = str(reason)[:2000]
        while len(values) > 64:
            values.pop(next(iter(values)))


def clear_failure(engine, operation):
    with _lock:
        values = getattr(engine, '_operation_failures', None)
        if isinstance(values, dict):
            values.pop(str(operation), None)


def failure_reason(engine, operation, default):
    with _lock:
        values = getattr(engine, '_operation_failures', None)
        return values.get(str(operation), default) if isinstance(values, dict) else default


def measurement_reasons(engine, default):
    with _lock:
        values = getattr(engine, '_operation_failures', None)
        reasons = [value for key, value in (values or {}).items() if key.startswith('measurement:')]
    return '%s；%s' % (default, '；'.join(reasons)) if reasons else default


def report_failure(engine, operation, reason, phase=None):
    # Explicit protocol fakes retain their event boundary; a real engine also
    # binds the detail to the task and the supplied phase under its owner lock.
    method = (getattr(engine, '_report_task_error')
              if inspect.getattr_static(engine, '_report_task_error', None) is not None else None)
    if callable(method):
        return method(operation, str(reason), phase=phase)
    return engine._emit('error', operation, str(reason))


def screenshot_file(value):
    """Return the real saved artifact or a specific, non-fabricated failure."""
    if not isinstance(value, (str, os.PathLike)):
        return None, '截图驱动未返回保存文件路径'
    path = os.fspath(value)
    if not isinstance(path, str) or not path:
        return None, '截图驱动返回空文件路径'
    try:
        metadata = os.stat(path, follow_symlinks=False)
    except OSError as error:
        return None, '截图文件无法读取: %s' % error
    if not stat.S_ISREG(metadata.st_mode):
        return None, '截图路径不是普通文件'
    if metadata.st_size <= 0:
        return None, '截图保存文件为空'
    return path, None
