# Power ATE Server

[Circuit Viewer for Mac · 图纸](https://github.com/DaGouBuJiao/Circuit-Viewer-for-Mac) 可独立运行，支持离线查看原理图、PCB、CAD 图纸和三维模型。

**用浏览器控制电源测试台，从设定负载到导出报告。**  
A local web workbench for automated power supply testing.

把交流源、电子负载、功率计和示波器接到同一台主机，在网页里配置仪器、组织测试步骤、查看实时读数并导出结果。服务端使用 Python 和 Flask，工作台使用 Vue 3 和 Vite。

## 可以做什么

| 场景 | 测试流程 |
| --- | --- |
| 效率与能效 | 组织输入电压和负载点，记录稳态数据，计算效率并对照参考门限 |
| 过流保护 | 分步调节负载，记录触发点与恢复情况 |
| 纹波与动态响应 | 配置示波器采集，关联工况与波形 |
| 批量测试 | 组合测试步骤，查看进度，汇总记录并导出报告 |

驱动源码包括 IT7324、Chroma 61602、IT8514B、IT8512BG 和 Siglent SDS 等设备。具体型号、固件和接口需要在目标台架核实。能效门限供研发比较，不能作为认证结论。

## 本地启动

建议使用 Python 3.12、Node.js 22.12 以上及 npm。以下命令适用于 macOS 和 Linux。USB 仪器通信还需要系统安装 libusb。

```sh
git clone https://github.com/DaGouBuJiao/Power-ATE-Server.git
cd Power-ATE-Server
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-server.txt
(cd frontend && npm ci && npm run build)
python serve.py
```

首次运行按终端提示设置密码，然后打开 [本地工作台](http://127.0.0.1:8080)。启动器将配置、登录凭据和运行数据目录指向用户主目录下的 `~/.power-ate-server`。可用 `POWERTEST_PORT=8081 python serve.py` 切换端口。按 Ctrl+C 停止服务。

**首次检查请保持仪器断开。** 启动器仅监听本机，关闭自动连接和插座定时任务。可先登录查看仪器设置和测试页面。连接实物前应由熟悉设备的人员核对接线、量程、限值、保护与独立急停。手动操作可能使设备输出带电。不要将控制接口直接暴露到公网。

## 离线测试

```sh
python -m pip install pytest
python -m pytest -q tests
```

测试覆盖能效判定、效率采样计划和过流保护逻辑。硬件通信、实际带载、测量精度及安全保护需要单独验证。

## 源码导航

- [仪器驱动](src/instruments/) 与 [测试流程](src/core/testing/)
- [判定规则](src/domain/) 与 [报告生成](src/report/)
- [HTTP 接口](src/api/) 与 [网页工作台](frontend/src/)

此仓库提供独立的电源测试服务端版本。不包含现场配置、测量记录、内部分发包、移动客户端、会议、AI 助手、物料库和专用设计工具。请勿在问题反馈中提交真实凭据、客户信息或未经处理的测试报告。

## 许可

项目使用 [MIT License](LICENSE)。内置报告图表组件 Chart.js 3.9.1 保留[原许可](third_party/Chart.js-LICENSE.md)。其他依赖遵循各自的许可证。
