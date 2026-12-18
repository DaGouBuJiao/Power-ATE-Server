"""Validated, typed instrument commands exposed to HTTP adapters."""
import sys
import threading

from src.instruments.client import create_instrument_client
from src.instruments.results import MeasurementResult, ResultCode
from src.utils.validator import validate_ac_voltage, validate_ac_frequency, validate_load_current


class InstrumentService:
    DEVICE_ATTRIBUTES = {'IT7324': 'ac', 'Chroma66205': 'pwr', 'SDM3065X': 'dmm',
                         'Keysight34461A': 'dmm', '34461A': 'dmm', 'Keysight 34461A': 'dmm',
                         'Keysight34465A': 'dmm', '34465A': 'dmm', 'Keysight 34465A': 'dmm',
                         'IT8514B+': 'load', 'KM003C': 'pd', 'Scope': 'scope',
                         'TekMDO34': 'scope_tek_mdo34', 'TekMDO3024': 'scope_tek_mdo3024',
                         'TekMSO44': 'scope_tek_mso44',
                         'SHX': 'temp_meter', 'SmartPlug': 'plug'}

    def __init__(self, state):
        self.state = state
        self._clients = {}
        self._lock = threading.RLock()

    @staticmethod
    def canonical_device(device):
        scope_aliases = {'siglent': 'Scope', 'siglentsds': 'Scope',
                         'tek': 'TekMDO34', 'tektronix': 'TekMDO34',
                         'mdo34': 'TekMDO34', 'tek_mdo34': 'TekMDO34',
                         'mdo3024': 'TekMDO3024', 'tek_mdo3024': 'TekMDO3024',
                         'mso44': 'TekMSO44', 'tek_mso44': 'TekMSO44'}
        if isinstance(device, str) and device.strip().lower() in scope_aliases:
            return scope_aliases[device.strip().lower()]
        return {'Keysight34461A': 'SDM3065X', '34461A': 'SDM3065X',
                'Keysight 34461A': 'SDM3065X', 'Keysight34465A': 'SDM3065X',
                '34465A': 'SDM3065X', 'Keysight 34465A': 'SDM3065X'}.get(device, device)

    def client(self, device):
        device = self.canonical_device(device)
        attribute = self.DEVICE_ATTRIBUTES.get(device)
        driver = getattr(self.state.engine, attribute, None) if attribute else None
        if driver is None:
            for channel in getattr(self.state.engine, 'output_channels', {}).values():
                if device == channel['load_device']:
                    driver = channel['load']
                elif device == channel['pd_device']:
                    driver = channel['pd']
        if driver is None:
            raise ValueError('设备未配置: %s' % device)
        with self._lock:
            entry = self._clients.get(device)
            if entry is None or entry[0] is not driver:
                entry = (driver, create_instrument_client(driver))
                self._clients[device] = entry
            return entry[1]

    def connect(self, device, port=None):
        if self.state.check_test_busy():
            raise RuntimeError('测试正在运行')
        # The connection manager owns health state and reconnect; the typed
        # client owns individual protocol commands and return normalization.
        return self.state.engine.connect_one(self.canonical_device(device), port=port)

    def command(self, device, method, *args):
        if self.state.check_test_busy():
            raise RuntimeError('测试正在运行')
        return self.client(device).command(method, *args)

    def measure(self, device, method, *args):
        client = self.client(device)
        # Keep the Keysight diagnostics without loading that driver for other meters.
        keysight = sys.modules.get('src.instruments.multimeter.keysight34461a')
        if method == 'read_voltage' and isinstance(client.driver, getattr(keysight, 'Keysight34461A', ())):
            # Hold the same RLock as the typed client and USB transaction, so a
            # health query cannot overwrite the failed acquisition diagnostics.
            driver = client.driver
            with driver.lock:
                result = client.measure(method, *args)
                code = driver.last_query_code
                if (not result.ok and code and result.code in
                        (ResultCode.PROTOCOL_ERROR, ResultCode.INVALID_RESPONSE)):
                    try:
                        actual_code = ResultCode(code)
                    except ValueError:
                        actual_code = result.code
                    return MeasurementResult(False, actual_code,
                        message=driver.last_query_error or result.message,
                        raw={'driver_value': result.raw,
                             'diagnostic': dict(driver.last_query_summary)})
                return result
        return client.measure(method, *args)

    def apply_ac(self, voltage, frequency):
        for check, value in ((validate_ac_voltage, voltage), (validate_ac_frequency, frequency)):
            ok, error = check(value)
            if not ok:
                raise ValueError(error)
        return self.command('IT7324', 'set_vf', voltage, frequency)

    def set_current(self, current):
        ok, error = validate_load_current(current)
        if not ok:
            raise ValueError(error)
        return self.command('IT8514B+', 'set_current', current)

    def set_output(self, device, enabled):
        result = self.command(device, 'set_output', enabled)
        if result.ok:
            if device == 'IT7324':
                self.state.ac_output_on = enabled
            elif device == 'IT8514B+':
                self.state.load_output_on = enabled
            elif device.startswith('IT8512BG+_'):
                outputs = getattr(self.state, 'load_outputs', None)
                if isinstance(outputs, dict):
                    outputs[device] = enabled
        return result
