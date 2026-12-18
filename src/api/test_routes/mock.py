"""Mock HTTP adapter."""
import os, time, random, datetime
from flask import request, jsonify
from src.services.runtime import state as st
from .common import bp


@bp.route('/api/mock', methods=['POST'])
def api_mock():
    """生成模拟效率数据"""
    if st.test_running:
        return jsonify({'ok': False, 'error': '无法在测试运行期间生成模拟数据'}), 409
    data = request.get_json(silent=True) or {}
    vf_groups_raw = data.get('vf_groups', [])
    pd_v_list = data.get('pd_v_list', [None])
    use_pd = any(v is not None for v in pd_v_list)
    if not vf_groups_raw:
        vf_groups_raw = [[1, 90, 60], [2, 115, 60], [3, 230, 50], [4, 264, 50]]
    # 修复93: 清空改持锁 clear (原整表重绑与采集线程 append 竞态, 静默丢数据)
    with st._records_lock:
        st.test_records.clear()
    n = 0
    valid_groups = st.parse_vf_groups(vf_groups_raw)
    pd_currents = st.parse_pd_currents(data.get('pd_currents', {}))
    default_cur = [0.5, 1.0, 1.5, 2.0, 2.5]
    total_mock = len(valid_groups) * (sum(len(pd_currents.get(pv, default_cur)) for pv in pd_v_list) if use_pd else len(pd_v_list) * len(default_cur))
    for grp_no, v, f in valid_groups:
        for pd_v in pd_v_list:
            if use_pd and pd_v is not None:
                cur_list = pd_currents.get(pd_v, default_cur)
            else:
                cur_list = default_cur
            for cur in cur_list:
                n += 1
                max_cur = max(cur_list) if cur_list else 2.5
                load_pct = cur / max_cur if max_cur > 0 else 0
                if load_pct <= 0.2:
                    base_eff = 82 + load_pct * 50
                elif load_pct <= 0.5:
                    base_eff = 92 + (load_pct - 0.2) * 10
                else:
                    base_eff = 93 - (load_pct - 0.5) * 3
                v_factor = (v - 90) * 0.005
                if use_pd and pd_v is not None:
                    pd_factor = -(pd_v - 5) * 0.05
                else:
                    pd_factor = 0
                eff = base_eff + v_factor + pd_factor + random.uniform(-0.3, 0.3)
                eff = min(max(eff, 78), 96)
                vout_coeff = 0.98 + cur * 0.004
                if use_pd and pd_v is not None:
                    vout = pd_v * vout_coeff
                    pin = (pd_v * cur) / (eff / 100)
                else:
                    if v <= 115:
                        vout = 5.0 * vout_coeff
                    else:
                        vout = 20.0 * vout_coeff
                    pin = (5.0 * cur) / (eff / 100)
                pout = vout * cur
                record = {
                    'n': n, 'ac_v': v, 'ac_f': f, 'pd_v': pd_v,
                    'cur': cur, 'pin': round(pin, 4), 'vout': round(vout, 4),
                    'iout': cur, 'pout': round(pout, 4), 'eff': round(eff, 2),
                    'thd': round(random.uniform(2, 8), 2),
                    'pf': round(random.uniform(0.85, 0.99), 3),
                }
                with st._records_lock:
                    st.test_records.append(record)
                st._broadcast({'event': 'data', 'data': record})
                st._broadcast({'event': 'progress', 'data': {'n': n, 'total': total_mock}})
                time.sleep(0.02)
    with st._records_lock:
        last = st.test_records[-1] if st.test_records else {}
    st.latest_meas = {
        'pin': '%.3f' % last.get('pin', 0),
        'vout': '%.3f' % last.get('vout', 0),
        'iout': '%.3f' % last.get('iout', 0),
        'pout': '%.3f' % last.get('pout', 0),
        'eff': '%.2f' % last.get('eff', 0),
        'thd': '%.2f' % last.get('thd', 0) if last.get('thd') is not None else '--',
        'pf': '%.3f' % last.get('pf', 0) if last.get('pf') is not None else '--',
    }
    st._broadcast({'event': 'done', 'data': {'errors': 0}})
    with st._records_lock:
        final_count = len(st.test_records)
    return jsonify({'ok': True, 'count': final_count})


def _gen_placeholder_screenshot(subdir, idx):
    """在 screenshots/<subdir>/ 下生成一张随机噪点 BMP 截图"""
    from src.runtime_paths import data_path
    shot_dir = data_path('screenshots', subdir, legacy=os.path.join(st._BASE, 'screenshots', subdir))
    os.makedirs(shot_dir, exist_ok=True)
    shot_path = os.path.join(shot_dir, 'mock_%s_%d.bmp' % (subdir, idx))
    w, h = 640, 480
    import struct, math
    row_size = (w * 3 + 3) // 4 * 4
    pixel_data_size = row_size * h
    file_size = 54 + pixel_data_size
    header = struct.pack('<2sIHHI', b'BM', file_size, 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 24, 0, pixel_data_size, 0, 0, 0, 0)
    pixels = bytearray(os.urandom(pixel_data_size))
    colors = [(0, 255, 255), (255, 0, 255), (0, 255, 0)]
    for ch_idx, color in enumerate(colors):
        base_y = 120 + ch_idx * 120
        amp = 30 + (idx + ch_idx) % 25
        phase = (idx + ch_idx) * 0.4
        for x in range(w):
            y = int(base_y + amp * math.sin(x * 0.05 + phase))
            if 0 <= y < h:
                off = y * row_size + x * 3
                pixels[off] = color[0]
                pixels[off + 1] = color[1]
                pixels[off + 2] = color[2]
    tmp = shot_path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(header + info + bytes(pixels))
    os.replace(tmp, shot_path)
    return shot_path


