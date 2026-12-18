"""Test-record timestamps use Beijing time independently of the host timezone."""
from datetime import datetime, timedelta, timezone
import math
import time


BEIJING = timezone(timedelta(hours=8))


def record_time_fields(full=False, epoch=None):
    """Keep display time and its absolute instant from the same clock sample."""
    instant = time.time() if epoch is None else epoch
    if isinstance(instant, bool) or not isinstance(instant, (int, float)) or not math.isfinite(instant):
        raise ValueError('Record epoch must be finite Unix seconds')
    # Arithmetic also supports pre-1970 instants on Windows, whose libc-backed
    # fromtimestamp rejects negative values. Display metadata must not abort a
    # test when its wall clock is adjusted; measurement deadlines are monotonic.
    value = (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=instant)).astimezone(BEIJING)
    return {'timestamp': value.strftime('%Y-%m-%d %H:%M:%S' if full else '%H:%M:%S'),
            'timestamp_epoch': instant}


def record_for_display(record):
    """Prefer an absolute record instant without changing stored measurements.

    Legacy clock-only strings carry no date or timezone. Keep them verbatim
    rather than shifting a historical measurement by an assumed offset.
    """
    if not isinstance(record, dict):
        return record
    result = dict(record)
    epoch = record.get('timestamp_epoch')
    full = isinstance(record.get('ts'), str) or (
        isinstance(record.get('timestamp'), str) and len(record['timestamp']) > 8)
    try:
        fields = record_time_fields(full=full, epoch=epoch) if epoch is not None else None
    except (ValueError, TypeError, OverflowError, OSError):
        fields = None
    if fields is not None:
        if isinstance(record.get('ts'), str):
            result['ts'] = fields['timestamp']
        if 'timestamp' in record or 'ts' not in record:
            result['timestamp'] = fields['timestamp']
    return result


def _test_instant(epoch, stamp):
    if isinstance(epoch, (int, float)) and not isinstance(epoch, bool) and math.isfinite(epoch):
        try:
            return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=epoch)
        except OverflowError:
            pass
    if isinstance(stamp, str) and len(stamp.strip()) > 10:
        try:
            value = datetime.fromisoformat(stamp.strip().replace('Z', '+00:00'))
            return value if value.tzinfo is not None else value.replace(tzinfo=BEIJING)
        except ValueError:
            pass
    return None


def xlsx_test_stamp(records, archive=None):
    """Use the latest measurement, then the archive date for clock-only data."""
    latest = None
    for row in records:
        instant = _test_instant(row.get('timestamp_epoch'), row.get('ts')) or _test_instant(None, row.get('timestamp'))
        if instant is not None and (latest is None or instant > latest):
            latest = instant
    if latest is None and archive is not None:
        latest = _test_instant(archive.get('ts'), archive.get('timestamp'))
    return (latest or datetime.now(BEIJING)).astimezone(BEIJING).strftime('%Y%m%d%H%M')
