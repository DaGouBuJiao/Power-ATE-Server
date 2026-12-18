"""Recipes HTTP adapter."""
from flask import request, jsonify
from src.services.runtime import state as st
from .common import bp, _try_begin_test, _abort_begin, _launch_test, _launch_recipe
from src.services.recipes import (
    _FC_TEST_TYPES, _fc_validate_steps, normalize_recipe_header,
    normalize_native_recipe_config, recipe_validation_seed, validate_custom_recipe_steps,
)
from src.domain.test_types import normalize_test_type
from .efficiency_parameters import parse_efficiency_parameters


@bp.route('/api/run/freecombo', methods=['POST'])
def api_run_freecombo():
    if st.test_running:
        return jsonify({'ok': False, 'error': '测试已在运行中'}), 409  # #20: 忙拒绝统一 409 (Conflict)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请求体必须为对象'}), 400
    steps = data.get('steps', [])
    if not steps:
        return jsonify({'ok': False, 'error': '缺少步骤序列'}), 400
    ok, err, total = _fc_validate_steps(steps)
    if not ok:
        return jsonify({'ok': False, 'error': err}), 400
    config = {'steps': steps, 'name': data.get('name', '')}
    err_resp, _commit = _try_begin_test(st._freecombo_lock, st.freecombo_records)
    if err_resp:
        return err_resp
    st._log_access('RUN_FREECOMBO', 'steps=%d' % total)
    if _launch_test('freecombo', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': total})


@bp.route('/api/recipe/default', methods=['POST'])
def api_recipe_default():
    """查询指定测试类型的官方默认配方 (步骤列表, 供前端预览/编辑)。

    配方构建为纯函数: config 缺必填项 (如 vf_groups/load_points) 或类型未
    落地时 build_recipe 抛 ValueError, 与未知类型同口径返回 400。
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请求体必须为对象'}), 400
    test_type = data.get('test_type', '')
    if test_type not in _FC_TEST_TYPES:
        return jsonify({'ok': False, 'error': '未知测试类型: %s' % test_type}), 400
    try:
        config = _parse_recipe_config(test_type, data.get('config', {}))
        steps = st.engine.get_default_recipe(test_type, config)
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 400
    return jsonify({'ok': True, 'steps': steps, 'config': config})


@bp.route('/api/run/recipe', methods=['POST'])
def api_run_recipe():
    """按官方默认配方启动测试; 可选 steps 覆盖为自定义步骤序列。"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请求体必须为对象'}), 400
    test_type = data.get('test_type', '')
    if test_type not in _FC_TEST_TYPES:
        return jsonify({'ok': False, 'error': '未知测试类型: %s' % test_type}), 400
    steps = data.get('steps')
    total = None
    if steps is not None:
        ok, err, total = validate_custom_recipe_steps(steps)
        if not ok:
            return jsonify({'ok': False, 'error': err}), 400
    config = _parse_recipe_config(test_type, data.get('config', {}), custom=steps is not None)
    reg = st._TEST_REGISTRY.get(test_type)
    if not reg:
        return jsonify({'ok': False, 'error': '测试类型未注册: %s' % test_type}), 400
    err_resp, _commit = _try_begin_test(getattr(st, reg['lock']), getattr(st, reg['records']))
    if err_resp:
        return err_resp  # 忙时响应, 与 api_run_freecombo 一致
    try:
        ran_steps = _launch_recipe(test_type, config, steps)
    except ValueError as e:
        # Admission owns rollback. A parsing/build error must not clear flags
        # belonging to a different task accepted concurrently.
        return jsonify({'ok': False, 'error': str(e)}), 400
    if ran_steps is False:
        return _abort_begin()  # #20: 引擎 busy 拒绝 (成功返 steps 列表, False 仅此一路)
    if total is None:
        # steps 未提供: 引擎返回其实际执行的默认配方, 用引擎侧 _fc_count 统计
        # 总步数 (与 _fc_validate_steps 的 leaf_count 同语义: loop/sweep 展开
        # 计、sampler 计 1; 配方构建为纯函数, 返回即本次执行序列)
        total = st.engine._fc_count(ran_steps)
    st._log_access('RUN_RECIPE', 'type=%s steps=%d' % (test_type, total))
    return jsonify({'ok': True, 'total': total})


def _norm_recipe_config(config):
    """Compatibility name for strict header normalization."""
    return normalize_recipe_header(config)


def _parse_recipe_config(test_type, config, *, custom=False):
    if normalize_test_type(test_type) != 'efficiency':
        return normalize_native_recipe_config(test_type, config, custom=custom)
    cfg = normalize_recipe_header(config)
    parsed = parse_efficiency_parameters(recipe_validation_seed(test_type, cfg) if custom else cfg)
    if not custom:
        return parsed
    result = {**cfg, **{key: value for key, value in parsed.items() if key in cfg}}
    if 'load_mode' in cfg:
        result['opt_load_mode'] = parsed['opt_load_mode']
    return result

