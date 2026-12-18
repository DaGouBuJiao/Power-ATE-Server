"""One verified load release and staged, bounded protocol recovery per trip."""
from dataclasses import replace

from src.core.ocp_logic import finite_voltage, pd_voltage_matches
from src.utils.logger import log
from .commands import _TestStopped, _run_pd_negotiation
from .failures import clear_failure
from .ocp_scan import ScanFailure, voltage_batch
from .single_io import SupplySetup, check_running, clock, command, measure, point_deadline


def recover_output(engine, point, options, cfg, baseline):
    """Reuse only fresh voltage + a responsive current protocol session.

    All stages run under the caller's single instrument owner. No driver cache
    is edited; SPR/EPR negotiation continues through the existing supply policy.
    A shared deadline bounds all recovery attempts, not just each voltage gate.
    """
    if finite_voltage(baseline) is None or baseline <= 0:
        raise ScanFailure('恢复判断缺少有效正空载电压基准', retryable=False)
    started = clock(engine).monotonic()
    trace = []
    # Legacy one-sample scan settings must not weaken recovery evidence.
    recovery_options = replace(options, voltage_samples=max(3, options.voltage_samples))
    sample_budget = (recovery_options.voltage_samples - 1) * options.sample_interval_s + .1
    command(engine, engine.load.set_output, False, energize=False)
    command(engine, engine.load.set_current, 0, energize=False)
    check_running(engine)

    def gate(seconds):
        remaining = options.recover_timeout - (clock(engine).monotonic() - started)
        budget = min(seconds, remaining)
        if budget <= 0:
            raise ScanFailure('过流保护后输出恢复等待超时', retryable=False)
        return voltage_batch(engine, replace(recovery_options, measurement_timeout_s=budget),
                             minimum=max(1.0, baseline * .9), target=point.pd_v,
                             max_spread=.3)

    def done(batch, stage):
        clear_failure(engine, 'ocp_recover')
        elapsed = round(clock(engine).monotonic() - started, 3)
        log('[OCP恢复] %s %.3fs' % (stage, elapsed), run_id=getattr(engine, '_run_id', None))
        return batch, {'method': stage, 'elapsed_s': elapsed, 'attempt_errors': trace}

    try:
        with point_deadline(engine, options.recover_timeout):
            if not cfg.get('use_pd'):
                return done(gate(options.recover_timeout), 'output_recovered')
            protocol = cfg.get('fast_charge_protocol', 'pd') or 'pd'
            same_protocol = (getattr(engine.pd, '_connected', False)
                             and getattr(engine.pd, '_current_protocol', None) == protocol)
            spr_request = same_protocol and protocol == 'pd' and point.pd_v <= 20
            # On SPR a genuine PDO request itself supplies the live serial ACK.
            # required_current bypasses voltage-cache hits; fresh load voltage
            # still proves recovery. No separate status round-trip is needed.
            if spr_request:
                try:
                    mv, error = _run_pd_negotiation(engine, engine.pd.set_voltage,
                        point.pd_v, required_current=point.rated_current, request_retries=0)
                    check_running(engine)
                    if error or not pd_voltage_matches(mv / 1000, point.pd_v):
                        raise RuntimeError('原协议请求电压失败: %s' % (error or mv))
                    return done(gate(max(sample_budget, min(3, options.recover_timeout / 3))),
                                'contract_requested')
                except _TestStopped:
                    raise
                except Exception as exc:
                    trace.append('contract: %s' % exc)
                    check_running(engine)
            # Other protocols keep their existing live-status reuse path and
            # original supply/EPR escalation policy.
            status = getattr(engine.pd, 'get_status', None)
            if not spr_request and same_protocol and callable(status):
                try:
                    result = measure(engine, status)
                    mv = finite_voltage(result[0]) if isinstance(result, (tuple, list)) and len(result) == 3 else None
                    serial_ready = mv is not None and not result[2]
                    if not serial_ready or not pd_voltage_matches(mv / 1000, point.pd_v):
                        raise RuntimeError('协议实时电压未恢复到请求档位')
                    return done(gate(max(sample_budget, min(1.5, options.recover_timeout / 3))), 'session_reused')
                except _TestStopped:
                    raise
                except Exception as exc:
                    trace.append('session: %s' % exc)
                    check_running(engine)
            setup = SupplySetup(engine, cfg)
            for reconnect in (False, True):
                stage = 'reconnected' if reconnect else 'renegotiated'
                try:
                    if reconnect:
                        ok, info = engine._reconnect_test_device('KM003C', engine.pd)
                        check_running(engine)
                        if ok is not True:
                            raise RuntimeError('KM003C重连失败: %s' % info)
                    setup.connect_protocol()
                    setup.negotiate(point)
                    check_running(engine)
                    # Leave time for the full reconnect fallback if the current
                    # session acknowledged a request but output never followed.
                    return done(gate(options.recover_timeout if reconnect else
                                     max(sample_budget, min(3, options.recover_timeout / 3))), stage)
                except _TestStopped:
                    raise
                except Exception as exc:
                    trace.append('%s: %s' % (stage, exc))
                    check_running(engine)
            raise ScanFailure('快充恢复失败: ' + '；'.join(trace), retryable=False)
    except _TestStopped:
        raise
    except (TimeoutError, ScanFailure) as exc:
        raise ScanFailure('过流保护后输出恢复等待失败: %s%s' %
                          (exc, '；' + '；'.join(trace) if trace else ''), retryable=False) from exc
