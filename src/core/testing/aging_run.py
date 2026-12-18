"""Owned aging acquisition, workload and cooling orchestration."""
from src.utils.record_time import record_time_fields
from dataclasses import dataclass

from .aging_sampling import (CoolingWindow, LoadWatchdog, SampleSchedule,
                             finite, load_quality, temperature_sample, unloaded_quality)
from .commands import _TestStopped
from .failures import ReportedFailure
from .single_io import (SupplySetup, check_running, clock, command, measure,
                        owned_measurements, point_deadline, wait)
from .single_plan import build_single_plan, count, number
from src.utils.logger import log as _elog


@dataclass(frozen=True)
class AgingOptions:
    names: tuple
    enabled: tuple
    duration: float
    interval: float
    baud: int
    load_watchdog: int
    verify_timeout: float
    tolerance: float
    missing_limit: int
    retries: int
    measurement_timeout: float
    sample_interval: float
    cool_enabled: bool
    cool_mode: str
    cool_seconds: float
    cool_threshold: float
    cool_hold: float
    cool_maximum: float

    @classmethod
    def from_config(cls, cfg):
        names = cfg.get('channel_names', ['CH%d' % (i + 1) for i in range(8)])
        if not isinstance(names, (list, tuple)) or not 1 <= len(names) <= 8 or any(
                not isinstance(name, str) or not name.strip() or len(name) > 80 for name in names):
            raise ValueError('温度通道名称需为1至8项非空文本')
        enabled = cfg.get('channel_enabled', [True] * len(names))
        if not isinstance(enabled, (list, tuple)) or len(enabled) != len(names) or any(
                type(value) is not bool for value in enabled) or not any(enabled):
            raise ValueError('温度通道使能需与名称对应，且至少启用一个通道')
        legacy_seconds = number(cfg.get('cool_sec', 0), '冷却时长', 0, 86400) if 'cool_enabled' not in cfg else 0
        cool_enabled = cfg.get('cool_enabled', legacy_seconds > 0)
        if type(cool_enabled) is not bool:
            raise ValueError('cool_enabled必须为布尔值')
        cool_mode = cfg.get('cool_mode', 'simple')
        if cool_enabled and cool_mode not in ('simple', 'strict'):
            raise ValueError('冷却模式必须为simple或strict')
        if not cool_enabled and cool_mode not in ('simple', 'strict'):
            cool_mode = 'simple'
        cool_seconds, cool_threshold, cool_hold, cool_maximum = 900.0, 35.0, 600.0, 3600.0
        if cool_enabled and cool_mode == 'simple':
            cool_seconds = number(cfg.get('cool_sec', 900), '冷却时长', 0, 86400) or 900.0
        elif cool_enabled:
            cool_threshold = number(cfg.get('cool_temp_c', 35), '冷却温度', -50, 150)
            cool_hold = number(cfg.get('cool_hold_sec', 600), '低温保持时长', 0, 3600)
            cool_maximum = number(cfg.get('cool_max_sec', 3600), '冷却最长时限', 1, 86400)
        return cls(tuple(names), tuple(enabled),
                   # Zero-duration temperature-only calls retain the run-id handoff boundary.
                   number(cfg.get('duration_sec', 7200), '老化时长', 0, 86400),
                   number(cfg.get('interval_sec', 1), '采样间隔', 0.2, 60),
                   count(cfg.get('baud', 2400), '温度仪波特率', 1200, 115200),
                   count(cfg.get('load_watchdog_n', 60), '负载看门狗拍数', 0, 3600),
                   number(cfg.get('load_verify_timeout', 10), '带载验证时限', 1, 60),
                   number(cfg.get('load_tolerance_pct', 10), '负载电流容差', 1, 30),
                   count(cfg.get('missing_sample_limit', 5), '温度连续缺值拍数', 1, 60),
                   count(cfg.get('max_retries', 3), '重连次数', 1, 5),
                   number(cfg.get('measurement_timeout_s', 12), '采集时限', 2, 60),
                   number(cfg.get('sample_interval_s', 0.2), '验证采样间隔', 0.05, 2),
                   cool_enabled, cool_mode, cool_seconds,
                   cool_threshold, cool_hold, cool_maximum)


