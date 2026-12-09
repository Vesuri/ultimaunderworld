#!/usr/bin/env python3
# Copied from Wing Commander 2 tools/ab_runs.py at bd4f356 (manifest/references.tsv).
"""Paired measurement runs of frozen build arms (docs/speed-plan.md §3-4).

  ab_runs.py freeze ARM
  ab_runs.py bench  SESSION ARM... [--runs 3] [--ram SHA256]
  ab_runs.py frames SESSION ARM... [--runs 3] [--count LABEL]
  ab_runs.py flyby  SESSION ARM... [--runs 1] [--keep]
  ab_runs.py meter  SESSION ARM... [--runs 3]
  ab_runs.py turn   SESSION ARM... [--runs 3]

An arm is a directory frozen from the current build by `freeze`: gen/
(build/gen), uw.elf (build/host), amiga/Uw.elf and amiga/Uw.exe
(amiga/out) and, when built (`make amiga-sync`), amiga-sync/ (build/amiga-sync/
out: the sync image the bench runs, docs/irq-plan.md I8; an arm without it,
from before I8, polls in its production image). Build each arm's commit, then
freeze it; never measure a live build directory.

Runs interleave the arms (run 1 of every arm, then run 2, ...) on the cycle-exact
68030 (AMIGA_CPU=68030, the a1200-030 preset; never the 68020 preset, owner
2026-12-03), each FS-UAE on its own port.
Results go to SESSION/<arm>/<kind>-<n>/ and SESSION/<kind>-summary.json;
an existing run directory is never overwritten. The first command records
the measurement tools' fingerprints in SESSION/tools.json; every later run
checks them before and after, so one session never mixes tool versions.
Captures are deleted once reported (flyby: --keep retains them).

bench   amiga/bench_frames.gdb: frames 4-11 line sums, RAM hash at frame 12
        (all runs must agree, or equal --ram), profile_report of the window.
frames  amiga/perf_frames.gdb: frames 4-11 field intervals, median ms,
        profile_report (with --count) of the 100-field window.
flyby   amiga/perf_flyby.gdb: frames 0-11 fields, five 100-field captures,
        profile_tree report and JSON, profile_report of each capture.
meter   tools/cost_meter.py on the arm's host ELF and gen.
turn    amiga/perf_turn.gdb on the production image with amiga/perf_turn.keys: the
        owner's save (ref/saves/owner-past-locked-door/SAVE2, checked against
        manifest/owner-saves.sha256) loaded from the menu, the pointer on the view, two
        500-field windows from an absolute field (the music plays in field time from
        the start, so every arm hears the same passage), the left button held for 490
        of each (turning); per window the fields,
        frames shown, the 3D view's copies (UW.EXE+0145D), I/O windows and files
        opened. The figure is the copies per window. An arm that reaches the first
        mark late fails.
Claims: speed-plan §3-4 (ranges must not overlap for a frame-rate claim).
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
AMIGA = ROOT / "amiga"
SHARE = Path.home() / ".local/share/amiga"
TOOLS = ("m68k-amiga-elf-gdb", "m68k-amiga-elf-objdump", "m68k-amiga-elf-ld")
FILES = (SHARE / "env.sh", SHARE / "fsuae_common.sh", AMIGA / "debug.sh",
         AMIGA / "bench_frames.gdb", AMIGA / "perf_frames.gdb", AMIGA / "perf_flyby.gdb",
         AMIGA / "perf_turn.gdb", AMIGA / "perf_turn.keys",
         ROOT / "manifest/owner-saves.sha256",
         ROOT / "tools/profile_report.py", ROOT / "tools/profile_tree.py",
         ROOT / "tools/cost_meter.py", ROOT / "tools/cost_model.json")


def fingerprints():
    emulator = os.environ.get("FSUAE") or "fs-uae"     # amiga/env.sh selects it
    paths = [Path(shutil.which(t) or t) for t in (emulator, *TOOLS)] + list(FILES) + [AMIGA / "env.sh"]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        sys.exit(f"measurement tools missing: {missing} (source amiga/env.sh)")
    return {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def check_tools(session):
    path = session / "tools.json"
    now = fingerprints()
    if not path.exists():
        session.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(now, indent=2) + "\n")
    elif json.loads(path.read_text()) != now:
        sys.exit("measurement tools changed during the session; keep its results, start a new session")


def freeze(arm):
    arm = Path(arm)
    if arm.exists():
        sys.exit(f"{arm} exists; freeze into a new directory")
    (arm / "amiga").mkdir(parents=True)
    shutil.copytree(ROOT / "build/gen", arm / "gen")
    shutil.copy2(ROOT / "build/host/uw.elf", arm / "uw.elf")
    sync = ROOT / "build/amiga-sync/out"
    for name in ("Uw.elf", "Uw.exe"):
        shutil.copy2(AMIGA / "out" / name, arm / "amiga" / name)
        if sync.is_dir():
            (arm / "amiga-sync").mkdir(exist_ok=True)
            shutil.copy2(sync / name, arm / "amiga-sync" / name)
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True).stdout
    sums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (arm / "uw.elf", *sorted(arm.glob("amiga*/Uw.*")))}
    (arm / "arm.json").write_text(json.dumps(dict(head=head, dirty=bool(dirty), sha256=sums), indent=2) + "\n")
    print(f"froze {arm} at {head}{' (dirty tree)' if dirty else ''}")


def run_dir(session, arm, kind, n):
    d = session / Path(arm).name / f"{kind}-{n}"
    if (d / "run.log").exists():
        sys.exit(f"{d} already measured; never overwrite a measurement")
    d.mkdir(parents=True, exist_ok=True)
    return d


def fsuae(session, arm, d, fixture, replace, args="", image="amiga"):
    """Run one gdb fixture on the arm's Amiga build (image: amiga, or amiga-sync
    with a fallback to amiga before I8); output paths moved into d."""
    check_tools(session)
    rel = os.path.relpath(d, AMIGA)
    text = fixture.read_text()
    for old, new in replace.items():
        if old not in text:
            sys.exit(f"{fixture}: output path {old} not found")
        text = text.replace(old, f"{rel}/{new}")
    (d / "fixture.gdb").write_text(text)
    env = {k: v for k, v in os.environ.items() if k not in ("AMIGA_CPU", "AMIGA_SETUP", "CPU")}
    env["AMIGA_CPU"] = "68030"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    arm = Path(arm).resolve()
    if not (arm / image).is_dir():
        image = "amiga"
    env.update(UW_ARGS=args, UW_ELF=str(arm / image / "Uw.elf"), FSUAE_RUN=f"{rel}/uae",
               DEBUG_PORT=str(port), FSUAE_PORT_PINNED="1", FSUAE_CLAIM_STRICT="1")
    # UW: a run whose debugger never attaches (FS-UAE's stub silent, seen twice
    # 2026-12-06), or that outlives RUN_LIMIT, is killed by its recorded pid and
    # run again; the failed attempt's directory is kept beside it, never measured.
    for attempt in range(1, ATTEMPTS + 1):
        if attempt > 1:
            d.mkdir(parents=True)
            (d / "fixture.gdb").write_text(text)
        why = attempt_run(d, env, arm / image / "Uw.exe")
        if why is None:
            break
        failed = d.with_name(f"{d.name}.failed-{attempt}")
        d.rename(failed)
        print(f"{d}: {why}; attempt {attempt} kept in {failed.name}", file=sys.stderr, flush=True)
    else:
        sys.exit(f"{d}: {ATTEMPTS} attempts failed")
    shutil.rmtree(d / "uae", ignore_errors=True)
    check_tools(session)
    return (d / "run.log").read_text()


ATTEMPTS = 3
ATTACH_LIMIT = 180      # seconds until gdb's first stop (start.c's _start) is in run.log
RUN_LIMIT = int(os.environ.get("UW_RUN_LIMIT", "1200"))


def attempt_run(d, env, exe):
    """One debug.sh run into d/run.log: None when it ends, else why it was killed."""
    started = time.monotonic()
    with (d / "run.log").open("w") as log:
        proc = subprocess.Popen(["bash", str(AMIGA / "debug.sh"), "", str(d / "fixture.gdb"), str(exe)],
                                env=env, stdout=log, stderr=subprocess.STDOUT)
        why = None
        while proc.poll() is None:
            time.sleep(2)
            age = time.monotonic() - started
            if age > ATTACH_LIMIT and "_start ()" not in (d / "run.log").read_text(errors="replace"):
                why = f"gdb not attached after {ATTACH_LIMIT} s"
            elif age > RUN_LIMIT:
                why = f"still running after {RUN_LIMIT} s"
            if why:
                pidfile = d / "uae" / "fsuae.pid"
                subprocess.run(["bash", "-c", '. "$1"; fsuae_kill_recorded "$2" fs-uae',
                                "kill", str(SHARE / "fsuae_common.sh"), str(pidfile)])
                proc.wait()
                return why
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, "debug.sh")
    return None


def tool(script, *args, out=None):
    cmd = [sys.executable, str(ROOT / "tools" / script), *map(str, args)]
    if out is None:
        subprocess.run(cmd, check=True)
    else:
        with open(out, "w") as f:
            subprocess.run(cmd, stdout=f, check=True)


def profile(d, arm, capture, count=(), image="amiga"):
    extra = [x for c in count for x in ("--count", c)]
    if not (Path(arm) / image).is_dir():
        image = "amiga"
    tool("profile_report.py", capture, Path(arm) / image / "Uw.elf", "--entries", Path(arm) / "gen",
         *extra, out=d / "profile.txt")
    if not (d / "profile.txt").read_text().startswith("100 PAL fields"):
        sys.exit(f"{d}: incomplete capture")
    capture.unlink()


def spread(values):
    return dict(median=statistics.median(values), span=[min(values), max(values)])


def bench(a):
    out = {Path(arm).name: [] for arm in a.arms}
    for n in range(1, a.runs + 1):
        for arm in a.arms:
            d = run_dir(a.session, arm, "bench", n)
            log = fsuae(a.session, arm, d, AMIGA / "bench_frames.gdb",
                        {"../tmp/bench/ram.bin": "ram.bin", "../tmp/bench/frames.bin": "frames.bin"}, "BENCH",
                        "amiga-sync")
            profile(d, arm, d / "frames.bin", image="amiga-sync")
            pts = {int(k): int(f) * 312 + int(line) for k, f, line in
                   re.findall(r"^FRAME (\d+) field (\d+) line (\d+)$", log, re.M)}
            lines = [pts[k] - pts[k - 1] for k in range(4, 12)]
            ram = hashlib.sha256((d / "ram.bin").read_bytes()).hexdigest()
            row = dict(run=n, intervals=lines, sum=sum(lines), ram=ram)
            out[Path(arm).name].append(row)
            print(Path(arm).name, row, flush=True)
    hashes = {r["ram"] for rows in out.values() for r in rows}
    if len(hashes) != 1 or (a.ram and hashes != {a.ram}):
        sys.exit(f"final guest RAM differs: {sorted(hashes)}")
    return {k: dict(runs=v, **spread([r["sum"] for r in v])) for k, v in out.items()}


def frames(a):
    out = {Path(arm).name: [] for arm in a.arms}
    for n in range(1, a.runs + 1):
        for arm in a.arms:
            d = run_dir(a.session, arm, "frames", n)
            log = fsuae(a.session, arm, d, AMIGA / "perf_frames.gdb", {"../tmp/prof/frames.bin": "frames.bin"})
            profile(d, arm, d / "frames.bin", a.count)
            pts = {int(k): int(f) for k, f in re.findall(r"^FRAME (\d+) field (\d+)$", log, re.M)}
            fields = [pts[k] - pts[k - 1] for k in range(4, 12)]
            row = dict(run=n, fields=fields, median_ms=20 * statistics.median(fields))
            out[Path(arm).name].append(row)
            print(Path(arm).name, row, flush=True)
    return {k: dict(runs=v, **spread([r["median_ms"] for r in v])) for k, v in out.items()}


def flyby(a):
    out = {Path(arm).name: [] for arm in a.arms}
    for n in range(1, a.runs + 1):
        for arm in a.arms:
            d = run_dir(a.session, arm, "flyby", n)
            files = {f"../tmp/prof/flyby-%d.{x}": f"flyby-%d.{x}" for x in ("bin", "vram", "dac")}
            log = fsuae(a.session, arm, d, AMIGA / "perf_flyby.gdb", files)
            caps = [d / f"flyby-{k}.bin" for k in range(5)]
            tool("profile_tree.py", Path(arm) / "amiga/Uw.elf", *caps, "--gen", Path(arm) / "gen",
                 "--json", d / "tree.json", out=d / "tree.txt")
            for k, c in enumerate(caps):
                tool("profile_report.py", c, Path(arm) / "amiga/Uw.elf", "--entries", Path(arm) / "gen",
                     out=d / f"profile-{k}.txt")
                if not a.keep:
                    c.unlink()
            tree = json.loads((d / "tree.json").read_text())
            windows = [int(f) for f in re.findall(r"^WINDOW \d+ field (\d+)$", log, re.M)]
            row = dict(run=n, fields=tree["fields"], frames=tree["frames"], window_fields=windows,
                       ms_per_frame=20 * tree["fields"] / max(tree["frames"], 1))
            out[Path(arm).name].append(row)
            print(Path(arm).name, row, flush=True)
    return out


SAVE = "owner-past-locked-door/SAVE2"


def owner_save():
    """The bench's save, each file equal to its pin (manifest/owner-saves.sha256)."""
    pins = {}
    for line in (ROOT / "manifest/owner-saves.sha256").read_text().splitlines():
        digest, key = line.split(None, 1)
        if key.startswith(SAVE + "/"):
            pins[key] = digest
    save = ROOT / "ref/saves" / SAVE
    if not pins:
        sys.exit(f"no pins for {SAVE} in manifest/owner-saves.sha256")
    files = {f"{SAVE}/{p.name}" for p in save.iterdir()} if save.is_dir() else set()
    if files != set(pins):
        sys.exit(f"{save}: its files differ from the pinned {sorted(pins)}")
    for key, digest in pins.items():
        if hashlib.sha256((ROOT / "ref/saves" / key).read_bytes()).hexdigest() != digest:
            sys.exit(f"ref/saves/{key} differs from its pin")
    return save


