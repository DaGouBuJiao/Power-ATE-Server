"""Portable waveforms; no instrument access or archive path assumptions."""
from copy import deepcopy
import json
from tempfile import SpooledTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

MAX_PORTABLE_BYTES = 256 * 1024 * 1024


def build_waveform_file(payload, read_raw):
    record = deepcopy(payload)
    channels = record.get('channels')
    if not isinstance(channels, dict) or not channels or set(channels) - {'1', '2', '3', '4'}:
        raise ValueError('备份没有有效通道')
    total = 0
    for ch in channels.values():
        if ch.get('bin'):
            points = ch.get('points')
            if isinstance(points, bool) or not isinstance(points, int) or points < 1:
                raise ValueError('原始波形点数无效')
            total += points * 2
    if total > MAX_PORTABLE_BYTES:
        raise ValueError('完整波形超过 256 MB，请分通道保存较小记录')
    output = SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    try:
        with ZipFile(output, 'w', ZIP_DEFLATED, compresslevel=1, allowZip64=True) as archive:
            for key, ch in channels.items():
                if not ch.get('bin'):
                    continue
                with archive.open('C%s.bin' % key, 'w') as target:
                    for start in range(0, ch['points'], 2_000_000):
                        count = min(2_000_000, ch['points'] - start)
                        raw = read_raw(key, start, count)
                        if len(raw) != count * 2:
                            raise ValueError('C%s 原始波形不完整，未生成文件' % key)
                        target.write(raw)
                ch['bin'] = 'C%s.bin' % key
            metadata = json.dumps(record, ensure_ascii=False, allow_nan=False).encode('utf-8')
            if total + len(metadata) > MAX_PORTABLE_BYTES:
                raise ValueError('完整波形超过 256 MB')
            archive.writestr('waveform.json', metadata)
        output.seek(0)
        return output
    except BaseException:
        output.close()
        raise
