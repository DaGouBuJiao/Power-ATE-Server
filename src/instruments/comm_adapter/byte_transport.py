"""Typed byte I/O adapters; protocol codecs never depend on a native backend.

Adapters borrow already-created handles. Constructors neither import USB nor
open a socket/serial port. A Deadline is shared across write/read fragments.
"""
import threading
from typing import Protocol

from src.instruments.comm_adapter.deadline import Deadline
from src.instruments.results import CommandResult, MeasurementResult, ResultCode


def error_code(exc):
    if isinstance(exc, TimeoutError) or type(exc).__name__.endswith('TimeoutError'):
        return ResultCode.TIMEOUT
    # pyserial's timeout exception is named SerialTimeoutException.
    if type(exc).__name__ == 'SerialTimeoutException':
        return ResultCode.TIMEOUT
    return ResultCode.TRANSPORT_ERROR


class ByteTransport(Protocol):
    def write(self, data: bytes, deadline: Deadline) -> CommandResult: ...
    def read(self, size: int, deadline: Deadline) -> MeasurementResult[bytes]: ...
    def close(self) -> CommandResult: ...


class SerialByteTransport:
    def __init__(self, handle, lock=None):
        self.handle = handle
        self.lock = lock or threading.RLock()

    def write(self, data, deadline):
        with self.lock:
            if deadline.expired:
                return CommandResult(False, ResultCode.TIMEOUT)
            previous = getattr(self.handle, 'write_timeout', None)
            try:
                if hasattr(self.handle, 'write_timeout'):
                    self.handle.write_timeout = deadline.remaining
                count = self.handle.write(data)
                if count != len(data):
                    return CommandResult(False, ResultCode.TRANSPORT_ERROR, 'Short serial write')
                return CommandResult(True, ResultCode.OK)
            except Exception as exc:
                return CommandResult(False, error_code(exc), str(exc))
            finally:
                if hasattr(self.handle, 'write_timeout'):
                    self.handle.write_timeout = previous

    def read(self, size, deadline):
        with self.lock:
            if deadline.expired:
                return MeasurementResult(False, ResultCode.TIMEOUT)
            previous = getattr(self.handle, 'timeout', None)
            try:
                if hasattr(self.handle, 'timeout'):
                    self.handle.timeout = deadline.remaining
                data = bytes(self.handle.read(size))
                return MeasurementResult(bool(data), ResultCode.OK if data else ResultCode.TIMEOUT,
                                         data if data else None)
            except Exception as exc:
                return MeasurementResult(False, error_code(exc), message=str(exc))
            finally:
                if hasattr(self.handle, 'timeout'):
                    self.handle.timeout = previous

    def read_exact(self, size, deadline):
        with self.lock:
            data = bytearray()
            while len(data) < size:
                result = self.read(size - len(data), deadline)
                if not result.ok:
                    return MeasurementResult(False, result.code, message=result.message, raw=bytes(data))
                data.extend(result.value)
            return MeasurementResult(True, ResultCode.OK, bytes(data))

    def query_line(self, command, timeout):
        """SCPI line framing, with one budget for send and every response fragment."""
        with self.lock:
            deadline = Deadline(timeout)
            try:
                self.handle.reset_input_buffer()
            except Exception as exc:
                return MeasurementResult(False, error_code(exc), message=str(exc))
            result = self.write((command.rstrip('\n') + '\n').encode('ascii'), deadline)
            if not result.ok:
                return MeasurementResult(False, result.code, message=result.message)
            data = bytearray()
            while not deadline.expired:
                # Read a byte when no buffer is ready; the serial timeout carries
                # the remaining budget, rather than a busy poll or fixed sleep.
                try:
                    count = min(max(self.handle.in_waiting, 1), 65536)
                except Exception as exc:
                    return MeasurementResult(False, error_code(exc), message=str(exc))
                fragment = self.read(count, deadline)
                if not fragment.ok:
                    return MeasurementResult(False, fragment.code, message=fragment.message, raw=bytes(data))
                data.extend(fragment.value)
                if b'\n' in data:
                    completed = data.decode('ascii', 'replace').split('\n')[:-1]
                    lines = [line.strip() for line in completed if line.strip()]
                    if lines:
                        return MeasurementResult(True, ResultCode.OK, lines[-1])
                    return MeasurementResult(False, ResultCode.INVALID_RESPONSE, raw=bytes(data))
            return MeasurementResult(False, ResultCode.TIMEOUT, raw=bytes(data))

    def close(self):
        with self.lock:
            try:
                self.handle.close()
                return CommandResult(True, ResultCode.OK)
            except Exception as exc:
                return CommandResult(False, error_code(exc), str(exc))


class UsbByteTransport:
    """WinUSB/libusb common interface; native writes guarantee all bytes or raise."""
    def __init__(self, handle):
        self.handle = handle

    def write(self, data, deadline):
        try:
            self.handle.write(data, timeout=deadline.milliseconds())
            return CommandResult(True, ResultCode.OK)
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))

    def read(self, size, deadline):
        try:
            data = self.handle.read(size, timeout=deadline.milliseconds())
            return MeasurementResult(bool(data), ResultCode.OK if data else ResultCode.INVALID_RESPONSE,
                                     bytes(data) if data else None)
        except Exception as exc:
            return MeasurementResult(False, error_code(exc), message=str(exc))

    def close(self):
        try:
            self.handle.dispose()
            return CommandResult(True, ResultCode.OK)
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))


class TcpByteTransport:
    def __init__(self, handle):
        self.handle = handle

    def write(self, data, deadline):
        if deadline.expired:
            return CommandResult(False, ResultCode.TIMEOUT)
        try:
            if self.handle.write_bytes(data, timeout=deadline.remaining):
                return CommandResult(True, ResultCode.OK)
            error = self.handle.last_error
            return CommandResult(False, error_code(error), str(error or 'TCP disconnected'))
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))

    def read(self, size, deadline):
        if deadline.expired:
            return MeasurementResult(False, ResultCode.TIMEOUT)
        try:
            data = self.handle.read_chunk(size, deadline.remaining)
            return MeasurementResult(bool(data), ResultCode.OK if data else ResultCode.TRANSPORT_ERROR,
                                     data if data else None)
        except Exception as exc:
            return MeasurementResult(False, error_code(exc), message=str(exc))

    def close(self):
        try:
            self.handle.disconnect()
            return CommandResult(True, ResultCode.OK)
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))


class EndpointByteTransport:
    """Borrow PyUSB endpoints; their lease remains owned by the instrument."""
    def __init__(self, outgoing, incoming, close=None):
        self.outgoing = outgoing
        self.incoming = incoming
        self._close = close

    def write(self, data, deadline):
        try:
            count = self.outgoing.write(data, timeout=deadline.milliseconds())
            if count != len(data):
                return CommandResult(False, ResultCode.TRANSPORT_ERROR, 'Short USB endpoint write')
            return CommandResult(True, ResultCode.OK)
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))

    def read(self, size, deadline):
        try:
            data = bytes(self.incoming.read(size, timeout=deadline.milliseconds()))
            return MeasurementResult(bool(data), ResultCode.OK if data else ResultCode.INVALID_RESPONSE,
                                     data if data else None)
        except Exception as exc:
            return MeasurementResult(False, error_code(exc), message=str(exc))

    def close(self):
        try:
            if self._close is not None:
                self._close()
            return CommandResult(True, ResultCode.OK)
        except Exception as exc:
            return CommandResult(False, error_code(exc), str(exc))