def turn(a):
    os.environ["UW_SAVES"] = str(owner_save())   # debug.sh puts it in the game directory
    keys = (AMIGA / "perf_turn.keys").read_text().strip()
    start = int(re.search(r",(\d+):shot,", keys).group(1))
    out = {Path(arm).name: [] for arm in a.arms}
    for n in range(1, a.runs + 1):
        for arm in a.arms:
            d = run_dir(a.session, arm, "turn", n)
            log = fsuae(a.session, arm, d, AMIGA / "perf_turn.gdb", {}, f"KEYS={keys}")
            shots = [dict(zip(("fields", "shown", "copies", "io", "opens"), map(int, m))) for m in
                     re.findall(r"^TURN_SHOT \d+ fields (\d+) shown (\d+) copies (\d+) io (\d+) opens (\d+)$",
                                log, re.M)]
            if "TURN_STOP" in log:
                sys.exit(f"{d}: the runtime stopped (run.log)")
            if len(shots) != 3:
                sys.exit(f"{d}: {len(shots)} of 3 marks reached (run.log)")
            if shots[0]["fields"] > start + 1:
                sys.exit(f"{d}: the first mark at field {shots[0]['fields']}, not {start}: the arm reached "
                         "its scene late; move the bench's start (amiga/perf_turn.keys) for every arm")
            windows = [{k: b[k] - s[k] for k in s} for s, b in zip(shots, shots[1:])]
            row = dict(run=n, windows=windows, copies=[w["copies"] for w in windows])
            out[Path(arm).name].append(row)
            print(Path(arm).name, row, flush=True)
    return {k: dict(runs=v, **{f"window{i + 1}": spread([r["copies"][i] for r in v]) for i in range(2)})
            for k, v in out.items()}


