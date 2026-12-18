"""Application transaction around the engine's single task lifecycle."""
import copy
import math

from src.domain.test_types import normalize_test_type
from src.domain.test_case_configs import collect_test_case_types
from src.core.testing.contracts import StartResult
from src.services.manual_instruments import ManualInstrumentService, ManualOperationBusy


def require_finite(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError('数值参数必须为有限数值')
    if isinstance(value, dict):
        for item in value.values():
            require_finite(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            require_finite(item)


class TaskService:
    def __init__(self, state, records):
        self.state = state
        self.records = records

    def _status(self):
        task = self.state.engine.task_snapshot()
        return {'running': self.state.check_test_busy(), 'task': task,
                'task_id': task['id'], 'test_type': task['type'],
                'test_start_time': task['start_time']}

    def continue_energy_no_load(self, source_run_id):
        from src.services.energy_continuation import prepare_no_load_continuation
        rows = self.records.snapshot('energy_efficiency')
        getter = getattr(self.state, 'get_last_params', None)
        params = getter('energy_efficiency') if callable(getter) else {}
        config, context = prepare_no_load_continuation(rows, params, source_run_id)
        return self.start('energy_efficiency', config, _energy_continuation=(rows, context))

    def start(self, kind, config, *, recipe=False, steps=None, _energy_continuation=None):
        kind = normalize_test_type(kind)
        if _energy_continuation is not None and (kind != 'energy_efficiency' or recipe):
            raise ValueError('仅支持原生七级能效空载续测')
        params = copy.deepcopy({key: value for key, value in config.items() if not key.startswith('_')})
        require_finite(params)
        if recipe and steps is None:
            steps = self.state.engine.get_default_recipe(kind, params)
        if recipe and kind != 'freecombo' and collect_test_case_types(steps):
            raise ValueError('完整原生测试用例请从自由组合执行，单项配方不支持test_case步骤')
        reset_kinds = [kind]
        if kind == 'freecombo':
            reset_kinds.extend(collect_test_case_types(params.get('steps', [])))
        def commit():
            state = self.state
            with state._test_lock:
                previous_flags = (state.test_running, state.test_start_time)
            with state._test_type_lock:
                previous_type = state._current_test_type
            with state._last_params_lock:
                previous_params = copy.deepcopy(state._last_params.get(kind))
            if _energy_continuation is not None:
                rows, _ = _energy_continuation
                if self.records.snapshot(kind) != rows:
                    raise ValueError('补测受理前记录已改变，请刷新后重试')
                previous = {}  # Existing measurements remain byte-for-byte unchanged.
            else:
                previous = self.records.clear_many(reset_kinds)
            energy_run_id = None
            previous_energy_contexts = None

            def rollback():
                self.records.replace_many(previous)
                if energy_run_id is not None:
                    state._energy_efficiency_runs = previous_energy_contexts
                with state._test_lock:
                    state.test_running, state.test_start_time = previous_flags
                with state._test_type_lock:
                    state._current_test_type = previous_type
                with state._last_params_lock:
                    if previous_params is None:
                        state._last_params.pop(kind, None)
                    else:
                        state._last_params[kind] = previous_params

            try:
                task = state.engine.task_snapshot()
                if kind == 'energy_efficiency':
                    from src.services.energy_efficiency import freeze_run_context
                    contexts = getattr(state, '_energy_efficiency_runs', None)
                    if contexts is None:
                        contexts = state._energy_efficiency_runs = {}
                    energy_run_id = task['id']
                    previous_energy_contexts = dict(contexts)
                    contexts[energy_run_id] = (copy.deepcopy(_energy_continuation[1])
                                               if _energy_continuation is not None
                                               else freeze_run_context(energy_run_id, params))
                    # Each persisted row owns its provenance; retain only a few
                    # contexts to recognize late events without growing forever.
                    while len(contexts) > 8:
                        oldest = next(iter(contexts))
                        if oldest == energy_run_id:
                            break
                        contexts.pop(oldest)
                with state._test_lock:
                    state.test_running = True
                    state.test_start_time = task['start_time']
                with state._test_type_lock:
                    state._current_test_type = kind
                state.sync_params(kind, params)
                state._broadcast({'event': 'test_status', 'data': self._status()})
            except Exception:
                rollback()
                raise
            return rollback

        try:
            with ManualInstrumentService(self.state).test_start_lease():
                result = self.state.engine.start_test(kind, params, before_start=commit,
                                                     recipe=recipe, recipe_steps=steps)
        except ManualOperationBusy as error:
            return StartResult(False, self.state.engine.task_snapshot(), 'busy', str(error)), steps
        except Exception:
            # The engine restores admission and its previous task before returning
            # here. Publishing inside commit rollback would expose a ghost run.
            try:
                self.state._broadcast({'event': 'test_status', 'data': self._status()})
            except Exception:
                pass
            raise
        return result, steps

    def stop(self):
        ManualInstrumentService(self.state).cancel_pending_test_start()
        result = self.state.engine.stop_test()
        self.state._broadcast({'event': 'test_status', 'data': self._status()})
        return result
