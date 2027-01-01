# AL-D1 接收器固件线索与 ATK 电量读取移植评估

2026-12-27 · 澳加狮 J20 · Windows 实测与公开资料

**结论**　现有三种游戏模式都不满足 ATK 战斧 USB 读取器的接口要求。历史设备 Receiver Update 的用法页也不同。可以复用设备筛选、回复匹配和读数校验的设计。尚无证据可复用战斧的查询命令、电量档位表或左右柄标识。建议 J20 Hub 继续用 BLE 分侧读电量。

## 一、1A34:F517 能证明什么

本机 PnP 记录显示 `Receiver Update`，USB 修订号 `0100`，接口类 `03/00/00`，HID 用法页和用法 `FF00:0001`。2026-12-27 21:07:02 至 21:27:30，该身份出现在 AL-D1 使用的 USB 端口上。Windows Kernel-PnP 记录显示 21:07:02 Gamepad 离开总线，21:27:30 Receiver Update 离开总线。此后 21:28 至 21:29 三次手动切换，只读配置中每个游戏模式均仅一个 USB 接口。没有验证升级身份与游戏身份能够同时在线。事件时间吻合支持接收器切换身份的推断，无法单独证明哪种手柄状态触发了切换。

- [公开 USB ID 表](https://devicehunt.com/view/type/usb/vendor/1A34)登记 1A34 为 ACRUX，未列出 F517 芯片信息。[Linux 枚举日志](https://paste.cachyos.org/p/06160c2.log)中同 ID 样本的 USB 版本字段 bcdDevice 为 1.00，厂商和序列号字符串索引均为零。上述字段不能确定主控型号或实际固件版本。
- [Manba One 实测](https://github.com/anultravioletaurora/FamiDrive/blob/a6414574535b45aa18fb83d757315c724b920dd2/docs/CONTROLLERS.md#L256)也记录了 F517。[FCC 内部照片](https://fcc.report/FCC-ID/2BF5U-MANBAONE/7395481.pdf#page=4)第 4 页标注 RX Antenna 的板上有 Controller Screen 字样，不能认作 USB 接收器。手柄主控 ZC32RF1M 的资料不能作为接收器丝印证据。
- [AJAZZ GP100 NS 实测记录](https://github.com/AsefHossainKhan/ajazz-gp100-companion/blob/6e5ed87b30b49c325068d7d9842679b2963e9f40/docs/research-config-protocol.md#L11-L13)称该型号未连接手柄时会出现 F517，使用 FF00 和 64 字节报告。本机 AL-D1 离线历史只核实了 FF00:0001，未套用他人报告长度。
- [普通版 GP100 说明书第 9–10 页](https://manuals.plus/m/bdd56a9e36b90d5bfeb0fbbe75a2ddd46dc08a4ad4eb3b44fec6b060fb7fe015.pdf#page=10)列出接收器工具 BT Dongle F/W Update Tool V1.0，文件名 `Customer_GDF-G760326_8DC9_V10_250213a.exe`。说明书没有给出 F517 的对应关系。GP100、GP100 NS 与 AL-D1 的固件兼容性均未得到验证。
- [Open Fantech](https://github.com/yoshiafk/open-fantech/blob/2e5e85ebcf3903719b57d651ab38050fab052371/backend/device_discovery.py#L217) 将该编号用于发现接收器。[澳加狮下载页](https://www.aoliongaming.com/pages/downloads)和 [AL-D1 产品页](https://www.aoliongaming.com/products/al-d1-cpb)未见明确匹配的读电工具或独立固件包。多个项目出现同一 USB 标识，无法据此判断是同一电路板。

## 二、ATK 的筛选条件与 AL-D1 差异

以 [ATK HUB 战斧的社区实机记录](https://github.com/wushuai0802/myfinder-device-battery/pull/1881)、[开源实现的设备筛选](https://github.com/wushuai0802/myfinder-device-battery/blob/43ea590cacabd3f365cf6c39f88ce43cf407ed07/engine/topology.py#L681-L688)和[报告检查](https://github.com/wushuai0802/myfinder-device-battery/blob/43ea590cacabd3f365cf6c39f88ce43cf407ed07/engine/providers/atk_axe_gamepad.py#L129-L167)为依据。以下各报告编号为十六进制。离线脚本独立复现与接收器相关的必要条件，未运行第三方驱动。

| 设备 | VID/PID | HID 顶层用法 | 输入报告 ID | 输出报告 ID |
|---|---|---|---|---|
| ATK 战斧接收器目标集合 | 413D:2131 | FF10:0001 | 81，64 字节 | 80，64 字节 |
| Gamepad | 0079:181C | 0001:0005 | 无编号，9 字节 | 无编号，4 字节 |
| XInput 的 Windows HID 映射 | 045E:028E | 0001:0005 | 无编号，14 字节 | 映射未列出 |
| Pro Controller | 057E:2009 | 0001:0004 | 30、21、81 | 01、10、80、82 |
| Receiver Update 历史记录 | 1A34:F517 | FF00:0001 | 未测 | 未测 |

在离线副本中做三种测试。以战斧文档中的标准接口构造对照样本，匹配成功。把 Pro 的 VID/PID 替换为战斧编号，未通过。再模拟将顶层用法改为 FF10:0001，依然未通过，因为该实现要求输入和输出各只有一个指定的报告 ID。此结果说明不能直接使用该读取器。它不排除固件支持其他未公开命令的可能性。

## 三、核对真实 Pro 回复

重新统计已保存的 Pro 模式 13494 帧，均为 64 字节。常规输入 `30` 共 13475 帧，`21` 共 10 帧，其余 9 帧如下。

| 前两字节 | 数量 | [SDL Switch 驱动](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_switch.c#L89-L126)中的含义 |
|---|---:|---|
| 81 01 | 3 | 查询状态 |
| 81 02 | 4 | 握手 |
| 81 03 | 2 | 切换高速通信 |

[战斧读取器](https://github.com/wushuai0802/myfinder-device-battery/blob/43ea590cacabd3f365cf6c39f88ce43cf407ed07/engine/providers/atk_axe_gamepad.py#L263-L309)要求 `81 F9` 回复和对应请求序号。该批次没有发送 ATK 请求，未观测到 `81 F9` 只能说明现有通信未展示这种协议。`80/81` 的相同编号和长度不能证明语义匹配。即便以后发现单个电量字段，仍需独立验证左右侧和充电状态。

## 四、复核和下一步

解压后运行 `python audit.py`，需要 Python 3.9 或更高版本，无需联网或连接手柄。三份 .hid 为 Windows HIDAPI 重建的十六进制描述符。脚本输出中的 `00` 表示无编号。长度表示报告定义的有效字节数，未包含 Windows 可能补至该集合最大长度的额外填充。XInput 的 HID 映射与原始 USB 接口分属不同层。

`result.json` 为本机带原始记录的重算结果。压缩包仅含无设备地址的 `pro-counts.json` 统计。默认运行仅复核描述符和模拟匹配，`raw_recount` 为 false。如有原记录，可用 `python audit.py 路径/procheck-pro2.gz` 重新核对全部帧。

下一项有判别力的证据是接收器本身的芯片丝印，或厂商在 AL-D1 游戏模式下读取电量的 USB 请求和响应对。若联系厂商，可直接询问「AL-D1 在 0079:181C、045E:028E 或 057E:2009 模式下是否提供左右柄电量和充电标志？1A34:F517 是否仅用于接收器升级？如支持状态查询，请提供适用硬件版本、接口和只读命令说明。」
