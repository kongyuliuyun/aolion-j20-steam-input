"""Async BLE transport for KeyLinker-compatible controllers (Bleak)."""
from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass
from typing import Callable

from . import protocol as proto
from .reports import (
    Capabilities, DeviceInfo, InputReport, decode_key_rle, key_name,
    parse_capabilities, parse_device_info, parse_input_report,
)

try:
    from bleak import BleakClient, BleakScanner
except ImportError:  # pragma: no cover - allows pure offline tests without bleak
    BleakClient = None  # type: ignore
    BleakScanner = None  # type: ignore


class ControllerError(RuntimeError):
    pass


@dataclass
class Candidate:
    address: str
    name: str
    rssi: int | None = None
    side: str = ""
    service_adv: bool = False
    device: object | None = None


def side_from_name(name: str) -> str:
    n = (name or "").upper()
    if n.endswith("-L") or n.endswith(" LEFT"):
        return "L"
    if n.endswith("-R") or n.endswith(" RIGHT"):
        return "R"
    return ""


def _is_candidate(name: str, uuids: list[str]) -> bool:
    n = (name or "").upper()
    if any(p in n for p in ("AL-J20", "AOLION", "J20")):
        return True
    return proto.SERVICE_UUID in [u.lower() for u in uuids]


async def scan(timeout: float = 7.0, *, all_devices: bool = False) -> list[Candidate]:
    if BleakScanner is None:
        raise ControllerError("bleak is not installed (pip install bleak)")
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    out: list[Candidate] = []
    for address, (dev, adv) in found.items():
        name = dev.name or adv.local_name or ""
        uuids = [str(u).lower() for u in (adv.service_uuids or [])]
        if not all_devices and not _is_candidate(name, uuids):
            continue
        out.append(Candidate(address, name, getattr(adv, "rssi", None), side_from_name(name), proto.SERVICE_UUID in uuids, dev))
    out.sort(key=lambda c: (0 if c.side == "L" else 1 if c.side == "R" else 2, c.name.lower(), c.address))
    return out


@dataclass
class ControllerSummary:
    info: DeviceInfo
    capabilities: Capabilities
    physical_keys: list[int]
    mapping: list[dict]
    address: str
    name: str
    side: str

    def as_dict(self) -> dict:
        return {
            "address": self.address, "name": self.name, "side": self.side,
            "device_info": self.info.as_dict(), "capabilities": self.capabilities.as_dict(),
            "physical_keys": [{"code": f"0x{k:02X}", "name": key_name(k)} for k in self.physical_keys],
            "key_mapping": self.mapping,
        }


