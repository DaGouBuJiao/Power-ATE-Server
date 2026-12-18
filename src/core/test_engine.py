"""Public test facade; flow algorithms and lifecycle live in core.testing."""
import threading, os, atexit
import time  # noqa: F401 - compatibility for external timing fixtures
from concurrent.futures import ThreadPoolExecutor
from src.instruments.registry import BUILTIN_DRIVERS, PROFILE_SLOTS, builtin_export, read_profile, resolve_driver
from src.runtime_paths import config_path
from src.core.connection_manager import ConnectionManager

from src.core.testing.connections import ConnectionServices
from src.core.testing.power import PowerServices
from src.core.testing.measurement import MeasurementServices
from src.core.testing.aging import AgingFlow
from src.core.testing.efficiency import EfficiencyFlow
from src.core.testing.freecombo_language import RecipeLanguage
from src.core.testing.freecombo_actions import RecipeActions
from src.core.testing.freecombo import FreeComboFlow
from src.core.testing.scope import ScopeServices
from src.core.testing.ripple import RippleFlow
from src.core.testing.dynamic import DynamicFlow
from src.core.testing.ocp import OcpFlow
from src.core.testing.short_power import ShortPowerFlow
from src.core.testing.harmonics import HarmonicsFlow
from src.core.testing.brown import BrownFlow
from src.core.testing.cpscan import CpScanFlow
from src.core.testing.waveform import WaveformFlow
from src.core.testing.cleanup import CleanupServices
from src.core.testing.lifecycle import LifecycleServices
from src.core.testing.instrument_services import InstrumentServices
from src.core.testing.constants import RIPPLE_SCOPE_CHANNEL, RIPPLE_SCOPE_ATTN, _RIPPLE_VPP_MIN, _RIPPLE_VPP_MAX  # noqa: F401
from src.core.testing.planning import _sort_vf_groups, _eff_power_proxy, _ordered_eff_points  # noqa: F401
from src.core.testing.commands import _TestStopped, _require_command_success, _run_test_command  # noqa: F401
from src.core.testing.artifacts import clear_screenshots, shot_path, _perf, _PROJECT_ROOT, _SCREENSHOT_BASE, _conn_log_lock  # noqa: F401
from src.utils.logger import log as _elog, get_run_id, set_run_id, clear_run_id  # noqa: F401

_LEGACY_EXPORTS = frozenset(spec.symbol for spec in BUILTIN_DRIVERS)
_LEGACY_MODELS = {'ac': 'POWERTEST_AC_MODEL', 'dmm': 'POWERTEST_DMM_MODEL'}
_TEK_SCOPES = (
    ('MDO34', '4000', 'socket'),
    ('MDO3024', '4000', 'socket'),
    ('MSO44', '111', 'vxi11'),
)


def __getattr__(name):
    # Keep imports and callers that patch the old constructor names working.
    return builtin_export(name, _LEGACY_EXPORTS)


def _smart_plug_configured():
    legacy = os.path.join(_PROJECT_ROOT, '.smartplug_config.json')
    return os.path.isfile(config_path('.smartplug_config.json', legacy=legacy))


def _select_drivers(profile):
    for slot, (_, _, role, default) in PROFILE_SLOTS.items():
        if profile is not None:
            if slot not in profile:
                continue
            model = profile[slot]
            setting = f'POWERTEST_DRIVER_PROFILE[{slot}]'
        else:
            if slot == 'plug' and not _smart_plug_configured():
                continue
            setting = _LEGACY_MODELS.get(slot, slot)
            model = os.environ.get(setting, default) if slot in _LEGACY_MODELS else default
        yield slot, resolve_driver(role, model, setting)


def _create_driver(spec, **kwargs):
    return spec.create(factory=globals().get(spec.symbol), **kwargs)


def _diagnostic_scopes():
    for suffix, default_port, default_transport in _TEK_SCOPES:
        prefix = 'POWERTEST_TEK_' + suffix
        address = os.environ.get(prefix + '_IP', os.environ.get('POWERTEST_TEK_IP', '')
                                 if suffix == 'MDO34' else '').strip()
        port_text = os.environ.get(prefix + '_PORT', os.environ.get('POWERTEST_TEK_PORT', default_port)
                                   if suffix == 'MDO34' else default_port)
        driver = None
        if address:
            try:
                port = int(port_text)
            except ValueError as exc:
                raise ValueError(prefix + '_PORT must be an integer in 1..65535') from exc
            if not 1 <= port <= 65535:
                raise ValueError(prefix + '_PORT must be in 1..65535')
            transport = os.environ.get(prefix + '_TRANSPORT', default_transport).strip().lower()
            spec = resolve_driver('diagnostic_scope', 'tek-' + suffix.lower(), prefix)
            driver = _create_driver(spec, ip=address, port=port, transport=transport)
        yield 'Tek' + suffix, 'scope_tek_' + suffix.lower(), driver


