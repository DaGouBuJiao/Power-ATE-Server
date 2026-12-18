# -*- coding: utf-8 -*-
"""鼎阳 SDS5000X 系列示波器驱动 (SCPI over TCP 优先, 回退 USBTMC)
VID=0xF4EC, PID=0x1008 (Siglent SDS5034X)

历史: 旧版用 TCP 5025 (LXI)。实测 WF?/CURV? 大波形传输把 SCPI 服务卡死后改用 USB-B (USBTMC)。
USB-B 满载大功率 EMI 会把设备从总线打掉 (SDS5034X not found), 现场改回网线连接。
故 connect() 改为 TCP 优先 (LXI 5025), 失败回退 USB。截图 SCDP (~4MB) 在 TCP 下可用。
公开 API (write/query/query_binary/测量方法) 两种传输保持一致。
"""
import os
import re
import struct
import threading
import time
import sys
import math
from src.instruments.comm_adapter.deadline import Deadline
from src.instruments.protocols import scpi

from src.instruments.comm_adapter.winusb_transport import (
    WinUsbTransport, WinUsbTimeoutError, WinUsbError)
if sys.platform != 'win32':
    from src.instruments.comm_adapter.libusb_transport import LibUsbTransport as WinUsbTransport
from src.instruments.comm_adapter.usbtmc_transport import (
    build_out_frame, build_in_request_frame, next_btag)


def _sds_debug(msg):
    """示波器驱动调试日志: 写入统一日志 (km003c_debug.log), 任何异常静默忽略。"""
    try:
        from src.utils.logger import log as _log
        _log('[示波器] ' + msg)
    except Exception:
        pass


