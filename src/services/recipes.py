"""Recipe schema validation without Flask, workers or instrument I/O."""
from src.utils.validator import validate_load_current as _vload, validate_ac_voltage as _vac_v
import math
import copy
import json
from src.domain.test_case_configs import compile_test_case, collect_test_case_types
from src.domain.test_case_configs import CASE_TYPES, parse_test_case_config
from src.domain.single_test_parameters import (
    parse_ripple_parameters, parse_dynamic_parameters, parse_ocp_parameters,
    parse_aging_parameters,
)
from src.domain.test_parameter_values import flag, protocol, voltage_list, number
from src.domain.test_types import normalize_test_type

_FC_INSTRUMENTS = {
    'ac': {'set_vf', 'output_on', 'output_off', 'measure'},
    'load': {'set_current', 'set_mode', 'set_voltage', 'set_resistance', 'set_power',
             'set_slew', 'short_on', 'short_off', 'output_on', 'output_off',
             'dynamic', 'stop_dynamic', 'measure'},
    'dmm': {'measure'},
    'pwr': {'measure', 'read_item', 'integration_on', 'integration_off'},
    'pd': {'set_voltage', 'set_protocol', 'set_voltage_qc', 'set_voltage_qc3', 'qc3_inc', 'qc3_dec',
           'set_voltage_ufcs', 'set_voltage_fcp', 'set_voltage_scp', 'set_voltage_afc',
           'detect', 'read_status'},
    'scope': {'auto_scale', 'auto_scale_fast', 'measure', 'measure_multi', 'screenshot', 'setup_channel',
              'set_timebase', 'setup_trigger', 'force_trigger', 'autoset',
              'arm_wait', 'arm_only', 'wait_trigger', 'check_clipping',
              'freeze_capture', 'setup_measurements', 'setup_max_display', 'add_measurement',
              'set_trigger_mode', 'set_persistence', 'set_attenuation', 'dyn_vertical'},
    'temp': {'read'},
}


_FC_TEST_TYPES = ('efficiency', 'ripple', 'dynamic', 'ocp', 'cpscan',
                  'short', 'primary_vds', 'secondary_vds', 'zvs', 'cs', 'aging', 'waveform')


