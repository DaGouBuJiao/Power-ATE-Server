# -*- coding: utf-8 -*-
"""
调试日志模块
提供日志轮转和启动计时功能 (线程安全)
"""
import os, sys, time, datetime, threading
from src.runtime_paths import log_path as runtime_log_path, ensure_parent

_MAX_LOG_SIZE = 5 * 1024 * 1024  # 5MB
_log_lock = threading.Lock()

# 线程本地 run/request 关联 id: set_run_id() 后, 同线程的 log() 自动附加该 id
_local = threading.local()


def set_run_id(run_id):
    """设置当前线程的 run/request 关联 id (后续 log 行自动附加 [run=<id>])"""
    _local.run_id = run_id


def get_run_id():
    """读取当前线程的 run/request 关联 id (未设置返回 None)"""
    return getattr(_local, 'run_id', None)


def clear_run_id():
    """清除当前线程的 run/request 关联 id"""
    if hasattr(_local, 'run_id'):
        del _local.run_id


def log(msg, run_id=None):
    """写入调试日志到 km003c_debug.log (自动轮转, 最大5MB, 线程安全)

    run_id: 可选 run/request 关联 id; 缺省时回退当前线程 set_run_id() 的值。
    带关联 id 的行格式: [ts][run=<id>] msg, 可按 id 回放单次运行的日志序列。
    """
    try:
        base = (os.path.dirname(sys.executable) if getattr(sys, 'frozen', False)
                else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        log_path = runtime_log_path('km003c_debug.log', legacy=os.path.join(base, 'km003c_debug.log'))
        ensure_parent(log_path)
        with _log_lock:
            # 日志轮转: 超过5MB时重命名为 .old (与写入在同一把锁内原子执行)
            try:
                if os.path.exists(log_path) and os.path.getsize(log_path) > _MAX_LOG_SIZE:
                    old_path = log_path + '.old'
                    if os.path.exists(old_path):
                        os.remove(old_path)
                    os.rename(log_path, old_path)
            except Exception:
                pass
            ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            rid = run_id if run_id is not None else get_run_id()
            tag = ("[run=%s] " % rid) if rid else ""
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write("[%s] %s%s\n" % (ts, tag, msg))
    except Exception:
        pass


# ===== 启动计时 =====
_T0 = time.time()
_TIMING = []


def timing(label):
    """记录启动阶段时间戳"""
    _TIMING.append((label, round(time.time() - _T0, 3)))


def get_timing():
    """获取计时列表"""
    return list(_TIMING)
