"""Dependency and capability checks without opening instrument sessions."""
import inspect
import re

from src.domain.test_types import BY_ID, normalize_test_type
from src.instruments.client import device_contract_for


# Preserve the existing connection-manager registration/health ordering.
DEVICE_ATTRIBUTES = {
    'IT7324': 'ac',
    'SDM3065X': 'dmm',
    'IT8514B+': 'load',
    'Chroma66205': 'pwr',
    'KM003C': 'pd',
    'SiglentSDS': 'scope',
    'SHX': 'temp_meter',
    'SmartPlug': 'plug',
}
DEVICE_LABELS = {
    'IT7324': 'AC源',
    'SDM3065X': '万用表',
    'IT8514B+': '电子负载',
    'Chroma66205': '功率计',
    'KM003C': '协议诱骗器',
    'SiglentSDS': '示波器',
    'SHX': '温度仪',
    'SmartPlug': '智能插座',
}
for _index in range(2, 5):
    DEVICE_ATTRIBUTES.update({f'IT8512BG+_{_index}': f'load_{_index}', f'KM003C_{_index}': f'pd_{_index}'})
    DEVICE_LABELS.update({f'IT8512BG+_{_index}': f'load {_index}', f'KM003C_{_index}': f'PD {_index}'})
DEVICE_ORDER = tuple(DEVICE_ATTRIBUTES)

_INSTRUMENTS = {
    'ac': 'IT7324', 'dmm': 'SDM3065X', 'load': 'IT8514B+',
    'pwr': 'Chroma66205', 'pd': 'KM003C', 'scope': 'SiglentSDS', 'temp': 'SHX',
}
_SOURCES = {
    'dmm.voltage': 'SDM3065X',
    'load.voltage': 'IT8514B+', 'load.current': 'IT8514B+', 'load.power': 'IT8514B+',
    'ac.voltage': 'IT7324', 'ac.current': 'IT7324', 'ac.power': 'IT7324',
    'pwr.power': 'Chroma66205',
}
_CONDITIONS = frozenset(('wait_until', 'wait_stable', 'judge', 'recover_wait'))
_SCOPE_TESTS = frozenset(('ripple', 'dynamic', 'short', 'vds_primary', 'vds_secondary', 'zvs', 'cs'))
_TEMPLATE = re.compile(r'\{\{([\w.]+)\}\}')

# Extra commands and measurements used unconditionally by these native flows.
_NATIVE_CAPABILITIES = {
    'dynamic': {'IT8514B+': (('set_dynamic_mode', 'trigger', 'stop_dynamic_mode'), ())},
    'short': {'IT8514B+': (('set_short',), ())},
    'harmonics': {
        'IT8514B+': (('set_short', 'set_mode'), ('read_vi',)),
        'Chroma66205': ((), ('read_current_harmonics',)),
    },
    'brown': {'IT8514B+': (('set_short', 'set_mode'), ())},
    'short_power': {
        'IT8514B+': (('set_short', 'set_mode'), ()),
        'Chroma66205': (
            ('configure_integration', 'start_integration_window', 'stop_integration_window',
             'restore_integration_settings'),
            ('read_integration_settings', 'read_integration_state'),
        ),
    },
}


def _native_devices(kind, config):
    if kind == 'aging' and not config.get('vf_groups') and not config.get('use_pd'):
        # Direct legacy callers can monitor an externally powered DUT's temperature.
        return {'SHX'}
    plan = config.get('energy_efficiency_plan') or {}
    product = plan.get('product') or config.get('product') or {}
    if kind == 'energy_efficiency' and product.get('output_type') == 'multiport':
        devices = {'IT7324', 'Chroma66205'}
        for port in product.get('ports', []):
            pid = port.get('id')
            if pid not in ('port1', 'port2', 'port3', 'port4'):
                raise ValueError('Invalid multiport port ID')
            index = int(pid[-1])
            devices.add('IT8514B+' if index == 1 else f'IT8512BG+_{index}')
            if port.get('output_type', 'adjustable') == 'adjustable':
                devices.add('KM003C' if index == 1 else f'KM003C_{index}')
        return devices
    devices = {'IT7324', 'IT8514B+'}
    if kind in ('efficiency', 'energy_efficiency', 'short_power'):
        # Fresh output voltage is from the DMM, input power from Chroma.
        devices.update(('SDM3065X', 'Chroma66205'))
    elif kind == 'harmonics':
        devices.add('Chroma66205')
    elif kind == 'aging':
        devices.add('SHX')
    if kind in _SCOPE_TESTS or kind == 'short_power':
        # Disabling screenshots does not disable waveform measurements.
        devices.add('SiglentSDS')
    if kind != 'cpscan' and config.get('use_pd'):
        devices.add('KM003C')
    return devices


def _resolve(value, variables):
    """Resolve source/sweep values with the recipe's non-evaluating template rules."""
    if isinstance(value, list):
        return [_resolve(item, variables) for item in value]
    if not isinstance(value, str):
        return value
    match = _TEMPLATE.fullmatch(value)
    if match:
        return variables.get(match.group(1))
    return _TEMPLATE.sub(lambda item: '' if variables.get(item.group(1)) is None
                         else str(variables[item.group(1)]), value)


def _source_device(source, variables):
    source = _resolve(source, variables)
    if not isinstance(source, str):
        return None
    if source.startswith('temp.ch'):
        return 'SHX'
    return _SOURCES.get(source)


