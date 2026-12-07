#!/usr/bin/env python3
"""Run the milestones of reference/milestones.csv and check their signals and pins.

Adapted from X-Wing tools/reference.py at 4094375555199d2183f457e410e6b9f714951c4c
(itself from Secret Weapons of the Luftwaffe's). Each milestone is one tools/pc_run.py run
with --services, named <base>-<milestone> under ref/dosbox/runs. Its keys are those of the
milestone named in `after` (recursively) followed by its own. Keys and snapshot triggers
are MODULE+HEX[#N] visit counts; the alias `menu` stands for UW.EXE+20A8A, the mouse poll
(INT 33h AX=0Bh, motion) of the front end and the game. Mouse moves are mx/my in mickeys (2 a pixel
horizontally, 1 vertically), buttons mb0..mb7 (docs/source-inventory.md). Snapshots
(space-separated, taken in order after the key script) are named <milestone>-0, -1, ...;
the run ends at the last. A milestone whose `seed` names a save writer, or whose `after`
chain has one, starts with that writer's kept saves in C:\\UW (tools/seeds.py); it runs
after the writer when both are in one invocation, and the writer's saves are kept once
its run passes. A milestone's `speech`, when set, is the run copy's speech device
(DATA\\UW.CFG; 0: none, the introduction's captions drawn instead).

Checks per milestone:
- the run reached its last snapshot (exit status 0);
- the listed modules are resident and the BIOS video mode is as listed at the last;
- consecutive snapshots differ in RAM (the program advances; a still screen keeps its
  VRAM, so VRAM is not required to change);
- every software interrupt raised by module code has an svc event, and all but those
  still pending at the end have their svc_ret. INT 3Fh is left out: it is the VROOMM
  overlay trap, which never returns through IRET (the manager patches the stub and jumps
  on, MEASURED: every other vector balances);
- the image proof at the last snapshot (tools/load_image.py): every byte of the root
  UW.EXE, of each VROOMM overlay wherever VROOMM moved it or brought it back from its EMS
  cache, and of each loaded driver equals the loader model or has a CPU writer;
- the last snapshot's RAM, VRAM (graphics modes only: a text screen holds DOSBox-X's own
  messages, which name the host run directory) and DAC, and each file in `files` as the
  game left it in C:\\UW, equal their pins in manifest/milestones.sha256
  (`--print-manifest` prints them instead). Equal pins in separate invocations prove the
  runs repeat byte-exactly;
- the scene at the last snapshot (tools/scenes.py, reference/scenes.csv): where the player
  stands and that it is alive, or a timing-free frame held to its VRAM pin. It holds under
  `--print-manifest` too, so a re-record cannot accept a run that ends somewhere else.

The instruction count is reported only.

`--host` records host references for host lockstep (gate 5, tests/host_run.py): runs named
host-<time>-<id>-<milestone>, with hardware interrupts taken only at the translator's poll
points (build/gen/poll-points.csv, whose digest the run's summary records), the PIT, 3DAh
and DSP status reads that host lockstep replays (`pc_run.py --replay-ports`), DOSBox-X's
REP slices at poll points (`--rep-chunks`) and the DSP and DMA log (`--opl`, sound.csv).
The poll gate moves the timing, so these runs are not held to the pins; every other check
stands, the scene included. After Wing Commander 2's tools/reference.py `--host` (bd4f356).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import load_image
import scenes
import seeds

REPO = Path(__file__).resolve().parent.parent
TABLE = REPO / 'reference/milestones.csv'
PINS = REPO / 'manifest/milestones.sha256'
# Saves the owner supplies as seeds (reference/seeds.csv rows named owner-*, kept under
# ref/saves/<name>/SAVEn, never committed): pinned here, apart from the milestones' own
# pins, which a re-record (--print-manifest) regenerates.
OWNER_PINS = REPO / 'manifest/owner-saves.sha256'
SITES = {'menu': 'UW.EXE+20a8a'}
PENDING_MAX = 4
COUNTS = False       # --counts: pc_run.py --counts for every run
OPL = False          # --opl: pc_run.py --opl (trace/opl.csv, the OPL writes) for every run
HOST = False         # --host: host references (the module text)
POLLS = REPO / 'build/gen/poll-points.csv'


DGROUP_LINK = 0x5C0F  # DGROUP's link paragraph (the startup's DS, MEASURED: 6431h at load 822h)


def dgroup(trace: Path) -> int:
    """The linear address of DGROUP in a run: its load segment (summary.txt) plus the link
    paragraph. The load segment follows the environment's size: 822h without a Sound Blaster,
    824h with one (DOSBox-X adds BLASTER; MEASURED, docs/drivers.md)."""
    for line in (trace / 'summary.txt').read_text().split():
        if line.startswith('load_seg='):
            return (int(line.split('=')[1], 16) + DGROUP_LINK) * 16
    raise SystemExit(f'{trace}: no load_seg in summary.txt')


def site(token: str) -> str:
    for alias, target in SITES.items():
        if token == alias or token.startswith(alias + '#'):
            return target + token[len(alias):]
    return token


def keys(rows: dict[str, dict], name: str) -> list[str]:
    m = rows[name]
    before = keys(rows, m['after']) if m['after'] else []
    own = []
    for token in m['keys'].split():
        trigger, key = token.rsplit('=', 1)
        own.append(f'{site(trigger)}={key}')
    return before + own


def writers(rows: dict[str, dict], name: str) -> list[str]:
    """The save writers a milestone's run needs: its own seed and its `after` chain's."""
    m = rows[name]
    before = writers(rows, m['after']) if m['after'] else []
    return before + [w for w in m['seed'].split() if w not in before]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resident(path: Path) -> set[str]:
    with path.open() as f:
        return {r['module'] for r in csv.DictReader(f)}


def service_balance(trace: Path) -> tuple[int, int]:
    counts = subprocess.run(
        f'gzip -dc "{trace / "events.csv.gz"}" | cut -d, -f2,5 | grep -E "^svc(_ret)?," | '
        "grep -v ',3f ' | cut -d, -f1 | sort | uniq -c",
        shell=True, capture_output=True, text=True, check=True).stdout.split()
    got = dict(zip(counts[1::2], map(int, counts[0::2])))
    return got.get('svc', 0), got.get('svc_ret', 0)


def run(base: str, rows: dict[str, dict], name: str, pins: dict[str, str],
        scene: dict | None = None, held: dict[str, str] | None = None) -> tuple[list[str], dict[str, str], Path]:
    m = rows[name]
    trace = REPO / 'ref/dosbox/runs' / f'{base}-{name}' / 'trace'
    try:
        saved = [p for w in writers(rows, name) for p in seeds.pinned(w, pins)]
    except SystemExit as e:
        return [str(e)], {}, trace
    triggers = [site(t) for t in m['snapshots'].split()]
    names = [f'{name}-{i}' for i in range(len(triggers))]
    run_name = f'{base}-{name}'
    cmd = [sys.executable, str(REPO / 'tools/pc_run.py'), run_name, '--services',
           '--time-limit', m['time_limit'],
           '--snapshots', ','.join(f'{n}@{t}' for n, t in zip(names, triggers)),
           '--exit-after', names[-1], '--keys', ','.join(keys(rows, name))]
    for path in saved:
        cmd += ['--seed', str(path)]
    if m.get('speech'):
        cmd += ['--speech', m['speech']]
    if COUNTS:
        cmd.append('--counts')
    if OPL and not HOST:
        cmd.append('--opl')
    if HOST:
        cmd += ['--polls', str(POLLS), '--replay-ports', '--rep-chunks', '--opl']
    status = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT).returncode
    if status != 0:
        return [f'run status {status}'], {}, trace
    snaps = [trace / f'snap-{n}' for n in names]
    problems = []
    last = snaps[-1]
    missing = set(m['resident'].split()) - resident(last / 'residency.csv')
    if missing:
        problems.append(f"not resident: {' '.join(sorted(missing))}")
    regs = dict(kv.split('=') for kv in (last / 'regs.txt').read_text().split())
    if m['vga_mode'] and int(regs['vga_mode'], 16) != int(m['vga_mode'], 16):
        problems.append(f"vga mode {regs['vga_mode']}")
    for a, b in zip(snaps, snaps[1:]):
        if (a / 'ram.bin').read_bytes() == (b / 'ram.bin').read_bytes():
            problems.append(f'{b.name} RAM did not advance')
    svc, ret = service_balance(trace)
    if (not svc and int(regs['icount']) > 1) or not 0 <= svc - ret <= PENDING_MAX:
        problems.append(f'services: {svc} svc, {ret} svc_ret')
    proved, report = load_image.prove(last)
    if not proved:
        problems.append('image proof: ' + next((l.strip() for l in report if 'unexplained' in l),
                                               report[-1]))
    actual = {f'{name}/ram': sha((last / 'ram.bin').read_bytes())}
    if int(regs['vga_mode'], 16) != 3:  # text screens hold DOSBox-X's messages with host paths
        actual[f'{name}/vram'] = sha((last / 'vram.bin').read_bytes())
    actual[f'{name}/dac'] = sha((last / 'dac.bin').read_bytes())
    for f in m['files'].split():
        path = trace.parent / 'c/UW' / f
        actual[f'{name}/{f}'] = sha(path.read_bytes()) if path.exists() else 'missing'
    if scene:
        problems += scenes.check(scene, (last / 'ram.bin').read_bytes(), dgroup(trace),
                                 actual.get(f'{name}/vram'), (held or {}).get(f'{name}/vram'))
    print(f"{name:22} icount={regs['icount']} svc={svc} {report[-1]}", flush=True)
    return problems, actual, last


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('only', nargs='*', help='milestones to run (default: all)')
    ap.add_argument('--name', help='run name base (default: ms-<time>-<id>)')
    ap.add_argument('--jobs', type=int, default=int(os.environ.get('UW_JOBS', 6)),
                    help='runs at once (default UW_JOBS, else 6: a third of 18 cores, AGENTS.md)')
    ap.add_argument('--print-manifest', action='store_true')
    ap.add_argument('--pins', type=Path, default=PINS, help='pin manifest (a plant passes a changed copy)')
    ap.add_argument('--owner-pins', type=Path, default=OWNER_PINS, help='the owner saves\' pins (a plant passes a changed copy)')
    ap.add_argument('--scenes', type=Path, default=scenes.TABLE,
                    help='scene table (a plant passes a changed copy)')
    ap.add_argument('--shots', action='store_true', help='also write each snapshot as PNG')
    ap.add_argument('--host', action='store_true',
                    help='host references: poll-gated runs host-<time>-<id>-<milestone> (module text)')
    ap.add_argument('--counts', action='store_true',
                    help='also write per-byte execution counts (trace/counts-<module>.bin; S7j)')
    ap.add_argument('--opl', action='store_true',
                    help="also log the OPL's register writes and the DSP and DMA (trace/opl.csv, "
                         'sound.csv; S11c), the pins still checked')
    args = ap.parse_args()
    global COUNTS, HOST, OPL
    COUNTS, HOST, OPL = args.counts, args.host, args.opl
    if HOST and (args.print_manifest or args.name):
        ap.error('--host takes neither --print-manifest nor --name')
    if HOST and not POLLS.exists():
        ap.error('--host needs build/gen/poll-points.csv (make gen)')
    with TABLE.open() as f:
        rows = {r['name']: r for r in csv.DictReader(f)}
    names = args.only or list(rows)
    unknown = [n for n in names if n not in rows]
    if unknown:
        ap.error('unknown milestones: ' + ' '.join(unknown))
    base = args.name or ('host-' if HOST else 'ms-') + time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:6]
    pins = {}
    for path in (args.pins, args.owner_pins):
        if path.exists():
            for line in path.read_text().splitlines():
                digest, key = line.split(None, 1)
                pins[key] = digest
    expected = dict(pins)  # what a seed must equal: the pins, or this invocation's output
    table = scenes.load(args.scenes)
    results = {}
    pending = list(names)
    with ThreadPoolExecutor(args.jobs) as ex:
        while pending:
            wave = [n for n in pending if not set(writers(rows, n)) & set(pending)]
            if not wave:
                ap.error('seed cycle among: ' + ' '.join(pending))
            for name, (problems, actual, last) in zip(wave, ex.map(lambda n: run(base, rows, n, expected, table.get(n), pins), wave)):
                for key, digest in actual.items():
                    if not args.print_manifest and not HOST and pins.get(key) != digest:
                        problems.append(f'{key.split("/", 1)[1]} differs from its pin')
                if args.print_manifest:
                    expected.update(actual)
                if actual and not problems and not HOST and seeds.saves(name):
                    seeds.keep(name, last.parent.parent / 'c/UW')
                results[name] = problems, actual, last
            pending = [n for n in pending if n not in wave]
    failed = False
    lines = []
    for name in names:
        problems, actual, last = results[name]
        if args.shots and actual:
            for snap in sorted(last.parent.glob(f'snap-{name}-*')):
                subprocess.run([sys.executable, str(REPO / 'tools/snap_png.py'), str(snap)], check=True)
                print(f'{name:22} shot {(snap / "frame.png").relative_to(REPO)}')
        lines += [f'{digest}  {key}' for key, digest in actual.items()]
        failed |= bool(problems)
        print(f"{name:22} {'FAIL ' + '; '.join(problems) if problems else 'ok'}", flush=True)
    if args.print_manifest:
        print('\n'.join(lines))
    print(f"MILESTONES {'FAIL' if failed else 'PASS'}: {len(names)} in ref/dosbox/runs/{base}-*")
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
