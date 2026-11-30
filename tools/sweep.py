#!/usr/bin/env python3
# Copied from Wing Commander 2 tools/sweep.py at bd4f356 (manifest/references.tsv).
"""Recursive-descent sweep of the root, every VROOMM overlay and the drivers (S7a, gate 2).

Adapted from Secret Weapons of Luftwaffe's tools/sweep.py by way of X-Wing's (units per
overlay; docs/upstream.md), for Borland C++ and VROOMM (docs/vroomm.md, docs/drivers.md).

Units:
- the root's code segments (UW.EXE image 0..3AC47h; CS from the segment records);
- each of the 53 overlays (its code at its image offsets, relocated at load segment 0:
  segment words are link segments; IP 0 is its first byte);
- each loaded driver (uw_model.DRIVERS: SBFM.ADV, SBDIG.ADV), the whole file with IP = file offset.
A far target in a stub segment at an entry (20h + 5k) is the overlay's entry k; in a
root code segment, the root; anything else is listed in far-refs.csv, not followed.

Seeds, static: the MZ entry, every stub entry, the startup and exit tables (_INIT_,
_EXIT_), the drivers' function tables (uw_model.driver_table, docs/drivers.md), far code pointers built in registers or
stored in the root's data (a relocated segment word after an offset word: an overlay entry
or a root prologue), functions after a RETF, switch tables. Calls to annotations/noreturn.csv end a flow. Live,
from the trace corpus: the handlers of the interrupts taken (hardware, and INT 3Fh and the
other vectors set through AH=25h), and the traced targets of the indirect sites. The sweep
follows fall-through, near and far direct jumps and calls; stops at returns and indirect
jumps; never sweeps linearly. Switch forms (Borland): `cmp bx,N; ja/jbe; shl bx,1;
jmp cs:[bx+T]` (N+1 entries) and the value search `mov cx,N ... mov ax,cs:[bx+V];
cmp; je; inc bx; inc bx; loop; ...; jmp cs:[bx+V+2N]`; others come from
annotations/tables.csv (also `call/jmp cs:[di+T]` and `add di,T; call/jmp cs:[di]`, the
table at T). `call/jmp cs:[V]` or `ds:[V]` through a code-pointer variable takes its targets
from annotations/code-vars.csv; every decoded write to V must store one of them.

Agreement (gate 2): every executed instruction start is a start reached from the seeds
above (`executed_not_reached` 0) and no flow conflicts with another (`conflicts` 0);
stub entries and headers that executed are the two-form cells (class 6). Self-modified
regions (annotations/self-modifying.csv, kind `form`): a region whose longest form fills it
is placed whole at its first byte (the image holds one form), and an executed start there
must start an instruction of one of its forms; any other region is a cell walk (the
generated scaler, class 8), never decoded from the image, and its executed starts are its
cells (the translator's walk matches each at run time, translator/smc.py).

Outputs in tmp/sweep/: <module>.cls (byte per module offset: 0 unknown, 1 instruction
start, 2 instruction body, 3 executed start, 4 executed body, 5 switch table, 6 stub
cell, 7 two-form cell, 8 cell-walk region), coverage.csv, conflicts.csv, far-refs.csv, indirect.csv, code-pointers.csv. With
--annotations, annotations/indirect.csv and annotations/entries.csv are written too.
"""

from __future__ import annotations

import argparse
import csv
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass

import capstone
from capstone import x86

import uw_model as M

OUT = M.REPO / "tmp/sweep"
UNKNOWN, START, BODY, TABLE, STUB, HIDDEN, WALK = 0, 1, 2, 5, 6, 7, 8
# The hidden IRET (AIL's flag restore, in SBFM.ADV and the root's sound code): `pushf; cli;
# ...; or bh,0 (80 CF 00); push cs; call <the CF byte>`: the call reaches the IRET inside
# the OR, which pops the near return, CS and the flags PUSHF saved (MEASURED, executed
# starts at both bytes). The CF byte is a two-form cell (class 7), a start inside a body;
# so is a start in a TEST's immediate (Sweep.hidden_end).
HIDDEN_IRET = b"\x80\xcf\x00\x0e\xe8\xfa\xff"
ROOT_CODE_END = M.ROOT_CODE_END
DRIVERS = M.DRIVERS
# _INIT_ and _EXIT_: 6-byte records (call type, priority, offset, segment) the startup
# walks with DS:SI to DS:DI, `mov ax,5AB6h; mov ds,ax; mov si,8; mov di,20h` and
# `mov ax,5AB8h; ...; mov si,0; mov di,6` (UW.EXE+5DD and +613 at the MZ entry segment,
# MEASURED): image [start, end) ranges.
STARTUP = ((0x5AB68, 0x5AB80), (0x5AB80, 0x5AB86))
PROLOGUES = (b"\x55\x8b\xec", b"\xc8")


@dataclass
class Unit:
    name: str
    file: str
    lo: int
    hi: int
    kind: str                   # root, overlay, driver, thunk
    base: int | None = None     # module offset of IP 0 (default lo)

    def has(self, off: int) -> bool:
        return self.lo <= off < self.hi


