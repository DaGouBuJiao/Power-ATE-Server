"""Measurement contract constants shared by runners and API compatibility."""
RIPPLE_SCOPE_CHANNEL = 3

RIPPLE_SCOPE_ATTN = 1

_RIPPLE_VPP_MIN = 1e-6  # 只要是正数就接受

_RIPPLE_VPP_MAX = 5.0   # 远超任何合理纹波, 仅拦截"把输出电压读成纹波"这类错误
