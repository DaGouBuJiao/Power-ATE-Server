# -*- coding: utf-8 -*-
"""仪器抽象基类: 定义所有仪器的统一接口"""
import threading
from abc import ABCMeta, abstractmethod
from enum import Enum


class DeviceState(Enum):
    DISCONNECTED = 0
    CONNECTING = 1
    CONNECTED = 2
    DEGRADED = 3
    RECONNECTING = 4


class InstrumentBase(metaclass=ABCMeta):

    def __init__(self, name='Instrument', timeout_ms=5000):
        self.name = name
        self._name = name
        self.timeout_ms = timeout_ms
        self._connected = False
        self.lock = threading.Lock()
        self._state = DeviceState.DISCONNECTED
        self._last_error = None
        self._retry_count = 0
        self._max_retries = 3
        self.transport = None

    def get_state(self):
        return self._state

    def get_info(self):
        return {
            'name': self._name,
            'state': self._state.name,
            'connected': self._connected,
            'last_error': str(self._last_error) if self._last_error else None,
        }

    def _set_state(self, state, error=None):
        self._state = state
        if error is not None:
            self._last_error = error

    @abstractmethod
    def connect(self):
        raise NotImplementedError

    @abstractmethod
    def disconnect(self):
        raise NotImplementedError

    def is_connected(self):
        return self._connected

    def write(self, cmd):
        if self.transport is not None and hasattr(self.transport, 'write'):
            return self.transport.write(cmd)
        raise NotImplementedError(
            f"{self._name}: write() 未实现且无可用 transport")

    def query(self, cmd):
        if self.transport is not None and hasattr(self.transport, 'query'):
            return self.transport.query(cmd)
        raise NotImplementedError(
            f"{self._name}: query() 未实现且无可用 transport")

    def health_check(self):
        try:
            resp = self.query('*IDN?')
            ok = bool(resp and str(resp).strip() not in ('ERROR', 'TIMEOUT'))
            if ok:
                self._state = DeviceState.CONNECTED
                self._last_error = None
            else:
                self._state = DeviceState.DEGRADED
                self._last_error = 'empty *IDN? response'
            return ok
        except Exception as e:
            self._last_error = e
            self._state = DeviceState.DEGRADED
            return False

    def reset_connection(self):
        if self.transport is not None:
            try:
                close_fn = getattr(self.transport, 'close', None)
                if callable(close_fn):
                    close_fn()
            except Exception as e:
                self._last_error = e
            self.transport = None
        self._connected = False
        self._state = DeviceState.DISCONNECTED
        self._retry_count = 0

    def reset(self):
        try:
            self.write('*RST')
        except Exception:
            pass

    def clear_status(self):
        try:
            self.write('*CLS')
        except Exception:
            pass

    def read_idn(self):
        try:
            return self.query('*IDN?')
        except Exception:
            return ''

    def close(self):
        try:
            self.disconnect()
        except Exception:
            pass

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
