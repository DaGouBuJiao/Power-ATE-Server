"""One ordered, cancellable execution path for ripple and dynamic points."""
import datetime

from src.domain.dynamic_load_timing import quantize_dynamic_timing

from .artifacts import capture_stopped_screenshot, shot_path
from .commands import _TestStopped
from .failures import failure_reason, report_failure
from .single_io import (SupplySetup, check_running, clock, command, measure,
                        outcome_fields, owned_measurements, point_deadline, wait)
from .single_plan import build_single_plan, count, number
from .waveform_sampling import (SamplingPolicy, WaveformQualityError, envelope,
                                confirm_frozen_window, finite, freeze_measurement, fresh_window,
                                load_sample, normalize_waveform, offset_limit)


class DynamicCleanupError(RuntimeError):
    """An unconfirmed mode exit/output OFF forbids a new energizing attempt."""


def dynamic_settings(cfg):
    frequency = number(cfg.get('freq_hz', 100), '动态频率', .1, 1000)
    duty = number(cfg.get('duty_pct', 50), '动态占空比', .1, 99.9)
    if cfg.get('slew_a_per_us') is not None:
        raise ValueError('当前驱动未实现并验证TRANSITION斜率设置，请使用默认仪器斜率')
    return frequency, duty, count(cfg.get('cycles', 1), '动态采集周期数', 1, 100), \
        quantize_dynamic_timing(frequency, duty)


def prepare_scope(engine, kind, cfg):
    channel = 3
    coupling = cfg.get('scope_coupling', 'AC' if kind == 'ripple' else 'DC')
    if coupling not in ('AC', 'DC'):
        raise ValueError('波形测量耦合只能为AC/DC；GND无法测量被测物')
    if kind == 'dynamic' and coupling != 'DC':
        raise ValueError('动态响应绝对电压测量要求DC耦合，AC耦合会丢失直流电压')
    scale = number(cfg.get('scope_scale', .05 if kind == 'ripple' else .5), '示波器档位', .0005, 10)
    default_timebase = .02 if kind == 'ripple' else .01
    timebase = cfg.get('scope_timebase')
    timebase = default_timebase if timebase is None else number(timebase, '示波器时基', 1e-9, 100)
    trigger = cfg.get('scope_trigger', 'AUTO' if kind == 'ripple' else 'SINGLE')
    if trigger not in ('AUTO', 'NORM', 'SINGLE'):
        raise ValueError('自动测试不能使用STOP触发模式，无法获得新鲜波形')
    command(engine, engine.scope.set_attenuation, channel, 1)
    command(engine, engine.scope.set_persistence, False, energize=False)
    command(engine, engine.scope.setup_channel, channel, scale=scale, offset=0,
            coupling=coupling, bandwidth=cfg.get('scope_bandwidth', '20M'), invert=False)
    command(engine, engine.scope.set_timebase, timebase)
    command(engine, engine.scope.clear_cursors)
    command(engine, engine.scope.setup_dynamic_measurements, channel)
    command(engine, engine.scope.set_trigger_mode, 'AUTO')


def reset_display(engine):
    # CLE also removes displayed items on this scope; independent writes matter.
    for text in ('MEAS:SIMP:CLE', 'MEAS:SIMP:ITEM PKPK,ON',
                 'MEAS:SIMP:ITEM MAX,ON', 'MEAS:SIMP:ITEM MIN,ON'):
        command(engine, engine.scope.write, text)


