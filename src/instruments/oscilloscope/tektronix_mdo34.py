# -*- coding: utf-8 -*-
"""MDO34 profile and shared bounded Tek diagnostic waveform transactions.

Profiles select exact model identity, display query, record capabilities and
transport explicitly. No constructor I/O or automatic endpoint discovery.
MDO34/MDO3024 normally use an enabled socket server on TCP 4000; MSO44 has an
independent VXI-11 profile. Normal power tests retain engine.scope (Siglent).

Only DATA SOURCE/ENCDG/WIDTH/START/STOP writes are allowed. A single WAVFrm?
returns its preamble and IEEE block, decoded as signed MSB int16 and archived
as little-endian int16. Each slice validates byte count, NR_PT and calibration.
MDO3000 promises synchronized preamble/data; MSO44 documents one concatenated
response, without the same explicit guarantee. RUN multi-window reads do not
promise one acquisition, and the driver never stops the acquisition itself.

Voltage=(code-YOFF)*YMULT+YZERO. Time uses XINCR, XZERO and PT_OFF according to
the family: 4 Series PT_OFF is relative to DATA:START and must be normalized
before comparing slices. Window cleanup and contaminated-session close run
under the same owner, with deadlines/cancellation and no early resource release.
"""
import math
import re
import socket
import threading
import time

from src.instruments.comm_adapter.deadline import Deadline
from src.instruments.comm_adapter.tcp_transport import TCPTransport


def _te_debug(msg):
    """泰克示波器驱动调试日志: 写入统一日志 (km003c_debug.log), 任何异常静默忽略。"""
    try:
        from src.utils.logger import log as _log
        _log('[泰克取数] ' + msg)
    except Exception:
        pass


