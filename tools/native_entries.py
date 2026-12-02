#!/usr/bin/env python3
"""DOSBox-X entry snapshots for a native row's oracle (tools/compute_oracle.py).

  native_entries.py TAG MODULE+HEX HITS [--milestones m05-level1,m09-turn]

Adapted from X-Wing's tools/native_entries.py at b7314849 (itself from Secret Weapons of
the Luftwaffe's; manifest/references.tsv) to UW's milestone table: one tools/pc_run.py run
per milestone of reference/milestones.csv, with its keys (those of the milestones it
follows), the pinned saves its chain loads, its time limit and speech setting, as
tools/reference.py runs it, and the services log (the oracle's EMS frame mapping comes from
its INT 67h calls). It snapshots entry0, entry1, ... at MODULE+HEX (HITS: comma-separated
execution counts, each counted as pc_run.py counts snapshot triggers: after the key
script, then after the previous snapshot); the run ends at the last. Output:
ref/dosbox/runs/native-TAG-MILESTONE/trace/snap-entryK (tools/compute_oracle.py
load_entry). A milestone that never reaches a hit fails the run; an existing run directory
is kept (pc_run.py refuses to overwrite it), so a rerun needs a new TAG.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import reference as R
import seeds

REPO = Path(__file__).resolve().parent.parent


def capture(tag: str, target: str, hits: list[int], rows: dict[str, dict], name: str,
            pins: dict[str, str]) -> int:
    m = rows[name]
    names = [f"entry{k}" for k in range(len(hits))]
    cmd = [sys.executable, str(REPO / "tools/pc_run.py"), f"native-{tag}-{name}", "--services",
           "--time-limit", m["time_limit"],
           "--snapshots", ",".join(f"{n}@{target}#{h}" for n, h in zip(names, hits)),
           "--exit-after", names[-1], "--keys", ",".join(R.keys(rows, name))]
    for w in R.writers(rows, name):
        for path in seeds.pinned(w, pins):
            cmd += ["--seed", str(path)]
    if m.get("speech"):
        cmd += ["--speech", m["speech"]]
    return subprocess.run(cmd, stdout=subprocess.DEVNULL).returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tag")
    ap.add_argument("target", help="MODULE+HEX")
    ap.add_argument("hits", help="comma-separated execution counts")
    ap.add_argument("--milestones", default="m05-level1")
    args = ap.parse_args()
    hits = [int(h) for h in args.hits.split(",")]
    if min(hits) < 1:
        ap.error("hits are 1-based")
    with R.TABLE.open() as f:
        rows = {r["name"]: r for r in csv.DictReader(f)}
    pins = dict(reversed(line.split(None, 1)) for line in R.PINS.read_text().splitlines())
    failed = 0
    for name in args.milestones.split(","):
        if name not in rows:
            raise SystemExit(f"no milestone {name}")
        status = capture(args.tag, args.target, hits, rows, name, pins)
        print(f"native-{args.tag}-{name}: {'ok' if status == 0 else f'run status {status}'}", flush=True)
        failed |= status != 0
    return failed


if __name__ == "__main__":
    sys.exit(main())
