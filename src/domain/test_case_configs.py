"""Pure, complete configurations for six reusable FreeCombo test cases.

One parser serves embedded cases and their legacy single-test HTTP adapters.
Compilation is static: no templates, engine imports, I/O or devices.
"""
import copy
import math
from decimal import Decimal

from .test_parameter_values import number, flag, ac_groups, protocol, voltage_list
from .test_types import normalize_test_type, BY_ID

CASE_TYPES = ('short', 'vds_primary', 'vds_secondary', 'zvs', 'cs', 'cpscan')
_MAX_POINTS = 10000


def _finite_tree(value, depth=0, budget=None):
    """Reject non-JSON, private execution fields and unresolved case templates."""
    if budget is None:
        budget = [20000]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError('配置节点不能超过20000项')
    if depth > 12:
        raise ValueError('配置嵌套不能超过12层')
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str) or not key or key.startswith('_'):
                raise ValueError('配置字段名无效，不允许私有字段')
            _finite_tree(child, depth + 1, budget)
    elif isinstance(value, (list, tuple)):
        if len(value) > _MAX_POINTS:
            raise ValueError('配置数组不能超过10000项')
        for child in value:
            _finite_tree(child, depth + 1, budget)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError('配置不能包含NaN/Infinity')
    elif isinstance(value, str):
        if len(value) > 10000:
            raise ValueError('配置文本不能超过10000字符')
        if '{{' in value:
            raise ValueError('测试用例参数必须是静态值，不支持{{变量}}模板')
    elif value is not None and not isinstance(value, (bool, int)):
        raise ValueError('配置只能包含JSON类型')


def _choice(value, label, options):
    if not isinstance(value, str) or value.upper() not in options:
        raise ValueError('%s只能为%s' % (label, '/'.join(options)))
    return value.upper()


def _text(value, label, empty=False):
    if not isinstance(value, str) or len(value) > 100 or (not empty and not value.strip()):
        raise ValueError('%s需为%s~100字符' % (label, 0 if empty else 1))
    return value


def _load_points(raw, rated):
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 100:
        raise ValueError('未选择测试负载点（需为1~100项数组）')
    points = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError('负载点需为[标签,电流]')
        label, current = item
        label = _text(label, '负载点标签')
        if isinstance(current, str):
            current = {'rated': rated, 'full': rated, '满载': rated,
                       'empty': 0, 'no-load': 0, '空载': 0}.get(current.lower(), current)
        points.append((label, number(current, '负载电流', 0, 30)))
    return points


def _scope_value(scope, data, key, flats, default):
    if key in scope:
        return scope[key]
    for flat in flats:
        if flat in data:
            return data[flat]
    return default