class TektronixMDO34:
    MODEL = 'MDO34'
    DEVICE_ID = 'tek_mdo34'
    DISPLAY_QUERY = 'SELect:CH%d?'
    FAST_ACQ_QUERY = 'ACQuire:FASTAcq:STATE?'
    PT_OFF_WINDOW_RELATIVE = False
    DEFAULT_TRANSPORT = 'socket'
    DEFAULT_PORT = 4000

    # ---- 取数参数 ----
    _WF_QUERY_TIMEOUT = 5.0        # 普通文本查询超时 (秒, TCPTransport 口径)
    _WF_TRANSFER_TIMEOUT = 120.0   # 单次二进制块传输上限 (整条 10M 点 = 20MB ≈ 3.1s, 留足余量)
    _WF_IDLE_EXIT = 0.6            # 二进制块读的空闲退出窗 (数据连续到达时不会触发)
    _WF_VXI_READ_POLL = 2.5        # MSO44 needs >100ms device IO; bounded cancel waits for this RPC
    _WF_MAX_POINTS_CAP = 20000     # 降采样输出硬上限 (与鼎阳同口径: 信封对×2 数组)
    _WF_DEFAULT_POINTS = 4000      # 默认输出点数 (屏幕 1024px 的 ~4 倍)
    _WF_WIDT_BYTES = 2             # int16 宽度
    _WF_CHUNK_POINTS = 2000000     # 分片窗口点数 (4MB/片, 实测 ~1.2s/片)
    _WF_DEEP_MAX_POINTS = 10000000  # 深读总点数保险丝 = 本机记录长度上限
    # 记录长度档位表 (手册 2-309 的 3 系合法值; 面板只会设成这些值)
    _WF_DEPTH_LADDER = ('1K', '10K', '100K', '1M', '5M', '10M')
    _WF_DEPTH_PTS = {'1K': 1000, '10K': 10000, '100K': 100000,
                     '1M': 1000000, '5M': 5000000, '10M': 10000000}
    _WF_DEFAULT_DEPTH = '10M'
    # 本仪器无深度写入口, 该值仅为与鼎阳接口同构的语义占位 (收尾"恢复"= 不动作)
    _WF_RESTORE_DEPTH = '10M'
    # 无固件限速 (SiglentSDS 的 30s 是鼎阳 LXI 卡死教训); bp_scope 会读该值定节奏
    _WF_MIN_INTERVAL = 0.0
    _wf_last_transfer = 0.0

    def __init__(self, ip=None, port=4000, timeout=5, transport='socket'):
        # Construction stores settings only. The runtime enables this optional
        # second scope only when a deployment address is explicitly configured.
        self.ip = ip
        self.port = port
        self.timeout = timeout  # 默认超时(秒)
        if transport not in ('socket', 'vxi11'):
            raise ValueError('Tek transport must be socket or vxi11')
        self.transport_kind = transport
        self._tcp = None        # TCPTransport 实例; None = 未连接
        self._lock = threading.RLock()
        self._connected = False
        self._buf = b''         # 兼容保留 (上层异常处理有清缓存调用)
        self._idn = ''
        self.model = self.MODEL
        # 最近一次取数失败的具体原因 (供 bp_scope 转成用户可见错误; '' = 无)
        self.last_error = ''
        self._abort = threading.Event()
        self._capture_cancel = None
        self._operation_deadline = None
        self._transfer_rec_len = None
        self._transfer_started = False
        self._session_tainted = False
        self.last_capture_cleanup = {'ok': True, 'errors': []}
        self.last_capture_stage = 'idle'
        self.last_capture_io = {}
        self.last_capture_framing = {}
        self._transfer_piece_bytes = None

    @property
    def capabilities(self):
        """Documented software transfer limits, not detected installed options."""
        return {'scope': self.DEVICE_ID, 'model': self.MODEL,
                'transport': self.transport_kind, 'configured_port': self.port,
                'endpoint': {'host': self.ip, 'port': self.port,
                             'device': 'inst0' if self.transport_kind == 'vxi11' else None},
                'supported_points': tuple(self._WF_DEPTH_PTS[value] for value in self._WF_DEPTH_LADDER),
                'deep_options': tuple(self._WF_DEPTH_LADDER),
                'max_transfer_points': self._WF_DEEP_MAX_POINTS,
                'record_length_write': False}

    def _close_transport(self):
        """Retain ownership until the close really finishes, including failures."""
        tcp = self._tcp
        self._connected = False
        if tcp is None:
            return True
        try:
            result = tcp.disconnect()
            if result is False or getattr(tcp, 'connected', False) or getattr(tcp, 'sock', None) is not None:
                return False
        except Exception:
            return False
        self._tcp = None
        self._idn = ''
        return True

    def abort(self):
        """Cancel without waiting for the transaction lock or writing the instrument."""
        self._abort.set()

    def clear_abort(self):
        self._abort.clear()

    def _check_operation(self):
        if self._abort.is_set() or (self._capture_cancel is not None and self._capture_cancel.is_set()):
            raise InterruptedError('波形取数已取消')
        if self._operation_deadline is not None and self._operation_deadline.expired:
            raise TimeoutError('波形取数超过运行预算')

    def _query_budget(self, timeout):
        value = self._WF_QUERY_TIMEOUT if timeout is None else float(timeout)
        if not math.isfinite(value) or value <= 0:
            raise ValueError('查询超时必须为有限正数')
        value = min(value, self._WF_QUERY_TIMEOUT)
        self._check_operation()
        if self._operation_deadline is not None:
            value = min(value, self._operation_deadline.remaining)
        return value

    # ---- 连接管理 ----

    def connect(self, ip=None):
        """TCP 连接 + ``*IDN?`` 厂牌及精确型号校验。

        ip comes from the connection settings; construction itself never performs I/O.
        """
        with self._lock:
            if not self.ip and ip is None:
                return False, '%s 未配置仪器地址' % self.MODEL
            if ip is not None and ip != self.ip:
                if self._connected:
                    return False, '请先断开后再修改示波器地址'
                self.ip = str(ip)
            if self._tcp is not None and self._tcp.connected and self._connected:
                return True, 'TCP 已连接 (复用 %s:%d)' % (self.ip, self.port)
            if self._tcp is not None:
                if not self._close_transport():
                    return False, '旧示波器会话关闭未完成，不能建立新连接'
            tcp = None
            try:
                self.clear_abort()
                if self.transport_kind == 'vxi11':
                    from src.instruments.comm_adapter.vxi11_transport import VXI11Transport
                    tcp = VXI11Transport(self.ip, self.port, name='Tek' + self.MODEL, timeout=self.timeout)
                else:
                    tcp = TCPTransport(self.ip, self.port, name='Tek' + self.MODEL, timeout=self.timeout)
                ok, info = tcp.connect()
                if not ok:
                    _te_debug('TCP 连接失败: %s' % info)
                    return False, ('%s 连接失败 (%s %s:%d): %s'
                                   % (self.MODEL, self.transport_kind, self.ip, self.port, info))
                idn = tcp.query('*IDN?', timeout=2, settle_delay=0.05)
                self._check_operation()
                identity = str(idn).strip().split(',')
                if (len(identity) >= 4 and identity[0].strip().upper() == 'TEKTRONIX'
                        and identity[1].strip().upper() == self.MODEL):
                    self._tcp = tcp
                    self._connected = True
                    self._session_tainted = False
                    self._idn = str(idn).strip()
                    parts = self._idn.split(',')
                    if len(parts) > 1 and parts[1].strip():
                        self.model = parts[1].strip()
                    _te_debug('连接成功: %s' % self._idn)
                    return True, self._idn
                _te_debug('TCP *IDN? 校验失败, 断开: %r' % (idn,))
                return False, ('TCP %s:%d 型号不符，需要 TEKTRONIX,%s (*IDN? %r)'
                               % (self.ip, self.port, self.MODEL, idn))
            except Exception as e:
                _te_debug('TCP connect 异常: %s' % e)
                return False, 'TCP 连接异常: %s' % e
            finally:
                # 失败路径释放未采纳的 TCP 连接 (socket 泄漏防护)
                if tcp is not None and self._tcp is not tcp:
                    try:
                        closed = tcp.disconnect()
                        if closed is False or getattr(tcp, 'connected', False) or getattr(tcp, 'sock', None) is not None:
                            self._tcp = tcp
                            self._connected = False
                    except Exception:
                        self._tcp = tcp
                        self._connected = False

    def disconnect(self):
        self.abort()
        with self._lock:
            return self._close_transport()

    # ---- SCPI 收发 (异常归一化: 'ERROR' / 'TIMEOUT') ----

    def write(self, cmd):
        """Only waveform transfer parameters may be written on this diagnostic scope."""
        allowed = r'DATa:(?:SOUrce CH[1-4]|ENCdg RIBINARY|WIDth 2|(?:STARt|STOP) [1-9][0-9]*)'
        if not isinstance(cmd, str) or re.fullmatch(allowed, cmd, re.IGNORECASE) is None:
            self.last_error = '只允许 DATa 波形取数握手命令'
            return False
        with self._lock:
            tcp = self._tcp
            if tcp is None or not self._connected:
                return False
            try:
                self._check_operation()
                budget = self._query_budget(self.timeout)
                if self._operation_deadline is not None:
                    self.last_capture_stage = 'write:' + cmd
                written = bool(tcp.write_bytes((cmd + '\n').encode('ascii'), timeout=budget))
                if not written:
                    self._connected = bool(tcp.connected)
                    self.last_error = '波形握手写失败: %s' % (getattr(tcp, 'last_error', None) or cmd)
                return written
            except Exception as e:
                self.last_error = str(e)
                return False

    def query(self, cmd, timeout=None):
        """查询并读回文本响应; 失败归一化 'ERROR' (断连/协议) 或 'TIMEOUT' (读超时)。

        timeout 单位秒 (与 TCPTransport 一致); timeout 默认 None 时 CM 的健康探活
        (_hc_idn_query) 不会误传毫秒口径短超时 —— 见 connection_manager.py 注释。
        """
        with self._lock:
            tcp = self._tcp
            if tcp is None or not self._connected:
                return 'ERROR'
            display = re.escape(self.DISPLAY_QUERY).replace('%d', '[1-4]')
            fast_acq = re.escape(self.FAST_ACQ_QUERY) if self.FAST_ACQ_QUERY else r'(?!)'
            available = r'DATa:SOUrce:AVAILable\?' if self.MODEL == 'MSO44' else r'(?!)'
            allowed = (r'(?:\*IDN\?|' + display + '|' + fast_acq + '|' + available + r'|ACQuire:STATE\?|'
                       r'HORizontal:(?:RECOrdlength|SCAle)\?|CH[1-4]:(?:SCAle|POSition)\?)')
            if not isinstance(cmd, str) or re.fullmatch(allowed, cmd, re.IGNORECASE) is None:
                self.last_error = '该示波器仅支持取数所需的只读查询'
                return 'ERROR'
            try:
                budget = self._query_budget(timeout)
                if self._operation_deadline is not None:
                    self.last_capture_stage = 'query:' + cmd
                deadline = Deadline(budget)
                self._session_tainted = True
                if not tcp.write_bytes((cmd + '\n').encode('ascii'), timeout=deadline.remaining):
                    self._connected = tcp.connected
                    return 'ERROR'
                raw = bytearray()
                while deadline.remaining > 0:
                    self._check_operation()
                    try:
                        part = tcp.read_chunk(1, min(0.2, deadline.remaining))
                    except (TimeoutError, socket.timeout):
                        continue
                    if not part:
                        if getattr(tcp, 'end_of_message', False) and raw:
                            self._session_tainted = False
                            break
                        self._connected = tcp.connected
                        return 'ERROR' if not self._connected else 'TIMEOUT'
                    raw.extend(part)
                    if len(raw) > 65536:
                        self.last_error = '示波器文本响应超过上限'
                        return 'ERROR'
                    if (raw.endswith(b'\n') and self.transport_kind != 'vxi11') or getattr(tcp, 'end_of_message', False):
                        self._session_tainted = False
                        break
                else:
                    return 'TIMEOUT'
                r = raw.decode('ascii', 'replace').strip()
                self._check_operation()
            except (TimeoutError, socket.timeout):
                self.last_error = '示波器查询超时'
                return 'TIMEOUT'
            except InterruptedError:
                self.last_error = '波形取数已取消'
                return 'ERROR'
            except Exception as e:
                _te_debug('query 异常 (%s): %s' % (cmd, e))
                self._connected = False
                return 'ERROR'
            finally:
                if self._session_tainted:
                    self._connected = False
                    if self._operation_deadline is None:
                        self._close_transport()
            if r in ('', None):
                self._connected = tcp.connected
                return 'ERROR' if not self._connected else 'TIMEOUT'
            return str(r).strip()

    # ---- 响应解析工具 ----

    @staticmethod
    def _last_tok(resp):
        """响应末段大写化 (容忍 ':CMD 值' 回显形态); 无有效响应返回 ''。"""
        if not resp or resp in ('ERROR', 'TIMEOUT'):
            return ''
        parts = str(resp).strip().split()
        return parts[-1].upper() if parts else ''

    @staticmethod
    def _as_float(resp):
        """响应末段转 float; 失败 None。"""
        tok = TektronixMDO34._last_tok(resp)
        try:
            value = float(tok)
            return value if math.isfinite(value) else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def parse_binblock(raw):
        """解析 IEEE488.2 二进制块 ``#<n><len><payload>`` → ``(payload, 声明长度)``。

        头不符/长度域残缺 → None。**声明长度可能大于实收长度** (传输截断), 调用方
        必须逐片核对 —— 短块绝不能当成功 (鼎阳侧同口径教训)。
        """
        if not raw or raw[:1] != b'#':
            return None
        try:
            nd = int(raw[1:2])
            if nd < 1 or nd > 9 or len(raw) < 2 + nd:
                return None
            declared = int(raw[2:2 + nd])
        except (TypeError, ValueError):
            return None
        return raw[2 + nd:2 + nd + declared], declared

    @staticmethod
    def parse_preamble(resp):
        """Parse named headers or the documented positional Tek RI16 layouts.

        Optional PT_ORDER=LINEAR shifts the traditional layout by one field.
        Original MSO44's WAVFrm reference also shows a different field order,
        while Appendix D retains the traditional one. Named fields take priority.
        """
        fields = [field.strip() for field in re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', str(resp))]
        # HEADER ON prepends each field name; its 17-field response does not
        # include the extra LINEAR field from the firmware's positional reply.
        names = {}
        for field in fields:
            match = re.match(r'^:?(?:WFMOUTPRE:)?([A-Z_]+)\s+(.*)$', field, re.I)
            if match:
                names[match[1].upper()] = match[2].strip()
        try:
            if 'BYT_NR' in names:
                values = {key: names[name] for key, name in (
                    ('byte_nr', 'BYT_NR'), ('bit_nr', 'BIT_NR'), ('encdg', 'ENCDG'), ('bn_fmt', 'BN_FMT'),
                    ('byte_order', 'BYT_OR'), ('wfid', 'WFID'), ('nr_pt', 'NR_PT'),
                    ('pt_fmt', 'PT_FMT'), ('xincr', 'XINCR'), ('xzero', 'XZERO'), ('pt_off', 'PT_OFF'),
                    ('ymult', 'YMULT'), ('yoff', 'YOFF'), ('yzero', 'YZERO'))}
            else:
                if len(fields) < 16:
                    return None
                # MSO44 firmware 2.12.8 adds ASC_FMT after BN_FMT:
                # 2;16;BINARY;RI;INTEGER;MSB;WFID;... . Preserve the traditional
                # index map only after recognizing that exact RI16-compatible type.
                if fields[4].upper() == 'INTEGER':
                    fields = fields[:4] + fields[5:]
                if fields[1].upper() in ('RI', 'RP', 'FP'):
                    # 4 Series WAVFrm reference order; its Appendix D uses the
                    # traditional order below. Both include PT_ORDER=LINEAR.
                    if len(fields) < 17 or fields[7].upper() != 'LINEAR':
                        return None
                    values = dict(zip(('byte_nr', 'bit_nr', 'encdg', 'bn_fmt', 'byte_order', 'wfid',
                                       'nr_pt', 'pt_fmt', 'xincr', 'xzero', 'pt_off', 'ymult', 'yoff', 'yzero'),
                                      (fields[2], fields[0], fields[4], fields[1], fields[3], fields[16],
                                       fields[5], fields[6], fields[9], fields[10], fields[8],
                                       fields[12], fields[13], fields[14])))
                else:
                    offset = 1 if fields[8].upper() == 'LINEAR' else 0
                    values = dict(zip(('byte_nr', 'bit_nr', 'encdg', 'bn_fmt', 'byte_order', 'wfid',
                                       'nr_pt', 'pt_fmt', 'xincr', 'xzero', 'pt_off', 'ymult', 'yoff', 'yzero'),
                                      (fields[0], fields[1], fields[2], fields[3], fields[4], fields[5],
                                       fields[6], fields[7], fields[9 + offset], fields[10 + offset],
                                       fields[11 + offset],
                                       fields[13 + offset], fields[14 + offset], fields[15 + offset])))
            for name in ('byte_nr', 'bit_nr', 'nr_pt'):
                number = float(values[name])
                if not math.isfinite(number) or not number.is_integer():
                    return None
                values[name] = int(number)
            for name in ('xincr', 'xzero', 'pt_off', 'ymult', 'yoff', 'yzero'):
                values[name] = float(values[name])
                if not math.isfinite(values[name]):
                    return None
            for name in ('encdg', 'bn_fmt', 'byte_order', 'pt_fmt'):
                values[name] = values[name].upper()
            values['wfid'] = values['wfid'].strip('"')
            if 'PT_ORDER' in names and names['PT_ORDER'].upper() != 'LINEAR':
                return None
            if (values['byte_nr'] != 2 or values['bit_nr'] != 16 or values['bn_fmt'] != 'RI'
                    or values['byte_order'] != 'MSB' or values['pt_fmt'] != 'Y'
                    or values['encdg'] not in ('BINARY', 'RIBINARY')
                    or values['nr_pt'] < 1 or values['xincr'] <= 0 or values['ymult'] <= 0):
                return None
            return values
        except (IndexError, KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def _scan_block(raw, from_pos=0):
        """在 raw 中定位 IEEE488.2 二进制块 → (块起点, payload, 声明长度) 或 None。

        ``CURVe?`` 的块就在 raw[0]; ``WAVFrm?`` 的响应是"前导文本 + 块" (前导约
        200 字节), 故不能认定 raw[0] == '#'。从 from_pos 起扫描 ``#`` + 1~9 位
        长度域, 且长度域必须全为数字 —— 以此排除前导文本里的偶然 '#'。
        """
        if len(raw) >= 2 and raw[:1] == b'#':
            got = TektronixMDO34.parse_binblock(raw)   # CURVe? 形态: 块就在 0 位
            if got is not None:
                payload, declared = got
                return 0, payload, declared
        i = raw.find(b'#', max(0, int(from_pos)))
        while i >= 0:
            # A quoted WFID may itself contain '#123'; it is preamble text.
            if raw[:i].count(b'"') % 2:
                i = raw.find(b'#', i + 1)
                continue
            try:
                nd = int(raw[i + 1:i + 2])
                if 1 <= nd <= 9 and len(raw) >= i + 2 + nd:
                    seg = raw[i + 2:i + 2 + nd]
                    if seg.isdigit():
                        declared = int(seg)
                        return i, raw[i + 2 + nd:i + 2 + nd + declared], declared
            except (TypeError, ValueError):
                pass
            i = raw.find(b'#', i + 1)
        return None

    @staticmethod
    def parse_wavfrm(raw):
        """解析 ``WAVFrm?`` 响应 (前导文本 + 二进制块) → (前导 dict, payload, 声明长度)。

        手册 2-88: WAVFrm? 等价于 WFMOutpre? + CURVe?, 但**保证前导与曲线同步** ——
        两步法在用户于两次查询之间改面板时会拿到不匹配的换算系数 (实机 09-22 抓到:
        同一批码值两次折算差 47 倍, 真值以同步前导为准), 故取数一律走本方法。
        """
        got = TektronixMDO34._scan_block(raw, 0)
        if got is None:
            return None
        start, payload, declared = got
        pre = TektronixMDO34.parse_preamble(raw[:start].decode('ascii', 'replace'))
        if pre is None:
            return None
        return pre, payload, declared

    # ---- 只读查询 ----

    def _channel_on(self, ch):
        """只读通道显示状态 (``SELect:CH<x>?``, 手册 2-633: 查询返回是否显示)。

        True/False, 查询失败 None。**不要**用 ``CH<x>:DISplay?`` —— 3 系无此命令,
        实测发出去会同时产生 'Undefined header' 与 'Query UNTERMINATED' 事件,
        把响应流水线错位 (勘探实证: 后续 CH1:SCAle? 读到空串)。
        """
        return self._parse_onoff(self.query(self.DISPLAY_QUERY % int(ch),
                                            timeout=self._WF_QUERY_TIMEOUT))

    @staticmethod
    def _parse_onoff(resp):
        """0/1 或 OFF/ON → True/False; 其他 → None。"""
        tok = TektronixMDO34._last_tok(resp)
        if tok in ('1', 'ON'):
            return True
        if tok in ('0', 'OFF'):
            return False
        return None

    def get_memory_depth(self):
        """只读当前记录长度 (``HORizontal:RECOrdlength?``, 3 系合法值 1k~10M)。

        本仪器**无深度写入口** (红线): 记录长度由用户在面板设定, 取数全程只读。
        失败返回 None。
        """
        try:
            resp = self.query('HORizontal:RECOrdlength?', timeout=self._WF_QUERY_TIMEOUT)
            tok = self._last_tok(resp)
            m = re.fullmatch(r'([\d.]+(?:E[+-]?\d+)?)\s*([KMG]?)', tok)
            if not m:
                return None
            mult = {'': 1, 'K': 1e3, 'M': 1e6, 'G': 1e9}[m.group(2)]
            value = float(m.group(1)) * mult
            return int(value) if math.isfinite(value) and value.is_integer() and value > 0 else None
        except Exception:
            return None

    def _wf_acq_points(self):
        """只读: 采集记录总点数 (3 系无 ACQ:POIN? —— 记录长度即采集点数)。失败 None。"""
        return self.get_memory_depth()

    # ---- 二进制块传输 ----

    def _read_block(self, cmd, timeout=None):
        """Read one framed reply with the shared deadline and cancellable polls.

        No fixed idle delay after a complete block. Consume its newline before
        allowing the next query, and reject excess/truncated/oversized replies.
        """
        with self._lock:
            tcp = self._tcp
            if tcp is None or not self._connected or cmd != 'WAVFrm?':
                return b''
            budget = self._WF_TRANSFER_TIMEOUT if timeout is None else float(timeout)
            if not math.isfinite(budget) or budget <= 0:
                return b''
            deadline = self._operation_deadline or Deadline(budget)
            raw = bytearray()
            self.last_capture_framing = {'received_bytes': 0, 'declared_payload_bytes': None,
                                         'expected_message_bytes': None, 'message_complete': False}
            total = None
            cap = self._WF_DEEP_MAX_POINTS * self._WF_WIDT_BYTES
            try:
                self._check_operation()
                self._session_tainted = True
                self.last_capture_stage = 'write:WAVFrm?'
                if not tcp.write_bytes((cmd + '\n').encode('ascii'), timeout=deadline.remaining):
                    self._fail('WAVFrm 请求写入失败: %s' % (getattr(tcp, 'last_error', None) or '无写入确认'))
                    return b''
                self.last_capture_stage = 'read:WAVFrm?'
                while deadline.remaining > 0:
                    self._check_operation()
                    try:
                        poll = self._WF_VXI_READ_POLL if self.transport_kind == 'vxi11' else 0.2
                        part = tcp.read_chunk(65536, min(poll, deadline.remaining))
                    except (TimeoutError, socket.timeout):
                        continue
                    self.last_capture_framing['received_bytes'] = len(raw) + len(part)
                    # A cancellation arriving during a bounded native VXI read
                    # is observed before parsing or writing any archive bytes.
                    self._check_operation()
                    if not part:
                        if getattr(tcp, 'end_of_message', False):
                            if total is not None and (len(raw) == total or raw[total:] in (b'\n', b'\r\n')):
                                self._session_tainted = False
                                self.last_capture_framing['message_complete'] = True
                                return bytes(raw[:total])
                            self._fail('波形消息在完整二进制块到达前结束')
                            return b''
                        if not tcp.connected:
                            self._connected = False
                            self._fail('波形传输连接已断开')
                            return b''
                        continue
                    raw.extend(part)
                    self.last_capture_framing['received_bytes'] = len(raw)
                    if len(raw) > cap + 4096:
                        self._fail('波形传输超过载荷上限')
                        return b''
                    if total is None:
                        # Leading CR/LF from another reply is never sample data.
                        if raw[:1] in (b'\r', b'\n', b' '):
                            raw = bytearray(bytes(raw).lstrip(b'\r\n '))
                        got = self._scan_block(raw)
                        if got is not None:
                            start, _, declared = got
                            nd = int(raw[start + 1:start + 2])
                            if declared < 1 or declared > cap or start > 4096:
                                self._fail('波形块声明长度非法')
                                return b''
                            total = start + 2 + nd + declared
                            self.last_capture_framing.update({'declared_payload_bytes': declared,
                                'expected_message_bytes': total,
                                'preamble': raw[:start].decode('ascii', 'replace')[:4096]})
                        elif len(raw) > 4096:
                            self._fail('波形响应缺少二进制块头')
                            return b''
                    if total is not None and len(raw) > total:
                        trailer = raw[total:]
                        if trailer not in (b'\n', b'\r', b'\r\n'):
                            self._fail('波形块尾或长度不符')
                            return b''
                        if trailer.endswith(b'\n') and (self.transport_kind != 'vxi11'
                                                       or getattr(tcp, 'end_of_message', False)):
                            self._session_tainted = False
                            self.last_capture_framing['message_complete'] = True
                            return bytes(raw[:total])
                    elif total is not None and len(raw) == total and getattr(tcp, 'end_of_message', False):
                        # VXI-11 END is framing even when the instrument omits LF.
                        self._session_tainted = False
                        self.last_capture_framing['message_complete'] = True
                        return bytes(raw)
                    if getattr(tcp, 'end_of_message', False):
                        self._fail('波形消息在完整二进制块到达前结束')
                        return b''
                self._fail('波形传输超时或数据截断')
                return b''
            except InterruptedError:
                self._fail('波形取数已取消')
                return b''
            except (TimeoutError, socket.timeout):
                self._fail('波形传输超时')
                return b''
            except Exception as exc:
                self._connected = False
                self._fail('波形传输异常: %s' % type(exc).__name__)
                return b''
            finally:
                if self._session_tainted:
                    self._connected = False

    def _fetch_codes(self, ch, start, stop, sink=None):
        """按 ``DATa:STARt/STOP`` 分片取满 ``[start, stop]`` 点 (含端点)。

        每片用 **WAVFrm?** 单次往返拿"同步的前导+曲线" (手册 2-88; 两步法在用户
        于两次查询之间改面板时会拿到不匹配的换算系数 —— 实机 09-22 抓到过一次),
        并逐片校验三件事, 任一条不过即失败 (绝不把半吊子/错标度的数据当成功):
          ① 块声明长度 == 本片点数×2;  ② 前导 NR_Pt == 本片点数 (同步铁证);
          ③ 前导换算系数 (YMULT/YOFF/YZERO/XINCR/XZERO) 与首片一致 (跨片同一标度)。

        sink=None → 返回 (int16 **小端** numpy 数组, 首片前导 dict);
        sink=文件 → 逐片写盘, 返回 (写入字节数, 首片前导 dict)。
        任一片失败 → (None, 原因已入 last_error)。
        线上码值为 MSB-first 有符号 16bit, 此处统一转小端 —— 与鼎阳 sidecar
        (裸 int16 小端, 前端 Int16Array 直接解释) 同契约。
        """
        import numpy as np
        total = int(stop) - int(start) + 1
        if total < 1:
            self._fail('取数窗口非法: %d..%d' % (start, stop))
            return None, None
        piece = self._WF_CHUNK_POINTS
        chunks = [] if sink is None else None
        written = 0
        got = 0
        pre0 = None
        while got < total:
            self._check_operation()
            take = min(piece, total - got)
            a = int(start) + got
            b = a + take - 1
            self._transfer_piece_bytes = take * self._WF_WIDT_BYTES
            for cmd in ('DATa:SOUrce CH%d' % ch, 'DATa:ENCdg RIBINARY',
                        'DATa:WIDth %d' % self._WF_WIDT_BYTES,
                        'DATa:STARt %d' % a, 'DATa:STOP %d' % b):
                self._transfer_started = True
                if not self.write(cmd):
                    return self._fail(self.last_error or '取数握手写失败 (%s)' % cmd), None
            raw = self._read_block('WAVFrm?')
            parsed = self.parse_wavfrm(raw) if raw else None
            if parsed is None:
                return self._fail(self.last_error or '分片 %d/%d 前导/块头解析失败' % (got, total)), None
            pre, payload, declared = parsed
            self.last_capture_stage = 'validate:WAVFrm?'
            # 4 Series PT_OFF is relative to DATA:START; normalize it before
            # comparing slices. MDO3000 PT_OFF is zero and XZERO is record based.
            pre['record_pt_off'] = pre['pt_off'] + (a - 1 if self.PT_OFF_WINDOW_RELATIVE else 0)
            need = take * self._WF_WIDT_BYTES
            if declared != need or len(payload) < need:
                return self._fail('分片 %d/%d 长度不符 (声明 %d 实收 %d 期望 %d) — 传输截断'
                                  % (got, total, declared, len(payload), need)), None
            if pre.get('nr_pt') != take:
                return self._fail('分片 %d/%d 前导点号不符 (前导 NR_Pt=%s vs 请求 %d) — '
                                  '前导与数据不同步' % (got, total, pre.get('nr_pt'), take)), None
            if pre0 is None:
                pre0 = pre
            else:
                for k in ('ymult', 'yoff', 'yzero', 'xincr', 'xzero', 'record_pt_off'):
                    if float(pre.get(k) or 0) != float(pre0.get(k) or 0):
                        return self._fail('分片 %d/%d 换算系数与首片不一致 (%s: %s→%s) — '
                                          '取数期间仪器垂直/时基设置被改动, 请重试'
                                          % (got, total, k, pre0.get(k), pre.get(k))), None
            arr = np.frombuffer(payload[:need], dtype='>i2').astype('<i2')
            if sink is None:
                chunks.append(arr)
            else:
                try:
                    saved = sink.write(arr.tobytes())
                    if saved != arr.nbytes:
                        raise OSError('原始数据写盘不完整')
                except Exception as e:
                    return self._fail('分片写盘失败: %s' % e), None
                written += int(arr.nbytes)
            got += take
            self._wf_last_transfer = time.time()
            if total > piece:
                _te_debug('分片进度 %d/%d 点' % (got, total))
        if sink is not None:
            return written, pre0
        return (np.concatenate(chunks) if chunks else None), pre0

    def _fail(self, reason):
        """失败归一化: 记录原因 (供上层转成用户可见错误) 并返回 None。"""
        self.last_error = reason
        _te_debug('取数失败: %s' % reason)
        return None

    def _drain_cancelled_vxi_reply(self):
        """Finish this owner's one WAVFrm reply before any cleanup SCPI write.

        VXI destroy_link does not clear the instrument's output queue. A partly
        consumed waveform can otherwise become the next connection's IDN.
        Discard at most this piece's RI16 bytes plus 4KiB preamble, within 3s;
        no new command, calibration conversion or archive write is performed.
        """
        tcp = self._tcp
        info = {'ok': False, 'bytes': 0, 'end_of_message': False}
        self.last_capture_cleanup['response_drain'] = info
        if tcp is None or not tcp.connected:
            info['error'] = '波形连接不可用'
            return False
        if getattr(tcp, 'end_of_message', False):
            info.update({'ok': True, 'end_of_message': True})
            return True
        budget = Deadline(3.0)
        limit = int(self._transfer_piece_bytes or self._WF_CHUNK_POINTS * self._WF_WIDT_BYTES) + 4096
        consumed = int(self.last_capture_framing.get('received_bytes', 0))
        try:
            while budget.remaining > 0:
                left = limit - consumed - info['bytes']
                if left <= 0:
                    info['error'] = '波形剩余响应超过本片载荷上限'
                    return False
                try:
                    part = tcp.read_chunk(min(65536, left), min(self._WF_VXI_READ_POLL, budget.remaining))
                except (TimeoutError, socket.timeout):
                    if not tcp.connected:
                        info['error'] = '排空期间连接已关闭'
                        return False
                    continue
                info['bytes'] += len(part)
                if getattr(tcp, 'end_of_message', False):
                    info.update({'ok': True, 'end_of_message': True})
                    return True
                if not part and not tcp.connected:
                    info['error'] = '排空期间连接已断开'
                    return False
        except Exception as exc:
            info['error'] = '波形响应排空异常: %s' % exc
            return False
        info['error'] = '波形响应排空超过收尾预算'
        return False

    # ---- 波形回读 (与 SiglentSDS 同构契约) ----

    def get_waveform_raw(self, channel=1, max_points=None, depth=None,
                         deep_points=None, deep_sink=None, timeout=None, cancel_event=None):
        """One serialized, cancellable capture with a single monotonic I/O budget.

        The only cleanup writes restore DATa transfer windows; record length,
        channels, trigger and acquisition remain exactly as the user set them.
        """
        with self._lock:
            self.last_error = ''
            self.last_capture_cleanup = {'ok': True, 'errors': []}
            self.last_capture_stage = 'validation'
            self.last_capture_io = {}
            self.last_capture_framing = {}
            self._transfer_piece_bytes = None
            self._transfer_rec_len = None
            self._transfer_started = False
            result = None
            try:
                budget = self._WF_TRANSFER_TIMEOUT if timeout is None else float(timeout)
                if not math.isfinite(budget) or not 0 < budget <= self._WF_TRANSFER_TIMEOUT:
                    return self._fail('取数超时必须为 0~120 秒的有限正数')
                if isinstance(channel, bool) or float(channel) != int(channel) or not 1 <= int(channel) <= 4:
                    return self._fail('通道号必须为 1~4 的整数')
                if deep_points is not None:
                    if isinstance(deep_points, bool) or float(deep_points) != int(deep_points) or int(deep_points) < -1:
                        return self._fail('deep_points 必须为 -1 或非负整数')
                    deep_points = int(deep_points)
                if deep_points and not callable(getattr(deep_sink, 'write', None)):
                    return self._fail('深读需要可写的原始数据文件')
                if isinstance(max_points, str) and max_points.strip().lower() == 'full':
                    max_points = 'full'
                if max_points is not None and max_points != 'full':
                    if isinstance(max_points, bool) or float(max_points) != int(max_points) or int(max_points) <= 0:
                        return self._fail('max_points 必须为正整数或 full')
                self._operation_deadline = Deadline(budget)
                self._capture_cancel = cancel_event
                self._check_operation()
                result = self._get_waveform_locked(channel, max_points, depth, deep_points, deep_sink)
                if result is not None:
                    self._check_operation()
            except InterruptedError:
                result = self._fail('波形取数已取消')
            except TimeoutError:
                result = self._fail('波形取数超过运行预算')
            except (TypeError, ValueError, OverflowError):
                result = self._fail('波形取数参数无效')
            finally:
                if self._tcp is not None and self.last_capture_stage != 'validation':
                    self.last_capture_io = dict(getattr(self._tcp, 'last_io', {}) or {})
                response_clean = True
                if self.transport_kind == 'vxi11' and self._session_tainted and self._tcp is not None:
                    response_clean = self._drain_cancelled_vxi_reply()
                    if not response_clean:
                        self.last_capture_cleanup['ok'] = False
                        self.last_capture_cleanup['errors'].append({
                            'code': 'response_drain_failed', 'message': '波形剩余响应排空失败，未复位传输窗口'})
                        self.last_error += '; 波形剩余响应排空失败，未复位传输窗口'
                        result = None
                # Cleanup has a separate small bound and runs even after abort.
                # It never changes acquisition/memory depth and cannot hide a
                # failed or partially saved capture as a successful result.
                if self._transfer_started and self._transfer_rec_len and self._tcp is not None and response_clean:
                    cleanup = Deadline(1.0)
                    restored = True
                    for cmd in ('DATa:STARt 1', 'DATa:STOP %d' % self._transfer_rec_len):
                        try:
                            restored = bool(self._tcp.write_bytes((cmd + '\n').encode('ascii'),
                                                                 timeout=cleanup.remaining)) and restored
                        except Exception:
                            restored = False
                    if not restored:
                        self._session_tainted = True
                        self.last_capture_cleanup['ok'] = False
                        self.last_capture_cleanup['errors'].append({
                            'code': 'transfer_window_restore_failed', 'message': '波形传输窗口复位失败'})
                        self.last_error = (self.last_error + '; ' if self.last_error else '') + '波形传输窗口复位失败'
                        result = None
                    elif result is not None:
                        result['meta']['transfer_window_restore_ok'] = True
                self._operation_deadline = None
                self._capture_cancel = None
                if self._session_tainted and self._tcp is not None:
                    # Never allow a delayed/partial reply to become the next
                    # query's response. Reconnection opens a fresh TCP session.
                    if not self._close_transport():
                        self.last_capture_cleanup['ok'] = False
                        self.last_capture_cleanup['errors'].append({
                            'code': 'transport_close_failed', 'message': '波形连接关闭失败'})
                        self.last_error += '; 波形连接关闭失败'
                    result = None
            return result

    def _get_waveform_locked(self, channel=1, max_points=None, depth=None,
                             deep_points=None, deep_sink=None):
        """raw 波形采样点回读 (诊断/存档通道)。

        返回 dict 或 None (失败归一化不裸抛; **具体原因在 self.last_error**):

        正常路径 (deep_points 空):
            voltage/vmin/vmax: 桶中点与逐桶 min/max (V, list);
                               ``max_points='full'`` 时三者同为**整条记录 float32
                               数组** (ndarray, 调用方转 base64/二进制, 勿直接 jsonify)
            x0/dx:  时间轴 (s), x_i = x0 + i·dx (dx=桶宽)
            points: 桶数;  raw_points: 传输原始点数 (= 记录长度);  decim_step: 每桶原始点数
        深读路径 (deep_points > 0 或 -1):
            波形不驻内存 —— 逐片取 int16 落 ``deep_sink`` (裸 int16 **小端**, 无文件头),
            返回 {'deep': True, 'points': 点数, 'bytes': 字节数, 'voltage': None, ...}
        meta: vdiv/timebase/sample_rate/mdepth/screen_time/transfer_ms + 换算系数
              code_scale(YMULT)/yoff/yzero/xincr/xzero/rec_len + scope='tek'/model 等

        depth 参数: 3 系 MDO **无深度写入口** (红线) —— 传什么都不写仪器, 仅作"当前
        档位"语义占位 (bp_scope 的 FOLLOW 解析后按面板值传入, 与 get_memory_depth 一致)。
        """
        t0 = time.time()
        self.last_error = ''
        try:
            if not self._connected:
                return self._fail('泰克 %s 未连接 (TCP %s:%d)' % (self.MODEL, self.ip, self.port))
            try:
                ch = int(channel)
            except (TypeError, ValueError):
                return self._fail('通道号无效: %r' % (channel,))
            if ch < 1 or ch > 4:
                return self._fail('通道号超出 1-4: %d' % ch)
            # 限速快检 (本机无固件限速, _WF_MIN_INTERVAL=0 恒不触发; 保留接口语义)
            gap = time.time() - float(getattr(self, '_wf_last_transfer', 0.0) or 0.0)
            if self._WF_MIN_INTERVAL > 0 and gap < self._WF_MIN_INTERVAL:
                return self._fail('取数限速中 (距上次传输 %.0fs < 最小 %ds, 请稍后重试)'
                                  % (gap, int(self._WF_MIN_INTERVAL)))
            # ---- 全部查询前置 (大响应占住会话后小查询有误响应/拖死风险) ----
            shown = self._channel_on(ch)
            if shown is None:
                return self._fail('CH%d 显示状态查询失败 (SELect:CH%d? 无应答, 连接可能已断)'
                                  % (ch, ch))
            if not shown:
                return self._fail('CH%d 未显示: 泰克固件只允许回读**屏上已显示**的通道, '
                                  '请在示波器面板上打开该通道后重试 (本驱动不改仪器显示设置)'
                                  % ch)
            if self.MODEL == 'MSO44':
                available = self.query('DATa:SOUrce:AVAILable?', timeout=self._WF_QUERY_TIMEOUT)
                if available in ('ERROR', 'TIMEOUT'):
                    return self._fail('可传采集记录列表查询失败，未开始波形传输')
                channels = {int(value) for value in re.findall(r'\bCH([1-4])\b', available.upper())}
                if ch not in channels:
                    return self._fail('CH%d 尚无可传采集记录，请在示波器面板采得波形后重试' % ch)
            fast_acq = False
            if self.FAST_ACQ_QUERY:
                fa = self.query(self.FAST_ACQ_QUERY, timeout=self._WF_QUERY_TIMEOUT)
                fast_acq = self._parse_onoff(fa)
                if fast_acq is None:
                    return self._fail('FastAcq 状态查询失败，未开始波形传输')
            if fast_acq:
                return self._fail('示波器处于 FastAcq 快速采集模式: 该模式下固件禁止波形'
                                  '传输 (手册 ACQuire:FASTAcq:STATE 注), 请在面板上关闭'
                                  'FastAcq 后重试 (本驱动不改采集设置)')
            rec_len = self.get_memory_depth()
            if not rec_len or not 1 <= rec_len <= self._WF_DEEP_MAX_POINTS:
                return self._fail('记录长度查询失败 (HORizontal:RECOrdlength?)')
            self._transfer_rec_len = int(rec_len)
            vdiv = self._as_float(self.query('CH%d:SCAle?' % ch, timeout=self._WF_QUERY_TIMEOUT))
            position = self._as_float(self.query('CH%d:POSition?' % ch,
                                                 timeout=self._WF_QUERY_TIMEOUT))
            tdiv_panel = self._as_float(self.query('HORizontal:SCAle?',
                                                   timeout=self._WF_QUERY_TIMEOUT))
            acq_state = self._last_tok(self.query('ACQuire:STATE?',
                                                  timeout=self._WF_QUERY_TIMEOUT))
            trace_state = {}
            for c in (1, 2, 3, 4):
                trace_state[c] = bool(self._channel_on(c))
            # ---- 深读分支: 分片取满 → 原始 int16 直落 sidecar ----
            if deep_points:
                try:
                    want = int(deep_points)
                except (TypeError, ValueError):
                    return self._fail('deep_points 无效: %r' % (deep_points,))
                if want == -1:
                    want = self._WF_DEEP_MAX_POINTS
                want = max(1, min(want, self._WF_DEEP_MAX_POINTS, int(rec_len)))
                res, pre = self._fetch_codes(ch, 1, want, sink=deep_sink)
                if res is None:
                    return None     # _fetch_codes 已置 last_error
                meta = self._meta(ch, rec_len, vdiv, position, tdiv_panel, acq_state,
                                  trace_state, pre, t0, transfer_points=want)
                if meta is None:
                    return None
                meta.update({
                    'deep_piece_points': int(self._WF_CHUNK_POINTS),
                    'deep_pieces': int(-(-want // self._WF_CHUNK_POINTS)),
                    'source_note': '深读走 DATa:STARt/STOP 分片 (WAVFrm? 同步前导+RIBINARY '
                                   'int16 → 小端 sidecar)',
                })
                return {
                    'channel': ch, 'deep': True,
                    'points': int(want), 'raw_points': int(rec_len),
                    'decim_step': 1, 'bytes': int(res),
                    'voltage': None, 'vmin': None, 'vmax': None,
                    # 时间轴: x0 = 记录首点时刻 (前缀窗口起点即记录起点, 无需偏移);
                    # 实测 XZERO 不随 DATa:STARt 平移, 故窗口的 t 轴须自行加减偏移。
                    'x0': meta['record_x0'], 'dx': meta['xincr'] or None,
                    'meta': meta,
                }
            # ---- 正常分支: 一次取整条记录 → 包络降采样 (或全分辨率 float32) ----
            full = isinstance(max_points, str) and max_points.strip().lower() == 'full'
            codes, pre = self._fetch_codes(ch, 1, int(rec_len), sink=None)
            if codes is None:
                return None
            meta = self._meta(ch, rec_len, vdiv, position, tdiv_panel, acq_state,
                              trace_state, pre, t0)
            if meta is None:
                return None
            ym, yoff, yzero = meta['code_scale'], meta['yoff'], meta['yzero']
            xincr = meta['xincr'] or 0.0
            xzero = meta['record_x0']
            n = int(codes.size)
            if n < 16:
                return self._fail('原始点数过少 (%d), 判失败' % n)
            if full:
                volts = ((codes.astype('f8') - yoff) * ym + yzero).astype('f4')
                step, nb = 1, n
                voltage = vmin = vmax = volts
            else:
                if max_points is None:
                    max_points = self._WF_DEFAULT_POINTS
                max_points = max(200, min(int(max_points), self._WF_MAX_POINTS_CAP))
                step = max(1, -(-n // max_points))
                nb = n // step
                blk = codes[:nb * step].reshape(nb, step)
                cmin = blk.min(axis=1).astype('f8')
                cmax = blk.max(axis=1).astype('f8')
                voltage = (((cmin + cmax) * 0.5 - yoff) * ym + yzero).round(6).tolist()
                vmin = ((cmin - yoff) * ym + yzero).round(6).tolist()
                vmax = ((cmax - yoff) * ym + yzero).round(6).tolist()
            dx = (xincr * step) if xincr > 0 else None
            # 桶中心起算 (与鼎阳同口径: x0 = 首桶中点时刻); step=1 时退化为首点时刻
            x0 = (xzero + xincr * (step - 1) / 2.0) if xincr > 0 else None
            out = {
                'channel': ch, 'points': int(nb),
                'voltage': voltage, 'vmin': vmin, 'vmax': vmax,
                'x0': x0, 'dx': dx,
                'raw_points': n, 'decim_step': int(step),
                'meta': meta,
            }
            return out
        except Exception as e:
            _te_debug('get_waveform_raw 异常: %s' % e)
            return self._fail('内部异常: %s' % e)

    def _meta(self, ch, rec_len, vdiv, position, tdiv_panel, acq_state, trace_state, pre, t0,
              transfer_points=None):
        """由**同步前导** pre 组装 meta (换算系数 + 时间轴 + 与鼎阳同名的四字段)。

        返回 dict; 前导缺失/YMULT=0 → 记 last_error 并返回 None (调用方判失败)。
        """
        if not pre or not pre.get('ymult'):
            self._fail('波形前导异常 (WAVFrm? 前导解析失败或 YMULT=0), 拒绝换算')
            return None
        ym, yoff, yzero = pre['ymult'], pre['yoff'], pre['yzero']
        xincr = pre.get('xincr') or 0.0
        xzero = pre.get('xzero') or 0.0
        pt_off = pre['pt_off']
        record_pt_off = pre.get('record_pt_off', pt_off)
        # 记录跨度/每格: 一律取**数据自身**口径 (XINCR×记录长度)。面板 TDIV 可能与
        # 已停采的记录不一致 (实测: 面板 4µs/div 而记录是 10M 点 × 0.4ns = 4ms),
        # 故只作诊断字段 timebase_panel。
        screen_time = (xincr * rec_len) if (xincr > 0 and rec_len) else None
        pieces = -(-int(transfer_points or rec_len) // self._WF_CHUNK_POINTS)
        was_running = acq_state == '1'
        return {
            'vdiv': vdiv,
            'timebase': (screen_time / 10.0) if screen_time else None,
            'timebase_panel': tdiv_panel,
            'sample_rate': (1.0 / xincr) if xincr > 0 else None,
            'mdepth': rec_len, 'screen_time': screen_time,
            'transfer_ms': int((time.time() - t0) * 1000),
            'code_scale': ym, 'yoff': yoff, 'yzero': yzero,
            'xincr': xincr, 'xzero': xzero, 'pt_off': pt_off,
            'record_pt_off': record_pt_off,
            'record_x0': xzero - record_pt_off * xincr, 'pt_fmt': pre.get('pt_fmt'),
            'rec_len': rec_len, 'channel_on': trace_state,
            'trace_state_before': trace_state, 'wfid': pre.get('wfid', ''),
            'position': position, 'scope': self.DEVICE_ID, 'model': self.model,
            # 与鼎阳同名的四字段 (前端/上层读得统一; 本仪器无深度写, 恒为跟随态)
            'depth_before': rec_len, 'depth_used': 'FOLLOW',
            'depth_restore_ok': True, 'was_running': was_running,
            'capture_consistency': ('single_window' if pieces == 1 else
                                    'running_multi_window' if was_running else 'stopped_multi_window'),
            'capture_note': ('RUN 状态下多窗逐片读取不保证同一次采集；可在面板停采后再存档'
                             if pieces > 1 and was_running else ''),
        }