def meter(a):
    out = {Path(arm).name: [] for arm in a.arms}
    for n in range(1, a.runs + 1):
        for arm in a.arms:
            check_tools(a.session)
            path = a.session / Path(arm).name / f"meter-{n}.json"
            if path.exists():
                sys.exit(f"{path} already measured")
            path.parent.mkdir(parents=True, exist_ok=True)
            tool("cost_meter.py", "--elf", Path(arm) / "uw.elf", "--gen", Path(arm) / "gen", "--out", path)
            check_tools(a.session)
            out[Path(arm).name].append(str(path))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="kind", required=True)
    sub.add_parser("freeze").add_argument("arm")
    for kind, runs in (("bench", 3), ("frames", 3), ("flyby", 1), ("meter", 3), ("turn", 3)):
        p = sub.add_parser(kind)
        p.add_argument("session", type=Path)
        p.add_argument("arms", nargs="+")
        p.add_argument("--runs", type=int, default=runs)
        if kind == "bench":
            p.add_argument("--ram", help="required final RAM SHA-256")
        if kind == "frames":
            p.add_argument("--count", action="append", default=[], help="profile_report --count label")
        if kind == "flyby":
            p.add_argument("--keep", action="store_true", help="retain the captures (1 GB each)")
    a = ap.parse_args()
    if a.kind == "freeze":
        return freeze(a.arm)
    a.session = a.session.resolve()
    a.arms = [str(Path(arm).resolve()) for arm in a.arms]
    for arm in a.arms:
        need = [Path(arm) / p for p in ("gen", "uw.elf", "amiga/Uw.elf", "amiga/Uw.exe")]
        if not all(p.exists() for p in need):
            sys.exit(f"{arm}: not a frozen arm (ab_runs.py freeze)")
    result = dict(bench=bench, frames=frames, flyby=flyby, meter=meter, turn=turn)[a.kind](a)
    summary = a.session / f"{a.kind}-summary.json"
    n = 2
    while summary.exists():
        summary = a.session / f"{a.kind}-summary-{n}.json"
        n += 1
    summary.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: {x: y for x, y in v.items() if x != "runs"} if isinstance(v, dict) else v
                      for k, v in result.items()}))


if __name__ == "__main__":
    main()
