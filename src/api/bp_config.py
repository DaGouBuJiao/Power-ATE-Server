# -*- coding: utf-8 -*-
"""
配置持久化 Blueprint
包含: 配置加载 / 配置保存(白名单字段)。
_saved_config 在 app_state 中会被 _save_config 重绑定, 必须通过 st._saved_config 读取。
"""
import threading

from flask import Blueprint, request, jsonify

from src.services.runtime import state as st

bp = Blueprint('config', __name__)

# 配置读写互斥锁: _saved_config / transformer_params 读-改-写与落盘全程加锁
_config_lock = threading.Lock()

# 配置保存白名单字段
_SAFE_KEYS = [
    'vf_groups', 'currents_str', 'stability_interval', 'stability_threshold', 'settle_delay',
    'window_size', 'convergence_threshold', 'pin_pout_std', 'check_trend', 'use_pd',
    'use_integ', 'integ_wait', 'use_thd_pf', 'opt_load_mode',
    'use_warmup', 'warmup_min_time',
    'test_mode', 'full_load_current', 'sweep_start', 'sweep_end', 'sweep_step',
    'pd_table', 'pd_voltage', 'pd_current',
    'ac_v', 'ac_f', 'load_current', 'active_tab',
    'pd_v_list', 'pd_voltages', 'pd_currents', 'pd_port', 'full_load_cur',
    # 三项新测试配置
    'ripple_scope_channel', 'ripple_scope_scale', 'ripple_scope_bandwidth', 'ripple_screenshot',
    'dynamic_step_interval', 'dynamic_cycles', 'dynamic_scope_channel', 'dynamic_scope_scale', 'dynamic_screenshot',
    'ocp_start_current', 'ocp_step_current', 'ocp_max_current', 'ocp_step_wait', 'ocp_threshold',
    'ocp_scope_channel', 'ocp_scope_scale', 'ocp_screenshot',
    # 变压器参数 (报告 CS 章 B 值计算)
    'transformer_lp_uh', 'transformer_np', 'transformer_ae_mm2',
]


def _sync_transformer_from_config():
    """从持久化配置同步变压器参数到运行态。"""
    cfg = st._saved_config or {}
    st.transformer_params = {
        'lp_uh': cfg.get('transformer_lp_uh'),
        'np': cfg.get('transformer_np'),
        'ae_mm2': cfg.get('transformer_ae_mm2'),
    }


@bp.route('/api/config/load', methods=['GET'])
def api_config_load():
    # 通过模块属性读取, 保证 _save_config 重绑定后取到最新值; 锁内取快照
    with _config_lock:
        cfg = dict(st._saved_config or {})
    return jsonify({'ok': True, 'config': cfg})


@bp.route('/api/config/save', methods=['POST'])
def api_config_save():
    data = request.get_json(silent=True) or {}
    with _config_lock:
        # 与既有配置 merge: 仅更新请求携带的白名单键, 避免部分保存清空其他配置
        config = dict(st._saved_config or {})
        config.update({k: data[k] for k in _SAFE_KEYS if k in data})
        st._save_config(config)
        _sync_transformer_from_config()
    return jsonify({'ok': True})


@bp.route('/api/transformer', methods=['GET', 'POST'])
def api_transformer():
    """变压器参数 (Lp uH / Np / Ae mm^2) 读取与保存, 供报告 CS 章 B 值计算。"""
    if request.method == 'GET':
        # getattr 兜底: 启动路径异常时也不会 AttributeError
        with _config_lock:
            transformer = dict(getattr(st, 'transformer_params', {}) or {})
        return jsonify({'ok': True, 'transformer': transformer})
    data = request.get_json(silent=True) or {}

    def _num(v):
        try:
            return float(v) if v is not None and v != '' else None
        except (ValueError, TypeError):
            return None
    with _config_lock:
        # 缺失键保留旧值: 仅更新请求携带的键, 避免只改 Lp 时清掉 Np/Ae
        new_params = dict(getattr(st, 'transformer_params', {}) or {})
        if 'lp_uh' in data:
            new_params['lp_uh'] = _num(data.get('lp_uh'))
        if 'np' in data:
            new_params['np'] = _num(data.get('np'))
        if 'ae_mm2' in data:
            new_params['ae_mm2'] = _num(data.get('ae_mm2'))
        st.transformer_params = new_params
        # 合并持久化 (保留已有配置, 缺失键不覆盖)
        cfg = dict(st._saved_config or {})
        if 'lp_uh' in data:
            cfg['transformer_lp_uh'] = new_params['lp_uh']
        if 'np' in data:
            cfg['transformer_np'] = new_params['np']
        if 'ae_mm2' in data:
            cfg['transformer_ae_mm2'] = new_params['ae_mm2']
        st._save_config(cfg)
    return jsonify({'ok': True, 'transformer': dict(new_params)})
