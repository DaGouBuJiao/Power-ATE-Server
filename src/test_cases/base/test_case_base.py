# -*- coding: utf-8 -*-
"""
测试用例 / 测试策略基类

本模块包含两个基类:
  - TestCaseBase: 简单用例基类 (前置/执行/后置/断言), 供 CV/CC 等独立用例骨架使用。
  - TestStrategyBase: 测试策略基类, 统一 TestEngine 各测试循环
    (_test_loop / _ocp_test_loop / _cpscan_test_loop / 动态响应等) 的模板方法与异常恢复。
    流程: setup() -> execute() -> 异常时 cleanup() -> finally 重置运行标志并 emit done。
"""
import time
from abc import ABCMeta, abstractmethod

from src.core.exceptions import TestFailedError


class TestCaseBase:
    """测试用例基类"""

    def __init__(self, name='TestCase', context=None):
        self.name = name
        self.context = context
        self.passed = None    # None=未运行, True=通过, False=失败
        self.error = None     # 错误信息
        self.duration = 0     # 耗时(秒)

    # ---- 流程方法 (子类可重写) ----
    def setup(self):
        """前置准备 (连接仪器、设置初始状态等)"""
        pass

    def execute(self):
        """执行测试 (子类必须实现)"""
        raise NotImplementedError('%s.execute() not implemented' % self.__class__.__name__)

    def teardown(self):
        """后置清理 (断开连接、恢复状态等)"""
        pass

    # ---- 断言工具 ----
    def assert_equal(self, actual, expected, msg=''):
        """断言相等"""
        if actual != expected:
            raise TestFailedError(item=self.name, expected=str(expected),
                                  actual=str(actual), detail=msg)

    def assert_range(self, value, min_val, max_val, msg=''):
        """断言数值在范围内"""
        if value is None or value < min_val or value > max_val:
            raise TestFailedError(item=self.name, expected='[%s, %s]' % (min_val, max_val),
                                  actual=str(value), detail=msg)

    def assert_true(self, cond, msg=''):
        """断言为真"""
        if not cond:
            raise TestFailedError(item=self.name, detail=msg or 'assert_true failed')

    def assert_not_none(self, value, msg=''):
        """断言非空"""
        if value is None:
            raise TestFailedError(item=self.name, detail=msg or 'value is None')

    # ---- 运行入口 ----
    def run(self):
        """执行完整测试流程, 返回 bool"""
        t0 = time.time()
        try:
            self.setup()
            self.execute()
            self.passed = True
        except Exception as e:
            self.passed = False
            self.error = str(e)
        finally:
            try:
                self.teardown()
            except Exception as e:
                if self.passed:
                    self.passed = False
                    self.error = 'teardown error: %s' % e
            self.duration = time.time() - t0
        return self.passed

    def result_dict(self):
        """返回结果字典"""
        return {
            'name': self.name,
            'passed': self.passed,
            'error': self.error,
            'duration': round(self.duration, 3),
        }


