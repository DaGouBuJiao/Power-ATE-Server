"""Run complete native cases inside the current FreeCombo worker/session.

The adapter scopes metadata and progress to the owning thread. It never starts
a task, clears records, publishes done, or calls the task's global cleanup.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
import math
import re
import threading
import time
import uuid

from src.domain.test_case_configs import compile_test_case
from src.domain.test_types import BY_ID
from .artifacts import shot_path
from .commands import _TestStopped, _run_test_command, _run_test_measure
from .failures import (ReportedFailure, failure_reason, report_failure,
                       screenshot_file, remember_failure)


@dataclass
class CaseContext:
    case_type: str
    label: str
    index: int
    config: dict
    owner: int = field(default_factory=threading.get_ident)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    failed: bool = False
    reasons: list = field(default_factory=list)
    records: int = 0
    point: int = 0
    total: int = 0
    captures: int = 0
    use_pd: bool = False
    run_id: str = ''


def case_context(engine):
    context = getattr(engine, '_test_case_context', None)
    return context if isinstance(context, CaseContext) and context.owner == threading.get_ident() else None


def check_case_stop(engine):
    """Recheck after legacy helpers that return False on cancellation."""
    context = case_context(engine)
    cancel = getattr(engine, '_cancel_event', None)
    if callable(getattr(cancel, 'is_set', None)) and cancel.is_set():
        raise _TestStopped('测试已取消')
    if not getattr(engine, 'running', True) and not (context and context.failed):
        raise _TestStopped('测试已停止')


def case_sleep(engine, seconds):
    # Legacy direct calls retain their established sleep contract. Embedded
    # cases poll cancellation without changing a process-global time function.
    context = case_context(engine)
    if context is None:
        time.sleep(seconds)
        return
    deadline = time.monotonic() + max(0, float(seconds))
    while time.monotonic() < deadline:
        check_case_stop(engine)
        if context.failed:
            return
        time.sleep(min(0.1, max(0, deadline - time.monotonic())))
    check_case_stop(engine)


def clear_case_screenshots(engine, subdir):
    # Saved records/backups may still refer to earlier files. Explicit manual
    # clearing owns deletion; beginning a native or embedded case never does.
    return None


def case_shot_path(engine, subdir, filename):
    filename = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', str(filename))
    if len(filename) > 120:
        stem, dot, extension = filename.rpartition('.')
        filename = (stem[:110] + dot + extension[:8]) if dot else filename[:120]
    context = case_context(engine)
    if context:
        context.captures += 1
        filename = '%s_%s_%04d_%s_%04d_%s' % (
            context.run_id[:12], context.case_type, context.index, context.id,
            context.captures, filename)
    else:
        filename = '%s_%s' % (uuid.uuid4().hex, filename)
    return shot_path(subdir, filename)


def finish_case_flow(engine, use_pd, errors):
    context = case_context(engine)
    if context is None:
        # A real session already counted explicit operation/cleanup reports.
        # Legacy direct-flow fakes still consume the historical error counter.
        return engine._test_cleanup(use_pd, 0 if getattr(engine, '_task_active', False) else errors)
    context.use_pd |= bool(use_pd)
    session = getattr(engine, '_task', None)
    if session is not None:
        session.use_pd |= bool(use_pd)
    if errors and not context.failed:
        check_case_stop(engine)
        report_failure(engine, '测试用例失败', '%s: %d 个异常' % (context.label, errors))


def clear_scope(engine):
    """Strict ACKs for native flows; avoid legacy log-and-continue helpers."""
    _run_test_command(engine, engine.scope.clear_measurements)
    _run_test_command(engine, engine.scope.clear_cursors)


def apply_case_scope(engine, config):
    mapping = config.get('ch_map') or {}
    is_zvs = all(key in mapping for key in ('pvds', 'svds', 'svgs'))
    scales = {mapping[key]: config.get(key + '_scale', config.get('scale'))
              for key in ('pvds', 'svds', 'svgs')} if is_zvs else {}
    for channel in config.get('channels') or [1]:
        _run_test_command(engine, engine.scope.setup_channel, channel,
                          scale=scales.get(channel) if is_zvs else config.get('scale', 1),
                          offset=config.get('offset') if is_zvs else config.get('offset', 0),
                          coupling=config.get('coupling', 'DC'),
                          bandwidth=config.get('bandwidth', 'FULL'))
    _run_test_command(engine, engine.scope.set_timebase, config.get('timebase', 0.01))
    apply_case_trigger(engine, config, (config.get('channels') or [1])[0])
    _run_test_command(engine, engine.scope.set_trigger_mode, config.get('trigger', 'AUTO'))


def read_zvs_frame(engine, config):
    """Read each physical channel's actual range and peaks, fail closed."""
    actual = {}
    maxima = {}
    labels = {'pvds': '原边Vds', 'svds': '副边Vds', 'svgs': '副边Vgs'}
    for physical, label in labels.items():
        channel = config['ch_map'][physical]
        title = 'ZVS %s CH%d' % (label, channel)
        vertical = _run_test_measure(engine, engine.scope.get_vdiv_ofst, channel)
        if not isinstance(vertical, (list, tuple)) or len(vertical) != 2:
            raise ValueError(title + ' 档位/偏移未返回有效读数')
        vdiv = finite_measurement(vertical[0], title + ' VDIV', positive=True)
        offset = finite_measurement(vertical[1], title + ' OFST')
        expected = config.get(physical + '_scale', config.get('scale'))
        if expected is not None and not math.isclose(vdiv, expected, rel_tol=1e-3, abs_tol=1e-9):
            raise ValueError('%s 档位回读不一致：期望%sV/div，实际%sV/div' % (title, expected, vdiv))
        vmax = finite_measurement(_run_test_measure(engine, engine.scope.get_measurement, channel, 'vmax'), title + ' MAX')
        vmin = finite_measurement(_run_test_measure(engine, engine.scope.get_measurement, channel, 'vmin'), title + ' MIN')
        if vmin > vmax:
            raise ValueError(title + ' MAX/MIN读数顺序无效')
        # SDS displays eight vertical divisions with center=-OFST. Use actual
        # per-channel PAVA values; display SIMP slots may belong to another CH.
        half = 4 * vdiv
        upper, lower = -offset + half, -offset - half
        if not all(math.isfinite(value) for value in (half, upper, lower)):
            raise ValueError(title + ' 档位/偏移无法构成有效显示范围')
        margin = .02 * half
        if vmax >= upper - margin or vmin <= lower + margin:
            raise ValueError('%s 波形削顶：MAX=%sV，MIN=%sV，显示[%s,%s]V' % (title, vmax, vmin, lower, upper))
        actual[physical] = dict(channel=channel, vdiv=vdiv, offset=offset,
                                vmax=vmax, vmin=vmin, clipped=False)
        maxima[channel] = vmax
    return actual, maxima