def _scope(kind, data):
    raw = data.get('scope', {})
    if not isinstance(raw, dict):
        raise ValueError('示波器配置必须为对象')
    scope = copy.deepcopy(raw)
    raw_map = scope.get('ch_map', {})
    if not isinstance(raw_map, dict):
        raise ValueError('示波器通道映射必须为对象')
    channels = {key: number(value, '%s通道' % key, 1, 4, integer=True)
                for key, value in raw_map.items()}
    defaults = ({'vout': data.get('scope_ch1', 1), 'vds': data.get('scope_ch2', 2)} if kind == 'short'
                else {'pvds': 1, 'svds': 2, 'svgs': 3} if kind == 'zvs'
                else {'cs': channels.get('vds', data.get('scope_channel', 1))} if kind == 'cs'
                else {'vds': data.get('scope_channel', 4)})
    for key, default in defaults.items():
        channels[key] = number(channels.get(key, default), '%s通道' % key, 1, 4, integer=True)
    if len(set(channels[key] for key in defaults)) != len(defaults):
        raise ValueError('被测物理量必须使用不同示波器通道')
    scope['ch_map'] = channels

    if kind == 'short':
        numeric_defaults = (
            ('vout_scale', ('scope_ch1_scale',), 8, 1e-9, 10000, False),
            ('vds_scale', ('scope_ch2_scale',), 8, 1e-9, 10000, False),
            ('timebase', ('short_scope_timebase', 'scope_timebase'), .4, 1e-9, 1000, False),
            ('trigger_source', ('short_scope_trigger_source', 'scope_trigger_source'), channels['vout'], 1, 4, True),
            ('trigger_level', ('short_scope_trigger_level', 'scope_trigger_level'), 0, -10000, 10000, False),
        )
        choice_defaults = (
            ('vout_coupling', ('scope_ch1_coupling',), 'DC', ('DC', 'AC', 'GND')),
            ('vds_coupling', ('scope_ch2_coupling',), 'DC', ('DC', 'AC', 'GND')),
            ('vout_bandwidth', ('scope_ch1_bandwidth',), '20M', ('20M', 'FULL')),
            ('vds_bandwidth', ('scope_ch2_bandwidth',), '20M', ('20M', 'FULL')),
            ('trigger_edge', ('short_scope_trigger_edge', 'scope_trigger_edge'), 'FALL', ('RISE', 'FALL')),
        )
    else:
        scale = 200 if kind == 'vds_primary' else 20 if kind == 'vds_secondary' else .2 if kind == 'cs' else 1
        numeric_defaults = (('timebase', ('scope_timebase',), .01, 1e-9, 1000, False),)
        if kind != 'zvs':
            numeric_defaults = (('scale', ('scope_scale',), scale, 1e-9, 10000, False),) + numeric_defaults
        choice_defaults = (
            ('coupling', ('scope_coupling',), 'DC', ('DC', 'AC', 'GND')),
            ('bandwidth', ('scope_bandwidth',), '20M' if kind == 'cs' else 'FULL', ('20M', 'FULL')),
            ('trigger', ('scope_trigger',), 'AUTO', ('AUTO', 'NORM', 'SINGLE', 'STOP')),
        )
        if kind.startswith('vds_'):
            numeric_defaults += (('attn', ('scope_attn',), 500 if kind == 'vds_primary' else 10, 1, 10000, False),)
    for key, flats, default, low, high, integer in numeric_defaults:
        scope[key] = number(_scope_value(scope, data, key, flats, default), key, low, high, integer=integer)
    for key, flats, default, choices in choice_defaults:
        scope[key] = _choice(_scope_value(scope, data, key, flats, default), key, choices)

    # Preserve the rest of the scope document; validate all recognized fields,
    # including settings the chosen native case does not currently consume.
    for key, low, high, integer in (
        ('scale', 1e-9, 10000, False), ('attn', 1, 10000, False),
        ('offset', -10000, 10000, False), ('trigger_source', 1, 4, True),
        ('trigger_level', -10000, 10000, False),
        ('vout_scale', 1e-9, 10000, False), ('vds_scale', 1e-9, 10000, False),
        ('vout_attn', 1, 10000, False), ('vds_attn', 1, 10000, False),
    ):
        if key in scope or 'scope_' + key in data:
            scope[key] = number(_scope_value(scope, data, key, ('scope_' + key,), None), key, low, high, integer=integer)
    for key, choices in (
        ('coupling', ('DC', 'AC', 'GND')), ('bandwidth', ('20M', 'FULL')),
        ('trigger', ('AUTO', 'NORM', 'SINGLE', 'STOP')), ('trigger_edge', ('RISE', 'FALL')),
        ('vout_coupling', ('DC', 'AC', 'GND')), ('vds_coupling', ('DC', 'AC', 'GND')),
        ('vout_bandwidth', ('20M', 'FULL')), ('vds_bandwidth', ('20M', 'FULL')),
    ):
        if key in scope or 'scope_' + key in data:
            scope[key] = _choice(_scope_value(scope, data, key, ('scope_' + key,), None), key, choices)
    if kind == 'zvs':
        # Each physical quantity has a different voltage range. No default
        # common scale may overwrite autoset's three independent ranges.
        # Explicit legacy common scales are normalized once into overrides;
        # explicit null/empty per-channel values request autoset preservation.
        common = scope.pop('scale', None)
        for physical in ('pvds', 'svds', 'svgs'):
            key = physical + '_scale'
            value = _scope_value(scope, data, key, ('scope_' + key,), common)
            scope[key] = None if value is None or value == '' else number(value, physical + '档位', 1e-9, 10000)
    if 'channels' in scope:
        raw_channels = scope['channels']
        if not isinstance(raw_channels, (list, tuple)) or not 1 <= len(raw_channels) <= 4:
            raise ValueError('示波器channels需为1~4项数组')
        scope['channels'] = [number(channel, '示波器通道', 1, 4, integer=True) for channel in raw_channels]
        if len(set(scope['channels'])) != len(scope['channels']):
            raise ValueError('示波器channels不能重复')
        if kind == 'zvs' and not set(channels[key] for key in defaults).issubset(scope['channels']):
            raise ValueError('ZVS channels必须包含所有被测物理量通道')
    elif kind == 'zvs':
        scope['channels'] = [channels[key] for key in ('pvds', 'svds', 'svgs')]
    if kind == 'cs':
        scope.update(trigger_source=channels['cs'], trigger_level=0)
    return scope


