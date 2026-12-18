"""Deterministic PyUSB interface ownership, without device-level USB resets."""
import logging

from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, prepare_usb_runtime


def active_configuration(device):
    prepare_usb_runtime()
    import usb.core
    try:
        return device.get_active_configuration()
    except usb.core.USBError as exc:
        if getattr(exc, 'strerror', '') != 'Configuration not set':
            raise
        device.set_configuration()
        return device.get_active_configuration()


def find_bulk_interface(configuration, interface_class=None, subclass=None):
    prepare_usb_runtime()
    import usb.util
    for interface in configuration:
        if interface_class is not None and interface.bInterfaceClass != interface_class:
            continue
        if subclass is not None and interface.bInterfaceSubClass != subclass:
            continue
        incoming = outgoing = None
        for endpoint in interface:
            if usb.util.endpoint_type(endpoint.bmAttributes) != usb.util.ENDPOINT_TYPE_BULK:
                continue
            if usb.util.endpoint_direction(endpoint.bEndpointAddress) == usb.util.ENDPOINT_IN:
                incoming = endpoint
            else:
                outgoing = endpoint
        if incoming is not None and outgoing is not None:
            return interface, outgoing, incoming
    raise IOError('No matching USB interface with bulk IN/OUT endpoints')


class UsbInterfaceLease:
    """Release our claim and restore only the kernel driver detached by us."""

    def __init__(self, device, interface):
        self.device = device
        self.interface = interface.bInterfaceNumber
        self.alternate = interface.bAlternateSetting
        self.claimed = False
        self.detached = False

    def claim(self):
        prepare_usb_runtime()
        import usb.util
        with USB_XFER_LOCK:
            try:
                try:
                    active = self.device.is_kernel_driver_active(self.interface)
                except NotImplementedError:
                    active = False
                if active:
                    self.device.detach_kernel_driver(self.interface)
                    self.detached = True
                usb.util.claim_interface(self.device, self.interface)
                self.claimed = True
                if self.alternate:
                    self.device.set_interface_altsetting(
                        interface=self.interface, alternate_setting=self.alternate)
            except Exception:
                self.dispose()
                raise

    def dispose(self):
        with USB_XFER_LOCK:
            device = self.device
            if device is None:
                return
            prepare_usb_runtime()
            import usb.util
            try:
                if self.claimed:
                    try:
                        usb.util.release_interface(device, self.interface)
                    except Exception as exc:
                        logging.getLogger(__name__).warning('USB interface release failed: %s', exc)
                if self.detached:
                    try:
                        device.attach_kernel_driver(self.interface)
                    except Exception as exc:
                        logging.getLogger(__name__).warning('USB kernel driver reattach failed: %s', exc)
            finally:
                try:
                    usb.util.dispose_resources(device)
                except Exception as exc:
                    logging.getLogger(__name__).warning('USB resource disposal failed: %s', exc)
                finally:
                    self.device = None
                    self.claimed = self.detached = False
