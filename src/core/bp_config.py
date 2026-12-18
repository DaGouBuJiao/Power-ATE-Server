"""Compatibility import; HTTP implementation lives in src.api."""
import sys
from src.api import bp_config as _implementation
sys.modules[__name__] = _implementation
