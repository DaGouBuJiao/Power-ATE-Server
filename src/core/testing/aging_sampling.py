"""Pure validity and timing state for long-running aging measurements."""
from dataclasses import dataclass
import math


def finite(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


@dataclass(frozen=True)
class TemperatureSample:
    values: tuple
    missing: tuple
    enabled_count: int

    @property
    def coverage(self):
        return (self.enabled_count - len(self.missing)) / self.enabled_count

    @property
    def complete(self):
        return not self.missing


def temperature_sample(raw, enabled, names):
    raw = raw if isinstance(raw, (list, tuple)) else ()
    values, missing = [], []
    for index, active in enumerate(enabled):
        value = finite(raw[index]) if active and index < len(raw) else None
        values.append(value)
        if active and value is None:
            missing.append(names[index])
    return TemperatureSample(tuple(values), tuple(missing), sum(enabled))


@dataclass
class SampleSchedule:
    """Schedule from the original monotonic origin, skipping expired slots."""
    start: float
    interval: float
    index: int = 0
    missed: int = 0

    @property
    def deadline(self):
        return self.start + self.index * self.interval

    def finish(self, now):
        following = max(self.index + 1, math.floor((now - self.start) / self.interval + 1e-9) + 1)
        skipped = following - self.index - 1
        self.index = following
        self.missed += skipped
        return skipped


@dataclass
class CoolingWindow:
    threshold: float
    hold: float
    maximum: float
    reached: float | None = None
    reason: str = ''

    def update(self, sample, elapsed, *, missed=False):
        if elapsed >= self.maximum:
            self.reason = '达到冷却时长上限'
            return True
        enabled_values = [value for value in sample.values if value is not None]
        if missed or not sample.complete or not enabled_values or any(
                value > self.threshold for value in enabled_values):
            self.reached = None
            self.reason = '温度反弹、缺值或漏拍，连续低温保持重新计时'
            return False
        if self.reached is None:
            self.reached = elapsed
        if elapsed - self.reached >= self.hold:
            self.reason = '所有启用通道连续低温保持达标'
            return True
        self.reason = '连续低温保持中'
        return False


def load_quality(raw, expected_current, tolerance_pct=10, *, target_voltage=None,
                 source_off=False):
    voltage = finite(raw[0]) if isinstance(raw, (list, tuple)) and len(raw) >= 2 else None
    current = finite(raw[1]) if isinstance(raw, (list, tuple)) and len(raw) >= 2 else None
    if voltage is None or current is None:
        return voltage, current, '负载回读不通: 电压或电流缺失/非法'
    if current < 0 or voltage < 0:
        return voltage, current, '负载回读非法: 电压或电流为负'
    if source_off:
        if voltage > 0.5 or current > 0.01:
            return voltage, current, 'AC关断工况仍检测到输出电压或负载电流'
        return voltage, current, ''
    if voltage <= 0:
        return voltage, current, '负载未生效: 输出电压为零'
    if target_voltage is not None and abs(voltage - target_voltage) > max(0.5, target_voltage * 0.15):
        return voltage, current, '输出电压不匹配: 目标%.3fV 实测%.3fV' % (target_voltage, voltage)
    tolerance = max(0.01, expected_current * tolerance_pct / 100)
    if abs(current - expected_current) > tolerance:
        return voltage, current, '负载未生效: 设定%.3fA 实测%.3fA (允许偏差±%.3fA)' % (
            expected_current, current, tolerance)
    return voltage, current, ''


def unloaded_quality(raw, previous_current, tolerance_pct=10):
    voltage = finite(raw[0]) if isinstance(raw, (list, tuple)) and len(raw) >= 2 else None
    current = finite(raw[1]) if isinstance(raw, (list, tuple)) and len(raw) >= 2 else None
    if voltage is None or current is None or voltage < 0 or current < 0:
        return voltage, current, '冷却卸载无法确认: 电压或电流回读缺失/非法'
    threshold = max(0.03, previous_current * tolerance_pct / 100)
    if current > threshold:
        return voltage, current, '冷却仍在带载: 实测%.3fA，卸载上限%.3fA' % (current, threshold)
    return voltage, current, ''


@dataclass
class LoadWatchdog:
    limit: int
    consecutive: int = 0

    def update(self, reason):
        self.consecutive = self.consecutive + 1 if reason else 0
        return bool(self.limit and self.consecutive >= self.limit)
