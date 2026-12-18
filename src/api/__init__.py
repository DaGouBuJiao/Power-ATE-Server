# -*- coding: utf-8 -*-
"""
API Blueprint 包
将 main.py 中的路由按职责拆分到独立 Blueprint 文件:
  - bp_connect : 设备连接/断开 (/api/connect, /api/disconnect)
  - bp_control : 仪器控制 (/api/ac/*, /api/load/*, /api/dmm/*, /api/pwr/*)
  - bp_test    : 测试执行 (/api/run, /api/stop, /api/run/*, /api/mock*)
所有共享状态通过 src.core.app_state 引用。
"""
