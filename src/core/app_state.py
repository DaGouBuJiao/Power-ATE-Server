# -*- coding: utf-8 -*-
"""
共享状态层 (app_state)
=====================
集中存放所有可变全局状态、锁、回调函数、辅助函数。

约定:
  - 可重绑定全局 (test_records / test_running / dev_status / pd_connected /
    pd_port / ac_output_on / load_output_on / latest_meas / _saved_config /
    ripple_records / dynamic_records / ocp_records) 必须通过 ``st.<name>``
    读写, 不能用 ``from app_state import <name>``, 否则重绑定后其他模块
    仍引用旧对象。
  - 锁 (_records_lock / _conn_lock / _test_lock / _sse_clients_lock /
    _ripple_lock / _dynamic_lock / _ocp_lock) 创建后不重绑定, 可直接引用。
  - 辅助函数 (parse_vf_groups / parse_pd_currents / build_efficiency_csv)
    供 main.py 及各 Blueprint 复用, 消除重复逻辑。
"""

import os, sys, json, time, threading
import copy
import weakref
from src.domain.test_types import TEST_TYPES, BY_ID, normalize_test_type
from src.runtime_paths import config_path, data_path, state_path, log_path, ensure_parent
from datetime import datetime  # 备份文件名微秒时间戳 (time.strftime 在 Windows 不支持 %f)

# 记录列表上限 (防止长期运行内存/备份无限增长)
MAX_RECORDS = 10000
# 修复165: 老化采样上限单独放开 — 1条/s 下 10000 条仅 2.78h, 远小于老化
# 最长 24h (86400 条); 默认上限会导致测试中段开始丢最早的采样记录 (用户:
# "采样记录记到9999/10000条后出问题"). 100000 条 ≈ 27.8h, 覆盖 24h 上限
# 并留余量; 单条 ~300B, 内存约 30MB, 局域网批量加载可接受。
AGING_MAX_RECORDS = 100000


def _trim_records(records_list, max_len=MAX_RECORDS):
    """当列表超过 max_len 时裁剪最旧的记录 (保留最后 max_len 条)"""
    if len(records_list) > max_len:
        del records_list[:len(records_list) - max_len]

# ============================================================
# 路径计算
# ============================================================
if getattr(sys, 'frozen', False):
    # 打包环境: 资源在 _MEIPASS (PyInstaller 6.x 可能在 _internal 子目录)
    _BASE = sys._MEIPASS
    if not os.path.exists(os.path.join(_BASE, 'templates')):
        _internal_dir = os.path.join(_BASE, '_internal')
        if os.path.isdir(_internal_dir):
            _BASE = _internal_dir
    _RES_DIR = _BASE
else:
    # 开发环境: app_state.py 在 src/core/, 工程根是 src 的父目录
    _THIS = os.path.dirname(os.path.abspath(__file__))   # src/core
    _SRC = os.path.dirname(_THIS)                         # src
    _BASE = os.path.dirname(_SRC)                         # 工程根
    _RES_DIR = os.path.join(_SRC, 'report')

# 可写文件路径 (配置 / 备份 / 日志)
_config_path = config_path('config.json', legacy=os.path.join(_BASE, 'config.json'))
_records_backup_path = data_path('records_backup.json', legacy=os.path.join(_BASE, 'records_backup.json'))
_access_log_path = log_path('access.log', legacy=os.path.join(_BASE, 'access.log'))

# ============================================================
# 引擎实例
# ============================================================
# app_state 作为 core 的公开边界层, 将需跨层共享的常量一并导出,
# 使 src.api 无需直接 import src.core.test_engine (见 pyproject.toml import-linter 契约)。
# `as 同名` 是 Python 显式 re-export 惯用法, 告知 ruff 此导入供外部使用 (不报 F401)。
from src.core.test_engine import TestEngine, RIPPLE_SCOPE_CHANNEL as RIPPLE_SCOPE_CHANNEL
from src.core.testing.connections import apply_serial_port_bindings
engine = TestEngine()

# ============================================================
# 共享可变状态 (可重绑定, 必须通过 st.<name> 访问)
# ============================================================
test_records = []          # 效率测试记录
energy_efficiency_records = []  # 标准计划能效记录，与普通效率独立
_energy_efficiency_runs = {}  # task_id -> immutable standard/product/point provenance
test_running = False       # 测试运行标志
test_start_time = None    # 测试开始时间戳 (time.time(), 秒级)
dev_status = {             # 设备连接状态
    'IT7324': False, 'Chroma66205': False,
    'SDM3065X': False, 'IT8514B+': False, 'KM003C': False,
    **{name: False for i in range(2, 5) for name in (f'IT8512BG+_{i}', f'KM003C_{i}')},
    'Scope': False,        # 示波器 (SDS5034X)
    'TekMDO34': False,     # Optional diagnostic scope; never the test Scope.
    'TekMDO3024': False,
    'TekMSO44': False,
    'SHX': False,          # SH-X 多路温度测试仪
    'SmartPlug': False,    # 计量智能插座 = 台架总电源 (修复166续94, 未配置时恒 False)
}
pd_connected = False       # PD 诱骗器连接标志
pd_port = ''               # PD 诱骗器串口端口
ac_output_on = False       # AC 电源输出状态
load_output_on = False     # 电子负载输出状态
latest_meas = None         # 最新测量值 (格式化字符串 dict)
_saved_config = {}         # 已加载的配置 (供 /api/config/load 返回)
_env_warning_msg = ''       # Checked on explicit runtime start, not import.

# 示波器 (Siglent SDS5000X 系列, LAN/SCPI)
# IP 已固化在驱动默认值 (siglent_sds.py), 无用户可设置入口
scope_connected = False       # 示波器连接标志

# 三项新测试记录 (与 bp_new_tests 共享)
ripple_records = []
dynamic_records = []
ocp_records = []
short_power_records = []
harmonics_records = []
brown_records = []
cpscan_records = []         # 恒功率扫描测试记录

