#!/usr/bin/env python3
"""Fight a creature to its death by replay, each step chosen from RAM (open work S5).

  fight.py START OBJECT [--max-steps N]

From START's end (a milestone in reference/milestones.csv): the Fight icon, then steps,
each chosen from a replay that reads the player's pose (tools/route.py) and the
creature's record from RAM: turn to face it, walk closer when it is more than REACH
tiles away, or swing (the right button held SWING polls in the view's centre, then let
go). It stops when the creature's record has left every tile's object list (its death,
MEASURED with the giant rat in m20) and prints the tokens; a creature still alive after
--max-steps is a stop (exit 2), never a guessed success.

The creature's record, place and hit points come from tools/uw_state.py.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import route
import uw_state

REPO = Path(__file__).resolve().parent.parent
REACH = 0.9      # tiles: a swing held SWING polls hits the rat at under a tile (MEASURED, S5)
SWING = 200
FIGHT_ICON = (36, 85)


def read_world(obj: int):
    def read(ram: bytes, ds: int):
        try:
            pos, hp = uw_state.place(ram, obj), (uw_state.hit_points(ram, obj) if obj < 256 else None)
        except LookupError as e:
            raise SystemExit(f'fight: {e}')
        return {'pose': uw_state.pose(ram, ds), 'creature': pos, 'hp': hp}
    return read


def swing() -> list[str]:
    return route.at(280, 95) + ['menu#20=mb2', f'menu#{SWING}=mb0', 'menu#60=mx+0']


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('start')
    ap.add_argument('object', type=int)
    ap.add_argument('--max-steps', type=int, default=24)
    args = ap.parse_args()
    toks = route.at(*FIGHT_ICON) + ['menu#30=mb1', 'menu#10=mb0']

    def world(t):
        return route.cached(f'o{args.object}', args.start, t, read_world(args.object))

    for step in range(args.max_steps):
        w = world(toks)
        x, y, _, h = w['pose']
        if w['creature'] is None:
            print(f'DEAD after {step} steps: at ({x:.2f},{y:.2f})', flush=True)
            print('TOKENS', ' '.join(toks))
            return 0
        cx, cy = w['creature']
        d = math.hypot(cx - x, cy - y)
        err = route.wrap(math.degrees(math.atan2(cx - x, cy - y)) - h)
        print(f'step {step}: at ({x:.2f},{y:.2f}) facing {h:.1f}; creature at ({cx:.2f},{cy:.2f}) '
              f'hp {w["hp"]}, {d:.2f} tiles, bearing {err:+.1f}', flush=True)
        if abs(err) > 20:
            toks = route.leg(args.start, toks, cx, cy, walk_too=False)
        elif d > REACH:
            n = max(2, round((d - REACH * 0.8) * 40))
            toks = toks + route.walk(n)
        else:
            toks = toks + swing()
    route.WORK.mkdir(parents=True, exist_ok=True)
    (route.WORK / 'fight.tokens').write_text(' '.join(toks))
    print('STILL ALIVE: the tokens are in ref/route/fight.tokens', flush=True)
    return 2


if __name__ == '__main__':
    sys.exit(main())
