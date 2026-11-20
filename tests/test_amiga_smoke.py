#!/usr/bin/env python3
"""The empty Amiga image boots and quits under FS-UAE, and a planted early quit fails
(open work S4's exit; make t-sab-smoke).

The good run is `make smoke`'s: amiga/out/Uw.elf through amiga/debug.sh with
amiga/diag_smoke.gdb, which prints UW_SMOKE_OK once the takeover has counted 100 frames
and then handed back. The plant builds the same image in build/amiga-plant with
EMPTY_FIELDS 50 (amiga_platform.c), so it hands back before 100 frames: the fixture
must print UW_SMOKE_EARLY_EXIT and no UW_SMOKE_OK.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLANT = REPO / "build/amiga-plant"
FIXTURE = REPO / "amiga/diag_smoke.gdb"


def sh(cmd: str, **env) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/bash", "-c", f". amiga/env.sh && {cmd}"], cwd=REPO, text=True,
                          capture_output=True, env={**os.environ, **env})


def smoke(elf: Path, exe: Path) -> str:
    r = sh(f'python3 tools/gate_launch.py amiga/debug.sh "" "{FIXTURE}" "{exe}"', UW_ELF=str(elf))
    return r.stdout + r.stderr


def main() -> int:
    r = sh("make -s -C amiga")
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        print("AMIGA SMOKE FAIL: build")
        return 1
    good = smoke(REPO / "amiga/out/Uw.elf", REPO / "amiga/out/Uw.exe")
    ok = "UW_SMOKE_OK" in good and "UW_SMOKE_EARLY_EXIT" not in good
    print("good run:", next((l for l in good.splitlines() if l.startswith("UW_SMOKE")), "no UW_SMOKE line"))
    PLANT.mkdir(parents=True, exist_ok=True)
    mk = PLANT / "Makefile"
    if not mk.exists():
        mk.symlink_to(REPO / "amiga/Makefile")
    r = sh(f'make -s -C "{PLANT}" REPO=../.. PLANT_CFLAGS=-DEMPTY_FIELDS=50')
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        print("AMIGA SMOKE FAIL: plant build")
        return 1
    bad = smoke(PLANT / "out/Uw.elf", PLANT / "out/Uw.exe")
    caught = "UW_SMOKE_EARLY_EXIT" in bad and "UW_SMOKE_OK" not in bad
    print("plant early quit:", "caught" if caught else "MISSED",
          next((l for l in bad.splitlines() if l.startswith("UW_SMOKE")), "no UW_SMOKE line"))
    if ok and caught:
        print("AMIGA SMOKE PASS")
        return 0
    print("AMIGA SMOKE FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
