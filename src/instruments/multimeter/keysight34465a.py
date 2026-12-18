"""Keysight Truevolt 34465A; shares the 34461A USBTMC and DCV protocol."""
from src.instruments.multimeter.keysight34461a import Keysight34461A


class Keysight34465A(Keysight34461A):
    SUPPORTED_MODELS = ('34465A',)
    model = 'Keysight34465A'
