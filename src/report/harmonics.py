"""Shared presentation fields for measured input-current harmonics."""
from collections.abc import Mapping

from src.domain.efficiency_results import efficiency_number


HARMONICS_DETAIL_TITLE = '谐波明细'
HARMONICS_SETTINGS = (
    ('protocol', '协议'), ('ac_v', 'AC设定电压(V)'), ('ac_f', 'AC设定频率(Hz)'),
    ('pd_v', '协议电压(V)'), ('current_a', '负载设定电流(A)'),
)
HARMONICS_METRICS = (
    ('input_rms_v', '输入电压 RMS(V)'), ('input_rms_a', '输入电流 RMS(A)'),
    ('pin_w', '输入功率(W)'), ('pf', '功率因数 PF'), ('thdi_pct', '电流 THD(%)'),
    ('vout_v', '输出实测电压(V)'), ('iout_a', '输出实测电流(A)'),
)
HARMONICS_DETAIL_HEADERS = ('原记录号', '谐波次数', '输入电流 RMS(A)', '相对基波(%)')


def spectrum_rows(record):
    """Export measured orders from a valid record, preserving a reading of zero."""
    values = record.get('harmonics')
    if record.get('valid') is not True or not isinstance(values, (list, tuple)):
        return
    for harmonic in values:
        if not isinstance(harmonic, Mapping):
            continue
        order = harmonic.get('order')
        if type(order) is not int or not 1 <= order <= 40:
            continue
        yield (record.get('n'), order, efficiency_number(harmonic.get('current_a')),
               efficiency_number(harmonic.get('percent_fundamental')))
