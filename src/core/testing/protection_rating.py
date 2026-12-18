"""Resolve protection-test ratings from freshly advertised capabilities."""
import copy
import math

from .failures import report_failure
from .single_io import command, measure, owned_measurements, check_running, wait


def _positive(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def _choose(rows, total_power, protocol):
    if not isinstance(rows, (list, tuple)) or not rows:
        raise RuntimeError('设备未公布有效能力列表')
    if total_power not in (None, 0) and not _positive(total_power):
        raise RuntimeError('设备公布总功率无效')
    candidates = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if protocol == 'pd':
            if row.get('type') not in ('Fixed', 'EPR'):
                continue
            voltage, low, current = row.get('vmax'), row.get('vmin'), row.get('imax')
        else:
            voltage = row.get('voltage_max', row.get('voltage'))
            low = row.get('voltage_min', row.get('voltage'))
            current = row.get('current')
        pos = row.get('pos')
        if not all(_positive(x) for x in (voltage, low, current, pos)) or low > voltage or int(pos) != pos:
            continue
        if protocol == 'pd' and low != voltage:
            continue
        if voltage > (48 if protocol == 'pd' else 20) or current > 30 or pos > 255:
            continue
        current = min(current, total_power / voltage) if total_power else current
        if current <= 0:
            continue
        candidates.append((voltage * current, voltage, current, copy.deepcopy(row)))
    if not candidates:
        raise RuntimeError('设备未公布可用固定输出能力')
    return max(candidates, key=lambda item: (item[0], item[1]))


def resolve_protection_rating(engine, cfg):
    config = copy.deepcopy(cfg)
    if config.get('auto_voltage', False):
        return _adapter_voltage(engine, config)
    if not config.get('auto_rated', False):
        return config
    protocol = str(config.get('protocol', config.get('fast_charge_protocol', ''))).lower()
    if protocol not in ('pd', 'ufcs'):
        raise ValueError('自动额定档仅支持 PD 或 UFCS')
    if protocol == 'pd' and not callable(getattr(engine.pd, 'read_pd_capabilities', None)):
        raise RuntimeError('PD设备缺少公开的新鲜能力读取接口')
    with owned_measurements(engine):
        engine._emit('status', '正在读取%s公布的额定输出能力' % protocol.upper())
        primary = None
        cleanup_errors = []
        try:
            command(engine, engine.load.set_output, False, energize=False)
            command(engine, engine.load.set_short, False, energize=False)
            command(engine, engine.load.set_current, 0, energize=False)
            command(engine, engine.load.set_mode, 'CC')
            command(engine, engine.ac.set_output, False, energize=False)
            ok, info = engine._ensure_pd_connected()
            check_running(engine)
            if not ok:
                raise RuntimeError('协议设备连接失败: %s' % info)
            command(engine, engine.ac.set_vf, 110, 50)
            command(engine, engine.ac.set_output, True)
            ok, actual, detail = engine._ac_voltage_gate(110, 50, tag='[自动额定] ')
            if not ok or not _positive(actual):
                raise RuntimeError('AC输入回读失败: %s' % detail)
            if protocol == 'pd':
                command(engine, engine.pd.set_protocol, protocol)
            command(engine, engine.pd.prepare_cc_for_startup, protocol)
            wait(engine, 2)
            if protocol == 'ufcs':
                command(engine, engine.pd.set_protocol, protocol)
            if protocol == 'ufcs':
                rows, error, total = measure(engine, engine.pd.get_ufcs_pdo)
            else:
                rows, error, total = measure(engine, engine.pd.read_pd_capabilities)
            if error:
                raise RuntimeError('读取设备能力失败: %s' % error)
            power, voltage, current, row = _choose(rows, total, protocol)
            config.update(rated_voltage=voltage, rated_current=current, rated_power_w=power,
                          capacitance_uf=power, pd_v_list=[voltage],
                          rating_source='device_capabilities',
                          rating_capability=copy.deepcopy(row),
                          selected_capability_provenance={'protocol': protocol, 'row': row,
                              'total_power_w': total, 'ac_measured_v': actual})
            engine._emit('status', '已识别额定输出 %g V / %g A（%g W）' % (voltage, current, power))
        except BaseException as exc:
            primary = exc
        finally:
            for method, args, label in ((engine.load.set_output, (False,), '负载关闭'),
                                         (engine.load.set_current, (0,), '负载归零'),
                                         (engine.ac.set_vf, (0, 50), 'AC归零'),
                                         (engine.ac.set_output, (False,), 'AC关闭')):
                try:
                    command(engine, method, *args, energize=False)
                except Exception as exc:
                    cleanup_errors.append('%s: %s' % (label, exc))
                    try:
                        report_failure(engine, '额定识别收尾失败', cleanup_errors[-1], phase='cleanup')
                    except Exception:
                        pass  # Remaining cleanup actions must still be attempted.
        if primary is not None:
            raise primary
        if cleanup_errors:
            raise RuntimeError('额定识别收尾失败: ' + '; '.join(cleanup_errors))
    return config


def _adapter_voltage(engine, config):
    if config.get('protocol') != 'adapter' or not _positive(config.get('rated_current')):
        raise ValueError('适配器自动测压需要有效额定电流')
    with owned_measurements(engine):
        primary = None
        cleanup_errors = []
        try:
            engine._emit('status', '正在自动读取适配器空载输出电压')
            command(engine, engine.load.set_output, False, energize=False)
            command(engine, engine.load.set_short, False, energize=False)
            command(engine, engine.load.set_current, 0, energize=False)
            command(engine, engine.load.set_mode, 'CC')
            command(engine, engine.ac.set_output, False, energize=False)
            command(engine, engine.ac.set_vf, 110, 50)
            command(engine, engine.ac.set_output, True)
            ok, actual, detail = engine._ac_voltage_gate(110, 50, tag='[自动测压] ')
            if not ok or not _positive(actual):
                raise RuntimeError('自动测压AC回读失败: %s' % detail)
            wait(engine, 2)
            values = []
            for _ in range(2):
                reading = measure(engine, engine.load.read_vi)
                voltage = reading[0] if isinstance(reading, (list, tuple)) and reading else None
                if not _positive(voltage) or not .5 < voltage <= 500:
                    raise RuntimeError('未检测到有效的适配器空载输出电压')
                values.append(voltage)
                wait(engine, .2)
            if abs(values[0] - values[1]) > max(.3, values[0] * .02):
                raise RuntimeError('适配器空载输出电压未稳定')
            voltage = sum(values) / len(values)
            power = voltage * config['rated_current']
            config.update(rated_voltage=voltage, rated_power_w=power, capacitance_uf=power,
                          pd_v_list=[None], rating_source='output_measurement',
                          rating_capability={'voltage_samples_v': values, 'ac_measured_v': actual})
            engine._emit('status', '已读取适配器输出 %.3f V' % voltage)
        except BaseException as exc:
            primary = exc
        finally:
            for method, args, label in ((engine.load.set_output, (False,), '负载关闭'),
                                       (engine.load.set_current, (0,), '负载归零'),
                                       (engine.ac.set_vf, (0, 50), 'AC归零'),
                                       (engine.ac.set_output, (False,), 'AC关闭')):
                try:
                    command(engine, method, *args, energize=False)
                except Exception as exc:
                    cleanup_errors.append('%s: %s' % (label, exc))
                    try:
                        report_failure(engine, '自动测压收尾失败', cleanup_errors[-1], phase='cleanup')
                    except Exception:
                        pass
        if primary is not None:
            raise primary
        if cleanup_errors:
            raise RuntimeError('自动测压收尾失败: ' + '; '.join(cleanup_errors))
    return config
