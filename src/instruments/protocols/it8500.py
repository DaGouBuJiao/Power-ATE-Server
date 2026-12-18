"""IT8500+ 26-byte frames; guide section 3.47 defines settings status replies."""
from dataclasses import dataclass

FRAME_SIZE = 26
STATUS_COMMAND = 0x12
STATUS_OK = 0x80
STATUS_ERRORS = {
    0x90: 'checksum error', 0xA0: 'parameter error', 0xB0: 'cannot execute',
    0xC0: 'invalid command', 0xD0: 'unknown command',
}


@dataclass(frozen=True)
class Frame:
    address: int
    command: int
    data: bytes


def encode(command, data=None, address=0):
    frame = bytearray(FRAME_SIZE)
    frame[:3] = bytes((0xAA, address & 0xFF, command & 0xFF))
    if data is not None:
        payload = bytes(data[:22])
        frame[3:3 + len(payload)] = payload
    frame[25] = sum(frame[:25]) & 0xFF
    return bytes(frame)


def decode(raw):
    if (len(raw) != FRAME_SIZE or raw[0] != 0xAA
            or sum(raw[:25]) & 0xFF != raw[25]):
        return None
    return Frame(raw[1], raw[2], bytes(raw[3:25]))


def find_frame(buffer, address, command):
    """Skip corrupt/noise/unrelated replies without accepting a NACK as data."""
    start = buffer.find(b'\xAA')
    while start >= 0 and start + FRAME_SIZE <= len(buffer):
        raw = bytes(buffer[start:start + FRAME_SIZE])
        frame = decode(raw)
        if frame is not None and frame.address == address and frame.command == command:
            return raw
        start = buffer.find(b'\xAA', start + 1)
    return None
