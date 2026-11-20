#!/usr/bin/env python3
# Copied from Wing Commander 2 tools/vroomm_check.py at bd4f356 (manifest/references.tsv).
"""Check the VROOMM overlay manager model (docs/vroomm.md) against traced runs (port-plan S7d).

The model is the manager's own algorithm, read from UW.EXE+39A00..3AC47 (segment 39A0h),
run on the trace's INT 3Fh traps in order:
- start-up: the overlays in segment-record order are laid out in the buffer by their file
  offsets while they fit, and read in one pass;
- a trap on a stub whose overlay is still in the buffer (its entries were reset to INT 3Fh)
  gives it probation 1 and re-patches its entries; otherwise the queue is made room for
  from its head (probation 0: evicted, and stored in the EMS cache if it is not there
  yet; else probation - 1 and moved to the allocation point, then queued again), wrapping
  by moving every resident overlay to the top of the buffer when the space to the end is
  short; the overlay is loaded at the allocation point by its stub's loader (the EMS
  cache's copy if it has one, else the file), queued at the tail and its entries patched;
- then the oldest overlays (probation 0) have their entries reset to INT 3Fh until the
  free space and theirs reach a quarter of the buffer.
The EMS cache is a ring of the FBOV data's size in the game's own EMS pages: a store takes
the next even byte count at its allocation point (wrapping to the start when short), and
the copies it overwrites fall back to the file loader.

Checks per trace (vroomm.csv from tools/patches/dosbox-x-uw-vroomm.patch):
- the start-up read and every trap's reads, moves, EMS stores and EMS loads are the
  predicted ones, in order: file ranges and buffer addresses, move sources and lengths,
  EMS pages, page offsets and lengths, all through one page frame;
- every trap is on a stub whose entries the model holds at INT 3Fh (an entry or the
  header's return trap: a far jump cannot trap);
- every traced trap's entry jumps into its overlay at the entry's code offset, and every
  return trap's IRET into its overlay (edges.csv);
- at each snapshot: the manager's allocation point, queue head, buffer, trap and load
  counters, eviction hook, EMS flag and page frame, the cache descriptor, every stub's
  state (buffer segment, flags, probation, queue link, entry form and far-jump segment,
  loader, cache offset and cache link) in the snapshot RAM equal the model's, and every
  overlay the model holds in the buffer owns its paragraphs there (residency.csv).
The trace has no stub writes and no entered addresses (WC2's had), so stub state is
checked at the snapshots. Exit 1 on any violation, if a trace that started the manager
has no trap, or if no trace started it (m00 ends at the MZ entry, before the manager).
`--sabotage RULE` also runs a broken model (second-chance: probation ignored; wrap: no
compaction, the head is evicted instead; sweep: no probation sweep; position: loads one
paragraph higher; cache: a cached overlay is read from the file; store: every eviction
stores, even of an overlay already cached) on every trace where the honest model applied
that rule, and exits 1 unless there is one and each such trace then fails: the control
that the checks see each rule.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

import uw_model as M

SABOTAGE = ("second-chance", "wrap", "sweep", "position", "cache", "store")
PAGE = 0x4000


class Stub:
    def __init__(self, o: M.Overlay, load: int, image: bytes):
        self.o = o
        self.seg = load + o.stub // 16     # runtime stub segment
        self.buf = 0                        # word 10h: buffer segment of the code, 0 when not in memory
        self.flags = 0                      # byte 1Ah: bit 2 called while trapped in the buffer
        self.prob = 0                       # byte 1Bh: probation
        self.trapped = True                 # entries are INT 3Fh (else far jumps)
        self.link = 0                       # word 1Ch: the next in the queue (kept when evicted)
        self.loader = M.FILE_LOADER         # word 18h
        self.cache = struct.unpack_from("<I", image, o.stub + 0x14)[0]  # dword 14h: cache offset
        self.cnext = struct.unpack_from("<H", image, o.stub + 0x0E)[0]  # word 0Eh: cache list


class Manager:
    """UW's VROOMM manager (docs/vroomm.md); paragraph arithmetic is 16-bit."""

    def __init__(self, ovls: list[M.Overlay], load: int, image: bytes, sabotage: str = ""):
        self.load, self.sabotage = load, sabotage
        self.stubs = {o.stub: Stub(o, load, image) for o in ovls}
        self.order = [self.stubs[o.stub] for o in sorted(ovls, key=lambda o: o.stub)]
        size = struct.unpack_from("<H", image, M.OVRBUFFER)[0]
        aa = max(M.need(o) for o in ovls) + 2
        self.size = size if aa < size else 2 * aa        # 39A0:0D24
        self.queue: list[Stub] = []
        self.b4 = self.b6 = self.b0 = self.quarter = 0
        self.traps = self.loads = 0                      # data [11C], [12A]
        # the EMS cache (39A0:08DB, called with 0, 0, 0)
        self.c_start, self.c_end = 0, M.ems_cache_bytes(image)
        self.c_cur = self.c_start
        self.cached: list[Stub] = []                     # the list from descriptor word 0Eh
        self.actions: list[tuple] = []
        self.used = dict.fromkeys(SABOTAGE, 0)  # how often each sabotaged rule decided
        self.cache_wraps = 0                    # the ring's wrap (39A0:0C41): never sabotaged

    # --- the routines, by their offsets in segment 39A0h ---
    def start(self, b4: int) -> None:
        """030B: lay out the overlays from the first in record order while they fit."""
        self.b4, self.b6 = b4, b4 + self.size
        self.quarter = (self.b6 - self.b4) >> 2
        si, placed = self.b4, []
        for cur, nxt in zip(self.order, self.order[1:]):
            end = si + (nxt.o.code - cur.o.code) // 16
            if end > self.b6:
                break
            cur.buf = si
            placed.append(cur)
            si = end
        self.b0 = si
        if placed:
            self.actions.append(("read", self.b4 * 16, placed[0].o.code, (si - self.b4) * 16))
        for s, nxt in zip(placed, placed[1:] + [None]):
            s.trapped = False
            s.link = nxt.seg if nxt else 0
            self.queue.append(s)

    def free(self) -> tuple[int, bool]:
        """0775: paragraphs from the allocation point to the queue head, or to the end."""
        if self.queue and self.queue[0].buf >= self.b0:
            return self.queue[0].buf - self.b0, False
        return (self.b6 - self.b0) & 0xFFFF, True

    def move(self, s: Stub) -> None:
        """06D4: move the code to the allocation point."""
        words = (s.o.size + 1) >> 1
        self.actions.append(("move", self.b0 * 16, s.buf * 16, 2 * words))
        s.buf = self.b0

    def queue_tail(self, s: Stub) -> None:
        """0725."""
        self.b0 = (self.b0 + M.paras(s.o)) & 0xFFFF
        if self.queue:
            self.queue[-1].link = s.seg
        s.link = 0
        self.queue.append(s)

    def trap_entries(self, s: Stub) -> None:
        """06A1: entries back to INT 3Fh (and the frames that return into it to the stub)."""
        s.trapped = True

    def wrap(self) -> None:
        """0627: every resident overlay to the top of the buffer, in queue order."""
        self.used["wrap"] += 1
        order, self.queue = self.queue, []
        self.b0 = self.b6
        for s in reversed(order):
            s.link = self.queue[0].seg if self.queue else 0
            self.queue.insert(0, s)
            self.b0 = (self.b0 - M.paras(s.o)) & 0xFFFF
            self.move(s)
        self.b0 = self.b4

    # --- the EMS cache ---
    def cache_walk(self, loader: int, lo: int, n: int) -> int:
        """0CC5: from the list head, the stubs cached in [lo, lo + n) get `loader`; the
        count of that leading run."""
        k = 0
        for s in self.cached:
            if s.cache < lo or s.cache - lo >= n:
                break
            s.loader = loader
            k += 1
        return k

    def cache_alloc(self, s: Stub) -> int:
        """0C1E: an even byte count at the allocation point, wrapping the ring when short;
        the copies it overwrites fall back to the file."""
        n = (s.o.size + 1) & ~1
        if n > self.c_end - self.c_cur:
            self.cache_wraps += 1
            k = self.cache_walk(M.EMS_LOADER, self.c_cur, self.c_end - self.c_cur)
            if k:   # the run to the end goes to the list's tail
                rest, run = self.cached[k:], self.cached[:k]
                run[-1].cnext = 0
                if rest:
                    rest[-1].cnext = run[0].seg
                self.cached = rest + run
            self.c_cur = self.c_start
        k = self.cache_walk(M.FILE_LOADER, self.c_cur, n)
        del self.cached[:k]
        at = self.c_cur
        self.c_cur += n
        s.cache, s.loader = at, M.EMS_LOADER
        if self.cached:
            self.cached[-1].cnext = s.seg
        s.cnext = 0
        self.cached.append(s)
        return at

    def ems_copy(self, kind: str, s: Stub, at: int) -> None:
        """09BB (store) and 0A3B (load): the code bytes, one mapped 16 KiB page a pass."""
        left, off, k = s.o.size, at, 0
        while left:
            n = min(PAGE - off % PAGE, left)
            self.actions.append((kind, s.buf * 16 + k, off // PAGE, off % PAGE, n))
            left, off, k = left - n, off + n, k + n

    def evict(self, s: Stub) -> None:
        """060F: entries reset; the hook (0D01: the EMS store) if the loader is the file's."""
        self.trap_entries(s)
        if s.loader == M.FILE_LOADER or self.sabotage == "store":
            self.ems_copy("ems_store", s, self.cache_alloc(s))
        else:
            self.used["store"] += 1
        s.buf = 0

    def make_room(self, need: int) -> None:
        """054A."""
        self.loads += 1
        while True:
            free, to_end = self.free()
            if need <= free:
                return
            if to_end:
                if self.sabotage == "wrap":
                    self.b0 = self.b4
                else:
                    self.wrap()
            head = self.queue.pop(0)
            if head.prob == 0 or self.sabotage == "second-chance":
                self.evict(head)
            else:
                self.used["second-chance"] += 1
                head.prob -= 1
                self.move(head)
                self.queue_tail(head)

    def trap(self, s: Stub) -> None:
        """0594, from the INT 3Fh handler at 04E4."""
        self.traps = (self.traps + 1) & 0xFFFF
        if s.buf:
            s.prob = 1
            s.flags |= 4
        else:
            self.used["position"] += 1
            self.make_room(M.need(s.o))
            s.buf = self.b0 + (1 if self.sabotage == "position" else 0)
            if s.loader == M.EMS_LOADER and self.sabotage != "cache":
                self.ems_copy("ems_load", s, s.cache)
            else:
                if s.loader == M.EMS_LOADER:
                    s.loader = M.FILE_LOADER
                self.actions.append(("read", s.buf * 16, s.o.code, s.o.size + 2 * len(s.o.relocs)))
            if s.loader == M.EMS_LOADER:
                self.used["cache"] += 1
            self.queue_tail(s)
        s.trapped = False
        s.prob = (s.prob + (s.flags & 3)) & 0xFF
        if self.sabotage == "sweep":
            return
        free, _ = self.free()
        for cur in self.queue[:-1]:
            if free >= self.quarter:
                break
            if cur.prob == 0:
                self.used["sweep"] += 1
                self.trap_entries(cur)
                free = (free + M.paras(cur.o)) & 0xFFFF
            # a stub on probation adds nothing and is passed over

    # --- comparison ---
    def stub_state(self, s: Stub) -> tuple:
        return (s.buf, s.flags, s.prob, s.link, 0xCD if s.trapped else 0xEA,
                None if s.trapped else s.buf, s.loader, s.cache, s.cnext)

    def data_state(self) -> tuple:
        return (self.b4, self.b6, self.b0, self.queue[0].seg if self.queue else 0,
                self.traps, self.loads, M.EMS_HOOK, 2,
                self.c_start, self.c_end, self.c_cur, M.EMS_LOADER,
                self.cached[0].seg if self.cached else 0)


DATA_FIELDS = "B4 B6 B0 head traps loads hook flags c_start c_end c_cur c_loader c_head"


def traced_data(ram: bytes, ds: int) -> tuple:
    w = lambda o: struct.unpack_from("<H", ram, ds + o)[0]
    d = lambda o: struct.unpack_from("<I", ram, ds + o)[0]
    c = M.EMS_DESC
    return (w(0x124), w(0x126), w(0x120), w(0x12C), w(0x11C), w(0x12A), w(0x20),
            ram[ds + 0x10] & 3, d(c), d(c + 4), d(c + 8), w(c + 0x0C), w(c + 0x0E))


def traced_state(raw: bytes) -> tuple:
    """The same fields from a stub's bytes."""
    buf, = struct.unpack_from("<H", raw, 0x10)
    nxt, = struct.unpack_from("<H", raw, 0x1C)
    form = raw[0x20]
    jseg = struct.unpack_from("<H", raw, 0x23)[0] if form == 0xEA else None
    return (buf, raw[0x1A] & 0xF7, raw[0x1B], nxt, form, jseg,
            struct.unpack_from("<H", raw, 0x18)[0], struct.unpack_from("<I", raw, 0x14)[0],
            struct.unpack_from("<H", raw, 0x0E)[0])


def merged(rows: list[tuple]) -> list[tuple]:
    """Contiguous reads joined (the manager reads in chunks of up to FFF0h bytes)."""
    out: list[tuple] = []
    for r in rows:
        if r[0] == "read" and out and out[-1][0] == "read" and \
                out[-1][1] + out[-1][3] == r[1] and out[-1][2] + out[-1][3] == r[2]:
            out[-1] = ("read", out[-1][1], out[-1][2], out[-1][3] + r[3])
        else:
            out.append(r)
    return out


def rows(trace: Path):
    with (trace / "vroomm.csv").open() as f:
        next(f)
        for line in f:
            icount, kind, linear, detail = line.rstrip("\n").split(",", 3)
            yield int(icount), kind, int(linear, 16), \
                dict(x.split("=", 1) for x in detail.split() if "=" in x), detail


def snapshots(trace: Path) -> list[tuple[int, Path]]:
    out = []
    for snap in trace.glob("snap-*"):
        regs = (snap / "regs.txt").read_text().split()
        icount = int(next(x for x in regs if x.startswith("icount=")).split("=")[1])
        out.append((icount, snap))
    return sorted(out)


def load_segment(trace: Path) -> int | None:
    import gzip
    with gzip.open(trace / "events.csv.gz", "rt") as f:
        for line in f:
            if ",arm," in line:
                return int(line.split("load_seg=")[1].split()[0], 16)
    return None


def edge_set(trace: Path) -> set[tuple[int, int]]:
    out = set()
    with (trace / "edges.csv").open() as f:
        next(f)
        for line in f:
            fm, fo, tm, to = line.rstrip("\n").split(",")
            if fm == M.ROOT and tm == M.ROOT:
                out.add((int(fo, 16), int(to, 16)))
    return out


def check(trace: Path, ovls: list[M.Overlay], image: bytes, sabotage: str = "") -> tuple[list[str], dict]:
    run = trace.parent.name
    load = load_segment(trace)
    if load is None:
        return [f"{run}: no arm event"], {}
    m = Manager(ovls, load, image, sabotage)
    stub_at = sorted((o.stub, o.stub + 0x20 + 5 * len(o.entries), o) for o in ovls)
    bad: list[str] = []
    stats = {"traps": 0, "return_traps": 0, "reads": 0, "moves": 0, "ems_stores": 0,
             "ems_loads": 0, "snapshots": 0}
    snaps = snapshots(trace)
    first = min(ovls, key=lambda o: o.stub)
    started = False
    got: list[tuple] = []
    frame: set[int] = set()       # the page frame's linear address in every EMS row
    entered: list[tuple] = []     # (icount, stub, the edge that must exist)
    last = "start-up"             # what the pending actions belong to

    def where(icount):
        return f"{run}@{icount}"

    def compare_actions(icount):
        want, have = merged(m.actions), merged(got)
        if want != have:
            bad.append(f"{where(icount)} {last}: want {fmt(want)} got {fmt(have)}")
        m.actions.clear()
        got.clear()

    def compare_snapshot(icount, snap):
        ram = (snap / "ram.bin").read_bytes()
        ds = load * 16 + M.MGR_DATA
        have, want = traced_data(ram, ds), m.data_state()
        if have != want:
            diff = [f"{n} {h:x}/{w:x}" for n, h, w in zip(DATA_FIELDS.split(), have, want) if h != w]
            bad.append(f"{where(icount)} snapshot {snap.name}: manager data traced/model {' '.join(diff)}")
        fr = struct.unpack_from("<H", ram, ds + 0xC0)[0] * 16
        if frame and frame != {fr}:
            bad.append(f"{where(icount)} snapshot {snap.name}: page frame {fr:05x}, EMS rows "
                       f"{sorted(frame)}")
        for o in ovls:
            a = load * 16 + o.stub
            r = ram[a:a + 0x20 + 5 * len(o.entries)]
            if m.stub_state(m.stubs[o.stub]) != traced_state(r):
                bad.append(f"{where(icount)} snapshot {snap.name}: stub {o.stub:05x} RAM "
                           f"{traced_state(r)} model {m.stub_state(m.stubs[o.stub])}")
                return
        res = M.residency(snap / "residency.csv")
        for s in m.queue:
            for k in range(0, s.o.size, 16):
                got_at = M.locate(res, s.buf * 16 + k)
                if got_at != (M.ROOT, s.o.code + k):
                    bad.append(f"{where(icount)} snapshot {snap.name}: {s.buf * 16 + k:05x} is "
                               f"{got_at}, model {M.ROOT}+{s.o.code + k:05x} (stub {s.o.stub:05x})")
                    return
        stats["snapshots"] += 1

    for icount, kind, linear, kv, detail in rows(trace):
        while snaps and snaps[0][0] < icount:
            ic, snap = snaps.pop(0)
            if started:
                compare_actions(ic)
                compare_snapshot(ic, snap)
        if kind == "read":
            img = int(kv["image"], 16)
            if not started:
                if img == first.code:
                    m.start(linear // 16)
                    started = True
                    got.append(("read", linear, img, int(kv["got"])))
                continue
            got.append(("read", linear, img, int(kv["got"])))
            stats["reads"] += 1
        elif kind == "move":
            got.append(("move", linear, int(kv["from"], 16), int(kv["bytes"])))
            stats["moves"] += 1
        elif kind in ("ems_store", "ems_load"):
            buf, fr = (int(kv["from"], 16), linear) if kind == "ems_store" else (linear, int(kv["from"], 16))
            at = int(kv["at"], 16)
            frame.add(fr - at)
            got.append((kind, buf, int(kv["page"]), at, int(kv["bytes"])))
            stats[kind + "s"] += 1
        elif kind == "trap":
            if not started:
                bad.append(f"{where(icount)} trap before the start-up read")
                break
            compare_actions(icount)
            mod, off = detail.split()[0].split("+")
            off = int(off, 16)
            hit = [o for lo, hi, o in stub_at if lo <= off - 2 < hi] if mod == M.ROOT else []
            ent = off - hit[0].stub if hit else -1
            if not hit or not (ent == 2 or (ent - 0x22) % 5 == 0):
                bad.append(f"{where(icount)} INT 3Fh outside a stub entry: {detail}")
                continue
            s = m.stubs[hit[0].stub]
            if not s.trapped:
                bad.append(f"{where(icount)} trap {s.o.stub:05x}+{ent:02x}: the model's entries "
                           f"are far jumps to {s.buf:04x}")
            last = f"trap {s.o.stub:05x}+{ent:02x}"
            stats["traps"] += 1
            stats["return_traps"] += ent == 2
            entered.append((icount, s, ent))
            m.trap(s)
        if len(bad) > 20:
            break
    if started:
        compare_actions(icount)
    for ic, snap in snaps:
        if started:
            compare_snapshot(ic, snap)
    if len(frame) > 1:
        bad.append(f"{run}: EMS rows through page frames {sorted(frame)}")
    edges = edge_set(trace) if entered else set()
    for ic, s, ent in entered:
        if ent == 2:
            ok = any(lo == M.TRAP_IRET and s.o.code <= to < s.o.code + s.o.size for lo, to in edges)
        else:
            k = (ent - 0x22) // 5
            ok = (s.o.stub + ent - 2, s.o.code + s.o.entries[k]) in edges
        if not ok:
            bad.append(f"{where(ic)} trap {s.o.stub:05x}+{ent:02x}: no edge into its overlay")
            break
    if not started:
        stats["before_start"] = 1         # m00: the snapshot is the MZ entry
    elif not stats["traps"]:
        bad.append(f"{run}: no trap traced")
    stats.update({f"rule {k}": v for k, v in m.used.items()})
    stats["cache wraps"] = m.cache_wraps
    return bad, stats


def fmt(acts: list[tuple]) -> str:
    def one(a):
        if a[0].startswith("ems"):
            return f"{a[0]}({a[1]:05x},p{a[2]}+{a[3]:04x},{a[4]})"
        return f"{a[0]}({a[1]:05x},{a[2]:05x},{a[3]})"
    return " ".join(one(a) for a in acts[:6]) + (f" +{len(acts) - 6}" if len(acts) > 6 else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=M.CORPUS, help="ref/dosbox/runs globs for the trace corpus (uw_model.CORPUS)")
    ap.add_argument("--sabotage", choices=SABOTAGE, help="run a broken model; every trace must fail")
    args = ap.parse_args()
    traces = M.runs(args.runs)
    if not traces:
        print(f"no traces match {args.runs}")
        return 1
    ovls = M.overlays()
    image = M.image_file()
    total = {}
    failed = exercised = missed = 0
    for t in traces:
        bad, stats = check(t, ovls, image)
        for k, v in stats.items():
            total[k] = total.get(k, 0) + v
        if bad:
            failed += 1
            print("\n".join(bad[:10]))
        if args.sabotage and stats.get(f"rule {args.sabotage}"):
            exercised += 1
            if not check(t, ovls, image, args.sabotage)[0]:
                missed += 1
                print(f"{t.parent.name}: sabotage {args.sabotage} not caught")
    print(f"traces {len(traces)}, " + ", ".join(f"{k} {v}" for k, v in total.items()) +
          f", failing {failed}")
    if args.sabotage:
        ok = not failed and exercised and not missed and len(traces) > total.get("before_start", 0)
        print(f"sabotage {args.sabotage}: caught in {exercised - missed} of the {exercised} traces "
              f"where the rule decides; {'ok' if ok else 'NOT OK'}")
        return 0 if ok else 1
    checked = len(traces) - total.get("before_start", 0)
    print("0 violations" if not failed and checked else "VIOLATIONS")
    return 1 if failed or not checked else 0


if __name__ == "__main__":
    sys.exit(main())
