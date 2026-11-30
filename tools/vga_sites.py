#!/usr/bin/env python3
"""The video memory sites of the trace corpus (vga.csv, module code only) as
annotations/vga-sites.csv rows: module, offset, the accesses traced (read8, write16,
...), evidence. translator/emit.py gives these instructions the VGA device lowering
(lower.py); make gen's coverage fails on a traced site the annotation lacks. Rows whose
evidence starts with DERIVED (sites no trace reached, listed from the code) are kept.
--check: compare the annotation with the corpus (exit 1 on a missing site)."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import uw_model as M  # noqa: E402

ANNOTATION = REPO / "annotations/vga-sites.csv"


def traced(traces: list[Path] | None = None) -> dict[tuple[str, int], set[str]]:
    out: dict[tuple[str, int], set[str]] = {}
    for r in M.csv_rows(M.runs() if traces is None else traces, "vga.csv"):
        if r["source_module"] == "-":     # the BIOS (its mode set's clear)
            continue
        out.setdefault((r["source_module"], int(r["source_offset"], 16)), set()).add(
            f"{r['direction']}{8 * int(r['width'])}")
    return out


def annotated() -> set[tuple[str, int]]:
    with ANNOTATION.open() as f:
        return {(r["module"], int(r["offset"], 16)) for r in csv.DictReader(f)}


def missing(traces: list[Path] | None = None) -> list[tuple[str, int]]:
    have = annotated()
    return sorted(k for k in traced(traces) if k not in have)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        bad = missing()
        for m, o in bad:
            print(f"FAIL: traced video memory site {m}+{o:05X} not in annotations/vga-sites.csv")
        return 1 if bad else 0
    rows = {k: [" ".join(sorted(acc)), "MEASURED: the corpus vga.csv"] for k, acc in traced().items()}
    with ANNOTATION.open() as f:   # curated rows (no trace reached them) are kept until one does
        for r in csv.DictReader(f):
            k = (r["module"], int(r["offset"], 16))
            if r["evidence"].startswith("DERIVED") and k not in rows:
                rows[k] = [r["access"], r["evidence"]]
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(["module", "offset", "access", "evidence"])
    for (m, o), (acc, why) in sorted(rows.items()):
        w.writerow([m, f"0x{o:05x}", acc, why])
    return 0


if __name__ == "__main__":
    sys.exit(main())
