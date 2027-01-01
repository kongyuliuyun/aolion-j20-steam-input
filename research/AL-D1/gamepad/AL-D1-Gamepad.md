# AL-D1 · 升级程序核对与 Gamepad 输出回读

2026-12-27 · J20 双柄 · Windows · 接收器 0079:181C / 1A34:F517

**结论**　没有找到明确匹配 AL-D1 的接收器升级程序。Gamepad 的 4 字节输出声明为指示灯时序。实机用标准 HID 请求回读时，返回长度为 0，未获取任何电量值。建议保留 J20 Hub 通过 BLE 读取双柄状态，不将摇杆变化或失败的 USB 读取当成电量。

## 一、升级程序

- [澳加狮下载页](https://www.aoliongaming.com/pages/downloads)列出 K30、K20(TMR)、ROCOCO、N10、PC20。逐个核对这五个公开包的文件标识、校验摘要和明文标记。其中带 ZhiXu 标记的三个包分别对应 K30、K20(TMR)、N10。五个文件均未找到 AL-D1、1A34、F517、Receiver Update 的明文匹配，也未检出连续小端字节 `34 1A 17 F5`。见 `aolion-check.json`。
- [黑爵 GP100 说明书，第 9–10 页](https://manuals.plus/m/bdd56a9e36b90d5bfeb0fbbe75a2ddd46dc08a4ad4eb3b44fec6b060fb7fe015.pdf#page=10)给出 `Customer_GDF-G760326_8DC9_V10_250213a.exe` 和 BT Dongle F/W Update Tool V1.0。未见文档将它与 1A34:F517 对应，[黑爵驱动目录](https://www.a-jazz.com/h-col-155.html)未找到可以核实的该程序包。同编号的 [GP100 NS 记录](https://github.com/AsefHossainKhan/ajazz-gp100-companion/blob/6e5ed87b30b49c325068d7d9842679b2963e9f40/docs/research-config-protocol.md#L11-L13)来自不同版本的产品。
- [Fantech 下载页](https://fantechworld.com/pages/download-console)的 WGP15 1.5 包内文档说明通过有线连接升级手柄。文件中含 ZhiXu 字样，没有匹配目标接收器标识。见 `fantech-check.json`。该页的 USB Receiver Update 对应 WGP13X，[公开文件名](https://drive.google.com/file/d/1-Yjwru9a_Z3xMTurBK0Zhnlh-6t1oySK/view?usp=sharing)也指向 WGP13X。下载未成功，未检查该包内部，无法确认与 AL-D1 的关系。
- [EasySMX X15 支持页](https://www.easysmx.com/pages/support-about-easysmx-x15-controller)说明升级时用数据线连接手柄，未找到 AL-D1 适用声明。[Battery Hub 公开记录](https://github.com/battery-hub/battery-hub/issues/63)有同一设备编号和 FF00:0001，但扫描未成功且未提供电量协议。

明文检索只能筛选线索，编译后的工具可能使用其他表示方式。即使共享 USB ID 或工具开发商，也无法确定固件是否通用。本轮未执行第三方升级程序，压缩包中不附软件或固件。

## 二、Gamepad 的 4 字节输出

将此前通过 USB 直接读取的 124 字节描述符逐项解析。每项为 8 位，逻辑范围 0 至 255，无 Report ID，无 Feature Report。按 [USB-IF HID Usage Tables 1.6 第 11 章](https://www.usb.org/sites/default/files/hut1_6.pdf#page=99) 的 LED 页 `0x08` 解读。

| 字节偏移 | 用途编号 | 声明用途 |
|---|---|---|
| 0 | 43 | 慢闪亮灯时长 |
| 1 | 44 | 慢闪灭灯时长 |
| 2 | 45 | 快闪亮灯时长 |
| 3 | 46 | 快闪灭灯时长 |

这些是主机发给设备的字段。没有测试实际灯效，也没有给这四个字节发送自定义值。厂商是否复用它们实现其他命令，仍需可验证的协议或抓包支持。

## 三、只读实机验证

取得用户许可后，使用已安装的 UsbDk 暂时独占唯一匹配的设备。按 [HID 1.11 第 7.2.1 节](https://www.usb.org/sites/default/files/hid1_11.pdf#page=61) 在控制端点上发出下列设备到主机方向的标准请求。表内为 USB Setup 包，不含任何输出写入。

| 读取项 | Setup 十六进制 | 数据阶段结果 |
|---|---|---|
| 设备描述符对照 | 80 06 00 01 00 00 12 00 | 18 字节，与前次 0079:181C 完全一致 |
| GET_REPORT 输入 | A1 01 00 01 00 00 09 00 | 0 字节，USB 状态 80000800 |
| GET_REPORT 输出 | A1 01 00 02 00 00 04 00 | 0 字节，USB 状态 80000800 |

`get-report.json` 保存原始结果。USB 完成状态按低 32 位解释。`80000800` 表示 USBD_STATUS_INTERNAL_HC_ERROR。[UsbDk 上游代码](https://github.com/daynix/UsbDk/blob/af46b7ee3302413d2533c492fac2aa154cfd3d70/UsbDk/RedirectorStrategy.cpp#L338-L350)会把控制管道的 STALL 转成此错误。现场状态无法唯一判定根因。**未返回字节和返回四个零字节含义不同。** 本次没有发送私有电量命令，无法排除其他厂商实现。

22:12:10.464 开始临时独占，22:12:10.654 交还成功。恢复 Windows 驱动后，HidD_GetInputReport 控制读取仍失败，错误 31。常规中断输入正常，实体和虚拟手柄分别读到 9 和 64 字节。见 `windows-input.json`。

## 四、已记录的充电与摇杆对照

重新统计此前 218587 帧 Gamepad 常规输入，所有帧长为 9 字节，方向帽高四位始终为零。记录中的 9 字节已分配给按键、方向帽、摇杆、扳机及填充。没有独立声明电池字段。

| 采样时间段 | 同期 BLE 抽测 | 最常见 USB 输入 | 总帧数 |
|---|---|---|---:|
| 0–60 秒 | 左 2 右 4，未充电 | 00 00 0F 76 70 80 80 00 00 | 59721 |
| 75–100 秒 | 左 2 右 3，均充电 | 00 00 0F 77 71 80 80 00 00 | 24998 |
| 106–135 秒 | 左 2 右 4，未充电 | 00 00 0F 76 70 80 80 00 00 | 28993 |

在后续未充电的摇杆对照阶段，与充电时完全相同的 9 字节报告再次出现 15 次，无法可靠区分状态。BLE 为间隔采样，不能逐帧对应。此统计仅检验已有的常规输入，不代表发送私有命令后的响应。

## 复核

将压缩包解压后运行 `python offline.py`。脚本只读取本地资料，复核描述符、请求结果、恢复记录和统计摘要，不接触 USB。若保留原始采集目录，可通过 `python offline.py 原始采集目录` 重算帧数。原始输入流、厂商程序和设备访问脚本未包含在压缩包中。

下一步最有价值的资料是澳加狮确认支持 AL-D1 的升级工具和适用硬件清单，或能在关闭电脑蓝牙时分别读取左右柄电量的官方软件 USB 交互记录。
