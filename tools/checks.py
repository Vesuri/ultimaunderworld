#!/usr/bin/env python3
"""The tiered check runner (port plan rule 6; make status, make check-run, make check-audit).

Every check is a row of tests/checks.csv: its name (the Makefile target t-NAME, or the
row's `command`), its tier, its declared inputs and `serial` (run alone, after the
others). A run stores the result under the SHA-256 of those inputs in
tmp/checks/NAME.json. A check is then

  green   stored as passing for the current inputs,
  red     stored as failing for the current inputs,
  stale   stored for other inputs (a declared input changed since),
  never   not run since the store was made.

  checks.py status [--tier N]             every check with its state and input hash
  checks.py run [--tier N] [--fresh] [NAME ...]
                                          run what is not green (--fresh: everything named),
                                          UW_JOBS at a time, and store each result
  checks.py audit [--sample K] [--seed S] re-run K stamped green checks from scratch; any
                                          that is not green again fails the audit (a missing
                                          input declaration: the control of rule 6)

Inputs are space-separated globs relative to the repository (`**` recurses), `~/...` paths
outside it (tool binaries), and @group names from tests/check-groups.csv. A glob that
matches nothing is an error, so a declaration cannot silently go empty. Tier 0 is the
per-edit set, tier 1 the per-commit set; tier 2 is `run --fresh` of everything plus an
audit.

Every run logs what its Python processes open under WATCH (tools/check_reads, a
sitecustomize put first on PYTHONPATH; NAME.reads beside the stamp), and the run fails red on

  an annotation it read but does not declare (annotations/X.csv, and tests/audit.csv), and
  generated code or a build of it (GENERATED: opened, or named to a subprocess) read by a
  check that declares neither that file nor every annotation: the generator reads them
  all, so its output stands for all of them (tools/affected.py and the stamp audit cover
  the rest). A declared build/gen file is digested with whether build/gen is current
  (gen_fresh: every module header's inputs digest is the generator's for the current
  inputs), so a stale build/gen never shows a check green.

So a check names the annotations it reads instead of the whole directory, and an annotation
edit stales only the checks that read it.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TRACER = Path(__file__).resolve().parent / "check_reads"
ANNOTATIONS = "annotations/"
AUDIT = "tests/audit.csv"     # the generator's audit counts: read like an annotation
# the generator's output and what is built from it (build/gen's modules, the host objects
# and lockstep image, the Amiga objects and images)
GENERATED = ("build/gen/", "build/host/", "build/amiga", "amiga/obj/", "amiga/out/", "tmp/rep-host/")
WATCH = (ANNOTATIONS, AUDIT) + GENERATED


class Registry:
    def __init__(self, root: Path = REPO, checks: Path | None = None, groups: Path | None = None,
                 store: Path | None = None):
        self.root = root
        self.store = store or root / "tmp/checks"
        self._fresh: bool | None = None
        with (groups or root / "tests/check-groups.csv").open() as f:
            self.groups = {r["group"]: r["inputs"].split() for r in csv.DictReader(f)}
        with (checks or root / "tests/checks.csv").open() as f:
            self.rows = {r["name"]: r for r in csv.DictReader(f)}

    def command(self, name: str) -> str:
        return self.rows[name].get("command") or f"make -s t-{name}"

    def patterns(self, name: str) -> list[str]:
        out, todo, seen = [], list(self.rows[name]["inputs"].split()), set()
        while todo:
            p = todo.pop(0)
            if p.startswith("@"):
                if p in seen:
                    continue
                seen.add(p)
                if p[1:] not in self.groups:
                    raise SystemExit(f"CHECKS FAIL: {name}: unknown group {p}")
                todo[:0] = self.groups[p[1:]]
            else:
                out.append(p)
        return out

    def files(self, name: str) -> list[Path]:
        found: set[Path] = set()
        for p in self.patterns(name):
            if p.startswith("~/"):
                hits = [Path(p).expanduser()] if Path(p).expanduser().exists() else []
            else:
                hits = [h for h in self.root.glob(p) if h.is_file() and "__pycache__" not in h.parts]
            if not hits:
                raise SystemExit(f"CHECKS FAIL: {name}: input {p} matches no file")
            found.update(hits)
        return sorted(found)

    def digest(self, name: str) -> str:
        h = hashlib.sha256(self.command(name).encode() + b"\0")
        files = self.files(name)
        for f in files:
            rel = str(f.relative_to(self.root)) if f.is_relative_to(self.root) else str(f)
            h.update(rel.encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
        if any(f.is_relative_to(self.root / "build/gen") for f in files):
            h.update(b"build/gen " + (b"fresh" if self.gen_fresh() else b"stale"))
        return h.hexdigest()

    def gen_fresh(self) -> bool:
        """build/gen generated from the current inputs: each G1 file's `; inputs` line is
        translator.gen's inputs_digest of its module now."""
        if self._fresh is None:
            sys.path.insert(0, str(self.root))
            try:
                from translator import gen
            finally:
                sys.path.remove(str(self.root))
            self._fresh = True
            for f in sorted((self.root / "build/gen").glob("*.s")):
                head = f.read_text(errors="replace").split("\n", 4)[:4]
                if len(head) < 4 or not head[1].startswith("; module ") or not head[2].startswith("; inputs "):
                    continue
                if head[2].split()[2] != gen.inputs_digest(head[1].split()[2]):
                    self._fresh = False
        return self._fresh

    def stamp(self, name: str) -> dict | None:
        p = self.store / f"{name}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def state(self, name: str) -> tuple[str, str]:
        d, s = self.digest(name), self.stamp(name)
        if s is None:
            return "never", d
        if s["inputs"] != d:
            return "stale", d
        return ("green" if s["ok"] else "red"), d

    def undeclared(self, name: str, reads: list[str]) -> list[str]:
        """What a run read that its declaration does not cover (the module docstring)."""
        declared = {str(f.relative_to(self.root)) for f in self.files(name) if f.is_relative_to(self.root)}
        every = {str(f.relative_to(self.root)) for f in (self.root / ANNOTATIONS).glob("*.csv")}
        every |= {AUDIT} if (self.root / AUDIT).is_file() else set()
        out = sorted({p for p in reads if (p.startswith(ANNOTATIONS) and p.endswith(".csv") or p == AUDIT)
                      and p not in declared and (self.root / p).is_file()})
        built = sorted({p for p in reads if (p + "/").startswith(GENERATED) and p not in declared})
        if built and not every <= declared:
            out.append(f"{built[0]} (generated: needs every annotation, {len(built)} paths)")
        return out

    def run(self, name: str) -> bool:
        d = self.digest(name)
        t = time.time()
        self.store.mkdir(parents=True, exist_ok=True)
        trace = self.store / f"{name}.reads"
        trace.unlink(missing_ok=True)
        real = self.root.resolve()      # the processes' own paths are resolved ones
        env = dict(os.environ, UW_CHECK_READS=str(trace), UW_CHECK_ROOT=str(real),
                   UW_CHECK_WATCH=":".join(str(real / w) for w in WATCH),
                   PYTHONPATH=os.pathsep.join([str(TRACER)] + ([os.environ["PYTHONPATH"]]
                                                               if os.environ.get("PYTHONPATH") else [])))
        r = subprocess.run(["/bin/bash", "-c", self.command(name)], cwd=self.root, text=True,
                           capture_output=True, env=env)
        reads = sorted({line.split(" ", 1)[1] for line in trace.read_text().splitlines()}) \
            if trace.exists() else []
        extra = self.undeclared(name, reads)
        ok = r.returncode == 0 and not extra
        log = self.store / f"{name}.log"
        log.write_text(r.stdout + r.stderr + "".join(f"CHECKS FAIL: {name} read an undeclared input: {x}\n"
                                                   for x in extra))
        # Stamped under the inputs seen before the run: an input the check itself rewrites
        # leaves it stale, never falsely green.
        (self.store / f"{name}.json").write_text(json.dumps(
            {"inputs": d, "ok": ok, "seconds": round(time.time() - t, 1), "when": int(t)}))
        return ok

    def select(self, names: list[str], tier: int | None) -> list[str]:
        for n in names:
            if n not in self.rows:
                raise SystemExit(f"CHECKS FAIL: no check {n} in the registry")
        out = names or list(self.rows)
        return [n for n in out if tier is None or int(self.rows[n]["tier"]) <= tier]


