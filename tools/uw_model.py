"""The loader model of Ultima Underworld: what the root, its VROOMM overlays and the drivers
should hold in memory.

Adapted from Wing Commander 2 tools/wc2_model.py at bd4f3566d8e5fe41f941f71039bbf4f322d27b55:
its loader model, and (S4) the translator's side: the module list, the two scopes, the code
ranges and the trace-corpus helpers. Both scopes are empty until S7 and S8 put modules in
them: X86_SCOPE, the modules the decoder and the IR are proved on, and SCOPE, the modules
generated as 68020 code; S8 puts the root and both drivers in both. UW.EXE
is built with the same Borland overlay manager (VROOMM) as WC2.EXE: the move, the read and
the relocation routines match byte for byte at a fixed distance (UW.EXE = WC2.EXE + 2A8DEh
over the manager code, MEASURED), so WC2's model of a loaded overlay holds; the addresses
here are UW's own.

Image offsets number the root and its overlays alike: the MZ load image is offsets
0..len(image)-1, and the FBOV area that follows it in the file keeps going at file offset -
MZ header (the trace patch attributes overlay reads so).
"""

from __future__ import annotations

import csv
import struct
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REF = REPO / "tmp/dos/installed/UW"   # the pinned install (make dos-install)
RUNS = REPO / "ref/dosbox/runs"        # milestone runs (make dos-reference)
ROOT = "UW.EXE"
X86_SCOPE = [ROOT, "SBFM.ADV", "SBDIG.ADV"]   # decode and IR: S8
SCOPE = list(X86_SCOPE)      # 68020 generation: S8
OUT_OF_SCOPE: list[str] = []
# The sound drivers the reference machine loads (S7e): every trace's modules.csv names
# UW.EXE, SBFM.ADV (FM music) and SBDIG.ADV (digitized sound) once the machine has its
# Sound Blaster (MEASURED, the reference set; docs/drivers.md). A driver is read whole to a
# paragraph and called at load:offset with IP = file offset (MEASURED, edges.csv:
# UW.EXE+21828 to SBFM.ADV+287A, its function 64h), so its code range is the file at
# CS = its load paragraph.
DRIVERS: tuple[str, ...] = ("SBFM.ADV", "SBDIG.ADV")
# Root code: the segment records 0..49 end at 3AC47h, where the data records start (DERIVED
# from the records). Every record below holds code whatever its flags: 90h and 6E7h have
# flags 0 and run (MEASURED, executed starts in both), so WC2's rule that flag 1 marks code
# does not hold here. The overlay stubs:
# the first stub at 5AB90h to the last one's 20h + 5 bytes an entry (DERIVED, bc_exe).
# S7d checks both against the traces.
ROOT_CODE_END = 0x3AC47
# Code in the root's data: the INT 0 (divide error) vector is 578E:04D0 (set at +21161,
# `mov dx,4D0h`; MEASURED, interrupts.csv), a `jmp far cs:[4D5h]` through a code variable
# (annotations/code-vars.csv): (segment, IP, bytes), its own code range (S8).
THUNKS = ((0x578E, 0x04D0, 5),)
STUBS = (0x5AB90, 0x5C0E4)
SEG_TABLE_END = 0x5AB58     # 159 records (DERIVED: the link segments ascend to here)
# The relocation loop (UW.EXE+39E32) looks a segment word w up in the record at
# 5A66h:(w & FFF8h) (`mov ax,5A66h; mov ds,ax` at +39E39, MEASURED): 8-byte records,
# word 0 the link segment (the MZ relocations make it absolute in memory).
SEG_TABLE = 0x5A660
# VROOMM's copies (dosbox-x-uw-vroomm.patch): the move's `rep movsw` and the EMS cache's
# store and load `rep movsb`. The trace carries ownership through them, so in a traced
# snapshot they are never a byte's last writer; one that is means stale residency.
COPY_SITES = ("UW.EXE+3A0FD", "UW.EXE+3A41D", "UW.EXE+3A488")
# --- VROOMM, the overlay manager (S7d; docs/vroomm.md, tools/vroomm_check.py) ---
# Code: segment record 39A0h, 1247h bytes (MEASURED, the records and its disassembly).
# Data: segment 5A4Ch, the word at code+9 (`mov ds,cs:[9]` throughout, MEASURED); its
# fields are WC2's 70h higher from WC2's [A0] on, the hooks 10h higher (MEASURED, read).
MGR_CODE = 0x39A00
MGR_DATA = 0x5A4C0
TRAP_IRET = MGR_CODE + 0x549   # the INT 3Fh handler's IRET (MEASURED, read; edges.csv)
# _ovrbuffer (5C0F:123E, read at 39A0:0D32, MEASURED; 300h paragraphs in the image): the
# buffer is it, or 2 x (the largest need + 2) if that is not smaller (39A0:0D24-0D42).
OVRBUFFER = 0x5D32E
FILE_LOADER = 0x04B6    # stub word 18h after init (39A0:02D5): the file reader (MEASURED)
EMS_LOADER = 0x0A3B     # the EMS cache's loader, descriptor word 0Ch (39A0:0992, MEASURED)
RET_HOOK = 0x0D17       # data [20h] in the image: the eviction hook is a RET (MEASURED)
EMS_HOOK = 0x0D01       # [20h] after _OvrInitEms (39A0:09AF): stores to the cache (MEASURED)
# The EMS cache descriptor at data+140h: dword start, end, allocation point; word loader;
# word the cached stubs' list head (linked through stub word 0Eh). The game calls
# _OvrInitEms(0, 0, 0) (UW.EXE+37308, MEASURED): its own handle, from page 0, as many
# pages as the FBOV data needs if the EMM has them free (39A0:0908-0942, read). FBOV: the
# header's image offset (DERIVED, bc_exe; the trace's 16-byte read); dword 4 its size.
EMS_DESC = 0x140
FBOV = 0x63930


