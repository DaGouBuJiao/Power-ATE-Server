"""Compatibility entry point for the current efficiency display order."""
from src.report.record_order import ordered_test_records


def ordered_efficiency_records(records):
    """Sort saved AC/output/current settings without modifying raw identities."""
    return ordered_test_records(records, 'efficiency')
