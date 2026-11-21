#!/usr/bin/env python3
"""The Amiga image with the generated program starts under FS-UAE: the guest start runs
to the launch's loud stop and the program returns cleanly; a planted crash on that path
fails (make t-sab-smoke; S4 checked the empty image, S8 the program).

The good run is `make smoke`'s: amiga/out/Uw.elf through amiga/debug.sh with
amiga/diag_smoke.gdb, which prints UW_SMOKE_STOP with rt_stop's text, then UW_SMOKE_OK
once the program returns to start.c. Pass: the stop names a file not found (the launch,
WC2's until S9a) and UW_SMOKE_OK. The plant builds the same image in build/amiga-plant
with GUEST_START_UNGUARDED (amiga_platform.c): rt_start called outside plat_exit's
unwind, as before S8, so the stop unwinds to no stack: no UW_SMOKE_OK.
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
    ok = "UW_SMOKE_OK" in good and any(
        l.startswith("UW_SMOKE_STOP ") and " not found" in l for l in good.splitlines())
    print("good run:", next((l for l in good.splitlines() if l.startswith("UW_SMOKE")), "no UW_SMOKE line"))
    PLANT.mkdir(parents=True, exist_ok=True)
    mk = PLANT / "Makefile"
    if not mk.exists():
        mk.symlink_to(REPO / "amiga/Makefile")
    r = sh(f'make -s -C "{PLANT}" REPO=../.. PLANT_CFLAGS=-DGUEST_START_UNGUARDED')
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        print("AMIGA SMOKE FAIL: plant build")
        return 1
    bad = smoke(PLANT / "out/Uw.elf", PLANT / "out/Uw.exe")
    caught = "UW_SMOKE_STOP" in bad and "UW_SMOKE_OK" not in bad
    print("plant unguarded start:", "caught" if caught else "MISSED",
          next((l for l in bad.splitlines() if l.startswith("UW_SMOKE")), "no UW_SMOKE line"))
    if ok and caught:
        print("AMIGA SMOKE PASS")
        return 0
    print("AMIGA SMOKE FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
