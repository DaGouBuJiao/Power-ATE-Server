"""PD zero-load points measure input power with the trigger released."""
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
import math

from .commands import _TestStopped, _run_test_command
from .efficiency_setup import check_running
from .no_load_conditioning import prepare_efficiency_no_load_input, NoLoadConditioningError


def _adapter_unload(engine):
    failures = []
    for method, value in ((engine.load.set_output, False), (engine.load.set_current, 0)):
        try:
            ack = _run_test_command(engine, method, value, energize=False)
            if ack is None:
                raise RuntimeError('未返回明确命令确认')
        except Exception as error:
            failures.append('%s: %s' % (method.__name__, error))
    if failures:
        raise NoLoadConditioningError('空载负载关闭收尾未确认：' + '；'.join(failures))


def ordinary_no_load_seconds(config):
    seconds = config.get('pm_integ_s', 10) if config.get('use_pm_integ') else config.get('integ_wait', 30)
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or not 1 <= seconds <= 120:
        raise ValueError('0%负载积分时间必须为1~120秒')
    return math.ceil(seconds)


def acquire_adapter_no_load(engine, config, point, setup):
    from .energy_no_load import acquire_input_power
    seconds = ordinary_no_load_seconds(config)
    owner = getattr(engine, '_eff_owned_acquisition', None)
    with owner() if callable(owner) else nullcontext():
        try:
            _adapter_unload(engine)
            conditioning = prepare_efficiency_no_load_input(engine, config, point, setup)
            _adapter_unload(engine)
            result = acquire_input_power(engine, seconds, minimum_seconds=1)
            result.update(measurement_kind='no_load', no_load=True, load_percent=0,
                          no_load_mode='protocol_output_open' if config.get('use_pd') else 'adapter_output_open',
                          target_voltage=5 if config.get('use_pd') else None, target_current=0,
                          no_load_preconditioning=conditioning,
                          no_load_connection={'state': 'load_off_acknowledged',
                                              'source': 'electronic_load_command_ack',
                                              'output_off_ack': True, 'current_zero_ack': True},
                          quality_reason=((config.get('fast_charge_protocol', '').upper() + ' 5V输出保持开启，未释放CC；') if config.get('use_pd') else '适配器输出保持开启；') + '仅负载OFF/0A命令确认，AC输入完整窗口积分，效率不适用')
            return result
        finally:
            _adapter_unload(engine)


def acquire_pd_no_load(engine, config, point, setup):
    # Imported at execution time: energy_no_load also subclasses EfficiencyRun.
    from .energy_no_load import (AcquisitionCleanupError, acquire_input_power,
                                read_km_observation, require_cc_off_observation)
    seconds = ordinary_no_load_seconds(config)
    owner = getattr(engine, '_eff_owned_acquisition', None)
    with owner() if callable(owner) else nullcontext():
        try:
            setup.unload()
            conditioning = prepare_efficiency_no_load_input(engine, config, point, setup)
            check_running(engine)
            engine._emit('status', '[0%%负载] %s，释放POWER-Z的CC下拉' % point.context)
            try:
                setup._enter_protocol(True)
                released = _run_test_command(engine, engine.pd.release_cc_for_no_load)
                if (not isinstance(released, tuple) or len(released) < 3
                        or not isinstance(released[2], dict) or released[2].get('status') != 'verified'):
                    raise RuntimeError('KM003C未返回CC释放核验证据')
                before = require_cc_off_observation(read_km_observation(engine))
                during = []
                def monitor(elapsed):
                    sample = read_km_observation(engine)
                    sample['elapsed_s'] = round(elapsed, 3)
                    during.append(sample)
                    require_cc_off_observation(sample)
                engine._emit('status', '[0%%负载] VBUS已关闭，输入功耗积分%ds' % seconds)
                result = acquire_input_power(engine, seconds, monitor=monitor, minimum_seconds=1)
                after = require_cc_off_observation(read_km_observation(engine))
                result.update(measurement_kind='no_load', load_percent=0,
                              no_load=True, no_load_mode='km003c_cc_off',
                              target_voltage=0, target_current=0,
                              no_load_preconditioning=conditioning,
                              no_load_connection={'state': 'cc_released_verified', 'source': 'km003c_usb_adc',
                                  'release': deepcopy(released[2]), 'before': before, 'after': after,
                                  'during': during, 'monitor_interval_s': 5,
                                  'confirmed_at': datetime.now(timezone.utc).isoformat(timespec='seconds')},
                              km003c_observation={'before': before, 'after': after},
                              quality_reason='0%负载：POWER-Z释放CC，积分前后及期间核验VBUS关闭；仅测AC输入功耗，效率不适用')
                return result
            except (_TestStopped, AcquisitionCleanupError):
                raise
            except Exception as error:
                check_running(engine)
                return {'error': ['0%%负载待机功耗采集失败: %s' % error]}
        finally:
            # Releasing CC invalidates the whole output contract. Any subsequent
            # loaded point must establish AC and negotiate its voltage afresh.
            setup.last_ac = setup.last_voltage = None
