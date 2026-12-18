"""Atomic admission and cancellation for manual KM003C operations.

The engine task lock protects the reservation, never the serial I/O. A test may
drain one known read with a bounded wait; in-flight writes and their cleanup
remain exclusive and are rejected immediately.
"""
import copy
import math
from collections import OrderedDict
from contextlib import contextmanager
import threading
import time
import uuid

from src.utils.logger import log


_INITIALIZE_LOCK = threading.Lock()
_DRAINABLE_READ_OPERATIONS = frozenset((
    '/api/ac/measure', '/api/load/measure', '/api/dmm/measure',
    '/api/temp/read', '/api/pwr/measure', 'status',
))


class ManualOperationBusy(RuntimeError):
    pass


class _TestStartWaiter:
    cancelled = False


class ManualInstrumentService:
    def __init__(self, state):
        self.state = state

    @property
    def engine(self):
        return self.state.engine

    def _lock(self):
        engine = self.engine
        with _INITIALIZE_LOCK:
            if not hasattr(engine, '_task_lock'):
                initialize = getattr(engine, '_ensure_lifecycle', None)
                if callable(initialize):
                    initialize()
                else:
                    engine._task_lock = threading.RLock()
            if not hasattr(engine, '_manual_operation'):
                engine._manual_operation = {
                    'id': None, 'operation': None, 'state': 'idle',
                    'active': False, 'start_time': None, 'error': None,
                    'cancellable': False,
                }
            if not hasattr(engine, '_manual_operation_history'):
                engine._manual_operation_history = OrderedDict()
            if not hasattr(engine, '_instrument_readers'):
                engine._instrument_readers = 0
            if not hasattr(engine, '_manual_reader_waiter'):
                engine._manual_reader_waiter = None
            if not hasattr(engine, '_manual_reader_condition'):
                engine._manual_reader_condition = threading.Condition(engine._task_lock)
        return engine._task_lock

    def snapshot(self, operation_id=None):
        with self._lock():
            if operation_id is not None and self.engine._manual_operation['id'] != operation_id:
                historical = self.engine._manual_operation_history.get(operation_id)
                if historical is None:
                    raise LookupError('操作 ID 不存在或已超过历史保留范围')
                return copy.deepcopy(historical)
            return copy.deepcopy(self.engine._manual_operation)

    @contextmanager
    def test_start_lease(self, wait_for_readers_s=12.0):
        """Drain the current read, then hand admission to one test atomically.

        A pending start prevents following polls from starving it. Writes,
        cancelled operations and task cleanup are never drained or displaced.
        Keep the reentrant task lock through the caller's start transaction.
        """
        if (isinstance(wait_for_readers_s, bool)
                or not isinstance(wait_for_readers_s, (int, float))
                or not math.isfinite(wait_for_readers_s) or wait_for_readers_s < 0):
            raise ValueError('wait_for_readers_s must be a finite nonnegative number')
        deadline = time.monotonic() + wait_for_readers_s
        waiter = _TestStartWaiter()
        with self._lock():
            engine = self.engine
            self._check_active(engine, allow_read=True)
            if engine._manual_reader_waiter is not None:
                raise ManualOperationBusy('已有启动或连接请求正在等待读数结束，请勿重复启动')
            engine._manual_reader_waiter = waiter
            try:
                draining = bool(engine._instrument_readers or engine._manual_operation.get('active'))
                if draining:
                    log('测试启动：等待读数交接（后台读数 %d，操作 %s）' % (
                        engine._instrument_readers, engine._manual_operation.get('operation') or '无'))
                while engine._instrument_readers or engine._manual_operation.get('active'):
                    if waiter.cancelled:
                        raise ManualOperationBusy('启动已取消，测试未启动')
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise ManualOperationBusy('仪表后台读数超时，测试尚未启动；请稍后重试')
                    engine._manual_reader_condition.wait(timeout=remaining)
                    if waiter.cancelled:
                        raise ManualOperationBusy('启动已取消，测试未启动')
                    self._check_active(engine, allow_read=True)
                    if time.monotonic() >= deadline:
                        raise ManualOperationBusy('仪表后台读数超时，测试尚未启动；请稍后重试')
                self._check_active(engine)
                if draining:
                    log('测试启动：读数交接完成（等待 %.3fs）' % (
                        time.monotonic() - (deadline - wait_for_readers_s)))
                yield
            finally:
                if engine._manual_reader_waiter is waiter:
                    engine._manual_reader_waiter = None
                engine._manual_reader_condition.notify_all()

    def cancel_pending_test_start(self):
        with self._lock():
            waiter = self.engine._manual_reader_waiter
            if isinstance(waiter, _TestStartWaiter):
                waiter.cancelled = True
                self.engine._manual_reader_condition.notify_all()

    def _check_active(self, engine, *, allow_read=False):
        thread = getattr(engine, '_thread', None)
        if (getattr(engine, '_task_active', False)
                or bool(thread and thread.is_alive())
                or self.state.check_test_busy()):
            raise ManualOperationBusy('测试运行或收尾中，仪器手动操作已禁用')
        current = engine._manual_operation
        draining_read = (allow_read and current.get('state') == 'running'
                         and current.get('operation') in _DRAINABLE_READ_OPERATIONS)
        if current.get('active') and not draining_read:
            raise ManualOperationBusy('另一个仪器操作正在执行或清理，请稍后重试')

    def reserve(self, operation, operation_id=None, *, cancellable=True, wait_for_readers_s=0):
        """Admit once, optionally letting one explicit command drain readers.

        The default remains nonblocking. A waiting connection request only
        blocks new readers/manual requests; it owns no operation ID and cannot
        displace a test. A connection may also drain an existing known read
        reservation, never a write or cancellation cleanup. The task lock is
        released during every bounded wait.
        """
        if (isinstance(wait_for_readers_s, bool)
                or not isinstance(wait_for_readers_s, (int, float))
                or not math.isfinite(wait_for_readers_s) or wait_for_readers_s < 0):
            raise ValueError('wait_for_readers_s must be a finite nonnegative number')
        deadline = time.monotonic() + wait_for_readers_s
        with self._lock():
            engine = self.engine
            if wait_for_readers_s > 0 and time.monotonic() >= deadline:
                raise ManualOperationBusy('仪表后台读数未在等待时间内结束，请稍后重试')
            drain_read = operation == '/api/connect' and wait_for_readers_s > 0
            self._check_active(engine, allow_read=drain_read)
            if engine._manual_reader_waiter is not None:
                raise ManualOperationBusy('另一个仪器操作正在执行或清理，请稍后重试')
            if engine._instrument_readers or engine._manual_operation.get('active'):
                if not wait_for_readers_s:
                    raise ManualOperationBusy('仪表后台读数尚未结束，请稍后重试')
                waiter = object()
                engine._manual_reader_waiter = waiter
                try:
                    while engine._instrument_readers or engine._manual_operation.get('active'):
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise ManualOperationBusy('仪表后台读数未在等待时间内结束，请稍后重试')
                        engine._manual_reader_condition.wait(timeout=remaining)
                        self._check_active(engine, allow_read=drain_read)
                        if time.monotonic() >= deadline:
                            raise ManualOperationBusy('仪表后台读数未在等待时间内结束，请稍后重试')
                    # A test may have won admission as the last reader left.
                    self._check_active(engine)
                finally:
                    if engine._manual_reader_waiter is waiter:
                        engine._manual_reader_waiter = None
                    engine._manual_reader_condition.notify_all()
            if wait_for_readers_s > 0 and time.monotonic() >= deadline:
                raise ManualOperationBusy('仪表后台读数未在等待时间内结束，请稍后重试')
            operation_id = operation_id or uuid.uuid4().hex
            if operation_id in engine._manual_operation_history:
                raise ManualOperationBusy('操作 ID 已使用，请为新操作生成新的 ID')
            # Clear only the accepted operation's abort flag, before publishing
            # its ID. A concurrent cancel cannot be erased by this initialization.
            clear = getattr(getattr(engine, 'pd', None), 'clear_abort', None)
            if cancellable and callable(clear):
                clear()
            engine._manual_operation = {
                'id': operation_id, 'operation': operation, 'state': 'running',
                'active': True, 'start_time': time.time(), 'error': None,
                'cancellable': cancellable,
            }
            return copy.deepcopy(engine._manual_operation)

    def cancel(self, operation_id):
        with self._lock():
            current = self.engine._manual_operation
            if current['id'] != operation_id:
                raise ManualOperationBusy('操作 ID 已过期，未停止当前操作')
            if not current['active']:
                return copy.deepcopy(current)
            if current['state'] == 'stopping':
                return copy.deepcopy(current)
            if not current.get('cancellable', False):
                raise ManualOperationBusy('当前仪器操作不支持取消，请等待操作完成')
            abort = getattr(self.engine.pd, 'abort', None)
            if not callable(abort):
                raise RuntimeError('当前 KM003C 驱动不支持取消操作')
            # The driver exposes abort as a lock-free flag. Keep the admission
            # lock until it is set: a late cancel must never abort a newer ID.
            abort()
            current['state'] = 'stopping'
            current['error'] = None
            self.engine._manual_reader_condition.notify_all()
            return copy.deepcopy(current)

    def _cancel_cleanup(self):
        pd = self.engine.pd
        clear = getattr(pd, 'clear_abort', None)
        if callable(clear):
            clear()
        if not getattr(pd, 'connected', False):
            raise RuntimeError('KM003C 已断开，无法核验取消后的默认输出')
        reset = getattr(pd, 'reset_checked', None)
        if not callable(reset):
            raise RuntimeError('KM003C 取消后的复位无法核验，尚未确认恢复默认输出')
        result = reset()
        if hasattr(result, 'ok'):
            if not result.ok:
                raise RuntimeError(result.message or 'KM003C 取消后复位失败')
        elif not (isinstance(result, tuple) and len(result) == 2 and result[0] is True):
            error = result[1] if isinstance(result, tuple) and len(result) == 2 else ''
            raise RuntimeError(error or 'KM003C 取消后复位未确认成功')

    def finish(self, operation_id, body, status):
        """Called while the connection lock is held, through cleanup completion."""
        with self._lock():
            current = self.engine._manual_operation
            if current['id'] != operation_id or not current['active']:
                raise RuntimeError('KM003C 操作所有权丢失')
            cancelling = current['state'] == 'stopping'
            if not cancelling:
                current.update(active=False,
                               state='completed' if body.get('ok', False) else 'failed',
                               error=None if body.get('ok', False) else body.get('error', '操作失败'))
                self._remember(current)
                self.engine._manual_reader_condition.notify_all()
                return copy.deepcopy(current), body, status

        # Keep the reservation active throughout reset/readback. Repeated cancel
        # is idempotent and does not re-arm abort while cleanup is in progress.
        try:
            self._cancel_cleanup()
        except Exception as exc:
            error = '停止后清理失败: %s' % exc
            state, status = 'failed', 502
        else:
            error = '操作已取消，KM003C 已确认恢复默认输出'
            state, status = 'cancelled', 200
        with self._lock():
            current = self.engine._manual_operation
            current.update(active=False, state=state, error=error)
            self._remember(current)
            self.engine._manual_reader_condition.notify_all()
            return copy.deepcopy(current), {'ok': False, 'cancelled': state == 'cancelled',
                                             'error': error}, status

    def _remember(self, current):
        history = self.engine._manual_operation_history
        history[current['id']] = copy.deepcopy(current)
        while len(history) > 1000:
            history.popitem(last=False)

    def retain_failed_cleanup(self, operation_id, error):
        """Keep admission closed when an external operation's exit is unknown.

        This is a cleanup fault, not a PD cancellation. Only an administrator
        may recover it after independently confirming the external unit stopped.
        """
        with self._lock():
            current = self.engine._manual_operation
            if current['id'] != operation_id or not current['active']:
                raise RuntimeError('仪器操作所有权丢失')
            current.update(state='failed', error=error, cancellable=False)
            self.engine._manual_reader_condition.notify_all()
            return copy.deepcopy(current)

    @contextmanager
    def reader_lease(self):
        """A single background read tick; skip rather than queue behind I/O.

        The lease shares task admission but never replaces a manual operation's
        status/ID and never touches cancellation flags. All reads retain their
        driver deadlines. A second tick or busy task drops the sample.
        """
        with self._lock():
            engine = self.engine
            thread = getattr(engine, '_thread', None)
            accepted = not (getattr(engine, '_task_active', False)
                            or bool(thread and thread.is_alive())
                            or engine._manual_operation.get('active')
                            or engine._manual_reader_waiter is not None
                            or engine._instrument_readers
                            or self.state.check_test_busy())
            if accepted:
                engine._instrument_readers += 1
        try:
            yield accepted
        finally:
            if accepted:
                with self._lock():
                    engine._instrument_readers -= 1
                    engine._manual_reader_condition.notify_all()
