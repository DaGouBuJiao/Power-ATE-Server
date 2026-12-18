# -*- coding: utf-8 -*-
"""北京时间工作日 09:30 开、19:00 关的智能插座调度。

晚间若有测试或收尾，保留关电请求，最后一次忙碌结束后连续空闲
10 分钟再检查；等待期间的新测试会重新开始计时。跨午夜保留已挂起
的关电请求。非工作日不产生新的通断请求。停用开关仍由配置提供。
"""
import threading
import time
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from inspect import signature

try:
    import chinese_calendar as _cn_cal
except Exception:
    _cn_cal = None

# 策略时刻 (时, 分)
ON_AT = (9, 30)
OFF_AT = (19, 0)
IDLE_BEFORE_OFF = timedelta(minutes=10)
BEIJING_TZ = timezone(timedelta(hours=8), 'Asia/Shanghai')
TICK_S = 30                       # 调度循环粒度
KICK_AFTER_FAILS = 2
_UNOBSERVED = object()


class _CommandCancellation:
    """Event-like cancellation that also observes foreground admission."""

    def __init__(self, stopped, blocked):
        self._stopped = stopped
        self._blocked = blocked

    def is_set(self):
        return self._stopped.is_set() or self._blocked()

    def wait(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        while not self.is_set():
            remaining = None if deadline is None else deadline - time.monotonic()
            if remaining is not None and remaining <= 0:
                return False
            self._stopped.wait(0.1 if remaining is None else min(0.1, remaining))
        return True


def is_workday(d):
    """工作日判定: chinesecalendar (含法定节假日+调休);
    数据未覆盖该年 (包未更新) 时回退周一~周五。"""
    if _cn_cal is not None:
        try:
            return bool(_cn_cal.is_workday(d))
        except Exception:
            pass
    return d.weekday() < 5


class PlugScheduler:
    """应用运行期的独立线程；构造时不连接，tick 可用假时钟直接驱动。"""

    def __init__(self, plug, is_busy=None, disabled=None, log=None, operation_lease=None,
                 activity_revision=None, should_yield=None, publish_lock=None):
        self.plug = plug
        self._is_busy = is_busy or (lambda: False)
        self._disabled = disabled or (lambda: False)
        self._log = log or (lambda m: None)
        # The application injects its atomic task/reader lease. Pure policy
        # tests can omit it without constructing an engine or touching devices.
        self._operation_lease = operation_lease or (lambda: nullcontext(True))
        self._activity_revision = activity_revision
        self._should_yield = should_yield or (lambda: False)
        self._last_activity = _UNOBSERVED
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()      # _apply 与检测互斥 (cmd_inflight)
        # The application supplies the same task lock used to register a waiting
        # foreground writer. Cancellation check + publish then have one boundary.
        self._publish_lock = publish_lock if publish_lock is not None else threading.RLock()
        self._cancel = _CommandCancellation(self._stop, lambda: not self._can_apply())
        self._today = None
        self._last_tick = None
        self._pending_on_date = None
        self._done = set()                 # 当日已完成动作: 'on' / 'off'
        self._pending_off_date = None      # 不随换日清除，直到确认关电
        self._deferred_off = False
        self._idle_since = None
        self._fail_streak = 0
        self._alert = None
        self._recovery_attempted = False

    # ---------- 生命周期 ----------
    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name='plug-sched')
        self._thread.start()

    def stop(self, timeout=6):
        with self._publish_lock:
            self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=timeout)
        return thread is None or not thread.is_alive()

    def _loop(self):
        while not self._stop.wait(TICK_S):
            try:
                self.tick(datetime.now(BEIJING_TZ))
            except Exception as e:
                self._log('[PlugSched] tick 异常(下轮继续): %s' % e)

    # ---------- 策略核心 (纯时间入参, 单测直接驱动) ----------
    def tick(self, now):
        if self._stop.is_set() or self._disabled():
            self._idle_since = None
            self._last_tick = None
            return
        # Naive values are explicit Beijing wall-clock inputs for existing
        # policy callers. The serving thread always supplies an aware value.
        now = now.replace(tzinfo=BEIJING_TZ) if now.tzinfo is None else now.astimezone(BEIJING_TZ)

        # 换日重置
        if self._today != now.date():
            self._today = now.date()
            self._done = set()
            self._pending_on_date = None

        activity_changed = self._activity_changed()
        if is_workday(now.date()):
            self._tick_workday(now)
        # Include a short task straddling 19:00 before the first due tick. Its
        # revision must not be consumed while the OFF request is not yet made.
        if activity_changed and self._pending_off_date is not None:
            self._deferred_off = True
            self._idle_since = now
        self._tick_pending_off(now)
        self._last_tick = now

    def _tick_workday(self, now):
        t = now.time()
        morning = now.replace(hour=ON_AT[0], minute=ON_AT[1], second=0, microsecond=0)
        crossed_morning = (self._last_tick is not None
                           and self._last_tick.date() == now.date()
                           and self._last_tick < morning <= now)
        if ('on' not in self._done and t < self._at(OFF_AT)
                and ((now.hour, now.minute) == ON_AT or crossed_morning)):
            if self._pending_off_date is not None:
                # An overnight test still owes its deferred OFF. Consume this
                # morning event so neither this tick nor another 09:30 tick can
                # energize the equipment immediately before/after that OFF.
                self._done.add('on')
                self._pending_on_date = None
                self._log('[PlugSched] 前日晚间关电仍待处理，跳过本日09:30通电')
            else:
                self._pending_on_date = now.date()
        # A late service startup must not energize equipment. Only an observed
        # morning event can remain pending while offline or busy, up to 19:00.
        if t >= self._at(OFF_AT):
            self._pending_on_date = None
        elif self._pending_on_date == now.date():
            if self._apply(True, allow_existing=True):
                self._done.add('on')
                self._pending_on_date = None
        if t >= self._at(OFF_AT) and 'off' not in self._done and self._pending_off_date is None:
            self._pending_off_date = now.date()
            observed_before_off = (self._last_tick is not None
                                   and self._last_tick.date() == now.date()
                                   and self._last_tick.time() < self._at(OFF_AT))
            # On an evening restart we cannot know when a preceding test really
            # ended. Re-establish the full idle window instead of cutting power.
            self._deferred_off = not observed_before_off
            self._idle_since = now if self._deferred_off else None

    def _tick_pending_off(self, now):
        if self._pending_off_date is None:
            return
        if self._is_busy():
            if not self._deferred_off or self._idle_since is not None:
                self._log('[PlugSched] 19:00 关电待处理：测试或收尾中，结束并连续空闲10分钟后复查')
            self._deferred_off = True
            self._idle_since = None
            return
        if self._deferred_off:
            if self._idle_since is None or now < self._idle_since:
                self._idle_since = now
                return
            if now - self._idle_since < IDLE_BEFORE_OFF:
                return
        if self._apply(False, allow_existing=True):
            self._pending_off_date = None
            self._deferred_off = False
            self._idle_since = None
            # A delayed OFF also fulfils today's evening request if it is due.
            if now.time() >= self._at(OFF_AT):
                self._done.add('off')

    # ---------- 指令下发 + 回读确认 + 命令通道恢复 ----------
    def _apply(self, on, *, allow_existing=False):
        name = '通电' if on else '断电'
        with self._lock, self._operation_lease() as accepted:
            if not self._can_apply() or not accepted:
                return False
            # The lease closes the admission race: a complete short task may
            # have occurred after tick's snapshot but before this reservation.
            if not on and self._pending_off_date is not None and self._activity_changed():
                self._deferred_off = True
                self._idle_since = None
                return False
            if self._ensure_connected() and self._can_apply():
                snapshot = self.plug.snapshot()
                if (allow_existing and snapshot.get('relay_known', True)
                        and snapshot.get('on') == int(on)):
                    self._log('[PlugSched] 定时%s无需切换，已确认on=%s' % (name, int(on)))
                    self._mark_ok()
                    return True
                if self._try_switch(on, name):
                    self._mark_ok()
                    return True
            if not self._can_apply():
                return False  # A cancellation/busy transition is not a device failure.
            self._fail_streak += 1
            if self._alert is None:
                self._raise_alert('插座定时%s未确认，请检查插座与网络' % name)
            if self._fail_streak >= KICK_AFTER_FAILS:
                self._fail_streak = 0
                if self._kick_and_retry(on, name):
                    self._mark_ok()
                    return True
                if self._can_apply():
                    if self._recovery_attempted:
                        self._raise_alert('插座定时%s未确认，通信重连后仍未恢复，请检查插座与网络' % name)
                    elif self.plug.snapshot().get('broker_connected') is False:
                        self._raise_alert('插座定时%s未确认，本机MQTT链路未连接，保留请求稍后重试' % name)
                    else:
                        self._raise_alert('插座定时%s未确认，暂无法恢复设备通信，保留请求稍后重试' % name)
            return False

    def _can_apply(self):
        blocked = self._stop.is_set() or self._disabled() or self._is_busy()
        if blocked and self._pending_off_date is not None:
            self._deferred_off = True
            self._idle_since = None
        # A waiting foreground operation is not an executed task/manual action:
        # yield the background lease without changing the ten-minute idle clock.
        return not blocked and not self._should_yield()

    def _activity_changed(self):
        if self._activity_revision is None:
            return False
        revision = self._activity_revision()
        changed = self._last_activity is not _UNOBSERVED and revision != self._last_activity
        self._last_activity = revision
        return changed

    def _ensure_connected(self):
        """Lazy MQTT connection only, under the same admission lease as a switch.

        SmartPlug.connect has bounded broker/report waits and never writes the
        relay. Device-free command-channel fakes may omit is_connected entirely.
        """
        connected = getattr(self.plug, 'is_connected', None)
        if not callable(connected) or connected():
            return True
        if self.plug.snapshot().get('broker_connected') is True:
            # Preserve a working observer so force_reconnect can watch the
            # device return. Rebuilding it each tick discards useful reports.
            self._log('[PlugSched] MQTT已连接，等待插座新状态上报')
            return False
        connect = getattr(self.plug, 'connect', None)
        if not callable(connect):
            return False
        try:
            cancellation = self._cancellation_args(connect)
            ok, info = connect(**cancellation)
        except Exception as exc:
            self._log('[PlugSched] 插座通信连接异常 (%s)' % type(exc).__name__)
            return False
        if ok is not True and self._can_apply():
            # Driver error text is deliberately sanitized at its boundary.
            self._log('[PlugSched] 插座通信连接未完成: %s' % info)
        return bool(ok is True and connected())

    def _cancellation_args(self, operation):
        try:
            parameters = signature(operation).parameters
        except (TypeError, ValueError):
            parameters = {}
        return {'cancel_event': self._cancel} if 'cancel_event' in parameters else {}

    def _try_switch(self, on, name):
        want = 1 if on else 0
        for attempt in (1, 2):
            if not self._can_apply():
                return False
            try:
                switch = self.plug.switch
                try:
                    parameters = signature(switch).parameters
                except (TypeError, ValueError):
                    parameters = {}
                cancellation = {}
                if 'cancel_event' in parameters:
                    cancellation['cancel_event'] = self._cancel
                if 'publish_lock' in parameters:
                    cancellation['publish_lock'] = self._publish_lock
                ok, info = switch(on, timeout=8, **cancellation)
                got = self.plug.snapshot().get('on')
            except Exception as exc:
                ok, info, got = False, '操作异常 (%s)' % type(exc).__name__, None
            # switch validates a fresh echo/key report. A cached target state
            # alone must not hide a dead command subscription.
            if ok is True and got == want:
                self._log('[PlugSched] 定时%s成功 (立即回读确认 on=%s)' % (name, got))
                return True
            self._log('[PlugSched] 定时%s第%d次未确认 (switch ok=%s %s; 回读 on=%s)'
                      % (name, attempt, ok, info, got))
        self._log('[PlugSched] 定时%s最终失败 (两次回读均未确认)' % name)
        return False

    def _kick_and_retry(self, on, name):
        self._recovery_attempted = False
        if not self._can_apply():
            return False
        if self.plug.snapshot().get('broker_connected') is False:
            self._log('[PlugSched] 定时%s暂不能恢复设备会话：本机MQTT链路未连接，保留请求重试' % name)
            return False
        reconnect = getattr(self.plug, 'force_reconnect', None)
        if not callable(reconnect):
            self._log('[PlugSched] 定时%s连续未确认，当前驱动不支持通信恢复' % name)
            return False
        self._recovery_attempted = True
        try:
            ok, info = reconnect(**self._cancellation_args(reconnect))
        except Exception as exc:
            ok, info = False, '通信恢复异常 (%s)' % type(exc).__name__
        self._log('[PlugSched] 定时%s通信恢复 -> ok=%s %s' % (name, ok, info))
        return bool(ok is True and self._can_apply() and self._try_switch(on, name))

    def _mark_ok(self):
        self._fail_streak = 0
        self._alert = None
        clear = getattr(self.plug, 'clear_alert', None)
        if callable(clear):
            clear()

    def _raise_alert(self, message):
        if self._alert != message:
            self._alert = message
            self._log('[PlugSched] 告警: %s' % message)
        setter = getattr(self.plug, 'set_alert', None)
        if callable(setter):
            setter(message)

    @staticmethod
    def _at(hm):
        return datetime.strptime('%02d:%02d' % hm, '%H:%M').time()