# 五项波形/保护测试记录 (短路/原边Vds/副边Vds/ZVS/CS)
short_records = []
primary_vds_records = []
secondary_vds_records = []
zvs_records = []
cs_records = []

# 自由组合测试记录 (用户自定义步骤序列)
freecombo_records = []

# 老化温度曲线测试记录 (SH-X 温度仪, 8通道采样)
aging_records = []

# AI 波形分析会话测试记录 (修复166: 捕获记录, 含截图/测量/判读)
waveform_records = []

# 变压器参数 (供 CS 章 B 值计算 B=Ipk*Lp/(Np*Ae); Lp=uH, Ae=mm^2, B=T)
transformer_params = {'lp_uh': None, 'np': None, 'ae_mm2': None}

_current_test_type = ''  # 追踪当前测试类型 ('efficiency', 'ripple', 'dynamic', etc.)

# 服务器模式标志 (通过 --server 启动时为 True)
# 影响: 导出 API 改为浏览器下载模式, 不启动 PyQt5 桌面 GUI
headless_server_mode = False

# ============================================================
# 锁 (创建后不重绑定)
# ============================================================
_records_lock = threading.Lock()      # 保护 test_records
_energy_efficiency_lock = threading.Lock()
_conn_lock = threading.Lock()         # 串口/设备连接互斥
_test_lock = threading.RLock()         # 保护 test_running 检查+设置 (TOCTOU); RLock: check_test_busy 可被持锁方调用 (bp_test._try_begin_test)
_sse_clients_lock = threading.Lock()  # 保护 _sse_clients 集合
_ripple_lock = threading.Lock()       # 保护 ripple_records
_dynamic_lock = threading.Lock()      # 保护 dynamic_records
_ocp_lock = threading.Lock()          # 保护 ocp_records
_short_power_lock = threading.Lock()
_harmonics_lock = threading.Lock()
_brown_lock = threading.Lock()
_cpscan_lock = threading.Lock()        # 保护 cpscan_records
_short_lock = threading.Lock()        # 保护 short_records
_primary_vds_lock = threading.Lock()  # 保护 primary_vds_records
_secondary_vds_lock = threading.Lock()# 保护 secondary_vds_records
_zvs_lock = threading.Lock()          # 保护 zvs_records
_cs_lock = threading.Lock()           # 保护 cs_records
_freecombo_lock = threading.Lock()    # 保护 freecombo_records
_aging_lock = threading.Lock()        # 保护 aging_records
_waveform_lock = threading.Lock()     # 保护 waveform_records (修复166)
_test_type_lock = threading.Lock()     # 保护 _current_test_type 读写


def check_test_busy():
    """统一测试互斥检查: 测试运行中即返回 True。
    供 API 层 (bp_control/bp_pd/bp_connect/bp_scope/bp_test) 复用。
    持 _test_lock 保证与 _try_begin_test 的"检查+设置"原子化 (TOCTOU)。"""
    with _test_lock:
        return test_running


# ============================================================
# SSE 广播
# ============================================================
_sse_clients = set()  # 每客户端独立 queue.Queue, 避免多标签页抢数据

_CRITICAL_SSE_TYPES = frozenset(('done', 'error', 'test_done', 'test_error'))
# 修复166续70 (#4): 溢出计数达阈值时下发 stale 事件, 前端整表重拉兜底
_SSE_STALE_THRESHOLD = 20
_sse_overflow_counts = {}
_sse_overflow_lock = threading.Lock()
_event_observers_lock = threading.Lock()
_event_observers = []


def add_event_observer(callback):
    """Register an application observer without starting a producer or device I/O.

    Observers must only enqueue work; slow persistence belongs to their consumer.
    Weak references let short-lived application factories release subscriptions.
    """
    reference = weakref.WeakMethod(callback) if getattr(callback, '__self__', None) is not None else weakref.ref(callback)
    with _event_observers_lock:
        if not any(item() == callback for item in _event_observers):
            _event_observers.append(reference)

    def unsubscribe():
        with _event_observers_lock:
            _event_observers[:] = [item for item in _event_observers if item() is not None and item() != callback]
    return unsubscribe


def _notify_event_observers(event):
    with _event_observers_lock:
        _event_observers[:] = [item for item in _event_observers if item() is not None]
        observers = tuple(item() for item in _event_observers)
    for observer in observers:
        if observer is not None:
            try:
                observer(event)
            except Exception:
                # An observer cannot break task completion or transport fanout.
                pass

def _broadcast(evt):
    from src.services.events import EventBus
    def websocket(event):
        try:
            from src.realtime.ws_server import ws_hub
            ws_hub.broadcast(event.get('event', ''), event.get('data', ''))
        except Exception:
            pass
        _notify_event_observers(event)
    EventBus(_sse_clients, _sse_clients_lock, _sse_overflow_counts,
             _sse_overflow_lock, _SSE_STALE_THRESHOLD, websocket).publish(evt)


# ============================================================
# 测试参数快照与多客户端同步 (共享前端架构)
# ============================================================
# 任一客户端启动测试时, 保存该测试类型的参数快照并通过 SSE 广播
# params_sync 事件, 其他客户端收到后刷新本地表单 (一个用户改动, 所有用户实时显示)。
_last_params_lock = threading.Lock()
_last_params = {}  # test_type -> {'ts': float, 'params': dict}


def sync_params(test_type, params):
    """保存测试参数快照并广播给所有客户端 (params_sync 事件)。
    params 为客户端提交的原始请求体, 前端各页面按字段名回填表单。"""
    test_type = _parameter_identity(test_type)
    snapshot = copy.deepcopy(params or {})
    with _last_params_lock:
        _last_params[test_type] = {'ts': time.time(), 'params': snapshot}
    _broadcast({'event': 'params_sync', 'data': {'test_type': test_type, 'params': copy.deepcopy(snapshot)}})


