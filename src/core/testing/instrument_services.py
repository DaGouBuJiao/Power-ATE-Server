"""Workflow-facing typed instrument operations, independent of HTTP services."""
from src.instruments.client import create_instrument_client, device_contract_for
from .commands import _TestStopped, _require_command_success
from .failures import remember_failure


class InstrumentServices:
    def _instrument_command(self, method, *args, energize=True, pd_voltage=False, **kwargs):
        """Return the legacy value after validating a declared typed contract."""
        if energize and not self.running:
            raise _TestStopped('Test has stopped')
        driver = getattr(method, '__self__', None)
        if device_contract_for(driver) is not None:
            result = create_instrument_client(driver).command(method.__name__, *args, **kwargs)
            if not result.ok:
                detail = result.message or ('设备返回False，未确认命令执行' if result.raw is False else
                                            '设备未返回符合命令合同的有效确认')
                reason = '%s failed (%s): %s' % (method.__name__, result.code.value, detail)
                remember_failure(self, 'instrument', reason)
                raise RuntimeError(reason)
            return result.raw
        # Protocol fakes and legacy integrations can remain untyped.
        try:
            return _require_command_success(method(*args, **kwargs), method.__name__, pd_voltage=pd_voltage)
        except _TestStopped:
            raise
        except Exception as error:
            remember_failure(self, 'instrument', '%s: %s' % (method.__name__, error))
            raise

    def _instrument_measure(self, method, *args, **kwargs):
        driver = getattr(method, '__self__', None)
        if device_contract_for(driver) is not None:
            result = create_instrument_client(driver).measure(method.__name__, *args, **kwargs)
            if not result.ok:
                detail = result.message or '设备未返回符合测量合同的有效读数'
                reason = '%s failed (%s): %s' % (method.__name__, result.code.value, detail)
                remember_failure(self, 'instrument', reason)
                raise RuntimeError(reason)
            return result.raw
        try:
            return method(*args, **kwargs)
        except _TestStopped:
            raise
        except Exception as error:
            remember_failure(self, 'instrument', '%s: %s' % (method.__name__, error))
            raise
