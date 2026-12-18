# -*- coding: utf-8 -*-
"""
恒压测试用例: 5V 输出
示例骨架, 实际测试逻辑由 TestEngine._test_loop 处理
"""
from src.test_cases.base.test_case_base import TestCaseBase


class CV5VTest(TestCaseBase):
    def __init__(self, context=None):
        super().__init__(name='CV_5V', context=context)

    def execute(self):
        """执行 5V 恒压测试"""
        # TODO: 实现 5V 恒压测试逻辑
        # 当前由 TestEngine._test_loop 处理, 此处为用例化骨架
        pass
