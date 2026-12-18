"""USBTMC 帧构造纯函数（全库唯一帧源）

注: 原 USBTMCTransport 类经审计零实例化, 已作为死代码删除;
本模块仅保留被四驱动 import 的帧构造纯函数。

USBTMC 488.2 协议帧格式:
  DEV_DEP_MSG_OUT (主机→设备):
    [0] MsgID=0x01  [1] bTag  [2] ~bTag  [3] 0
    [4:8] TransferSize(LE)  [8:12] [EOM=1,0,0,0]  [12:] msg+pad
  REQUEST_DEV_DEP_MSG_IN (主机→设备):
    [0] MsgID=0x02  [1] bTag  [2] ~bTag  [3] 0
    [4:8] TransferSize(LE)  [8:12] [0,0,0,0]
  DEV_DEP_MSG_IN (设备→主机):
    [0:4] Header  [4:8] TransferSize(LE)  [8:12] Attrs  [12:] data
"""
import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class InMessage:
    payload: bytes
    eom: bool


def parse_in_message(data, expected_tag=None):
    """Decode a complete DEV_DEP_MSG_IN, rejecting truncated numeric payloads."""
    if len(data) < 12 or data[0] != 2 or data[1] == 0 or data[2] != (~data[1] & 0xFF):
        return None
    if expected_tag is not None and data[1] != expected_tag:
        return None
    size = struct.unpack('<I', data[4:8])[0]
    if len(data) < 12 + size:
        return None
    return InMessage(bytes(data[12:12 + size]), bool(data[8] & 1))


# ---- USBTMC 帧构造纯函数 (修复166续56 #33: 全库唯一帧源) ----
# it7324/chroma66205/sdm3065x/siglent_sds 曾各自手写同一段帧构造 (逐字节
# 相同), 下沉于此; 表达式与原四处分毫不差 (含补齐口径 len(h+msg)),
# 逐字节等价性由 tests/unit/test_usbtmc_frames.py 锁定。
def build_out_frame(btag, msg):
    """DEV_DEP_MSG_OUT: 头12B (MsgID=1, bTag, ~bTag, 0, len LE, EOM=1) + msg + 补零。"""
    h = bytes([1, btag, (~btag) & 0xFF, 0]) + struct.pack('<I', len(msg)) + bytes([1, 0, 0, 0])
    return h + msg + b'\x00' * ((4 - len(h + msg) % 4) % 4)


def build_in_request_frame(btag, size):
    """REQUEST_DEV_DEP_MSG_IN: 头12B (MsgID=2, bTag, ~bTag, 0, size LE, 0) — 无响应体。"""
    return bytes([2, btag, (~btag) & 0xFF, 0]) + struct.pack('<I', size) + bytes([0, 0, 0, 0])


def next_btag(btag):
    """bTag 循环递增 1..255 (跳 0, 四驱动原语义)。"""
    return (btag % 255) + 1
