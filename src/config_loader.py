# -*- coding: utf-8 -*-
"""
配置加载器: 统一读取 configs/ 目录下的 YAML 配置

注意: 当前运行时配置仍通过 _config.json (前端 /api/config 读写)
本模块为后续将配置迁移到 YAML 的基础, 当前仅提供 load_yaml 工具函数
"""
import os, sys
from typing import Any, Dict
from src.runtime_paths import config_path

try:
    import yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False


def _project_root() -> str:
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def configs_dir() -> str:
    """返回 configs/ 目录绝对路径"""
    return config_path(legacy=os.path.join(_project_root(), 'configs'))


def load_yaml(name: str) -> Dict[str, Any]:
    """
    加载 configs/<name>.yaml 配置文件

    Args:
        name: 配置文件名 (不含 .yaml 后缀), 如 'global_config'

    Returns:
        配置字典; 文件不存在或 YAML 未安装时返回空 dict

    Raises:
        FileNotFoundError: 仅当 strict=True 时 (本函数默认不抛)
    """
    if not _HAS_YAML:
        return {}
    fname = name if name.endswith('.yaml') else name + '.yaml'
    path = os.path.join(configs_dir(), fname)
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f) or {}
    return data if isinstance(data, dict) else {}


def load_global_config() -> Dict[str, Any]:
    """加载全局配置"""
    return load_yaml('global_config')


def load_instruments_config() -> Dict[str, Any]:
    """加载仪器配置"""
    return load_yaml('instruments')


def load_test_params() -> Dict[str, Any]:
    """加载测试参数配置"""
    return load_yaml('test_params')
