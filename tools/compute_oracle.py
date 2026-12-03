#!/usr/bin/env python3
"""Original-x86 oracle for recorded compute-entry states (local files only).

Adapted from X-Wing's tools/compute_oracle.py at b7314849 (itself from Secret Weapons of
the Luftwaffe's; manifest/references.tsv; docs/native-compute.md is the contract) to UW's
machine: the EMS copy model, with no guards, and unchained VGA memory held apart from
guest RAM.

Entry directory: a DOSBox-X snapshot (tools/pc_run.py: ram.bin, regs.txt, and its
trace's events.csv.gz recorded with --services), or a synthetic test record (ram.bin,
regs.json, ems.json). All 16-bit registers, IP and FLAGS are required. The caller
supplies the original resume CS:IP and its translator-derived live flags. No native
implementation or expected result is stored in this module.

UW's adaptations, each failing closed:
- The EMS page frame E0000h-EFFFFh holds what the snapshot's mapping put there. The
  mapping comes from the trace's INT 67h service log up to the snapshot (synthetic:
  ems.json). A frame page that is unmapped, mapped after its handle's release, or one of
  two frame pages holding the same logical page is uncaptured: any access to it, original
  or native, fails. Plain bytes given to run() have no mapping: the whole frame is
  uncaptured. The runtime's copy model (src/runtime/ems.c) keeps the mapped pages' bytes
  in the frame at every DS or SS load, so the native side runs on the frame as captured.
- VGA memory A0000h-BFFFFh is uncaptured: the game runs unchained (mode X) and the
  runtime holds the planes apart (rt_vga_planes); a native declines a VGA window.
  UW (S13): run(vga=VGA(...)) models the planes for a row declaring ports (hle.csv,
  compute.port_write): OUT DX,AL to 3C5h at sequencer index 2 sets the map mask, and a
  plain MOVSB to A000h (no prefix, DF clear, the write logic a plain store: the
  caller's premise, the native's rt_vga_fast) stores its byte to the planes the mask
  selects, plane p of offset a at 4a + p as rt_vga_planes. Any other port, index,
  value or VGA access still fails closed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
import uc as U
import x86_diff as X
from translator.decode import decode
from translator.interp import State, step
from translator.ir import FLAG_BIT, FLAGS
from translator.lower import LOADSEG

FRAME = range(0xE0000, 0xF0000)     # the EMS page frame, four pages
EMS_PAGE = 0x4000
VRAM = range(0xa0000, 0xc0000)
VGA_HOLE = (VRAM.start, VRAM.stop, 'VGA memory (unchained planes, not guest RAM)')


class CapturedRAM(bytes):
    """Mapped test RAM with the recorded extent retained, not inferred from padding,
