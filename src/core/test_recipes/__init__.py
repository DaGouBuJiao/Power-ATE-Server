# -*- coding: utf-8 -*-
"""官方配方库: 每类单项测试翻译为自由组合单元组成的步骤配方。

设计:
- 展示/编辑配方 — 每种单项测试生成可展示、编辑的步骤列表。未修改的默认
  配方由 LifecycleServices 使用该类型的原生流程执行，共享同一测量算法；
  用户修改后的步骤列表由 RecipeLanguage/RecipeActions 解释执行。定制配方
  保留显式步骤语义，不宣称与原生流程所有时序和保护策略等价。
- 惰性注册 — 各子模块 (aging / efficiency_ripple_dynamic / protection /
  waveform) 在并行开发期可能尚未落地, 包导入不得因此失败: TEST_RECIPES 首次
  经 build_recipe 调用时延迟 import 填充, 缺失的子模块/构建函数跳过不注册,
  落地后自动可用 (缺哪个跳过哪个, 已注册的直接调用)。
- 构建函数命名约定 (子模块落地时按此命名即可自动注册): build_<test_type>_recipe,
  如 build_aging_recipe / build_ocp_recipe。

变量命名约定 (所有子模块必须遵守; record/sampler 的 fields 用 {{变量}} 引用):
- vf_groups 组 → 配方变量 `vf` / `f`
- pd_v_list 档位 → `pdv` (无 PD 的点用空串 '')
- 电流点 → `cur`
- use_pd → `use_pd`
- rated_current / rated_map 解析出的额定电流 → `rated_current`
- fast_charge_protocol → `proto`
- 其余参数按旧循环 config 键名直用
"""
import importlib
from src.domain.test_types import normalize_test_type

# test_type → (子模块名, 构建函数名); 构建函数名遵循 build_<test_type>_recipe 约定。
_SUBMODULE_BUILDERS = {
    'aging':          ('aging',                     'build_aging_recipe'),
    'efficiency':     ('efficiency_ripple_dynamic', 'build_efficiency_recipe'),
    'ripple':         ('efficiency_ripple_dynamic', 'build_ripple_recipe'),
    'dynamic':        ('efficiency_ripple_dynamic', 'build_dynamic_recipe'),
    'ocp':            ('protection',                'build_ocp_recipe'),
    'cpscan':         ('protection',                'build_cpscan_recipe'),
    'short':          ('protection',                'build_short_recipe'),
    'vds_primary':    ('waveform',                  'build_primary_vds_recipe'),
    'vds_secondary':  ('waveform',                  'build_secondary_vds_recipe'),
    'zvs':            ('waveform',                  'build_zvs_recipe'),
    'cs':             ('waveform',                  'build_cs_recipe'),
}

# test_type → builder 函数 (惰性填充; 并行开发期缺失子模块不注册)
TEST_RECIPES: dict[str, callable] = {}


def _lazy_register():
    """首次调用时逐个延迟 import 子模块并注册已落地的构建函数。

    子模块缺失 (ImportError, 并行开发期文件未落地) 或构建函数未实现时跳过
    对应 test_type, 不注册; 未注册的类型后续调用会重试, 落地后自动可用。
    """
    for _ttype, (_mod, _fn) in _SUBMODULE_BUILDERS.items():
        if _ttype in TEST_RECIPES:
            continue
        try:
            _mod_ref = importlib.import_module('.%s' % _mod, __name__)
        except ImportError:
            continue
        _builder = getattr(_mod_ref, _fn, None)
        if callable(_builder):
            TEST_RECIPES[_ttype] = _builder


def build_recipe(test_type, config):
    """构建指定测试类型的官方配方步骤列表 (惰性注册入口)。

    首次调用时延迟 import 各子模块填充 TEST_RECIPES; 已注册的类型直接调用
    对应 builder; 未知/未落地类型抛 ValueError('未知测试类型: <type>')。
    """
    _lazy_register()
    builder = TEST_RECIPES.get(normalize_test_type(test_type))
    if builder is None:
        raise ValueError('未知测试类型: %s' % (test_type,))
    return builder(config)


# 供后续 API 层使用的同义别名
default_recipe = build_recipe
