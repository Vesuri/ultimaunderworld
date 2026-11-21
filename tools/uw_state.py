"""The game state a milestone's scene is judged by, read from a snapshot's RAM.

MEASURED (UW.EXE; offsets in DGROUP, reference.dgroup gives the run's DGROUP):
- the player's x, y, z at DS:25A6h, 25A8h, 25AAh (256 to a tile; z is 64 a floor-height
  step) and facing at DS:7078h (65536 a turn, 0 = north = +y, clockwise);
- the level's 64 by 64 tile map, 4 bytes a tile, its first object in bits 22-31, found by
  the first 256 bytes of the installed LEV.ARK's first block (row 0, solid rock, never
  changed in play); the object table at +4000h, 27-byte records below index 256 and 8-byte
  ones above, the next object in bits 6-15 of the word at +4. Byte 8 of a creature's record
  is its hit points, the player's object 1 included (MEASURED: the rat's 4, 3, 0 in m20;
  the player's 4, 2, 0 under two hits in m37's corridor and the death screen at 0). The
  record layout is INFERRED from third-party descriptions, each field confirmed as above.
"""

from __future__ import annotations

import struct
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LEVEL_ARK = REPO / 'tmp/dos/installed/UW/DATA/LEV.ARK'
POSE, FACING = 0x25A6, 0x7078
PLAYER = 1
_probe: bytes | None = None


def probe() -> bytes:
    global _probe
    if _probe is None:
        d = LEVEL_ARK.read_bytes()
        n, = struct.unpack_from('<H', d, 0)
        off = struct.unpack_from(f'<{n}I', d, 2)[0]
        _probe = d[off:off + 256]
    return _probe


def pose(ram: bytes, ds: int) -> list[float]:
    """[x, y, z, facing degrees]."""
    x, y, z = struct.unpack_from('<HHH', ram, ds + POSE)
    h, = struct.unpack_from('<H', ram, ds + FACING)
    return [x / 256, y / 256, z, h * 360 / 65536]


def tile_map(ram: bytes) -> int:
    base = ram.find(probe())
    if base < 0:
        raise LookupError('the tile map is not in RAM')
    return base


def record(base: int, obj: int) -> int:
    return base + 0x4000 + (27 * obj if obj < 256 else 27 * 256 + 8 * (obj - 256))


def hit_points(ram: bytes, obj: int = PLAYER) -> int:
    return ram[record(tile_map(ram), obj) + 8]


def place(ram: bytes, obj: int) -> list[float] | None:
    """The object's (x, y) in tiles from the tile lists, None in none of them."""
    base = tile_map(ram)
    for t in range(4096):
        o = struct.unpack_from('<I', ram, base + 4 * t)[0] >> 22
        for _ in range(256):
            if not o:
                break
            if o == obj:
                w, = struct.unpack_from('<H', ram, record(base, obj) + 2)
                return [t % 64 + (((w >> 13) & 7) + 0.5) / 8, t // 64 + (((w >> 10) & 7) + 0.5) / 8]
            o = struct.unpack_from('<H', ram, record(base, o) + 4)[0] >> 6
    return None
