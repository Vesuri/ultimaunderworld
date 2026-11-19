#!/usr/bin/env python3
"""The image proof: rebuild what UW.EXE, its overlays and its drivers should hold, and
compare it with a snapshot's RAM (open work S5).

Adapted from Wing Commander 2 tools/load_image.py at bd4f3566d8e5fe41f941f71039bbf4f322d27b55.
Loader model (tools/uw_model.py):
- Root: the MZ load image at the load segment, each relocation word += load seg.
- Overlays (VROOMM): code read from the FBOV area to the buffer; each segment word w of
  the code becomes load seg + the link segment in root segment record w / 8. The
  relocation records after the code, and any other FBOV byte, are file bytes. The trace
  patch (dosbox-x-uw-vroomm.patch) moves module ownership with VROOMM's moves and
  carries it through VROOMM's EMS cache, so an overlay is checked wherever it now is.
- Drivers (.ADV): file bytes.

The reference files are the run's own copy of the pinned installation (c/UW). Every
snapshot residency row is compared with the rebuilt bytes. A differing byte must have a CPU
writer since its load (snapshot `writes.csv`) or be the byte the last traced DOS read put
there (`events.csv.gz` with `reads.bin`: buffers that cover paragraphs partly); written
bytes are split into executed instruction bytes (trace bitmap + Capstone length:
self-modifying code, listed by writer) and data. A code read, and a VROOMM move, also owns
its trailing partial paragraph: bytes past an overlay's code up to the paragraph after its
relocation records, and bytes in a row's last paragraph that no DOS read wrote or that are
loader input, are outside the module ("outside"). Exit 1 if any byte differs without a
writer (the first ones are named by module and offset), if a byte's last writer is one of
VROOMM's copies (uw_model.COPY_SITES: the residency did not follow the copy), or if no row
of the root was compared. --plant LINEAR flips that RAM byte first (the gate's own test).
"""

from __future__ import annotations

import argparse
import bisect
import csv
import gzip
import sys
from collections import Counter
from pathlib import Path

import capstone

import uw_model as M


class Expected:
    """Expected bytes by module and module offset."""

    def __init__(self, ref: Path, load: int, modules: set[str]):
        self.file = M.image_file(ref)
        self.root = M.root_image(load, ref)
        self.ovls = M.overlays(ref)
        self.starts = [o.code for o in self.ovls]
        stubs = {o.stub: o for o in self.ovls}
        self.code = {o.code: M.overlay_code(o, load, self.file, stubs) for o in self.ovls}
        self.drivers = {d: M.module_file(ref, d).read_bytes() for d in modules if d != M.ROOT}

    def byte(self, module: str, off: int) -> int | None:
        if module in self.drivers:
            data = self.drivers[module]
            return data[off] if 0 <= off < len(data) else None
        if module != M.ROOT or off < 0:
            return None
        if off < len(self.root):
            return self.root[off]
        k = bisect.bisect_right(self.starts, off) - 1
        if k >= 0 and off < self.ovls[k].code + self.ovls[k].size:
            return self.code[self.ovls[k].code][off - self.ovls[k].code]
        return self.file[off] if off < len(self.file) else None

    def loader_input(self, module: str, off: int) -> bool:
        """UW.EXE bytes past the root that are not overlay code: the FBOV header and
        relocation records, which the loader consumes."""
        if module != M.ROOT or off < len(self.root):
            return False
        k = bisect.bisect_right(self.starts, off) - 1
        return k < 0 or off >= self.ovls[k].code + self.ovls[k].size

    def overlay_tail(self, module: str, off: int) -> bool:
        """UW.EXE bytes past an overlay's code up to the paragraph after its relocation
        records (the read): loader input, never image, or what the buffer held there."""
        if module != M.ROOT or off < len(self.root):
            return False
        k = bisect.bisect_right(self.starts, off) - 1
        if k < 0:
            return False
        o = self.ovls[k]
        return o.code + o.size <= off < o.code + ((o.end - o.code + 15) & ~15)

    def image(self, module: str) -> bytes:
        """A flat image for instruction lengths (module offset 0 = byte 0)."""
        if module in self.drivers:
            return self.drivers[module]
        flat = bytearray(self.file)
        flat[:len(self.root)] = self.root
        for o in self.ovls:
            flat[o.code:o.code + o.size] = self.code[o.code]
        return bytes(flat)


def dos_reads(trace: Path, until: int) -> dict[int, int]:
    """Linear address -> byte from the last traced DOS read before `until`."""
    payload = (trace / "reads.bin").read_bytes()
    out = {}
    with gzip.open(trace / "events.csv.gz", "rt") as stream:
        for line in stream:
            f = line.rstrip("\n").split(",", 4)
            if len(f) < 5 or f[1] != "read":
                continue
            if int(f[0]) > until:
                break
            name, *kv = f[4].split()
            kv = dict(x.split("=") for x in kv)
            lin, got, offset = int(kv["linear"], 16), int(kv["got"]), int(kv["data"])
            data = payload[offset:offset + got]
            if offset < 0 or len(data) != got:
                raise ValueError(f"{trace}: {name} read payload {offset}+{got} out of reads.bin")
            for k, byte in enumerate(data):
                out[lin + k] = byte
    return out