def _recipe_devices(steps, variables):
    devices = set()
    native_cases = set()

    def visit(children, context, depth=0):
        if depth > 5:
            raise ValueError('自由组合步骤嵌套不能超过5层')
        if not isinstance(children, (list, tuple)):
            raise ValueError('自由组合steps必须为数组')
        for step in children:
            if not isinstance(step, dict):
                raise ValueError('自由组合步骤必须为对象')
            kind = step.get('type', 'action')
            if kind == 'loop':
                # Bindings survive iterations. A source used before a sweep may
                # therefore read a different instrument on the next iteration.
                # Stop planning repeats once their public bindings stabilize;
                # no measurement, delay, computation or loop body is executed.
                for _ in range(max(1, int(step.get('count', 1)))):
                    before = dict(context)
                    visit(step.get('steps', []), context, depth + 1)
                    if context == before:
                        break
            elif kind == 'sweep':
                values = _resolve(step.get('values') or [], context)
                if isinstance(values, (list, tuple)):
                    names = step.get('vars')
                    for row in values:
                        if isinstance(names, (list, tuple)) and names:
                            cells = row if isinstance(row, (list, tuple)) else []
                            for index, name in enumerate(names):
                                value = cells[index] if index < len(cells) else None
                                context[name] = None if value == '' else value
                        else:
                            context[step.get('var', '')] = row
                        visit(step.get('steps', []), context, depth + 1)
            elif kind == 'test_case':
                case_kind = normalize_test_type(step.get('case_type'))
                case_config = step.get('config') or {}
                if not isinstance(case_config, dict):
                    raise ValueError('测试用例config必须为对象')
                devices.update(_native_devices(case_kind, case_config))
                native_cases.add(case_kind)
            elif kind == 'sampler':
                # The sampler always reads both, independent of its output fields.
                devices.update(('SHX', 'IT8514B+'))
            elif kind in _CONDITIONS:
                device = _source_device(step.get('source', 'dmm.voltage'), context)
                if device:
                    devices.add(device)
            elif kind not in ('delay', 'compute', 'record'):
                # Execution does not template-resolve instrument names.
                device = _INSTRUMENTS.get(step.get('instrument'))
                if device:
                    devices.add(device)
            # compute/record only transform or emit existing values: no I/O.

    visit(steps, dict(variables))
    return devices, native_cases


def _test_requirements(kind, config, recipe_steps, custom_recipe):
    if kind == 'waveform':
        raise ValueError('No executable flow for waveform')
    if not isinstance(config, dict):
        raise TypeError('Test configuration must be a dictionary')
    if kind == 'freecombo' or custom_recipe:
        steps = recipe_steps if recipe_steps is not None else config.get('steps', [])
        # Only custom single-test recipes inject the outer config as variables;
        # FreeCombo itself starts with an empty variable context.
        variables = config if custom_recipe and kind != 'freecombo' else {}
        required, native_cases = _recipe_devices(steps, variables)
    else:
        required = _native_devices(kind, config)
        native_cases = {kind}
    return tuple(name for name in DEVICE_ORDER if name in required), native_cases


def required_test_devices(test_type, config, recipe_steps=None, custom_recipe=False):
    """Return the minimal stable CM slot tuple for this execution plan.

    ``custom_recipe`` must match the lifecycle's actual native-vs-edited decision.
    Merely passing the unedited official recipe must not replace native algorithm
    dependencies with the display recipe's older approximations. FreeCombo always
    follows its steps. A record step alone never requires the record type's rigs.
    """
    names, _ = _test_requirements(normalize_test_type(test_type), config, recipe_steps, custom_recipe)
    return names


def require_configured_devices(configured, names):
    if isinstance(configured, frozenset):
        missing = [f'{DEVICE_LABELS[name]} ({name})' for name in names if name not in configured]
        if missing:
            raise ValueError('仪器未配置，无法启动测试：' + '、'.join(missing))


def _missing_methods(driver, required, declared):
    for name in required:
        implementation = inspect.getattr_static(driver, name, None)
        if isinstance(implementation, (classmethod, staticmethod)):
            implementation = implementation.__func__
        if not callable(implementation) or (declared is not None and name not in declared):
            yield name


def require_test_instruments(engine, test_type, config, recipe_steps=None, custom_recipe=False):
    """Check selected slots and native flow methods before a task is accepted."""
    kind = normalize_test_type(test_type)
    names, native_cases = _test_requirements(kind, config, recipe_steps, custom_recipe)
    require_configured_devices(engine.configured_devices, names)
    embedded = kind == 'freecombo' or custom_recipe
    problems = []
    for case in sorted(native_cases):
        requirements = dict(_NATIVE_CAPABILITIES.get(case, {}))
        if case == 'harmonics' and 'KM003C' in names:
            requirements['KM003C'] = ((), ('read_pd_capabilities',))
        if embedded:
            # Every embedded native case releases any short at its safety boundary.
            commands, measurements = requirements.get('IT8514B+', ((), ()))
            requirements['IT8514B+'] = (tuple(dict.fromkeys(('set_short', *commands))), measurements)
        for slot, (commands, measurements) in requirements.items():
            driver = getattr(engine, DEVICE_ATTRIBUTES[slot], None)
            contract = device_contract_for(driver)
            missing = [
                *_missing_methods(driver, commands, contract.commands if contract is not None else None),
                *_missing_methods(driver, measurements, contract.measurements if contract is not None else None),
            ]
            if missing:
                model = getattr(engine, 'device_models', {}).get(slot, slot)
                problems.append(f'{BY_ID[case].label}需要{DEVICE_LABELS[slot]} ({model}) 支持 {", ".join(missing)}')
    if problems:
        raise ValueError('仪器驱动能力不足，无法启动测试：' + '；'.join(problems))