def apply_case_trigger(engine, config, channel):
    if any(key in config for key in ('trigger_source', 'trigger_level', 'trigger_edge')):
        settings = {'edge': config.get('trigger_edge', 'RISE').lower()}
        if 'trigger_level' in config:
            settings['level'] = config['trigger_level']
        _run_test_command(engine, engine.scope.setup_trigger,
                          config.get('trigger_source', channel), **settings)


def finite_measurement(value, label, *, positive=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (positive and value <= 0)):
        raise ValueError('%s 未返回有效%s读数: %r' % (label, '正数' if positive else '有限', value))
    return value


def _safe_values(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _safe_values(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_safe_values(item) for item in value]
    return value


def emit_native_record(engine, event, record, config):
    record = _safe_values(deepcopy(record))
    enabled = config.get('screenshot', True)
    if 'screenshot' in record:
        path, reason = screenshot_file(record.get('screenshot'))
        record['screenshot'] = path
        record['screenshot_status'] = 'ready' if path else (
            'disabled' if not enabled else 'skipped' if record.get('valid') is False else 'failed')
        if enabled and path is None and record.get('valid') is not False:
            record['screenshot_error'] = failure_reason(engine, 'screenshot', reason)
            context = case_context(engine)
            if context and context.reasons:
                record['screenshot_error'] = '; '.join(context.reasons)
    engine._emit(event, record)


def emit_point_failure(engine, event, record, config, reason):
    record = dict(record, valid=False, error=str(reason))
    if event != 'cpscan_data':
        record['screenshot'] = None
    emit_native_record(engine, event, record, config)


def capture_action_result(engine, path):
    """The screenshot helper owns its transfer retry; publish only a real file."""
    before = getattr(engine, '_screenshot_failures_reported', 0)
    before = before if type(before) is int else 0
    check_case_stop(engine)
    actual = engine.scope_get_screenshot(path)
    check_case_stop(engine)
    actual, reason = screenshot_file(actual)
    if actual is not None:
        return {'screenshot': actual, 'screenshot_status': 'ready'}
    reason = failure_reason(engine, 'screenshot', reason)
    after = getattr(engine, '_screenshot_failures_reported', 0)
    after = after if type(after) is int else 0
    if after == before:
        report_failure(engine, '自由组合截图保存失败', reason, phase='capture')
    remember_failure(engine, 'instrument', reason)
    engine.running = False  # Prevent layered action retries and later outputs.
    return {'screenshot': None, 'screenshot_status': 'failed',
            'screenshot_error': reason, 'applied': 0}


def release_short(engine):
    ok = True
    for title, method, args in (
        ('短路关闭', engine.load.set_short, (False,)),
        ('负载输出关闭', engine.load.set_output, (False,)),
    ):
        try:
            _run_test_command(engine, method, *args, energize=False)
        except Exception as error:
            ok = False
            report_failure(engine, title + '失败', str(error), phase='cleanup')
    return ok


def safe_case_boundary(engine, *, scope=True, include_ac=True):
    """Attempt every safe action independently, even after stop or one failure."""
    operations = []
    load = getattr(engine, 'load', None)
    ac = getattr(engine, 'ac', None)
    if load is not None:
        # Legacy/fake drivers may not implement dynamic; declared production
        # load does. Required short/current/output methods remain fail closed.
        dynamic_stop = getattr(load, 'stop_dynamic_mode', None) or getattr(load, 'stop_dynamic', None)
        if callable(dynamic_stop):
            operations.append(('负载动态模式停止', dynamic_stop, ()))
        operations.extend([
            ('短路关闭', load.set_short, (False,)),
            ('负载电流归零', load.set_current, (0,)),
            ('负载输出关闭', load.set_output, (False,)),
        ])
    if include_ac and ac is not None:
        if callable(getattr(ac, 'reset_voltage_to_zero', None)):
            operations.append(('AC 电压归零', ac.reset_voltage_to_zero, ()))
        elif callable(getattr(ac, 'set_voltage', None)):
            operations.append(('AC 电压归零', ac.set_voltage, (0,)))
        elif callable(getattr(ac, 'set_vf', None)):
            operations.append(('AC 电压归零', ac.set_vf, (0, 50)))
        operations.append(('AC 输出关闭', ac.set_output, (False,)))
    scope_driver = getattr(engine, 'scope', None)
    if scope and scope_driver is not None:
        operations.append(('示波器 AUTO 恢复', scope_driver.set_trigger_mode, ('AUTO',)))
    ok = True
    for label, operation, args in operations:
        try:
            _run_test_command(engine, operation, *args, energize=False)
        except Exception as error:
            ok = False
            report_failure(engine, label + '失败', '%s: %s' % (type(error).__name__, error), phase='cleanup')
    return ok


@contextmanager
def _scoped_adapter(engine, context):
    original = {}
    had_context = '_test_case_context' in engine.__dict__
    previous_context = getattr(engine, '_test_case_context', None)
    engine._test_case_context = context

    def install(name, factory):
        method = getattr(engine, name, None)
        if not callable(method):
            return
        original[name] = (name in engine.__dict__, engine.__dict__.get(name))
        setattr(engine, name, factory(method))

    def mark(reason):
        context.failed = True
        reason = str(reason)
        if reason not in context.reasons:
            context.reasons.append(reason)
        engine.running = False  # Stop later native points, without cancelling the task.

    def reporter(method):
        def scoped(title, message='', **kwargs):
            if case_context(engine) is context:
                mark('%s: %s' % (title, message))
            return method(title, message, **kwargs)
        return scoped

    def emitter(method):
        def scoped(key, *args):
            if case_context(engine) is not context:
                return method(key, *args)
            if key == 'error':
                mark(': '.join(str(value) for value in args))
            if key == 'progress':
                context.point, context.total = args[:2]
                return method('case_progress', dict(case_id=context.id, case_index=context.index,
                    case_label=context.label, case_type=context.case_type,
                    current=context.point, total=context.total, state='running'))
            if key == BY_ID[context.case_type].event and args and isinstance(args[0], dict):
                record = deepcopy(args[0])
                sequence = engine._fc_type_seq
                sequence[context.case_type] = sequence.get(context.case_type, 0) + 1
                record.update(n=sequence[context.case_type], case_id=context.id,
                              case_index=context.index, case_label=context.label,
                              case_type=context.case_type, record_type=context.case_type,
                              task_type='freecombo')
                session = getattr(engine, '_task', None)
                if session is not None:
                    record['task_id'] = session.id
                if record.get('valid') is False:
                    record.setdefault('error', '; '.join(context.reasons) or '测试点无有效测量')
                if context.failed:
                    record.update(case_failed=True, case_error='; '.join(context.reasons))
                context.records += 1
                method(key, record)
                engine._fc_seq += 1
                aggregate = dict(deepcopy(record), canonical_n=record['n'],
                                 n=engine._fc_seq, readings=deepcopy(record))
                return method('freecombo_data', aggregate)
            return method(key, *args)
        return scoped

    def measurement(method):
        def scoped(*args, **kwargs):
            if case_context(engine) is context:
                check_case_stop(engine)
            result = method(*args, **kwargs)
            if case_context(engine) is context:
                check_case_stop(engine)
            return result
        return scoped

    install('_emit', emitter)
    install('_report_task_error', reporter)
    install('_instrument_measure', measurement)
    try:
        yield context
    finally:
        for name, (present, value) in original.items():
            if present:
                setattr(engine, name, value)
            else:
                delattr(engine, name)
        if not had_context:
            engine.__dict__.pop('_test_case_context', None)
        else:
            engine._test_case_context = previous_context


def run_test_case(engine, step):
    compiled = compile_test_case(step)  # Validate before any instrument operation.
    engine._fc_case_seq = getattr(engine, '_fc_case_seq', 0) + 1
    context = CaseContext(compiled['case_type'], compiled['label'],
                          engine._fc_case_seq, deepcopy(compiled['config']))
    session = getattr(engine, '_task', None)
    context.run_id = session.id if session is not None else getattr(engine, '_run_id', context.id)
    cancelled = False
    raised = None
    with _scoped_adapter(engine, context):
        try:
            check_case_stop(engine)
            if not safe_case_boundary(engine, scope=context.case_type != 'cpscan'):
                raise ReportedFailure('用例开始前安全关断失败')
            check_case_stop(engine)
            from .registry import FLOW_REGISTRY
            flow = FLOW_REGISTRY[context.case_type]
            getattr(engine, flow.method)(deepcopy(context.config), *flow.args)
            check_case_stop(engine)
        except _TestStopped as error:
            cancelled = not context.failed
            raised = error
        except ReportedFailure as error:
            raised = error
        except Exception as error:
            report_failure(engine, '组合用例执行失败', '%s: %s: %s' % (
                context.label, type(error).__name__, error))
            raised = error
        finally:
            # A failed or interrupted case aborts the sequence. Let the active
            # task owner handle AC zero/OFF once, while restoring the scope here.
            parent_closes_ac = ((context.failed or raised is not None)
                                and getattr(engine, '_task_active', False)
                                and getattr(getattr(engine, 'ac', None), '_connected', True))
            safe_case_boundary(engine, scope=context.case_type != 'cpscan', include_ac=not parent_closes_ac)
        if context.failed and context.records == 0 and not cancelled:
            emit_point_failure(engine, BY_ID[context.case_type].event,
                {'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')}, context.config,
                '; '.join(context.reasons) or str(raised))
        engine._emit('case_progress', dict(case_id=context.id, case_index=context.index,
            case_label=context.label, case_type=context.case_type,
            current=context.point, total=context.total,
            state='cancelled' if cancelled else ('failed' if context.failed else 'completed')))
    if context.failed:
        engine._fc_err = max(1, getattr(engine, '_fc_err', 0))
        raise ReportedFailure('; '.join(context.reasons) or str(raised))
    if cancelled:
        raise raised
    if raised:
        raise raised
    return context
