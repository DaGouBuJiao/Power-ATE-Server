"""OCP point orchestration and compatible output-voltage/recovery facades."""
import datetime

from src.core.ocp_logic import finite_voltage
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from .commands import _TestStopped
from .failures import clear_failure, failure_reason, remember_failure, report_failure
from .ocp_scan import OcpScanner, ScanFailure, ScanOptions, hint_key
from .single_io import (
    SupplySetup, check_running, clock, command, measure, outcome_fields,
    owned_measurements, point_deadline, wait,
)
from .single_plan import SinglePoint, build_single_plan, count, number


class OcpFlow:
    def _read_vout_load(self, retries=1):
        """Fresh typed load voltage only; a missing value never becomes zero."""
        retries = count(retries, '电压读取重试次数', 0, 10)
        with owned_measurements(self):
            for attempt in range(retries + 1):
                try:
                    vi = measure(self, self.load.read_vi)
                    value = finite_voltage(vi[0]) if isinstance(vi, (tuple, list)) and len(vi) >= 2 else None
                    if value is not None:
                        clear_failure(self, 'load_read')
                        return value
                    remember_failure(self, 'load_read', '电子负载read_vi返回无效有限非负电压: %r' % (vi,))
                except _TestStopped:
                    raise
                except TimeoutError:
                    raise
                except Exception as exc:
                    remember_failure(self, 'load_read', '电子负载read_vi失败: %s: %s' % (type(exc).__name__, exc))
                if attempt < retries:
                    wait(self, 0.05)
        return None

    def _wait_output_established(self, timeout, target_v=None, tag=''):
        """Two consecutive fresh in-range readings establish a recovered output."""
        timeout = number(timeout, '输出建立超时', positive=True)
        if target_v is not None:
            target_v = number(target_v, '目标输出电压', positive=True)
        started, previous, last, hits = clock(self).monotonic(), None, None, 0
        tolerance = max(target_v * 0.2, 0.5) if target_v is not None else None
        try:
            with point_deadline(self, timeout):
                while True:
                    value = self._read_vout_load(retries=0)
                    check_running(self)
                    last = finite_voltage(value)
                    valid = last is not None and last > 1
                    if valid and target_v is not None:
                        valid = abs(last - target_v) <= tolerance
                    if valid:
                        hits = hits + 1 if previous is not None and abs(last - previous) <= 0.3 else 1
                        previous = last
                        if hits >= 2:
                            clear_failure(self, 'output_established')
                            return True, last, clock(self).monotonic() - started
                    else:
                        previous, hits = None, 0
                    wait(self, 0.1)
        except _TestStopped:
            raise
        except TimeoutError:
            reason = '%s输出建立等待%.1fs超时: 目标=%sV，最后有效回读=%sV；%s' % (
                tag, timeout, target_v, last, failure_reason(self, 'load_read', '未获得两次连续稳定电压'))
            remember_failure(self, 'output_established', reason)
            return False, last, clock(self).monotonic() - started

    def _ocp_poll_vout_recover(self, v_no_load, recover_ratio=0.9, timeout=15):
        """Fail closed without a baseline; require two fresh recovery readings."""
        baseline = finite_voltage(v_no_load)
        if baseline is None or baseline <= 0:
            remember_failure(self, 'ocp_recover', '恢复判断缺少有效正空载电压基准')
            return False
        ratio = number(recover_ratio, '恢复电压比例', 0, 1, positive=True)
        timeout = number(timeout, '恢复等待超时', positive=True)
        target, hits, last = baseline * ratio, 0, None
        try:
            with point_deadline(self, timeout):
                while True:
                    last = finite_voltage(self._read_vout_load(retries=0))
                    check_running(self)
                    hits = hits + 1 if last is not None and last >= target else 0
                    if hits >= 2:
                        clear_failure(self, 'ocp_recover')
                        return True
                    wait(self, 0.2)
        except _TestStopped:
            raise
        except TimeoutError:
            remember_failure(self, 'ocp_recover', '输出恢复等待%.1fs超时: 目标>=%sV，最后回读=%sV；%s' %
                             (timeout, target, last, failure_reason(self, 'load_read', '电压未达到恢复阈值')))
            return False

    def _ocp_recover_pd(self, pdv):
        with owned_measurements(self):
            return OcpFlow._ocp_recover_pd_owned(self, pdv)

    def _ocp_recover_pd_owned(self, pdv):
        """Reconnect through the connection owner and force typed negotiation.

        Driver internals own serial probing and cache invalidation. This facade
        never writes a raw serial port or edits the driver's negotiation state.
        """
        run_id = getattr(self, '_run_id', None)
        _elog('[OCP-PD] OCP触发后恢复PD: target=%sV' % pdv, run_id=run_id)
        try:
            command(self, self.load.set_output, False, energize=False)
            command(self, self.load.set_current, 0, energize=False)
            _elog('[OCP-PD] 负载已关闭并归零', run_id=run_id)
            check_running(self)
            # Reconnecting may reset the driver's current protocol to PD.
            # Capture the requested protocol before handing off the connection.
            cfg = getattr(self, '_ocp_active_config', None) or {
                'use_pd': True, 'fast_charge_protocol': getattr(self.pd, '_current_protocol', 'pd') or 'pd'}
            ok, info = self._reconnect_test_device('KM003C', self.pd)
            check_running(self)
            if ok is not True:
                raise RuntimeError('KM003C重连失败: %s' % info)
            _elog('[OCP-PD] KM003C重连成功', run_id=run_id)
            point = getattr(self, '_ocp_active_point', None)
            if point is None:
                rated = number(cfg.get('rated_current', 3), '恢复协商额定电流', positive=True)
                point = SinglePoint(1, 0, None, None, number(pdv, '恢复快充电压', positive=True), rated_current=rated)
            setup = SupplySetup(self, cfg)
            setup.connect_protocol()
            setup.negotiate(point)
            ok, _, _ = self._wait_output_established(
                timeout=cfg.get('recover_timeout', 15), target_v=pdv, tag='[OCP-PD] ')
            if ok is not True:
                raise RuntimeError(failure_reason(self, 'output_established', '快充恢复后输出电压未建立'))
            clear_failure(self, 'ocp_recover')
            _elog('[OCP-PD] 重新协商%sV成功并验证输出' % pdv, run_id=run_id)
            return True
        except _TestStopped:
            raise
        except Exception as exc:
            reason = '快充恢复失败: %s: %s' % (type(exc).__name__, exc)
            remember_failure(self, 'ocp_recover', reason)
            _elog('[OCP-PD] %s' % reason, run_id=run_id)
            return False

    def _ocp_test_loop(self, cfg):
        """Stable ordered points; count only final failures, never transient retries."""
        owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'ocp-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            owns_run_id = True
        errors = 0
        use_pd = bool(cfg.get('use_pd')) if isinstance(cfg, dict) else False
        previous_point = getattr(self, '_ocp_active_point', None)
        previous_config = getattr(self, '_ocp_active_config', None)
        try:
            for label, device in (('AC源', self.ac), ('电子负载', self.load)):
                if not getattr(device, '_connected', False):
                    report_failure(self, '仪器未连接', '%s未连接，请先连接仪器后再启动测试' % label)
                    errors += 1
                    return
            plan = build_single_plan('ocp', cfg)
            options = ScanOptions.from_config(cfg)
            self._emit('progress', 0, len(plan))
            with owned_measurements(self):
                setup = SupplySetup(self, cfg)
                setup.connect_protocol()
                self._ocp_active_config = cfg
                hints = {}  # Never shared with another test run or persisted.
                for point in plan:
                    check_running(self)
                    self._ocp_active_point = point
                    started, attempts, final_reason, scanner = clock(self).monotonic(), [], None, None
                    setup_seconds = 0.0
                    retry_recovered = False
                    earlier_timings = {}
                    terminal = False
                    for attempt in range(options.max_retries):
                        check_running(self)
                        if scanner is not None:
                            for key, value in scanner.timings.items():
                                earlier_timings[key] = earlier_timings.get(key, 0) + value
                        key = hint_key(point, cfg)
                        scanner = OcpScanner(self, point, options, cfg,
                                             hint=hints.get(key) if attempt == 0 else None)
                        try:
                            setup_started = clock(self).monotonic()
                            try:
                                setup.prepare(point, force=attempt > 0 and not retry_recovered)
                            finally:
                                setup_seconds += clock(self).monotonic() - setup_started
                            self._emit('status', '%s 额定%sA，粗扫%sA/精扫%sA，第%d/%d次尝试' % (
                                point.context, point.rated_current, options.coarse_step,
                                options.fine_step, attempt + 1, options.max_retries))
                            scanner.run()
                            command(self, self.load.set_output, False, energize=False)
                            command(self, self.load.set_current, 0, energize=False)
                            final_reason = None
                            break
                        except _TestStopped:
                            raise
                        except Exception as exc:
                            hints.pop(key, None)
                            final_reason = '%s: %s: %s' % (point.context, type(exc).__name__, exc)
                            try:
                                command(self, self.load.set_output, False, energize=False)
                                command(self, self.load.set_current, 0, energize=False)
                            except Exception as off_error:
                                final_reason += '；负载关断/归零失败: %s' % off_error
                                terminal = True
                            if scanner.recover_ok is False:
                                terminal = True
                            retryable = not isinstance(exc, ScanFailure) or exc.retryable
                            if terminal or not retryable or attempt + 1 >= options.max_retries:
                                break
                            # A new attempt may load only after the previous trip
                            # or uncertain measurement has demonstrably recovered.
                            if scanner.baseline is not None:
                                try:
                                    scanner.recover()
                                    retry_recovered = True
                                except _TestStopped:
                                    raise
                                except Exception as recovery_error:
                                    final_reason += '；重试前恢复失败: %s' % recovery_error
                                    terminal = True
                                    break
                            attempts.append(final_reason)
                            self._emit('status', '%s；恢复通过后重试，保留同一点号' % final_reason)
                    check_running(self)
                    record = outcome_fields(point, attempts, started, self)
                    record.update(scanner.fields())
                    record['timing_s'] = {key: round(value + earlier_timings.get(key, 0), 3)
                                          for key, value in scanner.timings.items()}
                    record['timing_s']['setup'] = round(setup_seconds, 3)
                    valid = final_reason is None
                    if valid:
                        hints[key] = scanner.search_hint()
                    record.update({'valid': valid, 'confirmed': valid,
                                   'failure_reason': final_reason, 'quality_reason': final_reason})
                    if not valid:
                        # Keep diagnostic trigger samples; an invalid result is
                        # never exported as a confirmed protection voltage.
                        record['ocp_voltage'] = None
                        errors += 1
                        report_failure(self, '过流点测试失败', final_reason)
                    self._emit('ocp_data', record)
                    self._emit('progress', point.n, len(plan))
                    if terminal:
                        break
        except _TestStopped:
            pass  # A cancelled acquisition publishes no partial point.
        except Exception as exc:
            errors += 1
            report_failure(self, '过流点测试异常终止', '%s: %s' % (type(exc).__name__, exc))
        finally:
            self._ocp_active_point = previous_point
            self._ocp_active_config = previous_config
            try:
                self._test_cleanup(use_pd, errors, reset_ocp=True)
            finally:
                if owns_run_id:
                    clear_run_id()
