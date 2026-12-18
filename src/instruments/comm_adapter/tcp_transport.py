# -*- coding: utf-8 -*-
"""TCP 统一传输层 — 封装 socket 通信"""
import socket
import time
import threading
from src.instruments.comm_adapter.deadline import Deadline


class TCPTransport:

    def __init__(self, host, port=5025, name='TCP', timeout=5.0):
        self.host = host
        self.port = port
        self.name = name
        self.timeout = timeout
        self.sock = None
        self.lock = threading.Lock()
        self._connected = False
        self._buf = b''
        self.last_error = None

    @property
    def is_connected(self):
        return self._connected and self.sock is not None

    @property
    def connected(self):
        return self._connected

    def connect(self, host=None, port=None):
        with self.lock:
            return self._connect_locked(host, port)

    def _connect_locked(self, host, port):
        if host:
            self.host = host
        if port is not None:
            self.port = port
        self._cleanup_socket()
        self._connected = False
        self._buf = b''
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))
            self._connected = True
            return True, 'connected to %s:%d' % (self.host, self.port)
        except Exception as e:
            self._cleanup_socket()
            self._connected = False
            return False, str(e)

    def disconnect(self):
        with self.lock:
            self._cleanup_socket()
            self._connected = False
            self._buf = b''

    def write(self, cmd):
        with self.lock:
            if not self.is_connected:
                return False
            try:
                if not cmd.endswith('\n'):
                    cmd = cmd + '\n'
                self.sock.sendall(cmd.encode('ascii'))
                return True
            except Exception:
                self._connected = False
                return False

    def write_bytes(self, data, timeout=None):
        with self.lock:
            if not self.is_connected:
                return False
            previous = self.sock.gettimeout()
            try:
                if timeout is not None:
                    self.sock.settimeout(max(float(timeout), 0.0))
                if isinstance(data, str):
                    data = data.encode('ascii')
                self.sock.sendall(data)
                self.last_error = None
                return True
            except Exception as exc:
                self.last_error = exc
                self._connected = False
                return False
            finally:
                try:
                    self.sock.settimeout(previous)
                except Exception:
                    pass

    def read_chunk(self, size, timeout):
        """One native receive for the typed byte interface; retain legacy readers."""
        with self.lock:
            if not self.is_connected:
                return b''
            if self._buf:
                data, self._buf = self._buf[:size], self._buf[size:]
                return data
            previous = self.sock.gettimeout()
            try:
                self.sock.settimeout(max(float(timeout), 0.0))
                data = self.sock.recv(size)
                if not data:
                    self._connected = False
                return data
            finally:
                try:
                    self.sock.settimeout(previous)
                except Exception:
                    pass

    # ---- internal recv helpers (assume lock held) ----

    def _recv_line_locked(self, timeout=None):
        old_timeout = self.sock.gettimeout()
        budget = timeout if timeout is not None else old_timeout
        if budget is None:
            budget = self.timeout
        deadline = Deadline(budget)
        try:
            while b'\n' not in self._buf:
                remaining = deadline.remaining
                if remaining <= 0:
                    break
                self.sock.settimeout(remaining)
                try:
                    chunk = self.sock.recv(65536)
                    if not chunk:
                        self._connected = False
                        break
                    self._buf += chunk
                except socket.timeout:
                    break
            idx = self._buf.find(b'\n')
            if idx < 0:
                # A partial numeric response is not a valid SCPI line.
                self._buf = b''
                return ''
            line = self._buf[:idx]
            self._buf = self._buf[idx + 1:]
            return line.decode('ascii', errors='replace').strip()
        finally:
            try:
                self.sock.settimeout(old_timeout)
            except Exception:
                pass

    def _recv_bytes_locked(self, size=65536, timeout=10.0, idle_timeout=None):
        """读二进制数据直到超时或空闲退出。

        idle_timeout: 非 None 时, 用 idle_timeout 短轮询 recv; 收到数据后连续
        idle_timeout 秒无新数据即认为传输完成提前返回 —— 用于 SCDP 等无流结束
        标志的响应 (否则 recv 会空等到 timeout, 每次截图白等数秒)。
        首包未到时继续等待 (不因空闲退出), 直到收到数据或总超时。
        """
        old_timeout = self.sock.gettimeout()
        try:
            data = b''
            deadline = Deadline(timeout)
            while True:
                remaining = deadline.remaining
                if remaining <= 0:
                    break
                poll = min(float(idle_timeout), remaining) if idle_timeout is not None else remaining
                self.sock.settimeout(poll)
                try:
                    chunk = self.sock.recv(size)
                    if not chunk:
                        self._connected = False
                        break
                    data += chunk
                except socket.timeout:
                    if data and idle_timeout is not None:
                        break  # 已收到数据且空闲, 传输完成
                    # 首包未到: 继续等待 (直到 deadline)
            return data
        finally:
            try:
                self.sock.settimeout(old_timeout)
            except Exception:
                pass

    # ---- public read methods ----

    def read_line(self, timeout=None):
        with self.lock:
            if not self.is_connected:
                return ''
            return self._recv_line_locked(timeout)

    def read_bytes(self, size=65536, timeout=10.0):
        with self.lock:
            if not self.is_connected:
                return b''
            return self._recv_bytes_locked(size, timeout)

    def read_until(self, marker, timeout=10.0):
        with self.lock:
            if not self.is_connected:
                return b''
            old_timeout = self.sock.gettimeout()
            try:
                data = b''
                deadline = Deadline(timeout)
                while True:
                    remaining = deadline.remaining
                    if remaining <= 0:
                        break
                    self.sock.settimeout(remaining)
                    try:
                        chunk = self.sock.recv(65536)
                        if not chunk:
                            self._connected = False
                            break
                        data += chunk
                        if marker in data:
                            break
                    except socket.timeout:
                        break
                return data
            finally:
                try:
                    self.sock.settimeout(old_timeout)
                except Exception:
                    pass

    def query(self, cmd, timeout=None, settle_delay=0.3):
        with self.lock:
            if not self.is_connected:
                return 'ERROR'
            try:
                if not cmd.endswith('\n'):
                    cmd = cmd + '\n'
                self.sock.sendall(cmd.encode('ascii'))
            except Exception:
                self._connected = False
                return 'ERROR'
            if settle_delay:
                time.sleep(settle_delay)
            return self._recv_line_locked(timeout)

    def query_bytes(self, cmd, timeout=10.0, settle_delay=0.5, idle_timeout=None):
        with self.lock:
            if not self.is_connected:
                return b''
            try:
                if not cmd.endswith('\n'):
                    cmd = cmd + '\n'
                self.sock.sendall(cmd.encode('ascii'))
            except Exception:
                self._connected = False
                return b''
            if settle_delay:
                time.sleep(settle_delay)
            return self._recv_bytes_locked(65536, timeout, idle_timeout=idle_timeout)

    def _cleanup_socket(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self._buf = b''