def ems_cache_bytes(image: bytes) -> int:
    """The EMS cache's size: the FBOV data's size in whole 16 KiB pages (DERIVED)."""
    size = struct.unpack_from("<I", image, FBOV + 4)[0]
    return (size + 0x3FFF) // 0x4000 * 0x4000


def paras(o: Overlay) -> int:
    """Paragraphs an overlay takes in the buffer: its code and the next one's back
    pointer (39A0:0791, MEASURED)."""
    return (o.size + 0x11) >> 4


def need(o: Overlay) -> int:
    """Paragraphs free for a load: the code and its relocation records (39A0:079D)."""
    return paras(o) + ((2 * len(o.relocs) + 0x0F) >> 4)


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


def overlays(ref: Path = REF) -> list[Overlay]:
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


def image_file(ref: Path = REF) -> bytes:
    """UW.EXE from the load image on: image offset k is byte k."""
    data = (ref / ROOT).read_bytes()
    return data[struct.unpack_from("<H", data, 8)[0] * 16:]


def root_image(load: int, ref: Path = REF) -> bytearray:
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


# --- The translator's side (S4, from WC2's model) ---

@dataclass
class Module:
    name: str
    data: bytes                 # file bytes (root: load image), unrelocated
    code_start: int             # module offset of the first code byte
    link_seg: int               # link segment of code_start
    fixups: list[int] = field(default_factory=list)  # module offsets of segment words
    index: int = -1             # overlay index
    end_seg: int = 0
    flags: int = 0
    paras: int = 0

    @property
    def link_lo(self) -> int:
        return self.link_seg * 16

    @property
    def link_hi(self) -> int:
        return self.link_lo + len(self.data) - self.code_start

    def to_link(self, off: int) -> int:
        return self.link_lo + off - self.code_start

    def from_link(self, linear: int) -> int:
        return linear - self.link_lo + self.code_start


def records(image: bytes) -> list[tuple[int, int, int]]:
    """(link segment, size, flags) of every root segment record."""
    return [struct.unpack_from("<HHH", image, a) for a in range(SEG_TABLE, SEG_TABLE_END, 8)]


def root_code_segs(image: bytes) -> list[int]:
    """Link segments of the root's code (the records that end at or below the root code's
    end); a root instruction runs with the highest one at or below it."""
    return sorted({s for s, n, _ in records(image) if s * 16 + n <= ROOT_CODE_END})


def program_image(ref: Path = REF, ovls: list[Overlay] | None = None) -> bytes:
    """UW.EXE's image with every overlay's code relocated at load segment 0: segment words
    are link segments (the sweep's and the translator's bytes)."""
    image = image_file(ref)
    ovls = ovls if ovls is not None else overlays(ref)
    stubs = {o.stub: o for o in ovls}
    data = bytearray(image)
    for o in ovls:
        data[o.code:o.code + o.size] = overlay_code(o, 0, image, stubs)
    return bytes(data)


@dataclass
class CodeRange:
    """Bytes that run with one CS rule: the root (CS = the highest root code segment at or
    below), an overlay (CS = `base`, IP 0 at `lo`)."""
    name: str                   # UW.EXE, O5AB9 (the overlay's stub segment)
    module: str
    lo: int
    hi: int
    base: int | None            # CS link paragraph; None for the root's segment rule

    def has(self, off: int) -> bool:
        return self.lo <= off < self.hi


def code_ranges(ref: Path = REF, ovls: list[Overlay] | None = None) -> list[CodeRange]:
    """The root and the overlays; an overlay runs at a run-time buffer segment, its CS here
    is the paragraph of its image offset, so IP 0 is its first byte."""
    ovls = ovls if ovls is not None else overlays(ref)
    out = [CodeRange(ROOT, ROOT, 0, ROOT_CODE_END, None)]
    for o in ovls:
        assert o.code % 16 == 0, f"overlay {o.stub:05X} code not paragraph-aligned"
        out.append(CodeRange(f"O{o.stub // 16:04X}", ROOT, o.code, o.code + o.size, o.code >> 4))
    for f in DRIVERS:
        out.append(CodeRange(f, f, 0, len(module_file(ref, f).read_bytes()), 0))
    for seg, ip, n in THUNKS:
        out.append(CodeRange(f"T{seg:04X}", ROOT, seg * 16 + ip, seg * 16 + ip + n, seg))
    return out


