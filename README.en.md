# AOLION J20 • Steam Input paddle bridge for Windows

[中文](README.md) · [Windows x64 download](https://github.com/kongyuliuyun/aolion-j20-steam-input/releases/latest) · [Design](docs/DESIGN.md) · [Build](docs/BUILD.md)

J20 Hub translates the two rear macros of the AOLION J20 wireless gamepad into individual **L5 and R5** inputs in Steam. It also provides gamepad remapping, keyboard output, Bluetooth macro configuration and a tray menu. The application UI is in Simplified Chinese.

![J20 Hub with two paddle indicators](docs/images/overview.png)

The overview shows four battery levels and a charging indicator for each half over Bluetooth LE. Wake both halves and click 刷新电量 to refresh. Automatic checks use previously backed-up devices. USB input and Steam bridging work independently of battery checks.

[AL-D1 USB battery tests](research/AL-D1/README.md) include descriptors, charging comparisons and offline verification scripts. The research notes are in Chinese.

## Compatibility

Tested on Windows x64 with the Steam desktop client, a 2.4 GHz USB receiver `0079:181C`, firmware `2.01` and the two BLE devices `AL-J20-L` and `AL-J20-R`. Steam is optional for keyboard mapping, Bluetooth settings and logon startup. Sign in to Steam before configuring Steam Input. The bridge requires ViGEmBus. Its [upstream project has reached end of life](https://docs.nefarius.at/projects/ViGEm/End-of-Life/). Check Device Manager before installing anything. If needed, review the [official driver release](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0).

## Setup

Version 4.4.1 checks logon registration through Windows and adds diagnostics (检测自启) and repair (修复自启) in 应用设置. Repair requires an installed copy. The app reports its last successful logon launch and any observed startup error. Windows may prevent launch before the app can record a reason. Check the published version before downloading. See [Build](docs/BUILD.md) to compile the installer from source.

1. Verify the installer hash and run `J20Hub-Setup-4.4.1.exe`. Start the app from the Start menu. Setup manages the installation path. The portable edition cannot change logon settings. The executable is unsigned. No separate Python installation is required.
2. Wake both halves and disconnect the phone app. In **蓝牙背键** (Bluetooth paddles), select one side and use **读取配置** (read). **填入桥接组合** fills the controls. **写入并回读** backs up the old macro, writes the new one and verifies it. Repeat for the other half. Skip writes if the left side already sends LS + LB and the right side sends RS + RB.
3. Close games. In **Steam 设置**, select **启用 Steam 映射**. Steam restarts if running. In **设备概览** confirm the bridge switch is on. The virtual device is named `J20 Paddle Bridge`. In a game's Steam Input layout go to **Edit Layout → Buttons → Extra Buttons** and assign L5 and R5.
4. In **按键映射**, choose an input or click **学习按键** to learn one. Pick a virtual output and/or a keyboard key. Save with **保存映射**. Keyboard output is off at startup. Enable **启用键盘输出** when needed.
5. Minimize or close to keep the bridge in the tray. Click the tray icon to restore. Right-click to quit. The installed app supports automatic startup via **应用设置 → 开机自启**. See [settings](docs/SETTINGS.md) and [dual-controller diagnostics](docs/DUAL.md) for details in Chinese.

## Limitations and recovery

The receiver sends short macros. Pressing both keys manually in one report can look identical. Holding one key first can prevent recognition. Rumble, motion and battery telemetry are not forwarded. Games reading physical HID directly can receive duplicate inputs. Test your layout per game.

Before uninstalling, use **Steam 设置 → 还原 Steam 设置** to restore physical input. To restore the original hardware macros separately, use **蓝牙背键 → 还原首次备份** for each side. If the app cannot run, fully exit Steam, back up `config/config.vdf`, remove only `79/181c` from `controller_blacklist` and only the `J20 Paddle Bridge` row from `SDL_GamepadBind`. Keep the surrounding quotes and other mappings. Launch Steam again. Do not post your VDF or Bluetooth addresses in issues.

This is an independent community project. Original code is licensed under [MIT](LICENSE). [Third-party notices](third_party/README.md).
