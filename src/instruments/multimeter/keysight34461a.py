"""Keysight Truevolt 34461A over the existing locked PyUSB USBTMC transport.

The driver opens USB only in ``connect``. Identification is performed before
any measurement setup; unrelated Keysight instruments are never configured.
"""
import math
import json
import struct

from src.instruments.comm_adapter.byte_transport import EndpointByteTransport
from src.instruments.comm_adapter.deadline import Deadline
from src.instruments.comm_adapter.usbtmc_transport import build_out_frame, next_btag
from src.instruments.comm_adapter.usbtmc_recovery import clear_usbtmc
from src.instruments.multimeter.sdm3065x import SDM3065X, _drv_log
from src.instruments.protocols.usbtmc import query_text
from src.instruments.results import ResultCode


class Keysight34461A(SDM3065X):
    # Truevolt USB descriptor: 2A8D:1301 (legacy Agilent vendor: 0957).
    VID = 0x2A8D
    PID = 0x1301
    USB_VENDOR_IDS = (0x2A8D, 0x0957)  # Keysight and legacy Agilent USB vendors.
    SUPPORTED_MODELS = ('34461A',)
    model = 'Keysight34461A'

    def __init__(self):
        super().__init__()
        self.vid = self.pid = None
        self.identity = ''
        self.last_query_error = ''
        self.last_query_code = ''
        self.last_query_summary = {}
        self._needs_clear = True
        self._pending_abort_tag = None
        self._needs_in_halt = False

    def _query_failed(self, command, code, message, expected_tag=None, raw=None):
        self.last_query_code = code.value
        self.last_query_error = str(message or code.value)[:320]
        transfer = None
        if isinstance(raw, dict) and 'frame' in raw:
            expected_tag = raw.get('expected_tag', expected_tag)
            transfer = raw.get('transfer')
            raw = raw['frame']
        summary = {'command': command.strip()[:64], 'code': self.last_query_code,
                   'error': self.last_query_error, 'expected_tag': expected_tag}
        if transfer is not None:
            summary['transfer'] = transfer
        if isinstance(raw, (bytes, bytearray, memoryview)):
            data = bytes(raw)
            summary.update(raw_length=len(data), raw_prefix_hex=data[:64].hex())
            if len(data) >= 12:
                summary.update(message_id=data[0], tag=data[1], inverse_tag=data[2],
                               declared_size=struct.unpack('<I', data[4:8])[0],
                               eom=bool(data[8] & 1))
        self.last_query_summary = summary
        _drv_log(self.model + ' query failed: ' + json.dumps(summary, ensure_ascii=False))

    @classmethod
    def _matches_identity(cls, identity):
        fields = str(identity).strip().split(',')
        return (len(fields) >= 2 and fields[0].strip().upper() in
                ('KEYSIGHT TECHNOLOGIES', 'AGILENT TECHNOLOGIES', 'HEWLETT-PACKARD')
                and fields[1].strip().upper() in cls.SUPPORTED_MODELS)

    def connect(self, read_only=False):
        from src.instruments.comm_adapter.usb_backend import get_backend, prepare_usb_runtime
        from src.instruments.comm_adapter.usb_interfaces import (
            active_configuration, find_bulk_interface, UsbInterfaceLease)
        with self.lock:
            self._cleanup_usb()
            self.identity = ''
            try:
                prepare_usb_runtime()
                import usb.core
                backend = get_backend()
                if backend is None:
                    return False, 'libusb-1.0 backend unavailable'
                candidates = list(usb.core.find(find_all=True, backend=backend, idProduct=self.PID,
                    custom_match=lambda device: device.idVendor in self.USB_VENDOR_IDS))
                last_error = 'Keysight ' + '/'.join(self.SUPPORTED_MODELS) + ' not found over USB'
                for device in candidates:
                    try:
                        self.dev = device
                        interface, self.ep_out, self.ep_in = find_bulk_interface(
                            active_configuration(device), 0xFE, 3)
                        self._usb_lease = UsbInterfaceLease(device, interface)
                        self._usb_lease.claim()
                        self.bTag = 1
                        self._needs_clear = True
                        self._pending_abort_tag = None
                        self._connected = True
                        self._read_only_session = bool(read_only)
                        identity = self.query('*IDN?', timeout=2000)
                        if not self._matches_identity(identity):
                            last_error = (self.model + ' identification failed [' + self.last_query_code + ']: '
                                          + self.last_query_error if self.last_query_error else
                                          'USB device is not Keysight ' + '/'.join(self.SUPPORTED_MODELS) + ': ' + str(identity))
                            self._cleanup_usb()
                            continue
                        self.vid, self.pid = device.idVendor, device.idProduct
                        self.identity = identity.strip()
                        if not read_only:
                            for command in ('CONF:VOLT:DC AUTO', 'VOLT:DC:NPLC 1'):
                                if self.write(command) != 'OK':
                                    last_error = self.model + ' measurement setup failed: ' + command
                                    self._cleanup_usb()
                                    break
                            else:
                                return True, self.identity
                        else:
                            return True, self.identity
                    except Exception as error:
                        last_error = str(error)
                        self._cleanup_usb()
                return False, last_error
            except Exception as error:
                self._cleanup_usb()
                return False, self.model + ' USB initialization failed: ' + str(error)

    def query(self, command, timeout=3000):
        # USB488 responses are requested by a USBTMC REQUEST_DEV_DEP_MSG_IN.
        # A naked bulk-IN drain before that request can STALL Truevolt devices;
        # the legacy Siglent flush must therefore not be used on this driver.
        with self.lock:
            self.last_query_error = ''
            self.last_query_code = ''
            self.last_query_summary = {}
            if not self._connected or self.ep_out is None or self.ep_in is None:
                self._query_failed(command, ResultCode.NOT_CONNECTED, 'Instrument is disconnected')
                return 'ERROR'
            try:
                deadline = Deadline(max(float(timeout), 0) / 1000)
                if deadline.expired:
                    self._query_failed(command, ResultCode.TIMEOUT, 'Operation deadline expired')
                    return 'TIMEOUT'
                if not self._recover_transport(deadline, command):
                    return 'TIMEOUT' if self.last_query_code == ResultCode.TIMEOUT.value else 'ERROR'
                expected_tag = next_btag(self.bTag)
                packet_size = getattr(self.ep_in, 'wMaxPacketSize', 512)
                if type(packet_size) is not int or not 1 <= packet_size <= 1024:
                    packet_size = 512
                result, self.bTag = query_text(EndpointByteTransport(self.ep_out, self.ep_in),
                    command.rstrip('\r\n') + '\n', self.bTag, deadline, max_transfers=32,
                    max_message_size=4096, read_buffer_size=(512 // packet_size + 1) * packet_size)
                if result.ok:
                    return result.value
                self._needs_clear = True
                if result.code is ResultCode.TRANSPORT_ERROR and any(
                        marker in result.message.upper() for marker in ('PIPE', 'STALL', 'EPIPE')):
                    self._needs_in_halt = True
                if isinstance(result.raw, dict) and result.raw.get('expected_tag'):
                    failed_frame = result.raw.get('frame')
                    if (result.code in (ResultCode.TIMEOUT, ResultCode.TRANSPORT_ERROR)
                            or isinstance(failed_frame, bytes) and len(failed_frame) % packet_size == 0):
                        self._pending_abort_tag = result.raw['expected_tag']
                self._query_failed(command, result.code, result.message, expected_tag, result.raw)
                if self._is_disconnect_error(result.message):
                    self._connected = False
                return 'TIMEOUT' if result.code is ResultCode.TIMEOUT else 'ERROR'
            except Exception as error:
                self._needs_clear = True
                self._query_failed(command, ResultCode.PROTOCOL_ERROR, str(error))
                return 'ERROR'

    def _recover_transport(self, deadline, command=''):
        if not self._needs_clear:
            return True
        interface = getattr(self._usb_lease, 'interface', None)
        if interface is None:
            self._query_failed(command, ResultCode.NOT_CONNECTED, 'USB interface lease is missing')
            return False
        result = clear_usbtmc(self.dev, interface, self.ep_out, self.ep_in, deadline,
                              abort_tag=self._pending_abort_tag, clear_input_halt=self._needs_in_halt)
        if not result.ok:
            self._query_failed(command, result.code, result.message)
            self._cleanup_usb()  # Retire an unresolved split transfer, never send new SCPI.
            return False
        self._needs_clear = False
        self._pending_abort_tag = None
        self._needs_in_halt = False
        return True

    def write(self, command, timeout=3000):
        with self.lock:
            if not self._connected or self.ep_out is None:
                return 'ERROR'
            deadline = Deadline(max(float(timeout), 0) / 1000)
            if deadline.expired:
                return 'TIMEOUT'
            if not self._recover_transport(deadline, command):
                return 'TIMEOUT' if self.last_query_code == ResultCode.TIMEOUT.value else 'ERROR'
            result = EndpointByteTransport(self.ep_out, self.ep_in).write(
                build_out_frame(self.bTag, (command.rstrip('\r\n') + '\n').encode('ascii')), deadline)
            self.bTag = next_btag(self.bTag)
            if result.ok and deadline.expired:
                self._needs_clear = True
                return 'TIMEOUT'
            if not result.ok:
                self._needs_clear = True
                if result.code is ResultCode.TRANSPORT_ERROR and any(
                        marker in result.message.upper() for marker in ('PIPE', 'STALL', 'EPIPE')):
                    self._needs_in_halt = True
            if not result.ok and self._is_disconnect_error(result.message):
                self._connected = False
            return 'OK' if result.ok else ('TIMEOUT' if result.code.value == 'timeout' else 'ERROR')

    def read_voltage(self):
        # READ? initiates and fetches one immediate measurement after CONF.
        # One deadline avoids turning a timeout into three repeated acquisitions.
        response = self.query('READ?', timeout=3000)
        try:
            value = float(response)
        except (TypeError, ValueError, OverflowError):
            return None
        # Keysight overload is 9.9E37: finite, but not a valid measured voltage.
        return value if math.isfinite(value) and abs(value) < 1e37 else None

    def disconnect(self):
        with self.lock:
            self._cleanup_usb()
            return True
