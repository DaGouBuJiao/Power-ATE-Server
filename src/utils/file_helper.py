# -*- coding: utf-8 -*-
"""
CSV 工具模块
提供 CSV 文件写入功能 (UTF-8 BOM 编码, 兼容 Excel)
"""
import os, csv


def export_csv(path, headers, data):
    """写入 CSV 文件
    Args:
        path: 输出文件路径
        headers: 表头列表
        data: 数据行列表 (每行为列表)
    """
    dir_path = os.path.dirname(path)
    if dir_path and not os.path.exists(dir_path):
        os.makedirs(dir_path, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(headers)
        for row in data:
            w.writerow(row)
