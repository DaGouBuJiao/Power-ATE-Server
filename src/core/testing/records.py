"""Canonical workflow record validation; no application or transport dependency."""
import math
from src.domain.test_types import normalize_test_type


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def normalize_record(test_type, values):
    kind = normalize_test_type(test_type)
    record = dict(values)
    if kind in ('vds_primary', 'vds_secondary'):
        record['valid'] = bool(record.get('triggered') and finite(record.get('vmax'))
                               and record.get('clipped') is False)
    elif kind == 'aging':
        # Legacy edited samplers may still submit flat channel keys.
        if not isinstance(record.get('temps'), list):
            record['temps'] = [record.get('temp.ch%d' % i) for i in range(1, 9)]
        record['temps'] = [value if finite(value) else None for value in record['temps']]
        names = record.get('names')
        if not isinstance(names, list):
            names = ['CH%d' % (i + 1) for i in range(len(record['temps']))]
        record['names'] = names[:len(record['temps'])]
        record['names'] += ['CH%d' % (i + 1) for i in range(len(record['names']), len(record['temps']))]
        record.setdefault('vout', record.get('load_v'))
        record.setdefault('iout', record.get('load_i'))
    elif kind == 'ocp' and record.get('confirmed'):
        record['confirmed'] = bool(finite(record.get('ocp_current'))
                                    and finite(record.get('ocp_voltage'))
                                    and record.get('recover_ok', True))
    return record