records = M.records
# Code in the root's data: the INT 0 thunk (uw_model.THUNKS), a `jmp far cs:[4D5h]` whose
# offset word the game stores with `mov [4D5h],imm` (annotations/code-vars.csv), segment
# 06E7h fixed.
THUNKS = M.THUNKS


class Program:
    def __init__(self) -> None:
        image = M.image_file()
        self.ovls = M.overlays()
        self.data = {M.ROOT: M.program_image(ovls=self.ovls)}
        self.stubs = {o.stub: o for o in self.ovls}
        self.recs = records(image)
        self.code_segs = M.root_code_segs(image)
        _, rels, _ = M.mz(M.REF / M.ROOT)
        self.fixups = {M.ROOT: {s * 16 + o for o, s in rels} | {o.code + f for o in self.ovls for f in o.relocs}}
        self.units = {M.ROOT: Unit(M.ROOT, M.ROOT, 0, ROOT_CODE_END, "root")}
        for o in self.ovls:
            n = f"O{o.stub // 16:04X}"
            self.units[n] = Unit(n, M.ROOT, o.code, o.code + o.size, "overlay")
        for f in DRIVERS:
            raw = M.module_file(M.REF, f).read_bytes()
            self.data[f] = raw
            self.fixups[f] = set()
            self.units[f] = Unit(f, f, 0, len(raw), "driver")
        for seg, ip, n in THUNKS:
            name = f"T{seg:04X}"
            self.units[name] = Unit(name, M.ROOT, seg * 16 + ip, seg * 16 + ip + n, "thunk", seg * 16)
        self.by_code = {o.code: f"O{o.stub // 16:04X}" for o in self.ovls}

    def unit_at(self, file: str, off: int) -> Unit | None:
        if file == M.ROOT and off < ROOT_CODE_END:
            return self.units[M.ROOT]
        for u in self.units.values():
            if u.file == file and u.kind != "root" and u.has(off):
                return u
        return None

    def cs_of(self, u: Unit, off: int) -> int:
        """The CS a unit's code runs with, as a link segment (overlays and drivers: 0 = IP
        from the unit's first byte)."""
        if u.kind != "root":
            return 0
        return max(s for s in self.code_segs if s * 16 <= off)

    def ip(self, u: Unit, off: int, cs: int) -> int:
        return off - (u.lo if u.base is None else u.base) if u.kind != "root" else off - cs * 16

    def near(self, u: Unit, cs: int, ip: int) -> int:
        return (u.lo if u.base is None else u.base) + ip if u.kind != "root" else cs * 16 + ip

    def far(self, seg: int, off: int) -> tuple[Unit | None, int, int, str]:
        """(unit, module offset, CS, why) of a far target given as link segment:offset."""
        o = self.stubs.get(seg * 16)
        if o is not None:
            k, r = divmod(off - 0x20, 5)
            if r == 0 and 0 <= k < len(o.entries):
                u = self.units[f"O{seg:04X}"]
                return u, o.code + o.entries[k], 0, f"stub {seg:04X} entry {k}"
            return None, 0, 0, f"stub {seg:04X}+{off:X} not an entry"
        lin = seg * 16 + off
        if seg in self.code_segs and lin < ROOT_CODE_END:
            return self.units[M.ROOT], lin, seg, "root"
        return None, 0, 0, "not code"


def noreturn() -> set[tuple[str, int]]:
    with (M.REPO / "annotations/noreturn.csv").open() as f:
        return {(r["module"], int(r["offset"], 16)) for r in csv.DictReader(f)}


def code_vars() -> dict[tuple[str, int], tuple[list, set[int], dict]]:
    """annotations/code-vars.csv: a near code-pointer word cs:[V] or ds:[V] with every value
    its writers store (targets, IPs), the writers that store a register (sites), and per
    jump site the targets it takes: a row's `sites` (the jumps it alone serves, each reached
    only from its own writer), or every jump when empty. A variable may have several rows."""
    out: dict[tuple[str, int], tuple[list, set[int], dict]] = {}
    with (M.REPO / "annotations/code-vars.csv").open() as f:
        for r in csv.DictReader(f):
            ts = [target(t) for t in r["targets"].split()]
            allv, writers, by_site = out.setdefault((r["module"], int(r["variable"], 16)), ([], set(), {}))
            allv += ts
            writers |= {int(w, 16) for w in r["writers"].split()}
            for site in [int(x, 16) for x in r["sites"].split()] or [None]:
                by_site.setdefault(site, []).extend(ts)
    return out


def target(t: str) -> tuple[int | None, int]:
    """A code variable's value: `IP` (near) or `SSSS:IP` (far, link segment)."""
    seg, _, ip = t.rpartition(":")
    return (int(seg, 16) if seg else None, int(ip, 16))


def smc_forms() -> dict[tuple[str, int, int], list[str]]:
    """annotations/self-modifying.csv kind `form`: the forms of each region (hex; `ww` an
    operand word, `bb` an operand byte)."""
    out: dict[tuple[str, int, int], list[str]] = defaultdict(list)
    with (M.REPO / "annotations/self-modifying.csv").open() as f:
        for r in csv.DictReader(f):
            if r["kind"] == "form":
                out[(r["module"], int(r["first"], 16), int(r["last"], 16))].append(r["form"])
    return out


