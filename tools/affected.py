#!/usr/bin/env python3
"""The checks a generated-code change needs (AGENTS.md, "verify the least that settles a
change"; make affected, make test-affected): UW's milestones and inputs for AmigaXDev's
`x86tr affected record/plan` (amigaxdev.x86affected, installed; manifest/references.tsv),
which makes the selection.

A host lockstep milestone that passed records the generated code it passed on (`record
MILESTONE`, from the Makefile's t-host-%; x86affected record host-MILESTONE): every guest
instruction's generated lines in build/gen (the lines under its label and its out-of-line
labels), the bodies of build/gen's other files, and the digests of the rest of what the
run reads: its tests/checks.csv inputs without the translator's sources and annotations
(those reach the run only through build/gen), the annotations tests/host_run.py and
tests/irq_monitor.py read at run time (RUN_TIME_ANNOTATIONS, MEASURED), and this file.

`plan` asks x86affected for each milestone against its record and its host reference trace:
- the rest changed, a change outside the instruction labels (a contract change: support
  code, the program file, side tables, a module's lines before its first label), or no
  record: the milestone runs;
- else the milestone runs if its host reference run executed a guest instruction whose
  generated lines changed, and is skipped otherwise. DERIVED: the lockstep is deterministic
  in its inputs, and the host executes the reference's instructions, so a milestone that
  executes no changed instruction runs the same generated code as at its record; a changed
  instruction reached only on the host is reached through another changed one the
  reference executed, or the lockstep stops at the divergence.
The changed instructions the corpus executed get the block differential (tests/m68k_blocks.py
--only, one run, tmp/checks/affected/blocks.txt); x86affected counts the ones nothing executed.

  affected.py record MILESTONE
  affected.py plan [--make]    --make: print the make goals only (empty: nothing to run)
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STORE = REPO / "tmp/checks/affected"
# x86affected keeps its records in $AMIGA_LEDGER_DIR/affected (read when it is called)
os.environ["AMIGA_LEDGER_DIR"] = str(STORE.parent)
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
import _amigaxdev  # noqa: E402,F401
from amigaxdev import x86affected as X  # noqa: E402
from checks import Registry  # noqa: E402
import uw_model as M  # noqa: E402

GEN = REPO / "build/gen"
# what the translator's group contributes only through build/gen (compared by x86affected);
# every other declared input of a host check is part of the rest
GENERATED_ONLY = ("translator/", "tests/audit.csv", "annotations/")
# annotations the lockstep reads itself, outside the host image's key (MEASURED 2026-12-08,
# m01-title under an open hook: tests/host_run.py's image.rows, walk_forms and guard_forms,
# and tests/irq_monitor.py's bounds and segments)
RUN_TIME_ANNOTATIONS = ("dead-inputs.csv", "flags.csv", "hle.csv", "irq-bounds.csv", "irq-segs.csv",
                        "self-modifying.csv", "undefined-flags.csv", "vga-sites.csv")
MILESTONES = ("m01-title", "m02-menu", "m03-chargen", "m04-character", "m05-level1",
              "m06-options", "m07-save", "m08-load", "m09-turn", "m43-resave", "m44-tab", "m45-bash")   # Makefile HOST_MILESTONES
RUN = re.compile(r"^run   (\S+) \((.*)\)$")
CLEAR = re.compile(r"^clear (\S+)$")


def rest_files(milestone: str) -> list[str]:
    """The rest of host-MILESTONE's inputs, repo-relative (absolute outside the repo)."""
    keep = set()
    for f in Registry().files(f"host-{milestone}"):
        rel = str(f.relative_to(REPO)) if f.is_relative_to(REPO) else str(f)
        if not rel.startswith(GENERATED_ONLY):
            keep.add(rel)
    keep |= {f"annotations/{n}" for n in RUN_TIME_ANNOTATIONS}
    keep.add("tools/affected.py")
    return sorted(keep)


def host_trace(milestone: str) -> Path:
    """tests/host_run.py host_reference: the latest complete host reference run."""
    runs = sorted(p for p in M.RUNS.glob(f"host-*-{milestone}") if (p / "trace/exit.txt").is_file())
    if not runs:
        raise SystemExit(f"AFFECTED FAIL: no host reference for {milestone}")
    return runs[-1] / "trace"


def corpus_traces() -> list[Path]:
    return M.runs()


def record(milestone: str) -> None:
    with contextlib.chdir(REPO):
        X.record(f"host-{milestone}", [GEN], rest_files(milestone))


def plan() -> dict:
    """{"run": {milestone: why}, "skip": [...], "blocks": [MODULE+OFFSET], "report": str}."""
    STORE.mkdir(parents=True, exist_ok=True)
    blocks = STORE / "blocks.list"
    out = io.StringIO()
    with contextlib.chdir(REPO), contextlib.redirect_stdout(out):
        X.plan([f"host-{m}={host_trace(m)}" for m in MILESTONES], [GEN], None, blocks,
               corpus_traces())
    p = {"run": {}, "skip": [], "blocks": blocks.read_text().split(), "report": out.getvalue()}
    for line in out.getvalue().splitlines():
        if (m := RUN.match(line)):
            p["run"][m.group(1).removeprefix("host-")] = m.group(2)
        elif (m := CLEAR.match(line)):
            p["skip"].append(m.group(1).removeprefix("host-"))
    if len(p["run"]) + len(p["skip"]) != len(MILESTONES):
        raise SystemExit(f"AFFECTED FAIL: x86affected's plan names {len(p['run'])} to run and "
                         f"{len(p['skip'])} clear of {len(MILESTONES)}:\n{out.getvalue()}")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("milestone", choices=MILESTONES)
    pl = sub.add_parser("plan")
    pl.add_argument("--make", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "record":
        record(a.milestone)
        return 0
    p = plan()
    print(p["report"], end="", file=sys.stderr if a.make else sys.stdout)
    if a.make:
        goals = [f"t-host-{m}" for m in p["run"]]
        if p["blocks"]:
            goals.insert(0, "t-blocks-affected")
        print(" ".join(goals))
        (STORE / "blocks.txt").write_text(",".join(p["blocks"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
