"""IT8512BG+ SCPI over an explicitly bound USB VCP session.

ITECH IT8500G+ Programming Guide (SCPI), chapters 6, 7 and 19.
"""
import math
import threading
from src.instruments.comm_adapter.serial_ports import stable_serial_port, serial_open_kwargs


class IT8512BG:
    def __init__(self, port=None):
        self.port = port
        self.ser = None
        self.lock = threading.RLock()
        self._connected = False
        self._connection_lost = False

    def _query(self, command):
        if not self.ser:
            raise OSError('Load is disconnected')
        self.ser.write((command + "\n").encode('ascii'))
        response = self.ser.readline().decode('ascii', errors='strict').strip()
        if not response:
            raise TimeoutError(command + ' timed out')
        return response

    def connect(self):
        with self.lock:
            if not self.port:
                return False, 'IT8512BG+ requires an explicit serial binding'
            try:
                import serial
                self.port = stable_serial_port(self.port)
                self.ser = serial.Serial(self.port, 9600, bytesize=8, parity='N', stopbits=1,
                                         timeout=2, write_timeout=2, **serial_open_kwargs())
                identity = self._query('*IDN?')
                if 'IT8512BG' not in identity.upper():
                    raise ValueError('Unexpected instrument identity: ' + identity)
                self._connected = True
                self._connection_lost = False
                return True, identity
            except Exception as exc:
                self.disconnect()
                return False, str(exc)

    def probe_connection(self, timeout=0.6):
        with self.lock:
            if not self._connected or not self.ser:
                return False
            old_timeout = self.ser.timeout
            try:
                self.ser.timeout = timeout
                return 'IT8512BG' in self._query('*IDN?').upper()
            except Exception:
                self._connection_lost = True
                return False
            finally:
                self.ser.timeout = old_timeout

    def _write_checked(self, command, query, expected, *, enter_remote=True):
        with self.lock:
            try:
                if not self._connected:
                    raise OSError('Load is disconnected')
                if enter_remote:
                    self.ser.write(b'SYST:REM\n')
                    if self._query('*OPC?') != '1':
                        raise RuntimeError('Remote mode operation not confirmed')
                self.ser.write((command + "\n").encode('ascii'))
                if self._query('*OPC?') != '1':
                    raise RuntimeError('Command completion not confirmed')
                actual = self._query(query)
                if not expected(actual):
                    return False, 'Readback mismatch: ' + actual
                return True, 'OK'
            except Exception as exc:
                self._connection_lost = True
                return False, str(exc)

    def set_current(self, amps):
        try:
            amps = float(amps)
            if not math.isfinite(amps) or not 0 <= amps <= 15:
                raise ValueError('current outside 0..15 A')
        except (TypeError, ValueError) as exc:
            return False, str(exc)
        return self._write_checked('CURR %.8g' % amps, 'CURR?',
                                   lambda value: abs(float(value) - amps) <= 0.0001)

    def set_mode(self, mode):
        modes = {'cc': 'CURR', 'cv': 'VOLT', 'cr': 'RES', 'cw': 'POW'}
        target = modes.get(str(mode).lower())
        if target is None:
            return False, 'Unsupported mode'
        return self._write_checked('FUNC ' + target, 'FUNC?',
                                   lambda value: value.upper().startswith(target))

    def set_output(self, on):
        return self._write_checked('INP ' + ('1' if on else '0'), 'INP?',
                                   lambda value: value.strip() == ('1' if on else '0'))

    def set_short(self, on):
        return self._write_checked('INP:SHOR ' + ('1' if on else '0'), 'INP:SHOR?',
                                   lambda value: value.strip() == ('1' if on else '0'))

    def stop_dynamic_mode(self):
        return self._write_checked('TRAN 0', 'TRAN?', lambda value: value.strip() == '0')

    def read_vi(self):
        with self.lock:
            try:
                values = tuple(float(self._query(q)) for q in
                               ('MEAS:VOLT?', 'MEAS:CURR?', 'MEAS:POW?'))
                if not all(math.isfinite(v) for v in values):
                    raise ValueError('Non-finite measurement')
                return values
            except Exception:
                self._connection_lost = True
                return None, None, None

    def local(self):
        return self._write_checked('SYST:LOC', 'SYST:ERR?',
                                   lambda value: value.split(',', 1)[0].strip() in ('0', '+0'),
                                   enter_remote=False)

    def disconnect(self):
        with self.lock:
            handle, self.ser = self.ser, None
            self._connected = False
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    return False
            return True
