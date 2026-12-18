"""ConnectionServices: explicit business boundary extracted from the engine facade."""
import time, threading, os, json, inspect
import datetime
from src.runtime_paths import data_path, ensure_parent
from src.core.testing.artifacts import _conn_log_lock, _PROJECT_ROOT


def apply_serial_port_bindings(engine):
    """Set disconnected drivers' targets before their connection owner runs."""
    for name, port in getattr(engine, 'serial_port_bindings', {}).items():
        info = engine.conn_mgr._devices.get(name)
        if info is not None and not getattr(info['dev'], '_connected', False):
            info['dev'].port = port


class ConnectionServices:
    def _test_preparation_status(self, phase, message, names, *, failures=(), remaining=None):
        """Keep startup progress recoverable after navigation or SSE reconnect."""
        preparation = {'phase': phase, 'message': message, 'required_devices': list(names),
                       'failed_devices': [name for name, _ in failures]}
        if remaining is not None:
            preparation['remaining_seconds'] = remaining
        with self._task_lock:
            if self._task_active and self._task is not None:
                self._task.preparation = preparation
        self._emit('status', message)

    def _connect_test_devices(self, names, config, test_type, custom_recipe, connect, phase):
        from .preparation import DEVICE_LABELS
        from .single_io import check_running

        failures = []
        for name in names:
            check_running(self)
            label = (getattr(self, 'dmm_model', DEVICE_LABELS[name])
                     if name == 'SDM3065X' else DEVICE_LABELS[name])
            self._test_preparation_status(phase, '正在连接%s…' % label, names, failures=failures)
            force = (self._configure_aging_meter(config)
                     if name == 'SHX' and test_type == 'aging' and not custom_recipe else False)
            try:
                ok, reason = connect(name, force=force, cancel_event=self._cancel_event)
            except Exception as exc:
                ok, reason = False, '%s: %s' % (type(exc).__name__, exc)
            check_running(self)
            if ok is not True:
                failures.append((name, '%s：%s' % (label, reason or '连接未确认')))
        return failures

    def _wait_for_test_power_boot(self, names, failures):
        """Wait in the accepted worker, with a visible countdown and bounded stop."""
        import math
        from .single_io import check_running, clock, wait

        deadline = clock(self).monotonic() + 120.0
        while True:
            check_running(self)
            remaining = max(0, math.ceil(deadline - clock(self).monotonic() - 1e-9))
            if remaining == 0:
                return
            self._test_preparation_status(
                'boot_wait', '台架已通电，等待仪器开机（剩余%d秒）' % remaining,
                names, failures=failures, remaining=remaining)
            wait(self, min(1.0, deadline - clock(self).monotonic()))

    def _restore_test_bench_power(self, names, failures, connect):
        """Turn the bench relay ON once only when a live OFF state is known.

        Never power-cycle an already powered bench. Unknown/offline relay state
        is an actionable setup failure, not permission to guess its position.
        """
        from .commands import _run_test_command
        from .single_io import check_running

        def failed(reason):
            raise RuntimeError('仪器自动连接失败；' + '；'.join(reason for _, reason in failures)
                               + '；' + reason)

        check_running(self)
        self._test_preparation_status('checking_power', '正在检查台架总电源…', names, failures=failures)
        plug = getattr(self, 'plug', None)
        if plug is None:
            failed('智能插座未配置，无法自动恢复台架供电')
        try:
            ok, reason = connect('SmartPlug', cancel_event=self._cancel_event)
        except Exception as exc:
            ok, reason = False, '%s: %s' % (type(exc).__name__, exc)
        check_running(self)
        if ok is not True:
            failed('智能插座连接失败：%s' % (reason or '连接未确认'))
        try:
            snapshot = plug.snapshot()
        except Exception as exc:
            check_running(self)
            failed('智能插座状态读取失败：%s: %s' % (type(exc).__name__, exc))
        check_running(self)
        if not isinstance(snapshot, dict) or snapshot.get('connected') is not True:
            failed('智能插座离线，无法确认台架总电源状态')
        relay = snapshot.get('on')
        if (snapshot.get('relay_known') is not True
                or type(relay) not in (int, bool) or relay not in (0, 1)):
            failed('智能插座开关状态未知，未执行上电')
        if relay == 1:
            failed('台架总电源已开启，请检查上述仪器的电源、USB或网络连接')
        check_running(self)
        self._test_preparation_status('powering_on', '正在开启台架总电源…', names, failures=failures)
        # The driver's publish gate shares the stop/admission lock for the brief
        # MQTT publish only. Stop never waits for the command's echo or boot wait.
        try:
            _run_test_command(self, plug.switch, True, timeout=8.0,
                              cancel_event=self._cancel_event, publish_lock=self._task_lock)
        except Exception as exc:
            check_running(self)
            failed('智能插座上电未确认：%s' % exc)
        check_running(self)
        try:
            snapshot = plug.snapshot()
        except Exception as exc:
            check_running(self)
            failed('智能插座上电状态读取失败：%s: %s' % (type(exc).__name__, exc))
        check_running(self)
        if (not isinstance(snapshot, dict) or snapshot.get('connected') is not True
                or snapshot.get('relay_known') is not True
                or type(snapshot.get('on')) not in (int, bool) or snapshot.get('on') != 1):
            failed('智能插座上电未获得在线状态确认，未开始测试')
        self._wait_for_test_power_boot(names, failures)

    def _prepare_test_instruments(self, test_type, config, recipe_steps=None, *, custom_recipe=False):
        """Check/reconnect this task's devices before any test output is enabled.

        Admission and cancellation stay owned by the existing task worker. A
        healthy connection uses CM's live probe; only a missing/stale connection
        is reopened. No start request or test point is replayed.
        """
        from .preparation import required_test_devices, require_configured_devices
        from .single_io import check_running, owned_measurements

        manager = getattr(self, 'conn_mgr', None)
        connect = (getattr(manager, 'connect_one')
                   if inspect.getattr_static(manager, 'connect_one', None) is not None else None)
        if not callable(connect):
            # Direct algorithm/lifecycle doubles have no connection owner.
            return
        names = required_test_devices(test_type, config, recipe_steps, custom_recipe)
        if not names:
            return
        require_configured_devices(getattr(self, 'configured_devices', None), names)
        self._test_preparation_status('connecting', '正在检查测试所需仪器…', names)
        with owned_measurements(self):
            try:
                failures = self._connect_test_devices(names, config, test_type, custom_recipe,
                                                      connect, 'connecting')
                if failures:
                    self._restore_test_bench_power(names, failures, connect)
                    check_running(self)
                    failures = self._connect_test_devices(names, config, test_type, custom_recipe,
                                                          connect, 'reconnecting')
                    if failures:
                        raise RuntimeError('台架上电等待120秒后仪器仍未连接；'
                                           + '；'.join(reason for _, reason in failures))
            finally:
                if self._cancel_event.is_set():
                    # Failed first-pass opens must not be resurrected by CM's
                    # background recovery after a stopped boot countdown. Keep
                    # already healthy sessions; CM closes in-flight late opens.
                    from .preparation import DEVICE_ATTRIBUTES
                    disconnect = getattr(manager, 'disconnect_one', None)
                    if callable(disconnect):
                        for name in names:
                            device = getattr(self, DEVICE_ATTRIBUTES[name], None)
                            if not getattr(device, '_connected', False):
                                try:
                                    if disconnect(name) is False:
                                        raise RuntimeError('连接管理器未确认取消恢复')
                                except Exception as exc:
                                    self._report_task_error('停止仪器连接恢复失败',
                                                            '%s: %s' % (name, exc), phase='cleanup')
                self._cm_activated = True
                start_health = getattr(manager, '_start_health_check', None)
                if callable(start_health):
                    start_health()
        self._test_preparation_status('ready', '所需仪器已就绪，开始测试', names)

    def _reconnect_test_device(self, name, device):
        """Reconnect in the task owner without bypassing a failed CM request."""
        if not self.running:
            return False, 'Test stopped before reconnect'
        manager = getattr(self, 'conn_mgr', None)
        method = (getattr(manager, 'connect_one')
                  if inspect.getattr_static(manager, 'connect_one', None) is not None else None)
        if callable(method):
            result = method(name, force=True)
        else:
            # Fixed protocol fakes for independent algorithm tests.
            device.disconnect()
            result = device.connect()
        if not self.running:
            if callable(method):
                manager.disconnect_one(name)
            else:
                device.disconnect()
            return False, 'Test stopped during reconnect'
        return result

    def connect_one(self, name, port=None):
        """Connect a manual selection through the same state/health owner as connect_all."""
        name = {'Scope': 'SiglentSDS', 'Chroma61602': 'IT7324',
                'Keysight34461A': 'SDM3065X', '34461A': 'SDM3065X',
                'Keysight 34461A': 'SDM3065X'}.get(name, name)
        name = {'Keysight34465A': 'SDM3065X', '34465A': 'SDM3065X',
                'Keysight 34465A': 'SDM3065X'}.get(name, name)
        channels = getattr(self, 'output_channels', {})
        serial_devices = {channel[k]: channel[v] for channel in channels.values()
                          for k, v in (('load_device', 'load'), ('pd_device', 'pd'))}
        serial_devices['SHX'] = getattr(self, 'temp_meter', None)
        serial_devices.setdefault('KM003C', getattr(self, 'pd', None))
        dev = serial_devices.get(name)
        bindings = getattr(self, 'serial_port_bindings', {})
        old_port = getattr(dev, 'port', None)
        requested = port if port is not None else bindings.get(name, old_port)
        changed = dev is not None and requested != old_port
        if port is not None and dev is None:
            return False, 'This instrument does not support serial binding'
        if changed:
            # Never retarget a live or incompletely closed transport.
            if self.conn_mgr.disconnect_one(name) is not True:
                return False, 'Previous serial session did not confirm closure'
            dev.port = requested
        try:
            ok, info = self.conn_mgr.connect_one(name)
        except Exception:
            if changed and self.conn_mgr.disconnect_one(name) is True:
                dev.port = old_port
            raise
        if ok is True:
            if port is not None:
                if not hasattr(self, 'serial_port_bindings'):
                    self.serial_port_bindings = {}
                self.serial_port_bindings[name] = requested
        elif changed:
            # Cancel recovery/late opens before restoring the previous target.
            # No connected flag is restored; a later request must reconnect it.
            if self.conn_mgr.disconnect_one(name) is True:
                dev.port = old_port
            else:
                info = str(info) + '; failed candidate session closure unconfirmed'
        self._cm_activated = True
        self.conn_mgr._start_health_check()
        return ok, info

    def connect_all(self):
        # Extra Tek scopes are selected individually or by a test. A normal
        # bench connection must not wait for scopes that are usually powered off.
        apply_serial_port_bindings(self)
        excluded = ['TekMDO34', 'TekMDO3024', 'TekMSO44']
        bindings = getattr(self, 'serial_port_bindings', {})
        for channel in getattr(self, 'output_channels', {}).values():
            for key in ('load_device', 'pd_device'):
                name = channel[key]
                if name not in ('IT8514B+', 'KM003C') and not bindings.get(name):
                    excluded.append(name)
        configured = getattr(self, 'configured_devices', None)
        if isinstance(configured, frozenset) and not configured.difference(excluded):
            return []
        results = self.conn_mgr.connect_all(exclude=excluded)
        self._cm_activated = True
        return results

    def disconnect_all(self):
        result = self.conn_mgr.disconnect_all()
        self._cm_activated = False
        return result

    def shutdown(self):
        """Stop workers before releasing instrument handles during service exit."""
        self.stop_test()  # Also interrupts an in-flight PD negotiation.
        scheduler = getattr(self, '_plug_sched', None)
        if scheduler is not None:
            scheduler.stop()
            thread = getattr(scheduler, '_thread', None)
            if thread is not None:
                if thread is threading.current_thread():
                    raise RuntimeError('Plug scheduler cannot tear down its own instrument session')
                thread.join(timeout=20)
                if thread.is_alive():
                    raise RuntimeError('Plug scheduler did not stop; refusing concurrent instrument teardown')
        self.conn_mgr._stop_health_check()
        self.stop_measurement()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=15)
            if self._thread.is_alive():
                raise RuntimeError('Test worker did not stop; refusing concurrent instrument teardown')
        self._executor.shutdown(wait=True, cancel_futures=True)
        self.disconnect_all()

    def _on_device_state_change(self, name, state):
        self._emit('device_state', name, state)

    def _cm_is_connected(self, dev_name):
        """检查 ConnectionManager 中设备是否已连接
        CM 未激活 (fallback 路径) 时返回 True, 不干扰旧逻辑。
        """
        if not getattr(self, '_cm_activated', False):
            return True
        try:
            cm_name = self._cm_name_map.get(dev_name, dev_name)
            return self.conn_mgr.is_connected(cm_name)
        except Exception:
            return False

    def _check_instrument_connections(self):
        """检查所有仪器连接状态, 记录断联事件到JSON日志。
        返回 dict: {name: {'connected': bool, 'error': str|None}}"""
        _conn_log_path = data_path('instrument_connections.json', legacy=os.path.join(
            _PROJECT_ROOT, 'instrument_connections.json'))
        ensure_parent(_conn_log_path)
        status = {}
        instruments = {
            'Scope': self.scope,
            'PD': self.pd,
            'DMM': self.dmm,
            'Load': self.load,
            'AC': self.ac,
        }
        for name, dev in instruments.items():
            connected = getattr(dev, '_connected', False)
            error = None
            if not connected:
                error = 'disconnected'
            status[name] = {'connected': connected, 'error': error, 'ts': time.time()}
        # 记录到JSON日志 (加锁: 断联审计可能被多线程并发调用, 防止读写交错损坏文件, P2)
        try:
            with _conn_log_lock:
                log_entry = {
                    'timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3],
                    'status': status,
                }
                existing = []
                if os.path.exists(_conn_log_path):
                    with open(_conn_log_path, 'r', encoding='utf-8') as f:
                        existing = json.load(f)
                existing.append(log_entry)
                # 只保留最近500条
                if len(existing) > 500:
                    existing = existing[-500:]
                with open(_conn_log_path, 'w', encoding='utf-8') as f:
                    json.dump(existing, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
        # 通知前端
        disconnected = [n for n, s in status.items() if not s['connected']]
        if disconnected:
            self._emit('status', '[监控] 仪器断联: %s' % ', '.join(disconnected))
        return status

    def safe_shutdown(self):
        return self.shutdown()
