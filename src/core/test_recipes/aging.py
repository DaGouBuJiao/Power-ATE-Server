# -*- coding: utf-8 -*-
"""老化温度曲线测试官方配方 (sampler 单元)。

与旧循环 (test_engine._aging_test_loop) 的差异:
- 旧循环自管 SH-X 串口 (连接/重连/断开 + 健康检查暂停/恢复) 并直接驱动
  temp_meter/load 采样、逐条 append aging_records; 配方把「每 interval 读
  一次温度 + 负载回读并记录」翻译为单个 sampler 步骤, 由自由组合引擎
  (test_engine._fc_run_sampler) 执行: 每拍构造采样上下文变量
  (elapsed/temp.ch1~8/load_v/load_i) 合并进 _fc_vars, fields 模板经
  _fc_resolve 解析后按 _fc_record 同款机制追加 aging_records
  (n/timestamp 自动补)。
- 温度仪串口重连容错: 旧循环有 5s 超时守护线程重连 + 连续失败计数; 配方
  模式下由引擎重试机制近似 — sampler 每拍读温度, 异常/未连接时该拍温度
  字段为 None, 不影响负载回读与后续拍, 整体循环不中断。
- 串口参数 (port/baud) 无法用步骤表达: 配方不含串口参数, 由运行入口在
  引擎侧应用 (与旧循环 config 语义一致: temp_meter.port/baud/num_channels)。

config 键 (默认值与 api_run_aging / _aging_test_loop 一致):
    channel_names: [str]  通道名列表 (决定温度字段数 temp.ch1..N, 默认 8 通道)
    duration_sec:  int    采样总时长秒 (默认 7200)
    interval_sec:  float  采样间隔秒 (默认 1.0)
"""
_DEFAULT_CHANNELS = ['CH%d' % (i + 1) for i in range(8)]


def build_aging_recipe(config):
    """构建老化配方: 单个 sampler 单元, fields 覆盖老化记录 schema。

    采样上下文变量 (引擎 _fc_run_sampler 每拍写入 _fc_vars):
        elapsed      已采样时长秒
        temp.ch1..N  各通道温度 (通道缺/NaN/读失败 → None)
        load_v/load_i 负载端电压/电流回读 (失败 → None)
    fields 键名与旧循环记录数据一一对应 (elapsed/温度通道/负载回读),
    n/timestamp 由 _fc_record 自动补, 不在 fields 中声明。
    """
    channel_names = config.get('channel_names')
    if not isinstance(channel_names, (list, tuple)) or not channel_names:
        channel_names = list(_DEFAULT_CHANNELS)
    num_ch = len(channel_names)
    fields = {'elapsed': '{{elapsed}}', 'names': list(channel_names),
              'temps': ['{{temp.ch%d}}' % (i + 1) for i in range(num_ch)],
              'vout': '{{load_v}}', 'iout': '{{load_i}}'}
    for i in range(num_ch):
        fields['temp.ch%d' % (i + 1)] = '{{temp.ch%d}}' % (i + 1)
    fields['load_v'] = '{{load_v}}'
    fields['load_i'] = '{{load_i}}'
    # 时长/间隔校验 (修复109 用户角度边界测试发现): 0/负数时长会构建出 0 秒老化
    # 配方, 统一回退默认 7200s; 超大值 (>86400s=24h) 也回退; 小正数保留 (短时长
    # 有合法用途 — 单测 sampler 0.5s/实机快速验证, 旧循环 60s 下限是 API 层防呆,
    # 配方引擎层不限制)
    try:
        duration_sec = float(config.get('duration_sec', 7200))
    except (TypeError, ValueError):
        duration_sec = 7200
    if duration_sec <= 0 or duration_sec > 86400:
        duration_sec = 7200
    try:
        interval_sec = float(config.get('interval_sec', 1.0))
    except (TypeError, ValueError):
        interval_sec = 1.0
    if interval_sec <= 0:
        interval_sec = 1.0
    return [{
        'type': 'sampler',
        'test_type': 'aging',
        'interval_s': interval_sec,
        'duration_s': duration_sec,
        'fields': fields,
    }]