@bp.route('/api/mock/all', methods=['POST'])
def api_mock_all():
    """生成所有 9 类测试的模拟数据"""
    total = 0

    # ---- 1. 效率测试 ----
    with st._records_lock:
        st.test_records.clear()
    n = 0
    default_cur = [0.5, 1.0, 1.5, 2.0, 2.5]
    for v, f in [(90, 60), (115, 60), (230, 50), (264, 50)]:
        for cur in default_cur:
            n += 1
            load_pct = cur / 2.5
            if load_pct <= 0.2: eff = 82 + load_pct * 50
            elif load_pct <= 0.5: eff = 92 + (load_pct - 0.2) * 10
            else: eff = 93 - (load_pct - 0.5) * 3
            eff = min(max(eff + random.uniform(-0.3, 0.3), 78), 96)
            vout = 5.0 * (0.98 + cur * 0.004)
            pin = (5 * cur) / (eff / 100)
            record = {
                'n': n, 'ac_v': v, 'ac_f': f, 'pd_v': None,
                'cur': cur, 'pin': round(pin, 4), 'vout': round(vout, 4),
                'iout': cur, 'pout': round(vout * cur, 4), 'eff': round(eff, 2),
                'thd': round(random.uniform(2, 8), 2), 'pf': round(random.uniform(0.85, 0.99), 3),
            }
            with st._records_lock:
                st.test_records.append(record)
    total += n

    # ---- 2. 纹波测试 ----
    with st._ripple_lock:
        st.ripple_records.clear()
    for ni, (v, f) in enumerate([(90, 60), (230, 50)], 1):
        for ci, cur in enumerate([0.0, 1.25, 2.50, 3.75, 5.0], 1):
            record = {
                'n': (ni - 1) * 5 + ci, 'ac_v': v, 'ac_f': f, 'pd_v': None,
                'cur': cur, 'vout': round(5.0 * (0.98 + cur * 0.004), 4),
                'vpp': round(random.uniform(0.01, 0.08), 4),
                'vrms': round(random.uniform(0.003, 0.025), 4),
                'freq': round(random.uniform(95, 999), 1),
                'v_load': round(5.0 * (0.98 + cur * 0.002), 4),
                'i_load': round(cur * (0.99 + random.uniform(0, 0.01)), 4),
                'auto_vdiv': '50mV/div', 'screenshot': _gen_placeholder_screenshot('ripple', (ni - 1) * 5 + ci),
                'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
            }
            with st._ripple_lock:
                st.ripple_records.append(record)
    total += len(st.ripple_records)

    # ---- 3. 动态响应测试 ----
    with st._dynamic_lock:
        st.dynamic_records.clear()
    for ni, (v, f) in enumerate([(90, 60), (230, 50)], 1):
        for ci, (lo, hi) in enumerate([(0.5, 2.5), (1.0, 4.0), (0.5, 4.0)], 1):
            record = {
                'n': (ni - 1) * 3 + ci, 'ac_v': v, 'ac_f': f, 'pd_v': None,
                'mode': '适配器', 'cur_low': lo, 'cur_high': hi,
                'freq_hz': 100, 'duty_pct': 50, 'slew': 0.5,
                'vout': round(5.0 * (0.98 + hi * 0.004), 4),
                'vpp': round(random.uniform(0.15, 0.35), 4),
                'vmax': round(5.0 + random.uniform(0.05, 0.15), 4),
                'vmin': round(5.0 - random.uniform(0.05, 0.15), 4),
                'recovery_time': None,
                'screenshot': _gen_placeholder_screenshot('dynamic', (ni - 1) * 3 + ci),
                'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
            }
            with st._dynamic_lock:
                st.dynamic_records.append(record)
    total += len(st.dynamic_records)

    # ---- 4. 过流点测试 ----
    with st._ocp_lock:
        st.ocp_records.clear()
    for ni, (v, f) in enumerate([(90, 60), (115, 60), (230, 50), (264, 50)], 1):
        record = {
            'n': ni, 'ac_v': v, 'ac_f': f, 'pd_v': None,
            'mode': '适配器', 'start_current': 0.0,
            'step_current': 0.5, 'max_current': 10.0,
            'v_no_load': 5.0, 'drop_threshold': 4.5,
            'ocp_current': round(random.uniform(6.0, 8.5), 2),
            'ocp_voltage': round(random.uniform(0.5, 1.5), 2),
            'confirmed': True,
            'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
        }
        with st._ocp_lock:
            st.ocp_records.append(record)
    total += len(st.ocp_records)

    # ---- 5. 短路保护 ----
    with st._short_lock:
        st.short_records.clear()
    loads = [('空载到短路', 0.0), ('半载到短路', 2.5), ('满载到短路', 5.0)]
    for ni, (label, cur) in enumerate(loads, 1):
        record = {
            'n': ni, 'mode': '适配器', 'ac_v': 264, 'ac_f': 50, 'pd_v': None,
            'type': label, 'pre_current': cur,
            'v_base': round(5.0 * (0.98 + cur * 0.004), 4),
            'v_drop': round(random.uniform(0.01, 0.3), 3),
            'protected': True, 'recovery_time': round(random.uniform(0.01, 0.15), 3),
            'screenshot': _gen_placeholder_screenshot('short', ni),
            'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
        }
        with st._short_lock:
            st.short_records.append(record)
    total += len(st.short_records)

    # ---- 6. 原边 Vds ----
    with st._primary_vds_lock:
        st.primary_vds_records.clear()
    for ni, (label, cur) in enumerate(loads, 1):
        record = {
            'n': ni, 'mode': '适配器', 'ac_v': 264, 'ac_f': 50, 'pd_v': None,
            'type': label, 'load_current': cur,
            'scale': 200.0, 'trig_level': round(250 + random.uniform(0, 30), 1),
            'vmax_pre': round(280 + random.uniform(0, 20), 2),
            'vmax': round(280 + random.uniform(0, 15), 2),
            'triggered': True, 'screenshot': _gen_placeholder_screenshot('vds', ni),
            'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
        }
        with st._primary_vds_lock:
            st.primary_vds_records.append(record)
    total += len(st.primary_vds_records)

    # ---- 7. 副边 Vds ----
    with st._secondary_vds_lock:
        st.secondary_vds_records.clear()
    for ni, (label, cur) in enumerate(loads, 1):
        record = {
            'n': ni, 'mode': '适配器', 'ac_v': 264, 'ac_f': 50, 'pd_v': None,
            'type': label, 'load_current': cur,
            'scale': 20.0, 'trig_level': round(25 + random.uniform(0, 5), 1),
            'vmax_pre': round(32 + random.uniform(0, 5), 2),
            'vmax': round(30 + random.uniform(0, 3), 2),
            'triggered': True, 'screenshot': _gen_placeholder_screenshot('vds', ni + 100),
            'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
        }
        with st._secondary_vds_lock:
            st.secondary_vds_records.append(record)
    total += len(st.secondary_vds_records)

    # ---- 8. ZVS 波形 ----
    with st._zvs_lock:
        st.zvs_records.clear()
    for ni, (ac_g, note) in enumerate([((115, 60), 'ZVS禁用'), ((230, 50), 'ZVS启用')], 1):
        for ci, (label, cur) in enumerate(loads, 1):
            nidx = (ni - 1) * 3 + ci
            record = {
                'n': nidx, 'mode': '适配器',
                'ac_v': ac_g[0], 'ac_f': ac_g[1], 'note': note, 'pd_v': None,
                'type': label, 'load_current': cur,
                'ch1_label': '原边Vds', 'ch1_vmax': round(280 + random.uniform(0, 15), 2),
                'ch2_label': '副边整流Vds', 'ch2_vmax': round(30 + random.uniform(0, 3), 2),
                'ch3_label': '副边整流Vgs', 'ch3_vmax': round(10 + random.uniform(0, 2), 2),
                'screenshot': _gen_placeholder_screenshot('zvs', nidx),
                'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
            }
            with st._zvs_lock:
                st.zvs_records.append(record)
    total += len(st.zvs_records)

    # ---- 9. CS 波形 ----
    with st._cs_lock:
        st.cs_records.clear()
    for ni, (v, f) in enumerate([(90, 60), (264, 50)], 1):
        for ci, (label, cur) in enumerate(loads, 1):
            nidx = (ni - 1) * 3 + ci
            record = {
                'n': nidx, 'mode': '适配器',
                'ac_v': v, 'ac_f': f, 'pd_v': None,
                'type': label, 'load_current': cur,
                'scale': 0.2,
                'vmax': round(random.uniform(0.3, 0.8), 4),
                'screenshot': _gen_placeholder_screenshot('cs', nidx),
                'timestamp': datetime.datetime.now().strftime('%H:%M:%S'),
            }
            with st._cs_lock:
                st.cs_records.append(record)
    total += len(st.cs_records)

    return jsonify({
        'ok': True, 'count': total,
        'ripple': len(st.ripple_records),
        'dynamic': len(st.dynamic_records), 'ocp': len(st.ocp_records),
        'short': len(st.short_records), 'vds': len(st.primary_vds_records),
        'zvs': len(st.zvs_records), 'cs': len(st.cs_records),
    })

