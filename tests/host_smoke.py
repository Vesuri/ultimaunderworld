#!/usr/bin/env python3
"""The host image with the generated program starts (make host-smoke; S4 checked the
empty image, S8 the program).

Runs build/host/uw.elf on Unicorn 68020 from its ELF entry, the way tests/host_run.py
does, with every plat_* stub hooked: plat_log is recorded, plat_exit ends the run,
plat_calendar_date answers a fixed date and plat_open finds no file; any other platform
call is a failure. Pass: the image holds dispatch rows (dispatch_count > 0), its start
asks the date, opens the program and, with no file, stops loudly: a `UW_STOP ... not
found` log line and plat_exit(2) within the instruction budget. (The program it opens
is WC2's until S9a re-derives the launch: open work S9.)

  host_smoke.py [--sabotage]

--sabotage runs the plants, each of which must fail the same check:
  program: dispatch_count reads 0, so the image takes the empty path (UW_EMPTY);
  exit:    plat_exit reports 0;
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

BUDGET = 10_000_000  # instructions; the start to the launch fits (MEASURED; 2,000,000 does not)
ANSWERS = {"plat_calendar_date": 1992 << 16 | 3 << 8 | 11, "plat_open": 0xFFFFFFFF}


def run(elf: Path, plant: str | None = None) -> tuple[bool, str]:
    entry, segs, syms = elf_load(elf)
    e = U.Engine(U.ARCH_M68K, U.MODE_BIG_ENDIAN, U.CPU_M68K_M68020)
    e.map(0, MEM)
    for vaddr, data, memsz in segs:
        e.write(vaddr, data + bytes(memsz - len(data)))
    rows = struct.unpack(">I", e.read(syms["dispatch_count"], 4))[0]
    if plant == "program":
        e.write(syms["dispatch_count"], struct.pack(">I", 0))
    e.reg_write(U.M68K["a7"], MEM - 16)
    stubs = {v: k for k, v in syms.items() if k.startswith("plat_")}
    log: list[str] = []
    out = {"exit": None, "other": None, "calls": []}

    def arg(k: int) -> int:
        sp = e.reg_read(U.M68K["a7"]) & 0xFFFFFFFF
        return struct.unpack(">I", e.read(sp + 4 + 4 * k, 4))[0]

    @U.CODE_CB
    def code(_uc, address, _size, _user):
        n = stubs.get(address)
        if n is None:
            return
        out["calls"].append(n)
        if n == "plat_log":
            b = e.read(arg(0), 256)
            log.append(b[:b.index(b"\0")].decode("latin-1"))
        elif n == "plat_exit":
            if plant != "hang":
                out["exit"] = 0 if plant == "exit" else arg(0)
                e.stop()
        elif n in ANSWERS:
            e.reg_write(U.M68K["d0"], ANSWERS[n])
        else:
            out["other"] = n
            e.stop()

    cb = e.hook(U.HOOK_CODE, code)
    try:
        e.start(entry, 0xFFFFFFFF, count=BUDGET)
    except U.UcError as x:
        return False, f"emulation stopped: {x} (log {log})"
    del cb
    if not rows:
        return False, "the image holds no dispatch rows"
    if out["other"]:
        return False, f"platform call {out['other']} (log {log})"
    if out["exit"] is None:
        return False, f"no plat_exit within {BUDGET} instructions (log {log})"
    if out["exit"] != 2 or not any(l.startswith("UW_STOP ") and " not found" in l for l in log) \
            or "plat_open" not in out["calls"]:
        return False, f"plat_exit({out['exit']}), calls {out['calls']}, log {log}"
    return True, f"{rows} dispatch rows; calls {out['calls']}; plat_exit(2) (log {log})"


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
