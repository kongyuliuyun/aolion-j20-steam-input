# 澳加狮 J20 和 AL-D1 的电量通道调查

2026-12-27 · Windows 实机 · J20 双柄 2.01 · KeyLinker 3.75 · Manba One V2 2.21 对照

**目前能稳定区分左右手柄电量的是蓝牙低功耗连接（BLE）。** AL-D1 的三种 USB 模式都做了实机检查，尚未找到可用的双柄电量字段或查询指令。测试覆盖电脑能看到的 USB 数据，无法据此判断接收器与手柄之间的无线包是否携带电量。

## 1. AL-D1 实测和 Manba 公开资料

用户在同一 USB 口连续切换三次。通过 Windows USB 集线器接口只读获取配置描述符，原始十六进制见 `AL-D1-*.hex`，完整顺序见 `usb-summary.txt`。时间为本机时间。

| 时间 | 模式 | USB VID/PID | 接口类 / 子类 / 协议 | 中断 IN / OUT 最大包长 | HID 报告描述符声明长度 | Manba 公开值 |
|---|---|---|---|---|---|---|
| 21:28:45 | Gamepad | 0079:181C | 03 / 00 / 00 | 64 / 64 | 124 字节 | 同 ID，124 字节 |
| 21:29:11 | XInput | 045E:028E | FF / 5D / 01 | 32 / 32 | 不适用 | 同 ID |
| 21:29:27 | Pro Controller | 057E:2009 | 03 / 00 / 00 | 64 / 64 | 203 字节 | 同 ID，203 字节 |
| 21:29:44 | Gamepad | 0079:181C | 03 / 00 / 00 | 64 / 64 | 124 字节 | 已恢复起始模式 |

- 在 HID 接口的类描述符中，`09 21 11 01 00 01 22 7C 00` 和 `09 21 11 01 00 01 22 CB 00` 的最后两字节按小端读取。`0x007C` 为 124，`0x00CB` 为 203。XInput 的接口类为 `FF`，不能把它的 `0x21` 数据套入 HID 规则。
- 这些数值描述的是定义输入格式所需的字节数。Gamepad 实际每帧输入只有 9 字节。Windows 经 HIDAPI 重建的报告描述符可能为 127 / 206 字节，此处统一使用 USB 配置中设备声明的长度。未做两份原始报告描述符的逐字节比对。
- Gamepad 的按钮、方向帽、摇杆与扳机等字段布局也和 Manba 的描述接近。相同的主机接口可能来自同一套 SDK，或出于对同一驱动的兼容。仅凭这些特征无法确认接收器的主控和无线协议。

