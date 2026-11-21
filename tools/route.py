#!/usr/bin/env python3
"""Walk routes in the 3D view by replay, and keep each stage as a save (open work S5).

  route.py walk START WAYPOINT...   turn and walk from START's end to each waypoint
  route.py stage WRITER LOADER AFTER TOKENFILE WORD WHAT
                                    append a writer milestone (AFTER's inputs, the tokens,
                                    Save Game slot I as WORD) and its reload, pin both

Each `walk` step is a replay: the run starts with START's inputs (and pinned seeds), adds
the tokens found so far and a candidate, and reads the pose from RAM when the poll site
has been visited 60 more times (tools/uw_state.py: x, y, z and facing, 0 = north = +y,
clockwise).
Controls (left button held, cursor in mickeys from the top left): (280,30) walks forward;
(280±160,90) turns coarsely and (280±120,90) finely; each press waits 80 polls after the
previous release, or the game drops it. Use mode then the right button at (280,Y) uses
what is under the cursor (a door).

Waypoints: `x,y` (tiles; walk there), `FACEdeg` (turn only), `USE[y]` (Use at the view's
centre column, height y, default 70). A leg that ends more than half a tile off is a stop
(exit 2) with the tokens so far in ref/route/route.tokens, never a guessed success.
Results are cached by input in ref/route/cache.json, so a rerun replays only new legs.
The milestones keep the output tokens; replaying them needs no planner.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reference
import seeds
import uw_state

REPO = Path(__file__).resolve().parent.parent
WORK = REPO / 'ref/route'
CACHE = WORK / 'cache.json'
SETTLE = 60
# Cached poses belong to one machine: the key carries pc_run.py's settings, so a machine
# change (the Sound Blaster and its mixer, docs/drivers.md) never reuses another machine's poses.
MACHINE_KEY = repr(__import__('dos_reference').MACHINE) + ' sb-card mixer '
LOCK = threading.Lock()
POOL = ThreadPoolExecutor(int(__import__("os").environ.get("UW_JOBS", "6")))  # a third of the cores (AGENTS.md)
LOAD_KEYS = ('menu#3000=my+58 menu#300=mb1 menu#300=mb0 menu#3000=mx+130 menu#10=my-50 '
             'menu#300=mb1 menu#300=mb0')  # Journey Onward, the first (only) save listed

with reference.TABLE.open() as f:
    ROWS = {r['name']: r for r in csv.DictReader(f)}
PINS = dict(reversed(l.split(None, 1)) for l in reference.PINS.read_text().splitlines())
cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}


def replay(start: str, toks: list[str], read):
    """Replay START's inputs, its pinned seeds and TOKS, stop SETTLE polls after the last, and
    return read(ram, dgroup) for the snapshot then."""
    key = hashlib.sha1((MACHINE_KEY + start + ' ' + ' '.join(toks)).encode()).hexdigest()[:16]
    own = [reference.site(t.rsplit('=', 1)[0]) + '=' + t.rsplit('=', 1)[1] for t in toks]
    name = f'route-{key}-{threading.get_ident() % 10000}'
    cmd = [sys.executable, str(REPO / 'tools/pc_run.py'), name, '--time-limit', '900',
           '--snapshots', f'p@{reference.site("menu")}#{SETTLE}', '--exit-after', 'p',
           '--keys', ','.join(reference.keys(ROWS, start) + own)]
    for p in [p for w in reference.writers(ROWS, start) for p in seeds.pinned(w, PINS)]:
        cmd += ['--seed', str(p)]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, check=True)
    run = REPO / 'ref/dosbox/runs' / name
    try:
        return read((run / 'trace/snap-p/ram.bin').read_bytes(), reference.dgroup(run / 'trace'))
    finally:
        shutil.rmtree(run)


def cached(kind: str, start: str, toks: list[str], read):
    key = kind + hashlib.sha1((MACHINE_KEY + start + ' ' + ' '.join(toks)).encode()).hexdigest()[:16]
    if key in cache:
        return cache[key]
    out = replay(start, toks, read)
    with LOCK:
        cache[key] = out
        WORK.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache))
    return out


read_pose = uw_state.pose


def pose(start: str, toks: list[str]) -> list[float]:
    return cached('', start, toks, read_pose)


def at(x: int, y: int) -> list[str]:
    return ['menu#80=mx-1000', 'menu#10=my-1000', f'menu#10=mx+{x}', f'menu#10=my+{y}']


def turn(n: int, right: bool, off: int) -> list[str]:
    return at(280 + off * (1 if right else -1), 90) + ['menu#30=mb1', f'menu#{n}=mb0']


def walk(n: int) -> list[str]:
    return at(280, 30) + ['menu#30=mb1', f'menu#{n}=mb0']


def use(y: int = 70) -> list[str]:
    return (at(36, 102) + ['menu#30=mb1', 'menu#10=mb0'] + at(280, y)
            + ['menu#30=mb2', 'menu#10=mb0', 'menu#200=mx+0'])


def save(word: str) -> list[str]:
    """Options, Save Game, slot I, the description, Enter."""
    return (at(40, 16) + ['menu#30=mb1', 'menu#30=mb0', 'menu#300=mb1', 'menu#30=mb0'] + at(40, 32)
            + ['menu#30=mb1', 'menu#30=mb0']
            + [f'menu#{300 if i == 0 else 100}={c}' for i, c in enumerate(word)] + ['menu#100=enter'])


def wrap(a: float) -> float:
    return (a + 180) % 360 - 180


def search(got, target: float, n: int = 4, top: int = 2000) -> int:
    """The n whose monotone got(n) is closest to target, 8 candidates a round in parallel."""
    lo, hi = 0, None
    while hi is None:
        pts = [n * (k + 1) for k in range(8)]
        for p, v in zip(pts, POOL.map(got, pts)):
            if v >= target:
                hi = p
                break
            lo = p
        if hi is None:
            if pts[-1] >= top:
                return pts[-1]
            n = pts[-1]
    while hi - lo > 1:
        step = max(1, (hi - lo) // 8)
        pts = list(range(lo + step, hi, step))[:8]
        nlo, nhi = lo, hi
        for p, v in zip(pts, POOL.map(got, pts)):
            if v >= target:
                nhi = p
                break
            nlo = p
        lo, hi = nlo, nhi
    if lo == 0:
        return hi
    return hi if abs(got(hi) - target) <= abs(got(lo) - target) else lo


def leg(start: str, toks: list[str], tx: float, ty: float, walk_too: bool = True) -> list[str]:
    x, y, z, h = pose(start, toks)
    for _ in range(6):
        want = math.degrees(math.atan2(tx - x, ty - y)) % 360
        err = wrap(want - h)
        print(f'  at ({x:.2f},{y:.2f}) facing {h:.1f}, want {want:.1f}, err {err:.1f}', flush=True)
        if abs(err) < (1.5 if walk_too else 3.5):
            break
        right = err > 0
        off = 160 if abs(err) > 25 else 120
        target = abs(err) - (8 if off == 160 else 0)
        sign = 1 if right else -1
        n = search(lambda n: wrap(pose(start, toks + turn(n, right, off))[3] - h) * sign % 360
                   if n else 0, target, 2)
        toks = toks + turn(n, right, off)
        x, y, z, h = pose(start, toks)
    if not walk_too:
        return toks
    d = math.hypot(tx - x, ty - y)

    def ahead(n: int) -> float:
        p = pose(start, toks + walk(n))
        return ((p[0] - x) * (tx - x) + (p[1] - y) * (ty - y)) / max(d, 1e-6)

    n = search(ahead, d, max(2, round(d * 30)), top=round(d * 60) + 120)
    p = pose(start, toks + walk(n))
    print(f'  walk {n}: at ({p[0]:.2f},{p[1]:.2f}) progress {ahead(n):.2f}/{d:.2f}, '
          f'off {math.hypot(tx - p[0], ty - p[1]):.2f}', flush=True)
    if math.hypot(tx - p[0], ty - p[1]) > 0.5:
        (WORK / 'route.tokens').write_text(' '.join(toks))
        print('BLOCKED: the tokens up to this leg are in ref/route/route.tokens', flush=True)
        sys.exit(2)
    return toks + walk(n)


def walk_route(start: str, waypoints: list[str]) -> list[str]:
    toks: list[str] = []
    for wp in waypoints:
        if wp.startswith('USE'):
            toks += use(int(wp[3:] or 70))
            print('use', pose(start, toks), flush=True)
            continue
        if wp.startswith('FACE'):
            want = float(wp[4:])
            x, y, _, _ = pose(start, toks)
            print(f'face {want}', flush=True)
            toks = leg(start, toks, x + 0.01 * math.sin(math.radians(want)),
                       y + 0.01 * math.cos(math.radians(want)), walk_too=False)
        else:
            tx, ty = map(float, wp.split(','))
            print(f'to ({tx},{ty})', flush=True)
            toks = leg(start, toks, tx, ty)
        print('POSE', pose(start, toks), flush=True)
        WORK.mkdir(parents=True, exist_ok=True)
        (WORK / 'route.tokens').write_text(' '.join(toks))
    return toks


def stage(writer: str, loader: str, after: str, toks: list[str], word: str, what: str) -> int:
    rows = list(csv.DictReader(reference.TABLE.open()))
    fields = list(rows[0])
    rows = [r for r in rows if r['name'] not in (writer, loader)]
    files = ' '.join(f'SAVE1/{f}' for f in ('BGLOBALS.DAT', 'DESC', 'LEV.ARK', 'PLAYER.DAT'))
    common = dict(resident='UW.EXE SBFM.ADV', vga_mode='13')
    rows.append(dict(name=writer, after=after, seed='', time_limit='600', keys=' '.join(toks + save(word)),
                     snapshots='menu#3000 menu#1000', files=files,
                     what=f'{what}; then Save Game slot I as {word}', **common))
    rows.append(dict(name=loader, after='m02-menu', seed=writer, time_limit='160', keys=LOAD_KEYS,
                     snapshots='menu#5000 menu#1000', files='',
                     what=f"Journey Onward with {writer}'s slot I, the only save listed", **common))
    out = io.StringIO()
    w = csv.DictWriter(out, fields, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    reference.TABLE.write_text(out.getvalue())
    table = seeds.TABLE.read_text()
    if f'{writer},SAVE1' not in table.split():
        seeds.TABLE.write_text(table + f'{writer},SAVE1\n')
    for name in (writer, loader):
        p = subprocess.run([sys.executable, str(REPO / 'tools/reference.py'), '--print-manifest', '--shots', name],
                           capture_output=True, text=True)
        print(p.stdout, p.stderr, flush=True)
        new = [l for l in p.stdout.splitlines() if len(l.split('  ')) == 2 and len(l.split()[0]) == 64]
        if p.returncode or not new:
            print(f'STAGE FAIL: {name}')
            return 1
        keys = {l.split('  ')[1] for l in new}
        old = [l for l in reference.PINS.read_text().splitlines() if l.split('  ')[1] not in keys]
        reference.PINS.write_text('\n'.join(old + new) + '\n')
    print(f'STAGE PASS: {writer} {loader} (repeat them with tools/reference.py before committing)')
    return 0


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == 'walk':
        toks = walk_route(sys.argv[2], sys.argv[3:])
        print('TOKENS', ' '.join(toks))
        return 0
    if len(sys.argv) == 8 and sys.argv[1] == 'stage':
        writer, loader, after, tokfile, word, what = sys.argv[2:]
        return stage(writer, loader, after, Path(tokfile).read_text().split(), word, what)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
