# -*- coding: utf-8 -*-
"""设备连接管理 Blueprint"""
import traceback
from pathlib import Path
from flask import Blueprint, request, jsonify

from src.services.runtime import state as st
from src.services.instruments import InstrumentService
from src.utils.logger import log as _log
from src.api.manual_access import install_manual_access

bp = Blueprint('connect', __name__)
install_manual_access(bp)


def _channel_devices():
    devices = {}
    for channel in getattr(st.engine, 'output_channels', {}).values():
        for role in ('load', 'pd'):
            if channel.get(role + '_device'):
                devices[channel[role + '_device']] = channel.get(role)
    return devices


def _serial_aliases(port):
    # Devices without a USB serial number share one by-id alias. Prefer their
    # physical USB path; keep serial-number based aliases first for other devices.
    folders = ('by-id', 'by-path') if getattr(port, 'serial_number', None) else ('by-path', 'by-id')
    result = []
    for folder in folders:
        root = Path('/dev/serial') / folder
        if root.is_dir():
            result.extend(str(path) for path in sorted(root.iterdir()) if str(path.resolve()) == port.device)
    return result


def _saved_serial_bindings():
    config = getattr(st, '_saved_config', None) or {}
    bindings = config.get('instrument_ports')
    return dict(bindings) if isinstance(bindings, dict) else {}


@bp.route('/api/serial/ports', methods=['GET'])
def api_serial_ports():
    from serial.tools import list_ports
    ports = []
    for port in list_ports.comports():
        ports.append({key: getattr(port, key, None) for key in
                      ('device', 'description', 'hwid', 'serial_number', 'vid', 'pid', 'location')})
        ports[-1]['stable_paths'] = _serial_aliases(port)
    return jsonify({'ok': True, 'ports': ports, 'bindings': _saved_serial_bindings()})


def _save_binding(name, port):
    if not port:
        return
    from src.api.bp_config import _config_lock
    with _config_lock:
        config = dict(st._saved_config or {})
        bindings = _saved_serial_bindings()
        bindings[name] = port
        config['instrument_ports'] = bindings
        st._save_config(config)
        st.engine.serial_port_bindings = bindings