and the uncaptured ranges inside it: (lo, hi, reason)."""
    def __new__(cls, data, captured_bytes, holes=()):
        if not 0 < captured_bytes <= len(data):
            raise ValueError('invalid captured-memory extent')
        ram = super().__new__(cls, data)
        ram.captured_bytes = captured_bytes
        ram.holes = tuple(holes)
        return ram


def holes_of(ram):
    """Plain bytes carry no EMS mapping: the frame is uncaptured; VGA always is."""
    if isinstance(ram, CapturedRAM):
        return ram.holes
    return ((FRAME.start, FRAME.stop, 'EMS frame without its mapping'), VGA_HOLE)


def memory_known(addr, size, captured_bytes, holes=()):
    return 0 <= addr and 0 < size and addr + size <= captured_bytes and \
        not any(addr < hi and lo < addr + size for lo, hi, _ in holes)


def hole_reason(addr, size, holes):
    return next((why for lo, hi, why in holes if addr < hi and lo < addr + size), None)


def frame_holes(pages):
    """pages: four (handle, logical page) or None (unmapped) or a reason string."""
    keys = [p for p in pages if isinstance(p, tuple)]
    out = []
    for k, p in enumerate(pages):
        lo = FRAME.start + k * EMS_PAGE
        if p is None:
            out.append((lo, lo + EMS_PAGE, f'EMS frame page {k} unmapped'))
        elif isinstance(p, str):
            out.append((lo, lo + EMS_PAGE, f'EMS frame page {k} {p}'))
        elif keys.count(p) > 1:
            out.append((lo, lo + EMS_PAGE,
                        f'EMS frame page {k}: handle {p[0]:x} page {p[1]:x} mapped twice'))
    return out


def ems_mapping(trace, name):
    """The frame's pages at snapshot `name` from the trace's INT 67h log (events.csv.gz,
recorded with --services: every call's status is its svc_ret's AH). UW maps with
AH=44h and, in the 3D view, AX=4402h/4403h (the frame pages 2 and 3)."""
    events = trace / 'events.csv.gz'
    if not events.exists():
        raise ValueError(f'{trace}: no events.csv.gz for the EMS frame mapping')
    pages = [None] * 4
    saved = {}
    ints = svcs = 0
    pending = None
    reached = False
    # only INT 67h's lines and the snapshots: the log holds every software INT
    proc = subprocess.Popen(['/bin/sh', '-c', 'gzip -dc "$1" | grep -E "$2"', 'events', str(events),
                             r'^[0-9]+,((int|svc|svc_ret),[^,]*,[^,]*,67 |snapshot,)'],
                            stdout=subprocess.PIPE, text=True, errors='replace')
    rows = (line.rstrip('\n').split(',', 4) for line in proc.stdout)
    for _icount, kind, _mod, _off, detail in rows:
        if kind == 'snapshot':
            if detail == name:
                reached = True
                break
            continue
        if not detail.startswith('67 '):
            continue
        regs = dict(kv.split('=') for kv in detail.split()[1:])
        ax = int(regs['ax'], 16)
        if kind == 'int':
            ints += 1
        elif kind == 'svc':
            svcs += 1
            if pending is not None:
                raise ValueError('EMS service log: a call before the previous returned')
            pending = (ax, int(regs['bx'], 16), int(regs['dx'], 16))
        elif kind == 'svc_ret':
            if pending is None:
                raise ValueError('EMS service log: a return without its call')
            (cax, bx, dx), pending = pending, None
            if ax >> 8:
                continue        # failed: the mapping stays
            fn = cax >> 8
            if fn == 0x44:
                phys = cax & 0xff
                if phys > 3:
                    raise ValueError(f'EMS map of physical page {phys}')
                pages[phys] = None if bx == 0xffff else (dx, bx)
            elif fn == 0x45:
                pages = [f'mapped after handle {dx:x} was released'
                         if isinstance(p, tuple) and p[0] == dx else p for p in pages]
            elif fn == 0x47:        # the mapping saved under handle DX
                saved[dx] = list(pages)
            elif fn == 0x48:        # and restored (ems.c: a handle with none saved fails)
                if dx not in saved:
                    raise ValueError(f'EMS restore of handle {dx:x} with no saved mapping')
                pages = list(saved.pop(dx))
            elif fn == 0x50:        # the pairs at DS:SI are not in the log
                pages = ['mapped by AH=50h (its pairs are not logged)'] * 4
            elif fn not in (0x40, 0x41, 0x42, 0x43, 0x46, 0x4b, 0x4c, 0x53):   # 53h: a handle's name
                raise ValueError(f'EMS function {fn:02x}h is not modelled')
    proc.stdout.close()
    proc.wait()
    if not reached:
        raise ValueError(f'{trace}: snapshot {name} is not in events.csv.gz')
    if ints != svcs:
        raise ValueError(f'EMS calls without their service log ({ints} INT 67h, {svcs} logged): '
                         'record with --services')
    if pending is not None:
        raise ValueError('EMS service log: the snapshot is inside an INT 67h call')
    return pages


def load_entry(path):
    ram = (path / 'ram.bin').read_bytes()
    captured_bytes = len(ram)
    if (path / 'regs.json').exists():
        regs = json.loads((path / 'regs.json').read_text())
        if not (path / 'ems.json').exists():
            raise ValueError('synthetic entry requires its EMS frame mapping (ems.json)')
        pages = [tuple(p) if isinstance(p, list) else p
                 for p in json.loads((path / 'ems.json').read_text())]
        if len(pages) != 4 or any(not (p is None or isinstance(p, tuple) and len(p) == 2)
                                  for p in pages):
            raise ValueError('ems.json: four [handle, page] or null')
        holes = [VGA_HOLE] + frame_holes(pages)
    else:
        recorded = dict(kv.split('=') for kv in (path / 'regs.txt').read_text().split())
        regs = {r: int(recorded[r], 16) for r in X.REGS + X.SEGS + ('ip', 'flags')}
        if len(ram) != 0x100000:
            raise ValueError('DOSBox snapshot requires 1 MiB RAM')
        if int(recorded.get('load_seg', '0'), 16) != LOADSEG:
            raise ValueError(f"snapshot load segment {recorded.get('load_seg')} is not LOADSEG")
        ram = bytes(ram) + bytes(X.RAM - len(ram))
        holes = [VGA_HOLE] + frame_holes(ems_mapping(path.parent, path.name.removeprefix('snap-')))
    if len(ram) != X.RAM or set(regs) != set(X.REGS + X.SEGS + ('ip', 'flags')):
        raise ValueError('entry requires complete RAM and register state')
    if any(type(v) is not int or not 0 <= v <= 0xffff for v in regs.values()):
        raise ValueError('entry registers must be 16-bit integers')
    return CapturedRAM(ram, captured_bytes, holes), regs


def check_code_writes(written, fetched):
    """A static compute entry may not rewrite instructions it executes."""
    if written & fetched:
        raise ValueError('oracle self-modifying code entry')


class VGA:
    """UW (S13): the unchained planes run() models (the module doc): `planes` 256 KiB,