def normalize_recipe_header(config):
    """Copy a bounded JSON header; never silently discard malformed map rows."""
    if not isinstance(config, dict):
        raise ValueError('配方config必须为对象')
    def validate(value, depth=0):
        if depth > 12:
            raise ValueError('配方config嵌套不能超过12层')
        if isinstance(value, dict):
            for key, child in value.items():
                if isinstance(key, str) and key.startswith('_'):
                    raise ValueError('配方config不能包含私有字段')
                validate(child, depth + 1)
        elif isinstance(value, (list, tuple)):
            for child in value:
                validate(child, depth + 1)
    validate(config)
    try:
        encoded = json.dumps(config, ensure_ascii=False, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError('配方config必须为有限JSON数据') from error
    if len(encoded.encode('utf-8')) > 262144:
        raise ValueError('配方config不能超过256KiB')
    cfg = copy.deepcopy(config)
    for name in ('test_currents', 'pd_currents'):
        if name not in cfg:
            continue
        raw = cfg[name]
        if not isinstance(raw, dict):
            raise ValueError('%s必须为对象' % name)
        mapped = {}
        for key, value in raw.items():
            canonical = None if key is None or key in ('null', 'None', '') else number(key, '%s电压键' % name, 3, 48)
            if canonical in mapped:
                raise ValueError('%s含重复电压键' % name)
            mapped[canonical] = value
        cfg[name] = mapped
    return cfg


def recipe_validation_seed(test_type, config):
    """Defaults are only a validation context for explicitly edited recipes."""
    kind = normalize_test_type(test_type)
    use_pd = flag(config, 'use_pd', kind == 'ocp' and config.get('test_mode') == 'pd')
    proto = protocol(config, use_pd)
    voltages = voltage_list(config.get('pd_v_list', [5]), use_pd, proto)
    if kind in CASE_TYPES:
        seed = {'vf_groups': [[1, 230, 50]], 'rated_current': 3,
                'load_points': [['验证占位', 0.3]], 'pd_v_list': voltages}
        native_fields = {'use_pd', 'fast_charge_protocol', 'rated_current', 'load_points',
                         'pd_v_list', 'ac_v', 'ac_f', 'ac_groups', 'vf_groups', 'scope',
                         'screenshot', 'max_current', 'step_current', 'step_wait', 'dropout_threshold'}
        seed.update({key: value for key, value in config.items()
                     if key in native_fields or key.startswith('scope_') or key.startswith('short_scope_')})
        return seed
    seed = {'vf_groups': [[1, 230, 50]], 'currents': [0.3],
            'test_currents': {v: [0.3, 1] if kind == 'dynamic' else [0.3] for v in voltages},
            'pd_currents': {v: [0.3] for v in voltages},
            'pd_v_list': voltages, 'rated_current': 3,
            'rated_map': {v: 3 for v in voltages if v is not None},
            'load_points': [['验证占位', 0.3]]}
    seed.update(config)
    return seed


def normalize_native_recipe_config(test_type, config, *, custom=False):
    """Official recipes use exactly the standalone native parameter contract.

    Custom language programs may omit native matrices, but supplied native
    settings must still be valid. Their arbitrary template variables survive.
    Efficiency's existing pure HTTP parser is applied by its HTTP adapter.
    """
    kind = normalize_test_type(test_type)
    cfg = normalize_recipe_header(config)
    parsers = {'ripple': parse_ripple_parameters, 'dynamic': parse_dynamic_parameters,
               'ocp': parse_ocp_parameters, 'aging': parse_aging_parameters}
    raw = recipe_validation_seed(kind, cfg) if custom else cfg
    if kind in parsers:
        parsed = parsers[kind](raw)
    elif kind in CASE_TYPES:
        parsed = parse_test_case_config(kind, raw)
    elif custom:
        return cfg
    else:
        raise ValueError('未知原生配方测试类型: %s' % test_type)
    if not custom:
        return parsed
    result = copy.deepcopy(cfg)
    result.update({key: value for key, value in parsed.items() if key in cfg})
    if kind == 'ocp' and 'test_mode' in cfg:
        result['use_pd'] = parsed['use_pd']
    if kind in CASE_TYPES and any(key == 'scope' or key.startswith('scope_') or key.startswith('short_scope_') for key in cfg):
        result['scope'] = parsed['scope']
    return result


def validate_custom_recipe_steps(steps):
    """Embedded native cases belong to FreeCombo's multi-record transaction."""
    try:
        cases = collect_test_case_types(steps)
    except ValueError as error:
        return False, str(error), 0
    if cases:
        return False, 'test_case原生测试用例只能在自由组合中运行，请使用/api/run/freecombo', 0
    return _fc_validate_steps(steps)


def _ftol(x, default=0.0):
    try:
        value = float(x)
        return value if math.isfinite(value) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _integer(value):
    number = _ftol(value, -1.0)
    if isinstance(value, bool) or number != int(number):
        raise ValueError('Expected an integer')
    return int(number)


def _is_tpl(v):
    """模板字符串判断: 含 {{...}} 的值在运行时由 test_engine._fc_resolve 解析,
    静态边界检查跳过 (模板在配方生成侧保证安全)。"""
    return isinstance(v, str) and '{{' in v


def _fc_validate_steps(steps, depth=0, path=''):
    """递归校验步骤序列 schema + 关键安全边界。返回 (ok, err, leaf_count)。

    修复166续28: path 记录出错步骤在步骤树中的位置 (1-based, 形如 '[0][2]'),
    错误信息统一加 '步骤[...]' 前缀, AI/前端可直接定位到嵌套层内的具体步骤;
    顶层错误语义与既有文案不变。"""
    def _at(i, msg):
        return '步骤%s[%d] %s' % (path, i + 1, msg)
    if depth > 5:
        return False, '循环嵌套过深(>5层)', 0
    if not isinstance(steps, list):
        return False, '步骤必须为数组', 0
    if depth == 0:
        try:
            collect_test_case_types(steps)
        except ValueError as error:
            return False, str(error), 0
    total = 0
    _sub_path = '%s[%d]'
    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            return False, _at(idx, '格式错误'), 0
        stype = step.get('type', 'action')
        if stype == 'test_case':
            try:
                compile_test_case(step)
            except ValueError as error:
                return False, _at(idx, str(error)), 0
            total += 1
        elif stype == 'loop':
            try:
                cnt = _integer(step.get('count', 1))
            except (TypeError, ValueError):
                return False, _at(idx, '循环步骤 count 非法'), 0
            if cnt < 1 or cnt > 1000:
                return False, _at(idx, '循环次数需在 1~1000'), 0
            ok, err, sub = _fc_validate_steps(step.get('steps', []), depth + 1, path=_sub_path % (path, idx + 1))
            if not ok:
                return False, err, 0
            total += cnt * sub
        elif stype == 'sweep':
            var = step.get('var')
            vars_ = step.get('vars')
            if var is not None and vars_ is not None:
                return False, _at(idx, '扫描 var 与 vars 只能二选一'), 0
            values = step.get('values')
            if not isinstance(values, list) or not (1 <= len(values) <= 1000):
                return False, _at(idx, '扫描 values 需为 1~1000 个值'), 0
            if vars_ is not None:
                # 多变量形式: vars 1~8 个非空字符串无重复; values 每行与 vars 等长,
                # 元素为数字/数字字符串/空串(空串执行时绑定 None)
                if not isinstance(vars_, list) or not (1 <= len(vars_) <= 8):
                    return False, _at(idx, '扫描 vars 需为 1~8 个变量'), 0
                for _v in vars_:
                    if not isinstance(_v, str) or not _v.strip():
                        return False, _at(idx, '扫描变量名必须为非空字符串'), 0
                if len(set(vars_)) != len(vars_):
                    return False, _at(idx, '扫描变量名不能重复'), 0
                _ncol = len(vars_)
                for _row in values:
                    if not isinstance(_row, list) or len(_row) != _ncol:
                        return False, _at(idx, '扫描 values 每行需与 vars 等长'), 0
                    for _cell in _row:
                        if isinstance(_cell, str) and _cell == '':
                            continue  # 空串 → 执行时绑定 None (适配器模式无 PD 档位的点)
                        if isinstance(_cell, str) and '{{' in _cell:
                            continue  # {{变量}} 模板 → 运行时解析 (同单变量规则)
                        try:
                            float(_cell)
                        except (TypeError, ValueError):
                            return False, _at(idx, '扫描值必须为数字、空串或 {{变量}} 模板'), 0
            else:
                if not isinstance(var, str) or not var.strip():
                    return False, _at(idx, '扫描变量 var 必须为非空字符串'), 0
                for _v in values:
                    if isinstance(_v, str) and '{{' in _v:
                        continue  # {{变量}} 模板 → 运行时由 _fc_resolve 解析 (变量须先经 compute/sweep 定义)
                    try:
                        float(_v)
                    except (TypeError, ValueError):
                        return False, _at(idx, '扫描值必须可转数字或为 {{变量}} 模板'), 0
            # break_when (单/多变量均支持): 子步骤执行完后当前值命中即终止整个扫描
            bw = step.get('break_when')
            if bw is not None:
                if not isinstance(bw, dict):
                    return False, _at(idx, 'break_when 必须为对象'), 0
                _bv = bw.get('var')
                if not isinstance(_bv, str) or not _bv.strip():
                    return False, _at(idx, 'break_when 变量必须为非空字符串'), 0
                _bval = bw.get('value')
                if not isinstance(_bval, bool) and not isinstance(_bval, (int, float)):
                    return False, _at(idx, 'break_when 值必须为数字或布尔'), 0
            ok, err, sub = _fc_validate_steps(step.get('steps', []), depth + 1, path=_sub_path % (path, idx + 1))
            if not ok:
                return False, err, 0
            total += len(values) * sub
        elif stype == 'sampler':
            # 定时采样单元 (老化测试用): 每 interval_s 一拍采样温度/负载并追加记录
            if step.get('test_type') not in _FC_TEST_TYPES:
                return False, _at(idx, '采样类型非法'), 0
            _iv = _ftol(step.get('interval_s', 1.0), -1)
            if _iv <= 0 or _iv > 3600:
                return False, _at(idx, '采样间隔需在 (0,3600]s'), 0
            _du = _ftol(step.get('duration_s', 60.0), -1)
            if _du <= 0 or _du > 86400:
                return False, _at(idx, '采样时长需在 (0,86400]s'), 0
            if not isinstance(step.get('fields'), dict):
                return False, _at(idx, '采样 fields 必须为对象'), 0
            if _du / _iv > 86400:
                return False, _at(idx, '采样总次数需 <=86400'), 0
            total += 1
        elif stype == 'delay':
            secs = _ftol(step.get('seconds', 1), -1)
            if secs < 0 or secs > 3600:
                return False, _at(idx, '延时需在 0~3600s'), 0
            total += 1
        elif stype == 'wait_until':
            if step.get('op') not in ('>=', '<=', '~=', '=='):
                return False, _at(idx, '等待条件 op 非法'), 0
            total += 1
        elif stype == 'wait_stable':
            if not _is_tpl(step.get('window', 5)):
                try:
                    _win = int(step.get('window', 5))
                except (TypeError, ValueError):
                    return False, _at(idx, '稳定窗口必须为整数'), 0
                if _win < 2 or _win > 200:
                    return False, _at(idx, '稳定窗口需在 2~200'), 0
            if not _is_tpl(step.get('tol', 0.005)) and _ftol(step.get('tol', 0.005), -1) <= 0:
                return False, _at(idx, '稳定容差必须 >0'), 0
            if not _is_tpl(step.get('timeout', 60)):
                _to = _ftol(step.get('timeout', 60), -1)
                if _to < 0 or _to > 3600:
                    return False, _at(idx, '稳定超时需在 0~3600s'), 0
            total += 1
        elif stype == 'judge':
            if step.get('op') not in ('>=', '<=', '~=', '=='):
                return False, _at(idx, '判定 op 非法'), 0
            total += 1
        elif stype == 'recover_wait':
            if step.get('op') not in ('>=', '<=', '~=', '=='):
                return False, _at(idx, '等待条件 op 非法'), 0
            total += 1
        elif stype == 'compute':
            var = step.get('var')
            if not isinstance(var, str) or not var.strip():
                return False, _at(idx, '计算变量 var 必须为非空字符串'), 0
            expr = step.get('expr')
            if not isinstance(expr, str) or not expr.strip():
                return False, _at(idx, '计算表达式必须为非空字符串'), 0
            if len(expr) > 200:
                return False, _at(idx, '计算表达式长度需 <=200'), 0
            total += 1
        elif stype == 'record':
            if step.get('test_type') not in _FC_TEST_TYPES:
                return False, _at(idx, '记录类型非法'), 0
            if not isinstance(step.get('fields'), dict):
                return False, _at(idx, '记录 fields 必须为对象'), 0
            total += 1
        elif stype == 'action':
            inst = step.get('instrument')
            action = step.get('action')
            if inst not in _FC_INSTRUMENTS or action not in _FC_INSTRUMENTS.get(inst, set()):
                return False, _at(idx, '未知动作: %s.%s' % (inst, action)), 0
            p = step.get('params', {}) or {}
            if not isinstance(p, dict):
                return False, _at(idx, '动作 params 必须为对象'), 0
            if inst == 'load' and action == 'set_current':
                if not _is_tpl(p.get('current')):
                    ok, msg = _vload(_ftol(p.get('current')))
                    if not ok:
                        return False, _at(idx, '负载电流: %s' % msg), 0
            elif inst == 'load' and action == 'dynamic':
                for k in ('low_a', 'high_a'):
                    if not _is_tpl(p.get(k)):
                        ok, msg = _vload(_ftol(p.get(k)))
                        if not ok:
                            return False, _at(idx, '动态电流(%s): %s' % (k, msg)), 0
            elif inst == 'ac' and action == 'set_vf':
                if not _is_tpl(p.get('v')):
                    ok, msg = _vac_v(_ftol(p.get('v')))
                    if not ok:
                        return False, _at(idx, 'AC电压: %s' % msg), 0
            elif inst == 'load' and action == 'set_voltage':
                if not _is_tpl(p.get('v')) and _ftol(p.get('v')) < 0:
                    return False, _at(idx, '负载电压不能为负'), 0
            elif inst == 'scope' and action == 'set_timebase':
                if not _is_tpl(p.get('tdiv')) and _ftol(p.get('tdiv')) <= 0:
                    return False, _at(idx, '示波器时基必须为正'), 0
            elif inst == 'scope' and action in ('arm_wait', 'arm_only'):
                if str(p.get('edge', 'rise')).lower() not in ('rise', 'fall'):
                    return False, _at(idx, 'arm_wait edge 只能为 rise/fall'), 0
            elif inst == 'scope' and action == 'measure_multi':
                chs = p.get('channels')
                if not isinstance(chs, list) or not (1 <= len(chs) <= 6):
                    return False, _at(idx, 'measure_multi 通道数需在 1~6'), 0
                for _it in chs:
                    if not isinstance(_it, dict) or str(_it.get('param', '')).lower() not in (
                            'vpp', 'vmax', 'vmin', 'vavg', 'vrms', 'freq'):
                        return False, _at(idx, 'measure_multi 参数非法'), 0
            elif inst == 'scope' and action == 'set_trigger_mode':
                if str(p.get('mode', 'AUTO')).upper() not in ('AUTO', 'NORM', 'SINGLE', 'STOP'):
                    return False, _at(idx, '触发模式只能为 AUTO/NORM/SINGLE/STOP'), 0
            elif inst == 'scope' and action == 'set_persistence':
                if not _is_tpl(p.get('on', False)) and not isinstance(p.get('on', False), bool):
                    return False, _at(idx, '余辉开关 on 必须为布尔值'), 0
            elif inst == 'scope' and action == 'set_attenuation':
                if not _is_tpl(p.get('attn')) and _ftol(p.get('attn')) <= 0:
                    return False, _at(idx, '探头衰减比必须为正'), 0
            # dyn_vertical: vout 可为模板/数值/None, 引擎侧有兜底, 无需校验
            total += 1
        else:
            return False, _at(idx, '未知步骤类型: %s' % stype), 0
    return True, None, total

