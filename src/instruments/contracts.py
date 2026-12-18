"""Declared legacy return shapes at the driver compatibility boundary.

No prefix guessing or general truthiness: e.g. PD returns (millivolts, error),
load returns (bool, message), and a trigger state of False is valid data.
"""
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Mapping


class CommandShape(str, Enum):
    BOOL = 'bool'
    BOOL_MESSAGE = 'bool_message'
    STATUS = 'status'
    VOID = 'void'
    VALUE_ERROR = 'value_error'
    COUNT = 'count'


class DataShape(str, Enum):
    NUMBER = 'number'
    NUMBER_PAIR = 'number_pair'
    NUMBER_TRIPLE = 'number_triple'
    TEMPERATURES = 'temperatures'
    POWER = 'power'
    DATA = 'data'
    BOOLEAN = 'boolean'
    PD_STATUS = 'pd_status'
    PD_PDOS = 'pd_pdos'
    PD_PROTOCOLS = 'pd_protocols'
    CLIPPING = 'clipping'
    TRIGGER_SETUP = 'trigger_setup'
    NUMBERS = 'numbers'


@dataclass(frozen=True)
class DeviceContract:
    name: str
    commands: Mapping[str, CommandShape]
    measurements: Mapping[str, DataShape]
    connect: CommandShape = CommandShape.BOOL_MESSAGE
    disconnect: CommandShape = CommandShape.BOOL
    close_arguments: Mapping[str, object] = field(default_factory=dict)
    lock_free_commands: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self):
        object.__setattr__(self, 'commands', MappingProxyType(dict(self.commands)))
        object.__setattr__(self, 'measurements', MappingProxyType(dict(self.measurements)))
        object.__setattr__(self, 'close_arguments', MappingProxyType(dict(self.close_arguments)))
        object.__setattr__(self, 'lock_free_commands', frozenset(self.lock_free_commands))
        if not self.lock_free_commands.issubset(self.commands):
            raise ValueError('Lock-free commands must be declared in the contract')


def commands(shape, names):
    return {name: shape for name in names.split()}


def measurements(shape, names):
    return {name: shape for name in names.split()}


_ac = DeviceContract('AC source', {
    **commands(CommandShape.BOOL, 'set_vf set_output'),
    'write': CommandShape.STATUS,
}, {'measure_vi': DataShape.NUMBER_TRIPLE, 'query': DataShape.DATA})

_tek_scope = DeviceContract('Diagnostic oscilloscope', {
    'write': CommandShape.BOOL,
    **commands(CommandShape.VOID, 'abort clear_abort'),
}, {'query': DataShape.DATA, 'get_waveform_raw': DataShape.DATA,
    'get_memory_depth': DataShape.NUMBER},
    lock_free_commands={'abort', 'clear_abort'})