def adaptive_ripple_scale(engine, *, offset=0):
    steps = (.001, .002, .005, .01, .02, .05, .1, .2, .5, 1, 2, 5, 10)
    probe = .05
    while abs(offset) > offset_limit(probe):
        probe = next(value for value in steps if value > probe)
    last = '无有效波形'
    for _ in range(5):
        command(engine, engine.scope.write, 'C3:VDIV %.6E V' % probe)
        command(engine, engine.scope.write, 'C3:OFST %.6E V' % offset)
        wait(engine, .4)
        raw = measure(engine, engine.scope.get_measurements, 3)
        bounds = measure(engine, engine.scope.get_vdiv_ofst, 3)
        try:
            values = normalize_waveform(raw, 'ripple', bounds)
        except WaveformQualityError as error:
            last = str(error)
            if error.diagnostics.get('clipped'):
                larger = [value for value in steps if value >= probe * 2]
                if not larger:
                    raise
                probe = larger[0]
            else:
                smaller = [value for value in steps if value < probe]
                smaller = [value for value in smaller if abs(offset) <= offset_limit(value)]
                if not smaller:
                    raise
                probe = smaller[-1]
            continue
        ideal = max(probe, values['vpp'] / 4.8)
        chosen = next((value for value in steps if value >= ideal), steps[-1])
        if chosen != probe:
            command(engine, engine.scope.write, 'C3:VDIV %.6E V' % chosen)
            command(engine, engine.scope.write, 'C3:OFST %.6E V' % offset)
            wait(engine, .2)
        actual, _offset = measure(engine, engine.scope.get_vdiv_ofst, 3)
        if not finite(actual) or abs(actual - chosen) > max(1e-6, chosen * .02):
            raise WaveformQualityError('纹波档位回读不匹配: 请求%s/div 实际%s' % (chosen, actual))
        return '%sV/div' % chosen
    raise WaveformQualityError('纹波自适应档位失败: %s' % last)


def screenshot_name(engine, kind, point, attempt, cycle):
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    # No clear_screenshots: old records and backups retain their real PNGs.
    return '%s_%s_p%d_a%d_c%d_%s.png' % (
        kind, getattr(engine, '_run_id', 'single'), point.n, attempt, cycle, stamp)


def frozen_capture(engine, kind, point, attempt, cycle, *, enabled=True, window=None):
    captured = False
    try:
        values = freeze_measurement(engine, kind, 3)
        current = (point.current, point.high_current) if kind == 'dynamic' else point.current
        loaded = load_sample(engine, current, target_voltage=point.pd_v if kind == 'ripple' else None)
        if window is not None:
            values['frozen_consistent'] = confirm_frozen_window(window, kind, values, loaded)
        screenshot, status = None, 'not_requested'
        if enabled:
            path = shot_path(kind, screenshot_name(engine, kind, point, attempt, cycle))
            captured = True
            screenshot, status = capture_stopped_screenshot(
                engine, path, report_errors=False, already_frozen=True)
        values['screenshot_error'] = (failure_reason(engine, 'screenshot', '截图保存失败')
                                      if status == 'failed' else None)
        check_running(engine)
        return values, loaded, screenshot, status
    finally:
        # Includes measurement failure before the artifact helper is entered.
        if not captured:
            command(engine, engine.scope.set_trigger_mode, 'AUTO', energize=False)


def single_frozen_capture(engine, *, kind, cfg, point, attempt, cycle):
    """Acquire one fresh frame; publish its validated readings and exact PNG.

    Setup/auto-ranging probes are not result samples. A single frame establishes
    finite, ordered, unclipped measurements, without claiming temporal stability.
    The owning point deadline bounds triggering, measurement and screenshot IO.
    """
    started = clock(engine).monotonic()
    trigger = cfg.get('scope_trigger', 'AUTO' if kind == 'ripple' else 'SINGLE')
    command(engine, engine.scope.set_trigger_mode, trigger)
    if trigger in ('SINGLE', 'NORM'):
        while True:
            state = measure(engine, engine.scope.get_trigger_status)
            if state is True:
                break
            if state is None:
                raise WaveformQualityError('示波器无法回读新帧触发状态')
            wait(engine, .1)
    else:
        # Allow a complete new screen after clearing old measurements. AUTO can
        # free-run without an edge; SINGLE/NORM must confirm an actual trigger.
        timebase = cfg.get('scope_timebase')
        timebase = (.02 if kind == 'ripple' else .01) if timebase is None else timebase
        wait(engine, max(.1, 14 * timebase))
    values, loaded, screenshot, status = frozen_capture(
        engine, kind, point, attempt, cycle, enabled=cfg.get('screenshot', True))
    diagnostics = {'steady': None, 'steady_reason': '单次有效采集，未作多次稳态判定',
                   'samples': 1, 'measurement_duration_s': round(clock(engine).monotonic() - started, 3)}
    return values, loaded, screenshot, status, diagnostics


