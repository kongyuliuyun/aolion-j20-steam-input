# Windows build and tests · 构建与测试

[首页](../README.md) · [实现思路](DESIGN.md)

使用 Windows x64、64 位 Python 3.10、PowerShell 和 Git。控制台和测试可以在没有 Steam 的账户中运行。GUI 测试需在有系统托盘的交互桌面执行。构建不安装驱动，也不会修改硬件或 Steam 配置。

## 复现构建

```powershell
git clone https://github.com/kongyuliuyun/aolion-j20-steam-input.git
Set-Location aolion-j20-steam-input
py -3.10 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install -r requirements.txt
.\scripts\prepare.ps1
.\scripts\test.ps1 -Python $python
.\scripts\build.ps1 -Python $python
```

输出为 `dist/J20Hub.exe`。也可运行 `& $python src/launch.py` 调试。用进程菜单彻底退出其他版本后再运行。构建脚本记录直接依赖版本；构建环境和间接依赖差异可能改变二进制哈希。

若 Python 环境来自 Conda，构建脚本会在打包期间临时加入基础环境的 `Library\bin`。发布前核对构建日志中的 Windows DLL 缺失警告，并在没有激活开发环境的桌面运行成品。

## 客户端库

`prepare.ps1` 从 [NuGet](https://www.nuget.org/packages/Nefarius.ViGEm.Client/1.21.256) 获取指定版本，先验证包的 SHA-256，再提取 `costura64.vigemclient.dll` 并验证文件哈希。原生库放在 `src/ViGEmClient.dll`，不提交到 Git。若已下载同版本包，可指定 `.\scripts\prepare.ps1 -PackagePath .\client.nupkg`。哈希不一致时应检查下载来源，切勿直接取消验证。

## 测试范围

| 检查 | 覆盖内容 |
| --- | --- |
| `tests/test.py` | 脱离硬件回放、十字键、独立拨片、映射保存、模拟键盘释放、托盘恢复 |
| `tests/navtest.py` | 真实 Qt 鼠标事件、六个导航项、重复点击、首页入口和学习状态 |
| `tests/duotest.py` | 左右识别、断流、重连、蓝牙模拟会话、双侧电量解析、异常与过期状态、诊断页面 |
| `tests/settingstest.py` | 休眠时间编解码、写入保护、无 Steam 运行、自启回读、系统检测异常、启动记录、修复按钮和便携版限制 |
| 实机验收 | 先读后写宏、蓝牙重连回读、2.4G 输入、Steam L5/R5、最小化和重新打开、恢复原手柄 |

运行测试时不连接手柄、不执行蓝牙写入，也不会重启 Steam。发布前应验证安装、更新与卸载流程，分别校验 Setup 和便携包的 SHA-256。


## 编译 Setup

使用带有简体中文语言文件的 Inno Setup 7。当前构建使用 7.1.1 x64。可直接运行以下命令，按实际安装位置指定 ISCC.exe。脚本先打包主程序，再编译安装向导。

```powershell
.\scripts\setup.ps1 -Python $python -Compiler 'C:\Program Files\Inno Setup 7\ISCC.exe'
```

发布前同步更新 J20Hub.iss、src/version.txt、src/startup.py 和控制台版本文字。构建产物位于 dist。/DSandbox 只供测试隔离的安装注册、升级、卸载流程，勿发布为正式程序。
