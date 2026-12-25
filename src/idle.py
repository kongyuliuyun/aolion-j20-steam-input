"""J20 firmware 2.01 inactivity timeout. Preserve all four motor bytes."""
import asyncio
import hashlib
import time
from contextlib import AsyncExitStack
import back
from j20 import protocol

SIDES = {'L':'左侧', 'R':'右侧'}
NEVER = 0xffffffff
TICKS = 12000
VALUES = tuple(range(1,31)) + (0,)


def label(value):
    return f'{value} 分钟' if value else '永不自动关机'


def decode(block):
    if len(block) != 9 or block[0] != 8:
        raise ValueError('休眠记录长度不匹配，已停止操作。')
    ticks = int.from_bytes(block[5:], 'little')
    if ticks == NEVER:
        return 0
    minutes, rem = divmod(ticks, TICKS)
    if rem or not 1 <= minutes <= 30:
        raise ValueError('设备返回了未知的时间值，已停止操作。')
    return minutes


def replace(block, minutes):
    decode(block)
    if type(minutes) is not int or minutes not in VALUES:
        raise ValueError('请选择 1 到 30 分钟或永不自动关机。')
    return block[:5] + (minutes * TICKS if minutes else NEVER).to_bytes(4, 'little')


def packet(block):
    decode(block)
    # First settings block on a fresh link. The upper three length bits
    # carry the transaction index (7), and the first control sequence is 0x81.
    data = bytearray(protocol.build(0x33, block, 0x81))
    data[1] |= 7 << 5
    data[-1] = protocol.crc8(data[:-1])
    return bytes(data)


async def read_block(link):
    frame = await link.request(protocol.OP_READ_MOTORS, [0], retries=2)
    if frame.opcode not in (0x19, 0xb3):
        raise ValueError('设备返回了非预期的配置类型。')
    decode(frame.payload)
    return frame.payload


async def write_checked(link, block):
    await link._write_plain(packet(block))
    await asyncio.sleep(.8)
    actual = await read_block(link)
    if actual != block:
        raise RuntimeError('回读不一致，请重新读取两侧配置。')
    return actual


def identity(device):
    return hashlib.sha256(device.address.encode()).hexdigest()[:12]


def backup(key, side, data):
    folder = back.base / key / 'idle'
    folder.mkdir(parents=True, exist_ok=True)
    original = folder / (side + '-original.bin')
    if not original.exists():
        with original.open('xb') as f:
            f.write(data)
    with (folder / f'{side}-{time.time_ns()}.bin').open('xb') as f:
        f.write(data)


async def run(sides='LR', minutes=None, expected=None, report=print):
    if sides not in ('L','R','LR'):
        raise ValueError('请选择要操作的手柄。')
    devices = await back.scan(5)
    links, records, pending = {}, {}, {}
    async with AsyncExitStack() as stack:
        for side in sides:
            title = SIDES[side]
            matches = [x for x in devices if x.name == 'AL-J20-' + side]
            if len(matches) != 1:
                raise RuntimeError(title + '未找到或有多个同名设备。请先唤醒手柄并断开手机应用。')
            dev = matches[0]
            key = identity(dev)
            link = links[side] = back.ControllerConnection(dev.address, dev.name, side)
            stack.push_async_callback(link.disconnect)
            await asyncio.wait_for(link.connect(), 22)
            info = link.info
            cap = await link.read_capabilities()
            if (info.vid, info.pid, info.version) != ('1025','2009','2.01') or cap.macro_slots != [back.slots[side]]:
                raise ValueError(title + '型号、固件或按键布局不匹配。')
            old = await read_block(link)
            records[side] = (key, old)
            report(title + '当前为 ' + label(decode(old)))
            if minutes is not None:
                if not expected or expected.get(side) != records[side]:
                    raise RuntimeError(title + '设备或配置有变化，请重新读取后再应用。')
                new = replace(old, minutes)
                if old != new:
                    pending[side] = new
        # Both identities and both snapshots are checked before any write.
        for side in pending:
            key, old = records[side]
            backup(key, side, old)
        if minutes is not None and not pending:
            report('所选手柄已经是目标时间，未写入。')
        completed = []
        for side, data in pending.items():
            try:
                if await read_block(links[side]) != records[side][1]:
                    raise RuntimeError('配置已变化。')
                actual = await write_checked(links[side], data)
            except Exception as exc:
                done = '、'.join(completed) + '已回读成功。' if completed else ''
                raise RuntimeError(done + SIDES[side] + '未确认，请重新读取。' + str(exc)) from exc
            records[side] = (records[side][0], actual)
            completed.append(SIDES[side])
            report(SIDES[side] + '已回读 ' + label(decode(actual)) + '，震动参数未改变。')
        return records
