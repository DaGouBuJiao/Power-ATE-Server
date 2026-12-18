"""Compatibility imports for the built-in instrument drivers."""
from .registry import builtin_export


__all__ = [
    'IT7324', 'Chroma61602', 'Chroma66205', 'PDDecoy',
    'SDM3065X', 'Keysight34461A', 'Keysight34465A', 'IT8514B', 'SHXTemperature',
]


def __getattr__(name):
    return builtin_export(name, __all__)
