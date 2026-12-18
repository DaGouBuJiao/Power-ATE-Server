"""Typed application boundary around protocol drivers, with no constructor I/O.

Legacy drivers keep their public APIs for existing Flask endpoints. New business
code uses this boundary; all return interpretation is confined to one explicit
contract, rather than scattered throughout tests and application workflows.
"""
import math
import threading
from enum import Enum

from src.instruments.contracts import CONTRACTS, CommandShape, DataShape, DeviceContract
from src.instruments.results import CommandResult, MeasurementResult, ResultCode


class SessionState(str, Enum):
    DISCONNECTED = 'disconnected'
    CONNECTING = 'connecting'
    CONNECTED = 'connected'
    CLOSING = 'closing'


def _failure_code(value):
    text = str(value).strip().upper()
    if text == 'TIMEOUT' or isinstance(value, TimeoutError):
        return ResultCode.TIMEOUT
    if text == 'ERROR' or isinstance(value, OSError):
        return ResultCode.TRANSPORT_ERROR
    if text == 'CANCELLED':
        return ResultCode.CANCELLED
    return ResultCode.PROTOCOL_ERROR


def command_result(raw, shape):
    """Normalize only the declared shape; a nonempty failure tuple is not OK."""
    ok, value, message = False, None, ''
    if shape is CommandShape.BOOL and type(raw) is bool:
        ok = raw
    elif shape is CommandShape.BOOL_MESSAGE and isinstance(raw, tuple) and len(raw) >= 2:
        if type(raw[0]) is not bool:
            return CommandResult(False, ResultCode.INVALID_RESPONSE, 'Expected (bool, message)', raw=raw)
        ok, message = raw[0], str(raw[1] or '')
        value = raw[2:] if len(raw) > 2 else None
    elif shape is CommandShape.STATUS and isinstance(raw, str):
        ok, message = raw == 'OK', raw
    elif shape is CommandShape.VOID and raw is None:
        ok = True
    elif shape is CommandShape.VALUE_ERROR and isinstance(raw, tuple) and len(raw) in (2, 3):
        value, error = raw[:2]
        ok, message = error is None and _number(value), str(error or '')
    elif shape is CommandShape.COUNT and type(raw) is int:
        ok, value = raw > 0, raw
    else:
        return CommandResult(False, ResultCode.INVALID_RESPONSE, 'Unexpected command return shape', raw=raw)
    return CommandResult(ok, ResultCode.OK if ok else _failure_code(message or raw),
                         message, value, raw)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def measurement_result(raw, shape):
    value, error = raw, None
    if shape is DataShape.NUMBER:
        valid = _number(raw)
    elif shape is DataShape.NUMBER_PAIR:
        valid = isinstance(raw, (tuple, list)) and len(raw) == 2 and all(map(_number, raw))
    elif shape is DataShape.NUMBER_TRIPLE:
        valid = isinstance(raw, (tuple, list)) and len(raw) == 3 and all(map(_number, raw))
    elif shape is DataShape.TEMPERATURES:
        valid = (isinstance(raw, (tuple, list)) and len(raw) > 0
                 and all(item is None or _number(item) for item in raw)
                 and any(_number(item) for item in raw))
    elif shape is DataShape.POWER:
        valid = isinstance(raw, dict) and all(_number(raw.get(k)) for k in ('pin', 'v_rms', 'i_rms'))
    elif shape is DataShape.BOOLEAN:
        valid = type(raw) is bool
    elif shape is DataShape.PD_STATUS:
        valid = isinstance(raw, tuple) and len(raw) == 3
        if valid:
            value, error = raw[:2], raw[2]
            valid = error is None and all(map(_number, value))
    elif shape is DataShape.PD_PDOS:
        valid = isinstance(raw, tuple) and len(raw) == 3
        if valid:
            value, error = (raw[0], raw[2]), raw[1]
            valid = error is None and isinstance(raw[0], list) and _number(raw[2])
    elif shape is DataShape.PD_PROTOCOLS:
        valid = isinstance(raw, tuple) and len(raw) == 3
        if valid:
            value, error = raw[:2], raw[2]
            valid = error is None and isinstance(raw[0], list) and isinstance(raw[1], dict)
    elif shape is DataShape.CLIPPING:
        valid = isinstance(raw, tuple) and len(raw) == 2 and type(raw[0]) is bool
    elif shape is DataShape.TRIGGER_SETUP:
        valid = (isinstance(raw, dict) and type(raw.get('source')) is int
                 and raw.get('edge') in ('rise', 'fall') and _number(raw.get('level')))
    elif shape is DataShape.NUMBERS:
        valid = isinstance(raw, dict) and any(_number(value) for value in raw.values())
    else:
        valid = raw is not None and not (isinstance(raw, (str, bytes)) and not raw)
        if isinstance(raw, str) and raw in ('ERROR', 'TIMEOUT', 'CANCELLED'):
            valid = False
    return MeasurementResult(valid, ResultCode.OK if valid else _failure_code(error or raw),
                             value if valid else None, str(error or '') if not valid else '', raw)