@bp.route('/api/connect', methods=['POST'])
def api_connect():
    # 测试/报告会话运行中禁止连接/断开设备 (防止中断正在进行的测试, P0-G)
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 禁止连接/断开设备'}), 409
    data = request.get_json(silent=True) or {}
    dev_name = InstrumentService.canonical_device(data.get('device', ''))
    port = data.get('port', '')
    if not isinstance(port, str) or len(port) > 1024 or '\x00' in port:
        return jsonify({'ok': False, 'error': 'Invalid serial port'}), 400
    with st._conn_lock:
        configured = getattr(st.engine, 'configured_devices', None)
        slot = 'SiglentSDS' if dev_name == 'Scope' else dev_name
        if (isinstance(configured, frozenset) and dev_name and slot not in configured
                and (dev_name in InstrumentService.DEVICE_ATTRIBUTES or dev_name in _channel_devices())
                and dev_name not in ('TekMDO34', 'TekMDO3024', 'TekMSO44')):
            return jsonify({'ok': False, 'code': 'not_configured',
                            'error': '仪器未配置: %s' % dev_name}), 400
        st.engine.serial_port_bindings = _saved_serial_bindings()
        if not dev_name:
            # 先停后台测量: 避免测量循环与连接流程同时操作仪器句柄
            # (主链路已 WinUSB 直调无全局锁, 仍保持先停测量避免命令交错)
            st._stop_meas()
            results = st.engine.connect_all()
            if isinstance(configured, frozenset) and not results:
                return jsonify({'ok': False, 'code': 'not_configured',
                                'error': '没有配置可批量连接的仪器'}), 400
            # 示波器注册名 SiglentSDS 映射为 UI 键 Scope (与 dev_status 一致),
            # 保证前端设备网格能正确更新示波器状态
            mapped_results = []
            for nm, ok, info in results:
                key = 'Scope' if nm == 'SiglentSDS' else nm
                st.dev_status[key] = ok
                if nm == 'KM003C':
                    st.pd_connected = ok
                    st.pd_port = st.engine.pd.port if ok else ''
                if nm == 'SiglentSDS':
                    st.scope_connected = ok
                mapped_results.append((key, ok, info))
            results = mapped_results
            all_ok = all(r[1] for r in results)
            st._start_meas_if_ready()
            return jsonify({'ok': all_ok, 'results': [{'name': n, 'ok': o, 'info': i} for n, o, i in results]})
        if dev_name in _channel_devices() or dev_name in ('KM003C', 'SHX'):
            port = data.get('port', '')
            try:
                st._stop_meas()
                ok, info = st.engine.connect_one(dev_name, port=port or None)
                st.dev_status[dev_name] = ok
                if ok:
                    _save_binding(dev_name, port)
                if dev_name == 'KM003C':
                    st.pd_connected = ok
                    st.pd_port = st.engine.pd.port if ok else ''
                st._start_meas_if_ready()
                return jsonify({'ok': ok, 'info': info})
            except Exception as e:
                st.dev_status[dev_name] = False
                _log("API: KM003C 连接异常: %s\n%s" % (e, traceback.format_exc()))
                return jsonify({'ok': False, 'error': '设备连接失败，请查看服务器日志'}), 500
        dev_map = {'IT7324': st.engine.ac, 'Chroma66205': st.engine.pwr,
                   'SDM3065X': st.engine.dmm, 'IT8514B+': st.engine.load,
                   'SHX': st.engine.temp_meter,
                   'Scope': st.engine.scope,
                   'TekMDO34': getattr(st.engine, 'scope_tek_mdo34', getattr(st.engine, 'scope_tek', None)),
                   'TekMDO3024': getattr(st.engine, 'scope_tek_mdo3024', None),
                   'TekMSO44': getattr(st.engine, 'scope_tek_mso44', None),
                   'SmartPlug': st.engine.plug}   # 修复166续94: 未配置时为 None → 走未知设备 400
        dev = dev_map.get(dev_name)
        if dev_name in ('TekMDO34', 'TekMDO3024', 'TekMSO44') and dev is None:
            suffix = dev_name.removeprefix('Tek')
            return jsonify({'ok': False, 'code': 'not_configured',
                            'error': '泰克 %s 未配置，请设置 POWERTEST_TEK_%s_IP' % (suffix, suffix)}), 400
        if not dev:
            return jsonify({'ok': False, 'error': '未知设备: %s' % dev_name}), 400
        try:
            st._stop_meas()
            ok, info = st.engine.connect_one(dev_name)
            st.dev_status[dev_name] = ok
            if dev_name == 'Scope':
                st.scope_connected = ok
            st._start_meas_if_ready()
            return jsonify({'ok': ok, 'info': info})
        except Exception as e:
            st.dev_status[dev_name] = False
            _log("API error in bp_connect: %s" % e)
            return jsonify({'ok': False, 'error': '设备连接失败，请查看服务器日志'}), 500