CONTRACTS = MappingProxyType({
    'TektronixMDO34': _tek_scope,
    'TektronixMDO3024': _tek_scope,
    'TektronixMSO44': _tek_scope,
    'IT7324': _ac,
    'Chroma61602': _ac,
    'IT8514B': DeviceContract('Electronic load', commands(CommandShape.BOOL_MESSAGE,
        'set_current set_mode set_voltage set_resistance set_power set_load_mode '
        'set_output set_dynamic_mode set_current_slew trigger stop_dynamic_mode set_short'),
        {'read_vi': DataShape.NUMBER_TRIPLE}),
    'IT8512BG': DeviceContract('Electronic load', commands(CommandShape.BOOL_MESSAGE,
        'set_current set_mode set_output set_short stop_dynamic_mode local'),
        {'read_vi': DataShape.NUMBER_TRIPLE}),
    'SDM3065X': DeviceContract('Multimeter', {'write': CommandShape.STATUS},
        {'read_voltage': DataShape.NUMBER, 'query': DataShape.DATA}),
    'Keysight34461A': DeviceContract('Multimeter', {'write': CommandShape.STATUS},
        {'read_voltage': DataShape.NUMBER, 'query': DataShape.DATA}),
    'Keysight34465A': DeviceContract('Multimeter', {'write': CommandShape.STATUS},
        {'read_voltage': DataShape.NUMBER, 'query': DataShape.DATA}),
    'Chroma66205': DeviceContract('Power meter', {
        **commands(CommandShape.BOOL, 'set_integration set_integration_time configure_integration restore_integration_settings '
                   'start_integration_window stop_integration_window'),
        'write': CommandShape.STATUS,
    }, {
        **measurements(DataShape.NUMBER, 'read_power read_pf read_thd read_vrms read_irms '
            'read_freq read_apparent_power read_reactive_power'),
        **measurements(DataShape.POWER, 'read_all read_all_fetch read_all_batch'),
        'read_current_harmonics': DataShape.DATA,
        'query': DataShape.DATA, 'read_integration_settings': DataShape.DATA, 'read_integration_state': DataShape.DATA,
    }),
    'SHXTemperature': DeviceContract('Temperature meter', {}, {
        'connect_device': DataShape.NUMBER, 'read_temperatures': DataShape.TEMPERATURES,
    }),
    'SmartPlug': DeviceContract('Smart plug', commands(CommandShape.BOOL_MESSAGE,
        'switch power_cycle'), {'snapshot': DataShape.DATA}),
    'PDDecoy': DeviceContract('PD controller', {
        'set_protocol': CommandShape.BOOL_MESSAGE,
        'reset_checked': CommandShape.BOOL_MESSAGE,
        'release_cc_for_no_load': CommandShape.BOOL_MESSAGE,
        'prepare_cc_for_startup': CommandShape.BOOL_MESSAGE,
        **commands(CommandShape.VALUE_ERROR, 'set_voltage set_voltage_qc set_voltage_qc3 '
            'qc3_inc qc3_dec set_voltage_ufcs set_voltage_fcp set_voltage_scp set_voltage_afc'),
        **commands(CommandShape.VOID, 'abort clear_abort'),
    }, {
        'get_status': DataShape.PD_STATUS, 'get_ufcs_pdo': DataShape.PD_PDOS,
        'read_pd_capabilities': DataShape.PD_PDOS,
        'read_live_measurement': DataShape.DATA,
        'detect_protocols': DataShape.PD_PROTOCOLS, 'current_protocol': DataShape.DATA,
    }, close_arguments={'wait': True}, lock_free_commands={'abort', 'clear_abort'}),
    'SiglentSDS': DeviceContract('Oscilloscope', {
        'write': CommandShape.STATUS,
        **commands(CommandShape.BOOL_MESSAGE, 'setup_channel auto_scale setup_trigger '
            'autoset setup_vpp_display setup_max_display setup_dynamic_measurements prepare_single_channel '
            'clear_measurements add_measurement clear_cursors set_attenuation configure_transition_capture'),
        **commands(CommandShape.BOOL, 'set_timebase set_trigger_mode force_trigger set_acquisition_type '
                   'set_acquisition_mode arm_single_capture run_acquisition set_memory_management set_sample_rate'),
        'set_persistence': CommandShape.COUNT,
    }, {
        **measurements(DataShape.NUMBER, 'get_measurement get_timebase get_attenuation '
            'get_memory_depth get_acquisition_points get_sample_rate'),
        'get_vdiv_ofst': DataShape.NUMBER_PAIR,
        **measurements(DataShape.BOOLEAN, 'get_trigger_status wait_triggered get_persistence'),
        'check_clipping': DataShape.CLIPPING,
        'detect_active_channel': DataShape.NUMBER_TRIPLE,
        'get_trigger_setup': DataShape.TRIGGER_SETUP,
        **measurements(DataShape.NUMBERS, 'get_measurements get_measurements_from_curve'),
        **measurements(DataShape.DATA, 'query query_binary get_screenshot get_waveform '
            'get_waveform_raw get_coupling get_bandwidth get_measure_source get_trigger_mode '
            'get_trigger_state get_acquisition_type get_acquisition_mode get_memory_management'),
    }),
})