class SiglentSDS:
    VID = 0xF4EC
    PID = 0x1008
    # 单次 REQUEST_DEV_DEP_MSG_IN 请求/单次 bulk read 上限。
    # 必须保守: libusb Windows backend 大块 bulk read (实测 1MB) 会堆损坏
    # (0xc0000374, 与 communicaton.md 修复11 同源)。大响应(截图~4MB)靠
    # _read_msg_in 内部按 TransferSize 循环补读 + query_binary 多消息循环拼接。
    _IN_CHUNK = 65536

    def __init__(self, ip='192.0.2.20', port=5025, timeout=2):
        # ip/port 为 TCP(LXI) 连接参数; 无 ip 时仅 USB 模式
        # IP 部署时固化在驱动默认值 (与其它仪器一致, 无用户可设置入口),
        # 由统一连接管理器 (ConnectionManager) 自动连接
        self.ip = ip
        self.port = port
        self.timeout = timeout  # 默认超时(秒), TCP/USB 语义一致
        self.dev = None  # WinUsbTransport 实例; USB 模式下创建
        self._tcp = None  # TCPTransport 实例; 非 None 表示 TCP 模式
        self.bTag = 1
        # 驱动级锁: 仅保证协议序列 (flush+send+read) 同设备原子。跨设备无竞争,
        # 无需全局 USB 锁 (历史: libusb 跨设备并发堆损坏 0xc0000374 -> 全局 RLock
        # -> 本方案 WinUSB 句柄级并发安全; 传输层另有句柄自锁)
        self._lock = threading.RLock()
        self._connected = False
        self._buf = b''  # 兼容保留: 上层异常处理中有 self._buf = b'' 的清缓存调用
        self._identity_model = ''
        self._identity_firmware = ''
        self._last_raw_error = None
        self._last_vertical_error = None

    def _remember_identity(self, response):
        """Cache only model/firmware from an already-completed IDN query."""
        parts = str(response).strip().split(',')
        self._identity_model = parts[1].strip().upper() if len(parts) >= 4 else ''
        self._identity_firmware = parts[3].strip() if len(parts) >= 4 else ''

    # ---- USB 连接管理 ----

    def _cleanup_usb(self):
        with self._lock:
            if self.dev is not None:
                try:
                    self.dev.dispose()
                except Exception:
                    pass
            self.dev = None
            self._connected = False
            self._buf = b''

    @staticmethod
    def _is_disconnect_error(e):
        msg = str(e)
        return ('No device' in msg or 'could not access' in msg or 'Entity not found' in msg
                or 'not found' in msg or 'CreateFile failed' in msg
                or 'handles not available' in msg)

    def connect(self, ip=None):
        """连接示波器。TCP(LXI 5025) 优先, 失败回退 USB(USBTMC)。

        TCP 是现场首选: USB 在满载大功率 EMI 下会被打掉线 (设备从总线消失)。
        无 ip 或 TCP 失败时回退 USB; 两者都失败返回错误信息。
        IP 已固化 (构造参数默认值), 不接受调用方覆盖——与其它仪器一致由
        ConnectionManager 自动连接, 无用户可设置入口。
        """
        with self._lock:
            # 已有可用 TCP 连接则复用 (SDS 5025 通常只允许单客户端, 重复连接会被拒)
            if self._tcp is not None and self._tcp.connected and self._connected:
                return True, 'TCP 已连接 (复用 %s:%d)' % (self.ip, self.port)
            # A failed old session must not retain the instrument's single-client
            # socket or remain selected after a successful USB fallback.
            previous_tcp, self._tcp = self._tcp, None
            self._connected = False
            if previous_tcp is not None:
                try:
                    previous_tcp.disconnect()
                except Exception:
                    pass
            # 持锁串行化整个 connect: 防双线程并发建两个 TCP 连接 (SDS 只允许单客户端),
            # 也保证 _tcp/_connected 的赋值与读取原子一致
            # ---- 尝试 TCP (网线 LXI) ----
            tcp = None
            if self.ip:
                try:
                    from src.instruments.comm_adapter.tcp_transport import TCPTransport
                    tcp = TCPTransport(self.ip, self.port, name='SiglentSDS', timeout=self.timeout)
                    ok, info = tcp.connect()
                    if ok:
                        idn = tcp.query('*IDN?', timeout=2, settle_delay=0.05)
                        if idn and 'Siglent' in idn and 'ERROR' not in idn:
                            if self.dev is not None:
                                self._cleanup_usb()  # 释放可能残留的 USB 句柄 (若有)
                            self._tcp = tcp
                            self._connected = True
                            self._remember_identity(idn)
                            return True, idn.strip()
                        _sds_debug('TCP *IDN? 校验失败, 断开: %r' % (idn,))
                    else:
                        _sds_debug('TCP 连接失败: %s' % info)
                except Exception as e:
                    _sds_debug('TCP connect 异常: %s' % e)
                finally:
                    # 失败路径释放未采纳的 TCP 连接 (socket 泄漏防护)
                    if tcp is not None and self._tcp is not tcp:
                        try:
                            tcp.disconnect()
                        except Exception:
                            pass
            # ---- 回退 USB (USBTMC) ----
            if self.dev is not None:
                self._cleanup_usb()
            try:
                self.dev = WinUsbTransport(self.VID, self.PID)
                ok, err = self.dev.connect()
                if not ok:
                    _sds_debug('USB connect 失败: %s' % err)
                    self._cleanup_usb()  # 失败路径释放未初始化的 USB 句柄
                    return False, "SDS5034X not found (TCP %s:%d 或 USB VID=0x%04X PID=0x%04X 均不可达, 检查网线/IP与USB线)" % (self.ip, self.port, self.VID, self.PID)
                self.bTag = 1
                self._connected = True
                # 深度排空残留 (上次会话中断的二进制传输可能在管道里剩数MB)
                self._deep_flush()
                self.write('*CLS')
                time.sleep(0.1)
                idn = self.query('*IDN?')
                if idn and idn not in ('TIMEOUT', '') and 'ERROR' not in str(idn).upper():
                    self._remember_identity(idn)
                    return True, idn.strip()
                last_err = 'SCPI 无应答 (*IDN? 返回 %r)' % (idn,)
                self._cleanup_usb()
            except Exception as e:
                last_err = str(e)
                _sds_debug('USB connect 异常: %s' % last_err)
                self._cleanup_usb()
            return False, last_err

    def disconnect(self):
        with self._lock:
            tcp, self._tcp = self._tcp, None
            self._connected = False
            self._buf = b''
            success = True
            try:
                if tcp is not None:
                    tcp.disconnect()
            except Exception:
                success = False
            finally:
                self._cleanup_usb()
            return success

    @property
    def connected(self):
        with self._lock:
            return self._connected

    # ---- USBTMC 帧收发 ----

    def _flush(self):
        if self.dev is None:
            return
        for _ in range(3):
            try:
                self.dev.read(512, timeout=80)
            except Exception:
                break

    def _deep_flush(self):
        """深度排空残留数据 (上次二进制传输中断后可能残留数MB)。调用方需持锁。

        修复93: 原 256 次×100ms 最坏阻塞 25.6s (脏帧头/补读/超时路径全部串行
        放大, 健康检查/测量/UI 全等锁) — 用 deadline 限制总耗时 2s。
        """
        if self.dev is None:
            return
        import time as _t
        deadline = _t.time() + 2.0
        while _t.time() < deadline:  # 修复93: 总量 2s 预算, 防最长 25.6s 持锁阻塞
            try:
                d = self.dev.read(65536, timeout=100)
                if not len(d):
                    break
            except Exception:
                break

    def _clear_stall(self):
        if self.dev is None:
            return
        try:
            self.dev.reset_pipe()
        except Exception:
            pass

    def _send_usbtmc(self, msg, deadline=None):
        """DEV_DEP_MSG_OUT: 发送 SCPI 命令。调用方需持锁。
        写超时加大到 3s: 固件忙时(SCDP收尾/重建波形)会对 OUT 端点 NAK,
        默认 1s 写超时容易误报 ERROR 触发健康检查降级。"""
        p = build_out_frame(self.bTag, msg)
        try:
            if deadline is None:
                self.dev.write(p)
            else:
                self.dev.write(p, timeout=deadline.milliseconds())
            self.bTag = next_btag(self.bTag)
            time.sleep(min(0.02, deadline.remaining) if deadline is not None else 0.02)
            return True
        except Exception as e:
            if self._is_disconnect_error(e):
                self._connected = False
            self._clear_stall()
            return False

    def _read_msg_in(self, timeout_ms, chunk=None):
        """发一次 REQUEST_DEV_DEP_MSG_IN 并读完整响应消息。调用方需持锁。
        一条 DEV_DEP_MSG_IN 消息可能需多次 bulk read 才能读完 (TransferSize 可达数MB),
        按头部 TransferSize 循环补读。校验 MsgID=2, 残留脏数据直接丢弃。
        返回 (payload_bytes, eom) 或 (None, True) 表示失败/超时。
        """
        deadline = Deadline(max(float(timeout_ms), 0) / 1000)
        chunk = chunk or self._IN_CHUNK
        expected_tag = self.bTag
        h2 = build_in_request_frame(expected_tag, chunk)
        try:
            self.dev.write(h2, timeout=deadline.milliseconds())
            self.bTag = next_btag(self.bTag)
        except Exception as e:
            if self._is_disconnect_error(e):
                self._connected = False
            self._clear_stall()
            return None, True
        try:
            data = self.dev.read(12 + chunk, timeout=deadline.milliseconds())
        except (WinUsbTimeoutError, TimeoutError):
            return None, True
        except WinUsbError as e:
            if self._is_disconnect_error(e):
                self._connected = False
            self._clear_stall()
            return None, True
        if (len(data) < 12 or data[0] != 2 or data[1] != expected_tag
                or data[2] != (~expected_tag & 0xFF)):
            # 非 DEV_DEP_MSG_IN 帧头: 残留脏数据, 深度清空后报失败
            self._deep_flush()
            return None, True
        sz = struct.unpack('<I', data[4:8])[0]
        eom = bool(data[8] & 0x01)
        payload = data[12:]
        # 大消息未读完: 按 TransferSize 循环补读 (每次 bulk read 不超过 chunk, 防堆损坏)
        while len(payload) < sz:
            try:
                more = self.dev.read(min(sz - len(payload) + 1024, chunk), timeout=deadline.milliseconds())
            except Exception:
                break
            if not more:
                break
            payload += more
        if len(payload) < sz:
            # 补读中断: 消息不完整。继续返回残缺 payload 会污染后续查询
            # (eom=False 时 query 误读下一条、query_binary 返回损坏截图),
            # 丢弃并深度清空残留, 向上返回失败标记 (None, True)。
            _sds_debug('_read_msg_in 补读不完整: got %d / need %d' % (len(payload), sz))
            self._deep_flush()
            return None, True
        return payload[:sz], eom

    # ---- 公开 SCPI 接口 (与 TCP 版兼容) ----

    def write(self, cmd):
        """Compatible status markers, with one lock covering transport selection/I/O."""
        with self._lock:
            if self._tcp is not None:
                try:
                    if self._tcp.write(cmd):
                        return 'OK'
                except Exception as exc:
                    _sds_debug('TCP write failed (%s): %s' % (cmd, exc))
                self._connected = False
                return 'ERROR'
            if not self._connected or self.dev is None:
                return 'ERROR'
            try:
                self._flush()
                return 'OK' if self._send_usbtmc(cmd.encode('ascii')) else 'ERROR'
            except WinUsbTimeoutError:
                return 'TIMEOUT'
            except Exception as exc:
                _sds_debug('USB write failed (%s): %s' % (cmd, exc))
                return 'ERROR'

    def _write_checked(self, cmd):
        result = self.write(cmd)
        if result != 'OK':
            raise RuntimeError('Scope write failed: %s (%s)' % (cmd, result))
        return result

    def _resp_matches(self, cmd, resp):
        """校验查询响应是否与命令匹配 (SDS 响应回显命令名)。
        TCP 流无消息边界, 粘包/截图残留会让 query 读到上一个查询的响应,
        校验不匹配则丢弃重试, 避免响应永久错位污染整个会话。"""
        if not resp:
            return False
        if cmd.startswith('*'):
            return 'Siglent' in resp
        key = cmd.rstrip('?').strip().upper()
        resp_u = resp.upper()
        # 命令如 'C1:TRA?'/'TRIG:STAT?'/'C4:PAVA? MAX' → 前缀 'C1:TRA'/'TRIG:STAT'/'C4:PAVA'
        return resp_u.startswith(key) or key in resp_u

    def query(self, cmd, timeout=None):
        with self._lock:
            return self._query_locked(cmd, timeout)

    def _query_locked(self, cmd, timeout=None):
        """发送命令并读回文本响应。timeout 单位秒 (与 TCP 版一致)。
        超时后深度清空管道: 迟到的响应否则会错位污染下一条查询。"""
        deadline = Deadline(self.timeout if timeout is None else timeout)
        # 锁内快照 _tcp, 防止与 connect/disconnect 并发时对象被置空 (AttributeError)
        with self._lock:
            tcp = self._tcp
        if tcp is not None:
            try:
                prev = None
                for _retry in range(3):
                    remaining = deadline.remaining
                    if remaining <= 0.05:
                        return 'TIMEOUT'
                    r = tcp.query(cmd, timeout=remaining - 0.05, settle_delay=0.05)
                    if r in ('', None):
                        self._connected = tcp.connected
                        return 'ERROR' if not self._connected else 'TIMEOUT'
                    r = r.strip()
                    # 匹配命令(回显型响应)或连续两次相同(值型响应如 TRIG:MODE?→AUTO)
                    if self._resp_matches(cmd.strip(), r) or r == prev:
                        return r
                    prev = r
                    # 残留错位数据: 清应用缓冲后重发
                    tcp._buf = b''
                    time.sleep(min(0.1, deadline.remaining))
                return r
            except Exception as e:
                # TCP 分支异常归一化: socket 异常 (如 WinError 10054) 不得裸抛,
                # 与 USB 分支一致返回 'ERROR', 记录日志并标记断连
                _sds_debug('TCP query 异常 (%s): %s' % (cmd, e))
                self._connected = False
                return 'ERROR'
        with self._lock:
            if not self._connected or self.dev is None:
                return 'ERROR'
            if deadline.expired:
                return 'TIMEOUT'
            self._flush()
            if deadline.expired:
                return 'TIMEOUT'
            if not self._send_usbtmc(cmd.encode('ascii'), deadline):
                return 'ERROR'
            time.sleep(min(0.03, deadline.remaining))
            out = b''
            for _ in range(8):  # 防止无 EOM 死循环
                payload, eom = self._read_msg_in(deadline.remaining * 1000, chunk=65536)
                if payload is None:
                    if not out:
                        self._deep_flush()  # 迟到响应防错位
                        return 'TIMEOUT'
                    return 'TIMEOUT'
                out += payload
                if eom:
                    return out.decode('ascii', errors='replace').strip() or 'ERROR'
            return 'ERROR'

    def query_binary(self, cmd, timeout=10, expected_size=None):
        with self._lock:
            return self._query_binary_locked(cmd, timeout, expected_size)

    def _query_binary_locked(self, cmd, timeout=10, expected_size=None):
        """发送命令并读回二进制响应 (截图 SCDP 等)。timeout 单位秒。"""
        deadline = Deadline(timeout)
        # 锁内快照 _tcp, 防止与 connect/disconnect 并发时对象被置空 (AttributeError)
        with self._lock:
            tcp = self._tcp
        if tcp is not None:
            try:
                # SCDP 响应无流结束标志: 收到数据后空闲 0.5s 即返回, 避免空等到 timeout
                return tcp.query_bytes(cmd, timeout=max(0, deadline.remaining - 0.3), settle_delay=min(0.3, deadline.remaining), idle_timeout=0.5)
            except Exception as e:
                # TCP 分支异常归一化: socket 异常不得裸抛, 与 USB 分支一致返回 b'',
                # 记录日志并标记断连
                _sds_debug('TCP query_binary 异常 (%s): %s' % (cmd, e))
                self._connected = False
                return b''
        with self._lock:
            if not self._connected or self.dev is None:
                return b''
            if deadline.expired:
                return b''
            self._deep_flush()  # 二进制传输前必须彻底清残留 (上次中断可能剩数MB)
            if not self._send_usbtmc(cmd.encode('ascii'), deadline):
                return b''
            time.sleep(min(0.3, deadline.remaining))
            data = b''
            while not deadline.expired:
                payload, eom = self._read_msg_in(deadline.remaining * 1000)
                if payload is None:
                    return b''
                data += payload
                if eom:
                    return data
            return b''

    def _ch(self, channel):
        if channel not in (1, 2, 3, 4):
            raise ValueError('通道号必须是 1~4')
        return 'C%d' % channel

    _CPL_SET_MAP = {'AC': 'A1M', 'DC': 'D1M', 'GND': 'GND'}
    _CPL_QUERY_MAP = {'A1M': 'AC', 'D1M': 'DC', 'D50': 'DC', 'GND': 'GND'}
    _VDIV_STEPS = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]

    # 屏幕垂直半幅 (共 8 div)。以屏幕边界(而非 ADC 满量程 ±5.12 div) 作判据:
    # 更早介入, 同时保证报告截图里波形完整可见。
    _SCREEN_HALF_DIV = 4.0
    _CLIP_MARGIN_RATIO = 0.02  # 边界余量 2%, 容忍量化与测量误差

    @staticmethod
    def _fmt_vdiv(vdiv):
        """档位人读格式化: 0.05 -> '50mV', 2.0 -> '2V'"""
        if vdiv is None:
            return '?'
        return '%gmV' % round(vdiv * 1000, 3) if vdiv < 1 else '%gV' % vdiv

    def get_vdiv_ofst(self, channel, timeout=2):
        """读实际档位/偏移；任何字段无效都返回 (None, None)。

        真正的 OFST=0 有效；缺失、错误响应和非有限值不能填零。
        原始失败原因保留在 _last_vertical_error，供业务错误边界读取。
        """
        ch = self._ch(channel)
        command = '%s:VDIV?' % ch
        try:
            values = []
            for field in ('VDIV', 'OFST'):
                command = '%s:%s?' % (ch, field)
                response = self.query(command, timeout=timeout)
                # Match this exact channel/field, rather than accepting a stale
                # reply from a different channel or numeric text inside ERROR.
                match = (re.fullmatch(r'%s:%s\s+(.+)' % (ch, field), response.strip(), re.IGNORECASE)
                         if isinstance(response, str) else None)
                raw = match.group(1).strip() if match else ''
                if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)'
                                    r'(?:[eE][+-]?[0-9]+)?\s*(?:[Mkmnuµμp]?V)?', raw):
                    raise ValueError('%s响应无效: %r' % (command, response))
                value = self._parse_meas_value(raw)
                if value is None or not math.isfinite(value) or (field == 'VDIV' and value <= 0):
                    raise ValueError('%s无有效有限值: %r' % (command, response))
                values.append(value)
            self._last_vertical_error = None
            return tuple(values)
        except Exception as error:
            self._last_vertical_error = '%s: %s' % (command, error)
            self._buf = b''
            return None, None

    def check_clipping(self, channel=1):
        """检测波形是否触及屏幕上下边界 (截止/削顶)。

        这对纹波测量是关键安全网: 波形一旦超出屏幕, PAVA? 读到的 Vpp 会被
        压成屏幕满幅而比真实值小, 会把大纹波样机误判为合格。

        SDS 偏移约定: 屏幕中心电压 = -OFST (见 get_waveform_stats 的电压换算)。

        返回 (clipped, detail):
            clipped: True=已截止 / False=未截止 / None=无法判定(读数失败)
        """
        vdiv, ofst = self.get_vdiv_ofst(channel)
        if not vdiv or vdiv <= 0:
            return None, getattr(self, '_last_vertical_error', None) or '无法读取 VDIV/OFST'
        # 修复122b: Vmax/Vmin 优先读屏幕显示值 SIMP:VAL (<0.1s/条), 替代 PAVA
        # 现算 (250Mpts 下 2.6s/条 ×2 = ~5s/次削顶复查 — 纹波慢的大头);
        # 显示值无有效值 (ITEM 未开/过渡期) 时回退 PAVA。
        vmax = self._simp_val('MAX')
        vmin = self._simp_val('MIN')
        if vmax is None or vmin is None:
            vmax = self.get_measurement(channel, 'vmax')
            vmin = self.get_measurement(channel, 'vmin')
        if vmax is None or vmin is None:
            return None, '无法读取 Vmax/Vmin'
        center = -ofst
        half = self._SCREEN_HALF_DIV * vdiv
        upper, lower = center + half, center - half
        # 用到边界的绝对余量判定 (不能对 upper/lower 乘系数:
        # 偏移不为 0 时乘法会把下边界阈值变得更宽松)
        margin = self._CLIP_MARGIN_RATIO * half
        clipped = (vmax >= upper - margin) or (vmin <= lower + margin)
        detail = ('Vmax=%.4fV Vmin=%.4fV 屏幕[%.4f, %.4f]V @%s/div'
                  % (vmax, vmin, lower, upper, self._fmt_vdiv(vdiv)))
        return clipped, detail

    def setup_channel(self, channel, scale=None, offset=None,
                      coupling=None, bandwidth=None, invert=None):
        ch = self._ch(channel)
        try:
            if scale is not None:
                self._write_checked('%s:VDIV %.6E V' % (ch, float(scale)))
                # VDIV改变会重置OFST, 等待scope内部稳定后再设OFST
                if offset is not None:
                    time.sleep(0.05)
            if offset is not None:
                self._write_checked('%s:OFST %.6E V' % (ch, float(offset)))
            if coupling is not None:
                coupling = coupling.upper()
                if coupling not in ('AC', 'DC', 'GND'):
                    return False, '无效耦合方式: %s' % coupling
                set_val = self._CPL_SET_MAP[coupling]
                self._write_checked('%s:CPL %s' % (ch, set_val))
                time.sleep(0.05)
                actual = self.get_coupling(channel)
                if actual and actual != coupling:
                    return False, '耦合设置失败: 设为 %s(%s) 但查询为 %s' % (coupling, set_val, actual)
                # actual 为空(读校验失败)不判失败: 满载大电流 EMI 下 USB 查询偶发超时,
                # 写命令本身已成功, 读不到是传输层问题而非设置问题 (后续测量仍会暴露真失败)
            if bandwidth is not None:
                if isinstance(bandwidth, str):
                    bwl = 'ON' if '20M' in bandwidth.upper() else 'OFF'
                else:
                    bwl = 'ON' if bandwidth else 'OFF'
                self._write_checked('%s:BWL %s' % (ch, bwl))
            if invert is not None:
                self._write_checked('%s:INVT %s' % (ch, 'ON' if invert else 'OFF'))
            return True, 'OK'
        except Exception as e:
            return False, str(e)

    def get_coupling(self, channel=1, timeout=None):
        ch = self._ch(channel)
        try:
            resp = self.query('%s:CPL?' % ch, timeout=timeout)
            if resp and not resp.startswith('ERROR') and 'TIMEOUT' not in resp:
                val = resp.split(':')[-1].split()[-1].upper() if ':' in resp else resp.upper()
                return self._CPL_QUERY_MAP.get(val, None)
        except Exception:
            self._buf = b''  # 超时/异常后清空缓冲, 避免残留数据污染后续查询
        return None

    def auto_scale(self, channel=1, min_vdiv=0.001, max_vdiv=10.0, target_ratio=0.6,
                   max_iter=6):
        """垂直档位自适应。返回 (ok, info, vdiv, vpp)。

        分两阶段, 关键在阶段 1:
          阶段1 (逃离截止): 若当前波形已触及屏幕边界, PAVA? 读到的 Vpp 会被
            压成屏幕满幅(比真实值小)。直接用它算档位会算出同样偏小的档位 ——
            旧实现就是这个自我固化的错误: 一旦截止就永远逃不出, 却返回 OK。
            故必须先逐档放大至不再截止, 此时 Vpp 才可信。
          阶段2 (按比例精调): 用可信 Vpp 选使波形占屏 target_ratio 的档位, 并复查
            结果确实不再截止。

        已到 max_vdiv 仍截止时返回 ok=False 并说明原因 —— 这是真实失败,
        不能当成成功, 否则上层会拿到偏小的纹波值。
        """
        try:
            valid_steps = [v for v in self._VDIV_STEPS if min_vdiv <= v <= max_vdiv]
            if not valid_steps:
                return False, '档位范围无效', None, None

            # ---- 阶段1: 逐档放大直到不再截止 ----
            clip_esc = 0
            for _ in range(max_iter):
                clipped, detail = self.check_clipping(channel)
                if clipped is None:
                    break  # 无法判定(读数失败), 降级为只做阶段2
                if not clipped:
                    break
                cur_vdiv, _ofst = self.get_vdiv_ofst(channel)
                if not cur_vdiv:
                    break
                bigger = [v for v in valid_steps if v > cur_vdiv * 1.001]
                if not bigger:
                    return (False,
                            '波形截止且已到最大档位 %s/div, 无法展开 (%s)'
                            % (self._fmt_vdiv(cur_vdiv), detail),
                            cur_vdiv, None)
                self._write_checked('C%d:VDIV %.6E V' % (channel, bigger[0]))
                time.sleep(0.12)  # 档位变更后等重新采集, 否则测量仍是旧波形
                clip_esc += 1

            # ---- 阶段2: 用可信 Vpp 按目标占屏比选档 ----
            vpp = self.get_measurement(channel, 'vpp')
            if vpp is None or vpp <= 0:
                return False, '无法读取 Vpp', None, None
            ideal_vdiv = vpp / (8.0 * target_ratio)
            chosen = None
            for v in valid_steps:
                if v >= ideal_vdiv:
                    chosen = v
                    break
            if chosen is None:
                chosen = valid_steps[-1]
            self._write_checked('C%d:VDIV %.6E V' % (channel, chosen))
            time.sleep(0.12)

            # ---- 复查: 精调后不得再截止 (比如 Vpp 恰好卡在档位边界) ----
            for _ in range(max_iter):
                clipped, detail = self.check_clipping(channel)
                if clipped is None or not clipped:
                    break
                bigger = [v for v in valid_steps if v > chosen * 1.001]
                if not bigger:
                    return (False,
                            '精调后仍截止且已到最大档位 %s/div (%s)'
                            % (self._fmt_vdiv(chosen), detail),
                            chosen, vpp)
                chosen = bigger[0]
                self._write_checked('C%d:VDIV %.6E V' % (channel, chosen))
                time.sleep(0.12)
                clip_esc += 1
                vpp2 = self.get_measurement(channel, 'vpp')
                if vpp2 is not None and vpp2 > 0:
                    vpp = vpp2

            info = 'OK' if not clip_esc else 'OK (逃离截止 %d 档)' % clip_esc
            return True, info, chosen, vpp
        except Exception as e:
            return False, str(e), None, None

    _PAVA_PARAMS = {
        'vpp': 'PKPK', 'vrms': 'CRMS', 'vavg': 'MEAN',
        'vmax': 'MAX', 'vmin': 'MIN', 'freq': 'FREQ',
        'period': 'PERIOD', 'rise': 'RISE', 'fall': 'FALL',
        'duty': 'DUTY', 'vtop': 'VTOP', 'vbase': 'VBASe',
    }

    # 单位前缀 -> 基本单位换算系数 (V/S/Hz 制; '%' 无量纲不动)
    _UNIT_PREFIXES = (
        ('M', 1e6), ('k', 1e3), ('m', 1e-3), ('u', 1e-6),
        ('µ', 1e-6), ('μ', 1e-6), ('n', 1e-9), ('p', 1e-12),
    )

    @classmethod
    def _parse_meas_value(cls, raw):
        return scpi.parse_measurement(raw)

    def get_measurement(self, channel, param, timeout=None):
        ch = self._ch(channel)
        param_upper = self._PAVA_PARAMS.get(param.lower(), param.upper())
        try:
            # 修复114: PAVA 在 250Mpts 存储深度下统计计算需 2-4s, 默认 timeout=2s
            # 必触发 query 外层 3 重试 → 单次查询实测 5.7-6.1s (慢测试放大源)。
            # 显式 5s 让单次响应成功 (实测 ~2.6s), 全链 PAVA 查询提速 ~2.3 倍。
            resp = self.query('%s:PAVA? %s' % (ch, param_upper),
                              timeout=timeout if timeout is not None else 5.0)
            import logging
            logging.getLogger('scope_meas').debug('PAVA? %s %s => %s' % (ch, param_upper, repr(resp)))
            if ',' not in resp or '****' in resp or '***' in resp:
                return None
            val_str = resp.split(',', 1)[1]
            return self._parse_meas_value(val_str)
        except Exception:
            self._buf = b''  # 超时/异常后清空缓冲, 避免残留数据污染后续查询
            return None

    def get_measurements(self, channel=None):
        """批量读取所有测量值 (一次PAVA? ALL查询), 比逐个查询快5-8倍"""
        if channel is None:
            channel = 1
        ch = self._ch(channel)
        try:
            resp = None  # PAVA? ALL disabled (firmware bug)
            if not resp or resp == 'ERROR' or '****' in resp:
                # 回退到逐个查询
                return self._get_measurements_fallback(channel)
            return self._parse_pava_all(resp)
        except Exception:
            self._buf = b''
            return self._get_measurements_fallback(channel)

    def _parse_pava_all(self, resp):
        """解析 PAVA? ALL 返回的多参数数据
        格式: C1:PAVA PKPK,5.120V,CRMS,12.34mV,MAX,5.800V,...
        """
        result = {}
        _rev = {v: k for k, v in self._PAVA_PARAMS.items()}
        # 去掉前缀 "C1:PAVA " 或类似
        parts = resp.split(',')
        i = 0
        while i < len(parts) - 1:
            key = parts[i].strip().upper()
            if key in _rev:
                val = self._parse_meas_value(parts[i + 1].strip())
                if val is not None:
                    result[_rev[key]] = val
                i += 2
            else:
                i += 1
        return result if result else None

    def _simp_val(self, param):
        """读屏幕显示测量值 (MEAS:SIMP:VAL? <param>)。固件在采集期间持续计算并
        即时显示, 实测单条 <0.1s — 替代 PAVA 现算 (250Mpts 深度下 2-4s/条)。

        修复122b: 抽取为共用 helper, 供 check_clipping / 纹波采集 / _prog_scale
        直接读 Vpp/Vrms/Freq/Vmax/Vmin 显示值。
        修复122e: 改用底层单次查询 — `query` 的 2-3 次确认重发 (<0.1s, 但显示值
        在累计中每次返回值都不同, 永不满足 "连续两次相同" → 每参数强制发满 3 次
        TCP, 用户反馈"为什么要触发3次"即此); SIMP:VAL? 是纯值且本身快速, 单次
        读取足够 (调用方均有重试/轮询兜底)。

        返回 float 或 None。"""
        try:
            with self._lock:
                tcp = self._tcp
            if tcp is None:
                return None
            _resp = tcp.query('MEAS:SIMP:VAL? %s' % param, timeout=5, settle_delay=0.05)
            if (_resp and '***' not in _resp and _resp.strip()
                    and _resp.strip() not in ('0', '0.0', 'NAN', 'nan')):
                return self._parse_meas_value(_resp.strip())
        except Exception:
            pass
        return None

    def _get_measurements_fallback(self, channel):
        """读取自动测量值 vpp/vmax/vmin。

        修复116: 优先 MEAS:SIMP:VAL? (读屏幕已显示测量值 — 固件在采集期间持续
        计算并即时显示, 用户按触发后三值瞬间可见; 实测单条 <0.1s), 动态测试已
        配置 MEAS:SIMP:ITEM PKPK/MAX/MIN 时不必再走 PAVA 现算 (250Mpts 下每条
        2-4s ×3 = 10s/次采集, 用户反馈"按一下触发三值立即显示, 为何程序等这么久"
        即此)。测量项未开启 (纹波循环 MEAS OFF) 时 SIMP:VAL 无有效值, 自动回退
        PAVA 逐个查询。
        """
        result = {}
        _simp_map = {'vpp': 'PKPK', 'vmax': 'MAX', 'vmin': 'MIN'}
        for _name, _param in _simp_map.items():
            _val = self._simp_val(_param)
            if _val is not None:
                result[_name] = _val
        if not result:
            # 屏幕测量项未开启/无有效值 → 回退 PAVA 逐个现算 (未配置 ITEM 的场景)
            for name in ('vpp', 'vmax', 'vmin'):
                val = self.get_measurement(channel, name)
                if val is not None:
                    result[name] = val
        return result if result else None

    def get_measurements_from_curve(self, channel=1):
        """波形曲线法测量 — 已禁用, 永远返回 None (调用方自动回退到 PAVA)。

        禁用原因: 本机存储深度 250Mpts, WF?/CURV? 波形传输会推送数百 MB 数据,
        实测直接卡死示波器 SCPI 服务 (TCP 时代 WinError 10054, 需重启示波器)。
        USBTMC 下同样风险, 且 PAVA 已满足动态响应/纹波测量需求。
        """
        return None

    def clear_measurements(self):
        if not self._connected:
            return False, '示波器未连接'
        try:
            self._write_checked('MEAS OFF')
            time.sleep(0.1)
            return True, 'MEAS OFF (已关闭所有测量项)'
        except Exception as e:
            return False, str(e)

    def add_measurement(self, channel, param):
        if not self._connected:
            return False, '示波器未连接'
        ch = self._ch(channel)
        param_upper = self._PAVA_PARAMS.get(param.lower(), param.upper())
        try:
            self._write_checked('%s:PAVA %s' % (ch, param_upper))
            time.sleep(0.05)
            return True, '%s %s' % (ch, param_upper)
        except Exception as e:
            return False, str(e)

    def clear_cursors(self):
        if not self._connected:
            return False, '示波器未连接'
        try:
            self._write_checked('CURS OFF')
            time.sleep(0.1)
            return True, 'CURS OFF (已关闭所有光标)'
        except Exception as e:
            return False, str(e)

    def _read_screenshot_bmp(self):
        raw = self.query_binary('SCDP', timeout=10)
        if not raw or len(raw) < 54:
            return None
        start = raw.find(b'BM')
        if start < 0 or len(raw) - start < 54:
            return None
        bmp = raw[start:]
        file_len = int.from_bytes(bmp[2:6], 'little')
        return bmp[:file_len] if 1000 < file_len < 10000000 else bmp

    def get_screenshot(self, save_path=None, fmt='bmp'):
        try:
            # 让示波器收起右侧菜单。图片始终保留原始尺寸和底部状态栏。
            try:
                self.write('DISP:HID')
                time.sleep(0.3)
                self.write('DISP:HID')
                time.sleep(0.4)
            except Exception as e:
                _sds_debug('DISP:HID 发送异常: %s' % e)
            bmp_data = self._read_screenshot_bmp()
            if bmp_data is None:
                return None

            if save_path:
                if fmt.lower() == 'png':
                    try:
                        from PIL import Image
                        import io
                        img = Image.open(io.BytesIO(bmp_data))
                        img.load()
                        if self._has_right_menu_panel(img):
                            # 部分菜单由仪器的隐藏定时器收起。3S 是最短档。
                            self.write('DISP:MENU:HIDE 3S')
                            time.sleep(3.2)
                            retry = self._read_screenshot_bmp()
                            if retry is None:
                                _sds_debug('示波器侧栏未收起，重截未取得图像')
                                return None
                            frame = Image.open(io.BytesIO(retry))
                            frame.load()
                            if frame.size != img.size or self._has_right_menu_panel(frame):
                                _sds_debug('重截仍有示波器侧栏，或图像尺寸发生变化')
                                return None
                            img = frame
                        if not save_path.lower().endswith('.png'):
                            save_path = os.path.splitext(save_path)[0] + '.png'
                        tmp = save_path + '.tmp'
                        img.save(tmp, 'PNG')
                        os.replace(tmp, save_path)
                        return save_path
                    except ImportError:
                        if save_path.lower().endswith('.png'):
                            save_path = save_path[:-4] + '.bmp'
                tmp = save_path + '.tmp'
                with open(tmp, 'wb') as f:
                    f.write(bmp_data)
                os.replace(tmp, save_path)
                return save_path
            return bmp_data
        except Exception:
            return None

    def _has_right_menu_panel(self, img):
        """检测右侧菜单面板，用于判断是否需要重截。
        面板为右对齐、宽约90~160px 的深灰(~30,30,30)竖条; 波形区为黑底+细网格线。
        从右缘向左扫描灰色占比, 容忍小间隙(面板边框/按钮), 遇到连续>12列非灰即认为到面板左缘。"""
        w, h = img.size
        px = img.convert('RGB').load()
        ys = list(range(int(h * 0.12), int(h * 0.88), 8))  # 避开顶部菜单栏与底部状态栏
        if not ys:
            return False
        def gray_frac(x):
            c = 0
            for y in ys:
                r, g, b = px[x, y]
                if 15 <= r <= 75 and abs(r - g) < 14 and abs(g - b) < 14:
                    c += 1
            return c / len(ys)
        gap = 0
        panel_left = None
        gray_cols = 0
        x = w - 1
        while x >= int(w * 0.6):
            if gray_frac(x) >= 0.55:
                gray_cols += 1
                panel_left = x
                gap = 0
            else:
                gap += 1
                if gap > 12:
                    break
            x -= 1
        return panel_left is not None and gray_cols >= 70 and w - panel_left >= 90

    def set_timebase(self, tdiv):
        return self.write('TDIV %.6E S' % float(tdiv)) == 'OK'

    def configure_transition_capture(self, trigger_channel, measured_channel):
        """Expose the trigger trace and measure the full, centered acquisition."""
        try:
            channels = (self._ch(trigger_channel), self._ch(measured_channel))
            for channel in ('C1', 'C2', 'C3', 'C4'):
                self._write_checked('%s:TRA %s' % (channel, 'ON' if channel in channels else 'OFF'))
            self._write_checked('TIM:WIND OFF')
            self._write_checked('TIM:DEL 0')
            self._write_checked('MEAS:GATE OFF')
            return True, 'OK'
        except Exception as error:
            return False, str(error)

    def get_acquisition_mode(self):
        response = self.query('ACQ:MODE?', timeout=1)
        mode = (response or '').strip().upper().removeprefix('ACQ:MODE').strip()
        return mode if mode in ('YT', 'XY', 'ROLL') else None

    def set_acquisition_mode(self, mode):
        if mode not in ('YT', 'XY', 'ROLL'):
            return False
        self._write_checked('ACQ:MODE %s' % mode)
        return self.get_acquisition_mode() == mode

    def get_memory_management(self):
        response = self.query('ACQ:MMAN?', timeout=2)
        mode = (response or '').strip().upper().removeprefix('ACQ:MMAN').strip()
        return {'AUTO': 'AUTO', 'FSR': 'FSR', 'FSRATE': 'FSR',
                'FMD': 'FMD', 'FMDEPTH': 'FMD'}.get(mode)

    def set_memory_management(self, mode):
        if mode not in ('AUTO', 'FSR', 'FMD'):
            return False
        self._write_checked('ACQ:MMAN %s' % mode)
        return self.get_memory_management() == mode

    def get_sample_rate(self):
        response = self.query('ACQ:SRAT?', timeout=2)
        return self._parse_meas_value(response.split()[-1]) if response else None

    def set_sample_rate(self, rate):
        self._write_checked('ACQ:SRAT %.6E' % rate)
        actual = self.get_sample_rate()
        if actual is None or abs(actual - rate) > rate * .01:
            raise RuntimeError('ACQ:SRAT设为 %g Sa/s，读回 %s' % (rate, actual))
        return True

    def get_acquisition_points(self):
        return self._wf_acq_points()

    def arm_single_capture(self):
        if not self.set_trigger_mode('SINGLE') or self.get_trigger_mode() != 'SINGLE':
            return False
        return self.run_acquisition()

    def run_acquisition(self):
        return self.write('TRIG:RUN') == 'OK'

    _ACQUISITION_TYPE = re.compile(r'(?:NORM(?:AL)?|PEAK|AVER(?:AGE)?(?:,\s*\d+)?|ERES(?:,\s*\d+(?:\.\d+)?)?)')

    def get_acquisition_type(self):
        response = self.query('ACQ:TYPE?', timeout=1)
        if not response:
            return None
        mode = response.strip().upper().removeprefix('ACQ:TYPE').strip()
        if not self._ACQUISITION_TYPE.fullmatch(mode):
            return None
        kind, separator, argument = mode.partition(',')
        return {'NORM': 'NORMAL', 'AVER': 'AVERAGE'}.get(kind, kind) + separator + argument.strip()

    def set_acquisition_type(self, mode):
        if not self._ACQUISITION_TYPE.fullmatch(mode):
            return False
        self._write_checked('ACQ:TYPE %s' % mode)
        time.sleep(0.15)
        actual = self.get_acquisition_type()
        if actual != mode:
            raise RuntimeError('ACQ:TYPE设为 %s，读回 %s' % (mode, actual or '无读数'))
        return True

    def get_timebase(self):
        # 修复166续56 #34: 裸 float()+手工剥 'S' 在带 m/u 前缀的响应 ('2.00mS'
        # → '2.00m') 下 ValueError 静默 None; 复用 _parse_meas_value 统一剥单位
        try:
            resp = self.query('TDIV?')
            if resp and resp not in ('TIMEOUT', 'ERROR'):
                return self._parse_meas_value(resp.split()[-1])
        except Exception:
            return None
        return None

    def set_attenuation(self, channel, attn):
        """设置通道探头衰减比 (Cx:ATTN)。attn = 实物探头倍率, 如 1 表示 1x 探头。

        衰减比必须与实物探头一致: 示波器按此系数把 ADC 采样值折算成真实电压。
        若实物是 1x 探头而示波器残留 10x, 读数会偏大 10 倍 —— 而且 VDIV? 及
        所有基于它的档位/削顶计算都会连带出错, 把合格纹波误判为超标。
        返回 (ok, info)。
        """
        ch = self._ch(channel)
        try:
            val = '%g' % float(attn)  # 整数倍率去掉小数点 (C3:ATTN 1 而非 1.0)
            self._write_checked('%s:ATTN %s' % (ch, val))
            time.sleep(0.05)
            return True, 'CH%s ATTN=%s' % (channel, val)
        except Exception as e:
            self._buf = b''
            return False, str(e)

    def get_attenuation(self, channel, timeout=2):
        """读通道当前探头衰减比 (Cx:ATTN?)。失败返回 None。

        衰减比是实物探头的物理属性, 测试代码应以读取值为准而不是覆盖:
        示波器按此系数把 ADC 采样值折算成显示端电压, VDIV?/PAVA? 均按它折算。
        """
        ch = self._ch(channel)
        try:
            resp = self.query('%s:ATTN?' % ch, timeout=timeout)
            if resp and resp not in ('TIMEOUT', 'ERROR'):
                # 修复166续56 #34: 末 token 过 _parse_meas_value — 兼容带/不带
                # 回显两形态 ('C3:ATTN 10' / '10'), 且不再要求响应必含 'ATTN'
                # (无回显固件形态下旧实现恒返回 None)
                return self._parse_meas_value(resp.split()[-1])
        except Exception:
            self._buf = b''
        return None

    def set_persistence(self, on):
        """开/关波形余辉 (persistence)。关余辉可消除截图上多次扫描的残影。

        SDS5000X 在 SCPI 与传统命令集下用词不同, 两种写法都发一遍,
        不支持的那条被静默忽略。返回实际下发的命令数。
        """
        val = 'ON' if on else 'OFF'
        sent = 0
        for cmd in ('DISP:PERS %s' % val, 'PERSIST %s' % val):
            try:
                if self.write(cmd) == 'OK':
                    time.sleep(0.05)
                    sent += 1
            except Exception:
                self._buf = b''
        return sent

    def get_persistence(self, timeout=2):
        """回读余辉状态: True=开启(含时限余辉), False=关闭; 读失败返回 None。"""
        try:
            resp = self.query('DISP:PERS?', timeout=timeout)
            if resp:
                val = resp.replace('DISP:PERS', '').replace(':', '').strip().upper()
                if val == 'OFF':
                    return False
                if val:
                    return True  # INF/100MS/.../30S 均视为开启
        except Exception:
            self._buf = b''
        return None

    def get_bandwidth(self, channel=1, timeout=2):
        """回读通道带宽限制: '20M' / 'FULL'; 读失败返回 None。"""
        ch = self._ch(channel)
        try:
            resp = self.query('%s:BWL?' % ch, timeout=timeout)
            if resp:
                val = resp.replace('%s:BWL' % ch, '').replace(':', '').strip().upper()
                if '20M' in val:
                    return '20M'
                if val in ('FULL', 'OFF', 'ON'):
                    return 'FULL' if val != 'ON' else None  # ON 非本机语义, 视读失败
        except Exception:
            self._buf = b''
        return None

    def get_measure_source(self, timeout=2):
        """回读基本测量源 (MEAS:SIMP:SOUR?): 'C1'~'C4'; 读失败返回 None。"""
        try:
            resp = self.query('MEAS:SIMP:SOUR?', timeout=timeout)
            if resp:
                val = resp.replace('MEAS:SIMP:SOUR', '').replace(':', '').strip().upper()
                if val.startswith('C') and val[1:].isdigit():
                    return val
        except Exception:
            self._buf = b''
        return None

    def set_trigger_mode(self, mode):
        mode = mode.upper()
        if mode not in ('AUTO', 'NORM', 'SINGLE', 'STOP'):
            raise ValueError('无效触发模式: %s' % mode)
        # 手册 :TRIGger:MODE {SINGle|NORMal|AUTO|FTRIG}; STOP 是独立命令 TRIG:STOP
        if mode == 'STOP':
            return self.write('TRIG:STOP') == 'OK'
        return self.write('TRIG:MODE %s' % ('SING' if mode == 'SINGLE' else mode)) == 'OK'

    def get_trigger_mode(self):
        try:
            resp = self.query('TRIG:MODE?')
            # 手册响应无回显前缀, 形如 'SINGle'/'AUTO'/'NORMal'/'FTRIG'
            resp = resp.replace('TRIG:MODE', '').strip()
            return {'SING': 'SINGLE', 'NORM': 'NORM', 'NORMAL': 'NORM'}.get(resp.upper(), resp.upper())
        except Exception:
            return None

    def force_trigger(self):
        # 手册无单独强制触发命令 (TRIG:MODE FTRIG 为强制触发模式), 保留兼容旧固件
        return self.write('FRTR') == 'OK'

    def setup_trigger(self, channel, edge='rise', level=None):
        ch = self._ch(channel)
        slope = 'RIS' if str(edge).lower() in ('rise', 'rising', 'pos', 'sr') else 'FALL'
        try:
            # 手册 :TRIGger:TYPE EDGE + :TRIGger:EDGE:{SOURce|SLOPe|LEVel}
            # (旧 TRSE/TRLV 命令不在 SDS5000X 手册, 固件静默忽略导致触发设置不生效)
            self._write_checked('TRIG:TYPE EDGE')
            time.sleep(0.05)
            self._write_checked('TRIG:EDGE:SOUR %s' % ch)
            time.sleep(0.05)
            self._write_checked('TRIG:EDGE:SLOP %s' % slope)
            time.sleep(0.05)
            if level is not None:
                self._write_checked('TRIG:EDGE:LEV %.6E' % float(level))
                time.sleep(0.1)
            return True, 'TRIG %s %s%s' % (ch, slope, ' LVL=%.3fV' % level if level is not None else '')
        except Exception as e:
            return False, str(e)

    def get_trigger_setup(self, timeout=2):
        """回读触发设置 (source/edge/level), 供设置回读确认机制使用。

        返回 {'source': ch-int, 'edge': 'rise'/'fall', 'level': float}; 任一项
        读失败置 None; 整体失败返回 None。
        """
        try:
            src = self.query('TRIG:EDGE:SOUR?', timeout=timeout)
            slp = self.query('TRIG:EDGE:SLOP?', timeout=timeout)
            lev = self.query('TRIG:EDGE:LEV?', timeout=timeout)
            ch = None
            if src:
                _s = src.replace('TRIG:EDGE:SOUR', '').replace(':', '').strip().upper()
                if _s.startswith('C') and _s[1:].isdigit():
                    ch = int(_s[1:])
            edge = None
            if slp:
                _e = slp.replace('TRIG:EDGE:SLOP', '').replace(':', '').strip().upper()
                # 实机响应为 'FALLing'/'RISing' (手册写 FALL/RIS, 固件返回全词)
                edge = 'rise' if _e in ('RIS', 'RISE', 'RISING', 'POS', 'SR') \
                    else ('fall' if _e in ('FALL', 'FALLING', 'NEG') else None)
            level = None
            if lev:
                try:
                    level = float(lev.replace('TRIG:EDGE:LEV', '').replace('V', '').strip())
                except (TypeError, ValueError):
                    level = None
            return {'source': ch, 'edge': edge, 'level': level}
        except Exception:
            self._buf = b''
            return None

    def get_trigger_state(self, timeout=2):
        try:
            resp = self.query('TRIG:STAT?', timeout=timeout)
            if not resp or resp in ('ERROR', 'TIMEOUT'):
                return None
            return resp.replace('TRIG:STAT', '').replace(':', '').strip().upper()
        except Exception:
            return None

    def get_trigger_status(self):
        """True=triggered, False=armed/running, None=unavailable response."""
        state = self.get_trigger_state()
        if state in ('STOP', 'TRIG', 'TRIGGERED', "TRIG'D"):
            return True
        if state in ('READY', 'RUN', 'RUNNING', 'AUTO', 'ARM', 'ARMED', 'WAIT'):
            return False
        return None

    def wait_triggered(self, timeout=10.0, poll=0.1):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                resp = self.query('TRIG:STAT?', timeout=1)
                if resp:
                    # 只认状态词: 响应形如 'TRIG:STAT Stop/Trig/Ready/Auto',
                    # 不能检查 'TRIG' in resp —— 前缀 TRIG:STAT 会让 AUTO/Ready 也误判为已触发
                    _st = resp.replace('TRIG:STAT', '').replace(':', '').strip().upper()
                    if _st in ('STOP', 'TRIG', 'TRIGGERED'):
                        return True
            except Exception:
                pass
            # Also check INR as fallback
            if self.get_trigger_status():
                return True
            time.sleep(poll)
        return False

    def autoset(self, timeout=8.0):
        try:
            self._write_checked('AUTO_SET')
            time.sleep(timeout)
            return True, 'AUTO_SET done'
        except Exception as e:
            return False, str(e)

    def get_waveform(self, channel=1, max_points=100000):
        meas = self.get_measurements(channel)
        if meas is None:
            return None
        return {
            'time': [],
            'voltage': [],
            'sample_rate': None,
            'points': 0,
            'measurements': meas,
        }

    def detect_active_channel(self, min_dc=2.0, max_vpp_ratio=0.5, ch_timeout=2.0, detect_vdiv=10.0):
        """自动检测纹波测试通道。
        判据: DC耦合下 Vavg > min_dc(V) 且 Vpp/Vavg < max_vpp_ratio (稳定直流带小纹波)。
        返回 (channel, vavg, vpp) 或 (None, None, None)。
        超时保护: 每通道查询短超时 ch_timeout(2s), 整体最多 8s, 避免 SCPI 卡死。
        注意: 检测时临时切换 DC 耦合 + 大档位(detect_vdiv, 默认10V/div) + 偏移0,
              避免通道原有小档位(如20mV/div)在DC耦合下被直流电压超屏削波导致 Vavg 读数错误。
              检测后不恢复原状, 由调用方 scope_setup_channel 重配最终通道。
        """
        if not self._connected:
            return None, None, None
        # 检测需连续采集保证测量有效: 临时切 AUTO 触发。
        # SINGLE 模式下未触发时波形冻结, PAVA? 查询会超时返回无效值, 导致检测全部失败。
        # 检测后由调用方(scope_setup_channel/两阶段调节)恢复所需触发模式。
        try:
            self.write('TRMD AUTO')
            time.sleep(0.3)
        except Exception:
            self._buf = b''
        t_start = time.time()
        for ch in (1, 2, 3, 4):
            if time.time() - t_start > 8.0:  # 整体超时保护
                break
            try:
                # 临时切换 DC 耦合 + 检测大档位 + 偏移0 (避免小档位DC耦合削波)
                self.write('C%d:CPL D1M' % ch)
                self.write('C%d:VDIV %.6E V' % (ch, detect_vdiv))
                self.write('C%d:OFST 0 V' % ch)
                time.sleep(0.4)
                # 修复122b: 读显示值 SIMP:VAL 替代 PAVA — 纹波首点 MEAS OFF 后
                # PAVA 查询全部 2s 超时 (4 通道×2 参数×2 次重试 ≈ 32s/首点, 纹波
                # 慢大头)。显示值需测量系统开启 + ITEM (VAVG/PKPK), 本函数自行
                # 配置 (检测完后调用方 prepare_single_channel 会 CLE 重配, 不残留)。
                self.write('MEAS ON')
                self.write('MEAS:MODE SIMP')
                self.write('MEAS:SIMP:SOUR C%d' % ch)
                self.write('MEAS:SIMP:CLE')
                self.write('MEAS:SIMP:ITEM VAVG,ON')
                self.write('MEAS:SIMP:ITEM PKPK,ON')
                time.sleep(0.2)
                vavg = self._simp_val('VAVG')
                vpp = self._simp_val('PKPK')
                # 判据: DC电压 > min_dc 且 Vpp相对较小 (稳定直流带小纹波)
                if vavg is not None and vavg > min_dc:
                    if vpp is not None and vpp / vavg < max_vpp_ratio:
                        return ch, vavg, vpp
            except Exception:
                self._buf = b''  # 异常后清空缓冲, 跳过该通道继续检测
                continue
        return None, None, None

    def setup_vpp_display(self, channel):
        """只显示指定通道的峰峰值。"""
        return self._setup_simple_measurement_display(channel, 'PKPK', 'Vpp')

    def setup_max_display(self, channel):
        """打开 CS 通道并只显示该通道的最大值。"""
        return self._setup_simple_measurement_display(channel, 'MAX', 'MAX', enable_trace=True)

    def _setup_simple_measurement_display(self, channel, item, label, *, enable_trace=False):
        if not self._connected:
            return False, '示波器未连接'
        try:
            if enable_trace:
                self._write_checked('%s:TRA ON' % self._ch(channel))
                time.sleep(0.05)
            self._write_checked('MEAS OFF')                 # 清除旧测量项(含高级测量)并复位测量系统
            time.sleep(0.2)
            self._write_checked('MEAS ON')                  # 开启测量显示(同时重新激活 PAVA? 查询)
            self._write_checked('MEAS:MODE SIMP')           # 基本测量模式
            self._write_checked('MEAS:SIMP:SOUR C%d' % channel)   # 测量信源
            self._write_checked('MEAS:SIMP:CLE')            # 清空基本测量项
            self._write_checked('MEAS:SIMP:ITEM %s,ON' % item)
            self._write_checked('MEAS:RDIS FLO')            # 悬浮显示, 不压缩波形区
            time.sleep(0.3)
            return True, 'CH%d %s 测量显示已开启' % (channel, label)
        except Exception as e:
            self._buf = b''
            return False, str(e)

    def setup_dynamic_measurements(self, channel):
        """配置示波器动态响应测量显示: Vpp + Vmax + Vmin, 悬浮显示。
        动态响应测试专用, 在屏幕上同时显示三个关键指标。
        关闭非目标通道, 只保留指定通道的波形和测量。
        返回 (ok, info)。"""
        if not self._connected:
            return False, '示波器未连接'
        try:
            # 关闭所有通道显示
            for ch in (1, 2, 3, 4):
                try:
                    self._write_checked('C%d:TRA OFF' % ch)
                    time.sleep(0.1)
                except Exception:
                    self._buf = b''
            # 只开启目标通道
            self._write_checked('C%d:TRA ON' % channel)
            time.sleep(0.05)
            # 测量显示: Vpp + Vmax + Vmin
            self._write_checked('MEAS OFF')
            time.sleep(0.2)
            self._write_checked('MEAS ON')
            self._write_checked('MEAS:MODE SIMP')
            self._write_checked('MEAS:SIMP:SOUR C%d' % channel)
            self._write_checked('MEAS:SIMP:CLE')
            self._write_checked('MEAS:SIMP:ITEM PKPK,ON')    # Vpp
            self._write_checked('MEAS:SIMP:ITEM MAX,ON')      # Vmax
            self._write_checked('MEAS:SIMP:ITEM MIN,ON')      # Vmin
            self._write_checked('MEAS:RDIS FLO')              # 悬浮显示
            time.sleep(0.1)
            return True, 'CH%d Vpp/Vmax/Vmin 测量显示已开启' % channel
        except Exception as e:
            self._buf = b''
            return False, str(e)

    def prepare_single_channel(self, channel):
        """准备单通道模式: 关闭其他通道显示, 只保留指定通道的 Vpp 测量显示。
        每条 SCPI 命令独立 try/except + 延迟, 单条失败不中断整体。
        返回 (ok, info)。
        """
        if not self._connected:
            return False, '示波器未连接'
        # 1. 关闭所有通道显示
        for ch in (1, 2, 3, 4):
            try:
                self._write_checked('C%d:TRA OFF' % ch)
                time.sleep(0.05)
            except Exception:
                self._buf = b''
        # 2. 开启目标通道
        try:
            self._write_checked('C%d:TRA ON' % channel)
            time.sleep(0.05)
        except Exception:
            self._buf = b''
        # 3. 配置原生 Vpp 测量显示 (基本测量模式, 悬浮显示)
        ok, info = self.setup_vpp_display(channel)
        if not ok:
            return False, 'CH%d Vpp 测量显示设置失败: %s' % (channel, info)
        # 4. 触发源跟随被测通道, 触发电平 0V (上升沿); 动态测试会随后自行覆盖为下降沿+合适电平
        try:
            self.setup_trigger(channel, edge='rise', level=0.0)
        except Exception:
            self._buf = b''
        return True, 'CH%d 单通道模式 (Vpp, 触发CH%d@0V)' % (channel, channel)

    # ============================================================
    # Raw 波形回读 (修复166续48, backlog #108) — 读后软件降采样
    # ============================================================
    # 本机方言 2026-08-28 实机钉死 (LXI session 内实测, 见 communicaton 续48/续50):
    #   - WF? 单发载荷随存储深度配置变, 不是常数: 250Mpts=12,500,000 字节
    #     (6.25M 点, 块头 #9012500000), 1.25Mpts=1,000,000 字节 (0.5M 点, 续54
    #     RUN 态改深度实测对照)。续48 曾误称"12.5M 点/25MB"系 bytes/points
    #     混称(续50 勘误), 又曾误称"固定"(续54 勘误) — 一律按实际块头动态解析。
    #     SCPI 波形窗口限点(STAR/STO/POIN)无效, 限载荷的唯一杠杆是深度档位——
    #     但深度红线(AGENTS 高风险区6/禁写)不因可写而放松, 见下方红线块。
    #   - STOP 状态无采集数据时返回**零长块** (#9000000000, 2026-08-28 重启后
    #     首发实测) — 属正常"无数据"应答而非传输故障, 驱动归一化 None。
    #   - STAR/STO/OFFS/MEM:POIN 写入全部不影响块长度 (WAV:SEQ? 回读
    #     4294967295,1 = 固件窗口本就不限点), "SCPI 限点轨道"在本机不存在。
    #     ✗ **本条推广错了, 2026-09-05 按手册勘误**: 上面测的是**legacy `C<n>:WF? DAT2`**
    #     路径, 它本就不读 :WAVeform 窗口设置; 手册另有正规 SCPI 波形族
    #     (`:WAV:SOUR`→`:WAV:STAR <偏移>`→`:WAV:POIN <点数>`→`:WAV:DATA?`)。
    #     手册 p385 `:WAVeform:MAXPoint?` 原话 = "受限于示波器内存, 部分机型需要
    #     **分片读取**波形数据, 此命令用于查询**单片**数据点数"; p451 注意事项同义
    #     ("每片大小因机型而异, 可使用 :WAVeform:MAXPoint 查询"); p453 官方 python
    #     示例给出完整循环: PREamble? 取总点数 → MAXPoint? 取单片 →
    #     read_times=ceil(总/单片) 次 {WAV:STAR i*单片; WAV:DATA?} 拼接。
    #     ⇒ 本机 250Mpts 下看到的 6.25M 点 (块头 #9012500000) 是**一片的量**,
    #     不是总上限; 想要 250M 全量须走 :WAV:DATA? 分片循环 (代价: 500MB/通道
    #     INT16 + 约 40 片往返, 现行 raw64 float32 单块存法装不下, 需换存储格式)。
    #   - 限点改在**软件侧**: 整块收齐 → numpy 逐桶 min/max 包络降采样 → 只回小数组。
    #   - WF? 数据信源 = 示波器波形区最后调出的通道; 响应头回显的是请求命令文本,
    #     不证明实际信源 (meta.source_note 说明)。未显示通道驱动自动首开 (续55)。
    # 红线 (AGENTS 高风险区6 + 本通道设计约束):
    #   - 深度写仅限"受控升降对"(续55): get_waveform_raw 取数前把深度降到载荷轻的
    #     档位、收尾**无条件恢复 250M**(项目不变量, 兼中断孤儿态自愈), 全库唯一写
    #     出口 = _wf_set_depth()。tests/unit/test_scope_raw_waveform.py 有源码级
    #     回归锁 (raw 方法零写形态字样 / helper 恰一处); 引擎与测试流程仍禁写
    #     (test_scope_mdepth.py 锁原样)。
    #   - 收半块(超时截断)不自动重试 (重试风暴是卡死帮凶), 失败归一化返回 None;
    #     断开连接前先尽力恢复深度, 断连后由下次取数自愈。
    #   - **卡死根因与载荷量级强相关**: 三次 LXI 卡死 (续48/续50) 全在 250Mpts
    #     重载荷(12.5MB)+C3; 1.25Mpts 轻载荷(1MB)下 C3 已实测整块成功+探活 OK
    #     (续54/续55)。默认档即 1.25Mpts, 调用方可在合法档位表内自选。
    #   - **写深度必须在 RUN 态** (续54: Stop 态固件静默拒绝且无任何报错),
    #     取数前 TRIG:STAT? 确认, Stop 则 TRIG:RUN 并在收尾还原。**且恢复腿前还要
    #     再幂等 TRIG:RUN** (续55: 12.5MB 传输期间设备可能自行落 Stop, 开测时的
    #     was_running 只代表当时态 — 五连拒定谳, ladder 探针实锤 RUN 态直写即受理)。
    #   - **首开非显示通道三坑** (续55): 新开 trace 后 WF? 需等一帧采集 (~1.2s, 否则
    #     零长块); 传完必须把首开的目标通道关回去 (滞留 ON→3 通道显示→固件按通道
    #     数封顶深度→250M 恢复被静默拒); 且固件会无视"刚做完 WF 的信源通道"的
    #     TRA OFF → 顺序=先关目标再恢复其余, 并复查补关。恢复仍败则重建会话补做
    #     (新会话写入实测受理, 与 CM 重连语义兼容)。

    _WF_TRANSFER_TIMEOUT = 90.0    # 传输上限 (实测默认档 1MB 传输即 8-11s, 留 250M 档 12.5MB 余量)
    _WF_MAX_POINTS_CAP = 20000     # 降采样输出硬上限 (信封对×2 数组)
    _WF_DEFAULT_POINTS = 4000      # 默认输出点数 (屏幕 1024px 的 ~4倍, AI 定量足够)
    # 固件合法深度档位表 (SDS5000X_ProgrammingGuide p47; 表外值如 100M/50M/14M
    # 固件不认识、静默忽略 — 续52/53 的历史误判皆因于此+Stop 态)
    _WF_DEPTH_LADDER = ('250K', '1.25M', '2.5M', '12.5M', '25M', '125M', '250M')
    _WF_DEPTH_PTS = {'250K': 250000, '1.25M': 1250000, '2.5M': 2500000,
                     '12.5M': 12500000, '25M': 25000000, '125M': 125000000,
                     '250M': 250000000}
    _WF_DEFAULT_DEPTH = '1.25M'        # 默认取数档: 载荷 1MB 级, 实测最稳最快
    _WF_RESTORE_DEPTH = '250M'         # 收尾恒恢复值 (测试链依赖, 勿改)
    # 传输限速: WF? 触发 LXI 卡死已实锤 (续48/续50, 均为 250M 重载荷), 低载荷后
    # 保留 30s 最小间隔作为纵深防御。
    _WF_MIN_INTERVAL = 30.0
    _wf_last_transfer = 0.0

    def _wf_set_depth(self, target):
        """全库唯一 MDEPTH 写出口 (续55 受控升降对)。target 须为 _WF_DEPTH_LADDER
        档位 (大写形态); 写后回读校验, 不符重试 1 次。返回 True=生效。
        注意: Stop 态写入会被固件静默拒绝 (续54) — 调用方须先保证 RUN。"""
        tgt = str(target).strip().upper()
        if tgt not in self._WF_DEPTH_LADDER:
            _sds_debug('MDEP 非法档位 %s (合法: %s)' % (target, '/'.join(self._WF_DEPTH_LADDER)))
            return False
        want = self._WF_DEPTH_PTS[tgt]
        got = None
        for attempt in (1, 2):
            try:
                self.write('ACQ:MDEP %s' % tgt)
            except Exception:
                self._buf = b''
            time.sleep(0.8 if attempt == 1 else 1.2)
            got = self.get_memory_depth()
            if got is not None and abs(got - want) <= max(1, int(want * 0.02)):
                return True
        _sds_debug('MDEP 设 %s 回读校验失败 (got=%s)' % (tgt, got))
        return False

    def get_memory_depth(self):
        """只读回读当前采集存储深度 (点数, int)。失败返回 None。

        注意: 本方法永远只读。深度写入只存在于 raw 取数的受控升降对
        (_wf_set_depth, 收尾恒恢复 250M); 引擎/测试流程一律禁写
        (AGENTS 高风险区6 + test_scope_mdepth.py 锁)。
        """
        try:
            resp = self.query('ACQ:MDEP?', timeout=5)
            if not resp or resp in ('ERROR', 'TIMEOUT'):
                return None
            # 响应为纯值 (如 250M) 或回显命令+值两形态 — 提取数字+量级前缀
            m = re.search(r'(\d+(?:\.\d+)?)\s*([kMGT])?', str(resp))
            if not m:
                return None
            mult = {'k': 1e3, 'M': 1e6, 'G': 1e9, 'T': 1e12, None: 1.0}[m.group(2)]
            return int(float(m.group(1)) * mult)
        except Exception:
            return None

    @staticmethod
    def parse_binblock(data):
        return scpi.parse_binblock(data)

    # ── 分片读取 (2026-09-05 实机钉死, 见 communicaton/AGENTS 规则 24⑭) ──
    # 手册 p385 `:WAVeform:MAXPoint?` = **单片**点数 (随 WIDT 变: WORD 下 6.25M 点,
    # BYTE 下 12.5M 点), 硬约束是每片 12,500,000 **字节**。POIN 超过单片点数时固件
    # **不报错而是静默降级** (实测每点字节数变 1.79/1.25/1.00 → 数据错位), 故每片
    # 必须校验 "字节数 == WIDT 字节 × 请求点数", 不符即判失败, 绝不静默收下。
    # legacy `C<n>:WF? DAT2` 同样认 WAV:POIN/WAV:STAR (实机 A+B 两片 == 一次整读),
    # 因此分片直接建在既有 16bit 换算 (volt = code×VDIV/8192) 上, 不换命令族。
    _WF_PIECE_BYTES_CAP = 12500000     # 实测每片字节硬上限 (12.5MB)
    _WF_WIDT_BYTES = 2                 # WORD 宽度 = 2 字节/点 (本通道只用 16bit)
    _WF_DEEP_MAX_POINTS = 250000000   # 深读总点数保险丝 (250M = 满深度记录; int16 sidecar ~500MB, 40 片 ×6.25M点 ≈ 6~7min)

    def _wf_max_piece_points(self):
        """设 WIDT=WORD 后查单片点数上限, 并用字节上限夹一道 (返回点数)。失败 None。"""
        try:
            self.write('WAV:WIDT WORD')
            resp = self.query('WAV:WIDT?', timeout=5)
            if not resp or 'WORD' not in resp.upper():
                _sds_debug('WAV:WIDT 设 WORD 失败 (回读 %s)' % resp)
                return None
            raw = self.query('WAV:MAXP?', timeout=5)
            n = int(float(str(raw).split()[-1]))
            cap = self._WF_PIECE_BYTES_CAP // self._WF_WIDT_BYTES
            return max(1000, min(n, cap))
        except Exception as e:
            _sds_debug('WAV:MAXP? 查询异常: %s' % e)
            return None

    def _wf_read_windowed(self, ch, tcp, want_points, piece_points, sink=None):
        """按 WAV:STAR 偏移逐片取满 want_points 点 (16bit)。

        sink=None → 返回 bytearray (2*want 字节); sink=文件对象 → 逐片写入并返回总字节数。
        任一片校验不符/传输残缺 → 返回 None (调用方按失败处理, 沿用截断即断连的既有处置)。
        """
        buf = None if sink is not None else bytearray()
        got = 0
        while got < want_points:
            take = min(piece_points, want_points - got)
            try:
                self.write('WAV:POIN %d' % take)
                self.write('WAV:STAR %d' % got)
            except Exception as e:
                _sds_debug('分片窗口设置失败 @%d: %s' % (got, e))
                return None
            try:
                if tcp is not None:
                    raw = tcp.query_bytes('%s:WF? DAT2' % ch,
                                          timeout=self._WF_TRANSFER_TIMEOUT,
                                          settle_delay=0.05, idle_timeout=5.0)
                else:
                    raw = self.query_binary('%s:WF? DAT2' % ch,
                                            timeout=self._WF_TRANSFER_TIMEOUT)
            except Exception as e:
                _sds_debug('分片传输异常 @%d: %s' % (got, e))
                return None
            parsed = self.parse_binblock(raw) if raw else None
            if parsed is None:
                _sds_debug('分片块头解析失败 @%d' % got)
                return None
            payload, length = parsed
            need = take * self._WF_WIDT_BYTES
            if length != need or len(payload) < need:
                # 静默降级/截断的现场: 字节数对不上就绝不能拼进结果
                _sds_debug('分片校验失败 @%d: 声明 %d 实收 %d 期望 %d (POIN=%d)'
                           % (got, length, len(payload), need, take))
                return None
            if sink is not None:
                sink.write(payload[:need])
            else:
                buf += payload[:need]
            got += take
            if want_points > piece_points:
                _sds_debug('分片进度 %d/%d 点' % (got, want_points))
        return (got * self._WF_WIDT_BYTES) if sink is not None else buf

    def _wf_acq_points(self):
        """只读: 设备自报的采集记录总点数 (:ACQuire:POIN?, 形如 2.50E+08)。失败 None。"""
        try:
            resp = self.query('ACQ:POIN?', timeout=5)
            if not resp:
                return None
            return self._parse_meas_value(str(resp).split()[-1])
        except Exception:
            return None

    def get_waveform_raw(self, channel=1, max_points=None, depth=None,
                         deep_points=None, deep_sink=None):
        """raw 波形采样点回读 (诊断/存档通道, #108): 降深度→WF? 整块→包络降采样→恢复深度。

        返回 dict 或 None (失败归一化, 不裸抛):
            voltage:  桶中点数组 (V), 长度 L
            vmin/vmax: 逐桶包络数组 (V), 长度 L — 毛刺/尖峰保真靠它
            x0/dx:    时间轴 (s), x_i = x0 + i*dx (dx=桶宽, 降采样后)
            raw_points: 固件原始点数 (随深度配置变, 250Mpts 下 6.25M, 按实际块头), decim_step: 每桶原始点数
            meta:     vdiv/ofst/tdiv/srat/mdepth/screen_time/elapsed_ms +
                      depth_before/depth_used/depth_restore_ok/was_running/
                      trace_state_before (受控深度对语义见下方注释块与 communicaton 续55)

        depth: 取数期间的存储深度档位 (None=_WF_DEFAULT_DEPTH='1.25M'; 档位外/非法
        值回落默认)。取数结束(含一切失败路径)恒恢复 _WF_RESTORE_DEPTH='250M'。
        """
        t0 = time.time()
        try:
            self._last_raw_error = None
            if not self._connected:
                return None
            ch = self._ch(channel)
            import numpy as np
            # 限速 (实机教训 2026-08-28: 第二次连续取数中 LXI SCPI 服务卡死,
            # ping 通/5025 失联需断电重启 — 连续大块的固件压力未排除前收紧节奏)
            gap = time.time() - SiglentSDS._wf_last_transfer
            if gap < self._WF_MIN_INTERVAL:
                _sds_debug('WF? 限速中 (距上次传输 %.0fs < 最小 %ds, 请稍后重试)'
                           % (gap, int(self._WF_MIN_INTERVAL)))
                return None
            # ---- depth 归一化 (只认固件合法档位; 等价整数亦可, 非法回落默认) ----
            depth_target = self._WF_DEFAULT_DEPTH
            if depth is not None:
                dt = str(depth).strip().upper()
                if dt in self._WF_DEPTH_PTS:
                    depth_target = dt
                else:
                    try:
                        npts = int(float(depth))
                        for _k, _v in self._WF_DEPTH_PTS.items():
                            if _v == npts:
                                depth_target = _k
                                break
                    except (TypeError, ValueError):
                        pass
            # This exact instrument/firmware was measured with a 125M cap
            # under three displayed traces. Reject before ANY acquisition,
            # depth or trace write; do not generalize to untested models.
            if (self._identity_model == 'SDS5034X'
                    and self._identity_firmware == '6.7.0.0.9.9R8'):
                displayed = 0
                for c in (1, 2, 3, 4):
                    state = str(self.query('C%d:TRA?' % c, timeout=3) or '').split()
                    if not state or state[-1].upper() not in ('ON', 'OFF'):
                        self._last_raw_error = {'error': 'scope_trace_state_unavailable', 'meta': {}}
                        return None
                    displayed += state[-1].upper() == 'ON'
                if displayed >= 3:
                    self._last_raw_error = {'error': 'memory_depth_restore_unavailable',
                                           'meta': {'displayed_channels': displayed}}
                    _sds_debug('raw preflight rejected: verified SDS5034X firmware cannot restore '
                               '250M with %d displayed channels' % displayed)
                    return None
            # ---- RUN 态保证 (续54: Stop 态深度写被固件静默拒绝且无报错) ----
            started_run = False
            resp = self.query('TRIG:STAT?', timeout=5) or ''
            if 'STOP' in resp.upper():
                self.write('TRIG:RUN')
                time.sleep(0.6)
                started_run = True
            # ---- 受控深度对·降 (helper 全库唯一写出口, 校验失败不进传输) ----
            depth_before = self.get_memory_depth()
            want_pts = self._WF_DEPTH_PTS[depth_target]
            need_set = (depth_before is None) or (depth_before != want_pts)
            if need_set and not self._wf_set_depth(depth_target):
                _sds_debug('WF? 深度设置 %s 失败, 中止取数 (未进传输窗口, 无残留)' % depth_target)
                if started_run:
                    try:
                        self.write('TRIG:STOP')
                    except Exception:
                        pass
                return None
            out = None
            depth_restore_ok = True
            trace_state = {}      # 早退路径 finally 兜底引用 (续55)
            try:
                # ---- 全部查询前置 (实机教训: C3 事故正是传输后的 C3:VDIV? 查询挂死;
                #      大响应占住会话, 传输后小查询有误响应/拖死风险) ----
                vdiv, ofst = self.get_vdiv_ofst(channel)
                if not vdiv or vdiv <= 0:
                    _sds_debug('WF? 换算参数 VDIV 读取失败')
                    return None
                tdiv = None
                resp = self.query('TDIV?', timeout=5)
                if resp:
                    tdiv = self._parse_meas_value(resp.split()[-1])
                srat = None
                resp = self.query('ACQ:SRAT?', timeout=5)
                if resp:
                    srat = self._parse_meas_value(resp.split()[-1])
                mdepth = self.get_memory_depth()
                trace_state = {}
                for c in (1, 2, 3, 4):
                    resp = self.query('C%d:TRA?' % c, timeout=3) or ''
                    trace_state[c] = 'ON' in resp.upper()
                # ---- 信源锁定 + 传输: 此窗口内只允许 write/接收, 不再发 query ----
                # (WF? 信源 = 波形区最后调出的通道, DISP ON 无效 [v5 实验];
                #  唯一可靠手段 = 关其余 trace 只留目标, 传完恢复原状)
                SiglentSDS._wf_last_transfer = time.time()
                try:
                    for c in (1, 2, 3, 4):
                        if c != channel and trace_state.get(c):
                            self.write('C%d:TRA OFF' % c)
                    self.write('C%d:TRA ON' % channel)
                    # 首开通道需先出一帧采集, WF? 才有数据 (实机 2026-08-30:
                    # C4 新开 0.2s 后 WF? 返回零长块 #9000000000)
                    time.sleep(0.2 if trace_state.get(channel) else 1.2)
                    # 传输: TCP 直走 query_bytes 长 idle 窗; USB 走 query_binary 多消息拼接
                    with self._lock:
                        tcp = self._tcp
                    if deep_points:
                        # ── 深读分支: 按 WAV:STAR 分片取满 want 点, 原始 16bit 直存 ──
                        want = max(1, min(int(deep_points), self._WF_DEEP_MAX_POINTS))
                        avail = self._wf_acq_points()
                        total_rec = int(avail) if avail and avail > 0 else want
                        want = min(want, total_rec)
                        piece = self._wf_max_piece_points()
                        if not piece:
                            _sds_debug('深读中止: 单片上限查询失败')
                            return None
                        res = self._wf_read_windowed(ch, tcp, want, piece, sink=deep_sink)
                        if res is None:
                            _sds_debug('深读失败 (want=%d piece=%d)' % (want, piece))
                            return None
                        screen_time = 8.0 * tdiv if (tdiv and tdiv > 0) else None
                        dx = (screen_time / total_rec) if screen_time else None
                        nbytes = res if deep_sink is not None else len(res)
                        out = {
                            'channel': channel, 'deep': True,
                            'points': int(want), 'raw_points': int(total_rec),
                            'decim_step': 1, 'bytes': int(nbytes),
                            'voltage': None, 'vmin': None, 'vmax': None,
                            'x0': (-0.5 * screen_time) if screen_time else None,
                            'dx': dx,
                            'meta': {
                                'vdiv': float(vdiv), 'timebase': tdiv, 'sample_rate': srat,
                                'mdepth': mdepth, 'screen_time': screen_time,
                                'transfer_ms': int((time.time() - t0) * 1000),
                                'deep_piece_points': int(piece),
                                'deep_pieces': int(-(-want // piece)),
                                'depth_used': depth_target,
                                'trace_state_before': trace_state,
                                'source_note': '深读走 WAV:SOUR=%s + WAV:STAR 分片 (16bit WORD)' % ch,
                            },
                        }
                        # Keep the result visible to the enclosing finally:
                        # recovery/reconnect and restoration metadata apply to
                        # deep reads just as they do to the envelope path.
                        return out
                    if tcp is not None:
                        try:
                            raw = tcp.query_bytes('%s:WF? DAT2' % ch,
                                                  timeout=self._WF_TRANSFER_TIMEOUT,
                                                  settle_delay=0.3, idle_timeout=5.0)
                        except Exception as e:
                            _sds_debug('WF? TCP 传输异常: %s' % e)
                            self._connected = False
                            return None
                    else:
                        raw = self.query_binary('%s:WF? DAT2' % ch,
                                                timeout=self._WF_TRANSFER_TIMEOUT)
                finally:
                    # 分片窗口必须归零: 遗留的 WAV:POIN/STAR 会**泄漏到下一次读取**
                    # (实机: 遗留 POIN=3000 让下一次 legacy 块只剩 3000 点)。
                    if deep_points:
                        for _cmd in ('WAV:STAR 0', 'WAV:POIN 0'):
                            try:
                                self.write(_cmd)
                            except Exception:
                                pass
                    # 防泄漏 (实机 2026-08-30 三连坑): 本函数新开的目标通道必须关
                    # 回去 — 滞留 ON → 3 通道显示 → 固件按通道数封顶深度 → 后续
                    # 250M 恢复写被静默拒 (625K 孤儿态真因)。坑 2: 1MB 传输刚结束
                    # 固件还在 drain 响应流, 此时写入会被吞且**回读也会撒谎** (首验:
                    # verify 读到 OFF 而新会话探针实读 ON) → 先等 drain 再操作。
                    # 坑 3: 顺序必须**先关目标再恢复其余** (最后调出指针移离目标)。
                    time.sleep(1.5)
                    if not trace_state.get(channel):
                        try:
                            self.write('C%d:TRA OFF' % channel)
                            time.sleep(0.6)
                            for _v in range(2):
                                resp = self.query('C%d:TRA?' % channel, timeout=3) or ''
                                if 'ON' not in resp.upper():
                                    break
                                _sds_debug('WF? 首开 %s trace 关闭被固件忽略, 补关一次' % ch)
                                self.write('C%d:TRA OFF' % channel)
                                time.sleep(0.6)
                        except Exception:
                            pass
                    for c in (1, 2, 3, 4):
                        if c != channel and trace_state.get(c):
                            try:
                                self.write('C%d:TRA ON' % c)
                            except Exception:
                                pass
                if not raw:
                    _sds_debug('WF? 传输失败 (空响应)')
                    return None
                parsed = self.parse_binblock(raw)
                if parsed is None:
                    _sds_debug('WF? 块头解析失败 head=%s' % str(raw[:24], 'ascii', 'replace'))
                    return None
                payload, length = parsed
                if len(payload) < length:
                    # 收半块: 不重试 (重试风暴是卡死帮凶), 归一化失败。
                    # **断开前先尽力恢复深度, 再主动断开传输层** — 半块=设备上
                    # 还有背压残留数据, 留着这条连接继续用是 LXI 服务卡死的温床
                    # (2026-08-28 两次卡死事件共性复盘)。断开后 CM 以干净会话
                    # 复活; 若此处深度未恢复成功, 由下次取数/测试预检兜底自愈。
                    _sds_debug('WF? 传输截断 %d/%d 字节, 判失败; 先恢复深度再重置连接' % (len(payload), length))
                    try:
                        self._wf_set_depth(self._WF_RESTORE_DEPTH)
                    except Exception:
                        pass
                    try:
                        self.disconnect()
                    except Exception:
                        pass
                    return None
                codes = np.frombuffer(payload[:length], dtype='<i2')
                n = len(codes)
                if n < 16:
                    return None
                # 换算 (2026-08-28 实机钉死, 见 communicaton 续48):
                #   volt = code × VDIV / 8192  (ORD 16bit 有符号, code0 = 波形区
                #   中心基准的电学零点, 全屏 8div=65536 codes; v4/v1 两组独立数据
                #   交叉验证系数一致)。**不加 OFST center 项** —— 本机 WF?/PAVA
                #   数值为探针补偿后电学量、与 OFST 屏移无关 (v3 实验: ofst 写
                #   ±2V 后 raw 均值纹丝不动), 旧 get_waveform_stats 时代的
                #   center=-OFST 约定对 WF? 数据不成立, 沿用会把 raw 平移错一档。
                scale_v = float(vdiv) / 8192.0
                # 降采样: 逐桶 min/max 包络 (毛刺不丢); max_points='full' = 全分辨率
                # (step=1, 输出点数=原始点数, 供比特流显示器细节回放; 数组大,
                # 调用方应转 base64/二进制传输, 不要直接 jsonify)
                if max_points is None:
                    max_points = self._WF_DEFAULT_POINTS
                if isinstance(max_points, str) and max_points.strip().lower() == 'full':
                    step = 1
                    nb = n
                else:
                    max_points = max(200, min(int(max_points), self._WF_MAX_POINTS_CAP))
                    step = max(1, (n + max_points - 1) // max_points)
                    nb = n // step
                bucket = codes[:nb * step].reshape(nb, step)
                cmin = bucket.min(axis=1).astype(float)
                cmax = bucket.max(axis=1).astype(float)
                volt_min = (cmin * scale_v).round(6).tolist()
                volt_max = (cmax * scale_v).round(6).tolist()
                voltage = ((cmin + cmax) * 0.5 * scale_v).round(6).tolist()
                # 时间轴: 屏幕宽 = 8×TDIV (HPOS=0 时中心在屏中央); 原始 dx = 屏宽/原始点数
                if tdiv and tdiv > 0:
                    screen_time = 8.0 * tdiv
                    dx = screen_time / n * step
                    x0 = -0.5 * screen_time + 0.5 * dx
                else:
                    screen_time, dx, x0 = None, None, None
                out = {
                    'channel': channel,
                    'points': int(nb),
                    'voltage': voltage,
                    'vmin': volt_min,
                    'vmax': volt_max,
                    'x0': x0,
                    'dx': dx,
                    'raw_points': int(n),
                    'decim_step': int(step),
                    'meta': {
                        'vdiv': float(vdiv),
                        'timebase': tdiv, 'sample_rate': srat,
                        'mdepth': mdepth,
                        'screen_time': screen_time,
                        'transfer_ms': int((time.time() - t0) * 1000),
                        'trace_state_before': trace_state,
                    },
                }
                # 交叉核对 (口径防漂移): raw 包络 vpp vs 本通道 PAVA PKPK
                # (PAVA 与 SIMP 不同, 统计指定通道不受 SIMP:SOUR 信源影响;
                #  固件抽取为均值类(载荷随深度变, 抽取比不固定), 高频噪声下 raw
                #  包络与 PAVA 略有出入属正常,
                #  仅 >50% 偏差才告警 — 那才是口径/信源真错)
                try:
                    vpp_raw = (max(volt_max) - min(volt_min)) if nb else None
                    vpp_pava = self.get_measurement(channel, 'vpp', timeout=8.0)
                    if vpp_raw is not None and vpp_pava and vpp_pava > 0.01:
                        if vpp_raw > vpp_pava * 1.5 or vpp_raw * 1.5 < vpp_pava:
                            _sds_debug('WF? 交叉核对偏差大 (raw vpp=%.4f vs C%d:PAVA %.4f) — 口径/信源需人工确认'
                                       % (vpp_raw, channel, vpp_pava))
                except Exception:
                    pass
            finally:
                # ---- 受控深度对·升 (一切出口恒恢复 250M; 已断连则交由
                #      下次取数/纹波动态预检自愈) + RUN/Stop 还原 ----
                first_open = bool(trace_state) and not trace_state.get(channel)
                # need_set only decides whether the lowering leg was needed.
                # An already-low orphan depth still requires the recovery leg.
                if self._connected:
                    # RUN 保证 (实机 12:04/12:10 两连败定谳): 大载荷传输期间设备
                    # 可能自行落 Stop (开测时 TRIG:STAT? 的 was_running 只代表当时
                    # 态), 恢复腿前幂等重发 TRIG:RUN — ladder 探针实锤: RUN 态
                    # 直写 250M 立即受理, Stop 态五连拒
                    try:
                        self.write('TRIG:RUN')
                        time.sleep(0.6)
                    except Exception:
                        pass
                    depth_restore_ok = self._wf_set_depth(self._WF_RESTORE_DEPTH)
                else:
                    depth_restore_ok = False
                # 清理兜底 (实机 2026-08-30 六连坑): WF? 大载荷传输后的窗口里, 本
                # 会话的深度恢复写会被固件吞 (25M 档 12.5MB 实测 got=25M 回原值;
                # 首开 C4 时连 TRA OFF 写与 verify 回读都撒谎 — 决定性探针实锤)。
                # 新会话写入 4/4 受理 → 恢复失败即**自重建会话**补做 (与 CM 健康
                # 检查重连语义兼容, 半块分支已有 disconnect 先例); 仍败 → 留给下
                # 次取数自愈 + 预检告警, 大字告警。
                if out is not None and self._connected and (
                        not depth_restore_ok or first_open):
                    trace_stuck_on = False
                    if first_open:
                        try:
                            resp = self.query('C%d:TRA?' % channel, timeout=3) or ''
                            trace_stuck_on = 'ON' in resp.upper()
                        except Exception:
                            pass
                    if trace_stuck_on or not depth_restore_ok:
                        _sds_debug('WF? 清理未生效 (深度或 trace 滞留), 重建会话补做 (续55)')
                        try:
                            self.disconnect()
                            time.sleep(1.0)
                            self.connect()
                        except Exception:
                            pass
                        if self._connected:
                            if first_open and trace_stuck_on:
                                try:
                                    self.write('C%d:TRA OFF' % channel)
                                    time.sleep(0.3)
                                except Exception:
                                    pass
                            # 冷却分级 (实锤): 1MB 载荷 ~7s 后新会话即受理 250M;
                            # 12.5MB (25M 档) 连拒 → 真凶=传输期间设备落 Stop
                            # (续54 铁律再犯) → 新会话里先幂等 RUN 保证再写, 配
                            # 3s→2s→20s 退避兜 drain 残余
                            try:
                                self.write('TRIG:RUN')
                            except Exception:
                                pass
                            time.sleep(3.0)
                            for _wait in (0.0, 2.0, 20.0):
                                if _wait:
                                    time.sleep(_wait)
                                depth_restore_ok = self._wf_set_depth(self._WF_RESTORE_DEPTH)
                                if depth_restore_ok:
                                    break
                                _sds_debug('WF? 重建会话后 250M 仍被拒 (drain 冷却中), 退避重试')
                if not depth_restore_ok:
                    _sds_debug('WF? ⚠⚠ 深度恢复 %s 失败 — 设备滞留低深度, '
                               '下次 raw 取数自动重试恢复, 期间纹波/动态启动将预检告警'
                               % self._WF_RESTORE_DEPTH)
                if started_run and self._connected:
                    try:
                        self.write('TRIG:STOP')   # 还原取数前的 Stop 态
                    except Exception:
                        pass
                if out is not None:
                    out['meta']['depth_before'] = depth_before
                    out['meta']['depth_used'] = depth_target
                    out['meta']['depth_restore_ok'] = depth_restore_ok
                    out['meta']['was_running'] = not started_run
            return out
        except Exception as e:
            _sds_debug('get_waveform_raw 异常: %s' % e)
            return None
