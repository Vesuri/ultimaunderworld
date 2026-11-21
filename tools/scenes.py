"""Scene checks: what a milestone shows, held even when its pins are re-recorded.

The pins (manifest/milestones.sha256) prove a run repeats byte-exactly, but a re-record
(`reference.py --print-manifest`, after a machine change) accepts any bytes. A changed
machine changes the game's timing, and the same inputs can then end somewhere else, with
the player dead, or on another frame of a cutscene. reference/scenes.csv says what each
milestone must still show, and reference.py checks it at the last snapshot of every run,
re-records included:

  pose   NAME,pose,X,Y,Z,FACING: the player stands within POS_TOL tiles of (X, Y), within
         Z_TOL of height Z, faces within FACING_TOL degrees of FACING, and has hit points
         left (tools/uw_state.py);
  frame  NAME,frame,,,,: the screen does not depend on timing, so the VRAM equals its pin
         in the pin manifest even when the run prints a new manifest.

A milestone without a row (the front end's menus with a moving cursor, the save screens)
has its pins only.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import uw_state

REPO = Path(__file__).resolve().parent.parent
TABLE = REPO / 'reference/scenes.csv'
POS_TOL = 0.3      # tiles: a route's legs end within 0.07 of their aim (S5)
Z_TOL = 32         # half a floor-height step
FACING_TOL = 15.0  # degrees


def load(path: Path = TABLE) -> dict[str, dict]:
    with path.open() as f:
        return {r['name']: r for r in csv.DictReader(f)}


def check(row: dict, ram: bytes, ds: int, vram_digest: str | None, pinned_vram: str | None) -> list[str]:
    if row['kind'] == 'frame':
        if pinned_vram is None:
            return ['scene: no VRAM pin to hold the frame to']
        return [] if vram_digest == pinned_vram else ['scene: the frame differs from its VRAM pin']
    if row['kind'] != 'pose':
        return [f"scene: unknown kind {row['kind']!r}"]
    x, y, z, h = uw_state.pose(ram, ds)
    problems = []
    off = math.hypot(x - float(row['x']), y - float(row['y']))
    if off > POS_TOL:
        problems.append(f"scene: at ({x:.2f},{y:.2f}), {off:.2f} tiles from ({row['x']},{row['y']})")
    if abs(z - int(row['z'])) > Z_TOL:
        problems.append(f"scene: height {z}, not {row['z']}")
    turn = (h - float(row['facing']) + 180) % 360 - 180
    if abs(turn) > FACING_TOL:
        problems.append(f"scene: facing {h:.1f}, not {row['facing']}")
    try:
        hp = uw_state.hit_points(ram)
    except LookupError as e:
        problems.append(f'scene: {e}')
    else:
        if hp == 0:
            problems.append('scene: the player is dead')
    return problems
