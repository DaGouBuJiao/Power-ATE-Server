"""Bounded VXI-11 core client using only the Python standard library.

The port is the portmapper port (normally 111), not a guessed instrument
socket port. Only create_link, device_write, device_read and destroy_link are
implemented; asynchronous abort, locking and SRQ are intentionally absent.
Hosts must be explicit IPv4 addresses: synchronous DNS resolution does not
honor Python socket deadlines. Session cleanup has a one-second budget.
Wire formats: VXI-11 revision 1.0, RFC 1833 and RFC 5531 section 11.
"""
import ipaddress
import secrets
import socket
import struct
import threading

from src.instruments.comm_adapter.deadline import Deadline


class VXI11RPCError(OSError):
    """RPC rejection, invalid record or invalid XDR (not a device error)."""


class VXI11DeviceError(OSError):
    """A fully received VXI-11 response with a nonzero device error code."""

    def __init__(self, operation, code):
        self.operation = operation
        self.code = code
        super().__init__('VXI-11 %s device error %d' % (operation, code))


class _XDR:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def uint(self):
        if len(self.data) - self.offset < 4:
            raise VXI11RPCError('Truncated XDR integer')
        value = struct.unpack_from('>I', self.data, self.offset)[0]
        self.offset += 4
        return value

    def opaque(self, limit):
        size = self.uint()
        padded = (size + 3) & ~3
        if size > limit or padded > len(self.data) - self.offset:
            raise VXI11RPCError('Invalid XDR opaque length')
        value = self.data[self.offset:self.offset + size]
        if any(self.data[self.offset + size:self.offset + padded]):
            raise VXI11RPCError('Nonzero XDR padding')
        self.offset += padded
        return value

    def done(self):
        if self.offset != len(self.data):
            raise VXI11RPCError('Unexpected trailing XDR data')


def _uints(*values):
    return struct.pack('>' + 'I' * len(values), *values)


def _opaque(data):
    return _uints(len(data)) + data + b'\0' * (-len(data) % 4)