def _disconnect_snapshot():
    """Driver memory only: unknown flags are never assumed disconnected."""
    missing = object()
    devices = {}
    attributes = {'IT7324': 'ac', 'Chroma66205': 'pwr', 'SDM3065X': 'dmm',
                  'IT8514B+': 'load', 'KM003C': 'pd', 'Scope': 'scope',
                  'SHX': 'temp_meter', 'SmartPlug': 'plug'}
    for name, attr in (('TekMDO34', 'scope_tek_mdo34'),
                       ('TekMDO3024', 'scope_tek_mdo3024'), ('TekMSO44', 'scope_tek_mso44')):
        if hasattr(st.engine, attr):
            attributes[name] = attr
        elif name == 'TekMDO34' and hasattr(st.engine, 'scope_tek'):
            attributes[name] = 'scope_tek'
    channel_devices = _channel_devices()
    for name in channel_devices:
        attributes.setdefault(name, None)
    for name, attribute in attributes.items():
        row = {'connected': None, 'cleanup_pending': False}
        device = channel_devices[name] if name in channel_devices else getattr(st.engine, attribute, missing)
        if device is None:
            row['connected'] = False  # Explicitly unconfigured, not missing state.
        elif device is not missing:
            try:
                flags = [value for value in (getattr(device, '_connected', None),
                                              getattr(device, 'connected', None))
                         if isinstance(value, bool)]
                row['connected'] = any(flags) if flags else None
                for owner in (device, getattr(device, '_drv', None)):
                    thread = getattr(owner, '_close_thread', None)
                    if thread is not None:
                        alive = getattr(thread, 'is_alive', None)
                        row['cleanup_pending'] |= bool(alive()) if callable(alive) else True
            except Exception as exc:
                row['connected'] = None
                row['error'] = '断开状态读取异常: %s: %s' % (type(exc).__name__, exc)
        devices[name] = row
    return devices


def _disconnect_confirmation(result):
    if result is True:
        return True, None
    if hasattr(result, 'ok'):
        if result.ok is True:
            return True, None
        return False, getattr(result, 'message', None) or '驱动未确认断开收尾成功'
    if isinstance(result, tuple) and result and result[0] is False:
        return False, str(result[1]) if len(result) > 1 else '驱动拒绝断开'
    if result is False:
        return False, '驱动关闭或重连线程收尾未全部完成'
    return False, '设备连接管理未返回有效的断开确认'


@bp.route('/api/disconnect', methods=['POST'])
def api_disconnect():
    # 测试/报告会话运行中禁止连接/断开设备 (防止中断正在进行的测试, P0-G)
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 禁止连接/断开设备'}), 409
    with st._conn_lock:
        st._stop_meas()
        previous = dict(st.dev_status)
        previous_pd = st.pd_connected
        previous_port = st.pd_port
        previous_scope = st.scope_connected
        try:
            confirmed, reason = _disconnect_confirmation(st.engine.disconnect_all())
        except Exception as exc:
            confirmed = False
            reason = '断开异常: %s: %s' % (type(exc).__name__, exc)
            _log('API bp_connect: %s' % reason)
        devices = _disconnect_snapshot()
        pending = [name for name, row in devices.items() if row['cleanup_pending']]
        connected = [name for name, row in devices.items() if row['connected'] is True]
        unknown = [name for name, row in devices.items() if row['connected'] is None]
        if not confirmed or pending or connected or unknown:
            for name, row in devices.items():
                if row['connected'] is not None and not row['cleanup_pending']:
                    st.dev_status[name] = row['connected']
                elif name in previous:
                    st.dev_status[name] = previous[name]
            pd = devices['KM003C']
            if pd['connected'] is not None and not pd['cleanup_pending']:
                st.pd_connected = pd['connected']
                st.pd_port = previous_port if pd['connected'] else ''
            else:
                st.pd_connected, st.pd_port = previous_pd, previous_port
            scope = devices['Scope']
            st.scope_connected = (scope['connected'] if scope['connected'] is not None
                                  and not scope['cleanup_pending'] else previous_scope)
            details = [reason] if reason else ['连接管理结果与驱动实际断开状态不一致']
            if connected:
                details.append('仍连接: ' + '、'.join(connected))
            if pending:
                details.append('关闭线程仍在收尾: ' + '、'.join(pending))
            if unknown:
                details.append('状态无法确认: ' + '、'.join(unknown))
            return jsonify({'ok': False, 'error': '设备断开未全部确认；' + '；'.join(details),
                            'devices': devices}), 502
        for k in st.dev_status:
            st.dev_status[k] = False
        st.pd_connected = False
        st.pd_port = ''
        st.scope_connected = False
    return jsonify({'ok': True, 'devices': devices})