def form_bytes(form: str, image: bytes) -> bytes:
    """A form's bytes: hex (`ww` an operand word, `bb` an operand byte, as zeros), or
    `@OFFSET+LEN`, LEN bytes of the image at OFFSET (a code template in the original, which
    the repository never holds)."""
    if form.startswith("@"):
        off, n = (int(x, 16) for x in form[1:].split("+"))
        return image[off:off + n]
    return bytes.fromhex(form.replace("ww", "0000").replace("bb", "00"))


def form_len(form: str) -> int:
    return len(form.replace("ww", "0000")) // 2 if not form.startswith("@") else int(form.split("+")[1], 16)


def tables() -> dict[tuple[str, int], int]:
    with (M.REPO / "annotations/tables.csv").open() as f:
        return {(r["module"], int(r["site"], 16)): int(r["entries"]) for r in csv.DictReader(f)}


class Sweep:
    def __init__(self, prog: Program):
        self.p = prog
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
        self.md.detail = True
        self.cls = {f: bytearray(len(d)) for f, d in prog.data.items()}
        self.insn: dict[str, dict[int, object]] = {f: {} for f in prog.data}
        self.cs_at: dict[str, dict[int, int]] = {f: {} for f in prog.data}
        self.why_at: dict[str, dict[int, str]] = {f: {} for f in prog.data}  # the flow's seed
        self.work: list[tuple[Unit, int, int, str]] = []
        self.conflicts: list[tuple[str, int, str]] = []
        self.far_refs: set[tuple[str, int, int, int, str]] = set()
        self.indirect: dict[tuple[str, int], str] = {}
        self.tables: dict[tuple[str, int], list[int]] = {}
        self.pending: list[tuple[Unit, int, int, object]] = []
        self.curated = tables()
        self.code_vars = code_vars()
        self.noreturn = noreturn()
        self.code_ptrs: set[tuple[str, int, str, int]] = set()
        self.searches: dict[tuple[str, int], tuple[int, int, int]] = {}
        self.data_ptrs: set[tuple[int, str, int]] = set()
        self.retf_funcs: set[tuple[str, int]] = set()
        self.entries: dict[tuple[str, int], str] = {}  # annotations/entries.csv rows
        self.hidden: dict[tuple[str, int], int] = {}   # two-form cells: (file, start) -> host
        self.walk_entries: set[tuple[str, int]] = set()  # flows into a cell-walk region
        self.placed: dict[str, set[int]] = defaultdict(set)  # instruction starts of placed forms
        for (f, lo, hi), forms in smc_forms().items():
            if f not in self.cls:
                continue
            if max(form_len(x) for x in forms) == hi - lo + 1:
                u = prog.unit_at(f, lo)
                for x in forms:
                    code = form_bytes(x, prog.data[f])
                    a = lo
                    for i in self.md.disasm(code, prog.ip(u, lo, prog.cs_of(u, lo))):
                        self.placed[f].add(a)
                        a += i.size
            else:
                for b in range(lo, hi + 1):
                    self.cls[f][b] = WALK

    def entry(self, u: Unit, off: int, why: str, cs: int | None = None) -> None:
        """A seed the translator's descent (translator/cfg.py) does not find by itself."""
        self.entries.setdefault((u.file, off), why)
        self.seed(u, off, why, cs)

    def seed(self, u: Unit, off: int, why: str, cs: int | None = None) -> None:
        self.work.append((u, off, self.p.cs_of(u, off) if cs is None else cs, why))

    def decode(self, u: Unit, off: int, cs: int):
        ip = self.p.ip(u, off, cs)
        data = self.p.data[u.file]
        return next(self.md.disasm(data[off:off + 16], ip), None) if 0 <= ip < 0x10000 else None

    def run(self) -> None:
        while self.work or self.pending or self.code_pointers() or self.after_retf():
            while self.work:
                self.flow(*self.work.pop())
            pending, self.pending = self.pending, []
            for u, off, cs, i in pending:
                if (u.file, off) not in self.tables:
                    self.switch(u, off, cs, i)

    def flow(self, u: Unit, off: int, cs: int, why: str) -> None:
        f = u.file
        cls = self.cls[f]
        if not u.has(off):
            self.conflicts.append((f, off, f"flow outside {u.name} ({why})"))
            return
        while u.has(off):
            if cls[off] == START:
                return
            if cls[off] == BODY:
                host = self.host_of(f, off)
                end = self.hidden_end(u, host, off, cs) if host is not None else None
                if end is None:
                    self.conflicts.append((f, off, f"start inside an instruction ({why})"))
                    return
                cls[off] = HIDDEN
                self.hidden[(f, off)] = host
                if end < 0:
                    return
                off = end
                continue
            if cls[off] == HIDDEN:
                return
            if cls[off] == WALK:
                self.walk_entries.add((f, off))
                return
            i = self.decode(u, off, cs)
            if i is None:
                self.conflicts.append((f, off, f"undecodable ({why})"))
                return
            span = range(off, off + i.size)
            for k in span[1:]:
                if cls[k] == START and self.hidden_end(u, off, k, cs, i) is not None:
                    # the inner start was reached first: it becomes the hidden cell
                    self.drop_start(f, k)
                    cls[k] = HIDDEN
                    self.hidden[(f, k)] = off
            if off + i.size > u.hi or any(cls[k] not in (UNKNOWN, HIDDEN) for k in span) or cls[off]:
                self.conflicts.append((f, off, f"overlaps ({why})"))
                return
            cls[off] = START
            for k in span[1:]:
                if cls[k] != HIDDEN:
                    cls[k] = BODY
            self.insn[f][off] = i
            self.cs_at[f][off] = cs
            self.why_at[f].setdefault(off, why)
            g = set(i.groups)
            ops = i.operands
            if capstone.CS_GRP_RET in g or capstone.CS_GRP_IRET in g or i.mnemonic == "hlt":
                return
            if i.mnemonic in ("ljmp", "lcall") and len(ops) == 2 and ops[0].type == x86.X86_OP_IMM:
                self.far_target(u, off, ops[0].imm & 0xFFFF, ops[1].imm & 0xFFFF)
                if i.mnemonic == "ljmp":
                    return
            elif capstone.CS_GRP_JUMP in g or capstone.CS_GRP_CALL in g or \
                    i.mnemonic in ("loop", "loope", "loopne", "jcxz"):
                if ops and ops[0].type == x86.X86_OP_IMM:
                    t = self.p.near(u, cs, ops[0].imm & 0xFFFF)
                    self.seed(u, t, f"{u.name}+{off:X}", cs)
                    if i.mnemonic == "call" and (f, t) in self.noreturn:
                        return
                else:
                    self.indirect[(f, off)] = f"{i.mnemonic} {i.op_str}"
                    self.pending.append((u, off, cs, i))
                if i.mnemonic == "loop":
                    self.search_loop(u, off, cs, i)
                if i.mnemonic in ("jmp", "ljmp"):  # an indirect far jump ends the flow too
                    return
            elif i.mnemonic == "int" and ops and ops[0].imm == 0x3F:
                self.conflicts.append((f, off, f"INT 3Fh in code ({why})"))
            off += i.size
        self.conflicts.append((f, off, f"flow past the end of {u.name} ({why})"))

    def host_of(self, f: str, off: int) -> int | None:
        """The decoded instruction whose body holds `off`."""
        for h in range(off - 1, max(off - 7, -1), -1):
            i = self.insn[f].get(h)
            if i is not None:
                return h if h + i.size > off else None
        return None

    def hidden_end(self, u: Unit, host: int, inner: int, cs: int, i=None) -> int | None:
        """A two-form cell: a start inside the instruction at `host`. The hidden IRET
        (HIDDEN_IRET) ends its flow (-1); a start in the immediate of `test al/ax,imm`
        (A8h, A9h: the skip `jcc +n; ...; test ax,imm`, MEASURED at UW.EXE+CD54) whose
        instruction ends where the TEST ends goes on after it. Anything else is None."""
        data = self.p.data[u.file]
        i = i or self.insn[u.file].get(host)
        if i is None:
            return None
        if data.startswith(HIDDEN_IRET, host) and inner == host + 1:
            return -1
        if data[host] in (0xA8, 0xA9) and host + 1 <= inner < host + i.size:
            j = self.decode(u, inner, cs)
            if j is not None and inner + j.size == host + i.size and \
                    j.mnemonic not in ("jmp", "ret", "retf", "iret", "call", "lcall", "ljmp"):
                return host + i.size
        return None

    def drop_start(self, f: str, k: int) -> None:
        i = self.insn[f].pop(k)
        for b in range(k + 1, k + i.size):
            if self.cls[f][b] == BODY:
                self.cls[f][b] = UNKNOWN

    def far_target(self, u: Unit, at: int, seg: int, off: int) -> None:
        if u.kind == "driver":
            self.far_refs.add((u.file, at, seg, off, "driver: no relocation"))
            return
        t, to, cs, why = self.p.far(seg, off)
        self.far_refs.add((u.file, at, seg, off, f"{t.name}+{to:X}" if t else why))
        if t:
            self.seed(t, to, f"far from {u.name}+{at:X}", cs)

    def before(self, f: str, off: int, n: int = 12) -> list:
        out, k = [], off
        ins = self.insn[f]
        while len(out) < n:
            prev = next((ins[j] for j in range(k - 1, max(k - 8, 0), -1)
                         if j in ins and j + ins[j].size == k), None)
            if prev is None:
                break
            k -= prev.size
            out.append((k, prev))
        return out

    def switch(self, u: Unit, off: int, cs: int, i) -> None:
        ops = i.operands
        if i.mnemonic not in ("jmp", "call", "ljmp", "lcall") or not ops or ops[0].type != x86.X86_OP_MEM:
            return
        mem = ops[0].mem
        reg = i.reg_name(mem.base)
        f = u.file
        disp = mem.disp & 0xFFFF
        if (i.reg_name(mem.segment) if mem.segment else "ds") in ("cs", "ds") and not mem.base \
                and not mem.index and (f, disp) in self.code_vars:
            # `call/jmp cs:[V]` or `ds:[V]` through a curated code-pointer variable
            # (check_code_vars); a far one lists segment:offset targets
            by_site = self.code_vars[(f, disp)][2]
            listed = by_site.get(off, by_site.get(None))
            if listed is None:
                self.conflicts.append((f, off, f"code variable {disp:X}: jump site not listed"))
                return
            targets = []
            for seg, ip in listed:
                if seg is None:
                    t, tu, tcs = self.p.near(u, cs, ip), u, cs
                else:
                    tu, t, tcs, _ = self.p.far(seg, ip)
                    if tu is None:
                        self.conflicts.append((f, off, f"code variable {disp:X}: {seg:04X}:{ip:04X} not code"))
                        continue
                targets.append(t)
                self.seed(tu, t, f"code variable {u.name}:{disp:X} at {off:X}", tcs)
            self.tables[(f, off)] = targets
            return
        if i.mnemonic in ("ljmp", "lcall"):
            return
        if i.reg_name(mem.segment) != "cs" or reg not in ("bx", "di") or mem.index:
            return
        prev = self.before(f, off)
        n = self.curated.get((f, off))
        if i.mnemonic == "call" or reg == "di":
            # curated only: `call/jmp cs:[di+T]`, or `add di,T; call/jmp cs:[di]`
            # (SUPERTM.DRV's sprite and line routines), the table at T
            add = prev[0][1] if prev else None
            if n is None:
                return
            if reg == "di" and disp == 0 and add is not None and add.mnemonic == "add" and \
                    add.op_str.startswith("di, ") and add.operands[1].type == x86.X86_OP_IMM:
                disp = add.operands[1].imm & 0xFFFF
            elif reg != "di" or disp == 0:
                self.conflicts.append((f, off, "curated table form"))
                return
        if n is None and prev and prev[0][1].mnemonic == "shl" and prev[0][1].op_str == "bx, 1":
            cmp = next((p for _, p in prev[1:6] if p.mnemonic == "cmp" and p.op_str.startswith("bx, ")
                        and p.operands[1].type == x86.X86_OP_IMM), None)
            if cmp is not None:
                n = (cmp.operands[1].imm & 0xFFFF) + 1
        base = 0
        if n is None and (f, off) in self.searches:
            # value search: N word values at cs:[T+V] read in a loop (bx = T, cx = N before
            # it), the N targets at cs:[bx+V+2N] (the jump runs with bx at the match); a
            # long switch also compares the N high words at cs:[bx+V+2N], targets at +4N
            t, v, n = self.searches[(f, off)]
            if disp not in (v + 2 * n, v + 4 * n):
                self.conflicts.append((f, off, "value-search table bounds"))
                return
            for k in range(t + v, t + disp):
                self.mark_table(u, f, self.p.near(u, cs, k), off)
            base = t
        if n is None:
            return
        table = self.p.near(u, cs, (base + disp) & 0xFFFF)
        if not 0 < n <= 512 or not u.has(table) or not u.has(table + 2 * n - 1):
            self.conflicts.append((f, off, "switch table out of range"))
            return
        data = self.p.data[f]
        targets = []
        for k in range(n):
            ip, = struct.unpack_from("<H", data, table + 2 * k)
            targets.append(self.p.near(u, cs, ip))
            self.mark_table(u, f, table + 2 * k, off)
            self.mark_table(u, f, table + 2 * k + 1, off)
        self.tables[(f, off)] = targets
        for t in targets:
            self.seed(u, t, f"switch {u.name}+{off:X}", cs)

    def check_code_vars(self) -> None:
        """Every decoded write to a curated code-pointer variable (V or V+1 by any segment
        with no base or index, so a DS equal to CS is covered) is `mov [V], imm` with imm a
        listed target, or a listed register writer; any other is a conflict."""
        for (f, v), (ips, writers, _) in self.code_vars.items():
            for at, i in self.insn.get(f, {}).items():
                ops = i.operands
                if not ops or ops[0].type != x86.X86_OP_MEM or ops[0].mem.base or ops[0].mem.index \
                        or ops[0].mem.disp & 0xFFFF not in (v, v + 1) \
                        or i.mnemonic in ("call", "jmp", "lcall", "ljmp", "cmp", "test", "push"):
                    continue
                src = ops[1] if len(ops) > 1 else None
                ok = i.mnemonic == "mov" and ops[0].mem.disp & 0xFFFF == v and ops[0].size == 2 and (
                    (src.type == x86.X86_OP_IMM and src.imm & 0xFFFF in {ip for _, ip in ips}) or
                    (src.type == x86.X86_OP_REG and at in writers))
                if not ok:
                    self.conflicts.append((f, at, f"code variable {v:X}: unlisted write"))
            seen = {at for at in writers if at in self.insn.get(f, {})}
            for at in sorted(writers - seen):
                self.conflicts.append((f, at, f"code variable {v:X}: listed writer not decoded"))

    def search_loop(self, u: Unit, off: int, cs: int, i) -> None:
        """Borland's value search: `mov cx,N; mov bx,T; L: mov ax,cs:[bx+V]; cmp ax,x;
        je F; inc bx; inc bx; loop L; jmp default; F: jmp cs:[bx+V+2N]`, or with the
        compare in place, `L: cmp cs:[bx+V],x` (UW.EXE+2EDD1, the key switch): remember
        (T, V, N) for the jump at F."""
        f = u.file
        body = self.before(f, off, 6)
        if len(body) < 5 or [p.mnemonic for _, p in body[:2]] != ["inc", "inc"]:
            return
        top = self.p.near(u, cs, i.operands[0].imm & 0xFFFF)
        load = self.insn[f].get(top)
        je = next((p for a, p in body if p.mnemonic == "je" and a > top), None)
        if load is None or je is None or load.mnemonic not in ("mov", "cmp") or len(load.operands) != 2:
            return
        mem = load.operands[1 if load.mnemonic == "mov" else 0]
        if mem.type != x86.X86_OP_MEM or load.reg_name(mem.mem.segment) != "cs" or \
                load.reg_name(mem.mem.base) != "bx":
            return
        setup = self.before(f, top, 4)
        cnt = next((p for _, p in setup if p.mnemonic == "mov" and p.op_str.startswith("cx, ")
                    and p.operands[1].type == x86.X86_OP_IMM), None)
        tbl = next((p for _, p in setup if p.mnemonic == "mov" and p.op_str.startswith("bx, ")
                    and p.operands[1].type == x86.X86_OP_IMM), None)
        if cnt is None or tbl is None:
            return
        found = self.p.near(u, cs, je.operands[0].imm & 0xFFFF)
        self.searches[(f, found)] = (tbl.operands[1].imm & 0xFFFF, mem.mem.disp & 0xFFFF,
                                     cnt.operands[1].imm & 0xFFFF)

    def mark_table(self, u: Unit, f: str, b: int, site: int) -> None:
        if self.cls[f][b] in (START, BODY):
            self.conflicts.append((f, b, f"switch table over code ({f}+{site:X})"))
        self.cls[f][b] = TABLE

    def code_pointers(self) -> bool:
        """`mov r,off; mov r,seg` (the segment relocated) to a far function prologue."""
        new = False
        for f, ins in self.insn.items():
            fix = self.p.fixups[f]
            for at, i in list(ins.items()):
                if i.mnemonic != "mov" or i.size != 3 or (at + 1) not in fix:
                    continue
                prev = next((ins[j] for j in (at - 3,) if j in ins), None)
                if not (prev and prev.mnemonic == "mov" and prev.size == 3 and
                        prev.operands[0].type == x86.X86_OP_REG and prev.operands[1].type == x86.X86_OP_IMM):
                    continue
                seg, off = i.operands[1].imm & 0xFFFF, prev.operands[1].imm & 0xFFFF
                t, to, cs, _ = self.p.far(seg, off)
                if t is None or (f, at - 3, t.file, to) in self.code_ptrs:
                    continue
                if t.kind == "root" and not any(self.p.data[t.file].startswith(p, to) for p in PROLOGUES):
                    continue
                self.code_ptrs.add((f, at - 3, t.file, to))
                self.entry(t, to, f"far pointer {f}+{at - 3:X}", cs)
                new = True
        return new

    def after_retf(self) -> bool:
        """A far function right after a decoded RETF (prologue), unreached otherwise."""
        new = False
        for f, ins in self.insn.items():
            cls, data = self.cls[f], self.p.data[f]
            for at, i in list(ins.items()):
                nxt = at + i.size
                if i.mnemonic != "retf" or nxt >= len(cls) or cls[nxt]:
                    continue
                u = self.p.unit_at(f, nxt)
                if u is None or not any(data.startswith(p, nxt) for p in PROLOGUES):
                    continue
                if (f, nxt) not in self.retf_funcs:
                    self.retf_funcs.add((f, nxt))
                    self.entry(u, nxt, f"after retf {f}+{at:X}")
                    new = True
        return new


