#!/usr/bin/env python3
"""The empty host image boots and quits (open work S4's exit; make host-smoke).

Runs build/host/uw.elf on Unicorn 68020 from its ELF entry, the way tests/host_run.py
does, with every plat_* stub hooked: plat_log is recorded, plat_exit ends the run and any
other platform call is a failure (the empty image makes none). Pass: the log line
`UW_EMPTY` and plat_exit(0) within the instruction budget.

  host_smoke.py [--sabotage]

--sabotage runs the plants, each of which must fail the same check:
  program: dispatch_count reads 1, so the image goes on to the EXEC of UW.EXE;
  exit:    plat_exit reports 1;
  hang:    plat_exit never returns to the harness (the budget runs out).
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import uc as U  # noqa: E402
from host_run import ELF, MEM, elf_load  # noqa: E402

BUDGET = 2_000_000   # instructions; the empty path takes a few hundred


def run(elf: Path, plant: str | None = None) -> tuple[bool, str]:
    entry, segs, syms = elf_load(elf)
    e = U.Engine(U.ARCH_M68K, U.MODE_BIG_ENDIAN, U.CPU_M68K_M68020)
    e.map(0, MEM)
    for vaddr, data, memsz in segs:
        e.write(vaddr, data + bytes(memsz - len(data)))
    if plant == "program":
        e.write(syms["dispatch_count"], struct.pack(">I", 1))
    e.reg_write(U.M68K["a7"], MEM - 16)
    stubs = {v: k for k, v in syms.items() if k.startswith("plat_")}
    log: list[str] = []
    out = {"exit": None, "other": None}

    def arg(k: int) -> int:
        sp = e.reg_read(U.M68K["a7"]) & 0xFFFFFFFF
        return struct.unpack(">I", e.read(sp + 4 + 4 * k, 4))[0]

    @U.CODE_CB
    def code(_uc, address, _size, _user):
        n = stubs.get(address)
        if n == "plat_log":
            b = e.read(arg(0), 256)
            log.append(b[:b.index(b"\0")].decode("latin-1"))
        elif n == "plat_exit":
            if plant != "hang":
                out["exit"] = 1 if plant == "exit" else arg(0)
                e.stop()
        elif n is not None:
            out["other"] = n
            e.stop()

    cb = e.hook(U.HOOK_CODE, code)
    try:
        e.start(entry, 0xFFFFFFFF, count=BUDGET)
    except U.UcError as x:
        return False, f"emulation stopped: {x} (log {log})"
    del cb
    if out["other"]:
        return False, f"platform call {out['other']} (log {log})"
    if out["exit"] is None:
        return False, f"no plat_exit within {BUDGET} instructions (log {log})"
    if out["exit"] != 0 or not any(l.startswith("UW_EMPTY") for l in log):
        return False, f"plat_exit({out['exit']}), log {log}"
    return True, f"UW_EMPTY, plat_exit(0) (log {log})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sabotage", action="store_true")
    ap.add_argument("--elf", type=Path, default=ELF)
    args = ap.parse_args()
    if not args.elf.exists():
        print(f"HOST SMOKE FAIL: {args.elf} missing (make host)")
        return 1
    ok, why = run(args.elf)
    print(("HOST SMOKE PASS: " if ok else "HOST SMOKE FAIL: ") + why)
    if not ok or not args.sabotage:
        return 0 if ok else 1
    bad = 0
    for plant in ("program", "exit", "hang"):
        caught, why = run(args.elf, plant)
        caught = not caught
        bad += not caught
        print(f"plant {plant}: {'caught' if caught else 'MISSED'}: {why}")
    print("HOST SMOKE SABOTAGE PASS" if not bad else f"HOST SMOKE SABOTAGE FAIL: {bad} missed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
