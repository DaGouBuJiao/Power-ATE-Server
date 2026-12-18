"""Linux/macOS bulk transport with the existing WinUSB driver contract.

Construction is inert. connect() opens/claims a USBTMC interface but sends no
instrument commands. All libusb calls share USB_XFER_LOCK with the older drivers.
"""
import errno
import logging

from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, get_backend, prepare_usb_runtime
from src.instruments.comm_adapter.winusb_transport import WinUsbError, WinUsbTimeoutError


class LibUsbError(WinUsbError):
    """USB transport failure, compatible with existing driver exception handling."""


class LibUsbTimeoutError(WinUsbTimeoutError, LibUsbError):
    """A bounded bulk transfer timed out."""


def _transport_error(exc):
    try:
        prepare_usb_runtime()
        import usb.core
    except Exception:
        return LibUsbError(str(exc))
    number = getattr(exc, 'errno', None)
    backend_code = getattr(exc, 'backend_error_code', None)
    if isinstance(exc, usb.core.USBTimeoutError) or number == errno.ETIMEDOUT or backend_code == -7:
        return LibUsbTimeoutError(str(exc))
    if number in (errno.EACCES, errno.EPERM) or backend_code == -3:
        return LibUsbError('USB permission denied; check the exact VID/PID udev rule and service groups: %s' % exc)
    if number == errno.EBUSY or backend_code == -6:
        return LibUsbError('USB interface busy; another process or kernel driver owns it: %s' % exc)
    return LibUsbError(str(exc))


class LibUsbTransport:
    """WinUsbTransport-compatible USBTMC bulk I/O; no device-level resets."""

    def __init__(self, vid, pid):
        self.vid = vid
        self.pid = pid
        self.lock = USB_XFER_LOCK
        self.pipe_in = None
        self.pipe_out = None
        self._device = None
        self._interface = None
        self._claimed = False
        self._detached = False

    @staticmethod
    def _bulk_interface(configuration):
        import usb.util
        for interface in configuration:
            if (interface.bInterfaceClass != 0xFE
                    or interface.bInterfaceSubClass != 3):
                continue
            incoming = outgoing = None
            for endpoint in interface:
                if usb.util.endpoint_type(endpoint.bmAttributes) != usb.util.ENDPOINT_TYPE_BULK:
                    continue
                address = endpoint.bEndpointAddress
                if usb.util.endpoint_direction(address) == usb.util.ENDPOINT_IN:
                    incoming = address
                else:
                    outgoing = address
            if incoming is not None and outgoing is not None:
                return interface, incoming, outgoing
        raise LibUsbError('No USBTMC interface with bulk IN/OUT endpoints')

    def connect(self):
        """Claim USB transport and return (success, diagnostic); send no SCPI."""
        try:
            prepare_usb_runtime()
            import usb.core
            import usb.util
        except Exception as exc:
            return False, 'PyUSB runtime initialization failed: %s' % exc
        with self.lock:
            if self._device is not None:
                self.dispose()
            try:
                backend = get_backend()
                if backend is None:
                    raise LibUsbError('libusb-1.0 backend unavailable; install the system libusb runtime')
                self._device = usb.core.find(idVendor=self.vid, idProduct=self.pid, backend=backend)
                if self._device is None:
                    return False, '%04X:%04X not found (libusb)' % (self.vid, self.pid)
                try:
                    configuration = self._device.get_active_configuration()
                except usb.core.USBError as exc:
                    # Do not silently reconfigure a device after permissions/busy errors.
                    if getattr(exc, 'strerror', '') != 'Configuration not set':
                        raise
                    self._device.set_configuration()
                    configuration = self._device.get_active_configuration()
                interface, self.pipe_in, self.pipe_out = self._bulk_interface(configuration)
                self._interface = interface.bInterfaceNumber
                try:
                    active = self._device.is_kernel_driver_active(self._interface)
                except NotImplementedError:
                    active = False  # macOS has no detach API.
                if active:
                    self._device.detach_kernel_driver(self._interface)
                    self._detached = True
                usb.util.claim_interface(self._device, self._interface)
                self._claimed = True
                if interface.bAlternateSetting:
                    self._device.set_interface_altsetting(
                        interface=self._interface, alternate_setting=interface.bAlternateSetting)
                return True, ''
            except Exception as exc:
                diagnostic = str(_transport_error(exc))
                self.dispose()
                return False, diagnostic

    def dispose(self):
        """Release our claim and restore only a kernel driver detached by us."""
        with self.lock:
            device = self._device
            if device is None:
                return
            prepare_usb_runtime()
            import usb.util
            try:
                if self._claimed:
                    try:
                        usb.util.release_interface(device, self._interface)
                    except Exception as exc:
                        logging.getLogger(__name__).warning('USB interface release failed: %s', exc)
                if self._detached:
                    try:
                        device.attach_kernel_driver(self._interface)
                    except Exception as exc:
                        logging.getLogger(__name__).warning('USB kernel driver reattach failed: %s', exc)
            finally:
                try:
                    usb.util.dispose_resources(device)
                except Exception as exc:
                    logging.getLogger(__name__).warning('USB resource disposal failed: %s', exc)
                finally:
                    self._device = self._interface = None
                    self.pipe_in = self.pipe_out = None
                    self._claimed = self._detached = False

    def reset(self):
        """Reopen handles; deliberately never call the USB device's reset()."""
        with self.lock:
            self.dispose()
            return self.connect()

    def read(self, size, timeout=3000):
        with self.lock:
            if self._device is None or not self._claimed:
                raise LibUsbError('USB handles not available, device not connected')
            try:
                return bytes(self._device.read(self.pipe_in, size, timeout=max(int(timeout), 1)))
            except Exception as exc:
                raise _transport_error(exc) from exc

    def write(self, data, timeout=3000):
        with self.lock:
            if self._device is None or not self._claimed:
                raise LibUsbError('USB handles not available, device not connected')
            try:
                written = self._device.write(self.pipe_out, data, timeout=max(int(timeout), 1))
                if written != len(data):
                    raise LibUsbError('write short: %s/%s' % (written, len(data)))
            except Exception as exc:
                raise _transport_error(exc) from exc

    def reset_pipe(self, pipe_id=None):
        with self.lock:
            if self._device is None or not self._claimed:
                raise LibUsbError('USB handles not available, device not connected')
            try:
                for endpoint in ([pipe_id] if pipe_id is not None else [self.pipe_in, self.pipe_out]):
                    if endpoint is not None:
                        self._device.clear_halt(endpoint)
            except Exception as exc:
                raise _transport_error(exc) from exc
