"""Use the per-user installation maintained by J20Hub Setup."""
import ctypes as C
from pathlib import Path
import sys
import json
import os
import time
import subprocess
import winreg

VERSION = (4, 4, 1, 0)
INSTALL = r'Software\J20Hub'


def registered():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,INSTALL) as k:
            folder = Path(winreg.QueryValueEx(k,'InstallPath')[0])
            exe = Path(winreg.QueryValueEx(k,'ExecutablePath')[0])
            ver = winreg.QueryValueEx(k,'Version')[0]
        if not folder.is_absolute() or exe != folder / 'J20Hub.exe' or not exe.is_file():
            return None
        if text(version(exe)) != ver:
            return None
        return exe
    except (OSError, TypeError, ValueError):
        return None


def is_installed():
    return bool(getattr(sys,'frozen',False) and registered() == Path(sys.executable))


RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
APPROVAL = r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
NAME = 'J20Hub'


def text(version):
    return '.'.join(map(str,version[:3])) if version else '未安装'


def command(legacy=False):
    target = registered()
    if target is None:
        raise ValueError('安装信息无效，请重新运行 Setup。')
    return f'"{target}" --tray' + ('' if legacy else ' --autostart')


def version(path):
    path = Path(path)
    if not path.is_file():
        return None
    lib = C.windll.version
    size = lib.GetFileVersionInfoSizeW(str(path), None)
    buf = C.create_string_buffer(size)
    ptr = C.c_void_p()
    n = C.c_uint()
    if not size or not lib.GetFileVersionInfoW(str(path),0,size,buf) or not lib.VerQueryValueW(
            buf, '\\', C.byref(ptr), C.byref(n)) or n.value < 16:
        raise ValueError('无法识别已有文件版本，已停止覆盖。')
    data = C.cast(ptr,C.POINTER(C.c_uint32))
    if data[0] != 0xFEEF04BD:
        raise ValueError('版本标记无效。')
    return data[2] >> 16, data[2] & 65535, data[3] >> 16, data[3] & 65535


def read_value(key=RUN):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:
            return winreg.QueryValueEx(k, NAME)[0]
    except FileNotFoundError:
        return None


def blocked():
    approval = read_value(APPROVAL)
    return isinstance(approval,bytes) and bool(approval) and approval[0] in (3,7)


def set_enabled(on):
    if not is_installed():
        raise ValueError('请从开始菜单打开安装版管理开机自启。')
    expected = command()
    if on:
        reason = restriction()
        if reason:
            raise ValueError(reason)
        if len(expected) >= 260:
            raise ValueError('自启路径过长。')
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as k:
        prior = read_value()
        if prior not in (None,expected,command(legacy=True)):
            raise ValueError('发现其他程序的同名启动项，请先在 Windows 检查。')
        if on:
            winreg.SetValueEx(k,NAME,0,winreg.REG_SZ,expected)
        elif prior is not None:
            winreg.DeleteValue(k,NAME)
    if read_value() != (expected if on else None):
        raise OSError('Windows 自启项回读失败。')

def restriction():
    if blocked():
        return 'Windows 已禁用此项，请在「设置 → 应用 → 启动」中启用 J20Hub。'
    key = r'Software\Microsoft\Windows\CurrentVersion\Policies\Explorer'
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive,key) as k:
                if winreg.QueryValueEx(k,'DisableCurrentUserRun')[0] == 1:
                    return '系统策略禁止运行当前用户启动项，请联系管理员。'
        except FileNotFoundError:
            pass
    return ''


# Query through the Windows management service to catch a private registry view.
# Only send the current user's matching command to the parent process.
_QUERY = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$location='HKU\'+$sid+'\Software\Microsoft\Windows\CurrentVersion\Run'
$rows=Get-CimInstance -ClassName Win32_StartupCommand -Filter "Name='J20Hub'"
$rows | Where-Object { $_.UserSID -eq $sid -and $_.Location -eq $location } |
  ForEach-Object { $_.Command }
"""


def system_commands():
    shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result = subprocess.run([str(shell),'-NoProfile','-NonInteractive','-Command',_QUERY],
                            creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True,
                            timeout=10,check=True)
    return result.stdout.decode('utf-8-sig').splitlines()


def diagnose():
    if not is_installed():
        return '未识别当前安装，请从资源管理器运行 Setup，再从开始菜单打开安装版。'
    value = read_value()
    if value not in (None, command(), command(legacy=True)):
        return '发现其他同名启动项，请在 Windows 中检查。未改动该项。'
    reason = restriction()
    if reason:
        return reason
    try:
        commands = system_commands()
    except (OSError, subprocess.SubprocessError, UnicodeError, KeyError):
        return '系统查询不可用，请在任务管理器的「启动应用」中核对 J20Hub。'
    if not value and not commands:
        return '当前未设置自启。需要时请打开开关或点击「修复自启」。'
    if commands != [value]:
        return '系统启动列表与本地记录不一致。请尝试修复，仍异常请从资源管理器运行 Setup。'
    if value == command(legacy=True):
        return 'Windows 识别到旧版启动命令。请点击「修复自启」以启用启动记录。'
    return 'Windows 已识别自启命令。实际启动结果请在下次登录后查看。'


def history_file():
    return Path(os.environ['LOCALAPPDATA'])/'J20Mapper'/'startup.json'


def history():
    try:
        data = json.loads(history_file().read_text(encoding='utf8'))
        if isinstance(data,dict):
            return {k:v for k,v in data.items() if k in ('success','attempt','result','failure') and isinstance(v,str)}
    except (OSError,ValueError,KeyError):
        pass
    return {}


def record(result):
    """Best effort only. A failed history write must never prevent startup."""
    try:
        data = history()
        now = time.strftime('%Y-%m-%d %H:%M:%S')
        if result == 'ok':
            data['success'] = now
        elif result != '启动未完成，原因未知':
            data['failure'] = now + '  ' + result
        data.update(attempt=now,result=result)
        path = history_file()
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp = path.with_suffix(f'.{os.getpid()}.tmp')
        tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        tmp.replace(path)
    except (OSError,KeyError):
        pass


def history_text():
    data = history()
    line = '上次自启成功  ' + data.get('success','暂无记录')
    result = data.get('result')
    if result and result != 'ok':
        line += '     最近尝试  ' + data.get('attempt','') + '  ' + result
    elif data.get('failure'):
        line += '     上次异常  ' + data['failure']
    return line