def read_load(engine, timeout=12):
    load = getattr(engine, 'load', None)
    reader = getattr(load, 'read_vi', None)
    if not callable(reader) or not getattr(load, '_connected', True):
        return None, '负载回读不通: 未连接或无电压/电流回读能力'
    try:
        with point_deadline(engine, timeout):
            return measure(engine, reader), ''
    except _TestStopped:
        raise
    except Exception as exc:
        return None, '负载回读不通: %s' % exc


def verify_loaded(engine, current, timeout=10, *, tolerance_pct=10,
                  target_voltage=None, sample_interval=0.2, source_off=False):
    last_reason, consecutive = '负载回读不通: 无有效电压/电流', 0
    deadline = clock(engine).monotonic() + timeout
    try:
        with point_deadline(engine, timeout):
            while True:
                raw, read_reason = read_load(engine, timeout)
                _, _, reason = load_quality(raw, current, tolerance_pct,
                                            target_voltage=target_voltage, source_off=source_off)
                last_reason = read_reason or reason
                consecutive = consecutive + 1 if not last_reason else 0
                if consecutive >= 2:
                    return True, None
                remaining = deadline - clock(engine).monotonic()
                if remaining <= 1e-9:
                    return False, last_reason + '；带载验证超时'
                wait(engine, min(sample_interval, remaining))
    except _TestStopped:
        raise
    except TimeoutError:
        return False, last_reason + '；带载验证超时'


def verify_unloaded(engine, previous_current, timeout=10, *, tolerance_pct=10,
                    sample_interval=0.2):
    last_reason, consecutive = '冷却卸载无法确认: 无有效电压/电流', 0
    deadline = clock(engine).monotonic() + timeout
    try:
        with point_deadline(engine, timeout):
            while True:
                raw, read_reason = read_load(engine, timeout)
                _, _, reason = unloaded_quality(raw, previous_current, tolerance_pct)
                last_reason = read_reason or reason
                consecutive = consecutive + 1 if not last_reason else 0
                if consecutive >= 2:
                    return True, None
                remaining = deadline - clock(engine).monotonic()
                if remaining <= 1e-9:
                    return False, last_reason + '；卸载验证超时'
                wait(engine, min(sample_interval, remaining))
    except _TestStopped:
        raise
    except TimeoutError:
        return False, last_reason + '；卸载验证超时'