def ripple_point(engine, cfg, policy, point, attempt):
    command(engine, engine.load.set_current, point.current)
    command(engine, engine.load.set_output, True)
    wait(engine, number(cfg.get('settle_time', 2), '稳定等待', 0, 30))
    if cfg.get('scope_auto_scale', True):
        with point_deadline(engine, policy.timeout):
            offset = (-load_sample(engine, point.current, target_voltage=point.pd_v)['vout']
                      if cfg.get('scope_coupling', 'AC') == 'DC' else 0)
            scale = adaptive_ripple_scale(engine, offset=offset)
    else:
        scale = '%sV/div (固定)' % cfg.get('scope_scale', .05)
    reset_display(engine)
    trigger = cfg.get('scope_trigger', 'AUTO')
    if policy.count == 1:
        with point_deadline(engine, policy.timeout):
            values, loaded, screenshot, status, diagnostics = single_frozen_capture(
                engine, kind='ripple', cfg=cfg, point=point, attempt=attempt, cycle=1)
        return {**diagnostics, 'cur': point.current, 'vout': loaded['vout'],
                'v_load': loaded['vout'], 'i_load': loaded['iout'],
                'vpp': values['vpp'], 'vrms': None, 'freq': None,
                'auto_vdiv': scale, 'clipped': False, 'valid': True,
                'frozen_consistent': None,
                'skip': False, 'quality_reason': None, 'failure_reason': None,
                'screenshot': screenshot, 'screenshot_status': status,
                'screenshot_error': values['screenshot_error'],
                'screenshot_measurements': values}
    command(engine, engine.scope.set_trigger_mode, 'AUTO' if trigger == 'SINGLE' else trigger)
    with point_deadline(engine, policy.timeout):
        rows, diagnostics = fresh_window(engine, 'ripple', policy, 3, point.current, point.pd_v, trigger)
    with point_deadline(engine, policy.timeout):
        values, loaded, screenshot, status = frozen_capture(engine, 'ripple', point, attempt, 1,
                                                           enabled=cfg.get('screenshot', True), window=rows)
    return {**diagnostics, 'cur': point.current, 'vout': loaded['vout'],
            'v_load': loaded['vout'], 'i_load': loaded['iout'],
            'vpp': values['vpp'], 'vrms': None, 'freq': None,
            'window_peak_vpp': max(row['vpp'] for row in rows),
            'window_min_vpp': min(row['vpp'] for row in rows),
            'auto_vdiv': scale, 'clipped': False, 'valid': True,
            'frozen_consistent': values['frozen_consistent'],
            'skip': False, 'quality_reason': None, 'failure_reason': None,
            'screenshot': screenshot, 'screenshot_status': status,
            'screenshot_error': values['screenshot_error'],
            'screenshot_measurements': values}


def dynamic_baseline(engine, cfg, policy, point):
    """Allow acknowledged load output to establish without relaxing readback."""
    wait(engine, number(cfg.get('settle_time', .5), '稳定等待', 0, 30))
    started = clock(engine).monotonic()
    consecutive, reason = 0, '未取得合格预载回读'
    try:
        with point_deadline(engine, policy.timeout):
            while True:
                try:
                    baseline = load_sample(engine, point.current, target_voltage=point.pd_v)
                except WaveformQualityError as error:
                    consecutive, reason = 0, str(error)
                else:
                    consecutive += 1
                    if consecutive >= 2:
                        return baseline
                    reason = '合格预载回读尚未连续确认两次'
                wait(engine, policy.interval)
    except TimeoutError as error:
        raise WaveformQualityError('动态预载建立 %.1fs 超时: %s' % (
            clock(engine).monotonic() - started, reason)) from error


