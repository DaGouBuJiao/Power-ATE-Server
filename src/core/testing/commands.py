"""Command acknowledgement and cancellation boundary."""
import math
import inspect

class _TestStopped(RuntimeError):
    """An interrupted test may still turn outputs off, but cannot enable them."""

def _require_command_success(result, label, pd_voltage=False):
    """Check the drivers' explicit failure contracts; legacy None means no ACK API."""
    failed = result is False
    if isinstance(result, str) and result in ('ERROR', 'TIMEOUT'):
        failed = True
    detail = ''
    if isinstance(result, tuple):
        if not result:
            failed = True
        elif pd_voltage:
            detail = str(result[1]) if len(result) > 1 and result[1] else ''
            value = result[0]
            failed = bool(detail) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0
        else:
            failed = result[0] is False or result[0] is None
            if failed and len(result) > 1:
                detail = str(result[1] or '')
    if failed:
        raise RuntimeError('%s 失败%s' % (label, ': ' + detail if detail else ''))
    return result

def _run_test_command(engine, command, *args, energize=True, pd_voltage=False, **kwargs):
    if energize and not getattr(engine, 'running', True):
        raise _TestStopped('测试已停止')
    boundary = (getattr(engine, '_instrument_command')
                if inspect.getattr_static(engine, '_instrument_command', None) is not None else None)
    if callable(boundary):
        return boundary(command, *args, energize=energize, pd_voltage=pd_voltage, **kwargs)
    result = command(*args, **kwargs)
    return _require_command_success(result, getattr(command, '__name__', '仪器命令'), pd_voltage=pd_voltage)


def _run_test_measure(engine, method, *args, **kwargs):
    boundary = (getattr(engine, '_instrument_measure')
                if inspect.getattr_static(engine, '_instrument_measure', None) is not None else None)
    return boundary(method, *args, **kwargs) if callable(boundary) else method(*args, **kwargs)


def _run_pd_negotiation(engine, command, *args, **kwargs):
    """A recovery strategy owns retries, so negotiation failure remains a value."""
    if not getattr(engine, 'running', True):
        raise _TestStopped('Test stopped before PD negotiation')
    from src.instruments.client import create_instrument_client, device_contract_for
    driver = getattr(command, '__self__', None)
    if device_contract_for(driver) is not None:
        result = create_instrument_client(driver).command(command.__name__, *args, **kwargs)
        raw = result.raw
        if not result.ok:
            return 0, str(raw[1] if isinstance(raw, tuple) and len(raw) > 1 and raw[1] else result.message)
    else:
        raw = command(*args, **kwargs)
    try:
        _require_command_success(raw, command.__name__, pd_voltage=True)
    except RuntimeError as exc:
        detail = raw[1] if isinstance(raw, tuple) and len(raw) > 1 and raw[1] else str(exc)
        return 0, str(detail)
    return raw[:2]
