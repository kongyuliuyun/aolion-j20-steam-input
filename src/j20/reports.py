"""Device records and live-input report parsing for KeyLinker generation-2 pads."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from .protocol import Frame, OP_INPUT_REPORT, ProtocolError

# Key codes used by KeyLinker physical/macro lists and live reports.
KEY_NAMES: dict[int, str] = {
    0x01: "A", 0x02: "B", 0x03: "X", 0x04: "Y",
    0x05: "L1", 0x06: "R1", 0x07: "L2", 0x08: "R2",
    0x09: "Select", 0x0A: "Start", 0x0B: "L3", 0x0C: "R3",
    0x0D: "Down", 0x0E: "Up", 0x0F: "Right", 0x10: "Left",
    0x11: "Home", 0x12: "LeftStick", 0x13: "RightStick",
    0x14: "L4", 0x15: "R4", 0x16: "L5", 0x17: "R5",
    0x18: "ML", 0x19: "MR", 0x5D: "Minus", 0x5E: "Plus",
    0x60: "Turbo", 0x64: "Fn",
}
NAME_KEYS: dict[str, int] = {v.upper(): k for k, v in KEY_NAMES.items()}
NAME_KEYS.update({"MINUS": 0x5D, "PLUS": 0x5E, "SELECT": 0x5D, "START": 0x5E})

# Codes that are analog stick directions in the macro vocabulary.
STICK_KEYS = {0x12, 0x13}
# Analog trigger codes. In live reports these carry processed/raw values.
TRIGGER_KEYS = {0x07, 0x08}
# The two J20 macro/paddle buttons according to the KeyLinker vocabulary.
BACK_KEY_CODES = {0x18: "ML", 0x19: "MR"}
# Additional physical back-button codes that exist on other KeyLinker pads.
EXTENDED_KEY_CODES = {0x14: "L4", 0x15: "R4", 0x16: "L5", 0x17: "R5"}


def key_name(code: int) -> str:
    return KEY_NAMES.get(code, f"Key0x{code:02X}")


def key_code(name: str) -> int:
    s = name.strip().upper()
    if s in NAME_KEYS:
        return NAME_KEYS[s]
    if s.startswith("KEY0X"):
        return int(s[5:], 16)
    if s.startswith("0X"):
        return int(s, 16)
    raise KeyError(f"unknown controller key {name!r}")


@dataclass(frozen=True)
class KeyRecord:
    state: int
    key: int

    @property
    def name(self) -> str:
        return key_name(self.key)

    @property
    def pressed(self) -> bool:
        return self.state != 0


@dataclass(frozen=True)
class StickRecord:
    state: int
    key: int
    corr_x: int
    corr_y: int
    orig_x: int
    orig_y: int

    @property
    def name(self) -> str:
        return "LeftStick" if self.key == 0x12 else "RightStick"


@dataclass(frozen=True)
class TriggerRecord:
    state: int
    key: int
    processed: int
    raw: int

    @property
    def name(self) -> str:
        return "L2" if self.key == 0x07 else "R2"


@dataclass
class InputReport:
    marker: int
    records: list[KeyRecord | StickRecord | TriggerRecord] = field(default_factory=list)
    raw: bytes = b""
    side: str = ""
    timestamp: float = 0.0

    def __iter__(self) -> Iterator[KeyRecord | StickRecord | TriggerRecord]:
        return iter(self.records)

    def key_records(self) -> list[KeyRecord]:
        return [r for r in self.records if isinstance(r, KeyRecord)]

    def button_events(self) -> list[tuple[int, int]]:
        """Return (key_code, state) for non-analog buttons only."""
        return [(r.key, r.state) for r in self.records if isinstance(r, KeyRecord)]

    def summary(self) -> str:
        parts: list[str] = []
        for r in self.records:
            if isinstance(r, KeyRecord):
                parts.append(f"{r.name}(0x{r.key:02X})={'DOWN' if r.pressed else 'up'}")
            elif isinstance(r, StickRecord):
                parts.append(f"{r.name}=({r.orig_x},{r.orig_y})/corr({r.corr_x},{r.corr_y})")
            else:
                parts.append(f"{r.name}=proc{r.processed}/raw{r.raw}")
        return f"{self.side + ' ' if self.side else ''}[{self.marker:02X}] " + " ".join(parts)


def parse_input_report_payload(payload: bytes, *, protocol_gen: int = 2) -> InputReport:
    """Parse ``Frame.payload`` of an opcode 0x1F report.

    Observed layout on J20: ``[marker]`` then one or more records:
    * key: ``state, key`` (state 1 = down, 0 = up)
    * stick (0x12/0x13): gen2 ``state,key,corrX,corrY,origX,origY``;
      gen1 ``state,key,origX,origY``
    * trigger (0x07/0x08): gen2 ``state,key,processed,raw``; gen1 ``state,key,raw``

    Short frames carry only the key that changed. A press and a release are
    separate notifications, so callers must treat these as edge events.
    """
    if len(payload) < 3:
        raise ProtocolError(f"input report too short: {payload.hex(' ')}")
    marker = payload[0]
    body = payload[1:]
    records: list[KeyRecord | StickRecord | TriggerRecord] = []
    i = 0
    n = len(body)
    while i + 1 < n:
        state, key = body[i], body[i + 1]
        if key in STICK_KEYS:
            need = 6 if protocol_gen >= 2 else 4
            if i + need > n:
                raise ProtocolError(f"truncated stick record at {i}: {body[i:].hex(' ')}")
            if protocol_gen >= 2:
                records.append(StickRecord(state, key, body[i + 2], body[i + 3], body[i + 4], body[i + 5]))
            else:
                records.append(StickRecord(state, key, body[i + 2], body[i + 3], body[i + 2], body[i + 3]))
            i += need
        elif key in TRIGGER_KEYS and protocol_gen >= 2:
            if i + 4 > n:
                # Some legacy-ish firmware sends triggers as two-byte keys; be permissive.
                records.append(KeyRecord(state, key))
                i += 2
            else:
                records.append(TriggerRecord(state, key, body[i + 2], body[i + 3]))
                i += 4
        else:
            records.append(KeyRecord(state, key))
            i += 2
    if i != n:
        raise ProtocolError(f"trailing byte in input report: {body[i:].hex(' ')} (full={payload.hex(' ')})")
    return InputReport(marker=marker, records=records, raw=payload)


def parse_input_report(frame: Frame | bytes, *, protocol_gen: int = 2) -> InputReport:
    if isinstance(frame, (bytes, bytearray)):
        from .protocol import parse_frame

        frame = parse_frame(frame)
    if frame.opcode != OP_INPUT_REPORT:
        raise ProtocolError(f"not an input report: opcode 0x{frame.opcode:02X}")
    if not frame.crc_ok:
        raise ProtocolError("bad CRC")
    rep = parse_input_report_payload(frame.payload, protocol_gen=protocol_gen)
    rep.raw = frame.plain
    return rep


def run_lists(raw: bytes) -> list[list[int]]:
    """Decode 0xB0 list pages: ``[byte_count, key_count, rle...]...``.

    A literal (<0x80) is one key; a byte >0x80 continues the previous key with
    ``(byte & 0x7F)-1`` further consecutive codes.
    """
    if not raw:
        return []
    items = raw[1 : 1 + raw[0]]
    lists: list[list[int]] = []
    i = 0
    while i < len(items):
        count = items[i]
        i += 1
        out: list[int] = []
        while len(out) < count and i < len(items):
            v = items[i]
            i += 1
            if v > 0x80:
                if not out:
                    raise ProtocolError("run-length continuation without a previous key")
                last = out[-1]
                for k in range(1, v - 0x80 + 1):
                    out.append(last + k)
            elif v != 0x80:
                out.append(v)
        lists.append(out)
    return lists


def decode_key_rle(data: bytes) -> list[int]:
    """Decode a physical-key RLE block (no leading counts)."""
    keys: list[int] = []
    for v in data:
        if v & 0x80:
            n = (v & 0x7F) - 1
            if not keys or n < 0:
                raise ProtocolError(f"invalid key RLE byte 0x{v:02X}")
            last = keys[-1]
            for _ in range(n):
                last += 1
                keys.append(last)
        else:
            keys.append(v)
    return keys


@dataclass
class DeviceInfo:
    vid: str
    pid: str
    version: str
    model: int
    sensor: bool
    is_new_2_ver: int
    config_byte: int
    raw: bytes

    @property
    def device_id(self) -> int:
        try:
            return int(self.pid[:2], 16) >> 4
        except ValueError:
            return 0

    @property
    def protocol_gen(self) -> int:
        return 2 if self.is_new_2_ver == 2 else 1

    def as_dict(self) -> dict:
        return {
            "vid": self.vid, "pid": self.pid, "version": self.version,
            "model": self.model, "sensor": self.sensor,
            "is_new_2_ver": self.is_new_2_ver, "protocol_gen": self.protocol_gen,
            "config_byte": f"0x{self.config_byte:02X}", "raw": self.raw.hex(" "),
        }


def parse_device_info(payload: bytes) -> DeviceInfo:
    """Parse the reply to 0x91. Payload is ``[len, vid_hi, vid_lo, pid_hi, pid_lo, ver_major, ver_minor, config?]``."""
    data = bytes(payload)
    if len(data) >= 2 and data[0] == len(data) - 1:
        data = data[1:]
    if len(data) < 6:
        raise ProtocolError(f"device info too short: {payload.hex(' ')}")
    cfg = data[6] if len(data) >= 7 else 0
    model = cfg & 0x0F
    gen = cfg >> 5
    if gen == 2 and model in (0, 7, 8):
        gen = 1
    return DeviceInfo(
        vid=f"{data[0]:02x}{data[1]:02x}",
        pid=f"{data[2]:02x}{data[3]:02x}",
        version=f"{data[4]:x}.{data[5]:02x}",
        model=model,
        sensor=bool(cfg & 0x10),
        is_new_2_ver=gen,
        config_byte=cfg,
        raw=bytes(payload),
    )


@dataclass
class Capabilities:
    raw: bytes
    analog_3d: bool
    rocker_right: bool
    rocker_left: bool
    trigger: bool
    trigger_right: bool
    trigger_left: bool
    motor_count: int
    turbo: bool
    macro_mask: int
    change_key: bool
    light_mask: int
    eq: bool
    nfc_slots: int
    gamepad_right: bool
    gamepad_left: bool
    gamepad_pro: bool
    sensor: bool

    @property
    def macro_slots(self) -> list[int]:
        return [i for i in range(8) if self.macro_mask & (1 << i)]

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "raw"} | {"raw": self.raw.hex(" ")}


def parse_capabilities(payload: bytes) -> Capabilities:
    """Parse the 11-byte feature block returned by 0xB0 [0,1]."""
    p = bytes(payload)
    if len(p) < 11:
        raise ProtocolError(f"capability payload too short: {p.hex(' ')}")
    return Capabilities(
        raw=p,
        analog_3d=p[1] != 0,
        rocker_right=bool(p[1] & 1),
        rocker_left=bool(p[1] & 2),
        trigger=p[2] != 0,
        trigger_right=bool(p[2] & 1),
        trigger_left=bool(p[2] & 2),
        motor_count=sum(1 for i in range(4) if p[3] & (1 << i)),
        turbo=p[4] != 0,
        macro_mask=p[5],
        change_key=p[6] != 0,
        light_mask=p[7],
        eq=p[8] != 0,
        nfc_slots=p[9] & 0x0F,
        gamepad_right=bool(p[9] & 0x10),
        gamepad_left=bool(p[9] & 0x20),
        gamepad_pro=bool(p[9] & 0x40),
        sensor=p[10] != 0,
    )


@dataclass
class MacroInfo:
    slot: int
    raw_chunks: list[bytes]

    @property
    def empty(self) -> bool:
        return not self.raw_chunks or all(not any(c) for c in self.raw_chunks)

    def to_hex(self) -> str:
        return " ".join(c.hex(" ") for c in self.raw_chunks if c)