def driver_table(data: bytes) -> list[tuple[int, int]]:
    """An AIL driver's function table: (function, offset) word pairs from the offset in its
    first word (20h, after the copyright text), ending at FFFFh (DERIVED, SBFM.ADV; that
    the numbers are AIL's functions is INFERRED from the copyright line)."""
    out, a = [], struct.unpack_from("<H", data, 0)[0]
    while a + 4 <= len(data):
        fn, off = struct.unpack_from("<HH", data, a)
        if fn == 0xFFFF:
            break
        out.append((fn, off))
        a += 4
    return out


def module_path(name: str, ref: Path = REF) -> Path:
    return ref / name if name == ROOT else module_file(ref, name)


def load_modules(ref: Path = REF) -> dict[str, Module]:
    """UW.EXE: the root and its overlays in one image, the overlays relocated at load
    segment 0 (link address = image offset); each driver whole, unrelocated, at link 0."""
    ovls = overlays(ref)
    _, rels, _ = mz(ref / ROOT)
    out = {ROOT: Module(ROOT, program_image(ref, ovls), 0, 0,
                        sorted({s * 16 + o for o, s in rels} | {o.code + f for o in ovls for f in o.relocs}))}
    for f in DRIVERS:
        out[f] = Module(f, module_file(ref, f).read_bytes(), 0, 0)
    return out


def entry(ref: Path = REF) -> int:
    _, _, (cs, ip) = mz(ref / ROOT)
    return cs * 16 + ip


def thunks(mods: dict[str, Module]) -> list[tuple[int, str, int]]:
    """SWOTL's PLINK thunks; VROOMM has stubs instead (S7d)."""
    return []


def link_owners(mods: dict[str, Module], linear: int) -> list[str]:
    """Modules whose link range contains a link linear address."""
    return [m.name for m in mods.values() if m.link_lo <= linear < m.link_hi]


# The trace corpus: the reference set (the newest `make dos-reference` base with every
# milestone of reference/milestones.csv passed; other ms-* runs are single milestones,
# the reference checks' plants among them) and, from S9, the host references.
CORPUS = "reference host-*"


def reference_set() -> list[Path]:
    """The run directories of the newest base whose runs cover every milestone, each
    passed (result.txt `0 snapshot ...`)."""
    with (REPO / "reference/milestones.csv").open() as f:
        names = [r["name"] for r in csv.DictReader(f)]
    bases: dict[str, dict[str, Path]] = {}
    for p in RUNS.glob("ms-*"):
        for n in names:
            if p.name.endswith("-" + n):
                bases.setdefault(p.name[:-len(n) - 1], {})[n] = p
    for base in sorted(bases, reverse=True):
        got = bases[base]
        if len(got) == len(names) and all(
                (p / "result.txt").exists() and (p / "result.txt").read_text().startswith("0 ")
                for p in got.values()):
            return [got[n] for n in names]
    return []


def runs(patterns: str = CORPUS) -> list[Path]:
    """Traces of the runs matching any of the space-separated globs (`reference`: the
    reference set; `reference:NAME`: its run of milestone NAME)."""
    def one(g: str):
        if g == "reference":
            return reference_set()
        if g.startswith("reference:"):
            return [p for p in reference_set() if p.name.endswith("-" + g.split(":", 1)[1])]
        return RUNS.glob(g)
    found = {p for g in patterns.split() for p in one(g)}
    return sorted(p / "trace" for p in found if (p / "trace/summary.txt").exists())


def executed(traces: list[Path]) -> dict[str, set[int]]:
    """Union of executed instruction starts per module."""
    out: dict[str, set[int]] = {}
    for t in traces:
        for f in t.glob("executed-*.bin"):
            name = f.name[len("executed-"):-len(".bin")]
            s = out.setdefault(name, set())
            s.update(i for i, b in enumerate(f.read_bytes()) if b)
    return out


def edges(traces: list[Path]) -> set[tuple[str, int, str, int]]:
    out = set()
    for t in traces:
        with (t / "edges.csv").open() as f:
            for r in csv.DictReader(f):
                out.add((r["from_module"], int(r["from_offset"], 16),
                         r["to_module"], int(r["to_offset"], 16)))
    return out


def csv_rows(traces: list[Path], name: str) -> list[dict]:
    rows = []
    for t in traces:
        p = t / name
        if p.exists():
            with p.open() as f:
                for r in csv.DictReader(f):
                    r["_run"] = t.parent.name
                    rows.append(r)
    return rows


def residency(path: Path) -> list[tuple[int, int, str, int]]:
    """(first linear, end linear, module, module offset of first) rows."""
    with path.open() as f:
        return [(int(r["first_para"], 16) * 16, (int(r["last_para"], 16) + 1) * 16, r["module"],
                 int(r["module_offset"], 16)) for r in csv.DictReader(f)]


def locate(rows: list[tuple[int, int, str, int]], linear: int) -> tuple[str, int] | None:
    for lo, hi, mod, off in rows:
        if lo <= linear < hi:
            return mod, off + linear - lo
    return None
