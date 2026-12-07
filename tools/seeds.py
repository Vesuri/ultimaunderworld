"""Saves the reference writes and later milestones load.

Adapted from X-Wing tools/seeds.py at 4094375555199d2183f457e410e6b9f714951c4c. There the
seeds are films the owner supplies; here the reference writes them itself (plan rule 4).
A reference/seeds.csv row (milestone, save) names a save directory SAVEn that the
milestone's run writes in C:\\UW. Every file of it is in the milestone's `files` column, so
manifest/milestones.sha256 pins it as <milestone>/SAVEn/<file>. When the writing run
passes, tools/reference.py keeps the directory under ref/saves/<milestone>/SAVEn (never
committed; a differing earlier copy moves to .replaced/). A milestone whose `seed` column
names the writer, or whose `after` chain has one, starts with the kept saves in place.
pinned() verifies a kept save against its pins, file for file, before any use. A save the owner
supplies (a seeds.csv row named owner-*, no milestone writes it) is kept the same way and
pinned in manifest/owner-saves.sha256 (tools/reference.py --owner-pins).
"""

from __future__ import annotations

import csv
import hashlib
import shutil
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TABLE = REPO / 'reference/seeds.csv'
STORE = REPO / 'ref/saves'


def saves(milestone: str) -> list[str]:
    """The save directories a milestone writes, in table order."""
    with TABLE.open() as f:
        return [r['save'] for r in csv.DictReader(f) if r['milestone'] == milestone]


def keep(milestone: str, directory: Path) -> None:
    """Keep the milestone's saves from a game directory under ref/saves/<milestone>."""
    for save in saves(milestone):
        source, target = directory / save, STORE / milestone / save
        if target.exists():
            if digests(target) == digests(source):
                continue
            (REPO / '.replaced').mkdir(exist_ok=True)
            holder = Path(tempfile.mkdtemp(prefix=f'save-{milestone}-', dir=REPO / '.replaced'))
            target.rename(holder / save)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target, copy_function=shutil.copy2)


def digests(directory: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(directory.iterdir()) if p.is_file()}


def pinned(milestone: str, pins: dict[str, str]) -> list[Path]:
    """The kept save directories of a milestone, each verified against its pins."""
    paths = []
    for save in saves(milestone):
        path = STORE / milestone / save
        prefix = f'{milestone}/{save}/'
        want = {k[len(prefix):]: v for k, v in pins.items() if k.startswith(prefix)}
        if not want:
            raise SystemExit(f'seed {milestone}/{save}: no pins (list its files in the milestone)')
        # an owner's save (owner-*, manifest/owner-saves.sha256) has no run that writes it
        fix = ("put the owner's copy back under ref/saves" if milestone.startswith('owner-')
               else f'run make dos-run M={milestone}')
        if not path.is_dir():
            raise SystemExit(f'seed {milestone}/{save} missing: {fix}')
        if digests(path) != want:
            raise SystemExit(f'seed {path.relative_to(REPO)} differs from its pins: {fix}')
        paths.append(path)
    return paths


def place(paths: list[Path], directory: Path) -> None:
    """Copy each seed (a file, or a save directory) into the game directory."""
    for path in paths:
        target = directory / path.name
        if path.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(path, target, copy_function=shutil.copy2)
        else:
            shutil.copy2(path, target)
