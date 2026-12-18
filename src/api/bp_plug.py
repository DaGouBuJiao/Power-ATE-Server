# -*- coding: utf-8 -*-
"""智能插座控制 Blueprint (修复166续94)

GET  /api/plug/status      状态快照 (开关/电压/电流/功率/电量/信号)
POST /api/plug/on          通电 (body 可选)
POST /api/plug/off         断电
POST /api/plug/cycle       整机断电重上电, body {"off_sec": 10} (治示波器 LXI 卡死/驱动僵尸)
POST /api/plug/reconnect   仅重建 MQTT 通信，不切换继电器（正常等待预算约 108 秒；DNS 除外）
POST 均受全局 pt_auth cookie 门禁 (main.before_request); 测试运行中 409。
"""
import threading
import ipaddress

from flask import Blueprint, jsonify, request

from src.services.runtime import state as st, get_services
from src.services.guest_mqtt import GuestMqttService
from src.services.manual_instruments import ManualInstrumentService, ManualOperationBusy
from src.api.manual_access import install_manual_access
from src.web.auth import _trusted_lan_request, deployment_token, equal
from src.utils.logger import log as _log

bp = Blueprint('plug', __name__)
_ADDRESS_RECONCILE_PATH = '/api/plug/reconcile-address'


@bp.before_request
def _restrict_address_reconcile():
    if request.path != _ADDRESS_RECONCILE_PATH:
        return None
    # This guard is registered before manual admission. Kernel socket evidence
    # is required; forwarded address/Host fields cannot authorize the endpoint.
    try:
        connection = request.environ.get('gunicorn.socket')
        same_host = (ipaddress.ip_address(connection.getpeername()[0])
                     == ipaddress.ip_address(connection.getsockname()[0]))
    except (AttributeError, IndexError, OSError, TypeError, ValueError):
        same_host = False
    if not same_host or not _trusted_lan_request():
        return jsonify({'ok': False, 'error': '此接口仅供本机维护使用'}), 403
    token = deployment_token(st)
    header = request.headers.get('Authorization', '')
    if not token or not header.startswith('Bearer ') or not equal(header[7:], token):
        return jsonify({'ok': False, 'error': '本机维护凭据无效'}), 401
    return None


install_manual_access(bp, excluded_paths=(_ADDRESS_RECONCILE_PATH,))

_plug_api_lock = threading.Lock()   # 串行化开关/整机重启, 防双发命令交叠


def _get_plug():
    eng = st.engine
    return getattr(eng, 'plug', None) if eng is not None else None


@bp.route('/api/plug/status', methods=['GET'])
def api_plug_status():
    plug = _get_plug()
    if plug is None:
        return jsonify({'ok': True, 'enabled': False})
    return jsonify({'ok': True, **plug.snapshot()})


@bp.route(_ADDRESS_RECONCILE_PATH, methods=['POST'])
def api_plug_reconcile_address():
    if request.args or not request.is_json or request.get_json(silent=True) != {}:
        return jsonify({'ok': False, 'error': '本机维护接口不接受参数'}), 400
    services = get_services()
    manual = getattr(services, 'manual', None) or ManualInstrumentService(services.state)
    try:
        body, status = GuestMqttService(manual).reconcile()
    except ManualOperationBusy as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 409
    return jsonify(body), status


def _switch_target(on):
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 禁止操作智能插座'}), 409
    plug = _get_plug()
    if plug is None:
        return jsonify({'ok': False, 'error': '智能插座未配置 (.smartplug_config.json 缺失)'}), 404
    if not _plug_api_lock.acquire(blocking=False):
        return jsonify({'ok': False, 'error': '插座操作进行中, 请稍候'}), 409
    try:
        if plug._client is None:
            ok, info = plug.connect()
            if not ok:
                return jsonify({'ok': False, 'error': info}), 503
        ok, info = plug.switch(on)
        st.dev_status['SmartPlug'] = plug.is_connected()
        _log('API: 智能插座 %s -> ok=%s %s' % ('通电' if on else '断电', ok, info))
        snap = plug.snapshot()
        return jsonify({'ok': ok, 'info': info, 'on': snap.get('on'),
                        'connected': snap.get('connected')})
    finally:
        _plug_api_lock.release()


@bp.route('/api/plug/on', methods=['POST'])
def api_plug_on():
    return _switch_target(True)


@bp.route('/api/plug/off', methods=['POST'])
def api_plug_off():
    return _switch_target(False)


@bp.route('/api/plug/cycle', methods=['POST'])
def api_plug_cycle():
    """整机断电重上电。同步执行 (响应约 off_sec+2 秒, 前端 useAPI 30s 超时内)。"""
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 禁止整机断电重启'}), 409
    plug = _get_plug()
    if plug is None:
        return jsonify({'ok': False, 'error': '智能插座未配置 (.smartplug_config.json 缺失)'}), 404
    data = request.get_json(silent=True) or {}
    try:
        off_sec = float(data.get('off_sec', 10))
    except (TypeError, ValueError):
        off_sec = 10.0
    if not (1 <= off_sec <= 60):
        return jsonify({'ok': False, 'error': 'off_sec 需在 1~60 秒'}), 400
    if not _plug_api_lock.acquire(blocking=False):
        return jsonify({'ok': False, 'error': '插座操作进行中, 请稍候'}), 409
    try:
        if plug._client is None:
            ok, info = plug.connect()
            if not ok:
                return jsonify({'ok': False, 'error': info}), 503
        ok, info = plug.power_cycle(off_sec)
        st.dev_status['SmartPlug'] = plug.is_connected()
        _log('API: 智能插座 整机重启 -> ok=%s %s' % (ok, info))
        snap = plug.snapshot()
        return jsonify({'ok': ok, 'info': info, 'on': snap.get('on'),
                        'connected': snap.get('connected')})
    finally:
        _plug_api_lock.release()


@bp.route('/api/plug/reconnect', methods=['POST'])
def api_plug_reconnect():
    """Communication recovery; the manual reservation covers all cleanup."""
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中，禁止重建智能插座通信'}), 409
    plug = _get_plug()
    if plug is None:
        return jsonify({'ok': False, 'error': '智能插座未配置'}), 404
    reconnect = getattr(plug, 'force_reconnect', None)
    if not callable(reconnect):
        return jsonify({'ok': False, 'error': '当前驱动不支持通信重连'}), 501
    if not _plug_api_lock.acquire(blocking=False):
        return jsonify({'ok': False, 'error': '插座操作进行中，请稍候'}), 409
    try:
        try:
            ok, info = reconnect()
            snap = plug.snapshot()
            st.dev_status['SmartPlug'] = bool(snap.get('connected'))
        except Exception as exc:
            # Configuration and broker exception strings can contain secrets.
            reason = '插座通信重连异常 (%s)' % type(exc).__name__
            _log('API: %s' % reason)
            return jsonify({'ok': False, 'error': reason}), 502
        body = {'ok': bool(ok), 'info': info, 'on': snap.get('on'),
                'connected': snap.get('connected'), 'alert': snap.get('alert')}
        if not ok:
            body['error'] = info or '插座通信恢复未确认'
        _log('API: 智能插座通信重连完成 -> ok=%s' % bool(ok))
        return jsonify(body), 200 if ok else 502
    finally:
        _plug_api_lock.release()