def _parameter_identity(test_type):
    # UI-only forms such as pdtest also have snapshots.
    try:
        return normalize_test_type(test_type)
    except ValueError:
        return test_type


def get_last_params(test_type):
    """返回最近一次该测试类型的参数快照, 无则返回 None。"""
    canonical = _parameter_identity(test_type)
    aliases = BY_ID[canonical].aliases if canonical in BY_ID else ()
    with _last_params_lock:
        entries = [_last_params[key] for key in (canonical, *aliases)
                   if key in _last_params]
        if not entries:
            return None
        entry = max(entries, key=lambda value: value.get('ts', 0))
        return copy.deepcopy(entry['params'])


# ============================================================
# 通用共享 UI 状态 (共享前端架构: 一个用户改动, 所有用户实时显示)
# ============================================================
# 与 params_sync (测试启动时快照) 不同, 本通道承载任意粒度的 UI 状态:
#   - 'route'            当前页面路由 (页面切换同步)
#   - 'params:<test_type>'  测试表单实时参数 (输入/勾选即同步, debounce 由前端控制)
# 冲突规则: 最后写入者生效 (LWW), 广播携带来源 client_id 供前端抑制自身回显。
_ui_state_lock = threading.Lock()
_ui_state = {}  # key -> {'ts': float, 'value': any, 'from': str}
_UI_STATE_MAX = 500  # 条目上限, 超出删除最旧 (防异常客户端灌入无限增长)


def set_ui_state(key, value, client_id=''):
    """保存共享 UI 状态并广播 ui_sync 事件给所有客户端。
    value 必须 JSON 可序列化 (前端 JSON.stringify 后提交)。"""
    with _ui_state_lock:
        if key not in _ui_state and len(_ui_state) >= _UI_STATE_MAX:
            # 容量上限: 删除最旧条目
            oldest = min(_ui_state.items(), key=lambda kv: kv[1]['ts'])[0]
            del _ui_state[oldest]
        _ui_state[key] = {'ts': time.time(), 'value': value, 'from': client_id or ''}
    _broadcast({'event': 'ui_sync',
                'data': {'key': key, 'value': value, 'from': client_id or ''}})


def get_ui_state():
    """返回全部共享 UI 状态 {key: value} (供新客户端挂载时恢复现场)。"""
    with _ui_state_lock:
        return {k: v['value'] for k, v in _ui_state.items()}


# ============================================================
# 已移除的用户控制权：仅保留旧扩展的无状态兼容入口
# ============================================================
# 认证后的请求由各业务服务接收；任务、手动操作、后台读取仍共用引擎锁。
# 旧字段不再读写，也不广播 ui_owner 事件。
_ui_owner_lock = threading.Lock()
_ui_owner = None


def get_ui_owner():
    """Deprecated compatibility: the product has no per-user control lease."""
    return None


def set_ui_owner(client_id, name=''):
    """Deprecated no-op; never acquire a user lease or change admission."""
    return None


def clear_ui_owner(client_id=''):
    """Deprecated idempotent no-op for clients predating lease removal."""
    return True


def is_ui_owner(client_id):
    """Deprecated compatibility predicate; does not create or acquire state."""
    return True

# ============================================================
# MJPEG 流并发控制 (示波器 SCPI 通道独占, 限制并发流数量)
# ============================================================
_scope_stream_count = 0
_scope_stream_lock = threading.Lock()
_SCOPE_STREAM_MAX = 1  # 最多 1 个并发 MJPEG 流

# ============================================================
# 辅助函数 (去重: 供 main.py / bp_export / bp_new_tests 复用)
# ============================================================
def parse_vf_groups(vf_groups_raw):
    """解析电压/频率组, 返回 [(组号, V, Hz), ...]
    输入格式: [[grp_no, v, f], ...] 或 [[v, f], ...]
    """
    result = []
    for i, item in enumerate(vf_groups_raw or []):
        try:
            if len(item) >= 3:
                result.append((i + 1, float(item[1]), float(item[2])))
            elif len(item) == 2:
                result.append((i + 1, float(item[0]), float(item[1])))
        except (ValueError, TypeError, IndexError):
            continue
    return result

def parse_pd_currents(pd_currents_raw):
    """解析 PD 电流配置, key 转 float (或 None)
    输入: {"5": [0.5, 1.0], "9": [1.0, 2.0], "null": [...]}
    输出: {5.0: [0.5, 1.0], 9.0: [1.0, 2.0], None: [...]}
    """
    result = {}
    if not isinstance(pd_currents_raw, dict):
        return result  # 修复93: list/标量输入不再 AttributeError
    for k, v in pd_currents_raw.items():
        try:
            if k in (None, 'null', '', 'None'):
                key = None
            else:
                key = float(k)
            result[key] = [float(c) for c in v]
        except (ValueError, TypeError):
            continue
    return result

def build_efficiency_csv(records):
    """Compatibility entry point for the shared efficiency export schema."""
    from src.report.efficiency_records import build_efficiency_csv as build
    return build(records)

# ============================================================
# 配置持久化
# ============================================================
def _load_config():
    """启动时从 _config_path 加载配置到 _saved_config, 并同步关键运行时变量"""
    global _saved_config, transformer_params
    try:
        if os.path.exists(_config_path):
            with open(_config_path, 'r', encoding='utf-8') as f:
                _saved_config = json.load(f)
    except Exception:
        _saved_config = {}
    bindings = _saved_config.get('instrument_ports')
    engine.serial_port_bindings = dict(bindings) if isinstance(bindings, dict) else {}
    apply_serial_port_bindings(engine)
    # 同步变压器参数到运行态 (供报告 CS 章 B 值计算)
    transformer_params = {
        'lp_uh': _saved_config.get('transformer_lp_uh'),
        'np': _saved_config.get('transformer_np'),
        'ae_mm2': _saved_config.get('transformer_ae_mm2'),
    }