the sequencer index and map mask; `written` the plane offsets stored, `outs` the port
writes."""

    def __init__(self, planes, seq_index=2, map_mask=0x0f):
        self.planes = bytearray(planes)
        assert len(self.planes) == 4 * 0x10000
        self.seq_index, self.map_mask = seq_index, map_mask
        self.written: set[int] = set()
        self.outs: list[tuple[int, int]] = []

    def step(self, x, insn, regs, word):
        """Run `insn` if it is a modelled VGA effect: the new registers, else None."""
        names = [getattr(o, 'name', None) for o in insn.operands]
        if insn.op == 'out':
            port, al = regs['dx'], regs['ax'] & 0xff
            if names != ['dx', 'al'] or port != 0x3c5 or self.seq_index != 2 or al & 0xf0:
                raise ValueError(f'oracle VGA port write outside the model: {port:04x} {al:02x}')
            self.map_mask = al
            self.outs.append((port, al))
            return dict(regs, ip=(regs['ip'] + insn.size) & 0xffff)
        if insn.op == 'movs' and regs['es'] * 16 + regs['di'] in VRAM:
            if insn.width != 8 or getattr(insn, 'rep', None) or getattr(insn, 'seg', None) \
                    or word >> FLAG_BIT['DF'] & 1 or regs['es'] != 0xa000:
                raise ValueError('oracle VGA store outside the model')
            source = regs['ds'] * 16 + regs['si']
            if source + 1 > len(self.ram) or any(lo <= source < hi for lo, hi, _ in self.holes):
                raise ValueError('oracle VGA store from uncaptured memory')
            value = x.e.read(source, 1)[0]
            for p in range(4):
                if self.map_mask >> p & 1:
                    self.planes[4 * regs['di'] + p] = value
            self.written.add(regs['di'])
            return dict(regs, si=(regs['si'] + 1) & 0xffff, di=(regs['di'] + 1) & 0xffff,
                        ip=(regs['ip'] + insn.size) & 0xffff)
        return None


class DivideFault(ValueError):
    """The original raised INT 00h (U8): the native must decline before any
mutation in its segment. `state` is the original's at the faulting instruction."""

    def __init__(self, message, state):
        super().__init__(message)
        self.state = state


def run(ram, registers, resume, limit=100000, returns=(), skip=None, vga=None, operands=frozenset()):
    """Execute original bytes, stopping *before* `resume` (CS:IP: the row's return or
continuation endpoint).

`returns`: the row's other root returns or endpoints, CS:IP, stopped before like
`resume`; `at` names the one reached. A divide error raises DivideFault. `skip`:
CS:IP -> passes; an endpoint inside a loop is run through that many times before the
run stops there.

IR supplies only the undefined-flag mask. Unicorn supplies all expected values, flow
and writes. Faults, external effects and accesses to uncaptured memory fail closed.
`vga` (UW, S13): a VGA whose modelled effects run instead (VGA.step; neither touches a
flag); it holds the planes after. `operands` (UW, S13): linear addresses of patched
operands (annotations/self-modifying.csv kind operand, which the generated instruction
reads from guest RAM each time it runs): their writes are exempt from the entry
boundary, so a loop may patch the operands it runs (the fillers' scanlines); they stay in
the written set, which compare() checks.
    """
    x = X.Oracle(ram)
    captured_bytes = getattr(ram, 'captured_bytes', len(ram))
    holes = holes_of(ram)
    outside = []

    @U.MEM_CB
    def access(h, kind, addr, size, value, user):
        if not memory_known(addr, size, captured_bytes, holes):
            outside.append((addr, size, hole_reason(addr, size, holes)))
            x.e.stop()
        return True

    x.e.hook(U.HOOK_MEM_READ | U.HOOK_MEM_WRITE, access)
    regs = dict(registers)
    word = regs.pop('flags')
    flags = {f: (word >> FLAG_BIT[f]) & 1 for f in FLAGS}
    state = State(dict(regs, flagsx=word & 0xf000), dict(flags), bytearray(ram), regs['ip'])
    written, fetched, count = set(), set(), 0
    ends = {tuple(resume), *(tuple(r) for r in returns)}
    for cs, ip in ends:     # the original return or endpoint stays generated
        at = cs * 16 + ip
        if memory_known(at, 16, captured_bytes, holes):
            fetched.update(range(at, at + decode(bytes(ram[at:at + 16]), ip).size))
    passes = dict(skip or {})
    try:
        while True:
            here = (regs['cs'], regs['ip'])
            if here in ends:
                if not passes.get(here):
                    break
                passes[here] -= 1
            if count >= limit:
                raise ValueError('oracle instruction limit before resume')
            at = regs['cs'] * 16 + regs['ip']
            check_code_writes(written - operands, {at})
            insn = decode(x.e.read(at, 16), regs['ip'])
            if not memory_known(at, insn.size, captured_bytes, holes):
                raise ValueError('oracle instruction fetch outside captured memory')
            fetched.update(range(at, at + insn.size))
            check_code_writes(written - operands, fetched)
            if vga is not None:
                vga.ram, vga.holes = ram, holes
                moved = vga.step(x, insn, regs, word)
                if moved is not None:
                    regs = moved
                    state.regs.update(regs, flagsx=word & 0xf000)
                    state.ip = regs['ip']
                    count += 1
                    continue
            step(state)  # only state.undef is used as expected-result metadata
            case = (regs, flags, word & 0xf000, regs['ip'], [])
            err, regs, word, mem, ints, outs, writes = x.run(case, 1)
            if outside:
                raise ValueError(f'oracle access outside captured memory: {outside}')
            if ints[:1] == [0] and insn.op in ('div', 'idiv', 'aam') and not outs:
                raise DivideFault(f'oracle divide error at {at:05x}', dict(
                    registers=dict(case[0]), flags=word, undefined=sorted(state.undef),
                    ram=bytes(state.mem[:X.RAM]), writes=set(written)))
            if err or ints or outs or 'trap' in regs or insn.op == 'in':
                raise ValueError(f'oracle external effect/fault at {at:05x}: {err, ints, outs}')
            written.update(writes)
            check_code_writes(written - operands, fetched)
            flags = {f: (word >> FLAG_BIT[f]) & 1 for f in FLAGS}
            state.regs.update(regs, flagsx=word & 0xf000)
            state.ip, state.flags = regs['ip'], dict(flags)
            for addr, value in mem.items():
                state.mem[addr] = value
            count += 1
        if not count:
            raise ValueError('zero-instruction oracle is not coverage')
        return dict(registers=regs, flags=word, undefined=sorted(state.undef),
                    writes=written, ram=x.e.read(0, X.RAM), instructions=count,
                    at=(regs['cs'], regs['ip']))
    finally:
        U.uc.uc_close(x.e.h)


