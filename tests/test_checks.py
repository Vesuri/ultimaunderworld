#!/usr/bin/env python3
"""tools/checks.py's contract, on a synthetic registry in a scratch directory (make t-checks).

  1. a run stores green; a second run reuses it (nothing re-run);
  2. plant: changing a declared input makes the check stale, and its run is red;
  3. plant: changing an undeclared input leaves the check green (the runner cannot see
     it), and the stamp audit re-runs it and fails: the control for a missing
     declaration;
  4. control: the audit of honest checks passes;
  5. plant: an input glob that matches nothing is an error, not an empty declaration;
  6. tests/checks.csv lists exactly the checks the Makefile runs (make print-checks);
  7. plants: a run that reads an annotation it does not declare, or generated code without
     declaring every annotation (opened, or named to a subprocess), is red; controls green;
  8. build/gen's freshness for a declared generated file: current after make gen; plant: a
     changed inputs digest makes it stale.
"""

from __future__ import annotations

import contextlib
import csv
import io
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import checks  # noqa: E402


def call(reg, *argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            rc = checks.main(list(argv), reg)
        except SystemExit as e:
            rc, _ = 2, out.write(str(e))
    return rc, out.getvalue()


def main() -> int:
    bad = []
    with tempfile.TemporaryDirectory(prefix="uw-checks-") as d:
        root = Path(d)
        (root / "tests").mkdir()
        for f in ("a.txt", "b.txt", "hidden.txt", "shared.txt"):
            (root / f).write_text("good\n")
        (root / "tests/check-groups.csv").write_text("group,inputs\nshared,shared.txt\n")
        (root / "tests/checks.csv").write_text(
            "name,tier,inputs,command\n"
            'honest,1,a.txt @shared,test "$(cat a.txt)" = good\n'
            'leaky,1,b.txt,test "$(cat hidden.txt)" = good\n'
            'other,0,@shared,test "$(cat shared.txt)" = good\n')
        reg = lambda: checks.Registry(root)   # noqa: E731

        rc, out = call(reg(), "run")
        if rc or out.count("ok") != 3:
            bad.append(f"first run: rc {rc}: {out}")
        rc, out = call(reg(), "run")
        if rc or "3 stored green" not in out:
            bad.append(f"second run re-ran a green check: {out}")
        rc, out = call(reg(), "audit", "--sample", "3", "--seed", "1")
        if rc:
            bad.append(f"control: the audit of honest checks failed: {out}")

        (root / "a.txt").write_text("changed\n")
        st, _ = reg().state("honest")
        if st != "stale":
            bad.append(f"plant declared input: honest is {st}, not stale")
        rc, out = call(reg(), "run", "honest")
        if rc == 0 or reg().state("honest")[0] != "red":
            bad.append(f"plant declared input: the run did not fail red: {out}")
        (root / "a.txt").write_text("good\n")
        call(reg(), "run", "honest")

        (root / "shared.txt").write_text("changed\n")
        if {reg().state(n)[0] for n in ("honest", "other")} != {"stale"}:
            bad.append("plant group input: a check of the group did not go stale")
        (root / "shared.txt").write_text("good\n")

        (root / "hidden.txt").write_text("changed\n")
        st, _ = reg().state("leaky")
        if st != "green":
            bad.append(f"undeclared input: leaky is {st}; the runner should not see it")
        rc, out = call(reg(), "audit", "--sample", "3", "--seed", "1")
        if rc == 0 or "leaky" not in out:
            bad.append(f"plant undeclared input: the stamp audit passed: {out}")

        # 7. the read log: an annotation read but not declared fails the run red, and so
        # does generated code read by a check that does not declare every annotation
        # (through a Python open and through a subprocess argument); the controls declare
        # what they read
        (root / "annotations").mkdir()
        (root / "build/gen").mkdir(parents=True)
        for f in ("annotations/one.csv", "annotations/two.csv", "build/gen/UW.EXE.s"):
            (root / f).write_text("x\n")
        py = "python3 -c 'open(\"{}\").read()'"
        with (root / "tests/checks.csv").open("w", newline="") as f:
            csv.writer(f).writerows([
                ("name", "tier", "inputs", "command"),
                ("ann-declared", 1, "annotations/one.csv", py.format("annotations/one.csv")),
                ("ann-undeclared", 1, "annotations/one.csv", py.format("annotations/two.csv")),
                ("gen-declared", 1, "annotations/*.csv", py.format("build/gen/UW.EXE.s")),
                ("gen-undeclared", 1, "annotations/one.csv", py.format("build/gen/UW.EXE.s")),
                ("gen-argument", 1, "annotations/one.csv",
                 "python3 -c 'import subprocess; subprocess.run([\"true\", \"-Ibuild/gen\"], check=True)'")])
        rc, out = call(reg(), "run")
        for n, want in (("ann-declared", "green"), ("ann-undeclared", "red"), ("gen-declared", "green"),
                        ("gen-undeclared", "red"), ("gen-argument", "red")):
            st = reg().state(n)[0]
            if st != want:
                bad.append(f"{'control' if want == 'green' else 'plant'} read log: {n} is {st}, not {want}")
        log = (root / "tmp/checks/ann-undeclared.log").read_text()
        if "undeclared input: annotations/two.csv" not in log:
            bad.append(f"plant read log: the failure does not name the file: {log!r}")

        (root / "tests/checks.csv").write_text("name,tier,inputs,command\nempty,0,nothing/*.c,true\n")
        rc, out = call(reg(), "status")
        if rc == 0 or "matches no file" not in out:
            bad.append(f"plant empty glob: status accepted it: {out}")
    # 8. build/gen's freshness (a declared generated file's digest carries it): the real
    # tree is current after make gen; plant: a generator whose inputs digest differs
    if (checks.REPO / "build/gen/UW.EXE.s").exists():
        if not checks.Registry().gen_fresh():
            bad.append("control: build/gen is not current for its inputs (run make gen first)")
        sys.path.insert(0, str(checks.REPO))
        from translator import gen
        real, gen.inputs_digest = gen.inputs_digest, lambda m: "planted"
        try:
            if checks.Registry().gen_fresh():
                bad.append("plant gen freshness: a changed inputs digest left build/gen fresh")
        finally:
            gen.inputs_digest = real
    # 6. the registry lists every check the Makefile runs, and only those
    import subprocess
    made = subprocess.run(["make", "-s", "print-checks"], cwd=checks.REPO, text=True,
                          capture_output=True).stdout.split()
    made = {t.removeprefix("t-") for t in made}
    listed = set(checks.Registry().rows)
    if made != listed:
        bad.append(f"registry against the Makefile: missing {sorted(made - listed)}, "
                   f"extra {sorted(listed - made)}")
    for b in bad:
        print(b)
    print("CHECKS RUNNER " + ("PASS" if not bad else f"FAIL: {len(bad)}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