def device_contract_for(driver) -> DeviceContract | None:
    """Resolve an explicit driver contract or its legacy built-in contract."""
    driver_type = type(driver)
    contract = getattr(driver_type, 'device_contract', None)
    if contract is not None:
        if not isinstance(contract, DeviceContract):
            raise TypeError(f'{driver_type.__name__}.device_contract must be a DeviceContract')
        return contract
    return next((CONTRACTS[cls.__name__] for cls in driver_type.__mro__
                 if cls.__name__ in CONTRACTS), None)


class InstrumentClient:
    def __init__(self, driver, contract=None):
        self.driver = driver
        self.contract = contract if contract is not None else device_contract_for(driver)
        if self.contract is None:
            raise ValueError('No instrument contract for ' + type(driver).__name__)
        # Share an existing reentrant lifecycle lock with legacy/API calls.
        candidate = getattr(driver, '_control_lock', None)
        if candidate is None:
            candidate = getattr(driver, 'lock', None)
        if candidate is None:
            candidate = getattr(driver, '_lock', None)
        self._lock = candidate if hasattr(candidate, '_is_owned') else threading.RLock()
        self._state = SessionState.DISCONNECTED

    @property
    def state(self):
        return self._state

    @property
    def connected(self):
        check = getattr(self.driver, 'is_connected', None)
        if callable(check):
            return bool(check())
        if isinstance(check, bool):
            return check
        return bool(getattr(self.driver, '_connected', False))

    def connect(self, *args, **kwargs):
        with self._lock:
            self._state = SessionState.CONNECTING
            result = self._invoke_command('connect', self.contract.connect, args, kwargs)
            self._state = SessionState.CONNECTED if result.ok else SessionState.DISCONNECTED
            if not result.ok:
                # A failed initialization must not retain a half-open lease.
                self._invoke_command('disconnect', self.contract.disconnect, (), self.contract.close_arguments)
            return result

    def disconnect(self):
        with self._lock:
            if not self.connected and not self._has_resources():
                self._state = SessionState.DISCONNECTED
                return CommandResult(True, ResultCode.OK)
            self._state = SessionState.CLOSING
            result = self._invoke_command('disconnect', self.contract.disconnect, (), self.contract.close_arguments)
            self._state = SessionState.CLOSING if self._has_resources() else SessionState.DISCONNECTED
            return result

    def _has_resources(self):
        resources = ('ser', 'dev', '_tcp', '_client', 'transport', '_close_thread')
        owners = (self.driver, getattr(self.driver, '_drv', None))
        return any(getattr(owner, name, None) is not None for owner in owners for name in resources)

    def command(self, name, *args, **kwargs):
        # Cancellation only changes a flag. Waiting for the ongoing negotiation
        # lock here would prevent it from observing that flag and releasing I/O.
        if name in self.contract.lock_free_commands:
            return self._invoke_command(name, self.contract.commands[name], args, kwargs)
        with self._lock:
            shape = self.contract.commands.get(name)
            if shape is None:
                return CommandResult(False, ResultCode.UNSUPPORTED, 'Undeclared command: ' + name)
            if not self.connected and name not in ('abort', 'clear_abort'):
                return CommandResult(False, ResultCode.NOT_CONNECTED, 'Instrument is disconnected')
            return self._invoke_command(name, shape, args, kwargs)

    def measure(self, name, *args, **kwargs):
        with self._lock:
            shape = self.contract.measurements.get(name)
            if shape is None:
                return MeasurementResult(False, ResultCode.UNSUPPORTED, message='Undeclared measurement: ' + name)
            if not self.connected:
                return MeasurementResult(False, ResultCode.NOT_CONNECTED, message='Instrument is disconnected')
            try:
                method = getattr(self.driver, name)
                raw = method(*args, **kwargs) if callable(method) else method
            except Exception as exc:
                return MeasurementResult(False, _failure_code(exc), message=str(exc))
            return measurement_result(raw, shape)

    def _invoke_command(self, name, shape, args, kwargs):
        try:
            raw = getattr(self.driver, name)(*args, **kwargs)
        except Exception as exc:
            return CommandResult(False, _failure_code(exc), str(exc))
        return command_result(raw, shape)


_CLIENT_LOCK = threading.Lock()


def create_instrument_client(driver, contract=None):
    """One boundary per driver, shared by workflows; does not connect/import USB."""
    with _CLIENT_LOCK:
        client = getattr(driver, '_instrument_client', None)
        if client is None:
            client = InstrumentClient(driver, contract)
            driver._instrument_client = client
        elif contract is not None and contract != client.contract:
            raise ValueError('A driver already has a different instrument contract')
        return client
