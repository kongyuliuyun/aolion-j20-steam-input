"""Read-only BLE snapshots and opt-in keepalive sessions. USB remains the sole game input source."""
import asyncio
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Battery:
    bars: int = 0  # Zero means no reading. Even the lowest reported level is one bar.
    charging: bool = False
    message: str = ''


def decode_battery(frame, side):
    # KeyLinker ButtonTestActivity reads status[3] after the length byte.
    # Bits 5..7 encode the three higher levels separately, bit 4 indicates charging.
    data = frame.payload
    if (not frame.crc_ok or frame.opcode != back.proto.OP_WRAPPER or frame.length != 15
            or len(data) != 10 or data[:3] != bytes.fromhex('09 df aa')
            or data[-1] != {'L': 0x5d, 'R': 0x5e}[side]):
        return Battery(message='状态异常')
    bars = {0: 1, 0x20: 2, 0x40: 3, 0x80: 4}.get(data[4] & 0xe0)
    if not bars:
        return Battery(message='未知档位')
    return Battery(bars, bool(data[4] & 0x10))


async def read_battery(link):
    try:
        frame = await asyncio.wait_for(link.request(
            back.proto.OP_HEARTBEAT, back.proto.HEARTBEATS['settings']), 3)
        return decode_battery(frame, link.side)
    except Exception:
        return Battery(message='读取失败')


def supported(link, caps):
    info = link.info
    return ((info.vid, info.pid, info.version) == ('1025', '2009', '2.01')
            and caps.macro_slots == [back.slots[link.side]])


async def _sample(device, side):
    link = back.ControllerConnection(device.address, device.name, side)
    try:
        # Reuse the scan result so Bleak does not start another scan per side.
        await asyncio.wait_for(link.connect(device=device.device), 12)
        caps = await asyncio.wait_for(link.read_capabilities(), 5)
        if not supported(link, caps):
            return Battery(message='固件不匹配')
        return await read_battery(link)
    except Exception:
        return Battery(message='连接失败')
    finally:
        await asyncio.gather(asyncio.wait_for(link.disconnect(), 5), return_exceptions=True)


async def batteries(report, manual=False):
    try:
        devices = await asyncio.wait_for(back.scan(4), 10)
    except Exception:
        for side in 'LR':
            report(side, Battery(message='蓝牙不可用'))
        return

    # A short BLE scan can miss one half even when both are awake. Retry
    # discovery once before opening links, preserving the first scan on error.
    names = {d.name for d in devices}
    if not {'AL-J20-L', 'AL-J20-R'} <= names:
        try:
            extra = await asyncio.wait_for(back.scan(4), 10)
        except Exception:
            extra = []
        devices = list({d.address: d for d in devices + extra}.values())

    async def one(side):
        visible = [d for d in devices if d.name == 'AL-J20-' + side]
        matches = [d for d in visible if known(d, side)]
        if not matches and manual:
            matches = visible
        if len(matches) == 1:
            result = await _sample(matches[0], side)
        elif matches:
            result = Battery(message='多个设备')
        else:
            result = Battery(message='请手动刷新' if visible else '未检测到')
        report(side, result)

    await asyncio.gather(*(one(side) for side in 'LR'))


async def session(status, interval=15, battery=None):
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
            if not supported(link, caps):
                raise LinkError(label + '侧型号或固件不匹配。')

        next_read = 0.
        while True:
            for link, label in zip(links, '左右'):
                if not link.connected:
                    raise LinkError(label + '侧蓝牙连接中断，请唤醒两侧后重试。')
                try:
                    await asyncio.wait_for(link.read_info(), 6)
                except Exception as exc:
                    raise LinkError(label + '侧蓝牙未响应，请唤醒两侧后重试。') from exc
            status('两侧蓝牙均已响应  ·  ' + time.strftime('%H:%M:%S'))
            if battery and time.monotonic() >= next_read:
                for link in links:
                    battery(link.side, await read_battery(link))
                next_read = time.monotonic() + 60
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

    def _battery(self, side, reading):
        self.engine.events.put(('battery', side, reading))

    async def _watch(self):
        while not self.cancel.is_set():
            if not self.active():
                self.status = '已待机，任一侧有新输入时尝试连接两侧'
                await asyncio.sleep(.25)
                continue
            task = asyncio.create_task(session(self._status, battery=self._battery))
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