def static_seeds(sw: Sweep, prog: Program) -> None:
    root = prog.units[M.ROOT]
    cs, ip = M.mz(M.REF / M.ROOT)[2]
    sw.seed(root, cs * 16 + ip, "MZ entry", cs)
    for o in prog.ovls:
        u = prog.units[f"O{o.stub // 16:04X}"]
        for k, e in enumerate(o.entries):
            sw.seed(u, o.code + e, f"stub {o.stub // 16:04X} entry {k}", 0)
    data = prog.data[M.ROOT]
    for a in (a for lo, hi in STARTUP for a in range(lo, hi, 6)):
        kind, _, off, seg = struct.unpack_from("<BBHH", data, a)
        if kind == 1:
            t, to, tcs, _ = prog.far(seg, off)
        else:   # near: `call es:[bx+2]` in the startup's own segment, the MZ entry CS
            t, to, tcs = root, cs * 16 + off, cs
        if t:
            sw.entry(t, to, f"startup table {a:X}", tcs)
    # far pointers in the root's data: a relocated segment word after an offset word
    _, rels, _ = M.mz(M.REF / M.ROOT)
    for o, sg in rels:
        a = sg * 16 + o
        if a < ROOT_CODE_END or a < 2:
            continue
        seg, = struct.unpack_from("<H", data, a)
        off, = struct.unpack_from("<H", data, a - 2)
        t, to, tcs, _ = prog.far(seg, off)
        if t is None or (t.kind == "root" and not any(data.startswith(p, to) for p in PROLOGUES)):
            continue
        sw.data_ptrs.add((a - 2, t.file, to))
        sw.entry(t, to, f"far pointer in data {a - 2:X}", tcs)
    for f in DRIVERS:
        u = prog.units[f]
        for fn, w in M.driver_table(prog.data[f]):
            if u.has(w):
                sw.entry(u, w, f"{f} function {fn:X}h", 0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=M.CORPUS, help="tmp/pc-runs globs for the trace corpus (uw_model.CORPUS)")
    ap.add_argument("--annotations", action="store_true", help="write annotations/indirect.csv")
    ap.add_argument("--check-annotations", action="store_true",
                    help="exit 1 if annotations/entries.csv or indirect.csv differ from this sweep's")
    ap.add_argument("--plant", choices=PLANTS, help="break one rule (outputs in tmp/sweep-plant); "
                    "exit 0 only if the gate then fails")
    args = ap.parse_args()
    global OUT
    if args.plant:
        OUT = M.REPO / "tmp/sweep-plant"
        args.annotations = False
        plant(args.plant)
    prog = Program()
    traces = M.runs(args.runs)
    exe = M.executed(traces)
    irq = M.csv_rows(traces, "interrupts.csv")
    hw = {(r["target_module"], int(r["target_offset"], 16)) for r in irq
          if r["type"] == "0" and r["target_module"] != "-"}
    handlers = {(r["target_module"], int(r["target_offset"], 16)) for r in irq if r["target_module"] != "-"}
    edge_set = M.edges(traces) if args.plant != "traced" else set()

    sw = Sweep(prog)
    static_seeds(sw, prog)
    sw.run()
    static_starts = {f: {o for o, c in enumerate(cls) if c == START} for f, cls in sw.cls.items()}
    for tm, to in sorted(handlers):
        u = prog.unit_at(tm, to)
        if u:
            sw.entry(u, to, "interrupt handler")
    # A traced divide fault (vector 0, type 2: DOSBox-X's CPU_INT_EXCEPTION) resumes at its
    # IP + 2: UW's INT 0 recovery 06E7:5BD1 (UW.EXE+CA41, code-vars.csv) adds 2 to the
    # frame's IP and IRETs there, a dispatch entry (MEASURED: host-m05-level1)
    for r in irq:
        if int(r["vector"], 16) == 0 and r["type"] == "2" and r["source_module"] != "-":
            sm, so = r["source_module"], int(r["source_offset"], 16)
            u = prog.unit_at(sm, so + 2)
            if u:
                sw.entry(u, so + 2, f"after the divide fault at {sm}+{so:X}: the INT 0 recovery "
                                    f"(UW.EXE+CA41) resumes at its IP + 2")
    sw.run()
    targets: dict[tuple[str, int], set[tuple[str, int]]] = defaultdict(set)
    while True:
        new = False
        for fm, fo, tm, to in edge_set:
            if (fm, fo) in sw.indirect and (tm, to) not in targets[(fm, fo)]:
                targets[(fm, fo)].add((tm, to))
                u = prog.unit_at(tm, to)
                if u:
                    sw.seed(u, to, f"indirect {fm}+{fo:X}")
                    new = True
        sw.run()
        if not new:
            break

    sw.check_code_vars()

    # stub cells: executed stub bytes are the two-form entries and the return-trap header
    stub_cells = 0
    for o in prog.ovls:
        cells = [(o.stub, o.stub + 2)] + [(o.stub + 0x20 + 5 * k, o.stub + 0x25 + 5 * k)
                                          for k in range(len(o.entries))]
        for lo, hi in cells:
            for b in range(lo, hi):
                sw.cls[M.ROOT][b] = STUB
            stub_cells += 1

    OUT.mkdir(parents=True, exist_ok=True)
    not_reached: dict[str, list[int]] = {}
    with (OUT / "coverage.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "unit_bytes", "static_code", "code", "executed_code", "unexecuted_code",
                    "switch_tables", "stub_cells", "executed_starts", "executed_not_reached",
                    "executed_not_static", "indirect_sites", "indirect_traced", "two_form_cells",
                    "self_modified_starts"])
        for f, cls in sw.cls.items():
            units = [u for u in prog.units.values() if u.file == f]
            body = sum(u.hi - u.lo for u in units)
            starts = exe.get(f, set())
            placed = sw.placed.get(f, set())
            smc = sum(1 for s in starts if s < len(cls) and (cls[s] == WALK or (s in placed and cls[s] != START)))
            miss = sorted(s for s in starts if s >= len(cls) or (cls[s] not in (START, STUB, HIDDEN, WALK)
                                                                 and s not in placed))
            not_reached[f] = miss
            not_static = sum(1 for s in starts if s not in static_starts[f] and
                             (s >= len(cls) or cls[s] not in (STUB, HIDDEN, WALK)) and s not in placed)
            ex = bytearray(len(cls))
            for s in starts:
                if s < len(cls) and cls[s] == START:
                    for k in range(s, s + sw.insn[f][s].size):
                        ex[k] = 1
            code = sum(1 for c in cls if c in (START, BODY))
            stat = sum(1 for s in static_starts[f] for _ in [0])
            out = bytearray(c + (2 if ex[k] and c in (START, BODY) else 0) for k, c in enumerate(cls))
            (OUT / f"{f}.cls").write_bytes(bytes(out))
            sites = [s for s in sw.indirect if s[0] == f]
            w.writerow([f, body, stat, code, sum(ex), code - sum(ex), sum(1 for c in cls if c == TABLE),
                        sum(1 for c in cls if c == STUB), len(starts), len(miss), not_static,
                        len(sites), sum(1 for s in sites if targets.get(s)),
                        sum(1 for k in sw.hidden if k[0] == f), smc])
    with (OUT / "not-reached.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "offset"])
        for f, miss in not_reached.items():
            for s in miss:
                w.writerow([f, f"0x{s:05x}"])
    with (OUT / "conflicts.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "offset", "reason"])
        for mod, off, why in sorted(set(sw.conflicts)):
            w.writerow([mod, f"0x{off:05x}", why])
    with (OUT / "far-refs.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "offset", "segment", "target", "resolved"])
        for mod, at, seg, off, why in sorted(sw.far_refs):
            w.writerow([mod, f"0x{at:05x}", f"0x{seg:04x}", f"0x{off:04x}", why])
    rows = []
    for (mod, off), text in sorted(sw.indirect.items()):
        ts = sorted(targets.get((mod, off), ()))
        table = sw.tables.get((mod, off), [])
        rows.append([mod, f"0x{off:05x}", text, int(off in exe.get(mod, ())),
                     " ".join(f"{mod}+0x{t:05x}" for t in sorted(set(table))),
                     " ".join(f"{tm}+0x{to:05x}" + (" (isr)" if (tm, to) in hw else "")
                              for tm, to in ts)])
    paths = [OUT / "entries.csv"] + ([M.REPO / "annotations/entries.csv"] if args.annotations else [])
    for path in paths:
        with path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["module", "offset", "reason"])
            for (mod, off), why in sorted(sw.entries.items()):
                w.writerow([mod, f"0x{off:05x}", why])
    paths = [OUT / "indirect.csv"] + ([M.REPO / "annotations/indirect.csv"] if args.annotations else [])
    for path in paths:
        with path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["module", "offset", "instruction", "executed", "switch_targets", "traced_targets"])
            w.writerows(rows)
    with (OUT / "code-pointers.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "offset", "kind", "target"])
        out = [(m, a, "pointer", f"{tm}+0x{to:05x}") for m, a, tm, to in sw.code_ptrs]
        out += [(m, n, "after retf", f"{m}+0x{n:05x}") for m, n in sw.retf_funcs]
        out += [(M.ROOT, a, "data pointer", f"{tm}+0x{to:05x}") for a, tm, to in sw.data_ptrs]
        for m, a, k, t in sorted(out):
            w.writerow([m, f"0x{a:05x}", k, t])
    print((OUT / "coverage.csv").read_text(), end="")
    nconf = len(set(sw.conflicts))
    miss = sum(len(v) for v in not_reached.values())
    print(f"traces {len(traces)}, conflicts {nconf}, executed starts not reached {miss}, "
          f"far refs {len(sw.far_refs)}, code pointers {len(sw.code_ptrs)}, after retf "
          f"{len(sw.retf_funcs)}, data pointers {len(sw.data_ptrs)}, switch tables {len(sw.tables)}, stub cells {stub_cells}")
    failed = bool(nconf or miss or not traces)
    if args.check_annotations:
        for n in ("entries.csv", "indirect.csv"):
            if (OUT / n).read_bytes() != (M.REPO / "annotations" / n).read_bytes():
                print(f"annotations/{n} differs from tmp/sweep/{n}: make map")
                failed = True
    if args.plant:
        print(f"PLANT {args.plant}: {'caught' if failed and traces else 'NOT CAUGHT'}")
        return 0 if failed and traces else 1
    return 1 if failed else 0


PLANTS = ("noreturn", "hidden", "smc", "traced", "code-var")


def plant(name: str) -> None:
    """The sweep's plants (make map-sabotage): each drops one rule the agreement rests on.
    noreturn: annotations/noreturn.csv ignored (__terminate's caller runs into data);
    hidden: no two-form cells (the hidden IRET and the TEST skip conflict); smc: no
    self-modifying.csv forms (the generated scaler and the transform slot unreached);
    traced: no traced indirect targets; code-var: the INT 0 thunk's traced value 5BD1h
    dropped from code-vars.csv (its writers store an unlisted value)."""
    global noreturn, smc_forms, code_vars
    if name == "noreturn":
        noreturn = lambda: set()     # noqa: E731
    elif name == "hidden":
        Sweep.hidden_end = lambda self, *a, **k: None
    elif name == "smc":
        smc_forms = lambda: {}       # noqa: E731
    elif name == "code-var":
        honest = code_vars

        def code_vars():
            keep = lambda ts: [t for t in ts if t != (0x06E7, 0x5BD1)]  # noqa: E731
            return {k: (keep(ts), w, {s: keep(x) for s, x in by.items()}) for k, (ts, w, by) in honest().items()}


if __name__ == "__main__":
    sys.exit(main())