def _waveform_ac_groups(raw):
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 100:
        raise ValueError('AC工况需为1~100项数组')
    groups = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError('AC工况需为[电压,频率,备注]')
        groups.append((number(item[0], 'AC电压', 0, 300), number(item[1], 'AC频率', 45, 65),
                       _text(item[2], 'AC工况备注', empty=True)))
    return groups


def parse_test_case_config(kind, data):
    kind = normalize_test_type(kind)
    if kind not in CASE_TYPES:
        raise ValueError('自由组合测试用例不支持%s' % kind)
    if not isinstance(data, dict):
        raise ValueError('测试用例config必须为对象')
    _finite_tree(data)
    if kind == 'cpscan':
        groups = ac_groups(data.get('vf_groups', []))
        maximum = number(data.get('max_current', 5), '扫描最大电流', 0, 30)
        step = number(data.get('step_current', .1), '扫描步进电流', .0001, 30)
        decimal_step = Decimal(str(step))
        if decimal_step * 10000 != (decimal_step * 10000).to_integral_value():
            raise ValueError('扫描步进电流最多支持4位小数')
        total = len(groups) * (int(Decimal(str(maximum)) // decimal_step) + 1)
        if total > _MAX_POINTS:
            raise ValueError('扫描测试点不能超过10000')
        return {'vf_groups': groups, 'max_current': maximum, 'step_current': step,
                'step_wait': number(data.get('step_wait', 3), '每点等待时间', .1, 3600),
                'dropout_threshold': number(data.get('dropout_threshold', 1), '掉电阈值', 0, 1000),
                'total': total}
    use_pd = flag(data, 'use_pd', False)
    proto = protocol(data, use_pd)
    # Native waveform cases only negotiate PD. Reject settings which would
    # otherwise describe one protocol and silently execute another.
    if data.get('fast_charge_protocol', 'pd') != 'pd':
        raise ValueError('本测试用例只支持pd快充协议')
    rated = number(data.get('rated_current', 3.8), '额定电流', .0001, 30)
    voltages = voltage_list(data.get('pd_v_list', [20]), use_pd, proto)
    if kind == 'cs':
        if 'rated_current' not in data and 'load_points' in data:
            legacy_points = _load_points(data['load_points'], rated)
            full_currents = {current for label, current in legacy_points
                             if label.strip().lower() in ('满载', '额定满载', 'full', 'rated') and current > 0}
            if len(full_currents) != 1:
                raise ValueError('CS波形只测满载，请填写额定电流')
            rated = number(full_currents.pop(), '额定电流', .0001, 30)
        points = [('满载', rated)]
    else:
        points = _load_points(data.get('load_points', []), rated)
    result = {'use_pd': use_pd, 'fast_charge_protocol': proto,
              'rated_current': rated, 'pd_v_list': voltages,
              'load_points': points, 'screenshot': flag(data, 'screenshot', True),
              'scope': _scope(kind, data)}
    if kind in ('zvs', 'cs'):
        default = [(115, 60, 'ZVS禁用'), (230, 50, 'ZVS启用')] if kind == 'zvs' else [(90, 60, ''), (264, 50, '')]
        groups = _waveform_ac_groups(data.get('ac_groups', default))
        result['ac_groups'] = groups
        result['total'] = len(groups) * len(voltages) * len(points)
    else:
        result['ac_v'] = number(data.get('ac_v', 264), 'AC电压', 0, 300)
        result['ac_f'] = number(data.get('ac_f', 50), 'AC频率', 45, 65)
        result['total'] = len(voltages) * len(points)
    result['scope_channel'] = result['scope']['ch_map'].get('cs', result['scope']['ch_map'].get('vds', 1))
    if result['total'] > _MAX_POINTS:
        raise ValueError('测试点不能超过10000')
    return result


def compile_test_case(step):
    if not isinstance(step, dict) or step.get('type') != 'test_case':
        raise ValueError('测试用例步骤格式无效')
    _finite_tree(step)
    kind = normalize_test_type(step.get('case_type'))
    if kind not in CASE_TYPES:
        raise ValueError('自由组合测试用例不支持%s' % kind)
    label = _text(step.get('label', BY_ID[kind].label), '测试用例标签')
    if step.get('on_failure', 'abort') != 'abort':
        raise ValueError('测试用例失败策略只能为abort')
    return {'type': 'test_case', 'case_type': kind, 'label': label,
            'on_failure': 'abort', 'config': parse_test_case_config(kind, step.get('config', {}))}


def collect_test_case_types(steps):
    """Validate case trees before admission and return canonical reset slots.

    Budget measurement points after loop/sweep expansion, before existing
    records can be cleared. Other steps use the regular FreeCombo validator.
    """
    result = set()

    def visit(children, depth):
        if depth > 5:
            raise ValueError('自由组合步骤嵌套不能超过5层')
        if not isinstance(children, (list, tuple)) or len(children) > _MAX_POINTS:
            raise ValueError('自由组合steps必须为不超过10000项的数组')
        points = 0
        for step in children:
            if not isinstance(step, dict):
                raise ValueError('自由组合步骤必须为对象')
            kind = step.get('type', 'action')
            if not isinstance(kind, str):
                raise ValueError('自由组合步骤缺少type')
            if kind in ('loop', 'sweep'):
                if kind == 'loop':
                    repeats = number(step.get('count', 1), '循环次数', 1, 1000, integer=True)
                else:
                    raw_values = step.get('values')
                    if not isinstance(raw_values, (list, tuple)) or not 1 <= len(raw_values) <= 1000:
                        raise ValueError('扫描values需为1~1000项数组')
                    repeats = len(raw_values)
                points += repeats * visit(step.get('steps'), depth + 1)
            elif kind == 'test_case':
                compiled = compile_test_case(step)
                result.add(compiled['case_type'])
                points += compiled['config']['total']
            if points > _MAX_POINTS:
                raise ValueError('展开后的测试用例测量点不能超过10000')
        return points

    visit(steps, 0)
    return tuple(kind for kind in CASE_TYPES if kind in result)


def test_case_catalog():
    result = []
    for kind in CASE_TYPES:
        config = ({'vf_groups': [[1, 90, 60], [2, 264, 50]]} if kind == 'cpscan'
                  else {'rated_current': 3.8} if kind == 'cs'
                  else {'load_points': [['空载', 0], ['满载', 'rated']]})
        result.append({'case_type': kind, 'label': BY_ID[kind].label,
                       'default_config': parse_test_case_config(kind, config),
                       'on_failure': 'abort', 'record_type': kind})
    return result
