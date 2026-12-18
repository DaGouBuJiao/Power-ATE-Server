"""Lossless, seekable storage for little-endian oscilloscope int16 samples.

The supplied archive omitted the original codec. This implementation follows
the explicit SSBS v2 layout in docs/api_doc.md: '<4sHHBIIII' (25, not 24 bytes),
then '<II' block offsets/lengths and independent LZMA streams. New files use
version=2, flags=0 and reserved=0. Both XZ and LZMA-alone streams are readable;
unknown versions/flags/layouts fail explicitly rather than becoming raw ADC
codes. Bare v1 data is identified only by its documented '.int16.bin' suffix.
No instrument I/O occurs in this module.
"""
import hashlib
import lzma
import operator
import os
import struct
import tempfile


HEADER = struct.Struct('<4sHHBIIII')
BLOCK = struct.Struct('<II')
MAGIC = b'SSBS'
VERSION = 2
BLOCK_POINTS = 2_000_000                    # 4 MB of original int16 samples
MAX_BLOCK_POINTS = 8_000_000                # bounded decompression per block
MAX_BLOCKS = 1_000_000
_UINT32_MAX = (1 << 32) - 1
_LZMA_MEMLIMIT = 256 * 1024 * 1024


class SidecarError(ValueError):
    """Invalid, corrupt, or unsupported waveform storage."""


def v2_path_for(path):
    path = os.fspath(path)
    if path.endswith('.bin2'):
        return path
    if not path.endswith('.int16.bin'):
        raise SidecarError('Unsupported sidecar suffix; expected .int16.bin or .bin2')
    return path[:-len('.int16.bin')] + '.bin2'


def _layout(stream, path):
    size = os.fstat(stream.fileno()).st_size
    if os.fspath(path).endswith('.int16.bin'):
        if size % 2:
            raise SidecarError('Truncated v1 int16 sample')
        return {'version': 1, 'total_points': size // 2, 'size': size}
    if not os.fspath(path).endswith('.bin2'):
        raise SidecarError('Unsupported sidecar suffix')
    packed = stream.read(HEADER.size)
    if len(packed) != HEADER.size:
        raise SidecarError('Truncated SSBS header')
    magic, version, flags, shift, block_points, total, count, reserved = HEADER.unpack(packed)
    if magic != MAGIC or version != VERSION or flags != 0 or reserved != 0:
        raise SidecarError('Unsupported SSBS magic/version/flags/reserved fields')
    if shift not in (0, 8) or not 1 <= block_points <= MAX_BLOCK_POINTS:
        raise SidecarError('Invalid SSBS sample encoding/block size')
    if count != (total + block_points - 1) // block_points or count > MAX_BLOCKS:
        raise SidecarError('Invalid SSBS block count')
    table_end = HEADER.size + count * BLOCK.size
    if table_end > size:
        raise SidecarError('Truncated SSBS block table')
    entries, expected_offset = [], table_end
    for _ in range(count):
        offset, length = BLOCK.unpack(stream.read(BLOCK.size))
        if offset != expected_offset or length == 0 or length > size - offset:
            raise SidecarError('Invalid SSBS block offset/length')
        entries.append((offset, length))
        expected_offset += length
    if expected_offset != size:
        raise SidecarError('Trailing or missing SSBS block data')
    return {'version': version, 'code_shift': shift, 'block_points': block_points,
            'total_points': total, 'entries': entries, 'size': size}


def _decode(stream, layout, index):
    offset, length = layout['entries'][index]
    points = min(layout['block_points'], layout['total_points'] - index * layout['block_points'])
    expected = points * (1 if layout['code_shift'] == 8 else 2)
    # A forged length must not turn a small range request into an unbounded read.
    if length > expected + 1024 * 1024:
        raise SidecarError('SSBS compressed block is implausibly large')
    stream.seek(offset)
    packed = stream.read(length)
    if len(packed) != length:
        raise SidecarError('Truncated SSBS compressed block')
    try:
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_AUTO, memlimit=_LZMA_MEMLIMIT)
        raw = decoder.decompress(packed, max_length=expected + 1)
    except lzma.LZMAError as exc:
        raise SidecarError('Corrupt SSBS LZMA block') from exc
    if len(raw) != expected or not decoder.eof or decoder.unused_data:
        raise SidecarError('SSBS decoded block size/stream boundary mismatch')
    if layout['code_shift'] == 8:
        restored = bytearray(points * 2)
        restored[1::2] = raw                 # exact signed-int16 high-byte restore
        return bytes(restored)
    return raw


def total_points(path):
    with open(path, 'rb') as stream:
        return _layout(stream, path)['total_points']


