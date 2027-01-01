# 澳加狮 AL-D1 接收器与 J20 双柄电量

**J20 Hub 4.4.0 通过电脑蓝牙分别读取左右手柄电量。** 关闭电脑蓝牙后，2.4 GHz 按键输入和 Steam 背键桥接仍可工作，电量无法刷新。使用方法见[应用设置](https://github.com/kongyuliuyun/aolion-j20-steam-input/blob/v4.4.0/docs/SETTINGS.md)。

## 为什么停止开发接收器读电功能

在 J20 双柄固件 2.01 和本次 AL-D1 样机上，没有找到能在游戏过程中区分左右电量与充电状态的 USB 接口。接收器内部照片可辨认出 AL-D1 板号、26.000 MHz 晶振以及 D+、D−、KEY、GND、LINK 丝印。主控表面的字样无法辨认。仅凭晶振和焊盘标记不能确认芯片型号、调试协议或电量指令。未验证 ZC32RF1M 是该接收器的主控。

| USB 身份 | 本机观察 | 对双柄电量的意义 |
| --- | --- | --- |
| Gamepad · 0079:181C | 218587 帧均为 9 字节。4 字节输出声明为指示灯时序，标准回读未取得数据 | 没有可用的电量字段。摇杆变化会造成充电误判 |
| XInput · 045E:028E | Windows 将接收器视为有线设备 | 无法根据此状态推算两块电池的电量 |
| Pro · 057E:2009 | 充电前后输入状态不变，17 次标准电压查询均未返回有效电压 | 不应显示为满电或零电量 |
| Receiver Update · 1A34:F517 | 两柄关机后出现，唤醒后消失。厂商 HID 集合 FF00:0001，双向各 64 字节 | 本次未观察到它和游戏接口同时工作 |

这些结论仅限已测设备、模式与标准请求。它们不能证明空中无线数据不存在电量，也不能排除未公开的厂商功能。不要根据相同 USB 编号或升级工具外观跨型号刷写固件。

## 原始描述符与离线复核

资料按调查顺序整理。较早的 ATK 对照中，Receiver Update 只有 Windows 历史记录。之后已补充实机描述符，详见第三项。

1. [三种游戏模式与 KeyLinker 对照](modes/AL-D1-report.md) · USB 配置、BLE 型号记录与电压对照。
2. [ATK 战斧接口匹配测试](atk/AL-D1-ATK.md) · 测试报告 ID 相同是否足以复用读取器。
3. [Receiver Update 关机和唤醒记录](receiver/AL-D1-F517.md) · 两次独立读取的描述符和接口切换时间。
4. [Gamepad 四字节输出回读](gamepad/AL-D1-Gamepad.md) · 升级程序线索、GET_REPORT 状态和充电误判复核。

解压研究包后，在本目录使用 Python 3.9 或更高版本运行以下命令。每个脚本只用标准库，不访问设备或网络。

```powershell
python modes/verify.py
python atk/audit.py
python receiver/verify.py
python gamepad/offline.py
```

脚本检查随附快照与汇总数据是否一致。ATK 脚本的模拟结果中，reference 为 true，pro_id_only 和 pro_id_and_usage 均为 false。未提供原始输入流时，raw_recount 为 false。研究包不含原始按键流、设备地址、用户照片、系统配置、固件或厂商升级程序。
