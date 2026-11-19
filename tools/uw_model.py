"""The loader model of Ultima Underworld: what the root, its VROOMM overlays and the drivers
should hold in memory.

Adapted from Wing Commander 2 tools/wc2_model.py at bd4f3566d8e5fe41f941f71039bbf4f322d27b55
(its loader model; the trace-corpus helpers are left out until the map needs them). UW.EXE
is built with the same Borland overlay manager (VROOMM) as WC2.EXE: the move, the read and
the relocation routines match byte for byte at a fixed distance (UW.EXE = WC2.EXE + 2A8DEh
over the manager code, MEASURED), so WC2's model of a loaded overlay holds; the addresses
here are UW's own.

Image offsets number the root and its overlays alike: the MZ load image is offsets
0..len(image)-1, and the FBOV area that follows it in the file keeps going at file offset -
MZ header (the trace patch attributes overlay reads so).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

ROOT = "UW.EXE"
# The relocation loop (UW.EXE+39E32) looks a segment word w up in the record at
# 5A66h:(w & FFF8h) (`mov ax,5A66h; mov ds,ax` at +39E39, MEASURED): 8-byte records,
# word 0 the link segment (the MZ relocations make it absolute in memory).
SEG_TABLE = 0x5A660
# VROOMM's copies (dosbox-x-uw-vroomm.patch): the move's `rep movsw` and the EMS cache's
# store and load `rep movsb`. The trace carries ownership through them, so in a traced
# snapshot they are never a byte's last writer; one that is means stale residency.
COPY_SITES = ("UW.EXE+3A0FD", "UW.EXE+3A41D", "UW.EXE+3A488")


@dataclass
class Overlay:
    stub: int                   # image offset of its stub segment in the root
    code: int                   # image offset of its first code byte (FBOV area)
    size: int                   # code bytes
    relocs: list[int]           # code offsets of segment words
    entries: list[int] = field(default_factory=list)  # code offsets of the stub's entries

    @property
    def end(self) -> int:
        """Image offset after the code and its relocation records."""
        return self.code + self.size + 2 * len(self.relocs)


def mz(path: Path) -> tuple[bytes, list[tuple[int, int]], tuple[int, int]]:
    data = path.read_bytes()
    last, pages, nrel, hdr = struct.unpack_from("<HHHH", data, 2)
    size = pages * 512 - (512 - last if last else 0) - hdr * 16
    ip, cs = struct.unpack_from("<HH", data, 0x14)
    relo = struct.unpack_from("<H", data, 0x18)[0]
    rels = [struct.unpack_from("<HH", data, relo + 4 * i) for i in range(nrel)]
    return data[hdr * 16: hdr * 16 + size], rels, (cs, ip)


def overlays(ref: Path) -> list[Overlay]:
    """The VROOMM overlays (tools/bc_exe.py), at image offsets."""
    import bc_exe
    x = bc_exe.load(str(ref / ROOT))
    base = x.fbov - x.header + 16
    out = []
    for o in x.overlays:
        code = base + o.file_off
        rel = x.data[x.header + code + o.code_size: x.header + code + o.code_size + o.reloc_size]
        out.append(Overlay(o.stub_off, code, o.code_size,
                           [struct.unpack_from("<H", rel, 2 * i)[0] for i in range(o.reloc_size // 2)],
                           list(o.entries)))
    return sorted(out, key=lambda o: o.code)


def image_file(ref: Path) -> bytes:
    """UW.EXE from the load image on: image offset k is byte k."""
    data = (ref / ROOT).read_bytes()
    return data[struct.unpack_from("<H", data, 8)[0] * 16:]


def root_image(load: int, ref: Path) -> bytearray:
    """The MZ load image relocated at load segment `load`, with the entry frame of the
    DOS EXEC: DOSBox-X pushes the entry CS and IP on the initial stack and enters with
    RETF (src/dos/dos_execute.cpp, LOADNGO), so the 4 bytes below the initial SS:SP hold
    IP, then CS + load."""
    image, rels, (cs, ip) = mz(ref / ROOT)
    out = bytearray(image)
    for off, seg in rels:
        a = seg * 16 + off
        struct.pack_into("<H", out, a, (struct.unpack_from("<H", out, a)[0] + load) & 0xFFFF)
    data = (ref / ROOT).read_bytes()
    ss, sp = struct.unpack_from("<HH", data, 0x0E)
    frame = ss * 16 + sp - 4
    if 0 <= frame <= len(out) - 4:
        struct.pack_into("<HH", out, frame, ip, (cs + load) & 0xFFFF)
    return out


def overlay_code(o: Overlay, load: int, image: bytes, stubs: dict[int, Overlay]) -> bytearray:
    """An overlay's code as VROOMM leaves it after the load: each segment word w becomes
    load + the link segment in segment record w & FFF8h. If bit 0 of w is set and the word
    is the segment of `mov r,seg; push r; mov r,off; push r` into an overlay stub, an `off`
    equal to one of that stub's entries becomes the entry's stub offset (UW.EXE+39E56,
    WC2.EXE+F578)."""
    code = bytearray(image[o.code:o.code + o.size])
    for f in o.relocs:
        w = struct.unpack_from("<H", code, f)[0]
        seg = struct.unpack_from("<H", image, SEG_TABLE + (w & 0xFFF8))[0]
        struct.pack_into("<H", code, f, (seg + load) & 0xFFFF)
        if w & 1 and far_pointer_form(code, f):
            t = stubs.get(seg * 16)
            off = struct.unpack_from("<H", code, f + 4)[0]
            if t is not None and off in t.entries:
                struct.pack_into("<H", code, f + 4, 0x20 + 5 * t.entries.index(off))
    return code


def far_pointer_form(code: bytes, f: int) -> bool:
    """`mov r,imm; push r; mov r,imm; push r` with one register r around the segment
    word at f (the manager's test)."""
    if f < 1 or f + 7 > len(code):
        return False
    r = code[f - 1] & 7
    return (code[f - 1] & 0xF8 == 0xB8 and code[f + 2] == 0x50 | r and
            code[f + 3] == 0xB8 | r and code[f + 6] == 0x50 | r)


def module_file(ref: Path, name: str) -> Path:
    """The installed file of a module other than the root (the drivers are in SOUND)."""
    hits = [p for p in ref.rglob("*") if p.is_file() and p.name.upper() == name.upper()]
    if len(hits) != 1:
        raise FileNotFoundError(f"{name}: {len(hits)} files in {ref}")
    return hits[0]