class ControllerConnection:
    """One BLE link. All configuration operations used here are reads or the
    non-persistent temporary key-test stream; no settings/OTA writes are exposed.
    """

    def __init__(self, address: str, name: str = "", side: str = "", *,
                 on_report: Callable[[InputReport], None] | None = None,
                 on_log: Callable[[str], None] | None = None,
                 protocol_gen: int = 2) -> None:
        self.address = address
        self.name = name or address
        self.side = side or side_from_name(name)
        self.on_report = on_report
        self.on_log = on_log or (lambda _m: None)
        self.protocol_gen = protocol_gen
        self.info: DeviceInfo | None = None
        self.client = None
        self.seq = proto.Sequencer()
        self._pending: dict[int, asyncio.Future] = {}
        self._write_lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._streaming = False
        self._hb_task: asyncio.Task | None = None
        self._hb_payload: tuple[int, ...] = proto.HEARTBEATS["settings"]
        self._hb_interval = proto.HEARTBEAT_INTERVAL_S
        self.stream_error: Exception | None = None
        self.notifications = 0
        self.invalid_notifications = 0

    @property
    def connected(self) -> bool:
        return self.client is not None and bool(getattr(self.client, "is_connected", False))

    @property
    def streaming(self) -> bool:
        return self._streaming

    @property
    def healthy(self) -> bool:
        return self.connected and self._streaming and self._hb_task is not None and not self._hb_task.done()

    async def connect(self, *, device=None) -> None:
        if self.connected:
            return
        if BleakClient is None:
            raise ControllerError("bleak is not installed (pip install bleak)")
        self._loop = asyncio.get_running_loop()
        self._pending.clear()
        self.stream_error = None
        self.client = BleakClient(device if device is not None else self.address, timeout=20.0)
        await self.client.connect()
        try:
            await self.client.start_notify(proto.NOTIFY_UUID, self._on_notify)
            await asyncio.sleep(0.25)
            self.info = parse_device_info(await self.read(proto.OP_DEVICE_INFO, (), timeout=1.5, retries=2))
            self.protocol_gen = self.info.protocol_gen
            self.on_log(f"{self.label}: connected, VID {self.info.vid} PID {self.info.pid} fw {self.info.version} gen{self.protocol_gen}")
        except Exception:
            with contextlib.suppress(Exception):
                await self.client.disconnect()
            self.client = None
            raise

    @property
    def label(self) -> str:
        return f"{self.side or '?'} {self.name} [{self.address}]"

    def _on_notify(self, _sender, data) -> None:
        self.notifications += 1
        try:
            frame = proto.parse_frame(bytes(data))
        except Exception:
            self.invalid_notifications += 1
            return
        if not frame.crc_ok:
            self.invalid_notifications += 1
            return
        if frame.opcode == proto.OP_INPUT_REPORT:
            try:
                rep = parse_input_report(frame, protocol_gen=self.protocol_gen)
                rep.side = self.side
                rep.timestamp = time.monotonic()
                if self.on_report is not None:
                    self.on_report(rep)
            except Exception as e:
                self.invalid_notifications += 1
                self.on_log(f"{self.label}: malformed input report {frame.plain.hex(' ')}: {e}")
            return
        fut = self._pending.get(frame.seq)
        if fut is not None and not fut.done():
            fut.set_result(frame)

    async def _write_plain(self, plain: bytes) -> None:
        if self.client is None or not self.connected:
            raise ControllerError("not connected")
        wire = proto.encode(plain)
        async with self._write_lock:
            await self.client.write_gatt_char(proto.WRITE_UUID, wire, response=True)

    async def request(self, opcode: int, payload=(), *, timeout: float = 1.2, retries: int = 0) -> proto.Frame:
        if not self.connected:
            raise ControllerError("not connected")
        loop = asyncio.get_running_loop()
        last_error: Exception | None = None
        for _attempt in range(retries + 1):
            seq = self.seq.next()
            plain = proto.build(opcode, payload, seq)
            fut = loop.create_future()
            self._pending[seq] = fut
            try:
                await self._write_plain(plain)
                return await asyncio.wait_for(fut, timeout=timeout)
            except asyncio.TimeoutError as e:
                last_error = e
            finally:
                self._pending.pop(seq, None)
        raise TimeoutError(f"no reply to opcode 0x{opcode:02X} after {retries + 1} attempt(s)") from last_error

    async def read(self, opcode: int, payload=(), *, timeout: float = 1.2, retries: int = 2) -> bytes:
        frame = await self.request(opcode, payload, timeout=timeout, retries=retries)
        return frame.payload

    async def read_info(self) -> DeviceInfo:
        return parse_device_info(await self.read(proto.OP_DEVICE_INFO))

    async def read_capabilities(self) -> Capabilities:
        return parse_capabilities(await self.read(proto.OP_READ_CAPS, (0, 1)))

    async def read_physical_keys(self) -> list[int]:
        """Read 0xB0 [0,3], count-prefixed RLE physical key list."""
        first = await self.read(proto.OP_READ_CAPS, (0, 3))
        if len(first) < 2:
            raise ControllerError(f"short physical key reply: {first.hex(' ')}")
        # Observed: [total_len, byte_count, rle...].  Keep compatibility with
        # firmware variants where the first count is omitted.
        if len(first) >= 2 and first[0] == len(first) - 1:
            total = int(first[0])
            data = bytearray(first[2:])
        else:
            total = int(first[0]) + 1 if first else 0
            data = bytearray(first[1:])
        chunk = 1
        # Multi-chunk key lists are not emitted by J20 (8 keys/half), but some
        # pads with more keys continue with [chunk, 3].
        while 1 + len(data) < total and chunk <= 32:
            part = await self.read(proto.OP_READ_CAPS, (chunk, 3))
            if not part:
                break
            data.extend(part)
            chunk += 1
        return decode_key_rle(bytes(data))

    async def read_mapping(self, physical: list[int] | None = None) -> list[dict]:
        """Read current remap targets (0xB6); count 0 means identity mapping."""
        if physical is None:
            physical = await self.read_physical_keys()
        first = await self.read(proto.OP_READ_MAPPING, (0,))
        if not first:
            count, data = 0, b""
        else:
            count, data = first[0], bytearray(first[1:])
        chunk = 1
        while len(data) < count and chunk <= 32:
            part = await self.read(proto.OP_READ_MAPPING, (chunk,))
            if not part:
                break
            data.extend(part)
            chunk += 1
        entries: list[dict] = []
        for i, phys in enumerate(physical):
            target_raw = data[i] if i < len(data) else 0
            if target_raw == 0:
                target = phys
                remapped = False
            elif target_raw == phys:
                target = None
                remapped = True  # physically emits nothing / empty key
            else:
                target = target_raw
                remapped = True
            entries.append({
                "input_code": f"0x{phys:02X}", "input": key_name(phys),
                "output_code": None if target is None else f"0x{target:02X}",
                "output": "(empty)" if target is None else key_name(target),
                "remapped": remapped,
            })
        return entries

    async def read_macro_first_packet(self, slot: int, timeout: float = 0.6) -> bytes | None:
        """Read the first 0xB5 packet for a slot. Raw only; no decoding assumptions."""
        try:
            return await self.read(proto.OP_READ_MACRO, (0, slot), timeout=timeout, retries=0)
        except TimeoutError:
            return None

    async def read_summary(self) -> ControllerSummary:
        if self.info is None:
            self.info = await self.read_info()
            self.protocol_gen = self.info.protocol_gen
        caps = await self.read_capabilities()
        physical = await self.read_physical_keys()
        mapping = await self.read_mapping(physical)
        return ControllerSummary(self.info, caps, physical, mapping, self.address, self.name, self.side)

    async def stream_start(self, *, heartbeat: str = "settings", interval: float = proto.HEARTBEAT_INTERVAL_S) -> None:
        if self._streaming:
            return
        if not self.connected:
            raise ControllerError("not connected")
        self._hb_payload = proto.HEARTBEATS[heartbeat]
        self._hb_interval = interval
        self.stream_error = None
        # Key-test start: observed to be ack-less on J20. Reports begin after
        # the first heartbeat request; stop is always sent in stream_stop().
        await self._write_plain(proto.build(proto.OP_STREAM_START, proto.STREAM_PAYLOAD, self.seq.next()))
        self._streaming = True
        self._hb_task = asyncio.create_task(self._heartbeat_loop())

    async def _heartbeat_loop(self) -> None:
        try:
            while self._streaming and self.connected:
                await self._write_plain(proto.build(proto.OP_HEARTBEAT, self._hb_payload, self.seq.next()))
                await asyncio.sleep(self._hb_interval)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.stream_error = e
            self.on_log(f"{self.label}: heartbeat stopped: {type(e).__name__}: {e}")

    async def stream_stop(self) -> None:
        if not self._streaming:
            return
        self._streaming = False
        task, self._hb_task = self._hb_task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        if self.connected:
            with contextlib.suppress(Exception):
                await self._write_plain(proto.build(proto.OP_STREAM_STOP, proto.STREAM_PAYLOAD, self.seq.next()))
            await asyncio.sleep(0.05)

    async def disconnect(self) -> None:
        await self.stream_stop()
        client, self.client = self.client, None
        if client is not None:
            with contextlib.suppress(Exception):
                await client.stop_notify(proto.NOTIFY_UUID)
            with contextlib.suppress(Exception):
                await client.disconnect()
        for fut in self._pending.values():
            if not fut.done():
                fut.cancel()
        self._pending.clear()
