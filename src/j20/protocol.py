"""KeyLinker BLE wire codec used by the AOLION J20 (firmware 2.01).

The codec is a clean-room Python implementation of the framing found in
KeyLinker 3.75 (com.pulsenet.inputset, util.e / util.b / util.b1).

Plaintext frame::

    [opcode] [len] [seq] [rand] [payload ...] [crc8]

* ``len`` is the total frame length (payload length + 5) for simple frames.
* ``seq`` correlates a reply with its request.
* ``crc8`` is a folding CRC over every preceding byte.
* A frame is XOR-obfuscated with two fixed tables before it is written to GATT.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable

SERVICE_UUID = "d7f010e0-660d-46e9-96c3-19c4148bdab5"
WRITE_UUID = "d7f010e1-660d-46e9-96c3-19c4148bdab5"
NOTIFY_UUID = "d7f010e2-660d-46e9-96c3-19c4148bdab5"
ALT_SERVICE_UUID = "00010203-0405-0607-0809-0a0b0c0d1912"
ALT_CHAR_UUID = "00010203-0405-0607-0809-0a0b0c0d2b12"

# Opcodes (requests are >= 0x80; apply/write opcodes are listed for reference).
OP_DEVICE_INFO = 0x91
OP_READ_CAPS = 0xB0
OP_READ_STICKS = 0xB1
OP_READ_TRIGGERS = 0xB2
OP_READ_MOTORS = 0xB3
OP_READ_TURBO = 0xB4
OP_READ_MACRO = 0xB5
OP_READ_MAPPING = 0xB6
OP_READ_LIGHTING = 0xB7

OP_STREAM_START = 0x1B
OP_STREAM_STOP = 0x1C
OP_HEARTBEAT = 0x1D
OP_INPUT_REPORT = 0x1F
OP_WRAPPER = 0x19

STREAM_PAYLOAD = (0x02, 0xDF, 0xAB)
HEARTBEATS = {
    "settings": (0x05, 0xDF, 0xAB, 0x00, 0x02, 0x0C),
    "button_test": (0x05, 0xDF, 0xAB, 0x00, 0x06, 0x05),
    "connect": (0x05, 0xDF, 0xAB, 0x00, 0x0A, 0x02),
    "plain": (0x02, 0xDF, 0xAB),
}
HEARTBEAT_INTERVAL_S = 0.75

# CRC-8 lookup table from util.e (polynomial 0x79, init 0).
CRC_TABLE = (
    0, 121, 242, 139, 51, 74, 193, 184, 102, 31, 148, 237, 85, 44, 167, 222,
    204, 181, 62, 71, 255, 134, 13, 116, 170, 211, 88, 33, 153, 224, 107, 18,
    79, 54, 189, 196, 124, 5, 142, 247, 41, 80, 219, 162, 26, 99, 232, 145,
    131, 250, 113, 8, 176, 201, 66, 59, 229, 156, 23, 110, 214, 175, 36, 93,
    158, 231, 108, 21, 173, 212, 95, 38, 248, 129, 10, 115, 203, 178, 57, 64,
    82, 43, 160, 217, 97, 24, 147, 234, 52, 77, 198, 191, 7, 126, 245, 140,
    209, 168, 35, 90, 226, 155, 16, 105, 183, 206, 69, 60, 132, 253, 118, 15,
    29, 100, 239, 150, 46, 87, 220, 165, 123, 2, 137, 240, 72, 49, 186, 195,
    235, 146, 25, 96, 216, 161, 42, 83, 141, 244, 127, 6, 190, 199, 76, 53,
    39, 94, 213, 172, 20, 109, 230, 159, 65, 56, 179, 202, 114, 11, 128, 249,
    164, 221, 86, 47, 151, 238, 101, 28, 194, 187, 48, 73, 241, 136, 3, 122,
    104, 17, 154, 227, 91, 34, 169, 208, 14, 119, 252, 133, 61, 68, 207, 182,
    117, 12, 135, 254, 70, 63, 180, 205, 19, 106, 225, 152, 32, 89, 210, 171,
    185, 192, 75, 50, 138, 243, 120, 1, 223, 166, 45, 84, 236, 149, 30, 103,
    58, 67, 200, 177, 9, 112, 251, 130, 92, 37, 174, 215, 111, 22, 157, 228,
    246, 143, 4, 125, 197, 188, 55, 78, 144, 233, 98, 27, 163, 218, 81, 40,
)

# XOR tables from util.e (f4031g / f4032h).
KEY_G = (51, 99, 157, 121, 242, 219, 162, 26, 170, 33, 139, 232, 116, 211, 88)
KEY_H = (
    161, 82, 213, 163, 245, 137, 246, 143, 240, 157, 72, 147, 234, 52, 49, 186,
    195, 77, 198, 235, 73, 96, 216, 163, 218, 42, 83, 141, 244, 97, 24, 191,
    174, 215, 111, 81, 228, 160, 217, 146,
)


class ProtocolError(ValueError):
    """Raised for malformed frames or payloads."""


def crc8(data: Iterable[int]) -> int:
    c = 0
    for b in data:
        c = CRC_TABLE[c ^ (b & 0xFF)]
    return c


def check(plain: bytes | bytearray) -> bool:
    return len(plain) >= 5 and crc8(plain[:-1]) == plain[-1]


def encode(plain: bytes | bytearray) -> bytes:
    """Obfuscate a plaintext frame for the GATT write characteristic."""
    p = list(plain)
    n = len(p)
    if n < 5 or n > 20:
        raise ProtocolError(f"unsupported frame length {n}")
    o = [0] * n
    s = p[2] + p[3]
    o[0] = (p[0] ^ (s - 154)) & 0xFF
    o[1] = (p[1] ^ (s + 155)) & 0xFF
    o[2] = ((p[2] - 173) ^ p[3]) & 0xFF
    o[3] = ((p[3] + 191) ^ 219) & 0xFF
    for i in range(4, n - 1):
        o[i] = (p[i] ^ (s - KEY_G[i - 4])) & 0xFF
    o[n - 1] = p[n - 1]
    off = (o[3] & 2) * 10
    return bytes((o[i] ^ KEY_H[off + i]) & 0xFF for i in range(n))


def decode(wire: bytes | bytearray) -> bytes:
    """De-obfuscate a GATT notification. Raises ProtocolError if impossible."""
    w = list(wire)
    n = len(w)
    if n < 5 or n > 20:
        raise ProtocolError(f"unsupported notification length {n}")
    off = 20 if ((w[3] ^ KEY_H[3]) & 2) else 0
    if off + n > len(KEY_H):
        raise ProtocolError("notification too long for XOR table")
    o = [(w[i] ^ KEY_H[off + i]) & 0xFF for i in range(n)]
    o[3] = ((o[3] ^ 219) - 191) & 0xFF
    o[2] = ((o[2] ^ o[3]) + 173) & 0xFF
    s = o[2] + o[3]
    o[1] = (o[1] ^ (s + 155)) & 0xFF
    o[0] = (o[0] ^ (s - 154)) & 0xFF
    for i in range(4, n - 1):
        o[i] = (o[i] ^ (s - KEY_G[i - 4])) & 0xFF
    return bytes(o)


class Sequencer:
    """Sequence counter matching util.e.K(): odd n -> n%128, even n -> n%128+128."""

    def __init__(self, start: int = 0) -> None:
        self.n = start

    def next(self) -> int:
        self.n += 1
        return (self.n % 128) + (128 if self.n % 2 == 0 else 0)


def build(opcode: int, payload: Iterable[int] = (), seq: int = 1, rand: int | None = None) -> bytes:
    """Build a plaintext simple frame. Seq must be supplied by a Sequencer."""
    pl = [int(x) & 0xFF for x in payload]
    if len(pl) > 15:
        raise ProtocolError("payload too large for one simple frame")
    rnd = random.randrange(256) if rand is None else rand & 0xFF
    body = [opcode & 0xFF, len(pl) + 5, seq & 0xFF, rnd, *pl]
    return bytes(body + [crc8(body)])


@dataclass(frozen=True)
class Frame:
    raw: bytes
    opcode: int
    length: int
    seq: int
    rnd: int
    payload: bytes
    crc_ok: bool
    plain: bytes

    @property
    def is_input(self) -> bool:
        return self.opcode == OP_INPUT_REPORT


def parse_frame(wire: bytes | bytearray) -> Frame:
    """Decode an on-air notification into a Frame. Does not raise on bad CRC."""
    plain = decode(wire)
    ok = check(plain)
    return Frame(
        raw=bytes(wire),
        opcode=plain[0],
        length=plain[1],
        seq=plain[2],
        rnd=plain[3],
        payload=bytes(plain[4:-1]) if ok else b"",
        crc_ok=ok,
        plain=plain,
    )


def parse_frame_plain(plain: bytes | bytearray) -> Frame:
    p = bytes(plain)
    ok = check(p)
    return Frame(p, p[0], p[1], p[2], p[3], p[4:-1] if ok else b"", ok, p)


def selftest(rounds: int = 300) -> None:
    seq = Sequencer()
    for _ in range(rounds):
        n = random.randrange(0, 16)
        pkt = build(random.randrange(256), [random.randrange(256) for _ in range(n)], seq.next())
        assert check(pkt)
        wire = encode(pkt)
        assert decode(wire) == pkt
        f = parse_frame(wire)
        assert f.crc_ok and f.plain == pkt


if __name__ == "__main__":
    selftest()
    print("protocol selftest ok")
