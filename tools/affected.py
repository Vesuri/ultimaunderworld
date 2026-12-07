#!/usr/bin/env python3
"""The checks a generated-code change needs (AGENTS.md, "verify the least that settles a
change"; make affected, make test-affected).

A host lockstep milestone that passed records its baseline (`record MILESTONE`, from the
Makefile's t-host-%): the hash of every guest label's generated text (build/gen/<module>.s,
each label's lines up to the next label of another guest offset) and the hash of the rest
of what the run reads (its tests/checks.csv inputs without the translator's sources and
annotations, plus the annotations tests/host_run.py and tests/rep_replay.py read at run
time and build/gen's other files).

`plan` compares the current build/gen and inputs with each baseline:
- the rest changed (or no baseline): the milestone runs;
- else the milestone runs if its host reference run executed a guest instruction whose
  label's text changed, and is skipped otherwise. DERIVED: the lockstep is deterministic
  in its inputs, and the host executes the reference's instructions, so a milestone that
  executes no changed label runs the same generated code as at its baseline; a changed
  label reached only on the host is reached through another changed label the reference
  executed, or the lockstep stops at the divergence.
The changed labels the corpus executed get the block differential (tests/m68k_blocks.py
--only, one run); changed labels nothing executed are listed as unchecked by execution.

  affected.py record MILESTONE
  affected.py plan [--make]    --make: print the make goals only (empty: nothing to run)
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
from checks import Registry  # noqa: E402
import uw_model as M  # noqa: E402

GEN = REPO / "build/gen"
STORE = REPO / "tmp/checks/affected"
TAG = {"R": "UW.EXE", "SB": "SBFM.ADV", "SD": "SBDIG.ADV"}   # translator/emit.py TAG
LABEL = re.compile(r"^(R|SB|SD)_([0-9A-F]{5})\w*:")
# what the translator's group contributes only through build/gen (the bodies compared
# here); every other declared input of a host check is part of the rest
GENERATED_ONLY = ("translator/", "tests/audit.csv", "annotations/")
# annotations the lockstep reads itself (tests/host_run.py image.rows, image.walk_forms and
# guard_forms; tests/rep_replay.py's diagnostic program)
RUN_TIME_ANNOTATIONS = ("flags.csv", "undefined-flags.csv", "dead-inputs.csv", "vga-sites.csv",
                        "hle.csv", "self-modifying.csv")
MILESTONES = ("m01-title", "m02-menu", "m03-chargen", "m04-character", "m05-level1",
              "m06-options", "m07-save", "m08-load", "m09-turn", "m43-resave", "m44-tab", "m45-bash")   # Makefile HOST_MILESTONES


def bodies(gen: Path | None = None) -> dict[str, str]:
    """'MODULE+OFFSET' -> SHA-256 of that guest label's generated lines (its own label
    and the auxiliary labels of the same offset, up to another offset's label; lines
    before the first label belong to no guest label and are part of the rest)."""
    gen, out = gen or GEN, {}
    for tag, mod in TAG.items():
        key, h = None, None
        for line in (gen / f"{mod}.s").read_text().splitlines():
            m = LABEL.match(line)
            if m and m.group(1) == tag:
                k = f"{mod}+{m.group(2)}"
                if k != key:
                    if key is not None:
                        out[key] = h.hexdigest()
                    key = k
                    h = hashlib.sha256(out.get(k, "").encode())   # a label seen again appends
            if h is not None:
                h.update(line.encode() + b"\n")
        if key is not None:
            out[key] = h.hexdigest()
    return out


def rest_files(milestone: str) -> list[Path]:
    reg = Registry()
    keep = [f for f in reg.files(f"host-{milestone}")
            if not (f.is_relative_to(REPO) and str(f.relative_to(REPO)).startswith(GENERATED_ONLY))]
    keep += [REPO / "annotations" / n for n in RUN_TIME_ANNOTATIONS]
    keep += [f for f in GEN.iterdir() if f.is_file() and not f.name.endswith((".s", ".ir"))
             or f.name in ("program.s", "support.s")]
    keep += [REPO / "tools/affected.py"]
    return sorted(set(keep))


def rest_digests(milestone: str) -> dict[str, str]:
    out = {}
    for f in rest_files(milestone):
        rel = f"build/gen/{f.name}" if f.parent == GEN else \
            str(f.relative_to(REPO)) if f.is_relative_to(REPO) else str(f)
        out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
    # module headers (the "; inputs"/"; body" lines and anything before the first label)
    for mod in TAG.values():
        head = []
        for line in (GEN / f"{mod}.s").read_text().splitlines():
            if LABEL.match(line):
                break
            if not line.startswith(("; inputs ", "; body ")):
                head.append(line)
        out[f"build/gen/{mod}.s (head)"] = hashlib.sha256("\n".join(head).encode()).hexdigest()
    return out


def host_trace(milestone: str) -> Path:
    """tests/host_run.py host_reference: the latest complete host reference run."""
    runs = sorted(p for p in M.RUNS.glob(f"host-*-{milestone}") if (p / "trace/exit.txt").is_file())
    if not runs:
        raise SystemExit(f"AFFECTED FAIL: no host reference for {milestone}")
    return runs[-1] / "trace"


def executed_in(trace: Path) -> dict[str, bytes]:
    return {f.name[len("executed-"):-len(".bin")]: f.read_bytes() for f in trace.glob("executed-*.bin")}


def ran(ex: dict[str, bytes], key: str) -> bool:
    mod, off = key.split("+")
    b = ex.get(mod, b"")
    o = int(off, 16)
    return o < len(b) and b[o] != 0


def record(milestone: str) -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    b = json.dumps(bodies(), sort_keys=True).encode()
    digest = hashlib.sha256(b).hexdigest()
    path = STORE / f"bodies-{digest[:16]}.json.gz"
    if not path.exists():
        path.write_bytes(gzip.compress(b))
    (STORE / f"host-{milestone}.json").write_text(json.dumps(
        {"bodies": path.name, "rest": rest_digests(milestone)}, indent=0, sort_keys=True))
    for old in STORE.glob("bodies-*.json.gz"):   # keep the ones a baseline names
        if old.name not in {json.loads(p.read_text())["bodies"] for p in STORE.glob("host-*.json")}:
            old.unlink()
    print(f"affected: baseline of {milestone} recorded")


def plan() -> dict:
    now = bodies()
    out = {"run": {}, "skip": [], "changed": [], "blocks": [], "unexecuted": []}
    base_cache: dict[str, dict] = {}
    changed_any: set[str] = set()
    for m in MILESTONES:
        p = STORE / f"host-{m}.json"
        if not p.exists():
            out["run"][m] = "no baseline"
            continue
        base = json.loads(p.read_text())
        # the labels first: their block differential runs whatever else changed
        if base["bodies"] not in base_cache:
            base_cache[base["bodies"]] = json.loads(gzip.decompress((STORE / base["bodies"]).read_bytes()))
        old = base_cache[base["bodies"]]
        changed = sorted(k for k in set(now) | set(old) if now.get(k) != old.get(k))
        changed_any.update(changed)
        rest = rest_digests(m)
        diff = sorted(k for k in set(rest) | set(base["rest"]) if rest.get(k) != base["rest"].get(k))
        if diff:
            out["run"][m] = "changed: " + " ".join(diff[:6]) + (" ..." if len(diff) > 6 else "")
            continue
        ex = executed_in(host_trace(m))
        hit = [k for k in changed if ran(ex, k)]
        if hit:
            out["run"][m] = f"{len(hit)} changed labels executed: " + " ".join(hit[:6]) + \
                (" ..." if len(hit) > 6 else "")
        else:
            out["skip"].append(m)
    if changed_any:
        corpus = M.executed(M.runs())
        out["changed"] = sorted(changed_any)
        for k in out["changed"]:
            mod, off = k.split("+")
            (out["blocks"] if int(off, 16) in corpus.get(mod, ()) else out["unexecuted"]).append(k)
    return out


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
    report(p, sys.stderr if a.make else sys.stdout)
    if a.make:
        goals = [f"t-host-{m}" for m in p["run"]]
        if p["blocks"]:
            goals.insert(0, "t-blocks-affected")
        print(" ".join(goals))
        (STORE / "blocks.txt").parent.mkdir(parents=True, exist_ok=True)
        (STORE / "blocks.txt").write_text(",".join(p["blocks"]))
        return 0
    return 0


def report(p: dict, f) -> None:
    for m, why in p["run"].items():
        print(f"run   host-{m}: {why}", file=f)
    for m in p["skip"]:
        print(f"skip  host-{m}: no changed label executed, the rest unchanged", file=f)
    print(f"changed labels: {len(p['changed'])}; block differential on the {len(p['blocks'])} "
          f"the corpus executed: {' '.join(p['blocks'][:20])}{' ...' if len(p['blocks']) > 20 else ''}",
          file=f)
    if p["unexecuted"]:
        print(f"unexecuted by every run (no execution check): {' '.join(p['unexecuted'])}", file=f)


if __name__ == "__main__":
    sys.exit(main())
