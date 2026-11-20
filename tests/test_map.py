#!/usr/bin/env python3
"""Gate 2, the map (S7; make map, t-map, t-sab-map): static and live agree over the reference
set, no executed byte unclassified, and the generated map files current.

In order, each stopping the gate at its first failure:
  1. tools/vroomm_check.py: the VROOMM model over every trace;
  2. tools/sweep.py: every executed start reached, no conflict (annotations/entries.csv and
     indirect.csv equal to the sweep's);
  3. tools/code_writes.py: every write into code classified;
  4. tools/surface.py: every traced int and port site a static one (docs/external-surface.md
     current);
  5. tools/hot_loops.py: the counted runs, its retrace-wait control (docs/hot-loops.md
     current).
--write regenerates the annotations and the two docs instead of comparing them (make map).
--sabotage runs every plant instead (each tool exits 0 only if its plant is caught):
vroomm_check's six rules, the sweep's five, code_writes' two, surface's two (on m01-title's
trace alone), hot_loops' one.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
PY = sys.executable

PLANTS = [["vroomm_check.py", "--sabotage", r] for r in
          ("second-chance", "wrap", "sweep", "position", "cache", "store")] + \
         [["sweep.py", "--plant", p] for p in ("noreturn", "hidden", "smc", "traced", "code-var")] + \
         [["code_writes.py", "--plant", p] for p in ("smc", "manager")] + \
         [["surface.py", "--runs", "reference:m01-title", "--plant", p] for p in ("int-sites", "port-sites")] + \
         [["hot_loops.py", "--plant", "spin"]]


def honest(write: bool) -> list[list[str]]:
    docs = REPO / "docs"
    return [["vroomm_check.py"],
            ["sweep.py", "--annotations" if write else "--check-annotations"],
            ["code_writes.py"],
            ["surface.py", "--write" if write else "--check", str(docs / "external-surface.md")],
            ["hot_loops.py", "--write" if write else "--check", str(docs / "hot-loops.md")]]


def main() -> int:
    steps = PLANTS if "--sabotage" in sys.argv else honest("--write" in sys.argv)
    for step in steps:
        t = time.time()
        r = subprocess.run([PY, str(TOOLS / step[0])] + step[1:], cwd=TOOLS, text=True,
                           capture_output=True)
        last = (r.stdout.strip().splitlines() or [""])[-1]
        print(f"{' '.join(step):60} rc {r.returncode} {time.time() - t:5.0f} s  {last}", flush=True)
        if r.returncode:
            print(r.stdout[-3000:], r.stderr[-3000:], sep="\n")
            print("MAP FAIL")
            return 1
    print(f"MAP {'SABOTAGE ' if '--sabotage' in sys.argv else ''}PASS: {len(steps)} steps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
