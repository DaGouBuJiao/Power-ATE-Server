"""Fixed socket-activated maintenance under application admission."""
import ipaddress
import json
import math
import re
import socket
import struct
import subprocess
import time


UNIT = 'powertest-guest-address-reconcile.service'
SHOW = ('/usr/bin/systemctl', 'show', '--property=ActiveState,SubState,MainPID,ControlPID,Job', UNIT)
SOCKET_PATH = '/run/powertest-guest-address.sock'
_CODES = frozenset(('unchanged', 'confirmed', 'pending', 'deferred', 'busy', 'error'))
_REASON = re.compile(r'[a-zA-Z0-9_]{1,96}\Z')
_OPERATION = '/api/plug/reconcile-address'


def _command(command, timeout):
    # Status queries are unprivileged; socket activation owns process cleanup.
    return subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=timeout, check=False, shell=False)


def _stopped(timeout=3):
    result = _command(SHOW, timeout)
    if result.returncode != 0 or len(result.stdout) > 1024:
        return False
    values = {}
    for line in result.stdout.decode('ascii').splitlines():
        key, separator, value = line.partition('=')
        if not separator or key in values:
            return False
        values[key] = value
    return (set(values) == {'ActiveState', 'SubState', 'MainPID', 'ControlPID', 'Job'}
            and values['ActiveState'] in ('inactive', 'failed')
            and values['SubState'] in ('dead', 'failed')
            and values['MainPID'] == values['ControlPID'] == '0' and values['Job'] == '')


def _wait_terminal():
    deadline = time.monotonic() + 125
    while time.monotonic() < deadline:
        try:
            if _stopped(timeout=min(3, max(0.01, deadline - time.monotonic()))):
                return True
        except (OSError, UnicodeError, subprocess.SubprocessError):
            pass
        time.sleep(0.2)
    return False


def _rpc():
    deadline = time.monotonic() + 125

    def remaining():
        value = deadline - time.monotonic()
        if value <= 0:
            raise TimeoutError('rpc_deadline')
        return value

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(remaining())
        client.connect(SOCKET_PATH)
        if not hasattr(socket, 'SO_PEERCRED'):
            raise OSError('peer_credentials_unavailable')
        credentials = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i'))
        if struct.unpack('3i', credentials)[1] != 0:
            raise PermissionError('peer_not_root')
        client.settimeout(remaining())
        client.sendall(b'reconcile\n')
        raw = bytearray()
        while b'\n' not in raw:
            client.settimeout(remaining())
            chunk = client.recv(4097 - len(raw))
            if not chunk:
                raise ValueError('rpc_incomplete')
            raw.extend(chunk)
            if len(raw) > 4096:
                raise ValueError('rpc_too_large')
        line, _, trailing = raw.partition(b'\n')
        if trailing:
            raise ValueError('rpc_extra_data')
        return bytes(line)


def _parse_result(raw, started):
    if len(raw) > 4096:
        raise ValueError('result_too_large')
    value = json.loads(raw)
    if (not isinstance(value, dict) or set(value) != {
            'generated_at', 'status', 'guest_ip', 'reason', 'relay_commands'}):
        raise ValueError('result_schema')
    generated = value['generated_at']
    if (isinstance(generated, bool) or not isinstance(generated, (int, float))
            or not math.isfinite(generated) or generated < started or generated > time.time() + 5):
        raise ValueError('result_stale')
    if value['status'] not in _CODES or not isinstance(value['reason'], str) or not _REASON.fullmatch(value['reason']):
        raise ValueError('result_code')
    if type(value['relay_commands']) is not int or value['relay_commands'] != 0:
        raise ValueError('relay_contract')
    address = value['guest_ip']
    if address is not None:
        if not isinstance(address, str):
            raise ValueError('result_address')
        ip = ipaddress.ip_address(address)
        if (ip.version != 4 or not ip.is_private or ip.is_unspecified or ip.is_loopback
                or ip.is_link_local or ip.is_multicast):
            raise ValueError('result_address')
        address = str(ip)
    return {'status': value['status'], 'guest_ip': address, 'reason': value['reason']}


class GuestMqttService:
    def __init__(self, manual):
        self.manual = manual

    def reconcile(self):
        reservation = self.manual.reserve(_OPERATION, cancellable=False)
        cleanup_confirmed = False
        rpc_complete = False
        body = {'ok': False, 'status': 'error', 'guest_ip': None, 'reason': 'unit_execution_failed'}
        http_status = 502
        try:
            # Wait for a previous root unit before sending another fixed RPC.
            # Only systemd controls the root process and its cgroup timeout.
            if not _wait_terminal():
                return self._cleanup_fault()
            started = time.time()
            try:
                raw = _rpc()
                rpc_complete = True
            except Exception:
                # A socket request can be queued before PID1 installs the
                # activation job. An inactive sample is not cancellation proof
                # for an RPC whose completion response was never received.
                _wait_terminal()
                return self._cleanup_fault()
            cleanup_confirmed = _wait_terminal()
            if not cleanup_confirmed:
                return self._cleanup_fault()
            result = _parse_result(raw, started)
            body.update(result)
            body['ok'] = result['status'] in ('unchanged', 'confirmed')
            http_status = (200 if body['ok'] else 202 if result['status'] == 'pending'
                           else 409 if result['status'] in ('busy', 'deferred') else 502)
            return body, http_status
        except Exception:
            # Never propagate process output, broker details, or result bytes.
            if not cleanup_confirmed:
                terminal = _wait_terminal()
                cleanup_confirmed = rpc_complete and terminal
            if not cleanup_confirmed:
                return self._cleanup_fault()
            body = {'ok': False, 'status': 'error', 'guest_ip': None, 'reason': 'unit_result_invalid'}
            return body, http_status
        finally:
            if cleanup_confirmed:
                self.manual.finish(reservation['id'], body, http_status)
            else:
                self.manual.retain_failed_cleanup(reservation['id'], 'Guest地址维护单元退出未确认，需管理员检查')

    @staticmethod
    def _cleanup_fault():
        return {'ok': False, 'status': 'error', 'guest_ip': None,
                'reason': 'unit_cleanup_unconfirmed', 'cleanup_pending': True}, 500
