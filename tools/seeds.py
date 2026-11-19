"""Saves a milestone finds in C:\\UW beside the installation.

Adapted from X-Wing tools/seeds.py at 4094375555199d2183f457e410e6b9f714951c4c. Here the
seeds are written by the reference itself (plan rule 4): reference/seeds.csv rows
(milestone, slot) name a save directory SAVEn that milestone's run wrote, kept under
ref/saves/<milestone>/SAVEn and pinned in manifest/dos-saves.sha256 (never committed).
place() copies each into the game directory.
"""

from __future__ import annotations

import shutil
from pathlib import Path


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
