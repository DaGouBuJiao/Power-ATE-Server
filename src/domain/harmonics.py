"""Parameters for the standalone AC input current harmonics measurement."""
from .single_test_parameters import _archive_form, _body, _enum
from .test_parameter_values import number


PD_FIXED_VOLTAGES = (5, 9, 12, 15, 20, 28, 36, 48)


def parse_harmonics_parameters(data):
    data = _body(data)
    protocol = _enum(data, 'protocol', 'adapter', ('adapter', 'pd'))
    ac_v = number(data.get('ac_v', 220), 'AC电压', 1, 300)
    ac_f = number(data.get('ac_f', 50), 'AC频率', 45, 65)
    use_pd = protocol == 'pd'
    current = number(data.get('current_a'), '负载电流', 0.001, 5 if use_pd else 30)
    voltage = None
    if use_pd:
        voltage = number(data.get('voltage'), 'PD电压', 5, 48)
        if voltage not in PD_FIXED_VOLTAGES:
            raise ValueError('PD电压需选择固定档位 5/9/12/15/20/28/36/48 V')
    return _archive_form(data, {
        'protocol': protocol, 'use_pd': use_pd, 'fast_charge_protocol': 'pd',
        'ac_v': ac_v, 'ac_f': ac_f, 'voltage': voltage, 'current_a': current,
        'vf_groups': [(ac_v, ac_f)], 'pd_v_list': [voltage] if use_pd else [], 'total': 1,
    })
