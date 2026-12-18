"""Application-owned selection and admission for diagnostic scope reads."""
import math
import threading

from src.instruments.client import create_instrument_client
from src.instruments.contracts import CONTRACTS
from src.services.manual_instruments import ManualInstrumentService


SCOPE_SOURCES = {
    'siglent': {'attribute': 'scope', 'device': 'Scope', 'model': 'SDS5034X', 'contract': None},
    'tek_mdo34': {'attribute': 'scope_tek_mdo34', 'device': 'TekMDO34', 'model': 'MDO34', 'contract': 'TektronixMDO34'},
    'tek_mdo3024': {'attribute': 'scope_tek_mdo3024', 'device': 'TekMDO3024', 'model': 'MDO3024', 'contract': 'TektronixMDO3024'},
    'tek_mso44': {'attribute': 'scope_tek_mso44', 'device': 'TekMSO44', 'model': 'MSO44', 'contract': 'TektronixMSO44'},
}
SCOPE_ALIASES = {'': 'siglent', 'siglent': 'siglent', 'sds': 'siglent',
                 'tektronix': 'tek_mdo34', 'tek': 'tek_mdo34', 'mdo34': 'tek_mdo34',
                 **{key: key for key in SCOPE_SOURCES}}


def normalize_scope(name=None):
    if name is not None and not isinstance(name, str):
        raise ValueError('scope 必须为字符串')
    key = (name or '').strip().lower()
    if key not in SCOPE_ALIASES:
        raise ValueError('scope 无效，可选 %s' % ' / '.join(SCOPE_SOURCES))
    return SCOPE_ALIASES[key]


def sample_transform(meta):
    """Both legacy SDS codes and Tek preamble-derived codes remain readable."""
    if 'code_scale' in meta:
        scale = float(meta['code_scale'])
        offset = float(meta.get('yzero', 0)) - float(meta.get('yoff', 0)) * scale
    else:
        scale = float(meta.get('vdiv') or 2.0) / 8192.0
        offset = 0.0
    if not math.isfinite(scale) or scale <= 0 or not math.isfinite(offset):
        raise ValueError('波形电压换算参数无效')
    return scale, offset


class ScopeDiagnosticsService:
    def __init__(self, state, manual=None):
        self.state = state
        self.manual = manual or ManualInstrumentService(state)
        self.export_lock = threading.RLock()
        self.export_state = {'running': False, 'done': False, 'progress': '', 'error': '',
                             'file': None, 'channels': [], 'channels_done': [], 'failed': [],
                             'started_at': 0, 'finished_at': 0, 'scope': 'siglent',
                             'state': 'idle', 'cancel_requested': False, 'cancelled': False,
                             'operation_id': None}
        self.cancel_event = threading.Event()
        self.export_thread = None
        self._closed = False

    def begin_shutdown(self):
        """Signal only; ownership remains reserved until the worker cleans up."""
        with self.export_lock:
            self._closed = True
            self.cancel_event.set()
            if self.export_state['running']:
                self.export_state.update(cancel_requested=True, state='stopping')
                abort = getattr(getattr(self, 'export_scope', None), 'abort', None)
                if callable(abort):
                    abort()

    def stop_export(self, timeout=5):
        self.begin_shutdown()
        thread = self.export_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=timeout)
        return thread is None or not thread.is_alive()

    def select(self, name=None):
        return self._select(name, require_connected=True)

    def _select(self, name=None, require_connected=True):
        key = normalize_scope(name)
        source = SCOPE_SOURCES[key]
        driver = getattr(self.state.engine, source['attribute'], None)
        if driver is None and key == 'tek_mdo34':
            # Legacy engine attribute aliases this one device, never another Tek.
            driver = getattr(self.state.engine, 'scope_tek', None)
            if driver is not None and (getattr(driver, 'DEVICE_ID', 'tek_mdo34') != 'tek_mdo34'
                    or str(getattr(driver, 'model', 'MDO34')).strip().upper() != 'MDO34'):
                raise ValueError('旧示波器别名仅可指向 MDO34')
        if driver is None:
            raise ValueError('所选示波器未配置: %s' % key)
        connected = (self.state.scope_connected if key == 'siglent'
                     else self.state.dev_status.get(source['device'], False))
        if require_connected and (not connected or getattr(driver, '_connected', None) is False):
            raise ConnectionError('所选示波器未连接: %s' % key)
        return driver, key

    def describe(self, name=None):
        """Declared read capabilities; disconnected devices are never queried."""
        driver, key = self._select(name, require_connected=False)
        source = SCOPE_SOURCES[key]
        capabilities = getattr(driver, 'capabilities', {}) or {}
        connected = (self.state.scope_connected if key == 'siglent'
                     else self.state.dev_status.get(source['device'], False))
        connected = bool(connected) and getattr(driver, '_connected', None) is not False
        try:
            maximum = int(capabilities.get('max_transfer_points', getattr(driver, '_WF_DEEP_MAX_POINTS', 0)))
        except (ValueError, TypeError, OverflowError):
            maximum = 0
        maximum = max(0, maximum)
        points = []
        declared_points = capabilities.get('supported_points', (getattr(driver, '_WF_DEPTH_PTS', {}) or {}).values())
        for value in declared_points:
            if isinstance(value, bool):
                continue
            try:
                number = float(value)
            except (ValueError, TypeError):
                continue
            if math.isfinite(number) and number.is_integer() and number > 0:
                points.append(int(number))
        supported = sorted(set(points))
        deep_options = [
            {'v': -1, 'label': '整条记录 (当前深度全量)'},
            {'v': 0, 'label': '单片 (≤625万点)' if key == 'siglent' else '单片 (float32 全分辨率)'},
        ]
        candidates = [12500000, 25000000, 50000000, 250000000] if key == 'siglent' else supported
        deep_options.extend({'v': count, 'label': '分片 %s 点' % format(count, ',')}
                            for count in candidates if 100000 <= count <= maximum)
        info = {'scope': key, 'model': str(getattr(driver, 'model', '') or source['model']),
                'connected': connected, 'deep_max_points': maximum,
                'supported_points': supported,
                'supported_depths': list(getattr(driver, '_WF_DEPTH_LADDER', ())),
                'deep_options': deep_options}
        for field in ('transport', 'configured_port', 'record_length_mode', 'record_min_points',
                      'record_step_points', 'base_max_points', 'option_max_points', 'option_capacity_observed'):
            if field in capabilities:
                info[field] = capabilities[field]
        return driver, info

    @staticmethod
    def supports_record_length(points, capabilities):
        if capabilities.get('record_length_mode') != 'range':
            return points in capabilities['supported_points']
        minimum = capabilities['record_min_points']
        step = capabilities['record_step_points']
        return minimum <= points <= capabilities['deep_max_points'] and (points - minimum) % step == 0

    @staticmethod
    def typed_read(driver, method, scope_key='tek_mdo34', **kwargs):
        contract = SCOPE_SOURCES[normalize_scope(scope_key)]['contract']
        client = create_instrument_client(driver, CONTRACTS[contract])
        result = client.measure(method, **kwargs)
        if not result.ok:
            raise RuntimeError('%s: %s' % (result.code.value,
                getattr(driver, 'last_error', '') or result.message or '示波器读取失败'))
        return result.value