def jobs() -> int:
    return max(1, int(os.environ.get("UW_JOBS") or (os.cpu_count() or 3) // 3))


def main(argv: list[str] | None = None, reg: Registry | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--tier", type=int)
    r = sub.add_parser("run")
    r.add_argument("names", nargs="*")
    r.add_argument("--tier", type=int)
    r.add_argument("--fresh", action="store_true")
    a = sub.add_parser("audit")
    a.add_argument("--sample", type=int, default=3)
    a.add_argument("--seed", type=int)
    args = ap.parse_args(argv)
    reg = reg or Registry()

    if args.cmd == "status":
        names = reg.select([], args.tier)
        counts: dict[str, int] = {}
        for n in names:
            st, d = reg.state(n)
            counts[st] = counts.get(st, 0) + 1
            print(f"{st:6} {n:32} tier {reg.rows[n]['tier']}  {d[:12]}")
        print("STATUS " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f" of {len(names)}")
        return 0

    if args.cmd == "run":
        names = reg.select(args.names, args.tier)
        todo = [n for n in names if args.fresh or reg.state(n)[0] != "green"]
        for n in names:
            if n not in todo:
                print(f"green  {n} (stored)")
        # serial checks (the column `serial`: plants that edit shared state, such as the
        # DOSBox-X tree) run alone after the others
        alone = [n for n in todo if reg.rows[n].get("serial")]
        together = [n for n in todo if n not in alone]
        with ThreadPoolExecutor(jobs()) as pool:
            results = dict(zip(together, pool.map(reg.run, together)))
        results.update({n: reg.run(n) for n in alone})
        for n in todo:
            print(f"{'ok   ' if results[n] else 'FAIL '} {n}" + ("" if results[n] else f" ({reg.store / (n + '.log')})"))
        bad = [n for n in todo if not results[n]]
        print(f"CHECKS {'PASS' if not bad else 'FAIL'}: {len(todo)} run, {len(names) - len(todo)} stored green"
              + (f", {len(bad)} failed" if bad else ""))
        return 1 if bad else 0

    green = [n for n in reg.rows if reg.state(n)[0] == "green"]
    if not green:
        print("AUDIT FAIL: no stamped green check to audit")
        return 1
    rng = random.Random(args.seed)
    sample = rng.sample(green, min(args.sample, len(green)))
    alone = [n for n in sample if reg.rows[n].get("serial")]
    with ThreadPoolExecutor(jobs()) as pool:
        again = dict(zip([n for n in sample if n not in alone],
                         pool.map(reg.run, [n for n in sample if n not in alone])))
    again.update({n: reg.run(n) for n in alone})
    bad = [n for n in sample if not again[n]]
    for n in sample:
        print(f"{'agrees  ' if again[n] else 'DISAGREES'} {n}")
    print(f"AUDIT {'PASS' if not bad else 'FAIL'}: {len(sample)} re-run"
          + (f"; stamped green but now failing: {', '.join(bad)} (an undeclared input)" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