def dynamic_point(engine, cfg, policy, point, attempt):
    frequency, duty, cycles, timing = dynamic_settings(cfg)
    slew = None
    try:
        # Establish a verified safe low current before starting TRANSITION.
        command(engine, engine.load.set_current, point.current)
        command(engine, engine.load.set_output, True)
        baseline = dynamic_baseline(engine, cfg, policy, point)
        command(engine, engine.load.set_dynamic_mode, point.current, point.high_current,
                frequency, duty, slew_a_per_us=slew)
        command(engine, engine.load.trigger)
        wait(engine, max(number(cfg.get('settle_time', .5), '稳定等待', 0, 30),
                         2 / timing['freq_hz_actual']))
        with point_deadline(engine, policy.timeout):
            high, low = engine._dyn_coarse_probe(3, baseline['vout'])
            if not engine._dyn_vdiff_valid(high, low):
                raise WaveformQualityError('动态粗测未取得有限、有序的最大/最小值')
            if cfg.get('scope_auto_scale', True):
                engine._dyn_setup_vertical(3, baseline['vout'], vmax_c=high, vmin_c=low)
            else:
                scale = number(cfg.get('scope_scale', .5), '固定档位', .0005, 10)
                command(engine, engine.scope.write, 'C3:VDIV %.6E V' % scale)
                command(engine, engine.scope.write, 'C3:OFST %.6E V' % (-(high + low) / 2))
            command(engine, engine.scope.setup_trigger, 3, edge='fall', level=(high + low) / 2)
        ledger = []
        sample_total, acquisition_time = 0, 0.0
        for cycle in range(1, cycles + 1):
            reset_display(engine)
            trigger = cfg.get('scope_trigger', 'SINGLE')
            command(engine, engine.scope.set_trigger_mode, 'AUTO' if trigger == 'SINGLE' else trigger)
            # Each cycle contains at least two complete A/B periods even at low Hz.
            wait(engine, max(.2, 2 / timing['freq_hz_actual']))
            if policy.count == 1:
                with point_deadline(engine, policy.timeout):
                    values, loaded, screenshot, status, diagnostics = single_frozen_capture(
                        engine, kind='dynamic', cfg=cfg, point=point, attempt=attempt, cycle=cycle)
            else:
                with point_deadline(engine, policy.timeout):
                    _rows, diagnostics = fresh_window(engine, 'dynamic', policy, 3,
                                                      (point.current, point.high_current), trigger=trigger)
                with point_deadline(engine, policy.timeout):
                    values, loaded, screenshot, status = frozen_capture(engine, 'dynamic', point, attempt, cycle,
                                                                        enabled=cfg.get('screenshot', True), window=_rows)
            ledger.append({**values, **loaded, 'cycle': cycle, 'screenshot': screenshot,
                           'screenshot_status': status, 'samples': diagnostics['samples'],
                           'measurement_duration_s': diagnostics['measurement_duration_s']})
            sample_total += diagnostics['samples']
            acquisition_time += diagnostics['measurement_duration_s']
        result = envelope(ledger)
        selected = next(row for row in ledger if row['cycle'] == result['min_cycle'])
        extremes = [row for row in ledger if row['cycle'] in (result['min_cycle'], result['max_cycle'])]
        return {**result, **timing, 'cur_low': point.current, 'cur_high': point.high_current,
                'freq_hz': frequency, 'duty_pct': duty, 'slew': slew,
                'vout': baseline['vout'], 'recovery_time': None, 'coarse_failed': False,
                'valid': True, 'clipped': False, 'quality_reason': None, 'failure_reason': None,
                'frozen_consistent': True if policy.count > 1 else None,
                'steady': True if policy.count > 1 else None,
                'steady_reason': '各周期新鲜窗口均稳定且无削波' if policy.count > 1 else '单次有效采集，未作多次稳态判定',
                'samples': sample_total, 'measurement_duration_s': round(acquisition_time, 3),
                'cycles': cycles, 'cycle_results': ledger, 'screenshot_cycle': selected['cycle'],
                'screenshot_measurements': {key: selected[key] for key in ('vmin', 'vmax', 'vpp')},
                'extrema_screenshots': extremes, 'screenshot': selected['screenshot'],
                'screenshot_status': selected['screenshot_status'],
                'screenshot_error': selected['screenshot_error']}
    finally:
        cleanup_errors = []
        # An exit NACK must not prevent the independent OFF attempt. Neither
        # failure permits retrying while the previous mode/output is uncertain.
        for method, args in ((engine.load.stop_dynamic_mode, ()),
                             (engine.load.set_output, (False,))):
            try:
                command(engine, method, *args, energize=False)
            except Exception as error:
                cleanup_errors.append('%s: %s' % (type(error).__name__, error))
        if cleanup_errors:
            raise DynamicCleanupError('动态模式收尾未确认: %s' % '; '.join(cleanup_errors))


