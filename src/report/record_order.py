"""Stable presentation order from saved test settings, never measured outputs."""
import re

from src.domain.efficiency_results import efficiency_number


# Each tuple is one comparison level. A tuple's aliases describe the same saved
# setting in established success/failure record schemas; they are not readings.
_CURRENTS = {
    'efficiency': (('cur',),),
    'energy_efficiency': (('cur',),),
    'harmonics': (('current_a',),),
    'ripple': (('cur',),),
    'dynamic': (('cur_low',), ('cur_high',)),
    'ocp': (('start_current',),),
    'short': (('pre_current', 'load_current'),),
    'vds_primary': (('load_current',),),
    'vds_secondary': (('load_current',),),
    'zvs': (('load_current',),),
    'cs': (('load_current',),),
}
_NUMERIC_TEXT = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def _condition(row, names):
    for name in names:
        value = row.get(name)
        if isinstance(value, str) and not _NUMERIC_TEXT.fullmatch(value.strip()):
            continue
        number = efficiency_number(value)
        if number is not None and number >= 0:
            return (0, number)
    return (1, 0)


def ordered_test_records(records, kind):
    """Return a detached, stable order: input V, output setting V, load setting A.

    Missing/invalid settings follow valid nonnegative finite values at each
    comparison level. Zero and numeric strings are valid; original identities
    never participate in the sort or get rewritten. Equal conditions retain
    every occurrence in its original order.

    Dynamic points compare low then high set currents. OCP compares its scan
    start setting, not the detected trip current. Aging, continuous CP scans,
    waveform samples and generic free-combination steps retain their temporal
    or program order because sorting those traces would change their meaning.
    """
    currents = _CURRENTS.get(kind)
    if currents is None:
        return list(records)
    fields = (('ac_v',), ('pd_v',)) + currents
    return sorted(records, key=lambda row: tuple(_condition(row, names) for names in fields))