def _save_config(config):
    """保存配置到 _config_path (原子写入), 并更新 _saved_config"""
    global _saved_config
    _saved_config = config
    try:
        ensure_parent(_config_path)
        tmp_path = '%s.tmp.%d.%d' % (_config_path, os.getpid(), threading.get_ident())
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, _config_path)
    except Exception:
        pass

# ============================================================
# --server 访问门禁密钥 (修复166续71 #5)
# ============================================================
# 密钥不放 config.json: 该文件受 git 跟踪, 入库即泄露局域网访问凭证。
# 与 .app.pid / .aging_run_id 同款, 用根目录独立文件 + .gitignore。
_server_auth_token_path = state_path('.server_auth_token', legacy=os.path.join(_BASE, '.server_auth_token'))
_server_auth_token_cache = None

def ensure_server_auth_token(required=False):
    """返回 --server 模式访问密钥; 首次调用生成并落盘, 重启复用。
    config.json 设 server_auth_disabled: true 时返回 ''(门禁关闭, 回退开关)。"""
    global _server_auth_token_cache
    if _server_auth_token_cache is not None and (not required or _server_auth_token_cache):
        return _server_auth_token_cache
    if _saved_config.get('server_auth_disabled') and not required:
        _server_auth_token_cache = ''
        return ''
    tok = ''
    try:
        if os.path.exists(_server_auth_token_path):
            with open(_server_auth_token_path, 'r', encoding='utf-8') as f:
                tok = f.read().strip()
    except Exception:
        tok = ''
    if not tok:
        import secrets
        tok = secrets.token_urlsafe(24)
        try:
            ensure_parent(_server_auth_token_path)
            fd = os.open(_server_auth_token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(tok)
        except FileExistsError:
            with open(_server_auth_token_path, encoding='utf-8') as f:
                tok = f.read().strip()
            if not tok:
                raise RuntimeError('Authentication token file is empty')
        except Exception:
            if required:
                raise  # Strict deployments fail closed if the credential cannot be stored.
    if required and os.name != 'nt':
        os.chmod(_server_auth_token_path, 0o600)
    _server_auth_token_cache = tok
    return tok

def get_server_auth_token():
    """读取门禁 token (启动时由 main() 预热; 未生成时返回 '')。"""
    return _server_auth_token_cache or ''

# ============================================================
# 访问日志
# ============================================================
def _log_access(action, detail=''):
    """记录用户操作到 access.log (自动轮转, 超过5MB归档到 .1)"""
    try:
        ensure_parent(_access_log_path)
        if os.path.exists(_access_log_path) and os.path.getsize(_access_log_path) > 5 * 1024 * 1024:
            os.replace(_access_log_path, _access_log_path + '.1')
        ts = time.strftime('%Y-%m-%d %H:%M:%S')
        line = '[%s] %s' % (ts, action)
        if detail:
            line += ' %s' % detail
        with open(_access_log_path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass

# ============================================================
# 自动备份
# ============================================================
_records_backup_lock = threading.RLock()
_records_backup_error = ''


def _auto_backup_records(allow_empty=False):
    """保存十三类记录的最近十次快照，返回实际写入是否成功。

    手动删除可以显式保存空快照，防止恢复时再次出现已删除的记录。
    测试结束的既有调用仍跳过全部为空的记录。
    """
    global _records_backup_error
    tmp_path = None
    _records_backup_lock.acquire()
    _records_backup_error = ''
    try:
        # 收集所有测试类型的当前记录
        with _records_lock:
            eff_copy = copy.deepcopy(test_records)
        with _energy_efficiency_lock:
            energy_copy = copy.deepcopy(energy_efficiency_records)
        with _ripple_lock:
            rip_copy = copy.deepcopy(ripple_records)
        with _dynamic_lock:
            dyn_copy = copy.deepcopy(dynamic_records)
        with _ocp_lock:
            ocp_copy = copy.deepcopy(ocp_records)
        with _cpscan_lock:
            cps_copy = copy.deepcopy(cpscan_records)
        with _short_lock:
            srt_copy = copy.deepcopy(short_records)
        with _primary_vds_lock:
            pvds_copy = copy.deepcopy(primary_vds_records)
        with _secondary_vds_lock:
            svds_copy = copy.deepcopy(secondary_vds_records)
        with _zvs_lock:
            zvs_copy = copy.deepcopy(zvs_records)
        with _cs_lock:
            cs_copy = copy.deepcopy(cs_records)
        with _freecombo_lock:
            fc_copy = copy.deepcopy(freecombo_records)
        with _aging_lock:
            aging_copy = copy.deepcopy(aging_records)
        with _waveform_lock:
            wf_copy = copy.deepcopy(waveform_records)
        with _short_power_lock:
            short_power_copy = copy.deepcopy(short_power_records)
        with _harmonics_lock:
            harmonics_copy = copy.deepcopy(harmonics_records)
        with _brown_lock:
            brown_copy = copy.deepcopy(brown_records)

        # 所有类型均为空则跳过
        total = len(eff_copy) + len(energy_copy) + len(rip_copy) + len(dyn_copy) + len(ocp_copy) + \
                len(cps_copy) + len(srt_copy) + len(pvds_copy) + len(svds_copy) + \
                len(zvs_copy) + len(cs_copy) + len(fc_copy) + len(aging_copy) + len(wf_copy) + \
                len(short_power_copy) + len(brown_copy) + len(harmonics_copy)
        if total == 0 and not allow_empty:
            _records_backup_error = '所有记录为空，未执行备份保存'
            return False

        backup = {
            'efficiency': eff_copy,
            'energy_efficiency': energy_copy,
            'ripple': rip_copy,
            'dynamic': dyn_copy,
            'ocp': ocp_copy,
            'cpscan': cps_copy,
            'short': srt_copy,
            'vds_primary': pvds_copy,
            'vds_secondary': svds_copy,
            'zvs': zvs_copy,
            'cs': cs_copy,
            'freecombo': fc_copy,   # 修复93
            'aging': aging_copy,    # 修复93
            'waveform': wf_copy,    # 修复166: AI 波形分析会话
            'short_power': short_power_copy,
            'harmonics': harmonics_copy,
            'brown': brown_copy,
        }

        # 读取现有备份列表 (向后兼容旧的单对象格式)
        backups = []
        if os.path.exists(_records_backup_path):
            try:
                with open(_records_backup_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        if any(not isinstance(entry, dict) for entry in data):
                            _records_backup_error = '已有备份条目不是对象，已保留原文件'
                            return False
                        backups = data
                    elif isinstance(data, dict):
                        if not isinstance(data.get('records'), list):
                            _records_backup_error = '旧备份缺少有效记录列表，已保留原文件'
                            return False
                        # 旧格式 (单条效率备份), 转为新格式
                        backups = [{
                            'test_type': 'efficiency',
                            'timestamp': data.get('timestamp', ''),
                            'data': {'efficiency': data.get('records', [])},
                        }]
                    else:
                        _records_backup_error = '已有备份格式不支持，已保留原文件'
                        return False
            except json.JSONDecodeError:
                _records_backup_error = '已有备份无法解析，已保留原文件'
                return False
            except Exception as error:
                _records_backup_error = '无法读取已有备份（%s），已保留原文件' % type(error).__name__
                return False

        # 添加新备份条目
        with _test_type_lock:
            backup_entry = {
                'test_type': _current_test_type or 'unknown',
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'data': backup,
            }
        backups.append(backup_entry)

        # 保留最近10次 (修复166续46 #100: 50→10 — 本备份为全量读改写单体,
        # 修复158 按次归档(BACKUP_KEEP=200)已承担历史回放职责, 单体仅作
        # /api/backup/restore 的"最近N次整包"兜底; 50 份重复存储且全量
        # json 重写耗时随条数线性涨, 10 份足够回退窗口)
        if len(backups) > 10:
            backups = backups[-10:]

        # 原子写入 (唯一临时名: 进程+线程 id, 防并发备份互相覆盖, 与 _save_config 同模式)
        ensure_parent(_records_backup_path)
        tmp_path = '%s.tmp.%d.%d' % (_records_backup_path, os.getpid(), threading.get_ident())
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(backups, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, _records_backup_path)
        return True
    except ValueError:
        _records_backup_error = '记录或历史备份含非有限数值或无效内容，未保存'
        return False
    except PermissionError:
        _records_backup_error = '备份写入无权限，已保留原文件'
        return False
    except OSError as error:
        if error.errno == 28:
            _records_backup_error = '备份磁盘空间不足，已保留原文件'
        else:
            _records_backup_error = '备份文件写入失败（%s），已保留原文件' % type(error).__name__
        return False
    except Exception as error:
        _records_backup_error = '备份保存失败（%s），已保留原文件' % type(error).__name__
        return False
    finally:
        try:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        finally:
            _records_backup_lock.release()


# ============================================================
# 按类型归档 (修复158: 每类型独立备份近200次, 可回放查看)
# ============================================================
# 目录: outputs/backups/<test_type>/<YYYYmmdd_HHMMSS>.json
# 单文件内容: {'test_type', 'timestamp', 'ts', 'params', 'records'}
# 保留策略: 每类型最多 BACKUP_KEEP=200 份, 超出删除最旧
BACKUP_KEEP = 200
_backups_dir = data_path('outputs', 'backups', legacy=os.path.join(_BASE, 'outputs', 'backups'))

# 类型键 -> (归档名, records 属性名, 锁名)
_ARCHIVE_MAP = {item.id: (item.id, item.records, item.lock)
                for item in TEST_TYPES if item.id != 'waveform'}


def _archive_test_records(test_type=None):
    """测试完成时按类型归档最近一次完整记录 (含参数快照), 每类型保留近 BACKUP_KEEP 份。

    test_type 缺省时用 _current_test_type (记录回调里已维护)。
    在 _on_done 中先保存最终记录，再向客户端广播任务完成。

    修复166续69 (#1-R1): 返回值三态化 (原修复166续46 的 bool 语义) — 'ok'=真写入归档 /
    'skip'=类型不在映射 / 'empty'=空快照 / False=写盘失败。stop→run 竞态下记录被 API 层
    清空, 旧线程 done 拿到空快照, 旧语义 True 会误删本 run 增量文件 (数小时老化数据
    丢失); 现 'empty' 不删, 残留由启动扫描提示 + 恢复脚本找回。
    """
    try:
        key = _parameter_identity(test_type or _current_test_type)
        if not key or key not in _ARCHIVE_MAP:
            return 'skip'  # 未参与归档的类型
        archive_name, records_attr, lock_name = _ARCHIVE_MAP[key]
        lock = globals()[lock_name]
        with lock:
            snapshot = list(globals()[records_attr])
        if not snapshot:
            return 'empty'  # 空快照: 不得据此删除增量 (竞态清空场景保数据, 续69)
        ts = time.time()
        # 参数快照: 优先 sync_params (run 路由显式同步), 兜底 ui_state 表单实时参数
        params = get_last_params(key)
        if not params:
            ui_state = get_ui_state()
            for alias in (key, *BY_ID[key].aliases):
                ui_params = ui_state.get('params:' + alias)
                if isinstance(ui_params, dict):
                    params = copy.deepcopy(ui_params)
                    break
        payload = {
            'test_type': key,
            'type_label': archive_name,
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'ts': ts,
            'count': len(snapshot),
            'params': params or {},
            'records': snapshot,
        }
        tdir = os.path.join(_backups_dir, archive_name)
        os.makedirs(tdir, exist_ok=True)
        fname = datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.json'
        fpath = os.path.join(tdir, fname)
        tmp_path = '%s.tmp.%d.%d' % (fpath, os.getpid(), threading.get_ident())
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp_path, fpath)
        # 保留近 BACKUP_KEEP 份: 按文件名(时间戳)排序, 删最旧
        files = sorted(
            (os.path.join(tdir, n) for n in os.listdir(tdir) if n.endswith('.json') and not n.endswith('.tmp')),
            key=lambda p: p,
        )
        while len(files) > BACKUP_KEEP:
            os.remove(files.pop(0))
        return 'ok'
    except Exception:
        return False


def _archive_list(test_type_label):
    """列出某类型 (归档名) 的备份文件 (旧->新)。"""
    tdir = os.path.join(_backups_dir, test_type_label)
    if not os.path.isdir(tdir):
        return []
    files = sorted(
        (n for n in os.listdir(tdir) if n.endswith('.json') and not n.endswith('.tmp')),
    )
    out = []
    for n in files:
        p = os.path.join(tdir, n)
        try:
            with open(p, 'r', encoding='utf-8') as f:
                meta = json.load(f)
        except Exception:
            meta = {}
        out.append({
            'file': n,
            'ts': meta.get('ts'),
            'timestamp': meta.get('timestamp', ''),
            'count': meta.get('count', 0),
            'params': meta.get('params', {}),
        })
    return out


def _archive_read(test_type_label, fname):
    """读取单份备份内容。fname 仅允许 backup 目录内的 json 文件名 (防路径穿越)。"""
    tdir = os.path.join(_backups_dir, test_type_label)
    if not os.path.isdir(tdir):
        return None
    if not fname or not fname.endswith('.json') or os.sep in fname or '/' in fname or '..' in fname:
        return None
    fpath = os.path.join(tdir, fname)
    if not os.path.isfile(fpath):
        return None
    try:
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None

# ============================================================
# 老化增量持久化 (修复166续46, backlog #104)
# ============================================================
# 问题: 老化数据只在 done 归档时一次性落盘, 数小时无人值守运行中进程被
# 强杀/崩溃则全部点数据丢失 (只在内存 aging_records)。方案: 数据回调路径
# 每 AGING_INCR_EVERY 点向 outputs/backups/aging_incr/<run_id>.jsonl 追加
# (JSONL 天然增量, 不读旧文件, 写入量恒定); done 归档成功后删除该 run 文件;
# 崩溃残留由启动扫描检出 → 新 SSE 连接 status 首推提示; 恢复脚本
# scripts/restore_aging_incr.py 把残留转回按次归档 (回备页/回放页即可恢复)。
AGING_INCR_EVERY = 300
_aging_incr_dir = os.path.join(_backups_dir, 'aging_incr')
_aging_incr_lock = threading.Lock()
# 单写入者=老化循环线程; 锁只防 flush/finalize 与 append 跨线程交错 (done 在引擎线程)
_aging_incr_state = {'run': None, 'buf': []}
_aging_incr_leftover_msg = ''  # 启动扫描后非空; api_stream 对每个新连接首推


def _aging_incr_flush_locked():
    """当前缓冲落盘追加 (调用方持 _aging_incr_lock)。写失败静默, 不影响测试主循环。"""
    if not _aging_incr_state['buf']:
        return
    run = _aging_incr_state['run'] or ('aging-%s' % time.strftime('%Y%m%d-%H%M%S'))
    try:
        os.makedirs(_aging_incr_dir, exist_ok=True)
        with open(os.path.join(_aging_incr_dir, run + '.jsonl'), 'a', encoding='utf-8') as f:
            for rec in _aging_incr_state['buf']:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        _aging_incr_state['buf'] = []
    except Exception:
        pass


def _aging_incr_append(record):
    """老化数据回调专用: run-id 变化先冲旧缓冲, 缓冲满 AGING_INCR_EVERY 点写一批。"""
    try:
        from src.utils.logger import get_run_id
        run = get_run_id()
    except Exception:
        run = None
    with _aging_incr_lock:
        if run != _aging_incr_state['run']:
            _aging_incr_flush_locked()
            _aging_incr_state['run'] = run
        _aging_incr_state['buf'].append(record)
        if len(_aging_incr_state['buf']) >= AGING_INCR_EVERY:
            _aging_incr_flush_locked()


def _aging_incr_finalize(archived_ok):
    """老化 done 挂钩: 先把残余缓冲落盘 (归档失败场景数据不缺尾), 归档成功删本 run 文件。

    修复166续69 (#1-R1): 仅 'ok'/'skip' 才删 — 'empty' (记录被 stop→run 竞态清空)
    与 False (写盘失败) 一律保留增量文件, 由启动扫描提示 + scripts/restore_aging_incr.py 恢复。
    """
    with _aging_incr_lock:
        _aging_incr_flush_locked()
        run = _aging_incr_state['run']
        _aging_incr_state['run'] = None
    if archived_ok in ('ok', 'skip') and run:
        try:
            os.remove(os.path.join(_aging_incr_dir, run + '.jsonl'))
        except OSError:
            pass  # 文件不存在 (从未满一批) 亦属正常


def scan_aging_incr_leftover():
    """启动扫描未归档增量残留 (崩溃/强杀于 done 前) → 生成提示文案, 供 SSE 首推。"""
    global _aging_incr_leftover_msg
    try:
        if not os.path.isdir(_aging_incr_dir):
            return
        files = sorted(n for n in os.listdir(_aging_incr_dir) if n.endswith('.jsonl'))
        if not files:
            return
        total = 0
        for n in files:
            try:
                with open(os.path.join(_aging_incr_dir, n), 'r', encoding='utf-8') as f:
                    total += sum(1 for line in f if line.strip())
            except Exception:
                pass
        _aging_incr_leftover_msg = (
            '发现未归档老化数据 %d 个文件共 %d 点 (进程曾异常退出), '
            '可运行 scripts/restore_aging_incr.py --list 查看, --all 转回备份归档'
            % (len(files), total))
    except Exception:
        pass


# ============================================================
# 自由组合测试项目库 (服务端共享, 所有浏览器/用户同一份)
# ============================================================
_freecombo_projects_path = data_path('freecombo_projects.json', legacy=os.path.join(_BASE, 'freecombo_projects.json'))
# RLock: save/delete/rename 持锁时会复用 load_freecombo_projects (同线程重入)
_freecombo_projects_lock = threading.RLock()


def load_freecombo_projects():
    """读取共享项目库 {name: steps}; 文件缺失/损坏返回空 dict。"""
    with _freecombo_projects_lock:
        try:
            with open(_freecombo_projects_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}


def _save_freecombo_projects(projects):
    """原子写入项目库文件 (调用方需已持 _freecombo_projects_lock)。"""
    ensure_parent(_freecombo_projects_path)
    tmp_path = '%s.tmp.%d.%d' % (_freecombo_projects_path, os.getpid(), threading.get_ident())
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(projects, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, _freecombo_projects_path)


def save_freecombo_project(name, steps):
    """保存/覆盖单个项目, 返回 True。"""
    with _freecombo_projects_lock:
        projects = load_freecombo_projects()
        projects[name] = steps
        _save_freecombo_projects(projects)
    return True


def delete_freecombo_project(name):
    """删除项目; 不存在返回 False。"""
    with _freecombo_projects_lock:
        projects = load_freecombo_projects()
        if name not in projects:
            return False
        del projects[name]
        _save_freecombo_projects(projects)
    return True


def rename_freecombo_project(old_name, new_name):
    """重命名项目; 源不存在或目标已存在返回 False。"""
    with _freecombo_projects_lock:
        projects = load_freecombo_projects()
        if old_name not in projects:
            return False
        if new_name in projects:
            return False
        projects[new_name] = projects.pop(old_name)
        _save_freecombo_projects(projects)
    return True

# ============================================================
# 后台测量控制
# ============================================================
def _on_measurement(data):
    """Publish background or task-owned measurements through the same UI cache."""
    global latest_meas
    if not data:
        return
    latest_meas = {
        'pin': '%.3f' % (data.get('pin') if data.get('pin') is not None else 0),
        'vout': '%.3f' % (data.get('vout') if data.get('vout') is not None else 0),
        'iout': '%.3f' % (data.get('iout') if data.get('iout') is not None else 0),
        'pout': '%.3f' % (data.get('pout') if data.get('pout') is not None else 0),
        'eff': '%.2f' % (data.get('eff') if data.get('eff') is not None else 0),
        'thd': '%.2f' % data['thd'] if data.get('thd') is not None else '--',
        'pf': '%.3f' % data['pf'] if data.get('pf') is not None else '--',
    }
    from src.utils.logger import get_run_id
    task = engine.task_snapshot()
    if task.get('id') and task.get('state') in ('running', 'stopping') and get_run_id() == task['id']:
        latest_meas.update(task_id=task['id'], run_id=task['id'], test_type=task.get('type'))
    _broadcast({'event': 'measurement', 'data': latest_meas})

def _start_meas_if_ready():
    """当关键设备 (功率计+万用表) 已连接时启动后台测量线程"""
    if dev_status.get('Chroma66205') and dev_status.get('SDM3065X'):
        engine.start_measurement(callback=_on_measurement)

def _stop_meas():
    """停止后台测量线程"""
    engine.stop_measurement()

# ============================================================
# 引擎回调
# ============================================================
def _on_status(msg):
    """引擎状态消息 -> SSE status 事件"""
    _broadcast({'event': 'status', 'data': msg})

def _on_error(*args):
    """引擎错误 -> SSE error 事件 (title, detail)"""
    title = args[0] if args else '未知错误'
    detail = args[1] if len(args) >= 2 else ''
    _broadcast({'event': 'error', 'data': {'title': title, 'detail': detail}})

def _on_progress(n, total):
    """引擎进度 -> SSE progress 事件"""
    task = engine.task_snapshot() if hasattr(engine, 'task_snapshot') else {}
    _broadcast({'event': 'progress', 'data': {'n': n, 'current': n, 'total': total,
                'task_id': task.get('id'), 'test_type': task.get('type')}})


def _on_case_progress(progress):
    """Carry a case's progress under the owning FreeCombo task identity."""
    task = engine.task_snapshot() if hasattr(engine, 'task_snapshot') else {}
    payload = copy.deepcopy(progress)
    payload.update(task_id=task.get('id'), task_type=task.get('type'),
                   test_type=task.get('type'), run_id=task.get('id'))
    _broadcast({'event': 'case_progress', 'data': payload})

# ============================================================
# 测试类型注册表 (records / lock / SSE event / test_type 映射)
# ============================================================
from src.domain.test_types import legacy_registry
_TEST_REGISTRY = legacy_registry()


def _make_data_callback(config):
    """为指定测试类型生成数据回调函数 (工厂模式, 消除重复代码)"""
    sse_event = config['sse_event']
    test_type = config['test_type']

    def callback(record):
        global _current_test_type
        task = engine.task_snapshot() if hasattr(engine, 'task_snapshot') else {}
        active_task = task.get('id') and task.get('state') in ('running', 'stopping')
        record_type, event = test_type, sse_event
        if test_type == 'efficiency':
            # The established flow continues emitting "data". Route only an
            # owned energy task here; ordinary efficiency/FreeCombo stay intact.
            from src.utils.logger import get_run_id
            run_id = get_run_id()
            if run_id and task.get('id') and run_id != task['id']:
                return  # A previous worker cannot publish into the current run.
            if run_id in _energy_efficiency_runs:
                if not active_task or task.get('id') != run_id or task.get('type') != 'energy_efficiency':
                    return  # Never append a late energy event into a newer run.
                from src.services.energy_efficiency import enrich_energy_record
                record = enrich_energy_record(record, _energy_efficiency_runs[run_id])
                record_type, event = 'energy_efficiency', 'energy_efficiency_data'
            elif active_task and task.get('type') == 'energy_efficiency':
                return  # An unowned/background event has no standard provenance.
        with _test_type_lock:
            _current_test_type = task.get('type') if active_task else record_type
        from src.services.records import RecordRepository
        RecordRepository(sys.modules[__name__]).append(
            record_type, record, config.get('max_records', MAX_RECORDS))
        if test_type == 'aging':
            _aging_incr_append(record)
        payload = dict(record)
        if active_task:
            payload.update(task_id=task['id'], task_type=task.get('type'), record_type=record_type)
        _broadcast({'event': event, 'data': payload})

    return callback


# 自动生成回调 (保持向后兼容: _on_data, _on_ripple_data, ...)
_on_data              = _make_data_callback(_TEST_REGISTRY['efficiency'])
_on_ripple_data       = _make_data_callback(_TEST_REGISTRY['ripple'])
_on_dynamic_data      = _make_data_callback(_TEST_REGISTRY['dynamic'])
_on_ocp_data          = _make_data_callback(_TEST_REGISTRY['ocp'])
_on_short_power_data  = _make_data_callback(_TEST_REGISTRY['short_power'])
_on_harmonics_data    = _make_data_callback(_TEST_REGISTRY['harmonics'])
_on_brown_data        = _make_data_callback(_TEST_REGISTRY['brown'])
_on_cpscan_data       = _make_data_callback(_TEST_REGISTRY['cpscan'])
_on_short_data        = _make_data_callback(_TEST_REGISTRY['short'])
_on_primary_vds_data  = _make_data_callback(_TEST_REGISTRY['primary_vds'])
_on_secondary_vds_data = _make_data_callback(_TEST_REGISTRY['secondary_vds'])
_on_zvs_data          = _make_data_callback(_TEST_REGISTRY['zvs'])
_on_cs_data           = _make_data_callback(_TEST_REGISTRY['cs'])
_on_freecombo_data    = _make_data_callback(_TEST_REGISTRY['freecombo'])
_on_aging_data        = _make_data_callback(_TEST_REGISTRY['aging'])
_on_waveform_data     = _make_data_callback(_TEST_REGISTRY['waveform'])  # 修复166


def _on_energy_efficiency_checkpoint(checkpoint):
    """Relay only the current run's checkpoint, including cancellation."""
    task = engine.task_snapshot()
    if (not isinstance(checkpoint, dict) or task.get('type') != 'energy_efficiency'
            or checkpoint.get('run_id') != task.get('id')
            or checkpoint.get('task_id') != task.get('id')):
        return
    _broadcast({'event': 'energy_efficiency_checkpoint', 'data': copy.deepcopy(checkpoint)})


# ---- 测试状态提示音/语音播报: 已按要求全部取消 (续73 #7: 空壳 _play_alert 一并删除, 全库零调用) ----

def _on_done(err_info):
    """测试完成 -> 重置 test_running + SSE done 事件 + 自动备份"""
    global test_running, test_start_time
    archived = _archive_test_records()
    with _test_lock:
        test_running = False
        test_start_time = None
    # 修复93: 广播 test_status (前端多用户运行状态实时同步依赖, 原从不广播)
    task = engine.task_snapshot() if hasattr(engine, 'task_snapshot') else {}
    _broadcast({'event': 'test_status', 'data': {'running': False, 'task': task,
                'task_id': task.get('id'), 'test_type': task.get('type'), 'test_start_time': None}})
    with _test_type_lock:
        done_type = _current_test_type
    done_data = dict(err_info) if isinstance(err_info, dict) else {'errors': err_info}
    done_data.setdefault('test_type', done_type)
    _broadcast({'event': 'done', 'data': done_data})
    _auto_backup_records()
    # 修复166续46 (#104): 老化 done 清增量 — 归档成功才删残留文件, 失败保留可恢复
    with _test_type_lock:
        _done_type = _current_test_type
    if _done_type == 'aging':
        _aging_incr_finalize(archived)  # 续69: 透传三态 ('ok'/'skip' 删, 'empty'/False 保留)

# ============================================================
# 注册回调 + 加载配置
# ============================================================
def _on_device_state(name, state):
    """Translate connection lifecycle events into application/UI state."""
    global scope_connected, pd_connected, pd_port
    from src.instruments.base.instrument_base import DeviceState
    key = 'Scope' if name == 'SiglentSDS' else name
    connected = state == DeviceState.CONNECTED
    dev_status[key] = connected
    if key != name:
        dev_status.pop(name, None)
    if key == 'Scope':
        scope_connected = connected
    elif key == 'KM003C':
        pd_connected = connected
        if connected:
            pd_port = getattr(engine.pd, 'port', '') or pd_port
        else:
            pd_port = ''
    _broadcast({'event': 'device_status', 'data': {'name': name, 'state': state.name}})


engine._cb = {
    'energy_efficiency_checkpoint': _on_energy_efficiency_checkpoint,
    'device_state': _on_device_state,
    'status': _on_status,
    'error': _on_error,
    'progress': _on_progress,
    'case_progress': _on_case_progress,
    'data': _on_data,
    'done': _on_done,
    'ripple_data': _on_ripple_data,
    'dynamic_data': _on_dynamic_data,
    'ocp_data': _on_ocp_data,
    'short_power_data': _on_short_power_data,
    'harmonics_data': _on_harmonics_data,
    'brown_data': _on_brown_data,
    'cpscan_data': _on_cpscan_data,
    'short_data': _on_short_data,
    'primary_vds_data': _on_primary_vds_data,
    'secondary_vds_data': _on_secondary_vds_data,
    'zvs_data': _on_zvs_data,
    'cs_data': _on_cs_data,
    'freecombo_data': _on_freecombo_data,
    'aging_data': _on_aging_data,
    'waveform_data': _on_waveform_data,  # 修复166
}
# Owned efficiency/warmup acquisition also publishes through this callback.
# Wiring it must not depend on manual connect or start a background I/O thread.
engine._meas_callback = _on_measurement
_load_config()