def failure_record(kind, point, errors, diagnostics):
    reason = errors[-1]
    record = {'valid': False, 'quality_reason': reason, 'failure_reason': reason,
              'vout': None, 'vpp': None, 'clipped': diagnostics.get('clipped'),
              'steady': False, 'steady_reason': diagnostics.get('steady_reason', reason),
              'samples': diagnostics.get('samples', 0),
              'measurement_duration_s': diagnostics.get('measurement_duration_s', 0),
              'screenshot': None, 'screenshot_status': 'not_requested', **diagnostics}
    if kind == 'ripple':
        record.update({'cur': point.current, 'vrms': None, 'freq': None, 'skip': False,
                       'v_load': None, 'i_load': None, 'auto_vdiv': None})
    else:
        record.update({'cur_low': point.current, 'cur_high': point.high_current,
                       'vmax': None, 'vmin': None, 'recovery_time': None,
                       'coarse_failed': True, 'cycle_results': []})
    return record


def run_waveform_test(engine, kind, cfg):
    failed = 0
    label = '纹波' if kind == 'ripple' else '动态响应'
    try:
        points = build_single_plan(kind, cfg)
        policy = SamplingPolicy.from_config(cfg)
        if kind == 'dynamic':
            dynamic_settings(cfg)  # Reject unrealizable timing/slew before any IO.
        engine._emit('progress', 0, len(points))
        with owned_measurements(engine):
            supply = SupplySetup(engine, cfg)
            supply.connect_protocol()
            prepare_scope(engine, kind, cfg)
            for point in points:
                check_running(engine)
                started = clock(engine).monotonic()
                errors, diagnostics = [], {}
                engine._emit('status', '[%s] %s' % (label, point.context))
                record = None
                for attempt in range(1, policy.retries + 1):
                    try:
                        supply.prepare(point, force=attempt > 1)
                        record = (ripple_point if kind == 'ripple' else dynamic_point)(
                            engine, cfg, policy, point, attempt)
                        break
                    except _TestStopped:
                        raise
                    except DynamicCleanupError:
                        raise
                    except Exception as error:
                        errors.append('%s: %s' % (type(error).__name__, error))
                        diagnostics = getattr(error, 'diagnostics', {})
                        # A retry is a status; only an exhausted point becomes a failure.
                        engine._emit('status', '[%s] %s 第%d/%d次失败: %s' % (
                            label, point.context, attempt, policy.retries, errors[-1]))
                        command(engine, engine.load.set_output, False, energize=False)
                        if attempt < policy.retries:
                            wait(engine, .3)
                if record is None:
                    failed += 1
                    record = failure_record(kind, point, errors, diagnostics)
                    engine._emit('error', '%s测试点失败' % label, '%s: %s' % (point.context, errors[-1]))
                check_running(engine)
                fields = outcome_fields(point, errors, started, engine)
                # An exhausted attempt already appears in the error ledger.
                fields['attempt'] = min(policy.retries, len(errors) + (record['valid'] is True))
                record.update(fields)
                capture_errors = [row.get('screenshot_error') for row in record.get('cycle_results', [record])
                                  if row.get('screenshot_status') == 'failed']
                if capture_errors:
                    report_failure(engine, '%s截图保存失败' % label,
                                   '%s: %s' % (point.context, '; '.join(capture_errors)), phase='capture')
                engine._emit(kind + '_data', record)
                engine._emit('progress', point.n, len(points))
    except _TestStopped:
        engine._emit('status', '%s测试已停止' % label)
    except Exception as error:
        failed += 1
        engine._emit('error', '%s测试异常终止' % label, '%s: %s' % (type(error).__name__, error))
    finally:
        engine._test_cleanup(cfg.get('use_pd', False), failed)
