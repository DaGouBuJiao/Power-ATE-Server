# -*- coding: utf-8 -*-
"""自由组合共享项目库 API (服务端落盘, 所有浏览器/用户同一份)。

修复93: 路由层缺失 (app_state 业务函数就绪但从未挂载, 前端 FreeCombo.vue
保存/删除/重命名报"接口不存在", 加载静默降级 localStorage)。契约以
tests/unit/test_freecombo_projects.py 为准。
"""
from contextlib import nullcontext
from flask import Blueprint, request, jsonify

from src.services.runtime import state as st, get_services
from src.services.recipes import _fc_validate_steps, _FC_INSTRUMENTS, _FC_TEST_TYPES
from src.domain.test_case_configs import test_case_catalog
from src.utils.logger import log as _log

bp = Blueprint('freecombo_projects', __name__)


def _jbody():
    """get_json 统一防御: 顶层数组/标量 body 归一为 {} (修复166续28 实测
    AI 曾把 steps 裸数组当 body 发出, data.get 在非 dict 上抛 AttributeError→500)。"""
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}

# 步骤类型清单与校验边界 (与 _fc_validate_steps 同口径, 修复166续28 目录端点导出用)
_FC_STEP_TYPES = ['action', 'delay', 'wait_until', 'loop', 'sweep', 'wait_stable',
                  'judge', 'recover_wait', 'compute', 'record', 'sampler', 'test_case']
_FC_LIMITS = {
    'nest_depth_max': 5,
    'loop_count': [1, 1000],
    'sweep_values': [1, 1000],
    'sweep_vars_max': 8,
    'delay_seconds': [0, 3600],
    'stable_window': [2, 200],
    'stable_timeout': [0, 3600],
    'compute_expr_len_max': 200,
    'sampler_interval_s': [0, 3600],
    'sampler_duration_s': [0, 86400],
    'sampler_total_max': 86400,
    'project_name_len_max': 64,
    'measure_multi_channels': [1, 6],
}


