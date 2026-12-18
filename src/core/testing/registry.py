"""Executable flow registry; canonical identities belong to src.domain."""
from dataclasses import dataclass


@dataclass(frozen=True)
class FlowSpec:
    method: str
    args: tuple = ()


FLOW_REGISTRY = {
    'efficiency': FlowSpec('_test_loop'),
    'energy_efficiency': FlowSpec('_test_loop'),
    'aging': FlowSpec('_aging_test_loop'),
    'freecombo': FlowSpec('_freecombo_test_loop'),
    'harmonics': FlowSpec('_harmonics_test_loop'),
    'ripple': FlowSpec('_ripple_test_loop'),
    'dynamic': FlowSpec('_dynamic_test_loop'),
    'ocp': FlowSpec('_ocp_test_loop'),
    'short_power': FlowSpec('_short_power_test_loop'),
    'brown': FlowSpec('_brown_test_loop'),
    'cpscan': FlowSpec('_cpscan_test_loop'),
    'short': FlowSpec('_short_test_loop'),
    'vds_primary': FlowSpec('_run_vds_test', ('primary',)),
    'vds_secondary': FlowSpec('_run_vds_test', ('secondary',)),
    'zvs': FlowSpec('_zvs_test_loop'),
    'cs': FlowSpec('_cs_test_loop'),
}