参考 [Manba 固件映射及 USB 表](https://github.com/eried/ManbaOneV2/blob/a98cdae44b6f425cdd4da959bbf8cbcc6c5a84c9/firmware/MAP.md)、[Windows 获取 USB 描述符](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/usbioctl/ns-usbioctl-_usb_descriptor_request)、[HIDAPI 的 Windows 实现](https://github.com/libusb/hidapi/blob/master/windows/hid.c#L1500-L1517)。

## 2. KeyLinker 查到的设备和固件

在用户提供的 KeyLinker 3.75 安装包中未找到包含 AL-D1 的本地设备表。根据应用调用的型号版本接口，以两侧实测设备信息进行查询。左右柄 `0x91` 回复都含有 `07 10 25 20 09 02 01 56`，从中读到的型号是 `1025:2009`，版本是 `0201`。

[KeyLinker 型号目录](https://gpcloud.smart-one.cn/g/admin/version?vid=1025&pid=2009) 返回 **ZXD2208 J20**，版本 **2.01**。[带当前版本的查询](https://gpcloud.smart-one.cn/g/admin/version?vid=1025&pid=2009&version=0201) 在本次测试时显示已是最新。两次查询的精简结果见 `keylinker-catalog.json` 和 `keylinker-model.json`。型号来自手柄 BLE 连接，与接收器 Pro 模式的 USB `057E:2009` 属于不同的标识体系。

[澳加狮 J20 支持说明](https://www.aoliongaming.com/pages/aolion-j20-pro-support) 分别说明左右手柄升级。查阅 [厂商下载页](https://www.aoliongaming.com/pages/downloads) 和 [AL-D1 产品页](https://www.aoliongaming.com/products/al-d1-cpb) 后，仍未获得能独立确认属于 AL-D1 的固件包、芯片丝印或 KeyLinker 型号记录。此次没有遍历服务端数据库。

### 对照两份手柄固件的公开文件头

| 字段 | J20 双柄 | Manba One V2 主手柄 |
|---|---|---|
| 起始标记 | FOT 00 | FOT 00 |
| 0x5C 起的四个字符 | EPIC | EPIC |
| 0x70 至 0x7F | 与 Manba 不同 | 与 J20 不同 |
| 0x80 的小端整数 | 201，符合 2.01 | 221，符合 2.21 |

对照依据为 [Manba 公开固件](https://github.com/eried/ManbaOneV2/blob/a98cdae44b6f425cdd4da959bbf8cbcc6c5a84c9/firmware/manba_one_V2.21_firmware.bin) 和[字段定义](https://github.com/eried/ManbaOneV2/blob/a98cdae44b6f425cdd4da959bbf8cbcc6c5a84c9/tools/bluetrum.py#L358-L363)。按该布局，0x70 至 0x7F 对应硬件标识。对 J20 的字段含义为类比推断。J20 包长 336896 字节，文件校验与目录相符，来源和摘要见 `J20-package.json`，对比见 `header-comparison.json`。附件不包含固件。

[Manba 研究项目](https://github.com/eried/ManbaOneV2/blob/a98cdae44b6f425cdd4da959bbf8cbcc6c5a84c9/firmware/README.md) 将其手柄主控标为 **ZC32RF1M**。KeyLinker 中 J20 的更新分支也有多条日志与 [Bluetrum FOTA 公开样例](https://github.com/shubh72010/Watermelon-Sugar/blob/bdef23968886fff3836627136add0aa7f6fc6839/smali_classes3/com/bluetrum/fota/manager/OtaManager.smali) 一致。结合文件头，J20 手柄很可能使用与中科蓝讯兼容的升级方案。EPIC 标记不足以唯一识别芯片。没有证据表明 AL-D1 使用同款主控，不能据此跨型号刷写。

本地代码定位（相对于反编译目录 sources）包括 `com/pulsenet/inputset/util/C1566b1.java` 第 713–739 行的设备信息解析、`com/pulsenet/inputset/host/activity/OtaUpdateActivity.java` 第 831–838 行的升级分支和 `p110s1/C2389b.java` 的升级服务。FF12、FF14、FF15 出现在固件更新路径，未发现它们能读取电量。

## 3. 可以使用的电量协议

J20 Hub 的 `src/duolink.py` 和 `src/j20/protocol.py` 已实现左右柄分别读取。下列内容是 BLE 协议解包后的操作码和负载，省略外层帧及校验，不能直接写入 AL-D1 的 USB OUT 端点。

1. 对每侧分别发出 `0x1D` 心跳，设置页负载为 `05 DF AB 00 02 0C`。
2. 校验外层帧，回复操作码为 `0x19`，帧长 15，内部负载 10 字节。特征是 `09 DF AA 00 ss … 5D`（左）或 `09 DF AA 00 ss … 5E`（右）。
3. 保留开头的 `09`，取从零计数的 `payload[4]` 作为 `ss`。`ss & 0xE0` 等于 `00 / 20 / 40 / 80` 时分别为 1 / 2 / 3 / 4 格，其他组合视为未知。`ss & 0x10` 非零表示充电。实测 `0x30` 和 `0x50` 分别为 2 格充电和 3 格充电。界面应按格显示，无法精确推算百分比。

安卓侧可对照 `ButtonTestActivity.java` 第 295–332、1025–1029 行。去掉内部长度字节后相同位置为 `cache[3]`。

## 4. 接收器能否提供同样的数据

| 路径 | 本机观察 | 结论 |
|---|---|---|
| Gamepad | 此前 218587 帧中方向帽字节高四位始终为零。接电时变化的摇杆值也能通过转动摇杆产生 | 未找到可靠电量字段 |
| XInput | 电池类型报告为有线 | 无法区分两侧电量 |
| Pro 常规输入 | 一轮 13475 帧状态字节均为 `0x91`，同期 BLE 充电标志发生变化 | 无法跟踪实际充电状态 |
| Pro 标准查询 | 两轮设备信息查询共 4 次返回 `82 02`。电压查询共 17 次，全部返回 `80 50 00 00` | 有回复，未得到有效电压。不能解释为电量耗尽 |

见 `voltages.csv`。17:23:23 至 17:23:24 左 2 格、右 4 格，均未充电。17:23:40 至 17:23:41 左 2 格、右 3 格，均在充电。17:23:43 的 USB 查询仍返回相同的零数据。蓝牙为间隔采样，两侧测量时刻略有差异。

[Manba 电源和屏幕通信分析](https://github.com/eried/ManbaOneV2/blob/a98cdae44b6f425cdd4da959bbf8cbcc6c5a84c9/firmware/MAP.md) 描述了主手柄通过 ADC、VBUS 及充电状态引脚获取信息，再通过内部 UART1 发给屏幕的流程。内部屏幕帧的状态字节无法直接当作 AL-D1 的 USB 查询指令。

## 5. 后续建议与复核方法

优先寻找**能通过 AL-D1 单独显示电量的厂商工具**，在关闭电脑蓝牙时确认其能跟踪接电和拔电，再只读记录工具与接收器的 USB 往返数据。若只需确定芯片，接收器主板上的清晰丝印或对应硬件版本的认证内部照片更直接。当前可保留 2.4G 负责按键、BLE 负责状态，蓝牙不可用时显示电量未知。

解压后在目录运行 `python verify.py`（Python 3.9 或更高，无第三方依赖）。脚本离线复核三份 USB 配置、恢复顺序、型号记录、文件头对照摘要和电压统计。它不连接设备或网络，不复原固件，也不会重放原始无线流量。附件仅含本次对照所需的精简数据，未附带原始 BLE 日志或设备地址。