class AgingRun:
    def __init__(self, engine, cfg):
        self.engine, self.cfg = engine, cfg
        self.options = AgingOptions.from_config(cfg)
        self.points = build_single_plan('aging', cfg)
        self.sample_count = 0
        self.errors = 0
        self.missing_count = 0
        self.reconnect_attempts = 0
        self.missing_reported = False
        self.temp_ok = False
        self.temp_reason = ''
        self.temp_sample_reason = ''
        self.temp_failure = ''
        self.final_failure_reason = ''
        self.clock = clock(engine)
        self.started = self.clock.monotonic()
        self.total = len(self.points) * self.options.duration + max(0, len(self.points) - 1) * (
            self.options.cool_maximum if self.options.cool_mode == 'strict' else self.options.cool_seconds
        ) * self.options.cool_enabled

    def error(self, title, reason):
        self.errors += 1
        self.engine._emit('error', title, reason)
        _elog('[老化] %s: %s' % (title, reason))

    def connect_meter(self, *, reconnect=False, force=False):
        check_running(self.engine)
        try:
            with point_deadline(self.engine, self.options.measurement_timeout):
                ok, info = self.engine._aging_connect_meter(force=reconnect or force)
                if not ok:
                    raise RuntimeError(str(info))
                check_running(self.engine)
                self.temp_ok, self.temp_reason = True, ''
                self.engine._emit('status', '[老化温度] %s连接成功: %s' % ('重' if reconnect else '', info))
                if not reconnect:
                    detector = getattr(self.engine.temp_meter, 'connect_device', None)
                    if callable(detector):
                        try:
                            measure(self.engine, detector)
                        except _TestStopped:
                            raise
                        except Exception as exc:
                            self.engine._emit('status', '[老化温度] 设备检测未确认，继续有效性检查: %s' % exc)
                _elog('[老化] 重连成功' if reconnect else '[老化] SH-X连接成功')
        except _TestStopped:
            raise
        except Exception as exc:
            self.temp_ok = False
            self.temp_reason = '温度仪%s连接失败: %s' % ('重' if reconnect else '', exc)
            self.engine._emit('status', '[老化温度] %s，温度采样降级' % self.temp_reason)
            _elog('[老化] 重连失败: %s' % exc if reconnect else '[老化] SH-X 连接失败: %s' % exc)

    def temperatures(self):
        raw = None
        if self.temp_ok:
            try:
                with point_deadline(self.engine, self.options.measurement_timeout):
                    raw = measure(self.engine, self.engine.temp_meter.read_temperatures)
            except _TestStopped:
                raise
            except Exception as exc:
                self.temp_reason = '温度读取失败: %s' % exc
                _elog('[老化] 读取失败: %s' % exc)
        sample = temperature_sample(raw, self.options.enabled, self.options.names)
        if sample.complete:
            self.missing_count = self.reconnect_attempts = 0
            self.missing_reported = False
            self.temp_reason = ''
            self.temp_sample_reason = self.temp_failure = ''
        else:
            self.missing_count += 1
            self.temp_reason = self.temp_reason or '温度通道缺值: %s' % '、'.join(sample.missing)
            # A successful reconnect does not repair the sample just acquired.
            self.temp_sample_reason = self.temp_reason
            if self.missing_count % self.options.missing_limit == 0:
                if self.reconnect_attempts < self.options.retries:
                    self.reconnect_attempts += 1
                    self.engine._emit('status', '[老化温度] 连续%d拍缺值，第%d/%d次重连' % (
                        self.missing_count, self.reconnect_attempts, self.options.retries))
                    _elog('[老化] 连续%d次失败, 触发重连' % self.missing_count)
                    self.connect_meter(reconnect=True)
                elif not self.missing_reported:
                    self.missing_reported = True
                    self.temp_failure = '%s；%d次重连后仍缺少有效温度，继续记录V/I并标记降级' % (
                        self.temp_sample_reason, self.options.retries)
                    self.error('老化温度持续缺值', self.temp_failure)
        return sample

    def prepare(self, point, supply):
        if point.ac_v is None:
            return False
        supply.prepare(point, force=True)
        if point.ac_v > 0:
            command(self.engine, self.engine.load.set_current, point.current)
            command(self.engine, self.engine.load.set_output, True)
        else:
            command(self.engine, self.engine.load.set_current, 0, energize=False)
            command(self.engine, self.engine.load.set_output, False, energize=False)
        ok, reason = verify_loaded(
            self.engine, point.current, self.options.verify_timeout,
            tolerance_pct=self.options.tolerance, target_voltage=point.pd_v,
            sample_interval=self.options.sample_interval, source_off=point.ac_v == 0)
        if not ok:
            raise RuntimeError('%s %s' % (point.context, reason))
        return True

    def cooldown(self, point, timeout, *, deadline=None):
        # Attempt each OFF independently; any failed acknowledgement blocks the next point.
        failures = []
        for method, args, label in (
                (self.engine.load.set_current, (0,), '负载归零'),
                (self.engine.load.set_output, (False,), '负载关断'),
                (self.engine.ac.set_output, (False,), 'AC关断')):
            try:
                command(self.engine, method, *args, energize=False)
            except Exception as exc:
                failures.append('%s: %s' % (label, exc))
        if failures:
            raise RuntimeError('冷却输出关断失败: ' + '；'.join(failures))
        if deadline is not None:
            remaining = deadline - self.clock.monotonic()
            if remaining <= 1e-9:
                raise RuntimeError('%s 冷却时限已耗尽，未取得实际卸载验证' % point.context)
            timeout = min(timeout, remaining)
        ok, reason = verify_unloaded(self.engine, point.current, timeout,
                                     tolerance_pct=self.options.tolerance,
                                     sample_interval=self.options.sample_interval)
        if not ok:
            raise RuntimeError('%s 冷却卸载验证失败: %s' % (point.context, reason))
        self.engine._emit('status', '[老化] 冷却关断命令已确认，负载实际电流已验证卸载，继续温度采样')

    def segment(self, point, duration, stage, *, loaded=False, cooling=None, started=None):
        schedule = SampleSchedule(self.clock.monotonic(), self.options.interval)
        segment_started = schedule.start if started is None else started
        end = segment_started + duration
        watchdog = LoadWatchdog(self.options.load_watchdog)
        gap_before = 0
        effective_samples = 0
        while self.clock.monotonic() < end - 1e-9:
            check_running(self.engine)
            now = self.clock.monotonic()
            if now + 1e-9 < schedule.deadline:
                wait(self.engine, min(schedule.deadline, end) - now)
                continue
            sample_started = self.clock.monotonic()
            try:
                # Temperature and load share one remaining segment budget. A
                # late temperature result cannot start a second bounded query.
                remaining = end - sample_started
                with point_deadline(self.engine, min(self.options.measurement_timeout, remaining)):
                    temps = self.temperatures()
                    check_running(self.engine)
                    raw, read_reason = read_load(self.engine, min(self.options.measurement_timeout, remaining))
                    check_running(self.engine)
            except TimeoutError:
                if self.clock.monotonic() >= end - 1e-9:
                    break
                raise RuntimeError('%s %s单次温度/V-I采集超过%s秒硬时限' % (
                    point.context, stage, self.options.measurement_timeout)) from None
            if self.clock.monotonic() >= end - 1e-9:
                break
            if loaded:
                voltage, current, load_reason = load_quality(
                    raw, point.current, self.options.tolerance,
                    target_voltage=point.pd_v, source_off=point.ac_v == 0)
                load_reason = read_reason or load_reason
            elif stage == 'cool':
                voltage, current, load_reason = unloaded_quality(raw, point.current, self.options.tolerance)
                load_reason = read_reason or load_reason
            else:
                voltage = finite(raw[0]) if isinstance(raw, (tuple, list)) and len(raw) >= 2 else None
                current = finite(raw[1]) if isinstance(raw, (tuple, list)) and len(raw) >= 2 else None
                load_reason = ''
            acquired = self.clock.monotonic()
            missed_now = schedule.finish(acquired)
            effective_samples += int(temps.coverage > 0)
            # A hole in sampling cannot count towards continuous temperature coverage.
            cooling_done = cooling.update(temps, acquired - segment_started,
                                          missed=bool(missed_now)) if cooling else False
            terminal_dropout = loaded and watchdog.update(load_reason)
            cooling_dropout = stage == 'cool' and bool(load_reason)
            self.sample_count += 1
            quality = []
            if not temps.complete:
                quality.append(self.temp_sample_reason)
            if load_reason:
                quality.append(load_reason)
            if missed_now:
                quality.append('采样超时，跳过%d个已过期采样点' % missed_now)
            failure = ('负载状态持续异常%d拍: %s' % (watchdog.consecutive, load_reason)) if terminal_dropout else ''
            if cooling_dropout:
                failure = load_reason
            if self.temp_failure and not temps.complete:
                failure = '；'.join(reason for reason in (failure, self.temp_failure) if reason)
            if not effective_samples and schedule.deadline >= end - 1e-9:
                failure = '；'.join(reason for reason in (failure, '%s段结束，无任何启用通道的有效温度样本' % stage) if reason)
            time_fields = record_time_fields(full=True)
            time_fields['ts'] = time_fields.pop('timestamp')
            record = {
                'n': self.sample_count, **time_fields,
                'elapsed': round(acquired - self.started, 3), 'stage': stage, 'point': point.n,
                'ac_v': point.ac_v, 'ac_f': point.ac_f, 'pd_v': point.pd_v,
                'temps': [round(value, 1) if value is not None else None for value in temps.values],
                'names': list(self.options.names),
                'vout': round(voltage, 3) if voltage is not None else None,
                'iout': round(current, 4) if current is not None else None,
                'valid': not quality and not failure, 'quality_reason': '；'.join(quality),
                'failure_reason': failure, 'coverage': temps.coverage,
                'missing_channels': list(temps.missing), 'load_verified': loaded and not load_reason,
                'unload_verified': stage == 'cool' and not load_reason,
                'temperature_reason': self.temp_sample_reason,
                'temperature_reconnect_attempt': self.reconnect_attempts,
                'dropout_reason': load_reason, 'missed_samples': schedule.missed,
                'sample_gap': gap_before, 'measurement_duration_s': round(acquired - sample_started, 3),
                'segment_elapsed': round(acquired - segment_started, 3),
                'cooldown_reason': cooling.reason if cooling else '',
            }
            check_running(self.engine)
            self.engine._emit('progress', min(int(acquired - self.started), int(self.total)), self.total)
            self.engine._emit('aging_data', record)
            if terminal_dropout or cooling_dropout:
                raise RuntimeError('%s %s' % (point.context, failure))
            if cooling_done:
                break
            gap_before = missed_now
        if duration > 0 and not effective_samples:
            self.final_failure_reason = '%s %s段结束，无任何启用通道的有效温度样本: %s' % (
                point.context, stage, self.temp_sample_reason or self.temp_reason or '采集在段末超时，未取得完整有效样本')
            if not self.missing_reported:
                self.error('老化段无有效温度', self.final_failure_reason)
            raise ReportedFailure(self.final_failure_reason)

    def run(self):
        meter = self.engine.temp_meter
        configure = getattr(self.engine, '_configure_aging_meter', None)
        if callable(configure):
            changed = configure(self.cfg)
        else:
            meter.port = self.cfg.get('port') or None
            meter.baud, meter.num_channels = self.options.baud, len(self.options.names)
            changed = True
        manager = getattr(self.engine, 'conn_mgr', None)
        if manager is not None:
            manager.pause_health_check('SHX')
        with owned_measurements(self.engine):
            self.connect_meter(force=changed)
            supply = SupplySetup(self.engine, self.cfg)
            supply.connect_protocol()
            self.engine._emit('progress', 0, self.total)
            for index, point in enumerate(self.points):
                check_running(self.engine)
                loaded = self.prepare(point, supply)
                self.engine._emit('status', '[老化] %s开始，负载%.3fA，时长%ss' % (
                    point.context, point.current, self.options.duration))
                self.segment(point, self.options.duration, 'test', loaded=loaded)
                if index < len(self.points) - 1 and self.options.cool_enabled:
                    cooling = CoolingWindow(self.options.cool_threshold, self.options.cool_hold,
                                            self.options.cool_maximum) if self.options.cool_mode == 'strict' else None
                    duration = self.options.cool_maximum if cooling else self.options.cool_seconds
                    cool_started = self.clock.monotonic()
                    self.cooldown(point, min(self.options.verify_timeout, duration),
                                  deadline=cool_started + duration)
                    self.segment(point, duration, 'cool', cooling=cooling, started=cool_started)
                    if cooling:
                        if cooling.reason != '所有启用通道连续低温保持达标':
                            self.error('老化严格冷却未达标', '%s: %s，未确认连续低温保持' % (
                                point.context, cooling.reason or '达到冷却时长上限'))
                            raise ReportedFailure('%s 严格冷却未确认连续低温保持，下一点未启动' % point.context)
                        self.engine._emit('status', '[老化] 严格冷却结束: %s' % (
                            cooling.reason or '达到冷却时长上限'))
        return self
