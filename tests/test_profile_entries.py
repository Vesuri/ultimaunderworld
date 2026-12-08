#!/usr/bin/env python3
"""tools/profile_report.py's routine starts (routine_entries), on synthetic generated text
and annotations in a scratch directory, then on the real tree (make t-unit-test_profile_entries).

  1. a direct generated call's target starts a routine; a suffixed helper (R_xxxxx_walk)
     and a runtime call do not;
  2. a VROOMM stub cell that generated code calls starts a routine at the cell's jump; an
     uncalled cell's does not; the cell's own labels (_t, _x) stay inside it;
  3. an indirect call's (call, lcall) switch and traced targets start routines, an indirect
     jmp's do not;
  4. entries.csv's seeds start routines, its continuations (`after ...`) do not;
  5. no generated call target is a loud error;
  6. the real tree: every source adds starts (stub cells, indirect calls, entries), and
     the real build/gen's direct targets are all kept.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import profile_report as P  # noqa: E402

GEN = """; uw-gen 3 (ir, 68020)
; module UW.EXE
; inputs 00
; body 00
R_00010:\t; 0000:0010 call 0x20
\tjsr R_00020
\tjsr R_00030_walk
\tjsr rt_int
\tjsr R_5AB90_cell
R_00020:\t; 0000:0020 ret
\trts
R_5AB90_cell:\t; VROOMM stub 5AB9 entry 0
\tcmp.b #$ea,(-1,a6)
\tbne.s R_5AB90_cell_t
\tjmp R_00100
R_5AB90_cell_t:
\tjmp R_00999
R_5AB95_cell:\t; VROOMM stub 5AB9 entry 1 (not called)
\tjmp R_00200
"""
INDIRECT = """module,offset,instruction,executed,switch_targets,traced_targets
UW.EXE,0x00040,call word ptr [bx],1,UW.EXE+0x00300,UW.EXE+0x00310
UW.EXE,0x00050,lcall [bx+0x4],1,,UW.EXE+0x00320 UW.EXE+0x2182a (isr)
UW.EXE,0x00060,jmp word ptr cs:[0xf27],1,UW.EXE+0x00400,UW.EXE+0x00410
"""
ENTRIES = """module,offset,reason
UW.EXE,0x00500,interrupt handler
UW.EXE,0x00510,far pointer in data 5A4C2
UW.EXE,0x00520,after retf UW.EXE+10264
UW.EXE,0x00530,after the divide fault at UW.EXE+BC3A: the INT 0 recovery resumes
"""
FAILS = []


def check(what, ok, got=None):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or got is None else f": {got}"))
    if not ok:
        FAILS.append(what)


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        gen, ann = d / "gen", d / "annotations"
        gen.mkdir()
        ann.mkdir()
        (gen / "UW.EXE.s").write_text(GEN)
        (ann / "indirect.csv").write_text(INDIRECT)
        (ann / "entries.csv").write_text(ENTRIES)
        got = set(P.routine_entries(gen, ann)["UW.EXE"])
        check("direct call target", 0x20 in got, sorted(got))
        check("no start at a helper's or a runtime call", 0x30 not in got and 0x10 not in got, sorted(got))
        check("a called stub cell's jump", 0x100 in got, sorted(got))
        check("no start in a cell's own labels or an uncalled cell", 0x999 not in got and 0x200 not in got
              and 0x5AB90 not in got, sorted(got))
        check("indirect call targets (call, lcall)", {0x300, 0x310, 0x320, 0x2182A} <= got, sorted(got))
        check("no start at an indirect jmp's targets", not {0x400, 0x410} & got, sorted(got))
        check("entries.csv's seeds", {0x500, 0x510} <= got, sorted(got))
        check("no start at a continuation", not {0x520, 0x530} & got, sorted(got))
        check("exactly those", got == {0x20, 0x100, 0x300, 0x310, 0x320, 0x2182A, 0x500, 0x510}, sorted(got))
        (gen / "UW.EXE.s").write_text("; nothing\n")
        try:
            P.routine_entries(gen, ann)
            check("no call target fails loudly", False)
        except ValueError:
            check("no call target fails loudly", True)

    real = ROOT / "build/gen"
    if (real / "UW.EXE.s").exists():
        full = P.routine_entries(real)
        direct = P.routine_entries(real, ROOT / "nonexistent")
        cells_only = {m: set(v) for m, v in direct.items()}
        check("real tree: the direct targets kept", all(set(v) <= set(full[m]) for m, v in direct.items()))
        added = sum(len(full[m]) for m in full) - sum(len(v) for v in cells_only.values())
        check("real tree: the annotations add starts", added > 0, added)
        print(f"real tree: {sum(len(v) for v in full.values())} routine starts, {added} from the annotations")
    print(f"{len(FAILS)} failures")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
