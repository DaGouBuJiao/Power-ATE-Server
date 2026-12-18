"""Instrument outcomes, independent of protocol, transport and application code."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Generic, TypeVar

T = TypeVar('T')


class ResultCode(str, Enum):
    OK = 'ok'
    NOT_CONNECTED = 'not_connected'
    TIMEOUT = 'timeout'
    TRANSPORT_ERROR = 'transport_error'
    PROTOCOL_ERROR = 'protocol_error'
    INVALID_RESPONSE = 'invalid_response'
    INVALID_ARGUMENT = 'invalid_argument'
    UNSUPPORTED = 'unsupported'
    CANCELLED = 'cancelled'


@dataclass(frozen=True)
class CommandResult:
    ok: bool
    code: ResultCode
    message: str = ''
    value: object = None
    raw: object = field(default=None, repr=False)

    def __bool__(self):
        raise TypeError('Use result.ok explicitly; a result is not a boolean')


@dataclass(frozen=True)
class MeasurementResult(Generic[T]):
    ok: bool
    code: ResultCode
    value: T | None = None
    message: str = ''
    raw: object = field(default=None, repr=False)

    def __bool__(self):
        raise TypeError('Use result.ok explicitly; a zero/False reading can be valid')