# ============================================================
# 测试策略基类: 统一 TestEngine 测试循环的模板方法与异常恢复
# ============================================================
class TestStrategyBase(metaclass=ABCMeta):
    """所有测试类型的策略基类, 定义模板方法和统一清理。

    统一 TestEngine 中各测试循环的公共模式:
      AC 设置 -> PD 设置 -> 负载设置 -> 等待稳定 -> 采集 -> 记录 -> 截图
      -> 异常: 归零 + 关输出 + 停动态 + 断PD + emit error + emit done
      -> finally: running = False

    子类只需实现 setup()/execute()/test_name(), 清理与安全读取由基类提供。
    正常收尾 (关输出/断PD) 应在 execute() 末尾完成, cleanup() 仅在异常路径调用。
    """

    def __init__(self, engine):
        self.engine = engine
        # 容错解析 _elog: 优先 engine 属性, 回退模块级, 最后 print
        elog = getattr(engine, '_elog', None)
        if elog is None:
            try:
                from src.core.test_engine import _elog as _mod_elog
                elog = _mod_elog
            except Exception:
                elog = print
        self._elog = elog
        self._emit = engine._emit if hasattr(engine, '_emit') else lambda *a: None
        self.running = True   # 测试运行标志
        self.err_count = 0    # 错误计数 (子类可在 execute() 中累加)

    # ---- 模板方法 ----
    def run(self, config):
        """模板方法: 统一测试流程 (setup -> execute -> 异常恢复 -> 收尾)

        done 统一在 finally 中 emit 一次, 避免正常/异常双发或漏发。
        """
        try:
            self.setup(config)
            self.execute(config)
        except Exception as e:
            self._elog('%s异常: %s' % (self.test_name(), e))
            try:
                self.cleanup()
            except Exception as ce:
                self._elog('%s cleanup异常: %s' % (self.test_name(), ce))
            self._emit('error', '%s异常终止' % self.test_name(), str(e))
        finally:
            self.running = False
            self._emit('done', self.err_count)

    # ---- 子类必须实现 ----
    @abstractmethod
    def setup(self, config):
        """测试前准备 (AC 设置、PD 设置、负载初始化等)"""
        pass

    @abstractmethod
    def execute(self, config):
        """执行测试 (循环采集数据点 / 阶梯扫描等)

        正常收尾 (关输出、断PD) 应在此方法末尾完成。
        """
        pass

    @abstractmethod
    def test_name(self):
        """返回测试名称 (用于日志与错误提示)"""
        pass

    # ---- 统一安全清理 (异常退出时调用) ----
    def cleanup(self):
        """统一安全清理, 覆盖各测试循环 except/finally 的公共动作。

        提取自 _test_loop / _ocp_test_loop / _cpscan_test_loop / 动态响应循环的
        公共模式 (4 个循环中 3 个采用此轻量清理)。遵循"先停动态再归零, 先归零
        再关输出"原则, 防止带载异常退出。每步独立 try/except, 单步失败不阻断
        后续清理。

        注意: 本方法仅关闭输出/断开 PD, 不调用 safe_shutdown (不断开 ac/pwr/
        dmm/load 连接), 以符合"测试后连接由用户手动断开"的偏好。需要完全
        断开仪器的场景 (如 _cpscan_test_loop) 请显式调用 self.safe_shutdown()。
        """
        # 1. 停止动态负载 (先停动态, 避免动态模式覆盖后续 set_current)
        try:
            if hasattr(self.engine, 'load') and self.engine.load is not None \
                    and hasattr(self.engine.load, 'stop_dynamic_mode'):
                self.engine.load.stop_dynamic_mode()
        except Exception:
            pass
        # 2. 负载归零 + 关输出 (先归零再关输出, 防止带载关断)
        try:
            if hasattr(self.engine, 'load') and self.engine.load is not None:
                self.engine.load.set_current(0)
                self.engine.load.set_output(False)
        except Exception:
            pass
        # 3. 关 AC 输出
        try:
            if hasattr(self.engine, 'ac') and self.engine.ac is not None:
                self.engine.ac.set_output(False)
        except Exception:
            pass
        # 4. 关功率计积分模式
        try:
            if hasattr(self.engine, 'pwr') and self.engine.pwr is not None \
                    and hasattr(self.engine.pwr, 'set_integration'):
                self.engine.pwr.set_integration(False)
        except Exception:
            pass
        # 5. 断开 PD 诱骗器
        try:
            if hasattr(self.engine, 'pd') and self.engine.pd is not None:
                self.engine.pd.disconnect()
        except Exception:
            pass

    def safe_shutdown(self):
        """完全安全关机: 停测量线程 + 关输出 + 断开所有仪器连接。

        对应 TestEngine.safe_shutdown()。仅在需要彻底断开仪器的场景调用
        (如 _cpscan_test_loop 异常路径), 默认 cleanup() 不会调用此方法,
        以保留仪器连接供用户手动管理。
        """
        try:
            if hasattr(self.engine, 'safe_shutdown'):
                self.engine.safe_shutdown()
        except Exception:
            pass

    # ---- 安全操作封装 (供子类 execute() 调用) ----
    def safe_set_ac(self, v, f):
        """安全设置 AC 电压/频率并开输出 (含 0.5s 稳定等待)"""
        self.engine.ac.set_vf(v, f)
        self.engine.ac.set_output(True)
        time.sleep(0.5)

    def safe_set_load(self, cur, wait=0.5):
        """安全设置负载电流 (含稳定等待)"""
        self.engine.load.set_current(cur)
        time.sleep(wait)

    def safe_read_dmm(self):
        """安全读万用表电压, 失败返回 None"""
        try:
            return self.engine.dmm.read_voltage()
        except Exception:
            return None

    def safe_read_load_vi(self):
        """安全读负载 V/I/P, 失败返回 (None, None, None)"""
        try:
            return self.engine.load.read_vi()
        except Exception:
            return (None, None, None)

    def safe_read_pwr(self):
        """安全读功率计, 失败返回 None"""
        try:
            return self.engine.pwr.read_power()
        except Exception:
            return None

    # ---- 运行控制 ----
    def is_running(self):
        """检查测试是否应继续运行 (自身标志 + 引擎标志)"""
        return self.running and getattr(self.engine, 'running', False)

    def stop(self):
        """停止测试"""
        self.running = False