def read_points(path, start=0, stop=None):
    """Read [start, stop), clamped to the record, as original int16 bytes."""
    start = operator.index(start)
    stop = None if stop is None else operator.index(stop)
    with open(path, 'rb') as stream:
        layout = _layout(stream, path)
        total = layout['total_points']
        start = max(0, min(start, total))
        stop = total if stop is None else max(0, min(stop, total))
        if stop <= start:
            return b''
        if layout['version'] == 1:
            stream.seek(start * 2)
            raw = stream.read((stop - start) * 2)
            if len(raw) != (stop - start) * 2:
                raise SidecarError('V1 sidecar changed during read')
            return raw
        result = bytearray()
        block_points = layout['block_points']
        for index in range(start // block_points, (stop - 1) // block_points + 1):
            raw = _decode(stream, layout, index)
            lo = max(0, start - index * block_points)
            hi = min(len(raw) // 2, stop - index * block_points)
            result.extend(raw[lo * 2:hi * 2])
        return bytes(result)


def _metadata(layout, digest):
    raw_bytes = layout['total_points'] * 2
    return {'version': layout['version'], 'total_points': layout['total_points'],
            'raw_bytes': raw_bytes, 'packed_bytes': layout['size'],
            'ratio': round(100.0 * layout['size'] / raw_bytes, 4) if raw_bytes else 0.0,
            'blocks': len(layout.get('entries', ())), 'code_shift': layout.get('code_shift', 0),
            'block_points': layout.get('block_points', 0), 'raw_sha256': digest,
            'header_bytes': HEADER.size if layout['version'] == VERSION else 0}


def validate(path):
    """Validate every block and return metadata plus the restored raw SHA-256."""
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        layout = _layout(stream, path)
        if layout['version'] == 1:
            stream.seek(0)
            while True:
                raw = stream.read(BLOCK_POINTS * 2)
                if not raw:
                    break
                digest.update(raw)
        else:
            for index in range(len(layout['entries'])):
                digest.update(_decode(stream, layout, index))
        return _metadata(layout, digest.hexdigest())


def _sync_directory(directory):
    if os.name == 'nt':
        return
    try:
        fd = os.open(directory, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass                                # not supported on all filesystems


def build_v2(path, progress=None, block_points=BLOCK_POINTS):
    """Atomically publish a lossless v2; never modify or remove the v1 source.

    Scan every low byte before choosing shift=8, then compare both full scans'
    SHA-256. Reopen the current source for a final bounded hash before publishing,
    because a buffered reader and unchanged timestamps can hide in-place writes.
    A pre-existing target is preserved; callers may validate/reuse it explicitly.
    """
    path = os.fspath(path)
    target = v2_path_for(path)
    block_points = operator.index(block_points)
    if target == path or not 1 <= block_points <= MAX_BLOCK_POINTS:
        raise SidecarError('Expected v1 source and a valid compression block size')
    if os.path.exists(target):
        raise FileExistsError(target)
    temporary = None
    try:
        with open(path, 'rb') as source:
            before = os.fstat(source.fileno())
            total = _layout(source, path)['total_points']
            count = (total + block_points - 1) // block_points
            if total > _UINT32_MAX or count > MAX_BLOCKS:
                raise SidecarError('Record exceeds SSBS v2 integer limits')
            first_digest, low_zero = hashlib.sha256(), True
            source.seek(0)
            while True:
                raw = source.read(BLOCK_POINTS * 2)
                if not raw:
                    break
                first_digest.update(raw)
                low_zero = low_zero and raw[::2].count(0) == len(raw) // 2
            shift = 8 if total and low_zero else 0
            source.seek(0)
            directory = os.path.dirname(os.path.abspath(target))
            with tempfile.NamedTemporaryFile(mode='w+b', prefix=os.path.basename(target) + '.',
                                             suffix='.tmp', dir=directory, delete=False) as output:
                temporary = output.name
                output.write(HEADER.pack(MAGIC, VERSION, 0, shift, block_points, total, count, 0))
                output.write(b'\x00' * (count * BLOCK.size))
                entries, second_digest = [], hashlib.sha256()
                if progress is not None:
                    progress(0, total)
                for index in range(count):
                    points = min(block_points, total - index * block_points)
                    raw = source.read(points * 2)
                    if len(raw) != points * 2 or (shift == 8 and any(raw[::2])):
                        raise SidecarError('Source changed during compression')
                    second_digest.update(raw)
                    packed = lzma.compress(raw[1::2] if shift == 8 else raw, preset=6)
                    offset = output.tell()
                    if offset + len(packed) > _UINT32_MAX:
                        raise SidecarError('Compressed record exceeds SSBS v2 offset limits')
                    entries.append((offset, len(packed)))
                    output.write(packed)
                    if progress is not None:
                        progress(min((index + 1) * block_points, total), total)
                after = os.fstat(source.fileno())
                current = os.stat(path)
                def identity(value):
                    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns
                if (identity(before) != identity(after) or identity(before) != identity(current)
                        or first_digest.digest() != second_digest.digest()):
                    raise SidecarError('Source changed during compression')
                output.seek(HEADER.size)
                for entry in entries:
                    output.write(BLOCK.pack(*entry))
                output.flush()
                os.fsync(output.fileno())
            # Decode before publication; malformed output cannot replace a valid target.
            with open(temporary, 'rb') as check:
                layout = _layout(check, target)
                digest = hashlib.sha256()
                for index in range(count):
                    digest.update(_decode(check, layout, index))
                if digest.digest() != first_digest.digest():
                    raise SidecarError('Compressed record failed lossless validation')
                info = _metadata(layout, digest.hexdigest())
            # A fresh handle observes writes made after the compression reader
            # prefetched a small record, including writes during validation.
            with open(path, 'rb') as current_source:
                current_before = os.fstat(current_source.fileno())
                current_digest = hashlib.sha256()
                while True:
                    raw = current_source.read(BLOCK_POINTS * 2)
                    if not raw:
                        break
                    current_digest.update(raw)
                current_after = os.fstat(current_source.fileno())
                if (identity(before) != identity(current_before)
                        or identity(before) != identity(current_after)
                        or identity(before) != identity(os.stat(path))
                        or current_digest.digest() != first_digest.digest()):
                    raise SidecarError('Source changed during compression')
            if os.path.exists(target):
                raise FileExistsError(target)
            os.replace(temporary, target)
            temporary = None
            _sync_directory(directory)
            return info
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
