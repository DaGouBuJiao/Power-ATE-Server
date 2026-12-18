# -*- coding: utf-8 -*-
"""
测试套件管理: 用例分组、筛选、批量执行

设计目的: 将测试用例按功能模块分组 (CV/CC/保护等), 支持批量执行和结果汇总。

注意: 当前 TestEngine 已内置测试流程 (_test_loop), 本模块为后续用例化重构预留。
"""
import threading
from src.core.test_context import TestContext


class TestCaseWrapper:
    """测试用例包装器"""

    def __init__(self, name, func, group='default', tags=None):
        self.name = name
        self.func = func
        self.group = group
        self.tags = tags or []
        self.result = None  # None=未运行, True=通过, False=失败
        self.error = None

    def run(self, context=None):
        """执行用例"""
        ctx = context or TestContext()
        try:
            self.func(ctx)
            self.result = True
            return True
        except Exception as e:
            self.result = False
            self.error = str(e)
            return False


class TestSuite:
    """测试套件: 管理多个测试用例"""

    def __init__(self, name='default'):
        self.name = name
        self.cases = []
        self._lock = threading.Lock()
        self.results = []

    def add_case(self, case):
        """添加用例"""
        if not isinstance(case, TestCaseWrapper):
            raise TypeError('case must be TestCaseWrapper')
        with self._lock:
            self.cases.append(case)

    def add_cases(self, cases):
        """批量添加用例"""
        for c in cases:
            self.add_case(c)

    def filter_by_group(self, group):
        """按组筛选, 返回新套件"""
        suite = TestSuite('%s:%s' % (self.name, group))
        suite.cases = [c for c in self.cases if c.group == group]
        return suite

    def filter_by_tag(self, tag):
        """按标签筛选, 返回新套件"""
        suite = TestSuite('%s#%s' % (self.name, tag))
        suite.cases = [c for c in self.cases if tag in c.tags]
        return suite

    def run_all(self, context=None, stop_on_fail=False):
        """
        批量执行所有用例
        Args:
            context: 测试上下文, 默认单例
            stop_on_fail: 失败时是否停止
        Returns:
            (passed: int, failed: int)
        """
        ctx = context or TestContext()
        passed = 0
        failed = 0
        with self._lock:
            cases = list(self.cases)

        for case in cases:
            ok = case.run(ctx)
            self.results.append({
                'name': case.name,
                'group': case.group,
                'passed': ok,
                'error': case.error,
            })
            if ok:
                passed += 1
            else:
                failed += 1
                if stop_on_fail:
                    break
        return passed, failed

    def summary(self):
        """返回结果摘要 dict"""
        total = len(self.results)
        passed = sum(1 for r in self.results if r['passed'])
        failed = total - passed
        return {
            'total': total,
            'passed': passed,
            'failed': failed,
            'pass_rate': (passed / total * 100) if total > 0 else 0,
        }