def code_addresses(p, seg0):
    """Linear addresses of every decoded guest instruction byte (compare's `code`).
`seg0`: module -> the segment its CS values are relative to (m68k_blocks.SEG0)."""
    return frozenset((seg0[m] + u.cs[o]) * 16 + u.ip_of(o) + k
                     for m, u in p.units.items() for o, i in u.insns.items() for k in range(i.size))


def compare(expected, actual, live, code=frozenset()):
    """No register/memory ignore list. Dead/undefined *status* flags only omitted.

RC5: all RAM at the resume (the EMS frame as mapped); written-address sets only for
code (`code`, linear addresses: SMC). Nothing observes the order or count of other
writes."""
    errors = []
    for r, v in expected['registers'].items():
        if actual['registers'].get(r) != v:
            errors.append(f'register {r}')
    checked = (set(live) | {'DF', 'IF', 'TF'}) - set(expected['undefined'])
    mask = 0x7000 | sum(1 << FLAG_BIT[f] for f in checked)
    if (expected['flags'] ^ actual['flags']) & mask:
        errors.append('live flags')
    if {a for a in expected['writes'] if a in code} != {a for a in actual['writes'] if a in code}:
        errors.append('code write addresses')
    if expected['ram'] != actual['ram']:
        errors.append('RAM')
    return errors


def watch_native(m):
    """Stop the native run at any access outside the captured memory."""
    import m68k_diff as D
    captured_bytes = getattr(m.bg, 'captured_bytes', len(m.bg))
    holes = holes_of(m.bg)

    @U.MEM_CB
    def access(h, kind, addr, size, value, user):
        if D.GUEST_LO <= addr and addr + size - 1 <= D.TOP:
            guest = D.TOP - addr - size + 1
            if not memory_known(guest, size, captured_bytes, holes):
                m.stop = 'compute_uncaptured_memory'
                m.e.stop()
        return True

    m.e.hook(U.HOOK_MEM_READ | U.HOOK_MEM_WRITE, access)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('entry', type=Path)
    ap.add_argument('--resume', required=True, help='hex CS:IP, before the original return or endpoint')
    args = ap.parse_args()
    ram, regs = load_entry(args.entry)
    result = run(ram, regs, tuple(int(n, 16) for n in args.resume.split(':')))
    print(json.dumps(dict(instructions=result['instructions'], writes=len(result['writes']),
                          registers=result['registers'], flags=result['flags'],
                          undefined=result['undefined'],
                          ram_sha256=hashlib.sha256(result['ram']).hexdigest()), sort_keys=True))


if __name__ == '__main__':
    main()
