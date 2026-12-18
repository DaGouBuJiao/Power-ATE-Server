"""Bounded USBTMC interface clear, borrowing an already owned PyUSB lease.

USBTMC 1.00 4.2.1.1: never read an idle Bulk-IN endpoint. Only a successful
INITIATE_CLEAR followed by PENDING/bmClear.D0 authorizes draining queued data.
The caller retains its USB lock and one deadline throughout the split request.
"""
import time

from src.instruments.comm_adapter.byte_transport import error_code
from src.instruments.results import CommandResult, ResultCode


def _drain_to_short(incoming, packet_size, deadline, budget):
    while True:
        if budget['reads'] >= 16 or budget['bytes'] >= 16384:
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC recovery FIFO drain limit reached')
        read_size = min(packet_size * 2, 16384 - budget['bytes'])
        data = bytes(incoming.read(read_size, timeout=deadline.milliseconds()))
        budget['reads'] += 1
        budget['bytes'] += len(data)
        if len(data) > read_size or budget['bytes'] > 16384:
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC recovery FIFO exceeds byte limit')
        if len(data) < read_size:
            # Native reads absorb a terminating ZLP: 512 returned for a 1024
            # request is already complete, even though 512 is one whole packet.
            return CommandResult(True, ResultCode.OK)


def _abort_bulk_in(device, incoming, tag, packet_size, deadline, budget):
    """USBTMC 4.2.1.4/5: abort one outstanding transfer before whole-message clear."""
    reply = bytes(device.ctrl_transfer(0xA2, 3, tag, incoming.bEndpointAddress, 2,
                                       timeout=deadline.milliseconds()))
    if len(reply) != 2:
        return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'Invalid USBTMC INITIATE_ABORT_BULK_IN response')
    if reply[0] == 0x81:
        # No matching active transfer. This is not abort success or permission
        # to read; whole-message CLEAR must still confirm synchronization.
        return CommandResult(True, ResultCode.OK, value='no matching transfer')
    if reply != bytes([1, tag]):
        return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC Bulk-IN abort was not acknowledged')
    drained = _drain_to_short(incoming, packet_size, deadline, budget)
    if not drained.ok:
        return drained
    while budget['polls'] < 32:
        budget['polls'] += 1
        state = bytes(device.ctrl_transfer(0xA2, 4, 0, incoming.bEndpointAddress, 8,
                                           timeout=deadline.milliseconds()))
        if len(state) != 8 or state[1] not in (0, 1) or state[2:4] != b'\0\0':
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'Invalid USBTMC Bulk-IN abort status')
        if state[:2] == b'\x01\x00':
            return CommandResult(True, ResultCode.OK)
        if state[0] != 2:
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC Bulk-IN abort failed')
        if state[1] == 1:
            drained = _drain_to_short(incoming, packet_size, deadline, budget)
            if not drained.ok:
                return drained
        time.sleep(min(0.01, deadline.remaining))
    return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC recovery status poll limit reached')


def clear_usbtmc(device, interface, outgoing, incoming, deadline, *, abort_tag=None,
                 clear_input_halt=False):
    """Clear transport queues, without reset, SCPI setup, or command replay."""
    budget = {'polls': 0, 'reads': 0, 'bytes': 0}
    try:
        packet_size = getattr(incoming, 'wMaxPacketSize', 512)
        if type(packet_size) is not int or not 1 <= packet_size <= 1024:
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'Invalid USBTMC endpoint packet size')
        if clear_input_halt:
            # A known input EPIPE is a host pipe condition, not cleared by the
            # device's class CLEAR. Do this before starting any split request.
            deadline.milliseconds()
            device.clear_halt(incoming.bEndpointAddress)
            if deadline.expired:
                return CommandResult(False, ResultCode.TIMEOUT, 'USBTMC input-halt clear deadline expired')
        if abort_tag is not None:
            if type(abort_tag) is not int or not 1 <= abort_tag <= 255:
                return CommandResult(False, ResultCode.INVALID_ARGUMENT, 'Invalid USBTMC abort tag')
            aborted = _abort_bulk_in(device, incoming, abort_tag, packet_size, deadline, budget)
            if not aborted.ok:
                return aborted
        if budget['polls'] >= 32:
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC recovery status poll limit reached')
        started = bytes(device.ctrl_transfer(0xA1, 5, 0, interface, 1,
                                             timeout=deadline.milliseconds()))
        if started != b'\x01':
            return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC INITIATE_CLEAR was not acknowledged')
        while budget['polls'] < 32:
            budget['polls'] += 1
            state = bytes(device.ctrl_transfer(0xA1, 6, 0, interface, 2,
                                               timeout=deadline.milliseconds()))
            if len(state) != 2 or state[1] not in (0, 1):
                return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'Invalid USBTMC CHECK_CLEAR_STATUS response')
            if state == b'\x01\x00':
                # PyUSB clear_halt has no timeout argument. Check the same
                # deadline on both sides and never send SCPI after a late return.
                deadline.milliseconds()
                device.clear_halt(outgoing.bEndpointAddress)
                if deadline.expired:
                    return CommandResult(False, ResultCode.TIMEOUT, 'USBTMC clear deadline expired')
                return CommandResult(True, ResultCode.OK)
            if state[0] != 2:
                return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC clear failed or returned an invalid status')
            if state[1] == 1:
                # Only this class reply authorizes an otherwise idle IN read.
                drained = _drain_to_short(incoming, packet_size, deadline, budget)
                if not drained.ok:
                    return drained
            time.sleep(min(0.01, deadline.remaining))
        return CommandResult(False, ResultCode.PROTOCOL_ERROR, 'USBTMC clear status poll limit reached')
    except Exception as exc:
        return CommandResult(False, error_code(exc), 'USBTMC clear failed: %s' % exc)