class VXI11Transport:
    """Serialized VXI-11 session; constructing this object performs no I/O.

    ``read_chunk`` buffers at least 4096 bytes per device_read, so byte-wise
    SCPI parsing does not cause one RPC per character. ``end_of_message`` is
    true only after all bytes from an END/CHR reply have reached the caller.
    A new write clears it. An incomplete RPC is never reused or replayed.
    """
    _CORE = 0x0607AF
    _READ_CAP = 65536
    _WRITE_CAP = 65536
    _MAX_FRAGMENTS = 1024
    _QUERY_CAP = 65536

    def __init__(self, host, port=111, name='VXI-11', timeout=5.0):
        self.host = host
        self.port = port
        self.name = name
        self.timeout = timeout
        self.sock = None
        self.lock = threading.Lock()
        self.last_error = None
        self._connected = False
        self._sockets = []
        self._lid = None
        self._max_recv_size = 0
        self._xid = secrets.randbits(32)
        self._buf = b''
        self._buf_pos = 0
        self._message_end = False
        self._response_pending = False
        self.connection_stage = 'not_started'
        self.core_port = None
        self.last_io = {}

    @property
    def connected(self):
        return self._connected

    @property
    def is_connected(self):
        return self._connected and self.sock is not None and self._lid is not None

    @property
    def end_of_message(self):
        return self._message_end and self._buf_pos == len(self._buf)

    def _deadline(self, timeout):
        return Deadline(self.timeout if timeout is None else timeout)

    @staticmethod
    def _remaining(deadline):
        remaining = deadline.remaining
        if remaining <= 0:
            raise socket.timeout('VXI-11 operation deadline expired')
        return remaining

    @staticmethod
    def _io_timeout(deadline):
        # Reserve time for the RPC reply. In particular, read_chunk(…, .2)
        # must yield back to the driver's cancellation check within .2 sec.
        remaining = VXI11Transport._remaining(deadline)
        return max(1, min(100, int(remaining * 500)))

    @staticmethod
    def _read_io_timeout(deadline):
        # MSO44 FV2.12.8 measured 212ms for CURVe and 328ms for WAVFrm,
        # including a 64-point window. A 100ms DEVICE_READ repeatedly returned
        # error 15 with no data. Reserve 20% of each caller's budget for RPC
        # framing while permitting up to 2 seconds of device-side read time.
        remaining = VXI11Transport._remaining(deadline)
        return max(1, min(2000, int(remaining * 800)))

    def _open_socket(self, port, deadline):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sockets.append(sock)
        self.sock = sock
        sock.settimeout(self._remaining(deadline))
        sock.connect((self.host, port))
        return sock

    def _close_socket(self, sock):
        try:
            sock.close()
        except Exception as exc:
            self.last_error = exc
            return False
        self._sockets.remove(sock)
        if self.sock is sock:
            self.sock = self._sockets[-1] if self._sockets else None
        return True

    def _close_all(self):
        ok = True
        for sock in tuple(self._sockets):
            ok = self._close_socket(sock) and ok
        if not self._sockets:
            self._lid = None
            self._max_recv_size = 0
        return ok

    def _invalidate(self, exc):
        self._connected = False
        self._buf = b''
        self._buf_pos = 0
        self._message_end = False
        self._response_pending = False
        self._close_all()
        # Keep the operation error distinct; a failed close still leaves the
        # socket in _sockets/sock, so disconnect can retry its cleanup.
        self.last_error = exc
        if self.last_io.get('phase') == 'pending':
            self.last_io.update({'phase': 'failed', 'error': str(exc)[:240],
                                 'error_type': type(exc).__name__})

    def connect(self, host=None, port=None):
        with self.lock:
            if self._sockets and self._disconnect_locked() is False:
                return False, 'Previous VXI-11 session cleanup failed: %s' % self.last_error
            if host is not None:
                self.host = host
            if port is not None:
                self.port = port
            self.connection_stage = 'endpoint_validation'
            self.core_port = None
            try:
                try:
                    self.host = str(ipaddress.IPv4Address(self.host))
                except (ValueError, TypeError, ipaddress.AddressValueError) as exc:
                    raise ValueError('VXI-11 requires an explicit IPv4 address; hostnames and IPv6 are not supported') from exc
                if not 1 <= int(self.port) <= 65535:
                    raise ValueError('Portmapper port must be between 1 and 65535')
                deadline = self._deadline(None)
                self.connection_stage = 'portmapper_connect'
                mapper = self._open_socket(int(self.port), deadline)
                self.connection_stage = 'portmapper_getport'
                data = self._rpc(mapper, 100000, 2, 3,
                                 _uints(self._CORE, 1, 6, 0), deadline, 4)
                reply = _XDR(data)
                core_port = reply.uint()
                reply.done()
                if not 1 <= core_port <= 65535:
                    raise VXI11RPCError('VXI-11 core TCP service is not registered')
                self.core_port = core_port
                self.connection_stage = 'portmapper_close'
                if not self._close_socket(mapper):
                    raise OSError('Portmapper socket close failed: %s' % self.last_error)
                self.connection_stage = 'core_connect'
                core = self._open_socket(core_port, deadline)
                self.connection_stage = 'create_link'
                args = _uints(self._xid, 0, 0) + _opaque(b'inst0')
                reply = _XDR(self._rpc(core, self._CORE, 1, 10, args, deadline, 16))
                error, lid, abort_port, max_recv = (reply.uint() for _ in range(4))
                reply.done()
                if error:
                    raise VXI11DeviceError('create_link', error)
                self._lid = lid
                if abort_port > 65535 or max_recv == 0:
                    raise VXI11RPCError('Invalid VXI-11 link parameters')
                self._max_recv_size = min(max_recv, self._WRITE_CAP)
                self._connected = True
                self.last_error = None
                self._buf = b''
                self._buf_pos = 0
                self._message_end = False
                self._response_pending = False
                self.connection_stage = 'ready'
                return True, 'connected to %s:%d via VXI-11 inst0' % (self.host, core_port)
            except Exception as exc:
                self._invalidate(exc)
                endpoint_port = self.core_port if self.connection_stage in ('core_connect', 'create_link') else self.port
                return False, ('VXI-11 %s at %s:%s (portmapper=%s, core=%s, device=inst0): %s'
                               % (self.connection_stage, self.host, endpoint_port, self.port,
                                  self.core_port if self.core_port is not None else 'unresolved', exc))

    def disconnect(self):
        with self.lock:
            return self._disconnect_locked()

    def _disconnect_locked(self):
        error = None
        if self.is_connected:
            try:
                reply = _XDR(self._rpc(self.sock, self._CORE, 1, 23,
                                       _uints(self._lid), self._deadline(min(float(self.timeout), 1.0)), 4))
                code = reply.uint()
                reply.done()
                if code:
                    raise VXI11DeviceError('destroy_link', code)
                self._lid = None
            except Exception as exc:
                error = exc
        self._connected = False
        self._buf = b''
        self._buf_pos = 0
        self._message_end = False
        self._response_pending = False
        closed = self._close_all()
        if error is not None:
            self.last_error = error
        elif closed:
            self.last_error = None
        return None if closed and error is None else False

    def _rpc(self, sock, program, version, procedure, args, deadline, result_limit):
        self._xid = (self._xid + 1) & 0xffffffff
        xid = self._xid
        call = _uints(xid, 0, 2, program, version, procedure, 0, 0, 0, 0) + args
        wire = _uints(0x80000000 | len(call)) + call
        sent = 0
        while sent < len(wire):
            sock.settimeout(self._remaining(deadline))
            count = sock.send(wire[sent:])
            if count <= 0:
                raise ConnectionError('VXI-11 RPC socket closed during send')
            sent += count
        record = bytearray()
        # Accepted reply header + the maximum 400-byte authentication verifier.
        record_limit = result_limit + 424
        for _ in range(self._MAX_FRAGMENTS):
            marker = struct.unpack('>I', self._recv_exact(sock, 4, deadline))[0]
            length = marker & 0x7fffffff
            if length > record_limit - len(record):
                raise VXI11RPCError('VXI-11 RPC record exceeds response bound')
            record.extend(self._recv_exact(sock, length, deadline))
            if marker & 0x80000000:
                break
        else:
            raise VXI11RPCError('Too many VXI-11 RPC record fragments')
        reply = _XDR(record)
        if reply.uint() != xid:
            raise VXI11RPCError('VXI-11 RPC transaction ID mismatch')
        if reply.uint() != 1:
            raise VXI11RPCError('VXI-11 RPC message is not a reply')
        status = reply.uint()
        if status == 1:
            rejected = reply.uint()
            if rejected == 0:
                low, high = reply.uint(), reply.uint()
                reply.done()
                raise VXI11RPCError('RPC version rejected (%d..%d)' % (low, high))
            if rejected == 1:
                auth_error = reply.uint()
                reply.done()
                raise VXI11RPCError('RPC authentication rejected (%d)' % auth_error)
            raise VXI11RPCError('Invalid RPC rejection status')
        if status != 0:
            raise VXI11RPCError('Invalid RPC reply status')
        auth_flavor = reply.uint()
        verifier = reply.opaque(400)
        if auth_flavor != 0 or verifier:
            raise VXI11RPCError('Unsupported RPC authentication verifier')
        accepted = reply.uint()
        if accepted:
            if accepted == 2:
                low, high = reply.uint(), reply.uint()
                reply.done()
                raise VXI11RPCError('RPC program version rejected (%d..%d)' % (low, high))
            if accepted not in (1, 3, 4, 5):
                raise VXI11RPCError('Invalid RPC acceptance status')
            reply.done()
            raise VXI11RPCError('RPC procedure rejected (%d)' % accepted)
        result = bytes(record[reply.offset:])
        if len(result) > result_limit:
            raise VXI11RPCError('VXI-11 RPC result exceeds response bound')
        return result

    def _recv_exact(self, sock, size, deadline):
        result = bytearray()
        while len(result) < size:
            sock.settimeout(self._remaining(deadline))
            data = sock.recv(size - len(result))
            if not data:
                raise ConnectionError('VXI-11 RPC socket closed during receive')
            result.extend(data)
        return result

    def write_bytes(self, data, timeout=None):
        with self.lock:
            if not self.is_connected:
                return False
            try:
                if isinstance(data, str):
                    data = data.encode('ascii')
                else:
                    data = bytes(data)
                return self._write_locked(data, self._deadline(timeout))
            except Exception as exc:
                self._invalidate(exc)
                return False

    def _write_locked(self, data, deadline):
        if self._buf_pos < len(self._buf) or self._response_pending:
            raise VXI11RPCError('Unconsumed VXI-11 response before write')
        self._buf = b''
        self._buf_pos = 0
        self._message_end = False
        offset = 0
        while offset < len(data):
            chunk = data[offset:offset + self._max_recv_size]
            flags = 8 if offset + len(chunk) == len(data) else 0
            io_timeout = self._io_timeout(deadline)
            self.last_io = {'operation': 'device_write', 'phase': 'pending',
                            'bytes': len(chunk), 'io_timeout_ms': io_timeout}
            args = _uints(self._lid, io_timeout, 0, flags) + _opaque(chunk)
            reply = _XDR(self._rpc(self.sock, self._CORE, 1, 11, args, deadline, 8))
            error, written = reply.uint(), reply.uint()
            reply.done()
            self.last_io.update({'phase': 'complete', 'device_error': error, 'written_bytes': written})
            if error:
                raise VXI11DeviceError('device_write', error)
            if written != len(chunk):
                raise VXI11RPCError('Short VXI-11 device_write acknowledgement')
            offset += written
        self.last_error = None
        self._response_pending = data.rstrip().endswith(b'?')
        return True

    def write(self, command):
        if not command.endswith('\n'):
            command += '\n'
        return self.write_bytes(command)

    def read_chunk(self, size, timeout):
        with self.lock:
            if not self.is_connected:
                return b''
            if isinstance(size, bool) or int(size) != size or size <= 0:
                raise ValueError('VXI-11 read size must be a positive integer')
            try:
                return self._read_locked(int(size), self._deadline(timeout))
            except socket.timeout:
                # Only a fully decoded device timeout is reusable. The RPC
                # network timeout path below has already invalidated itself.
                raise
            except Exception as exc:
                self._invalidate(exc)
                raise

    def _read_locked(self, size, deadline):
        if self._buf_pos < len(self._buf):
            return self._take_buffer(size)
        if self._message_end:
            return b''
        request = min(self._READ_CAP, max(4096, size))
        try:
            io_timeout = self._read_io_timeout(deadline)
            self.last_io = {'operation': 'device_read', 'phase': 'pending',
                            'request_bytes': request, 'io_timeout_ms': io_timeout}
            args = _uints(self._lid, request, io_timeout, 0, 0, 0)
            reply = _XDR(self._rpc(self.sock, self._CORE, 1, 12, args,
                                   deadline, ((request + 3) & ~3) + 12))
            error, reason = reply.uint(), reply.uint()
            data = reply.opaque(request)
            reply.done()
            self.last_io.update({'phase': 'complete', 'device_error': error,
                                 'reason': reason, 'data_bytes': len(data)})
            if reason & ~7:
                raise VXI11RPCError('Invalid VXI-11 device_read reason')
            if error not in (0, 15):
                raise VXI11DeviceError('device_read', error)
            if error and reason:
                raise VXI11RPCError('VXI-11 read timeout has a completion reason')
            if reason & 1 and len(data) != request:
                raise VXI11RPCError('VXI-11 read count does not match request')
            self.last_error = VXI11DeviceError('device_read', error) if error else None
            self._buf = data
            self._buf_pos = 0
            self._message_end = bool(reason & 6)
            self._response_pending = self._response_pending or bool(data)
        except Exception as exc:
            self._invalidate(exc)
            raise
        if not data and not self._message_end:
            raise socket.timeout('VXI-11 device_read has no data yet')
        return self._take_buffer(size)

    def _take_buffer(self, size):
        end = min(len(self._buf), self._buf_pos + size)
        data = self._buf[self._buf_pos:end]
        self._buf_pos = end
        if end == len(self._buf):
            self._buf = b''
            self._buf_pos = 0
            if self._message_end:
                self._response_pending = False
        return data

    def query(self, command, timeout=None, settle_delay=None):
        """One bounded SCPI text transaction; settle_delay is unnecessary."""
        with self.lock:
            if not self.is_connected:
                return 'ERROR'
            try:
                if not command.endswith('\n'):
                    command += '\n'
                deadline = self._deadline(timeout)
                self._write_locked(command.encode('ascii'), deadline)
                data = bytearray()
                while not self.end_of_message:
                    try:
                        chunk = self._read_locked(self._READ_CAP, deadline)
                    except socket.timeout:
                        if not self.is_connected or deadline.expired:
                            raise
                        continue
                    data.extend(chunk)
                    if len(data) > self._QUERY_CAP:
                        raise VXI11RPCError('VXI-11 text response exceeds bound')
                return data.decode('ascii', errors='replace').strip()
            except Exception as exc:
                self._invalidate(exc)
                return 'ERROR'
