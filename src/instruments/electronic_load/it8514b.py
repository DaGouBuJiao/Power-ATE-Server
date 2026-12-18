"""IT8514B+ 电子负载驱动 (串口二进制协议)"""
import time, struct, threading, sys
from src.domain.dynamic_load_timing import quantize_dynamic_timing
from src.domain.test_parameter_values import number
from src.instruments.comm_adapter.deadline import Deadline
from src.instruments.protocols import it8500
from src.instruments.comm_adapter.serial_ports import (
    stable_serial_port, SERIAL_DISCOVERY_LOCK, serial_open_kwargs, prioritize_serial_ports)


class IT8514B:
    def __init__(self, port=None, baud=9600):
        self.port = port
        self.baud = baud
        self.ser = None
        self.addr = 0x00
        self.lock = threading.RLock()
        self._connected = False
        # A lost established session cannot confirm OFF during test cleanup.
        # Preserve this until a new session has completed initialization.
        self._connection_lost = False
        # Cache only nonzero configuration writes. Safe OFF/zero boundaries
        # reassert 0x20 because the front-panel LOCAL key can invalidate this cache.
        self._remote_enabled = False

    def _cleanup_serial(self):
        # 全程持锁: 句柄替换/关闭与 _send_read/_send_write 的串口读写互斥 (竞态修复)
        with self.lock:
            serial_handle = self.ser
            self.ser = None
            self._connected = False
            self._remote_enabled = False
            if serial_handle is not None:
                try:
                    serial_handle.close()
                except Exception:
                    pass

    def _invalidate_serial(self):
        """Forget a failed transport without issuing output or LOCAL commands."""
        with self.lock:
            if self._connected and self.ser is not None:
                self._connection_lost = True
            self._cleanup_serial()

    # ---- PL2303 USB 自动恢复 ----
    _PROBE_RETRIES = 1

    @staticmethod
    def _validate_probe_response(resp, addr=0x00):
        if (resp and len(resp) >= 26 and resp[0] == 0xAA
                and resp[1] == addr and resp[2] == 0x01):
            # 校验和: 帧前 25 字节累加 (对齐 _make_frame), 不匹配视为噪声丢弃 (P1)
            if sum(resp[:25]) & 0xFF != resp[25]:
                return False
            data = resp[3:25]
            if len(data) >= 16:
                cur = struct.unpack('<I', data[0:4])[0] / 10000.0
                vol = struct.unpack('<I', data[4:8])[0] / 1000.0
                if 0 < cur < 1000 and 0 < vol < 1000:
                    return True
        return False

    def _probe_serial_port(self, open_func, success_value, label):
        """Common probe: open serial, send read-info frame, validate 0xAA response."""
        fr = self._make_frame(0x01)
        for retry in range(self._PROBE_RETRIES):
            s = None
            try:
                s = open_func()
                time.sleep(0.1)
                s.reset_input_buffer()
                s.write(fr)
                s.flush()
                time.sleep(0.1)
                resp = b''
                deadline = Deadline(1.0)
                while not deadline.expired:
                    if s.in_waiting > 0:
                        if hasattr(s, 'timeout'):
                            s.timeout = deadline.remaining
                        resp += s.read(min(s.in_waiting, 4096))
                    matching = it8500.find_frame(resp, self.addr, 0x01)
                    if matching is not None:
                        resp = matching
                        break
                    time.sleep(min(0.02, deadline.remaining))
                s.close()
                s = None
                if self._validate_probe_response(resp, self.addr):
                    return success_value
                if retry < self._PROBE_RETRIES - 1:
                    wait = 1.0 + retry
                    print(f'[IT8514B] {label} 探测失败, {wait}s 后重试 ({retry+1}/{self._PROBE_RETRIES})')
                    time.sleep(wait)
            except Exception as e:
                if s is not None:
                    try: s.close()
                    except Exception: pass
                if retry < self._PROBE_RETRIES - 1:
                    wait = 1.0 + retry
                    print(f'[IT8514B] {label} 探测异常: {e}, {wait}s 后重试 ({retry+1}/{self._PROBE_RETRIES})')
                    time.sleep(wait)
        return None

    def _probe_pyserial_port(self, device):
        import serial
        device = stable_serial_port(device)
        return self._probe_serial_port(
            lambda: serial.Serial(device, self.baud, bytesize=8, parity='N',
                                  stopbits=1, timeout=1, write_timeout=1, **serial_open_kwargs()),
            device, str(device))

    def _probe_pl2303_userland(self, vid, pid):
        from src.instruments.electronic_load.pl2303_userland import Pl2303Serial
        return self._probe_serial_port(
            lambda: Pl2303Serial(vendor=vid, product=pid, baudrate=self.baud,
                                 bytesize=8, parity='N', stopbits=1,
                                 timeout=1, write_timeout=1),
            ('PL2303_USERLAND', vid, pid), 'PL2303 userland')

    def _reset_pl2303_usb(self):
        """尝试软件重置 PL2303 USB 设备 (等效拔插)。需要管理员权限, 失败不影响主流程。"""
        if sys.platform != 'win32':
            # Linux reconnect closes/reopens the serial interface. A bus reset
            # would disrupt the kernel serial driver and is not a recovery step.
            return False
        try:
            import subprocess
            print('[IT8514B] 尝试 PowerShell 重置 PL2303 USB 设备...')
            result = subprocess.run(
                ['powershell', '-NoProfile', '-Command',
                 "Get-PnpDevice | Where-Object {"
                 "$_.FriendlyName -like '*PL2303*' -or "
                 "$_.FriendlyName -like '*USB-SERIAL*' -or "
                 "$_.FriendlyName -like '*USB Serial*'} | "
                 "Select-Object -ExpandProperty InstanceId"],
                capture_output=True, text=True, timeout=15,
            )
            device_ids = [d.strip() for d in result.stdout.strip().splitlines() if d.strip()]
            if device_ids:
                ok = True
                for dev_id in device_ids:
                    print(f'[IT8514B] 禁用设备: {dev_id}')
                    r = subprocess.run(
                        ['powershell', '-NoProfile', '-Command',
                         f"Disable-PnpDevice -InstanceId '{dev_id}' -Confirm:$false"],
                        timeout=15,
                    )
                    if r.returncode != 0:
                        print(f'[IT8514B] 禁用设备失败 (returncode={r.returncode}): {dev_id}')
                        ok = False
                    time.sleep(1.0)
                    print(f'[IT8514B] 启用设备: {dev_id}')
                    r = subprocess.run(
                        ['powershell', '-NoProfile', '-Command',
                         f"Enable-PnpDevice -InstanceId '{dev_id}' -Confirm:$false"],
                        timeout=15,
                    )
                    if r.returncode != 0:
                        print(f'[IT8514B] 启用设备失败 (returncode={r.returncode}): {dev_id}')
                        ok = False
                    time.sleep(2.5)
                if ok:
                    print('[IT8514B] PowerShell USB 重置完成')
                    return True
                print('[IT8514B] PowerShell USB 重置未完全成功 (部分设备操作失败), 回退 pyusb reset')
            else:
                print('[IT8514B] 未找到 PL2303 PnP 设备节点')
        except Exception as e:
            print(f'[IT8514B] PowerShell 重置失败: {e}')

        try:
            from src.instruments.comm_adapter.usb_backend import USB_XFER_LOCK, prepare_usb_runtime
            prepare_usb_runtime()
            import usb.core
            print('[IT8514B] 尝试 pyusb reset PL2303...')
            # 持全局 USB 锁: find/reset 与其他 pyusb 设备并发传输互斥 (修复12)
            with USB_XFER_LOCK:
                dev = usb.core.find(idVendor=0x067B, idProduct=0x2303)
                if dev:
                    dev.reset()
            if dev:
                time.sleep(2.5)
                print('[IT8514B] pyusb reset 完成')
                return True
            else:
                print('[IT8514B] pyusb 未找到 PL2303 设备 (0x067B:0x2303)')
        except ImportError:
            print('[IT8514B] pyusb 未安装, 跳过 USB reset')
        except Exception as e:
            print(f'[IT8514B] pyusb reset 失败: {e}')

        return False

    def _scan_port(self):
        with SERIAL_DISCOVERY_LOCK:
            return self._scan_port_locked()

    def _scan_port_locked(self):
        """自动扫描串口, 发送读取设备信息命令 (0x01), 检查是否返回 0xAA 开头的 26 字节帧。"""
        try:
            import serial.tools.list_ports
            ports = serial.tools.list_ports.comports()
            if sys.platform.startswith('linux'):
                ports = prioritize_serial_ports(ports, 0x067B)
            for p in ports:
                if 'Bluetooth' in (p.description or '') or 'Bluetooth' in (p.device or ''):
                    continue
                result = self._probe_pyserial_port(p.device)
                if result is not None:
                    return result
        except ImportError:
            pass

        if sys.platform != 'win32':
            # Linux has a kernel PL2303 tty driver. Do not detach it as an
            # automatic fallback when a tty is busy or inaccessible.
            return None

        try:
            from src.instruments.electronic_load.pl2303_userland import find_pl2303
            for vid, pid in find_pl2303():
                result = self._probe_pl2303_userland(vid, pid)
                if result is not None:
                    return result
        except ImportError:
            pass

        print('[IT8514B] 串口探测失败 (连接阶段跳过 USB 重置)')
        return None

    def connect(self):
        # 全程持锁: 断连状态判定与句柄替换原子化, 防止并发 close/_send_* 竞态
        with self.lock, SERIAL_DISCOVERY_LOCK:
            if self._connected and self.ser is not None:
                return True, "already connected"
            previous_connection_lost = self._connection_lost
            self._cleanup_serial()

            if not self.port:
                self.port = self._scan_port()
                if not self.port:
                    return False, "IT8514B+ not found (无匹配串口设备)"
            try:
                if isinstance(self.port, tuple) and self.port[0] == 'PL2303_USERLAND':
                    from src.instruments.electronic_load.pl2303_userland import Pl2303Serial
                    self.ser = Pl2303Serial(
                        vendor=self.port[1], product=self.port[2],
                        baudrate=self.baud, bytesize=8, parity='N', stopbits=1,
                        timeout=2, write_timeout=2,
                    )
                else:
                    import serial
                    self.port = stable_serial_port(self.port)
                    self.ser = serial.Serial(
                        self.port, self.baud, bytesize=8, parity='N', stopbits=1, timeout=2,
                        write_timeout=2, **serial_open_kwargs()
                    )
                time.sleep(0.1)
                self._connected = True
                cmd, data = self._send_read(0x01)
                if data:
                    info = "IT8514B+ %.0fA/%.0fV/%.0fW" % (
                        struct.unpack('<I', data[0:4])[0] / 10000.0,
                        struct.unpack('<I', data[4:8])[0] / 1000.0,
                        struct.unpack('<I', data[12:16])[0] / 1000.0,
                    )
                    if not self._send_write(0x90):
                        self._cleanup_serial()
                        return False, 'Initialization command 0x90 failed'
                    if not self._ensure_remote():
                        self._cleanup_serial()
                        return False, 'Remote enable 0x20 failed'
                    # Establish OFF before changing mode or the current setpoint.
                    for command in (0x21, 0x5D, 0x28):
                        if not self._send_write(command, bytes([0])):
                            self._cleanup_serial()
                            return False, 'Initialization command 0x%02X failed' % command
                    ok, message = self.set_current(0)
                    if not ok:
                        self._cleanup_serial()
                        return False, message
                    self._connection_lost = False
                    return True, info
                self._cleanup_serial()
                return False, "No response on %s" % self.port
            except Exception as e:
                self._cleanup_serial()
                return False, str(e)
            finally:
                if not self._connected:
                    # A failed first initialization was never an active load;
                    # a failed reconnect must retain the earlier loss evidence.
                    self._connection_lost = previous_connection_lost

    def _make_frame(self, cmd, data=None):
        return it8500.encode(cmd, data, self.addr)

    def _read_response_frame(self, command, timeout):
        """Read a complete matching frame within one monotonic response budget."""
        response = bytearray()
        deadline = Deadline(timeout)
        serial_handle = self.ser
        has_timeout = False
        try:
            has_timeout = hasattr(serial_handle, 'timeout')
            old_timeout = serial_handle.timeout if has_timeout else None
            while True:
                frame = it8500.find_frame(response, self.addr, command)
                if frame is not None:
                    return frame
                remaining = deadline.remaining
                if remaining <= 0:
                    return None
                count = serial_handle.in_waiting
                if count:
                    if has_timeout:
                        serial_handle.timeout = remaining
                    response.extend(serial_handle.read(min(count, 4096)))
                    # Retain one partial frame, without accumulating unbounded noise.
                    if len(response) > 4096:
                        del response[:-25]
                else:
                    time.sleep(min(0.02, remaining))
        except Exception:
            self._invalidate_serial()
            raise
        finally:
            # An I/O failure already detached/closed this handle. Reconfiguring
            # it can raise EBADF and mask the original transport error.
            if self.ser is serial_handle and has_timeout:
                try:
                    serial_handle.timeout = old_timeout
                except Exception:
                    self._invalidate_serial()
                    raise

    def _send_read(self, cmd, timeout=1.0):
        with self.lock:
            if not self._connected or self.ser is None:
                return None, None
            frame = self._make_frame(cmd)
            try:
                self.ser.reset_input_buffer()
                self.ser.write(frame)
                self.ser.flush()
            except Exception:
                self._invalidate_serial()
                raise
            frame = self._read_response_frame(cmd, timeout)
            if frame is not None:
                return frame[2], frame[3:25]
            return None, None

    def _send_write(self, cmd, data=None):
        """Require the IT8500+ status reply (0x12, status 0x80) for success.

        A checksum-valid error status, unrelated reply or response timeout is
        a failed write. See IT8500+ programming guide section 3.47.
        """
        with self.lock:
            if not self._connected or self.ser is None:
                return False
            frame = self._make_frame(cmd, data)
            try:
                self.ser.reset_input_buffer()
                self.ser.write(frame)
                self.ser.flush()
            except Exception:
                self._invalidate_serial()
                raise
            frame = self._read_response_frame(it8500.STATUS_COMMAND, 0.5)
            if frame is None:
                print('[IT8514B] Write 0x%02X: no matching status reply' % cmd)
                return False
            if frame[3] != it8500.STATUS_OK:
                print('[IT8514B] Write 0x%02X: device status 0x%02X' % (cmd, frame[3]))
                return False
            return True

    def probe_connection(self, timeout=0.5):
        """Read information (0x01) on this session, with no output side effects.

        Lock wait, write and response polling share one finite budget in seconds.
        Protocol failures return False without asserting a transport disconnect;
        serial exceptions invalidate the handle, with no reconnect or replay.
        Return None if the session owner consumes the lock-wait budget, so a
        background health check can skip a busy session without disconnecting it.
        """
        try:
            deadline = Deadline(timeout)
        except (TypeError, ValueError, OverflowError):
            return False
        if deadline.expired:
            return False
        if not self.lock.acquire(timeout=deadline.remaining):
            return None
        try:
            if not self._connected or self.ser is None:
                return False
            if deadline.expired:
                return None
            serial_handle = self.ser
            has_write_timeout = False
            success = False
            try:
                has_write_timeout = hasattr(serial_handle, 'write_timeout')
                old_write_timeout = serial_handle.write_timeout if has_write_timeout else None
                serial_handle.reset_input_buffer()
                if deadline.expired:
                    return False
                if has_write_timeout:
                    serial_handle.write_timeout = deadline.remaining
                frame = self._make_frame(0x01)
                if serial_handle.write(frame) != len(frame):
                    raise OSError('Short serial write during connection probe')
                # flush()/tcdrain is not bounded by pyserial write_timeout.
                # A synchronous write followed by the read is sufficient here.
                success = self._read_response_frame(0x01, deadline.remaining) is not None
            except Exception:
                self._invalidate_serial()
            finally:
                if self.ser is serial_handle and has_write_timeout:
                    try:
                        serial_handle.write_timeout = old_write_timeout
                    except Exception:
                        self._invalidate_serial()
                        success = False
            return success
        finally:
            self.lock.release()

    def _ensure_remote(self, *, force=False):
        """Acquire remote control; force at safe OFF/zero and cleanup boundaries.

        A panel LOCAL press does not close the serial session. The cached flag
        cannot prove remote ownership across manual use between tests. Clear it
        before a forced write, so a NACK/timeout cannot preserve stale success.
        Positive setpoints retain session deduplication; failed commands are not
        replayed and the LOCAL key is never locked out.
        """
        if force:
            self._remote_enabled = False
        if not self._remote_enabled:
            if self._send_write(0x20, bytes([1])):
                self._remote_enabled = True
                return True
            return False
        return True

    def set_current(self, amps):
        if not self._connected:
            return False, '负载未连接'
        try:
            # 边界 clamp (对齐 set_dynamic_mode): 负值/超 2^32-1 不再让 pack_into 抛 struct.error 穿透
            cur_val = max(0, min(4294967295, int(round(amps * 10000))))
            with self.lock:
                if not self._ensure_remote(force=cur_val == 0):
                    return False, '远程使能失败: 无法设定电流 %.4fA' % amps
                data = bytearray(22)
                struct.pack_into('<I', data, 0, cur_val)
                if not self._send_write(0x2A, data):
                    return False, '电流设定写入失败 (设备NACK): %.4fA' % amps
            return True, '电流设定: %.4fA' % amps
        except Exception as e:
            return False, str(e)

    # 0x00=CC 0x01=CV 0x02=CW 0x03=CR 0x04=CC动态 0x05=CV动态 0x06=CW动态 0x07=CR动态
    _MODE_CODE = {'CC': 0x00, 'CV': 0x01, 'CW': 0x02, 'CR': 0x03}

    def set_mode(self, mode):
        if not self._connected:
            return False, '负载未连接'
        mode = (mode or 'CC').upper().strip()
        if mode not in self._MODE_CODE:
            return False, '不支持的模式: %s (仅 CC/CV/CR/CW)' % mode
        try:
            with self.lock:
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法切换到 %s 模式' % mode
                time.sleep(0.05)
                if not self._send_write(0x28, bytes([self._MODE_CODE[mode]])):
                    return False, '模式切换写入失败 (设备NACK): %s' % mode
                time.sleep(0.1)
            return True, '已切换到 %s 模式' % mode
        except Exception as e:
            return False, str(e)

    def set_voltage(self, volts):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法设定电压 %.3fV' % volts
                data = bytearray(22)
                struct.pack_into('<I', data, 0, max(0, int(round(volts * 1000))))
                if not self._send_write(0x2C, data):
                    return False, '电压设定写入失败 (设备NACK): %.3fV' % volts
            return True, '电压设定: %.3fV' % volts
        except Exception as e:
            return False, str(e)

    def set_resistance(self, ohms):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法设定电阻 %.4fΩ' % ohms
                data = bytearray(22)
                struct.pack_into('<I', data, 0, max(0, int(round(ohms * 10000))))
                if not self._send_write(0x30, data):
                    return False, '电阻设定写入失败 (设备NACK): %.4fΩ' % ohms
            return True, '电阻设定: %.4fΩ' % ohms
        except Exception as e:
            return False, str(e)

    def set_power(self, watts):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法设定功率 %.3fW' % watts
                data = bytearray(22)
                struct.pack_into('<I', data, 0, max(0, int(round(watts * 1000))))
                if not self._send_write(0x2E, data):
                    return False, '功率设定写入失败 (设备NACK): %.3fW' % watts
            return True, '功率设定: %.3fW' % watts
        except Exception as e:
            return False, str(e)

    def set_load_mode(self, mode, value):
        mode = (mode or 'CC').upper().strip()
        if mode not in self._MODE_CODE:
            return False, '不支持的模式: %s' % mode
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法切换 %s 模式设定' % mode
                time.sleep(0.05)
                if not self._send_write(0x28, bytes([self._MODE_CODE[mode]])):
                    return False, '模式切换写入失败 (设备NACK): %s' % mode
                time.sleep(0.1)
                if mode == 'CC':
                    ok, msg = self.set_current(value)
                elif mode == 'CV':
                    ok, msg = self.set_voltage(value)
                elif mode == 'CR':
                    ok, msg = self.set_resistance(value)
                else:  # 'CW'
                    ok, msg = self.set_power(value)
                if not ok:
                    return False, msg
            return True, '%s 模式设定: %.4f' % (mode, value)
        except Exception as e:
            return False, str(e)

    def set_output(self, on):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote(force=not on):
                    return False, '远程使能失败: 无法%s输出' % ('开启' if on else '关闭')
                data = bytearray(22)
                data[0] = 1 if on else 0
                if not self._send_write(0x21, data):
                    return False, '输出开关写入失败 (设备NACK): %s' % ('ON' if on else 'OFF')
            return True, '输出已开启' if on else '输出已关闭'
        except Exception as e:
            return False, str(e)

    def set_dynamic_mode(self, low_a, high_a, freq_hz, duty_pct=50, slew_a_per_us=None):
        """设置 IT8500+ 动态电流模式 (TRANSITION 模式)
        
        协议流程 (按 IT8500+ 编程手册):
          1. 32H 写入动态参数 (A/B电流 + T1/T2时间 + 连续模式)
          2. 20H 使能远程控制
          3. 28H 设为 CC 模式 (0x00)
          4. 5DH 设为 TRANSITION 工作模式 (0x02)
          5. 58H 设为 BUS 触发 (0x02)
          6. 调用 trigger() 发送5AH启动切换
        
        T1/T2 是电流 A/B 的驻留时间，不是电流上升/下降斜率。
        32H 帧没有斜率字段，本流程尚未实现并验证 TRANSITION 斜率设置，
        因此非 None 的 slew 明确拒绝；这不表示硬件不支持动态电流斜率。
        返回消息区分请求值与按 0.1ms tick 量化后的编程值，未测量波形。
        """
        if not self._connected:
            return False, '负载未连接'
        try:
            if slew_a_per_us is not None:
                return False, '当前驱动未实现并验证 TRANSITION 的 slew_a_per_us 斜率设置'
            timing = quantize_dynamic_timing(freq_hz, duty_pct)
            t1_val, t2_val = timing['t1_ticks'], timing['t2_ticks']
            # 电流值: 单位 0.1mA (值 × 10000)
            low_a = number(low_a, '动态低电流', 0, 4294967295 / 10000)
            high_a = number(high_a, '动态高电流', 0, 4294967295 / 10000)
            if high_a <= low_a:
                return False, '动态高电流必须大于低电流'
            low_val, high_val = int(round(low_a * 10000)), int(round(high_a * 10000))
            if high_val <= low_val:
                return False, '动态电流量化后必须有至少0.1mA的高低差'
            with self.lock:
                # ---- 1. 32H: 写入动态电流参数 ----
                # 字节布局 (IT8500+ 手册 3.11, 帧长22字节, data[0]=字节4):
                #   data[0:4]  = 电流A (4字节, 低位在前)
                #   data[4:6]  = T1 时间 (2字节, 1单位=0.1ms)
                #   data[6:10] = 电流B (4字节, 低位在前)
                #   data[10:12]= T2 时间 (2字节, 1单位=0.1ms)
                #   data[12]   = 动态操作模式 (0=CONTINUOUS)
                data = bytearray(22)
                struct.pack_into('<I', data, 0, low_val)
                struct.pack_into('<H', data, 4, t1_val)
                struct.pack_into('<I', data, 6, high_val)
                struct.pack_into('<H', data, 10, t2_val)
                data[12] = 0  # CONTINUOUS 连续模式
                if not self._send_write(0x32, data):
                    return False, '动态参数写入失败 (设备NACK, 0x32)'
                time.sleep(0.1)
                # ---- 2. 20H: 使能远程控制 ----
                # 注: 此 0x20 是 ITC 手册规定的 TRANSITION 序列步骤之一 (须在 32H 之后),
                # 有意保留直接发送、不走 _ensure_remote (改进清单#32): 会话标志可能已置位
                # 而跳过发送会破坏手册时序; 序列成功后 _remote_enabled 保持原值不变,
                # 设备已处于远程态, 即便标志为 False 也只会多补发一次 0x20, 无害。
                if not self._send_write(0x20, bytes([1])):
                    return False, '远程使能失败 (设备NACK, 动态模式序列 0x20)'
                time.sleep(0.05)
                # ---- 3. 28H: 设为 CC 模式 (手册 3.6, 仅接受 0-3) ----
                if not self._send_write(0x28, bytes([0x00])):  # 0x00=CC
                    return False, 'CC 模式写入失败 (设备NACK, 0x28)'
                time.sleep(0.05)
                # ---- 4. 5DH: 设为 TRANSITION 工作模式 (手册 3.34) ----
                # 0=FIXED, 1=SHORT, 2=TRANSITION, 3=LIST
                if not self._send_write(0x5D, bytes([2])):
                    return False, 'TRANSITION 模式写入失败 (设备NACK, 0x5D)'
                time.sleep(0.05)
                # ---- 5. 58H: 触发模式设为 BUS (手册 3.31) ----
                # TRANSITION 模式需触发信号才启动 A/B 切换
                if not self._send_write(0x58, bytes([2])):
                    return False, 'BUS 触发模式写入失败 (设备NACK, 0x58)'
                time.sleep(0.05)
                # T1/T2 只规定 A/B 驻留时间，不宣称设置电流边沿斜率。
            return True, ('动态CC: %.4fA↔%.4fA 编程值 %.6fHz %.4f%% '
                          '(请求 %sHz/%s%%, T1=%.1fms T2=%.1fms)') % (
                low_val / 10000.0, high_val / 10000.0,
                timing['freq_hz_actual'], timing['duty_pct_actual'],
                freq_hz, duty_pct, t1_val / 10.0, t2_val / 10.0)
        except Exception as e:
            return False, str(e)

    def set_current_slew(self, rise_a_per_us, fall_a_per_us=None):
        """设置电流上升/下降斜率 (命令 B0H/B2H, 见 IT8500 手册 3.76/3.77)。
        单位 A/uS, 协议值 = A/uS × 100000 (分辨率 0.00001 A/uS)。
        IT8514B+ 范围: 低电流量程(0~6A) 0.001~0.15 A/uS, 高电流量程(0~60A) 0.01~0.8 A/uS。
        fall_a_per_us 为 None 时与 rise 相同。"""
        if not self._connected:
            return False, '负载未连接'
        if fall_a_per_us is None:
            fall_a_per_us = rise_a_per_us
        try:
            rise_val = max(0, min(4294967295, int(round(rise_a_per_us * 100000))))
            fall_val = max(0, min(4294967295, int(round(fall_a_per_us * 100000))))
            with self.lock:
                d = bytearray(22)
                struct.pack_into('<I', d, 0, rise_val)
                if not self._send_write(0xB0, d):
                    return False, '上升斜率写入失败 (设备NACK, 0xB0)'
                time.sleep(0.05)
                d2 = bytearray(22)
                struct.pack_into('<I', d2, 0, fall_val)
                if not self._send_write(0xB2, d2):
                    return False, '下降斜率写入失败 (设备NACK, 0xB2)'
                time.sleep(0.05)
            return True, '斜率: 上升%.4fA/uS 下降%.4fA/uS' % (rise_a_per_us, fall_a_per_us)
        except Exception as e:
            return False, str(e)

    def trigger(self):
        """发送一个 BUS 型触发信号 (命令 5AH, 见 IT8500 手册 3.32)。
        TRANSITION(动态)模式下负载需收到触发信号才开始 A/B 连续切换。

        修复93: 返回 (bool, msg) 元组, 与其他 setter 一致 (原裸 True/False,
        调用方 test_engine 未拆包暂未炸, 但 API 不一致易被误用)。"""
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._send_write(0x5A):
                    return False, '触发信号写入失败 (设备NACK, 0x5A)'
            return True, '触发信号已发送'
        except Exception as e:
            return False, str(e)

    def stop_dynamic_mode(self):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote(force=True):
                    return False, '远程使能失败: 无法关断动态负载'
                data = bytearray(22)
                data[0] = 0
                if not self._send_write(0x21, data):
                    return False, '输出关断写入失败 (设备NACK, 0x21)'
                time.sleep(0.1)
                if not self._ensure_remote():
                    return False, '远程使能失败: 无法退出动态模式'
                time.sleep(0.05)
                if not self._send_write(0x28, bytes([0x00])):
                    return False, 'CC 模式写入失败 (设备NACK, 0x28)'
                time.sleep(0.05)
                if not self._send_write(0x5D, bytes([0])):
                    return False, 'FIXED 模式写入失败 (设备NACK, 0x5D)'
                time.sleep(0.1)
                ok, msg = self.set_current(0)
                if not ok:
                    return False, msg
            return True, '已停止动态模式, 切回静态CC'
        except Exception as e:
            return False, str(e)

    def set_short(self, on):
        if not self._connected:
            return False, '负载未连接'
        try:
            with self.lock:
                if not self._ensure_remote(force=not on):
                    return False, '远程使能失败: 无法切换短路模式'
                # 手册 3.34: 5DH 设置工作模式, 第四字节 0=FIXED 1=SHORT 2=TRANSITION 3=LIST
                # (旧实现误用 20H/29H/28H —— 20H是控制模式/29H读操作模式/28H设CC-CV-CW-CR,
                # 短路从未真正生效, 短路测试因此抓不到波形)
                data = bytearray(22)
                data[0] = 1 if on else 0
                if not self._send_write(0x5D, data):
                    return False, '短路模式写入失败 (设备NACK, 0x5D)'
                time.sleep(0.2)
                return True, 'SHORT ON (短路已开启)' if on else 'SHORT OFF (切回FIXED)'
        except Exception as e:
            return False, str(e)

    def read_vi(self):
        cmd, data = self._send_read(0x5F)
        if data and len(data) >= 22:
            return (
                struct.unpack('<I', data[0:4])[0] / 1000.0,
                struct.unpack('<I', data[4:8])[0] / 10000.0,
                struct.unpack('<I', data[8:12])[0] / 1000.0,
            )
        return None, None, None

    def close(self):
        with self.lock:
            success = True
            try:
                if self._connected and self.ser is not None:
                    for operation in (lambda: self.set_current(0)[0],
                                      lambda: self.set_output(False)[0],
                                      lambda: self._send_write(0x20, bytes([0]))):
                        try:
                            if not operation():
                                success = False
                        except Exception:
                            success = False
            finally:
                self._cleanup_serial()
            return success

    def disconnect(self):
        return self.close()
