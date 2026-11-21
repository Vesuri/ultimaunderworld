#!/usr/bin/env python3
"""The sync set is fixed (S8, port-plan rule 3): the poll points `make gen` writes
(build/gen/poll-points.csv) have the count and the polls= fingerprint recorded in
tests/sync-set.csv, which every synced host reference carries. Control: the same list
with one poll point dropped, or one added, fails."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import host_run as H  # noqa: E402

RECORD = Path(__file__).resolve().parent / "sync-set.csv"


def check(data: bytes, want: dict) -> list[str]:
    lines = data.decode().splitlines()
    out = []
    if lines[:1] != ["module,offset,kind"]:
        out.append("poll-points.csv has no header")
    if len(lines) - 1 != int(want["points"]):
        out.append(f"{len(lines) - 1} poll points, recorded {want['points']}")
    if f"{H.fnv(data):016x}" != want["fnv"]:
        out.append(f"polls={H.fnv(data):016x}, recorded {want['fnv']}")
    return out


def main() -> int:
    with RECORD.open() as f:
        want, = csv.DictReader(f)
    data = H.POLLS.read_bytes()
    lines = data.decode().splitlines(keepends=True)
    controls = {"one dropped": "".join(lines[:-1]),
                "one added": "".join(lines) + "UW.EXE,0xfffff,loop\n"}
    for name, text in controls.items():
        if not check(text.encode(), want):
            print(f"control not caught: {name}")
            return 1
    bad = check(data, want)
    for b in bad:
        print(f"sync set changed: {b} (re-record the references, then update {RECORD.name})")
    if not bad:
        print(f"sync set: {want['points']} poll points, polls={want['fnv']}; controls caught")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
