"""Compatibility imports for built-in oscilloscope drivers."""
from ..registry import builtin_export


__all__ = ['SiglentSDS', 'TektronixMDO34', 'TektronixMDO3024', 'TektronixMSO44']


def __getattr__(name):
    return builtin_export(name, __all__)
