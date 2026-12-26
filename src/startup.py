"""Use the per-user installation maintained by J20Hub Setup."""
import ctypes as C
from pathlib import Path
import sys
import winreg

VERSION = (4, 3, 1, 0)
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


def command():
    target = registered()
    if target is None:
        raise ValueError('安装信息无效，请重新运行 Setup。')
    return f'"{target}" --tray'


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
        if len(expected) >= 260:
            raise ValueError('自启路径过长。')
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as k:
        prior = read_value()
        if prior not in (None,expected):
            raise ValueError('发现其他程序的同名启动项，请先在 Windows 检查。')
        if on:
            winreg.SetValueEx(k,NAME,0,winreg.REG_SZ,expected)
        elif prior is not None:
            winreg.DeleteValue(k,NAME)
    if read_value() != (expected if on else None):
        raise OSError('Windows 自启项回读失败。')