class TestEngine(LifecycleServices, InstrumentServices, ConnectionServices, PowerServices, MeasurementServices, AgingFlow, EfficiencyFlow, RecipeLanguage, RecipeActions, FreeComboFlow, ScopeServices, RippleFlow, DynamicFlow, OcpFlow, ShortPowerFlow, HarmonicsFlow, BrownFlow, CpScanFlow, WaveformFlow, CleanupServices):
    def __init__(self, callbacks=None):
        profile = read_profile()
        selected = dict(_select_drivers(profile))
        self.device_models = {}
        self.serial_port_bindings = {}
        devices = {}
        for slot, (attribute, device_id, _, _) in PROFILE_SLOTS.items():
            spec = selected.get(slot)
            driver = _create_driver(spec) if spec is not None else None
            setattr(self, attribute, driver)
            if spec is not None:
                devices[device_id] = driver
                label = getattr(driver, 'model', None)
                self.device_models[device_id] = label if isinstance(label, str) and label.strip() else spec.label

        self.ac_model = self.device_models.get('IT7324', '未配置')
        self.dmm_model = self.device_models.get('SDM3065X', '未配置')
        self.output_channels = {}
        for n in range(1, 5):
            suffix = '' if n == 1 else f'_{n}'
            load_slot, pd_slot = 'load' + suffix, 'pd' + suffix
            self.output_channels[f'port{n}'] = {
                'load': getattr(self, load_slot), 'pd': getattr(self, pd_slot),
                'load_device': PROFILE_SLOTS[load_slot][1], 'pd_device': PROFILE_SLOTS[pd_slot][1],
            }
        for device_id, attribute, driver in _diagnostic_scopes():
            setattr(self, attribute, driver)
            if driver is not None:
                devices[device_id] = driver
        self.scope_tek = self.scope_tek_mdo34  # Legacy diagnostic alias.
        # Keep temperature and bench power last in bulk-connect results.
        for device_id in ('SHX', 'SmartPlug'):
            if device_id in devices:
                devices[device_id] = devices.pop(device_id)
        self.configured_devices = frozenset(devices)

        self.running = False
        self._thread = None
        self._cb = callbacks or {}
        self._ensure_lifecycle()

        # 后台测量线程相关
        self._meas_thread = None
        self._meas_running = False
        self._latest_meas = None          # 共享数据 dict
        self._meas_lock = threading.Lock()
        self._measurement_cycle_lock = threading.RLock()
        self._meas_callback = None        # 测量完成回调(推送SSE)
        self._integ_flag = False           # 积分模式标志(测试引擎设置)
        self._thd_pf_flag = False          # THD/PF读取标志
        self._meas_paused = False          # 暂停标志
        self._meas_interval = 0.5          # 后台测量周期(秒, 极速模式测试期间调快)

        # 修复87: 万用表 vout 降频采样状态 — 原 SDM3065X READ? 单次 ~0.52s (NPLC 积分),
        # 每周期都读会把后台测量周期拖到 ~0.73s (实测 0.47~1.8s), 让 iout/pin 的
        # 达标感知延迟 ~1.2s。稳态 vout 变化 <0.05%, 降频 (每2周期读一次) + iout
        # 跳变强制刷新, 精度无损。
        self._dmm_skip = 0                # 跳过万用表读取的剩余周期数 (0=本轮读)
        self._last_vout = None            # 最近一次万用表电压缓存
        self._last_iout = None            # 上一周期 iout (跳变检测用)
        self._meas_seq = 0                # 后台缓存版本号 (修复87: 静止判定跨版本用)

        # 持久化线程池 (避免每秒测量创建/销毁线程)
        self._executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix='meas')
        atexit.register(self._executor.shutdown, wait=False)

        # ---- 自由组合引擎状态 (每轮 _freecombo_test_loop 开头重置) ----
        self._fc_vars = {}          # {{var}} 模板变量表
        self._fc_type_seq = {}      # record 步骤按 test_type 的计数序列
        self._fc_shots_dir = 'freecombo'  # freeze_capture 截图目录 (recipe 模式会覆盖为 test_type)

        # ---- 统一连接管理器 ----
        self.conn_mgr = ConnectionManager(self)
        for device_id, driver in devices.items():
            self.conn_mgr.register(device_id, driver)
        self.conn_mgr.set_state_change_callback(self._on_device_state_change)
        self._cm_activated = False  # CM connect_all 成功后置 True
        # 设备名称映射: 中文测量名 → ConnectionManager 注册名
        self._cm_name_map = {
            '功率计': 'Chroma66205',
            '万用表': 'SDM3065X',
            '电子负载': 'IT8514B+',
            'IT7324': 'IT7324',
            'KM003C': 'KM003C',
            '示波器': 'SiglentSDS',
            '温度仪': 'SHX',
            '智能插座': 'SmartPlug',
        }

    def _emit(self, key, *args):
        return self._dispatch_event(key, *args)
