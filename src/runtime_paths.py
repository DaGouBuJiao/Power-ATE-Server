"""Writable deployment paths; absent overrides retain the desktop layout.

POWERTEST_CONFIG_DIR holds config.json and YAML files (without a configs/ prefix).
POWERTEST_DATA_DIR holds the existing data tree, including outputs/ and screenshots/.
State and log directories default to DATA_DIR and DATA_DIR/logs respectively when
DATA_DIR is set. Resource files always remain beside the application code.
"""
import os
import sys


def project_root():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve(variable, parts, legacy, fallback=None):
    directory = os.environ.get(variable) or fallback
    if directory:
        return os.path.join(os.path.abspath(os.path.expanduser(directory)), *parts)
    return legacy if legacy is not None else os.path.join(project_root(), *parts)


def config_path(*parts, legacy=None):
    return _resolve('POWERTEST_CONFIG_DIR', parts, legacy)


def data_path(*parts, legacy=None):
    return _resolve('POWERTEST_DATA_DIR', parts, legacy)


def state_path(*parts, legacy=None):
    return _resolve('POWERTEST_STATE_DIR', parts, legacy,
                    os.environ.get('POWERTEST_DATA_DIR'))


def log_path(*parts, legacy=None):
    data_dir = os.environ.get('POWERTEST_DATA_DIR')
    return _resolve('POWERTEST_LOG_DIR', parts, legacy,
                    os.path.join(data_dir, 'logs') if data_dir else None)


def ensure_parent(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    return path


def env_enabled(name, default=True):
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip().lower()
    if value in ('1', 'true', 'yes', 'on'):
        return True
    if value in ('0', 'false', 'no', 'off'):
        return False
    raise ValueError('%s must be 1/0, true/false, yes/no or on/off' % name)
