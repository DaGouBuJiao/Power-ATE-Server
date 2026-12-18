"""GB 20943 Appendix A acquisition, separate from ordinary efficiency tuning.

Standard active points use a full 300 s input/output window after they
observe input stability for at least 300 s.
The convergence numbers below are engineering safeguards, not GB tolerances.
"""
from src.utils.record_time import record_time_fields
import time

from .commands import _TestStopped, _run_test_command, _run_test_measure
from .efficiency_setup import check_running
from .efficiency_statistics import finite, sample_valid, time_mean, integration_agrees


CN_METHOD_REVISION = 'gb20943-appendix-a-20261118.1'
OBSERVATION_SECONDS = 300
INTEGRATION_SECONDS = 300
NO_LOAD_SETTLE_SECONDS = 60  # CNIS implementation FAQ, question 7 (recommendation).


def is_cn_energy(config):
    ids = config.get('standard_ids', [])
    return (config.get('test_profile') == 'energy_efficiency'
            and any(isinstance(sid, str) and sid.startswith('cn_gb20943_2025_grade') for sid in ids))


def _observe(engine, point):
    started = time.monotonic()
    deadline = started + 1800
    rows = []
    last_notice = -10.0
    while True:
        check_running(engine)
        row = engine._eff_fresh_sample()
        if (not finite(row.get('pin')) or row['pin'] < 0
                or not sample_valid(dict(row, pin=1.0), point.current, point.pd_v)):
            raise ValueError('标准观察期间输入/输出读数缺失或工况不符')
        rows.append(dict(row, pout=row['vout'] * row['iout']))
        elapsed = time.monotonic() - started
        if elapsed - last_notice >= 10:
            engine._emit('status', '[标准稳态观察] %s，%.0f/%ds' % (point.context, elapsed, OBSERVATION_SECONDS))
            last_notice = elapsed
        if elapsed >= OBSERVATION_SECONDS:
            # Compare complete adjacent 60 s averages. Burst zeros stay in the
            # time-weighted power means; no outlier trimming or instantaneous η.
            end = rows[-1]['t']
            older = [r for r in rows if end - 120 <= r['t'] <= end - 60]
            recent = [r for r in rows if end - 60 <= r['t'] <= end]
            if (len(older) >= 3 and len(recent) >= 3
                    and all(integration_agrees(time_mean(older, key), time_mean(recent, key))
                            for key in ('pin', 'pout'))):
                return {'duration_s': elapsed, 'samples': len(rows),
                        'stability_method': 'adjacent_60s_time_weighted_power_means',
                        'stability_tolerance': 'max(0.005 W, 0.5%); engineering safeguard'}
        if time.monotonic() >= deadline:
            raise TimeoutError('标准工况观察1800s后输入/输出平均功率仍未稳定')
        engine._eff_wait(1)


def skipped_stability_observation(engine):
    engine._emit('status', '[调试模式] 已跳过300秒稳态观察')
    return {'status': 'skipped', 'duration_s': 0, 'samples': 0}


def _acquire_debug_active(engine, config, point, observation):
    engine._emit('status', '[调试模式] 已跳过带载固定300秒积分，使用稳态采样或短时自适应积分')
    # The outer standard path owns settling and observation. The reentrant
    # acquisition lock keeps background sampling paused during the transition.
    sampling = dict(config, settle_delay=0, use_integ=True, use_pm_integ=False, use_thd_pf=False)
    result = engine.acquire_efficiency_point(sampling, target_cur=point.current,
                                             target_voltage=point.pd_v,
                                             rated_current=point.rated_current)
    result['standard_method'] = {'revision': CN_METHOD_REVISION, 'observation': observation,
                                 'integration_s': result.get('integration_s'),
                                 'use_long_integration': False,
                                 'active_acquisition_policy': 'ordinary_efficiency',
                                 'ac_setup': 'shared_voltage_gate'}
    if 'error' not in result:
        result['quality_reason'] = ('调试运行跳过带载固定300秒积分；' + result['quality_reason'])
    return result


def acquire_cn_active(engine, config, point):
    """No deferred integration; retain ownership through observation and window."""
    with engine._eff_owned_acquisition():
        engine._eff_wait(max(1, config.get('settle_delay', 1)))
        if config.get('use_stability_observation') is False:
            observation = skipped_stability_observation(engine)
            quality_reason = '调试运行跳过稳态观察，完成独立300秒输入/输出功率窗口'
        else:
            observation = _observe(engine, point)
            quality_reason = '不少于5分钟稳态观察后，完成独立300秒输入/输出功率窗口'
        if config.get('use_long_integration') is False:
            result = _acquire_debug_active(engine, config, point, observation)
            if 'error' in result:
                return result
        else:
            required = ('read_integration_settings', 'configure_integration', 'start_integration_window',
                        'read_integration_state', 'stop_integration_window', 'restore_integration_settings')
            if any(not callable(getattr(engine.pwr, name, None)) for name in required):
                raise RuntimeError('功率计缺少完整的标准输入功率积分接口')
            snapshot = _run_test_measure(engine, engine.pwr.read_integration_settings)
            if (not isinstance(snapshot, dict) or snapshot.get('enabled') is not False
                    or snapshot.get('trigger_state') not in ('STOP', 'FINISH')):
                raise RuntimeError('功率计原状态不明或已有积分运行，未覆盖设置')
            try:
                engine._emit('status', '[标准完整积分] %s，输入/输出同步窗口%ds' % (point.context, INTEGRATION_SECONDS))
                result = engine._eff_window(INTEGRATION_SECONDS, point.current, point.pd_v,
                                            strict_cleanup=True)
                check_running(engine)
            finally:
                # _eff_window also stops on exceptions. Independently require an ACK
                # here; failed STOP/restoration must terminate the run, not retry.
                errors = []
                for method, args in ((engine.pwr.stop_integration_window, ()),
                                     (engine.pwr.restore_integration_settings, (snapshot,))):
                    try:
                        _run_test_command(engine, method, *args, energize=False)
                    except Exception as error:
                        errors.append(str(error))
                if errors:
                    raise RuntimeError('标准积分停止/设置恢复失败: ' + '；'.join(errors))
            result.update(measurement_method='integration', integration_windows=1,
                          pin_integration_windows=[result['pin']], converged=True,
                          **record_time_fields(),
                          quality_reason=quality_reason,
                          standard_method={'revision': CN_METHOD_REVISION, 'observation': observation,
                                           'integration_s': INTEGRATION_SECONDS, 'ac_setup': 'shared_voltage_gate'})
        warnings = []
        for key in ('pf', 'thd'):
            reader = getattr(engine.pwr, 'read_' + key, None)
            try:
                value = _run_test_measure(engine, reader) if callable(reader) else None
                if not finite(value) or (not 0 <= value <= 1 if key == 'pf' else value < 0):
                    raise ValueError('读数缺失或无效')
                result[key] = value
            except _TestStopped:
                raise
            except Exception as error:
                result[key] = None
                warnings.append('%s: %s' % (key, error))
        if warnings:
            result['optional_measurement_errors'] = warnings
        return result
