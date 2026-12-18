"""Optional full-load warmup with acknowledged setup and synchronous sampling."""
from dataclasses import replace
import time

from .commands import _run_test_command
from .efficiency_attempts import result_errors
from .efficiency_plan import finite_number, _rated_current
from .efficiency_setup import check_running, wait_running
from .efficiency_thermal import assess_thermal_window


def _acquire_window(engine, sampling, current, voltage, first_sample, deadline):
    conditions = dict(target_cur=current, target_voltage=voltage, rated_current=current,
                      first_in_group=first_sample)
    result = engine.acquire_efficiency_point(sampling, **conditions)
    check_running(engine)
    errors = result_errors(result)
    # Only a known electrical stability timeout can use one full energy window.
    # Missing/invalid/communication measurements retain their original failure.
    stable_timeout = len(errors) == 1 and errors[0].startswith('效率稳态采样超时:') and any(
        marker in errors[0] for marker in ('波动', '漂移', '均值尚未收敛'))
    if sampling['use_integ'] and stable_timeout and deadline - time.monotonic() >= 16:
        engine._emit('status', '[暖机] 电气稳态未收敛，尝试一个完整10s功率积分窗口: %s' % errors[0])
        fallback = dict(sampling, use_pm_integ=True, pm_integ_s=10)
        result = engine.acquire_efficiency_point(fallback, **conditions)
        check_running(engine)
    return result


def warmup(engine, config, points, setup):
    if not config.get('use_warmup'):
        return
    minimum = finite_number(config.get('warmup_min_time', 600), '暖机最小时长')
    if minimum > 86400:
        raise ValueError('暖机最小时长不能超过86400秒')
    first = min(points, key=lambda point: (point.ac_v, point.ac_f, point.n))
    voltage = finite_number(config.get('warmup_pd_voltage', 20), '暖机协议电压', positive=True) if config.get('use_pd') else None
    current = finite_number(config.get('warmup_pd_current', _rated_current(config, voltage, [point.rated_current for point in points])),
                            '暖机满载电流', positive=True) if config.get('use_pd') else max(point.rated_current for point in points)
    point = replace(first, n=0, pd_v=voltage, current=current, rated_current=current)
    engine._emit('status', '[老化稳定检测] AC%.0fV/%.0fHz %s %.3fA，至少%.0fs' % (
        point.ac_v, point.ac_f, '%s%sV' % (point.protocol.upper(), voltage) if voltage else '适配器', current, minimum))
    setup.prepare_group(point, force=True)
    setup.set_point_current(point)
    setup.recover_protection(point)
    sampling = dict(config, use_integ=bool(config.get('use_integ', True)),
                    use_pm_integ=False, use_warmup=False)
    started = time.monotonic()
    deadline = started + minimum + 1800
    first_sample = True
    windows = []
    reason = '尚未采集热稳定窗口'
    while True:
        check_running(engine)
        if time.monotonic() >= deadline:
            raise RuntimeError('满载暖机最小时长%.0fs后等待1800s仍未收敛: %s' % (minimum, reason))
        sampling['max_timeout'] = min(float(config.get('max_timeout', 30)), deadline - time.monotonic())
        sampling['acquisition_deadline'] = deadline
        result = _acquire_window(engine, sampling, current, voltage, first_sample, deadline)
        first_sample = False
        check_running(engine)
        errors = result_errors(result)
        if errors:
            raise RuntimeError('满载暖机采集失败: %s' % '；'.join(errors))
        if result.get('converged', True):
            windows.append(dict(t=time.monotonic(), pin=result['pin'], pout=result['pout'], eff=result['eff']))
            windows = windows[-6:]
            stable, reason = assess_thermal_window(windows)
        else:
            windows.clear()
            stable = False
            reason = '当前采集窗口未收敛: %s' % (result.get('quality_reason') or '输入功率仍波动')
        if time.monotonic() - started >= minimum and stable:
            break
        engine._emit('status', '[暖机热稳定] %.1fs/%gs，%s' % (time.monotonic() - started, minimum, reason))
        wait_running(engine, min(10.0, max(0, deadline - time.monotonic())))
    setup.unload()
    _run_test_command(engine, engine.ac.set_output, False, energize=False)
    setup.last_ac = setup.last_voltage = None
    engine._emit('status', '[老化稳定检测] 最小时长与热稳定均已满足: %s，开始正式测试' % reason)
