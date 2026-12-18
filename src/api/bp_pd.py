"""KM003C HTTP adapters: strict parameters, shared admission and real cancellation."""
import copy
from functools import wraps
import math
import re

from flask import Blueprint, jsonify, request

from src.services.runtime import get_services, state as st
from src.services.manual_instruments import ManualInstrumentService, ManualOperationBusy
from src.utils.logger import log as _log


bp = Blueprint('pd', __name__)
_DECIMAL = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z')
_OPERATION_ID = re.compile(r'[0-9a-f]{32}\Z')
_PD_NOT_CONFIGURED = '仪器未配置: KM003C'


def _data():
    data = request.get_json(silent=True)
    if data is None:
        if request.get_data(cache=True).strip():
            raise ValueError('请求参数必须是有效 JSON 对象')
        return {}
    if not isinstance(data, dict):
        raise ValueError('请求参数必须是 JSON 对象')
    return data


def _integer(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError('%s 必须为有限整数' % name)
    if isinstance(value, str) and not _DECIMAL.fullmatch(value.strip()):
        raise ValueError('%s 必须为有限整数' % name)
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError('%s 必须为有限整数' % name) from None
    if not math.isfinite(number) or not number.is_integer():
        raise ValueError('%s 必须为有限整数，不接受小数截断' % name)
    if number < low:
        if low == 1:
            raise ValueError('%s 必须 > 0' % name)
        raise ValueError('%s 不能小于 %s' % (name, low))
    if number > high:
        raise ValueError('%s 不能超过 %s' % (name, high))
    return int(number)


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('%s 无效或非有限数值' % label)
    return value


def _manual():
    services = get_services()
    return getattr(services, 'manual', None) or ManualInstrumentService(services.state)


def _operation_id(data):
    header = request.headers.get('X-Operation-ID')
    body = data.get('operation_id')
    if header is not None and body is not None and header != body:
        raise ValueError('请求头与参数中的 operation_id 不一致')
    value = header if header is not None else body
    if value is not None and (not isinstance(value, str) or not _OPERATION_ID.fullmatch(value)):
        raise ValueError('operation_id 必须为 32 位小写十六进制字符串')
    return value


def _failed(message, status=400, **extra):
    return {'ok': False, 'error': message, **extra}, status


def _cached_pdos(busy=False):
    cached = copy.deepcopy(getattr(st.engine.pd, '_pdos', []))
    if cached:
        return {'ok': True, 'pdos': cached,
                'max_power': getattr(st.engine.pd, '_max_power', 0),
                'cached': True, 'busy': busy}, 200
    return None


def _serial_operation(operation, *, connected=True, cached_on_busy=False):
    def decorate(fn):
        @wraps(fn)
        def wrapped():
            pd = getattr(st.engine, 'pd', None)
            if pd is None:
                return jsonify(ok=False, code='not_configured', error=_PD_NOT_CONFIGURED), 400
            manual = _manual()
            try:
                data = _data() if request.method == 'POST' else {}
                reservation = manual.reserve(operation, _operation_id(data))
            except ManualOperationBusy as exc:
                cache = _cached_pdos(True) if cached_on_busy else None
                body, status = cache or _failed(str(exc), 409)
                return jsonify(body), status
            except (ValueError, TypeError, OverflowError) as exc:
                return jsonify({'ok': False, 'error': str(exc)}), 400
            except Exception as exc:
                return jsonify({'ok': False, 'error': 'KM003C 操作受理失败: %s' % exc}), 502
            operation_id = reservation['id']
            with st._conn_lock:
                try:
                    if connected and not pd.connected:
                        body, status = _failed('KM003C 未连接')
                    else:
                        result = fn(data)
                        body, status = result if isinstance(result, tuple) else (result, 200)
                except (ValueError, TypeError, OverflowError) as exc:
                    body, status = _failed(str(exc))
                except Exception as exc:
                    _log('KM003C %s 操作异常 (%s): %s' % (operation, type(exc).__name__, exc))
                    body, status = _failed('KM003C %s 操作异常: %s: %s' % (
                        operation, type(exc).__name__, exc), 502)
                snapshot, body, status = manual.finish(operation_id, body, status)
            body.update(operation_id=operation_id, state=snapshot['state'])
            return jsonify(body), status
        return wrapped
    return decorate


@bp.route('/api/pd/operation', methods=['GET'])
def api_pd_operation():
    operation_id = request.args.get('operation_id')
    if operation_id is not None and not _OPERATION_ID.fullmatch(operation_id):
        return jsonify({'ok': False, 'error': 'operation_id 必须为 32 位小写十六进制字符串'}), 400
    try:
        return jsonify({'ok': True, 'operation': _manual().snapshot(operation_id)})
    except LookupError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 404


@bp.route('/api/pd/cancel', methods=['POST'])
def api_pd_cancel():
    try:
        data = _data()
        operation_id = _operation_id(data)
        if operation_id is None:
            raise ValueError('停止操作必须提供 operation_id')
        operation = _manual().cancel(operation_id)
        return jsonify({'ok': True, 'operation_id': operation_id,
                        'state': operation['state'], 'operation': operation})
    except ManualOperationBusy as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 409
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    except Exception as exc:
        return jsonify({'ok': False, 'error': '取消操作失败: %s' % exc}), 502


@bp.route('/api/pd/capabilities', methods=['GET'])
def api_pd_capabilities():
    pd = getattr(st.engine, 'pd', None)
    configured = pd is not None
    capabilities = {
        'fixed_request': configured, 'pps_request': configured, 'avs_request': configured,
        'avs_requires_pdo': configured, 'cancel_operation': callable(getattr(pd, 'abort', None)),
    }
    reasons = {} if configured else {name: _PD_NOT_CONFIGURED for name in capabilities}
    return jsonify(ok=True, capabilities=capabilities, reasons=reasons)


@bp.route('/api/pd/connect', methods=['POST'])
@_serial_operation('connect', connected=False)
def api_pd_connect(data):
    port = data.get('port', '')
    if not isinstance(port, str) or len(port) > 1024 or any(ord(c) < 32 for c in port):
        raise ValueError('port 必须为有效串口名称')
    ok, info = st.engine.connect_one('KM003C', port=port or None)
    st.dev_status['KM003C'] = ok is True
    st.pd_connected = ok is True
    st.pd_port = (st.engine.pd.port or port or '') if ok is True else ''
    return ({'ok': True, 'port': st.pd_port, 'info': info} if ok is True
            else _failed(info or 'KM003C 连接失败', 502))


@bp.route('/api/pd/disconnect', methods=['POST'])
@_serial_operation('disconnect', connected=False)
def api_pd_disconnect(data):
    result = st.engine.conn_mgr.disconnect_one('KM003C')
    if hasattr(result, 'ok') and not result.ok:
        return _failed(result.message or 'KM003C 断开失败', 502)
    if result is False or getattr(st.engine.pd, 'connected', False):
        return _failed('KM003C 断开尚未完成', 502)
    st.dev_status['KM003C'] = False
    st.pd_connected = False
    st.pd_port = ''
    return {'ok': True}


@bp.route('/api/pd/ports', methods=['GET'])
def api_pd_ports():
    if getattr(st.engine, 'pd', None) is None:
        return jsonify(ports=[], code='not_configured')
    return jsonify({'ports': st.engine.pd_list_ports()})


@bp.route('/api/pd/negotiate', methods=['POST'])
@_serial_operation('negotiate')
def api_pd_negotiate(data):
    em = _integer(data.get('em', 2), 'em', 1, 2)
    pd = st.engine.pd
    pd._pdm_ready = False
    pd._pdos = []
    ok, error = pd._ensure_pdm_ready(target_voltage=48.0 if em == 2 else 5.0)
    if ok is not True:
        return _failed(error or 'PD 协商未完成')
    st.pd_connected = True
    return {'ok': True, 'pdos': pd._pdos, 'max_power': pd._max_power,
            'pdo_count': len(pd._pdos), 'em': pd._last_em}


@bp.route('/api/pd/pdo', methods=['GET'])
@_serial_operation('pdo', cached_on_busy=True)
def api_pd_pdo(data):
    pd = st.engine.pd
    if not pd._pdm_ready:
        return _cached_pdos() or _failed('PDM 未就绪，请先点击 PD 协商')
    pdos, max_power = pd._drv.get_pdo()
    if not pdos:
        return _failed('KM003C 未返回有效 PDO 能力列表')
    pd._pdos, pd._max_power = pdos, max_power
    return {'ok': True, 'pdos': pdos, 'max_power': max_power}


def _variable_pdo(pdos, pos, voltage, current, original=None):
    if original is None:
        candidates = [p for p in pdos if p.get('pos') == pos]
    else:
        candidates = [p for p in pdos if p.get('type') == original.get('type')
                      and p.get('vmin') == original.get('vmin')
                      and p.get('vmax') == original.get('vmax')]
    if len(candidates) != 1:
        raise ValueError('未找到唯一匹配的 PPS/AVS PDO，请重新协商并选择档位')
    pdo = candidates[0]
    if pdo.get('type') not in ('PPS', 'AVS'):
        raise ValueError('所选 PDO 不是 PPS/AVS 可变电压档位')
    low = _finite(pdo.get('vmin'), 'PDO 最低电压')
    high = _finite(pdo.get('vmax'), 'PDO 最高电压')
    imax = _finite(pdo.get('imax'), 'PDO 最大电流')
    if not (low > 0 and high >= low and low <= voltage <= high):
        raise ValueError('请求电压 %.3fV 超出 PDO 范围 %.3f–%.3fV' % (voltage, low, high))
    if imax <= 0 or current > imax * 1000 + 1e-6:
        raise ValueError('请求电流超过 PDO 能力上限 %.0fmA' % (imax * 1000))
    _integer(pdo.get('pos'), 'PDO pos', 1, 255)
    return pdo


@bp.route('/api/pd/request', methods=['POST'])
@_serial_operation('request')
def api_pd_request(data):
    pos = _integer(data.get('pos', 0), 'pos', 1, 255)
    current = _integer(data.get('cur_ma', 3000), 'cur_ma', 1, 5000)
    voltage = (_integer(data['volt_mv'], 'volt_mv', 1, 48000)
               if data.get('volt_mv') is not None else None)
    target = (_integer(data['vmin_mv'], 'vmin_mv', 1, 48000) / 1000
              if data.get('vmin_mv') is not None else None)
    pd = st.engine.pd
    original = None
    if voltage is not None:
        target = voltage / 1000
        original = copy.deepcopy(_variable_pdo(pd._pdos, pos, target, current))
        if data.get('pdo_type', original['type']) != original['type']:
            raise ValueError('pdo_type 与实际 PDO 档位类型不一致，请重新选择')
    else:
        selected = next((p for p in pd._pdos if p.get('pos') == pos), None)
        if selected is None:
            raise ValueError('所选 PDO 不在当前能力列表中，请先协商并选择档位')
        if selected.get('type') in ('PPS', 'AVS'):
            raise ValueError('PPS/AVS 档位必须指定 volt_mv')
        if selected.get('type', 'Fixed') not in ('Fixed', 'EPR'):
            raise ValueError('所选 PDO 类型不支持固定电压请求')
        if target is None:
            target = selected.get('vmax') or selected.get('vmin')
        else:
            available = selected.get('vmin', selected.get('vmax'))
            if available != target:
                raise ValueError('vmin_mv 与所选 PDO 电压不一致，请重新选择档位')
        imax = selected.get('imax')
        if imax is not None and current > _finite(imax, 'PDO 最大电流') * 1000 + 1e-6:
            raise ValueError('请求电流超过 PDO 能力上限 %.0fmA' % (imax * 1000))
    if target is not None:
        _finite(target, '目标电压')
    ok, error = pd._ensure_pdm_ready(target_voltage=target)
    if ok is not True:
        return _failed(error or 'PD 请求前协商失败')
    if original is not None:
        selected = _variable_pdo(pd._pdos, pos, target, current, original)
        ok, mv, ma, code = pd._drv.request_pps(selected['pos'], voltage, current)
        pdo_type = selected['type']
    elif target is not None:
        fixed = [p for p in pd._pdos if p.get('type', 'Fixed') in ('Fixed', 'EPR')
                 and (p.get('vmin') if p.get('vmin') is not None else p.get('vmax')) == target]
        if not fixed:
            raise ValueError('重新协商后所选固定电压 PDO 已不可用，请重新选择档位')
        selected = max(fixed, key=lambda p: _finite(p.get('imax', 0), 'PDO 最大电流'))
        imax = selected.get('imax')
        if imax is not None and (imax <= 0 or current > imax * 1000 + 1e-6):
            raise ValueError('重新协商后请求电流超过 PDO 能力上限 %.0fmA' % (imax * 1000))
        selected_pos = _integer(selected.get('pos'), 'PDO pos', 1, 255)
        ok, mv, ma = pd._request_fixed_auto(target, selected_pos, current)
        code, pdo_type = None, selected.get('type', 'Fixed')
    else:
        return _failed('所选 PDO 不在当前能力列表中，请先协商并选择档位')
    if ok is not True:
        return _failed('PD %s 电压请求失败%s' % (
            pdo_type, '，设备错误码 %s' % code if code is not None else ''), 400,
            mv=mv, ma=ma, em=pd._last_em)
    _finite(mv, 'PD 实际电压')
    _finite(ma, 'PD 实际电流')
    if mv <= 0 or ma < 0:
        raise ValueError('PD 电压请求返回无效电压或电流，输出未确认')
    pd._voltage = mv / 1000
    return {'ok': True, 'mv': mv, 'ma': ma, 'contract_ma': current,
            'em': pd._last_em, 'pdo_type': pdo_type}


@bp.route('/api/pd/status', methods=['GET'])
@_serial_operation('status')
def api_pd_status(data):
    mv, ma, error = st.engine.pd.get_status()
    if error:
        return _failed(error)
    return {'ok': True, 'mv': _finite(mv, 'KM003C 电压'), 'ma': _finite(ma, 'KM003C 电流')}


@bp.route('/api/pd/reset', methods=['POST'])
@_serial_operation('reset')
def api_pd_reset(data):
    ok, error = st.engine.pd.reset_checked()
    return {'ok': True} if ok is True else _failed(error or 'KM003C 复位未确认', 502)


@bp.route('/api/pd/measurement', methods=['GET'])
@_serial_operation('measurement')
def api_pd_measurement(data):
    measured = st.engine.pd.read_live_measurement()
    _finite(measured.get('voltage_v'), 'KM003C USB电压')
    return {'ok': True, 'measurement': measured}


@bp.route('/api/pd/cc/release', methods=['POST'])
@_serial_operation('cc_release')
def api_pd_cc_release(data):
    if set(data) - {'operation_id'}:
        raise ValueError('CC释放不接受测量门槛或协议参数')
    ok, error, evidence = st.engine.pd.release_cc_for_no_load()
    return ({'ok': True, 'evidence': evidence} if ok is True
            else _failed(error or 'KM003C CC释放未确认', 502))


@bp.route('/api/pd/protocol', methods=['POST'])
@_serial_operation('protocol')
def api_pd_set_protocol(data):
    protocol = data.get('protocol', 'pd')
    if protocol not in ('pd', 'qc', 'ufcs', 'fcp', 'scp', 'afc'):
        raise ValueError('protocol 必须为 pd/qc/ufcs/fcp/scp/afc')
    ok, info = st.engine.pd.set_protocol(protocol)
    if ok is not True:
        return _failed(info or 'KM003C 协议切换失败', info=info,
                       protocol=st.engine.pd.current_protocol)
    return {'ok': True, 'info': info, 'protocol': st.engine.pd.current_protocol}


@bp.route('/api/pd/protocol', methods=['GET'])
def api_pd_get_protocol():
    pd = getattr(st.engine, 'pd', None)
    if pd is None:
        return jsonify(protocol=None, ok=False, code='not_configured', error=_PD_NOT_CONFIGURED), 400
    return jsonify({'protocol': pd.current_protocol})


def _voltage_result(result):
    actual, error = result[:2]
    if error:
        return _failed(error, actual_mv=actual)
    return {'ok': True, 'actual_mv': _finite(actual, 'KM003C 实际电压')}


@bp.route('/api/qc/request', methods=['POST'])
@_serial_operation('qc_request')
def api_qc_request(data):
    voltage = _integer(data.get('voltage', 5), 'QC 电压', 5, 20)
    if voltage not in (5, 9, 12, 20):
        raise ValueError('QC 电压仅支持 5/9/12/20V')
    return _voltage_result(st.engine.pd.set_voltage_qc(voltage))


@bp.route('/api/qc3/set', methods=['POST'])
@_serial_operation('qc3_set')
def api_qc3_set(data):
    voltage = _integer(data.get('voltage_mv', 5000), 'QC3 电压(mV)', 3600, 20000)
    if voltage % 200:
        raise ValueError('QC3 电压必须是 200mV 的整数倍')
    return _voltage_result(st.engine.pd.set_voltage_qc3(voltage))


@bp.route('/api/qc3/inc', methods=['POST'])
@_serial_operation('qc3_inc')
def api_qc3_inc(data):
    step = _integer(data.get('step', 1), 'step', 1, 100)
    return _voltage_result(st.engine.pd.qc3_inc(step))


@bp.route('/api/qc3/dec', methods=['POST'])
@_serial_operation('qc3_dec')
def api_qc3_dec(data):
    step = _integer(data.get('step', 1), 'step', 1, 100)
    return _voltage_result(st.engine.pd.qc3_dec(step))


@bp.route('/api/ufcs/pdo', methods=['GET'])
@_serial_operation('ufcs_pdo')
def api_ufcs_pdo(data):
    pdo, error, total_power = st.engine.pd.get_ufcs_pdo()
    if error:
        return _failed(error)
    if not pdo:
        return _failed('KM003C 未返回有效 UFCS 能力列表')
    return {'ok': True, 'pdo': pdo, 'total_power': _finite(total_power, 'UFCS 总功率')}


@bp.route('/api/ufcs/request', methods=['POST'])
@_serial_operation('ufcs_request')
def api_ufcs_request(data):
    pos = _integer(data.get('pos', 1), 'UFCS pos', 1, 255)
    voltage = _integer(data.get('volt_mv', 5000), 'UFCS 电压(mV)', 1, 48000)
    current = _integer(data.get('cur_ma', 3000), 'UFCS 电流(mA)', 1, 10000)
    return _voltage_result(st.engine.pd.set_voltage_ufcs(pos, voltage, current))


def _private_request(protocol, data):
    voltage = _integer(data.get('voltage', 9), '%s 电压' % protocol.upper(), 5, 12)
    if voltage not in (5, 9, 12):
        raise ValueError('%s 电压仅支持 5/9/12V' % protocol.upper())
    actual, error, raw = getattr(st.engine.pd, 'set_voltage_' + protocol)(voltage)
    if error:
        return _failed(error, raw=raw)
    return {'ok': True, 'voltage': round(_finite(actual, 'KM003C 实际电压') / 1000, 2), 'raw': raw}


@bp.route('/api/fcp/request', methods=['POST'])
@_serial_operation('fcp_request')
def api_fcp_request(data):
    return _private_request('fcp', data)


@bp.route('/api/afc/request', methods=['POST'])
@_serial_operation('afc_request')
def api_afc_request(data):
    return _private_request('afc', data)


@bp.route('/api/scp/request', methods=['POST'])
@_serial_operation('scp_request')
def api_scp_request(data):
    voltage = _integer(data.get('volt_mv', 9000), 'SCP 电压(mV)', 1, 20000)
    current = _integer(data.get('cur_ma', 2000), 'SCP 电流(mA)', 1, 10000)
    actual, error, raw = st.engine.pd.set_voltage_scp(voltage, current)
    if error:
        return _failed(error, raw=raw)
    return {'ok': True, 'volt_mv': _finite(actual, 'KM003C 实际电压'), 'cur_ma': current, 'raw': raw}


@bp.route('/api/pd/detect', methods=['POST'])
@_serial_operation('detect')
def api_pd_detect(data):
    protocols, details, error = st.engine.pd.detect_protocols()
    if error:
        return _failed(error, protocols=protocols, details=details)
    return {'ok': True, 'protocols': protocols, 'details': details}
