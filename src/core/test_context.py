# -*- coding: utf-8 -*-
"""
全局测试上下文: 共享仪器实例、测试数据、环境变量

设计目的: 在一次测试运行中, 让各测试用例共享仪器连接和数据,
避免重复连接和资源竞争。

注意: 当前 TestEngine 类已内置仪器管理 (self.ac, self.pwr 等)
本模块为后续用例化重构预留, 当前不强制使用。
"""
import threading
from src.core.exceptions import ConfigurationError


class TestContext:
    """全局测试上下文 (单例模式)"""

    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        # 仪器实例字典 {name: instrument}
        self.instruments = {}
        # 测试数据列表 [{point, pin, vout, iout, pout, eff, ...}]
        self.test_data = []
        # 环境变量 {key: value}
        self.env = {}
        # 数据锁
        self.data_lock = threading.Lock()
        # 当前测试配置
        self.config = {}
        # 测试运行标志
        self.running = False

    # ---- 仪器管理 ----
    def register_instrument(self, name, instrument):
        """注册仪器实例"""
        with self.data_lock:
            self.instruments[name] = instrument

    def get_instrument(self, name):
        """获取仪器实例, 不存在返回 None"""
        return self.instruments.get(name)

    def clear_instruments(self):
        """清空仪器实例"""
        with self.data_lock:
            self.instruments.clear()

    # ---- 数据管理 ----
    def add_data(self, point):
        """添加测试数据点"""
        with self.data_lock:
            self.test_data.append(point)

    def get_data(self):
        """获取所有测试数据 (副本)"""
        with self.data_lock:
            return list(self.test_data)

    def clear_data(self):
        """清空测试数据"""
        with self.data_lock:
            self.test_data.clear()

    # ---- 环境变量 ----
    def set_env(self, key, value):
        """设置环境变量"""
        self.env[key] = value

    def get_env(self, key, default=None):
        """获取环境变量"""
        return self.env.get(key, default)

    # ---- 配置管理 ----
    def set_config(self, config):
        """设置测试配置"""
        if not isinstance(config, dict):
            raise ConfigurationError('config must be dict')
        self.config = config

    def get_config(self, key, default=None):
        """获取配置项"""
        return self.config.get(key, default)

    # ---- 重置 ----
    def reset(self):
        """重置上下文 (不清除仪器)"""
        with self.data_lock:
            self.test_data.clear()
        self.env.clear()
        self.config = {}
        self.running = False
