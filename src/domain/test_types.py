"""Canonical test identity shared by records, jobs, HTTP and export services."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TestType:
    id: str
    records: str
    lock: str
    event: str
    label: str
    run_path: str
    records_path: str
    aliases: tuple = ()
    max_records: int = 10000


TEST_TYPES = (
    TestType('efficiency', 'test_records', '_records_lock', 'data', '效率测试', '/api/run', '/api/snapshot'),
    TestType('energy_efficiency', 'energy_efficiency_records', '_energy_efficiency_lock', 'energy_efficiency_data', '七级能效测试', '/api/run/energy_efficiency', '/api/energy_efficiency/records'),
    TestType('harmonics', 'harmonics_records', '_harmonics_lock', 'harmonics_data', '谐波测试', '/api/run/harmonics', '/api/harmonics/records'),
    TestType('ripple', 'ripple_records', '_ripple_lock', 'ripple_data', '纹波测试', '/api/run/ripple', '/api/ripple/records'),
    TestType('dynamic', 'dynamic_records', '_dynamic_lock', 'dynamic_data', '动态响应', '/api/run/dynamic', '/api/dynamic/records'),
    TestType('ocp', 'ocp_records', '_ocp_lock', 'ocp_data', '过流点', '/api/run/ocp', '/api/ocp/records'),
    TestType('short_power', 'short_power_records', '_short_power_lock', 'short_power_data', '输出短路测试', '/api/run/short_power', '/api/short_power/records'),
    TestType('brown', 'brown_records', '_brown_lock', 'brown_data', '输入欠压保护', '/api/run/brown', '/api/brown/records'),
    TestType('cpscan', 'cpscan_records', '_cpscan_lock', 'cpscan_data', '恒功率扫描', '/api/run/cpscan', '/api/cpscan/records'),
    TestType('short', 'short_records', '_short_lock', 'short_data', '短路保护', '/api/run/short', '/api/short/records'),
    TestType('vds_primary', 'primary_vds_records', '_primary_vds_lock', 'primary_vds_data', '原边Vds', '/api/run/primary_vds', '/api/primary_vds/records', ('primary_vds', 'vds-primary')),
    TestType('vds_secondary', 'secondary_vds_records', '_secondary_vds_lock', 'secondary_vds_data', '副边Vds', '/api/run/secondary_vds', '/api/secondary_vds/records', ('secondary_vds', 'vds-secondary')),
    TestType('zvs', 'zvs_records', '_zvs_lock', 'zvs_data', 'ZVS波形', '/api/run/zvs', '/api/zvs/records'),
    TestType('cs', 'cs_records', '_cs_lock', 'cs_data', 'CS波形', '/api/run/cs', '/api/cs/records'),
    TestType('freecombo', 'freecombo_records', '_freecombo_lock', 'freecombo_data', '自由组合', '/api/run/freecombo', '/api/freecombo/records'),
    TestType('aging', 'aging_records', '_aging_lock', 'aging_data', '老化温度曲线', '/api/run/aging', '/api/aging/records', max_records=100000),
    TestType('waveform', 'waveform_records', '_waveform_lock', 'waveform_data', '波形分析', '', '/api/waveform/records'),
)
BY_ID = {item.id: item for item in TEST_TYPES}
_ALIASES = {alias: item.id for item in TEST_TYPES for alias in (item.id, *item.aliases)}


def normalize_test_type(value):
    """Reject unknown identities instead of silently selecting another test."""
    if not isinstance(value, str) or value not in _ALIASES:
        raise ValueError('未知测试类型: %s' % value)
    return _ALIASES[value]


def legacy_registry():
    """Compatibility view for old record callbacks and archive consumers."""
    return {('primary_vds' if item.id == 'vds_primary' else
             'secondary_vds' if item.id == 'vds_secondary' else item.id):
            {'records': item.records, 'lock': item.lock, 'sse_event': item.event,
             'test_type': item.id, 'max_records': item.max_records}
            for item in TEST_TYPES}
