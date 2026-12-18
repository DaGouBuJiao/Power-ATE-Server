# -*- coding: utf-8 -*-
"""
自定义异常: 通信超时、测试失败、参数越界等

所有测试相关代码应使用本模块定义的异常, 便于上层统一捕获和处理。
"""


class TestError(Exception):
    """测试基础异常"""
    pass


class CommunicationError(TestError):
    """通信异常 (超时、连接断开、指令错误等)"""
    def __init__(self, device='', cmd='', detail=''):
        self.device = device
        self.cmd = cmd
        self.detail = detail
        msg = '%s' % device
        if cmd:
            msg += ' cmd=%s' % cmd
        if detail:
            msg += ' %s' % detail
        super().__init__(msg)


class DeviceConnectionError(CommunicationError):
    """连接失败异常"""
    pass


class DeviceTimeoutError(CommunicationError):
    """通信超时异常"""
    def __init__(self, device='', timeout_ms=0, detail=''):
        self.timeout_ms = timeout_ms
        # 只把超时信息作为 detail 传给父类, 设备名由父类拼接一次, 避免重复出现
        detail_msg = 'timeout(%dms)' % int(timeout_ms)
        if detail:
            detail_msg += ' %s' % detail
        super().__init__(device=device, detail=detail_msg)


class TestFailedError(TestError):
    """测试失败异常 (断言不通过、指标超标等)"""
    def __init__(self, item='', expected='', actual='', detail=''):
        self.item = item
        self.expected = expected
        self.actual = actual
        msg = '%s failed' % item if item else 'test failed'
        # is not None 保留 0/空串以外有效值; 同时排除默认空串, 保持未传参时不显示
        if (expected is not None and expected != '' and
                actual is not None and actual != ''):
            msg += ' (expected=%s, actual=%s)' % (expected, actual)
        if detail:
            msg += ' %s' % detail
        super().__init__(msg)


class ParameterError(TestError):
    """参数越界/无效异常"""
    def __init__(self, param='', value='', valid_range='', detail=''):
        self.param = param
        self.value = value
        self.valid_range = valid_range
        msg = 'invalid param %s=%s' % (param, value)
        if valid_range:
            msg += ' (valid: %s)' % valid_range
        if detail:
            msg += ' %s' % detail
        super().__init__(msg)


class InstrumentNotFoundError(TestError):
    """仪器未找到异常"""
    def __init__(self, device='', detail=''):
        self.device = device
        msg = '%s not found' % device if device else 'instrument not found'
        if detail:
            msg += ' %s' % detail
        super().__init__(msg)


class ConfigurationError(TestError):
    """配置错误异常"""
    pass
