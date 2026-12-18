# -*- coding: utf-8 -*-
"""
SH-X 多路温度测试仪驱动 (深圳市深华轩科技)
==========================================
接口 : USB转RS232 串口, 默认 COM5 / 2400bps / 8N1
协议 : 自定义协议 (非 Modbus RTU)
  - 帧头 0x85 (TPID)
  - CRC16 与 Modbus 同多项式, 但高字节在前
  - 新版指令带 CRC: 0x11 连接检测, 0x13 读取多通道温度
  - 实时温度公式: raw_value / 10.0 (大端有符号16位)
  - 特殊值: 0x7777=通道关, 0x7FFF=断偶, 0x7F7F=短路

参考实测: 见 docs/参考文档/温度测试仪/ 与 communicaton.md。
"""
import time
import threading
import sys
from src.instruments.comm_adapter.deadline import Deadline

from src.instruments.comm_adapter.serial_ports import (
    SERIAL_DISCOVERY_LOCK, serial_open_kwargs, prioritize_serial_ports)

try:
    import serial
    import serial.tools.list_ports as _list_ports
except ImportError:
    serial = None
    _list_ports = None


# ============================================================
#  协议常量
# ============================================================
from src.instruments.protocols.shx import (
    SHX_TPID, CMD_CONNECT_NEW, CMD_READ_ALL_CH,
    modbus_crc16 as modbus_crc16, build_shx_frame as build_shx_frame,
    verify_shx_crc as verify_shx_crc, parse_temperatures,
)


def _shx_log(msg):
    """SH-X 驱动调试日志: 写入统一日志 (km003c_debug.log), 自动附带当前线程 run-id。"""
    try:
        from src.utils.logger import log as _log
        _log('[SH-X] ' + msg)
    except Exception:
        pass


def find_shx_port(exclude_ports=None, baud=2400, timeout=0.6):
    with SERIAL_DISCOVERY_LOCK:
        return _find_shx_port_locked(exclude_ports, baud, timeout)


def _find_shx_port_locked(exclude_ports=None, baud=2400, timeout=0.6):
    """自动探测 SH-X 所在 COM 口 (修复145: 端口重枚举后不再写死 COM5)。

    对每个可用串口以 2400/8N1 发送 0x13 读温度帧, 收到 TPID=0x85 且命令码=0x13
    者即为 SH-X (协议级辨识, 与继电器/负载的 CH340/PL2303 可区分)。
    被其他仪器占用的口 (打开抛 PermissionError) 自动跳过, 不打扰已有连接。

    返回 COM 口名 (str) 或 None (无设备/串口库不可用)。
    """
    if serial is None or _list_ports is None:
        return None
    from src.instruments.comm_adapter.serial_ports import stable_serial_port, serial_port_key
    exclude = {serial_port_key(e) for e in (exclude_ports or set())}
    ports = _list_ports.comports()
    if sys.platform.startswith('linux'):
        ports = prioritize_serial_ports(ports, 0x0403)
    for p in ports:
        dev = stable_serial_port(p.device or '')
        if serial_port_key(dev) in exclude:
            continue
        try:
            ser = serial.Serial(dev, baud, bytesize=8, parity='N', stopbits=1,
                                timeout=timeout, write_timeout=timeout, **serial_open_kwargs())
        except Exception:
            continue  # 被占用 (其他仪器) / 无权限: 跳过
        try:
            ser.reset_input_buffer()
            ser.write(build_shx_frame(CMD_READ_ALL_CH))
            time.sleep(0.1)
            resp = ser.read(6)
            if len(resp) >= 3 and resp[0] == SHX_TPID and resp[1] == CMD_READ_ALL_CH:
                _shx_log('自动探测找到 SH-X: %s' % dev)
                return dev
        except Exception:
            pass
        finally:
            try:
                ser.close()
            except Exception:
                pass
    return None


