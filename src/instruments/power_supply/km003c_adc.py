"""Read KM003C ADC over its vendor USB interface, independently of CDC.

The four-byte ADC request and offsets follow Linux's hwmon/powerz driver.
No configuration changes, kernel-driver detach, reset or PD commands are used.
"""
import struct
import threading

_USB_LOCK = threading.Lock()
_VID, _PID = 0x5FC9, 0x0063


def decode_adc(data):
    data = bytes(data)
    if len(data) < 44 or data[0] != 0x41:
        raise RuntimeError('KM003C USB ADC 响应无效或不完整')
    vbus, ibus = struct.unpack_from('<ii', data, 8)
    cc1, cc2 = struct.unpack_from('<HH', data, 34)
    return {'voltage_v': vbus / 1_000_000, 'current_a': ibus / 1_000_000,
            'cc1_v': cc1 / 10_000, 'cc2_v': cc2 / 10_000, 'source': 'usb_adc'}


def read_adc(serial_number=None):
    try:
        import usb.core
        import usb.util
    except ImportError as exc:
        raise RuntimeError('缺少 PyUSB，无法读取 KM003C 实时电压') from exc
    with _USB_LOCK:
        try:
            devices = list(usb.core.find(find_all=True, idVendor=_VID, idProduct=_PID))
            if serial_number:
                devices = [dev for dev in devices if usb.util.get_string(dev, dev.iSerialNumber) == serial_number]
            if len(devices) != 1:
                raise RuntimeError('KM003C USB 身份匹配数量为 %s，无法确定读取对象' % len(devices))
            dev = devices[0]
            claimed = False
            try:
                # Interface 0 is the vendor data interface. CDC is a separate interface.
                usb.util.claim_interface(dev, 0)
                claimed = True
                dev.write(0x01, b'\x0c\x00\x02\x00', timeout=1000)
                return decode_adc(dev.read(0x81, 64, timeout=1000))
            finally:
                if claimed:
                    usb.util.release_interface(dev, 0)
                usb.util.dispose_resources(dev)
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError('KM003C USB 实时读数失败：%s' % exc) from exc
