#!/usr/bin/env python3
"""The 3D view's frame cost at N and 2N cycles (open work S6, docs/feasibility.md).

Adapted from Wing Commander 2 tools/frame_time.py at bd4f356 (frame interval statistics from
a probe log); the run and the per-frame counts are UW's. Each run starts with the pinned
saves of --start (default m08-load, which loads m07-save; tools/seeds.py) and replays its
inputs with every visit count scaled by cycles/12000: the poll runs that much more often a second, and the doubled chain reaches
the same 3D view at 24000 cycles (MEASURED; the unscaled chain does not). Then the action:
`stand` keeps still, `turn` holds the left button at the view's left edge, so every frame
redraws.

The frame marker is UW.EXE+147D, inside the far routine that copies the view's chunky
buffer into the four VGA planes (MEASURED: in the 3D view it is the main VRAM writer, and
it runs once a frame). Snapshot a is taken at the --skip-th view copy after the inputs,
snapshot b --frames copies later; the window between them gives:
- the frame interval from the probe times of the last --frames copies (median, p10, p90);
- x86 instructions a frame from the snapshots' instruction counts (all code, interrupt
  handlers included);
- calls a frame of UW.EXE+1EC9B, the palette upload that spins on port 3DAh until
  vertical retrace (MEASURED), and its polls (three instructions each);
- INT 67h (EMS) and INT 2Fh (XMS probe) calls a frame by AX, from the service log.

Exit status 0 when every run reached its last snapshot with enough frames and its facing
(DS:7078h) changed across the window for `turn` and stayed for `stand`; a short or missing
window, or a view that did not do the action, is a failure, never a measurement.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import re
import statistics
import struct
import subprocess
import sys
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reference
import seeds
import uw_state

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / 'ref/dosbox/runs'
BASE_CYCLES = 12000
VIEW, PALETTE, RETRACE = 'UW.EXE+147d', 'UW.EXE+1ec9b', 'UW.EXE+1eca3'
POLL = reference.SITES['menu']
ACTIONS = {
    'stand': ['menu#1000=mx+0'],
    # absolute: clamp to the top left, then the view's left edge at turning height
    'turn': ['menu#1000=mx-1000', 'menu#10=my-1000', 'menu#10=mx+120', 'menu#10=my+90', 'menu#100=mb1'],
}
TURNS = {'stand': False, 'turn': True}  # whether the facing (DS:7078h) must change in the window
FACING = uw_state.FACING  # in DGROUP (reference.dgroup)


def scaled(tokens: list[str], factor: float) -> list[str]:
    return [re.sub(r'#(\d+)=', lambda m: f'#{max(1, round(int(m.group(1)) * factor))}=', t)
            for t in tokens]


def stats(v: list[float]) -> tuple[float, float, float]:
    v = sorted(v)
    return statistics.median(v), v[len(v) // 10], v[9 * len(v) // 10]


def measure(base: str, cycles: int, action: str, frames: int, skip: int,
            marker: str = VIEW, limit: int = 400, start: str = 'm08-load', turned: bool | None = None) -> dict:
    turned = TURNS[action] if turned is None else turned
    with reference.TABLE.open() as f:
        rows = {r['name']: r for r in csv.DictReader(f)}
    pins = dict(reversed(l.split(None, 1)) for l in reference.PINS.read_text().splitlines())
    factor = cycles / BASE_CYCLES
    own = [reference.site(t.rsplit('=', 1)[0]) + '=' + t.rsplit('=', 1)[1] for t in ACTIONS[action]]
    keys = scaled(reference.keys(rows, start) + own, factor)
    name = f'{base}-{action}-{cycles}'
    cmd = [sys.executable, str(REPO / 'tools/pc_run.py'), name, '--services', '--time-limit', str(limit),
           '--set', f'cpu cycles=fixed {cycles}',
           '--probes', f'{marker}:0=view,{PALETTE}:0=palette,{RETRACE}:0=retrace',
           '--snapshots', f'a@{marker}#{skip},b@{marker}#{frames}', '--exit-after', 'b',
           '--keys', ','.join(keys)]
    for path in [p for w in reference.writers(rows, start) for p in seeds.pinned(w, pins)]:
        cmd += ['--seed', str(path)]
    status = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT).returncode
    trace = RUNS / name / 'trace'
    out = {'name': name, 'cycles': cycles, 'action': action}
    if status != 0:
        out['error'] = f'run status {status}'
        return out
    icount = {s: int(dict(kv.split('=') for kv in (trace / f'snap-{s}/regs.txt').read_text().split())['icount'])
              for s in 'ab'}
    times: dict[str, list[float]] = {'view': [], 'palette': [], 'retrace': []}
    with (trace / 'probe.csv').open() as f:
        for r in csv.DictReader(f):
            times[r['name']].append(float(r['ms']))
    view = times['view'][-(frames + 1):]
    if len(view) < frames + 1:
        out['error'] = f'{len(view)} view copies'
        return out
    facing = [struct.unpack_from('<H', (trace / f'snap-{s}/ram.bin').read_bytes(),
                                 reference.dgroup(trace) + FACING)[0] for s in 'ab']
    if (facing[0] != facing[1]) != turned:
        out['error'] = f"facing {facing[0]:#06x} to {facing[1]:#06x}: the view {'did not turn' if turned else 'turned'}"
        return out
    t0, t1 = view[0], view[-1]
    interval = stats([b - a for a, b in zip(view, view[1:])])
    in_window = lambda v: sum(1 for t in v if t0 < t <= t1)
    services = Counter()
    with gzip.open(trace / 'events.csv.gz', 'rt') as f:
        for line in f:
            parts = line.split(',', 4)
            if parts[1] != 'svc' or not icount['a'] < int(parts[0]) <= icount['b']:
                continue
            m = re.match(r'(67|2f) ax=(\w{4})', parts[4])
            if m:
                services[f'INT {m.group(1).upper()}h AX={m.group(2).upper()}h'] += 1
    out.update(frames=frames, interval=interval, ms_per_frame=(t1 - t0) / frames,
               instructions=(icount['b'] - icount['a']) / frames,
               palette=in_window(times['palette']) / frames,
               retrace_polls=in_window(times['retrace']) / frames,
               services={k: v / frames for k, v in sorted(services.items())})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycles', type=int, nargs='+', default=[12000, 24000])
    ap.add_argument('--actions', nargs='+', choices=list(ACTIONS), default=list(ACTIONS))
    ap.add_argument('--frames', type=int, default=200)
    ap.add_argument('--skip', type=int, default=30, help='view copies after the inputs before the window')
    ap.add_argument('--name', help='run name base (default: s6-<time>-<id>)')
    ap.add_argument('--start', default='m08-load',
                    help='the milestone whose inputs (and seeds) lead into the 3D view')
    ap.add_argument('--marker', default=VIEW, help='frame marker MODULE+HEX (a plant passes another)')
    ap.add_argument('--time-limit', type=int, default=400, help='emulated seconds a run')
    ap.add_argument('--expect-turn', choices=['yes', 'no'],
                    help='override whether the facing must change (a plant passes the opposite)')
    args = ap.parse_args()
    base = args.name or 's6-' + time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:6]
    jobs = [(c, a) for a in args.actions for c in args.cycles]
    with ThreadPoolExecutor(len(jobs)) as ex:
        results = list(ex.map(lambda j: measure(base, j[0], j[1], args.frames, args.skip,
                                               args.marker, args.time_limit, args.start,
                                               None if args.expect_turn is None else args.expect_turn == 'yes'),
                                       jobs))
    failed = False
    for r in results:
        head = f"{r['action']:5} {r['cycles']:5} cycles"
        if 'error' in r:
            failed = True
            print(f"{head}: FAIL {r['error']} (ref/dosbox/runs/{r['name']})")
            continue
        med, p10, p90 = r['interval']
        spin = 3 * r['retrace_polls'] / r['instructions']
        print(f"{head}: {r['frames']} frames, interval median {med:.1f} ms (p10 {p10:.1f}, p90 {p90:.1f}), "
              f"mean {r['ms_per_frame']:.1f}; {r['instructions'] / 1000:.0f} k instructions a frame, "
              f"{r['palette']:.2f} palette uploads, {r['retrace_polls']:.0f} retrace polls "
              f"({100 * spin:.1f}% of instructions)")
        for k, v in r['services'].items():
            print(f"{'':20}{k}: {v:.1f} a frame")
    print(f"FRAME TIME {'FAIL' if failed else 'PASS'}: ref/dosbox/runs/{base}-*")
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
