"""One owner for admission, task state, cancellation, cleanup, and completion."""
import threading
import copy
from src.domain.test_types import normalize_test_type
from src.utils.logger import log, set_run_id, clear_run_id, get_run_id
from .commands import _TestStopped
from .contracts import RunSession, TaskState, StartResult, StopResult
from .registry import FLOW_REGISTRY


class LifecycleServices:
    def _ensure_lifecycle(self):
        # Also supports isolated flow tests that construct a facade with __new__.
        if not hasattr(self, '_task_lock'):
            self._task_lock = threading.RLock()
            self._task = None
            self._task_active = False
            self._cancel_event = threading.Event()

    def task_snapshot(self):
        self._ensure_lifecycle()
        with self._task_lock:
            if self._task is None:
                return {'id': None, 'type': None, 'state': 'idle', 'errors': 0,
                        'error_details': [], 'start_time': None}
            return self._task.snapshot()

    def _record_task_error(self, title, message='', phase=None):
        """Attach a reason without changing the existing error counters."""
        self._ensure_lifecycle()
        with self._task_lock:
            if self._task_active and self._task is not None:
                self._task.record_error_detail(title, message, phase)

    def _report_task_error(self, title, message='', phase=None):
        """Count one declared failure and preserve its operation and reason."""
        self._ensure_lifecycle()
        with self._task_lock:
            session = self._task if self._task_active else None
            if session and (phase == 'cleanup' or not self._cancel_event.is_set()):
                if phase == 'cleanup':
                    session.cleanup_errors += 1
                else:
                    session.errors += 1
                session.record_error_detail(title, message, phase)
        callback = self._cb.get('error')
        if callback:
            return callback(title, message)

    def _dispatch_event(self, key, *args):
        self._ensure_lifecycle()
        if key == 'error':
            return self._report_task_error(args[0] if args else '未知错误',
                                           args[1] if len(args) > 1 else '')
        with self._task_lock:
            session = self._task if self._task_active else None
            if session and key == 'status' and get_run_id() == session.id:
                # A run-bound worker owns this message. Idle/background monitor
                # notices and a late old run cannot replace its current phase.
                session.status_message = str(args[0] if args else '')[:2000]
            if session and key == 'done':
                value = args[0] if args else 0
                count = value.get('errors', 0) if isinstance(value, dict) else value
                session.reported_errors = max(session.reported_errors, int(count or 0))
                return
        fn = self._cb.get(key)
        if fn:
            return fn(*args)

    def _uses_native_flow(self, kind, config, recipe, steps):
        if not recipe or steps is None:
            return True
        try:
            return steps == self.get_default_recipe(kind, config)
        except (ValueError, KeyError, TypeError):
            # Custom step lists do not need the native builder's parameters.
            return False

    def start_test(self, test_type, config, before_start=None, *, recipe_steps=None, recipe=False):
        """Accept exactly one worker; invoke the commit callback before Thread.start.

        A commit may return a rollback callback. Rejection never calls either.
        Configuration is copied and private callback keys never enter a recipe.
        """
        self._ensure_lifecycle()
        kind = normalize_test_type(test_type)
        if kind not in FLOW_REGISTRY:
            raise ValueError('No executable flow for %s' % kind)
        if not isinstance(config, dict):
            raise TypeError('Test configuration must be a dictionary')
        commit = before_start or config.get('_before_start')
        cfg = copy.deepcopy({key: value for key, value in config.items() if key != '_before_start'})
        steps = copy.deepcopy(recipe_steps)
        with self._task_lock:
            thread = getattr(self, '_thread', None)
            if (self._task_active or (thread is not None and thread.is_alive())
                    or getattr(self, '_manual_operation', {}).get('active')
                    or getattr(self, '_instrument_readers', 0) > 0):
                return StartResult(False, self.task_snapshot(), 'busy')
            configured = getattr(self, 'configured_devices', None)
            if isinstance(configured, frozenset):
                from .preparation import require_test_instruments
                native = self._uses_native_flow(kind, cfg, recipe, steps)
                require_test_instruments(self, kind, cfg, steps, custom_recipe=not native)
            session = RunSession(kind)
            session.use_pd = bool(cfg.get('use_pd'))
            if kind == 'freecombo' or recipe:
                uses_pd = getattr(self, '_fc_uses_pd', None)
                if callable(uses_pd):
                    session.use_pd |= bool(uses_pd(steps if recipe else cfg.get('steps', [])))
            session.reset_ocp = kind == 'ocp'
            previous = self._task
            previous_thread = thread
            self._task = session
            self._task_active = True
            self._cancel_event.clear()
            self._operation_failures = {}
            self.running = True
            rollback = None
            try:
                if commit is not None:
                    rollback = commit()
                self._thread = threading.Thread(target=self._execute_task,
                                                args=(session, cfg, recipe, steps),
                                                name='test-%s-%s' % (kind, session.id[:8]), daemon=True)
                self._thread.start()
            except Exception as error:
                self.running = False
                self._task_active = False
                self._task = previous
                self._thread = previous_thread
                if callable(rollback):
                    try:
                        rollback()
                    except Exception as rollback_error:
                        raise RuntimeError('测试启动失败: %s；启动事务回滚失败: %s' %
                                           (error, rollback_error)) from error
                raise
            return StartResult(True, session.snapshot())

    def _pd_local_signal(self, operation):
        """Signal every unique protocol session; these methods perform no I/O."""
        candidates = [('KM003C', getattr(self, 'pd', None))]
        candidates.extend((channel.get('pd_device', port), channel.get('pd'))
                          for port, channel in getattr(self, 'output_channels', {}).items())
        seen, failures = set(), []
        for name, device in candidates:
            if device is None or id(device) in seen:
                continue
            seen.add(id(device))
            try:
                getattr(device, operation)()
            except Exception as exc:
                failures.append((name, '%s: %s' % (type(exc).__name__, exc)))
        return failures

    def _execute_task(self, session, config, recipe, recipe_steps):
        set_run_id(session.id)
        self._run_id = session.id
        setup_operation = '清除 PD 停止标志'
        try:
            signal_failures = self._pd_local_signal('clear_abort')
            if signal_failures:
                for name, reason in signal_failures:
                    self._report_task_error('PD clear_abort failed: ' + name, reason, phase='setup')
                raise _TestStopped('PD abort flags could not be cleared')
            setup_operation = '暂停仪器健康检查'
            self._pause_all_health_checks()
            if self._cancel_event.is_set():
                raise _TestStopped('Test was cancelled before setup')
            native = self._uses_native_flow(session.test_type, config, recipe, recipe_steps)
            setup_operation = '启动前仪器自动连接'
            self._prepare_test_instruments(session.test_type, config, recipe_steps,
                                           custom_recipe=not native)
            if self._cancel_event.is_set():
                raise _TestStopped('Test was cancelled during connection setup')
            setup_operation = '启动前 AC 归零与关断'
            if self._ac_reset_zero() is False:
                raise RuntimeError('AC reset failed before test setup')
            if native:
                session.phase = 'running'
                spec = FLOW_REGISTRY[session.test_type]
                # Vds retains its historical (config, side) private signature.
                getattr(self, spec.method)(config, *spec.args)
            else:
                session.phase = 'running'
                self._recipe_test_loop(session.test_type, config, recipe_steps)
        except _TestStopped:
            pass
        except Exception as exc:
            title = setup_operation if session.phase == 'setup' else 'Test execution failed'
            self._dispatch_event('error', title, '%s: %s' % (type(exc).__name__, exc))
            log('Test execution failed: %s' % exc)
        finally:
            # No flow can bypass this boundary, including exceptions before its try.
            try:
                session.phase = 'cleanup'
                before = max(session.errors, session.reported_errors)
                after = self._perform_cleanup(session.use_pd, before, reset_ocp=session.reset_ocp)
                session.cleanup_errors += max(0, int(after) - before)
            except Exception as exc:
                session.cleanup_errors += 1
                self._record_task_error('任务收尾失败', str(exc), phase='cleanup')
                log('Test cleanup failed: %s' % exc)
            finally:
                if session.test_type == 'aging':
                    try:
                        if self._aging_disconnect_meter() is False:
                            session.cleanup_errors += 1
                            self._record_task_error('温度仪断开失败', '温度仪断开返回失败', phase='cleanup')
                    except Exception as exc:
                        session.cleanup_errors += 1
                        self._record_task_error('温度仪断开失败', str(exc), phase='cleanup')
                        log('Temperature cleanup failed: %s' % exc)
                self.running = False
                # Detached no-load owns the quiet output until AC OFF succeeds.
                # Normal lifecycle resumes immediately afterwards, including the
                # next test; only a failed OFF retains the safety pause.
                quiet = session.output_detached and not session.detached_ac_off_confirmed
                self._meas_paused = bool(quiet)
                if not quiet:
                    from .cleanup import CleanupServices
                    CleanupServices._resume_all_health_checks(self, owner=True)
                with self._task_lock:
                    errors = session.snapshot()['errors']
                    session.state = (TaskState.FAILED if session.cleanup_errors else
                                     TaskState.CANCELLED if self._cancel_event.is_set() else
                                     TaskState.FAILED if errors else TaskState.COMPLETED)
                    task = session.snapshot()
                done = {'task_id': session.id, 'test_type': session.test_type,
                        'errors': errors, 'error_details': task['error_details'],
                        'phase': session.state.value, 'task': task}
                try:
                    callback = self._cb.get('done')
                    if callback is not None:
                        callback(done)
                finally:
                    with self._task_lock:
                        self._task_active = False
                    clear_run_id()

    def stop_test(self):
        self._ensure_lifecycle()
        with self._task_lock:
            accepted = self._task_active and self._task.state == TaskState.RUNNING
            if self._task_active and self._task.state in (TaskState.RUNNING, TaskState.STOPPING):
                self._task.state = TaskState.STOPPING
                self._cancel_event.set()
                if self._task.checkpoint_event is not None:
                    self._task.checkpoint_event.set()
            self.running = False
            if accepted:
                # The declared abort operation only sets an event. Complete it
                # before releasing admission, so an old stop cannot cancel a
                # newly accepted task or manual protocol operation.
                for name, reason in self._pd_local_signal('abort'):
                    self._task.cleanup_errors += 1
                    self._task.record_error_detail(
                        'PD abort failed: ' + name, reason, 'cleanup')
            return StopResult(accepted, self.task_snapshot())

    def _test_cleanup(self, use_pd, err_count, reset_ocp=False):
        """Compatibility hook: active flows request cleanup; the owner performs it."""
        self._ensure_lifecycle()
        if self._task_active:
            session = self._task
            session.cleanup_requested = True
            session.use_pd |= bool(use_pd)
            session.reset_ocp |= bool(reset_ocp)
            session.reported_errors = max(session.reported_errors, int(err_count or 0))
            return
        # Direct flow invocation in independent tests still has a complete boundary.
        count = self._perform_cleanup(use_pd, err_count, reset_ocp=reset_ocp)
        self._emit('done', count)

    def _launch_loop(self, target, *args):
        """Legacy extension point; built-in starts use the explicit registry."""
        raise RuntimeError('Use start_test(test_type, config) for task admission')

    def run_test(self, config):
        return bool(self.start_test('efficiency', config))

    def run_aging_test(self, config):
        return bool(self.start_test('aging', config))

    def run_freecombo_test(self, config):
        return bool(self.start_test('freecombo', config))

    def run_recipe_test(self, test_type, config, steps=None):
        return bool(self.start_test(test_type, config, recipe=True, recipe_steps=steps))

    def run_ripple_test(self, config):
        return bool(self.start_test('ripple', config))

    def run_dynamic_test(self, config):
        return bool(self.start_test('dynamic', config))

    def run_ocp_test(self, config):
        return bool(self.start_test('ocp', config))

    def run_cpscan_test(self, config):
        return bool(self.start_test('cpscan', config))

    def run_short_test(self, config):
        return bool(self.start_test('short', config))

    def run_primary_vds_test(self, config):
        return bool(self.start_test('vds_primary', config))

    def run_secondary_vds_test(self, config):
        return bool(self.start_test('vds_secondary', config))

    def run_zvs_test(self, config):
        return bool(self.start_test('zvs', config))

    def run_cs_test(self, config):
        return bool(self.start_test('cs', config))
