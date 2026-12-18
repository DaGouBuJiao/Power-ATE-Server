"""Display archive times consistently without rewriting historical backups."""
from datetime import datetime, timedelta, timezone
from .record_time import record_for_display


_BEIJING = timezone(timedelta(hours=8))


def backup_for_display(archive):
    """Use the archive's absolute instant for the existing Chinese display field.

    Archives have always stored ``ts`` as Unix seconds, while the old
    ``timestamp`` string used the machine's unspecified local timezone. Prefer
    the former, including zero. An explicitly zoned ISO string is a usable
    fallback; a legacy unzoned string has no recoverable timezone and is kept.
    Record display fields with an absolute epoch also use Beijing time. The
    stored archive and unzoned historical clock-only strings remain untouched.
    """
    if not isinstance(archive, dict):
        return archive
    instant = None
    seconds = archive.get('ts')
    if isinstance(seconds, (int, float)) and not isinstance(seconds, bool):
        try:
            instant = datetime.fromtimestamp(seconds, timezone.utc)
        except (OverflowError, OSError, ValueError):
            pass
    if instant is None:
        stamp = archive.get('timestamp')
        if isinstance(stamp, str):
            try:
                parsed = datetime.fromisoformat(stamp.strip().replace('Z', '+00:00'))
                if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                    instant = parsed
            except (OverflowError, ValueError):
                pass
    response = dict(archive)
    if isinstance(archive.get('records'), list):
        response['records'] = [record_for_display(record) for record in archive['records']]
    if instant is not None:
        try:
            response['timestamp'] = instant.astimezone(_BEIJING).strftime('%Y-%m-%d %H:%M:%S')
        except (OverflowError, ValueError):
            pass
    return response
