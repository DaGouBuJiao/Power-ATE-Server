"""Profile-based driver selection without importing unselected models."""
import json
import os
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

from .contracts import DeviceContract


ENTRY_POINT_GROUP = 'powertest.drivers'

# Public profile slots use roles; connection, API and SSE keep their legacy IDs.
PROFILE_SLOTS = {
    'ac': ('ac', 'IT7324', 'ac', 'it7324'),
    'dmm': ('dmm', 'SDM3065X', 'dmm', 'keysight34461a'),
    'load': ('load', 'IT8514B+', 'load', 'it8514b'),
    'power_meter': ('pwr', 'Chroma66205', 'power_meter', 'chroma66205'),
    'pd': ('pd', 'KM003C', 'pd', 'km003c'),
    'load_2': ('load_2', 'IT8512BG+_2', 'load', 'it8512bg'),
    'pd_2': ('pd_2', 'KM003C_2', 'pd', 'km003c'),
    'load_3': ('load_3', 'IT8512BG+_3', 'load', 'it8512bg'),
    'pd_3': ('pd_3', 'KM003C_3', 'pd', 'km003c'),
    'load_4': ('load_4', 'IT8512BG+_4', 'load', 'it8512bg'),
    'pd_4': ('pd_4', 'KM003C_4', 'pd', 'km003c'),
    'scope': ('scope', 'SiglentSDS', 'scope', 'siglentsds'),
    'temperature': ('temp_meter', 'SHX', 'temperature', 'shx'),
    'plug': ('plug', 'SmartPlug', 'plug', 'smartplug'),
}

_EXTERNAL_METHODS = {
    'ac': ('set_vf', 'set_output', 'measure_vi'),
    'dmm': ('read_voltage',),
    'power_meter': ('read_power', 'read_all'),
    'load': ('set_current', 'set_output', 'read_vi'),
    'temperature': ('read_temperatures',),
}


@dataclass(frozen=True)
class DriverSpec:
    role: str
    model: str
    module: str
    symbol: str
    label: str
    point: EntryPoint | None = None

    def factory(self):
        if self.point is not None:
            return self.point.load()
        return getattr(import_module(f'.{self.module}', __package__), self.symbol)

    def create(self, *, factory=None, **kwargs):
        try:
            driver = (self.factory() if factory is None else factory)(**kwargs)
        except Exception as exc:
            raise ValueError(f'Cannot load driver {self.role}.{self.model}: {exc}') from exc
        if self.point is not None:
            contract = getattr(type(driver), 'device_contract', None)
            if not isinstance(contract, DeviceContract):
                raise ValueError(f'Driver {self.role}.{self.model} must declare a DeviceContract')
            declared = contract.commands.keys() | contract.measurements.keys()
            required = set(_EXTERNAL_METHODS[self.role])
            missing = (required - declared) | {
                name for name in required | {'connect', 'disconnect'}
                if not callable(getattr(driver, name, None))
            }
            if missing:
                raise ValueError(f'Driver {self.role}.{self.model} is missing: {", ".join(sorted(missing))}')
        return driver


BUILTIN_DRIVERS = (
    DriverSpec('ac', 'it7324', 'power_supply.it7324', 'IT7324', 'IT7324'),
    DriverSpec('ac', 'chroma61602', 'power_supply.chroma61602', 'Chroma61602', 'Chroma61602'),
    DriverSpec('power_meter', 'chroma66205', 'power_supply.chroma66205', 'Chroma66205', 'Chroma66205'),
    DriverSpec('dmm', 'sdm3065x', 'multimeter.sdm3065x', 'SDM3065X', 'SDM3065X'),
    DriverSpec('dmm', 'keysight34461a', 'multimeter.keysight34461a', 'Keysight34461A', 'Keysight 34461A'),
    DriverSpec('dmm', 'keysight34465a', 'multimeter.keysight34465a', 'Keysight34465A', 'Keysight 34465A'),
    DriverSpec('load', 'it8514b', 'electronic_load.it8514b', 'IT8514B', 'IT8514B+'),
    DriverSpec('load', 'it8512bg', 'electronic_load.it8512bg', 'IT8512BG', 'IT8512BG+'),
    DriverSpec('pd', 'km003c', 'power_supply.pd_decoy', 'PDDecoy', 'KM003C'),
    DriverSpec('scope', 'siglentsds', 'oscilloscope.siglent_sds', 'SiglentSDS', 'Siglent SDS'),
    DriverSpec('temperature', 'shx', 'temperature.shx', 'SHXTemperature', 'SH-X'),
    DriverSpec('plug', 'smartplug', 'smart_plug.smartbird', 'SmartPlug', 'SmartPlug'),
    DriverSpec('diagnostic_scope', 'tek-mdo34', 'oscilloscope.tektronix_mdo34', 'TektronixMDO34', 'TekMDO34'),
    DriverSpec('diagnostic_scope', 'tek-mdo3024', 'oscilloscope.tektronix_mdo3000', 'TektronixMDO3024', 'TekMDO3024'),
    DriverSpec('diagnostic_scope', 'tek-mso44', 'oscilloscope.tektronix_mso4', 'TektronixMSO44', 'TekMSO44'),
)
_BY_KEY = {(spec.role, spec.model): spec for spec in BUILTIN_DRIVERS}
_BY_SYMBOL = {spec.symbol: spec for spec in BUILTIN_DRIVERS}
_ALIASES = {('dmm', '34461a'): 'keysight34461a', ('dmm', '34465a'): 'keysight34465a'}


def builtin_export(name, allowed):
    if name not in allowed:
        raise AttributeError(name)
    return _BY_SYMBOL[name].factory()


def read_profile(environ=None):
    """Return a mapping for an explicit profile, or None for legacy defaults."""
    environ = os.environ if environ is None else environ
    path = environ.get('POWERTEST_DRIVER_PROFILE', '').strip()
    if not path:
        return None
    try:
        profile = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise ValueError(f'Cannot read POWERTEST_DRIVER_PROFILE: {exc}') from exc
    if not isinstance(profile, dict):
        raise ValueError('POWERTEST_DRIVER_PROFILE must contain an object of slot names and model IDs')
    unknown = profile.keys() - PROFILE_SLOTS.keys()
    if unknown:
        raise ValueError(f'Unknown instrument slots in POWERTEST_DRIVER_PROFILE: {", ".join(sorted(unknown))}')
    return profile


def resolve_driver(role, model, setting, *, allow_external=True):
    if not isinstance(model, str) or not model.strip():
        raise ValueError(f'{setting} must specify a driver model ID')
    normalized = model.strip().lower()
    key = (role, _ALIASES.get((role, normalized), normalized))
    spec = _BY_KEY.get(key)
    if spec is not None:
        return spec
    if allow_external and role in _EXTERNAL_METHODS:
        name = f'{role}.{key[1]}'
        matches = list(entry_points(group=ENTRY_POINT_GROUP, name=name))
        if len(matches) > 1:
            raise ValueError(f'{setting} selects duplicate installed drivers for {name}')
        if matches:
            return DriverSpec(role, key[1], '', '', key[1], matches[0])
    supported = ', '.join(spec.model for spec in BUILTIN_DRIVERS if spec.role == role)
    raise ValueError(f'{setting}: unknown driver {model!r} for {role}. Built-in models: {supported}')