class SHXTemperature:
    """SH-X 多路温度测试仪驱动 (自定义协议)。

    默认参数:
      - port='COM5', baud=2400, num_channels=8
      - 数据格式 8N1, 超时 1.0s
    """

    def __init__(self, port=None, baud=2400, num_channels=8, timeout=1.0):
        # 修复145: 端口自动探测 — port 传 None 时 connect() 按 0x13 协议探测
        # SH-X 实际所在串口 (USB 重枚举后 COM 号可能变化), 找不到回退默认 COM5
        # (与旧行为一致: 连不上则温度留空, 不阻塞老化测试)。
        self.port = port
        self.baud = baud
        self.num_channels = num_channels
        self.timeout = timeout
        self.ser = None
        self.lock = threading.RLock()
        self._connected = False

    @property
    def is_connected(self):
        return self._connected and self.ser is not None

    def _cleanup_serial(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    def _safe_close(self, wait_timeout=2.0):
        """Keep a pending close owned and observable; never report timeout as closed."""
        with self.lock:
            ser, self.ser = self.ser, None
            pending = getattr(self, '_close_thread', None)
        if pending is not None:
            pending.join(timeout=wait_timeout)
            if pending.is_alive():
                return False
            self._close_thread = None
        if ser is None:
            return getattr(self, '_close_error', None) is None
        self._close_error = None
        def close_handle():
            try:
                ser.close()
            except Exception as exc:
                self._close_error = str(exc)
        thread = threading.Thread(target=close_handle, name='shx-serial-close', daemon=True)
        self._close_thread = thread
        thread.start()
        thread.join(timeout=wait_timeout)
        if thread.is_alive():
            return False
        self._close_thread = None
        return self._close_error is None

    def connect(self):
        """打开串口。port 未指定 (None/空) 时先按协议自动探测。返回 (ok, info)。"""
        if serial is None:
            return False, 'pyserial 未安装'
        with self.lock, SERIAL_DISCOVERY_LOCK:
            if self._connected and self.ser is not None:
                return True, 'already connected'
            if not self._safe_close():
                self._connected = False
                return False, 'Previous SH-X serial close did not complete'
            had_port = bool(self.port)
            from src.instruments.comm_adapter.serial_ports import stable_serial_port
            try_port = stable_serial_port(self.port)
            if had_port:
                self.port = try_port
            if not try_port:
                try_port = find_shx_port()
                if try_port:
                    self.port = try_port
                    # 修复166: 探测-关闭-立刻重开会让 FTDI 句柄滞留 (打开即 PermissionError),
                    # 探测完成后等待片刻让驱动真正释放句柄再正式打开。
                    time.sleep(0.2)
                else:
                    # 修复166: 探测失败本次仅尝试默认 COM5, 不写死端口 —
                    # 保持 self.port=None, 下次 connect 重新探测 (USB 重枚举换口
                    # 或句柄滞留期结束后可自愈, 不再永久卡死在旧端口)。
                    if sys.platform != 'win32':
                        self._connected = False
                        return False, 'SH-X not found (无匹配串口设备)'
                    try_port = 'COM5'
            # 修复166: 打开失败等待后重试一次 (FTDI 句柄释放竞争下首次打开可能被拒)
            last_err = None
            for _ in range(2):
                try:
                    self.ser = serial.Serial(
                        try_port, self.baud, bytesize=8, parity='N', stopbits=1,
                        timeout=self.timeout, write_timeout=self.timeout, **serial_open_kwargs(),
                    )
                    time.sleep(0.1)
                    self._connected = True
                    return True, 'SH-X %s@%d' % (try_port, self.baud)
                except Exception as e:
                    last_err = e
                    self.ser = None
                    time.sleep(0.5)
            self._connected = False
            # 修复166续80: 钉死端口已不存在 (FileNotFoundError = USB 重枚举换口/
            # 设备拔出) 时同样清除 self.port 强制下轮重探 — 旧实现仅探测失败时清除,
            # 启动快照带 port 的设备换口后 CM 重连无限重试死端口 (实机 08-31:
            # COM5 消失后 #13~#17 反复打空, 设备已回 COM9 也永远找不到)。
            if not had_port or type(last_err).__name__ == 'FileNotFoundError':
                self.port = None
            return False, '打开串口 %s 失败: %s' % (try_port, last_err)

    def disconnect(self):
        with self.lock:
            closed = self._safe_close()
            self._connected = False
            return closed

    def _read_response(self, expected_len, max_wait=None):
        """Collect fragments within one monotonic deadline, restoring serial timeout."""
        buf = b""
        deadline = Deadline(self.timeout if max_wait is None else max_wait)
        has_timeout = hasattr(self.ser, 'timeout')
        original_timeout = self.ser.timeout if has_timeout else None
        try:
            while len(buf) < expected_len:
                remaining = deadline.remaining
                if remaining <= 0:
                    break
                if has_timeout:
                    # A short pyserial timeout must not end a fragmented frame early;
                    # each read may use only the remaining total response budget.
                    self.ser.timeout = remaining
                chunk = self.ser.read(expected_len - len(buf))
                if not chunk:
                    break
                buf += chunk
        finally:
            if has_timeout:
                self.ser.timeout = original_timeout
        return buf

    def connect_device(self):
        """发送连接命令 (0x11), 返回设备类型标志; 通信失败抛异常。

        修复166: 首帧响应可能是设备上电/上次通信残留的垃圾字节 (实测收到
        0xAD 字节流或错位 TPID), 协议校验失败/无响应自动重发一次
        (实测第二次必正常); IO 级异常 (FTDI 句柄失效等) 不重试,
        直接置未连接使上层触发重连。
        """
        with self.lock:
            if not self._connected or self.ser is None:
                raise RuntimeError('串口未连接')
            req = build_shx_frame(CMD_CONNECT_NEW)
            for _attempt in range(2):
                try:
                    self.ser.reset_input_buffer()
                    self.ser.write(req)
                    time.sleep(0.05)
                    resp = self._read_response(5)
                except Exception as e:
                    # IO 级通信异常 (如 FTDI 句柄失效抛 PermissionError): 置未连接并记日志,
                    # 使上层触发重连 (08-11 实测, 见 communicaton.md 修复67)
                    self._connected = False
                    _shx_log('connect_device 通信异常, 已置未连接: %s: %s' % (type(e).__name__, e))
                    raise
                try:
                    if not resp:
                        raise RuntimeError('连接无响应 (超时)')
                    if len(resp) != 5:
                        raise ValueError('SH-X 连接响应不完整: 期望5字节, 收到%d' % len(resp))
                    if resp[0] != SHX_TPID:
                        raise ValueError('TPID 不匹配: %02X' % resp[0])
                    if resp[1] != CMD_CONNECT_NEW:
                        raise ValueError('响应命令不匹配: 期望 %02X, 收到 %02X' % (CMD_CONNECT_NEW, resp[1]))
                    # Captured response 851101b9ad: type=01, CRC(851101)=B9AD.
                    # The type is part of the CRC payload, unlike the 0x13 header.
                    if not verify_shx_crc(resp[:3], resp[3:5]):
                        raise ValueError('SH-X 连接响应 CRC 校验失败')
                    return resp[2]
                except (ValueError, RuntimeError) as exc:
                    _shx_log('connect_device 响应校验失败 attempt=%d frame=%s: %s'
                             % (_attempt + 1, resp.hex(), exc))
                    if _attempt == 0:
                        time.sleep(0.1)
                        continue  # 首帧垃圾/错位/无响应: 重发一次
                    raise

    def read_temperatures(self):
        """读取所有通道温度 (0x13)。返回 list[float], 单位 °C; 异常时抛出。

        修复166: 与 connect_device 同策 — 协议校验失败/无响应自动重发一次
        (设备首帧响应可能带残留垃圾字节); IO 级异常不重试直接置未连接。
        """
        with self.lock:
            if not self._connected or self.ser is None:
                raise RuntimeError('串口未连接')
            req = build_shx_frame(CMD_READ_ALL_CH)
            # 响应: TPID + 0x13 + CRC(2) + data(16*groups) + CRC(2)
            group_count = (self.num_channels + 7) // 8
            data_len = 16 * group_count
            expected_len = 4 + data_len + 2
            for _attempt in range(2):
                try:
                    self.ser.reset_input_buffer()
                    self.ser.write(req)
                    time.sleep(0.05)
                    resp = self._read_response(expected_len)
                except Exception as e:
                    # IO 级通信异常: 置未连接并记日志, 使上层触发重连
                    self._connected = False
                    _shx_log('read_temperatures 通信异常, 已置未连接: %s: %s' % (type(e).__name__, e))
                    raise
                try:
                    if not resp:
                        raise RuntimeError('设备无响应 (超时)')
                    if len(resp) != expected_len:
                        raise ValueError('SH-X 温度响应不完整: 期望%d字节, 收到%d'
                                         % (expected_len, len(resp)))
                    if resp[0] != SHX_TPID or resp[1] != CMD_READ_ALL_CH:
                        if resp[1] & 0x80:
                            raise ValueError('设备异常响应: 0x%02X' % resp[1])
                        raise ValueError(
                            '响应不匹配: 期望 %02X/%02X, 收到 %02X/%02X'
                            % (SHX_TPID, CMD_READ_ALL_CH, resp[0], resp[1])
                        )
                    # 响应 CRC 校验: 帧头 CRC(2) 覆盖 TPID+CMD, 尾部 CRC(2) 覆盖 data 部分 (实测/单测确认, P1)
                    if not verify_shx_crc(resp[:2], resp[2:4]):
                        raise ValueError('SH-X 响应帧头 CRC 校验失败')
                    resp_crc_tail = resp[4 + data_len:4 + data_len + 2]
                    if len(resp_crc_tail) < 2 or not verify_shx_crc(resp[4:4 + data_len], resp_crc_tail):
                        raise ValueError('SH-X 响应数据 CRC 校验失败')
                    temp_data = resp[4:4 + data_len]
                    if len(temp_data) < self.num_channels * 2:
                        raise ValueError(
                            '温度数据不足: 期望 %d 字节, 收到 %d'
                            % (self.num_channels * 2, len(temp_data))
                        )
                    return self._parse_temps(temp_data[:self.num_channels * 2])
                except (ValueError, RuntimeError) as exc:
                    _shx_log('read_temperatures 响应校验失败 attempt=%d frame=%s: %s'
                             % (_attempt + 1, resp.hex(), exc))
                    if _attempt == 0:
                        time.sleep(0.1)
                        continue  # 响应异常/垃圾: 重发一次
                    raise

    def _parse_temps(self, data: bytes) -> list:
        return parse_temperatures(data)
