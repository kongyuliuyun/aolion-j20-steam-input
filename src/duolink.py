"""Opt-in read-only BLE sessions. USB remains the sole game input source."""
import asyncio
import hashlib
import threading
import time

import back


class LinkError(Exception):
    pass


def known(device, side):
    key = hashlib.sha256(device.address.encode()).hexdigest()[:12]
    return (back.base / key / (side + '-original.bin')).is_file()


async def observe():
    """Scan advertisements only. No connection or GATT request."""
    devices = await asyncio.wait_for(back.scan(4), 10)
    results = []
    for side in 'LR':
        visible = [d for d in devices if d.name == 'AL-J20-' + side]
        matches = [d for d in visible if known(d, side)]
        if len(matches) == 1:
            rssi = matches[0].rssi
            results.append('蓝牙可见' + (f'  {rssi} dBm' if rssi is not None else ''))
        elif matches:
            results.append('多个匹配设备')
        elif visible:
            results.append('同名设备未核实')
        else:
            results.append('未见蓝牙广播')
    return results


async def session(status, interval=15):
    links = []
    try:
        status('正在查找已备份的左右手柄…')
        devices = await asyncio.wait_for(back.scan(4), 10)
        for side, label in zip('LR', '左右'):
            found = [d for d in devices if d.name == 'AL-J20-' + side and known(d, side)]
            if len(found) != 1:
                raise LinkError(label + '侧未找到或有多个匹配。请唤醒两侧并确认已读取过背键。')
            device = found[0]
            links.append(back.ControllerConnection(device.address, device.name, side))

        for link, label in zip(links, '左右'):
            status('正在连接' + label + '侧蓝牙…')
            await asyncio.wait_for(link.connect(), 20)
            caps = await asyncio.wait_for(link.read_capabilities(), 6)
            info = link.info
            if (info.vid, info.pid, info.version) != ('1025', '2009', '2.01') or caps.macro_slots != [back.slots[link.side]]:
                raise LinkError(label + '侧型号或固件不匹配。')

        while True:
            for link, label in zip(links, '左右'):
                if not link.connected:
                    raise LinkError(label + '侧蓝牙连接中断，请唤醒两侧后重试。')
                try:
                    await asyncio.wait_for(link.read_info(), 6)
                except Exception as exc:
                    raise LinkError(label + '侧蓝牙未响应，请唤醒两侧后重试。') from exc
            status('两侧蓝牙均已响应  ·  ' + time.strftime('%H:%M:%S'))
            await asyncio.sleep(interval)
    finally:
        await asyncio.gather(*(asyncio.wait_for(c.disconnect(), 5) for c in links), return_exceptions=True)


class DuoLink:
    def __init__(self, engine):
        self.engine = engine
        self.cancel = threading.Event()
        self.thread = None
        self.status = '本次运行未开启'

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self):
        if self.running:
            return
        self.cancel.clear()
        self.status = '等待手柄输入'
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.cancel.set()

    def _run(self):
        try:
            asyncio.run(self._watch())
        except Exception:
            self.status = '蓝牙服务不可用，请检查系统蓝牙。'

    def _status(self, text):
        self.status = text

    def active(self):
        stamps = self.engine.activity
        return any(stamps) and time.monotonic() - max(stamps) < 60

    async def _watch(self):
        while not self.cancel.is_set():
            if not self.active():
                self.status = '已待机，任一侧有新输入时尝试连接两侧'
                await asyncio.sleep(.25)
                continue
            task = asyncio.create_task(session(self._status))
            try:
                while not task.done() and not self.cancel.is_set() and self.active():
                    await asyncio.sleep(.25)
                if not task.done():
                    self.status = '正在断开两侧蓝牙…'
                    task.cancel()
                await task
            except asyncio.CancelledError:
                pass
            except LinkError as exc:
                self.status = str(exc)
                return
            except Exception as exc:
                self.status = '蓝牙未响应，请断开手机应用后重试。' + type(exc).__name__[:22]
                return
        self.status = '已关闭'
