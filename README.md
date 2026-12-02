# LockXTimePlus

Lock-screen clock X/Y stretching, derived from [xien999/LockXTime](https://github.com/xien999/LockXTime).

作者：**Ning&xien999** · MIT. Upstream copyright notice is preserved in `LICENSE`.

## 改造内容

- 保留横向/纵向 0.5–3.0 倍拉伸，默认 1.0；仅作用于 SpringBoard 的 `CSProminentTimeView`。
- 设置统一使用同一偏好域、相同键名及 CFPreferences 读写；过滤非数字、NaN、Infinity 和越界值。
- 设置即时通知主线程更新。上游 `Apply & Respring` 替换为“立即应用”：不调用私有注销 API，不启动外部命令，不自动重启桌面。
- 按视图维护重入保护，先恢复自有变换再执行系统布局，避免反复 layout 叠加拉伸。
- 保留原生非单位变换；关闭、还原默认及离开窗口会恢复仍由本插件持有的变换，系统更新优先。
- 用弱引用追踪已显示时钟。钩子在验证方法 ABI 后只安装一次，类或钩子引擎缺失时不修改系统视图。
- 单独包标识 `com.ning.lockxtimeplus`，与原版 `com.xien999.lockxtime` 冲突，避免同时叠加。

这是**视图缩放**，不是 iOS 26 原生字形重排，也不包含液态玻璃。没有加入无效的 `m34` 伪透视。

## 已知问题处理的边界

移除了源码中不安全的注销路径，并统一偏好读写、修复变换叠加和恢复问题。但没有上游随机设置崩溃的设备日志，不能宣称覆盖了所有未知根因。

`tests/run_uikit.py` 在 iOS Simulator 的真实 UIKit 中验证钩子安装、参数校验、布局幂等、原生变换恢复和窗口生命周期；这不等于已在真实 SpringBoard 或用户设备验证。iOS 14 只表示编译最低版本，实际功能需要目标系统存在 `CSProminentTimeView`。不保证所有 iOS/其它时钟插件组合兼容。

## 构建与安装

GitHub Actions 仅 `workflow_dispatch` 手工触发，不因 push 自动构建。`macos-15-intel`（x64，交叉编译 arm64/arm64e）原生编译、签名并分别打包：

- `iphoneos-arm64`：普通 rootless，文件位于 `var/jb/`。
- `iphoneos-arm64e`：RootHide；独立处理路径、依赖及签名，并检查真实 arm64e ABI。

构建步骤和依赖见 `.github/workflows/build.yml` 与 `tools/`。本地资源检查：

```sh
python3 tests/check_source.py
```

安装前先卸载原版 LockXTime。此仓库不会自动安装、注入、注销或上传软件源。默认图标沿用上游素材，导出设置入口 29/58/87 与包图标 128/256/512。

## 来源

上游原始提交记录在 `UPSTREAM_COMMIT`。上游仓库及分支未修改；本仓库是独立衍生工程。
