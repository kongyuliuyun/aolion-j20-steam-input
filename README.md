# 澳加狮 J20 控制台 · AOLION J20 Steam Input

**让 Steam 把 J20 的左右背键显示为可单独设置的 L5 和 R5。** 支持 Windows 2.4G 接收器、手柄改键、键盘映射、蓝牙硬件宏和系统托盘。

[下载 Windows x64 版](https://github.com/kongyuliuyun/aolion-j20-steam-input/releases/latest) · [安装与还原](docs/INSTALL.md) · [常见问题](docs/FAQ.md) · [English](README.en.md)

![J20 控制台设备概览，左背键 ML 对应 L5，右背键 MR 对应 R5](docs/images/overview.png)

## 能解决什么问题？

如果你的 J20 左背键没有反应，右背键和按下右摇杆发出同一信号，直接在 Steam 里改 RS 会连带改变摇杆。这个工具先让左右背键各发一组可识别的短按，再把它们转换成虚拟手柄的独立按钮。Steam 布局编辑器会显示两行扩展按键。

| 实体输入 | 接收器报告 | Steam Input |
| --- | --- | --- |
| 左背键 ML | LS 与 LB 同帧按下 | L5 |
| 右背键 MR | RS 与 RB 同帧按下 | R5 |
| 单按 LS、RS、LB、RB | 各自的普通按键 | 原功能 |

**使用边界**　手动在同一帧按出上述组合也可能触发背键。硬件发的是短按宏，不能还原背键的真实按住时长。桥接需在后台运行，关窗口会收进托盘。

**左右手柄电量**　「设备概览」通过电脑蓝牙显示每侧的四档电量和充电状态。唤醒手柄后可点「刷新电量」。[读取条件与故障排查](docs/SETTINGS.md#左右手柄电量)

## 第一次使用

**4.4.1** 支持未安装 Steam 时启动控制台。安装版在「应用设置」提供自启检测、修复和登录启动记录。[自启排查步骤](docs/SETTINGS.md#开机自启与卸载)

下载页提供已发布的版本，使用前请核对版本号。需要自行编译时，参阅[构建与测试](docs/BUILD.md)。

1. 确认适用范围。已验证 Windows x64、Steam 桌面客户端、J20 固件 `2.01`、接收器 `0079:181C`，蓝牙名称为 `AL-J20-L` 和 `AL-J20-R`。其他模式和固件尚未验证。
2. 阅读[驱动和安装说明](docs/INSTALL.md)，需要桥接时确认 ViGEmBus 已安装。运行 `J20Hub-Setup-4.4.1.exe`，安装后从开始菜单启动。程序为中文界面，未签名。
3. 在「蓝牙背键」逐侧读取、备份并写入桥接组合。已有正确组合可跳过写入。日常游戏用 2.4G 即可。
4. 退出游戏，在「Steam 设置」启用映射。Steam 会重启。到游戏的「编辑布局 → 按键 → 扩展按键」为 L5、R5 分别添加指令。

> **停用或卸载前**，先在「Steam 设置」点「还原 Steam 设置」。仅退出程序会让 Steam 继续忽略原接收器。[手动恢复步骤](docs/FAQ.md#手动恢复-steam)

## 界面与文档

| [按键映射](docs/INSTALL.md#按键映射) | [蓝牙背键](docs/INSTALL.md#设置背键宏) |
| --- | --- |
| ![按键学习与键盘输出](docs/images/mapping.png) | ![左右手柄硬件宏设置](docs/images/bluetooth.png) |

| [休眠、安装和登录自启](docs/SETTINGS.md) | [双柄连接与休眠排查](docs/DUAL.md) |
| --- | --- |
| ![应用设置](docs/images/settings.png) | ![双柄连接](docs/images/dual.png) |

- [实现思路](docs/DESIGN.md) 解释输入报告、双键识别、虚拟手柄及 SDL 映射。
- [AL-D1 接收器电量实测](research/AL-D1/README.md) 记录四种 USB 身份、双柄充电对照和离线验证结果。
- [构建与测试](docs/BUILD.md) 提供 Windows 环境、依赖准备、打包命令和回归测试。
- [更新记录](CHANGELOG.md) · [反馈问题](https://github.com/kongyuliuyun/aolion-j20-steam-input/issues/new/choose) · [第三方组件](third_party/README.md)

非官方社区项目，与设备厂商及 Valve 无隶属关系。项目自有代码采用 [MIT](LICENSE) 许可。