@bp.route('/api/freecombo/validate', methods=['POST'])
def api_fc_validate():
    """dry-run 校验步骤序列: 只验不跑不写盘 (修复166续28, AI 构造后自查用)。

    返回 200 + {ok, error, total}; 不合法不抛 400 — 这是校验类 API 的语义。"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        # 166续28 实测: AI 易把 body 写成顶层 steps 裸数组丢外壳 → 明确文案防 500
        return jsonify({'ok': False, 'error': '请求体必须为对象 {"steps":[...]}', 'total': 0}), 200
    steps = data.get('steps')
    if not isinstance(steps, list) or not steps:
        return jsonify({'ok': False, 'error': '步骤必须为非空数组', 'total': 0}), 200
    ok, err, total = _fc_validate_steps(steps)
    return jsonify({'ok': bool(ok), 'error': err, 'total': total if ok else 0}), 200


@bp.route('/api/freecombo/catalog', methods=['GET'])
def api_fc_catalog():
    """机器可读动作目录: 步骤类型/仪器动作白名单/记录类型/校验边界 (修复166续28)。

    单一事实来源 = bp_test 校验器常量, 供 AI/文档端动态发现, 免背技能文档。"""
    return jsonify({
        'ok': True,
        'step_types': _FC_STEP_TYPES,
        'instruments': {k: sorted(v) for k, v in _FC_INSTRUMENTS.items()},
        'test_types': list(_FC_TEST_TYPES),
        'test_cases': test_case_catalog(),
        'limits': _FC_LIMITS,
        'ops': ['>=', '<=', '~=', '=='],
        'sources': ['dmm.voltage', 'load.voltage', 'load.current', 'load.power',
                    'ac.voltage', 'ac.current', 'ac.power', 'pwr.power'] +
                   ['temp.ch%d' % i for i in range(1, 9)],
    })


@bp.route('/api/freecombo/records', methods=['GET'])
def api_fc_records():
    """获取最近一次 freecombo 测试记录 (内存态, 启动新测试时自动清空, 与其余测试同款语义)。"""
    with st._freecombo_lock:
        return jsonify({'records': list(st.freecombo_records), 'count': len(st.freecombo_records)})


@bp.route('/api/freecombo/records/clear', methods=['POST'])
def api_fc_records_clear():
    services = get_services()
    try:
        engine = services.engine
        ensure = getattr(engine, '_ensure_lifecycle', None)
        if callable(ensure):
            ensure()
        lock = getattr(engine, '_task_lock', None)
        snapshot = getattr(engine, 'task_snapshot', None)
    except Exception:
        return jsonify({'ok': False, 'code': 'task_state_unavailable',
                        'error': '无法确认测试状态，禁止清空记录'}), 409
    if lock is None or not callable(snapshot):
        return jsonify({'ok': False, 'code': 'task_state_unavailable',
                        'error': '无法确认测试状态，禁止清空记录'}), 409
    # Same admission -> record lock order as task startup/rollback. Done's
    # terminal snapshot alone is insufficient while its commit is still active.
    with lock:
        try:
            task = snapshot()
            thread = getattr(engine, '_thread', None)
            alive = thread is not None and thread.is_alive()
            legacy_busy = services.state.check_test_busy()
        except Exception:
            return jsonify({'ok': False, 'code': 'task_state_unavailable',
                            'error': '无法确认测试状态，禁止清空记录'}), 409
        if (not isinstance(task, dict)
                or task.get('state') not in ('idle', 'completed', 'failed', 'cancelled')
                or getattr(engine, '_task_active', False)
                or alive or legacy_busy):
            return jsonify({'ok': False, 'error': '测试运行或收尾中，禁止清空记录', 'task': task}), 409
        try:
            previous = services.records.clear('freecombo')
        except Exception as error:
            return jsonify({'ok': False, 'code': 'record_clear_failed',
                            'error': '记录清空失败（%s）' % type(error).__name__}), 500
        response = {'ok': True, 'test_type': 'freecombo', 'records': [],
                    'count': 0, 'deleted': len(previous)}
        _fc_save_clear_backup(services.state, response)
    try:
        services.state._broadcast({'event': 'records_sync', 'data': {'test_type': 'freecombo'}})
    except Exception as error:
        _fc_clear_log('records: 自由组合记录已清空，同步通知失败: %s' % type(error).__name__)
    return jsonify(response)


def _fc_clear_log(message):
    # A diagnostic failure cannot reject an already committed storage mutation.
    try:
        _log(message)
    except Exception:
        pass


def _fc_save_clear_backup(state, response):
    saved = False
    reason = '当前服务未配置自动备份保存能力'
    try:
        backup = getattr(state, '_auto_backup_records', None)
        if callable(backup):
            lock = getattr(state, '_records_backup_lock', None)
            with lock if lock is not None else nullcontext():
                saved = backup(allow_empty=True) is True
                detail = getattr(state, '_records_backup_error', None)
                reason = detail if isinstance(detail, str) and detail else '自动备份写入失败'
    except Exception as error:
        reason = '自动备份执行异常（%s）' % type(error).__name__
    response['backup_saved'] = saved
    if not saved:
        response['warning'] = ('记录已清空，但%s；本次修改尚未写入备份，'
                               '服务重启后可能丢失。请勿重复提交本次操作。') % reason
        _fc_clear_log('records: %s' % response['warning'])


@bp.route('/api/freecombo/projects', methods=['GET', 'POST', 'DELETE'])
def api_fc_projects():
    if request.method == 'GET':
        return jsonify({'ok': True, 'projects': st.load_freecombo_projects()})

    data = _jbody()
    if request.method == 'POST':
        name = data.get('name')
        if not isinstance(name, str) or not name.strip():
            return jsonify({'ok': False, 'error': '项目名称不能为空'}), 400
        name = name.strip()
        if len(name) > 64:
            return jsonify({'ok': False, 'error': '名称过长(<=64字符)'}), 400
        steps = data.get('steps')
        if not steps:
            return jsonify({'ok': False, 'error': '步骤不能为空'}), 400
        ok, err, _total = _fc_validate_steps(steps)
        if not ok:
            return jsonify({'ok': False, 'error': err}), 400
        st.save_freecombo_project(name, steps)
        return jsonify({'ok': True})

    # DELETE
    name = data.get('name')
    if not isinstance(name, str) or not name:
        return jsonify({'ok': False, 'error': '缺少 name'}), 400
    if not st.delete_freecombo_project(name):
        return jsonify({'ok': False, 'error': '项目不存在'}), 404
    return jsonify({'ok': True})


@bp.route('/api/freecombo/projects/rename', methods=['POST'])
def api_fc_projects_rename():
    data = _jbody()
    old_name = data.get('old_name')
    new_name = data.get('new_name')
    if not isinstance(old_name, str) or not old_name or \
            not isinstance(new_name, str) or not new_name:
        return jsonify({'ok': False, 'error': '缺少 old_name/new_name'}), 400
    if not st.rename_freecombo_project(old_name, new_name):
        projects = st.load_freecombo_projects()
        if old_name not in projects:
            return jsonify({'ok': False, 'error': '源项目不存在'}), 400
        return jsonify({'ok': False, 'error': '目标名称已被占用'}), 400
    return jsonify({'ok': True})
