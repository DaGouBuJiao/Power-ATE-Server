import { ref } from 'vue';
/** dashboard Polling responsibility with explicit per-page ports. */
export function createDashboardPolling(context) {
  let disposed = false;
  let pauseTimer = null;
  let generation = 0;
  const visible = () => context.active?.value !== false;
  const testRunning = ref(false);
  const dmmMeas = ref({
    voltage: null
  });
  const pwrMeas = ref({
    v_rms: null,
    i_rms: null,
    pin: null,
    freq: null,
    thd: null,
    pf: null,
    apparent: null,
    reactive: null
  });
  const autoRefresh = ref(true);
  const lastRefreshTime = ref('');
  const isLocalHost = ['localhost', '127.0.0.1', '0.0.0.0'].includes(context.location.hostname) || /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(context.location.hostname);
  const DEFAULT_REFRESH_MS = isLocalHost ? 500 : 2000;
  const INTERVAL_VERSION = 2;
  const refreshInterval = ref(DEFAULT_REFRESH_MS);
  const refreshing = ref(false);
  const refreshFailCount = ref(0);
  let refreshTimer = null;
  const MAX_FAIL = 10;
  const FAIL_PAUSE_MS = 30000;
  function handleRefreshFail() {
    if (disposed || !visible()) return;
    refreshFailCount.value++;
    // 修复50: 不再永久关闭自动刷新 (旧逻辑连续失败即停, 外网断线后数据冻结且难恢复),
    // 改为暂停 FAIL_PAUSE_MS 后自动恢复轮询, 穿透链路恢复即自愈。
    if (refreshFailCount.value >= MAX_FAIL && autoRefresh.value) {
      if (refreshTimer) {
        context.clearInterval(refreshTimer);
        refreshTimer = null;
      }
      if (pauseTimer) context.clearTimeout(pauseTimer);
      pauseTimer = context.setTimeout(() => {
        pauseTimer = null;
        if (disposed || !visible()) return;
        if (autoRefresh.value) {
          refreshFailCount.value = 0;
          refreshAll();
          refreshTimer = context.setInterval(refreshAll, refreshInterval.value);
        }
      }, FAIL_PAUSE_MS);
    }
  }
  async function refreshAll() {
    // 防止请求堆积: 上一次还没返回就跳过
    if (disposed || !visible() || refreshing.value) return;
    const started = generation;
    refreshing.value = true;
    try {
      const data = await context.get('/api/measure/all');
      if (disposed || !visible() || started !== generation) return;
      if (!data) {
        handleRefreshFail();
        return;
      }
      // 请求成功, 重置失败计数
      refreshFailCount.value = 0;
      // AC
      if (data.ac?.ok) {
        context.acMeas.value = {
          v: data.ac.v,
          i: data.ac.i,
          p: data.ac.p
        };
      } else {
        context.acMeas.value = {
          v: null,
          i: null,
          p: null
        };
      }
      // 负载
      if (data.load?.ok) {
        context.loadMeas.value = {
          v: data.load.v,
          i: data.load.i,
          p: data.load.p
        };
      } else {
        context.loadMeas.value = {
          v: null,
          i: null,
          p: null
        };
      }
      // 万用表
      if (data.dmm?.ok) {
        dmmMeas.value = {
          voltage: data.dmm.voltage
        };
      } else {
        dmmMeas.value = {
          voltage: null
        };
      }
      // 功率计 (快轨共享数据: 仅 pin/thd/pf; 完整字段由慢轨 /api/pwr/measure 补充)
      if (data.pwr?.ok) {
        const p = {};
        if (data.pwr.pin != null) p.pin = data.pwr.pin;
        if (data.pwr.thd != null) p.thd = data.pwr.thd;
        if (data.pwr.pf != null) p.pf = data.pwr.pf;
        pwrMeas.value = {
          ...pwrMeas.value,
          ...p
        };
      } else if (!pwrSlowLoaded) {
        // 未连接且慢轨从未成功过: 清空 (已加载过则保留, 避免瞬时异常闪烁)
        pwrMeas.value = {
          v_rms: null,
          i_rms: null,
          pin: null,
          freq: null,
          thd: null,
          pf: null,
          apparent: null,
          reactive: null
        };
      }
      // PD
      if (data.pd?.ok) {
        context.pdMeas.value = {
          v: data.pd.mv != null ? data.pd.mv / 1000 : null,
          i: data.pd.ma != null ? data.pd.ma / 1000 : null
        };
      } else {
        context.pdMeas.value = {
          v: null,
          i: null
        };
      }
      // 测试运行状态
      if (data.test_running !== undefined) {
        testRunning.value = !!data.test_running;
      }
      // 记录刷新时间
      const now = new Date();
      lastRefreshTime.value = now.toLocaleTimeString('zh-CN', {
        hour12: false
      });
    } catch (e) {
      handleRefreshFail();
    } finally {
      refreshing.value = false;
    }
  }
  function toggleAutoRefresh() {
    if (disposed || !visible()) return;
    if (pauseTimer) context.clearTimeout(pauseTimer);
    pauseTimer = null;
    if (refreshTimer) {
      context.clearInterval(refreshTimer);
      refreshTimer = null;
    }
    if (autoRefresh.value) {
      refreshFailCount.value = 0;
      // 重置失败计数
      refreshAll();
      // 立即刷新一次
      refreshTimer = context.setInterval(refreshAll, refreshInterval.value);
    }
  }
  function onIntervalChange() {
    // 刷新间隔变化时, 如果自动刷新开着则重启定时器
    if (autoRefresh.value) {
      toggleAutoRefresh();
    }
  }
  // ==================== 功率计完整字段慢速补充 ====================
  // 功率计 8 字段逐项查询在 USB 全局锁竞争下需数秒 (实测 4-6s),
  // 从主刷新中摘除, 由 5s 慢轨单独补充, 避免拖慢整个面板。
  const PWR_SLOW_MS = 5000;
  let pwrSlowTimer = null;
  let pwrSlowSyncing = false;
  let pwrSlowLoaded = false;
  async function refreshPwrFull() {
    if (disposed || !visible() || pwrSlowSyncing) return;
    const started = generation;
    // 防堆积
    pwrSlowSyncing = true;
    try {
      const d = await context.get('/api/pwr/measure');
      if (disposed || !visible() || started !== generation) return;
      if (!d?.ok) return;
      pwrSlowLoaded = true;
      pwrMeas.value = {
        v_rms: d.v_rms,
        i_rms: d.i_rms,
        pin: d.pin,
        freq: d.freq,
        thd: d.thd,
        pf: d.pf,
        apparent: d.apparent,
        reactive: d.reactive
      };
    } catch (e) {/* 忽略, 下轮重试 */} finally {
      pwrSlowSyncing = false;
    }
  }
  function startPwrSlow() {
    if (disposed || !visible()) return;
    stopPwrSlow();
    refreshPwrFull();
    // 立即补一次
    pwrSlowTimer = context.setInterval(refreshPwrFull, PWR_SLOW_MS);
  }
  function stopPwrSlow() {
    if (pwrSlowTimer) {
      context.clearInterval(pwrSlowTimer);
      pwrSlowTimer = null;
    }
  }
  // ==================== 实时状态同步 (/api/status) ====================
  // 开关输出/设备连接/测试运行状态以后端内存状态为准 (纯内存返回, 毫秒级),
  // 每 1s 轮询一次校正本地乐观更新, 不触发任何仪器通信。
  const STATUS_SYNC_MS = 500;
  let statusTimer = null;
  let statusSyncing = false;
  async function syncStatus() {
    if (disposed || !visible() || statusSyncing) return;
    const started = generation;
    // 防堆积
    statusSyncing = true;
    try {
      const s = await context.get('/api/status');
      if (disposed || !visible() || started !== generation) return;
      if (!s) return;
      context.deviceStore.updateModels(s.device_models);
      // 开关输出状态 (后端真实状态, 覆盖本地乐观更新)
      if (typeof s.ac_on === 'boolean') context.acOutputOn.value = s.ac_on;
      if (typeof s.load_on === 'boolean') context.loadOutputOn.value = s.load_on;
      if (typeof s.running === 'boolean') testRunning.value = s.running;
      // 设备连接状态 (含 CM 自动重连/断连感知结果)
      if (s.devices) {
        Object.entries(s.devices).forEach(([name, connected]) => {
          context.deviceStore.updateStatus(name, !!connected);
        });
      }
    } catch (e) {/* 网络抖动忽略, 下轮重试 */} finally {
      statusSyncing = false;
    }
  }
  function startStatusSync() {
    if (disposed || !visible()) return;
    stopStatusSync();
    syncStatus();
    // 立即同步一次
    statusTimer = context.setInterval(syncStatus, STATUS_SYNC_MS);
  }
  function stopStatusSync() {
    if (statusTimer) {
      context.clearInterval(statusTimer);
      statusTimer = null;
    }
  }
  function pausePolling() {
    generation++;
    if (pauseTimer) context.clearTimeout(pauseTimer);
    pauseTimer = null;
    if (refreshTimer) context.clearInterval(refreshTimer);
    refreshTimer = null;
    stopStatusSync();
    stopPwrSlow();
  }
  function dispose() { disposed = true; pausePolling(); }
  return {
    testRunning,
    dmmMeas,
    pwrMeas,
    autoRefresh,
    lastRefreshTime,
    isLocalHost,
    DEFAULT_REFRESH_MS,
    INTERVAL_VERSION,
    refreshInterval,
    refreshing,
    refreshFailCount,
    MAX_FAIL,
    FAIL_PAUSE_MS,
    handleRefreshFail,
    refreshAll,
    toggleAutoRefresh,
    onIntervalChange,
    PWR_SLOW_MS,
    refreshPwrFull,
    startPwrSlow,
    stopPwrSlow,
    STATUS_SYNC_MS,
    syncStatus,
    startStatusSync,
    stopStatusSync,
    pausePolling,
    get refreshTimer() {
      return refreshTimer;
    },
    set refreshTimer(value) {
      refreshTimer = value;
    },
    get pwrSlowTimer() {
      return pwrSlowTimer;
    },
    set pwrSlowTimer(value) {
      pwrSlowTimer = value;
    },
    get pwrSlowSyncing() {
      return pwrSlowSyncing;
    },
    set pwrSlowSyncing(value) {
      pwrSlowSyncing = value;
    },
    get pwrSlowLoaded() {
      return pwrSlowLoaded;
    },
    set pwrSlowLoaded(value) {
      pwrSlowLoaded = value;
    },
    get statusTimer() {
      return statusTimer;
    },
    set statusTimer(value) {
      statusTimer = value;
    },
    get statusSyncing() {
      return statusSyncing;
    },
    set statusSyncing(value) {
      statusSyncing = value;
    },
    dispose
  };
}
