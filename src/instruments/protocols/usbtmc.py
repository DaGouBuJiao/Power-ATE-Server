"""A USBTMC text transaction over the typed byte interface, without native I/O.

The caller owns its device lifecycle lock and bTag. This function only sequences
frames; USB backend selection, errors and deadlines belong to the byte adapter.
"""
import time
import struct

from src.instruments.comm_adapter.usbtmc_transport import (
    build_in_request_frame, build_out_frame, next_btag, parse_in_message,
)
from src.instruments.results import MeasurementResult, ResultCode


def query_text(wire, command, btag, deadline, read_size=512, *, max_transfers=1,
               max_message_size=4096, read_buffer_size=None):
    """Send one SCPI query and request bounded response transfers until EOM.

    Keysight opts into continuation; legacy callers keep their one-transfer
    policy. Each response needs its own IN request/tag, while all transfers
    share the original deadline. A numeric prefix without EOM is never a value.
    """
    read_buffer_size = read_size if read_buffer_size is None else read_buffer_size
    if (type(read_size) is not int or not 12 < read_size <= 65536
            or type(max_transfers) is not int or not 1 <= max_transfers <= 64
            or type(max_message_size) is not int or not 0 < max_message_size <= 65536
            or type(read_buffer_size) is not int or not read_size <= read_buffer_size <= 131072):
        return MeasurementResult(False, ResultCode.INVALID_ARGUMENT,
                                 message='Invalid USBTMC response bounds'), btag
    command_result = wire.write(build_out_frame(btag, command.encode('ascii')), deadline)
    if not command_result.ok:
        return MeasurementResult(False, command_result.code, message=command_result.message), btag
    btag = next_btag(btag)
    time.sleep(min(0.05, deadline.remaining))
    response = bytearray()
    reads = 0
    for transfer in range(max_transfers):
        if deadline.expired:
            return MeasurementResult(False, ResultCode.TIMEOUT,
                                     message='USBTMC response deadline expired'), btag
        remaining = max_message_size - len(response)
        if reads >= max_transfers * 2:
            return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                                     message='USBTMC receive operation limit reached'), btag
        if remaining <= 0:
            return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                                     message='USBTMC message exceeds text response limit'), btag
        expected_tag = btag
        request_size = min(read_size - 12, remaining)
        request = wire.write(build_in_request_frame(btag, request_size), deadline)
        if not request.ok:
            return MeasurementResult(False, request.code, message=request.message,
                                     raw=_failure_frame(None, expected_tag, transfer, max_transfers)), btag
        btag = next_btag(btag)
        time.sleep(min(0.08, deadline.remaining))
        if deadline.expired:
            return MeasurementResult(False, ResultCode.TIMEOUT,
                                     message='USBTMC response deadline expired',
                                     raw=_failure_frame(None, expected_tag, transfer, max_transfers)), btag
        incoming = wire.read(read_buffer_size, deadline)
        reads += 1
        if not incoming.ok:
            return (MeasurementResult(False, incoming.code, message=incoming.message,
                                      raw=_failure_frame(incoming.raw, expected_tag, transfer, max_transfers))
                    if max_transfers > 1 else incoming), btag
        if deadline.expired:
            return MeasurementResult(False, ResultCode.TIMEOUT,
                                     message='USBTMC response arrived after deadline',
                                     raw=_failure_frame(incoming.value, expected_tag, transfer, max_transfers)), btag
        frame = bytes(incoming.value)
        # The first USB packet must contain the full header (USBTMC 3.3).
        valid_header = (len(frame) >= 12 and frame[0] == 2 and frame[1] == expected_tag
                        and frame[1] != 0 and frame[2] == (~frame[1] & 0xff))
        declared = struct.unpack('<I', frame[4:8])[0] if valid_header else request_size + 1
        if not valid_header or declared > request_size or len(frame) > read_buffer_size:
            return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                                     message='Incomplete or mismatched USBTMC text frame',
                                     raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
        # Remaining packets of the same outstanding transfer carry payload only.
        # They do not send another IN request or restart the command/deadline.
        while len(frame) < 12 + declared and max_transfers > 1:
            if reads >= max_transfers * 2 or deadline.expired:
                return MeasurementResult(False, ResultCode.TIMEOUT if deadline.expired else ResultCode.INVALID_RESPONSE,
                                         message='Incomplete USBTMC transfer payload',
                                         raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
            fragment = wire.read(read_buffer_size, deadline)
            reads += 1
            if not fragment.ok:
                return MeasurementResult(False, fragment.code, message=fragment.message,
                                         raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
            if deadline.expired:
                return MeasurementResult(False, ResultCode.TIMEOUT,
                                         message='USBTMC response arrived after deadline',
                                         raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
            frame += bytes(fragment.value)
            if len(frame) > read_buffer_size + 12 + request_size:
                return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                                         message='USBTMC transfer exceeds receive bound',
                                         raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
        message = parse_in_message(frame, expected_tag)
        if message is None or (max_transfers > 1 and len(frame) > 12 + declared + 3):
            return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                                     message='Incomplete or mismatched USBTMC text frame',
                                     raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag
        response.extend(message.payload)
        if message.eom:
            text = response.decode('ascii', 'replace').strip()
            if not text:
                return MeasurementResult(False, ResultCode.INVALID_RESPONSE, message='Empty text response'), btag
            return MeasurementResult(True, ResultCode.OK, text), btag
    return MeasurementResult(False, ResultCode.INVALID_RESPONSE,
                             message='Incomplete or mismatched USBTMC text frame (EOM not received)',
                             raw=_failure_frame(frame, expected_tag, transfer, max_transfers)), btag


def _failure_frame(frame, expected_tag, transfer, max_transfers):
    # Preserve legacy diagnostics. Multi-transfer callers need the failing
    # request's tag, rather than the first request's tag, for useful recovery.
    return ({'frame': frame, 'expected_tag': expected_tag, 'transfer': transfer + 1}
            if max_transfers > 1 else frame)
