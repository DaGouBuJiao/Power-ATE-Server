"""Pure SH-X framing and readings; captured hardware uses high-order CRC."""
SHX_TPID = 0x85            # 帧头标识

CMD_CONNECT_NEW = 0x11     # 连接检测
CMD_READ_ALL_CH = 0x13     # 读取多通道温度


def modbus_crc16(data: bytes) -> int:
    """计算 CRC16 (Modbus 多项式 0xA001)。"""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def build_shx_frame(cmd: int, data: bytes = b"", crc_high_first: bool = True) -> bytes:
    """组装 SH-X 协议帧: [TPID][命令码][数据][CRC16]。
    CRC 默认高字节在前 (实测确认)。
    """
    frame = bytes([SHX_TPID, cmd]) + data
    c = modbus_crc16(frame)
    if crc_high_first:
        return frame + bytes([(c >> 8) & 0xFF, c & 0xFF])
    return frame + bytes([c & 0xFF, (c >> 8) & 0xFF])


def verify_shx_crc(data: bytes, crc_bytes: bytes, crc_high_first: bool = True) -> bool:
    """校验 SH-X 响应中的 CRC16 (CRC 默认高字节在前, 与 build_shx_frame 一致)。"""
    c = modbus_crc16(data)
    if crc_high_first:
        expected = bytes([(c >> 8) & 0xFF, c & 0xFF])
    else:
        expected = bytes([c & 0xFF, (c >> 8) & 0xFF])
    return crc_bytes == expected


def parse_temperatures(data):
    temperatures = []
    for index in range(0, len(data) - 1, 2):
        value = int.from_bytes(data[index:index + 2], 'big', signed=False)
        if value in (0x7777, 0x7FFF, 0x7F7F):
            temperatures.append(None)
        else:
            if value >= 0x8000:
                value -= 0x10000
            temperatures.append(value / 10.0)
    return temperatures
