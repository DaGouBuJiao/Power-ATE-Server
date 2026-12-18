"""Interpreter diagnostics, without importing an application or devices."""
import sys


def interpreter_warning(runtime=sys):
    """Return a visible hint for an unfrozen process outside a virtual env."""
    if getattr(runtime, 'frozen', False):
        return ''
    if getattr(runtime, 'prefix', None) != getattr(runtime, 'base_prefix', None):
        return ''
    executable = getattr(runtime, 'executable', '') or '未知解释器'
    return ('服务未使用虚拟环境（%s），依赖可能不完整；请使用部署 venv 或项目 .venv 启动。'
            % executable)
