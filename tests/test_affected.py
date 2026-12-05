#!/usr/bin/env python3
"""tools/affected.py's selection, on synthetic generated text, baselines and executed sets
in a scratch directory (make t-unit-test_affected).

  1. control: nothing changed since every baseline: every milestone is skipped;
  2. plant: one label's text changed, executed by one milestone's reference only: that
     milestone runs, the others are skipped, and the label gets the block differential;
  3. plant: a changed auxiliary label (same offset, R_xxxxx_suffix) counts as its label;
  4. control: a changed label no reference executed selects no milestone and is listed
     as unexecuted;
  5. plant: a change outside the labels (the rest) runs the milestone whatever ran; with a
     changed label too, that label still gets the block differential;
  6. plant: a milestone without a baseline runs;
  7. the label split reads the real build/gen when present: every module has labels.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import affected as A  # noqa: E402

TEXT = """; uw-gen 3 (ir, 68020)
; module {mod}
; inputs 00
; body 00
{tag}_00010:\t; 0000:0010 push ax
\taddq.w #2,d4
{tag}_00011:\t; 0000:0011 pop ax
\tsubq.w #2,d4
{tag}_00011_pr0:
\tnop
{tag}_00012:\t; 0000:0012 ret
\trts
"""
FAILS = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        gen, store = d / "gen", d / "store"
        gen.mkdir()
        for tag, mod in A.TAG.items():
            (gen / f"{mod}.s").write_text(TEXT.format(mod=mod, tag=tag))
        rest = {"src/runtime/a.c": "1"}
        # m01 executed UW.EXE+00010 only; m02 executed UW.EXE+00011 and +00012
        ex = {"m01": {"UW.EXE": bytes([0] * 0x10 + [1, 0, 0])},
              "m02": {"UW.EXE": bytes([0] * 0x10 + [0, 1, 1])}}
        corpus = {"UW.EXE": {0x10, 0x11, 0x12}}
        A.GEN, A.STORE, A.MILESTONES = gen, store, ("m01", "m02")
        A.rest_digests = lambda m: dict(rest)
        A.host_trace = lambda m: m
        A.executed_in = lambda t: ex[t]
        A.M.executed = lambda runs: corpus
        A.M.runs = lambda: []
        for m in A.MILESTONES:
            A.record(m)
        p = A.plan()
        check("control: unchanged, all skipped", p["skip"] == ["m01", "m02"] and not p["run"])

        uw = gen / "UW.EXE.s"
        base = uw.read_text()
        uw.write_text(base.replace("\tsubq.w #2,d4", "\tsubq.w #4,d4"))
        p = A.plan()
        check("plant: changed label runs its milestone only",
              list(p["run"]) == ["m02"] and p["skip"] == ["m01"] and p["blocks"] == ["UW.EXE+00011"])

        uw.write_text(base.replace("\tnop", "\tnop\n\tnop"))
        p = A.plan()
        check("plant: auxiliary label counts as its label",
              list(p["run"]) == ["m02"] and p["changed"] == ["UW.EXE+00011"])

        uw.write_text(base + "R_00020:\t; 0000:0020 nop\n\tnop\n")
        p = A.plan()
        check("control: unexecuted label selects nothing",
              not p["run"] and p["unexecuted"] == ["UW.EXE+00020"] and not p["blocks"])

        uw.write_text(base)
        rest["src/runtime/a.c"] = "2"
        p = A.plan()
        check("plant: changed rest runs every milestone", list(p["run"]) == ["m01", "m02"])
        uw.write_text(base.replace("\tsubq.w #2,d4", "\tsubq.w #4,d4"))
        p = A.plan()
        check("plant: changed label and rest: every milestone, and the label's blocks",
              list(p["run"]) == ["m01", "m02"] and p["blocks"] == ["UW.EXE+00011"])
        uw.write_text(base)
        rest["src/runtime/a.c"] = "1"

        (store / "host-m01.json").unlink()
        p = A.plan()
        check("plant: no baseline runs", p["run"] == {"m01": "no baseline"} and p["skip"] == ["m02"])

    real = Path(__file__).resolve().parent.parent / "build/gen"
    if (real / "UW.EXE.s").exists():
        A.GEN = real
        b = A.bodies(real)
        check("real build/gen: labels in every module",
              all(any(k.startswith(m + "+") for k in b) for m in A.TAG.values()))
    print(f"{len(FAILS)} failures")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