def code_bytes(module_image: bytes, bitmap: bytes) -> set[int]:
    """Module offsets covered by executed instructions (lengths from Capstone)."""
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    cover = set()
    for off, hit in enumerate(bitmap):
        if not hit or off >= len(module_image):
            continue
        insn = next(md.disasm(bytes(module_image[off:off + 16]), 0), None)
        cover.update(range(off, off + (insn.size if insn else 1)))
    return cover


def prove(snap: Path, plant: int | None = None, verbose: bool = False) -> tuple[bool, list[str]]:
    """(passed, report lines) for one snapshot directory."""
    trace = snap.parent
    ref = trace.parent / "c/UW"
    regs = dict(kv.split("=") for kv in (snap / "regs.txt").read_text().split())
    load = int(regs["load_seg"], 16)
    ram = bytearray((snap / "ram.bin").read_bytes())
    if plant is not None:
        ram[plant] ^= 0xFF
    with (snap / "residency.csv").open() as f:
        rows = list(csv.DictReader(f))
    want = Expected(ref, load, {r["module"] for r in rows})
    read = dos_reads(trace, int(regs["icount"]))
    writer = {}
    with (snap / "writes.csv").open() as f:
        for r in csv.DictReader(f):
            w = f"{r['writer_module']}+{int(r['writer_offset'], 16):05X}"
            for a in range(int(r["first_linear"], 16), int(r["last_linear"], 16) + 1):
                writer[a] = w
    cover = {}
    smc = Counter()
    failed = False
    compared = Counter()
    overlay_rows = overlay_same = 0
    out = [f"load segment {load:04X}",
           f"{'module':12} {'linear':>13} {'offset':>8} {'bytes':>7} {'same':>7} {'code-wr':>7} "
           f"{'data-wr':>7} {'outside':>7} {'unexpl':>6}"]
    for r in rows:
        mod = r["module"]
        lo, hi = int(r["first_para"], 16) * 16, (int(r["last_para"], 16) + 1) * 16
        moff = int(r["module_offset"], 16)
        if moff >= 0x80000000:
            moff -= 1 << 32
        if mod not in cover:
            bm = trace / f"executed-{mod}.bin"
            cover[mod] = code_bytes(want.image(mod), bm.read_bytes() if bm.exists() else b"")
        same = code_wr = data_wr = outside = 0
        bad = []
        read_loaded = mod in want.drivers or moff >= len(want.root)
        for k in range(hi - lo):
            off = moff + k
            expect = want.byte(mod, off)
            if expect is None:  # past the file's end: the read's last partial paragraph
                expect = -1
            if expect == ram[lo + k]:
                same += 1
            elif writer.get(lo + k) in M.COPY_SITES:
                bad.append(off)  # copied by VROOMM without its owner: stale residency
            elif lo + k not in writer:
                if read.get(lo + k) == ram[lo + k]:
                    data_wr += 1
                elif want.overlay_tail(mod, off) or (
                        read_loaded and k >= hi - lo - 16 and (
                            lo + k not in read or want.loader_input(mod, off))):
                    outside += 1
                else:
                    bad.append(off)
            elif off in cover[mod]:
                code_wr += 1
                smc[(mod, writer[lo + k])] += 1
            else:
                data_wr += 1
        compared[mod] += hi - lo
        if mod == M.ROOT and moff >= len(want.root):
            overlay_rows += 1
            overlay_same += same
        failed |= bool(bad)
        out.append(f"{mod:12} {lo:06X}-{hi:06X} {moff & 0xFFFFFFFF:8X} {hi - lo:7} {same:7} {code_wr:7} "
                   f"{data_wr:7} {outside:7} {len(bad):6}")
        if bad:
            shown = bad if verbose else bad[:8]
            out.append(f"  unexplained {mod}+" + f" {mod}+".join(f"{o:05X}" for o in shown))
    for (mod, w), n in sorted(smc.items()):
        out.append(f"self-modified {mod} executed bytes: {n:5} by {w}")
    if not compared[M.ROOT]:
        out.append(f"no residency row of {M.ROOT}")
        failed = True
    total = sum(compared.values())
    out.append(f"image proof: {'FAIL' if failed else 'PASS'}: {total} bytes in {len(rows)} rows "
               f"({', '.join(f'{m} {n}' for m, n in sorted(compared.items()))}); "
               f"{overlay_rows} overlay rows, {overlay_same} overlay bytes equal to the model")
    return not failed, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot", type=Path, help="ref/dosbox/runs/<run>/trace/snap-<name>")
    ap.add_argument("--plant", type=lambda s: int(s, 0), help="flip the RAM byte at this linear address")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    ok, lines = prove(args.snapshot, args.plant, args.verbose)
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
