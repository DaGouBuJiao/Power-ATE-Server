# 图纸 · macOS 1.2.2

在 Apple Silicon Mac 上离线查看 Altium、Protel、DWG、DXF 和 STEP 等图纸。无需启动 ATE 服务。部分早期格式只支持查看。

- [使用说明](使用说明.md) · [构建与测试](构建与验证.md) · [格式兼容性](兼容性与验证.md)
- [应用入口](app/main.cjs) · [Mac 界面](ui/) · [图纸模块](src/) · [格式适配](compat/)

在此目录按构建说明安装依赖并运行 `npm run build`，生成的应用位于 `dist/图纸.app`。第三方引擎、字体及配套源码遵循 [vendor 目录](assets/mobile/vendor/) 中各自的许可。
