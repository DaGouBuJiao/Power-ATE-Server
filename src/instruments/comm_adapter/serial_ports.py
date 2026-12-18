"""Resolve Linux serial enumeration paths to stable aliases without opening them."""
import glob
import os
import sys
import threading


SERIAL_DISCOVERY_LOCK = threading.RLock()


def serial_open_kwargs():
    """Use an exclusive flock among cooperating Linux serial users."""
    return {'exclusive': True} if sys.platform.startswith('linux') else {}


def prioritize_serial_ports(ports, preferred_vid):
    """Probe the known adapter first, retaining protocol fallback for other models."""
    ports = list(ports)
    return sorted(ports, key=lambda port: getattr(port, 'vid', None) != preferred_vid)


def stable_serial_port(port):
    if not sys.platform.startswith('linux') or not isinstance(port, (str, os.PathLike)):
        return port
    path = os.fspath(port)
    if not path.startswith('/dev/') or (path.startswith('/dev/serial/by-id/') or path.startswith('/dev/serial/by-path/')):
        return port
    target = os.path.realpath(path)
    for alias in sorted(glob.glob('/dev/serial/by-id/*')):
        if os.path.realpath(alias) == target:
            return alias
    return port


def serial_port_key(port):
    """Compare Linux aliases by target; Windows COM names remain case insensitive."""
    path = str(port)
    if sys.platform.startswith('linux') and path.startswith('/dev/'):
        return os.path.realpath(path)
    return path.upper()
