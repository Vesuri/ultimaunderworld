# WHDLoad slave

`whdload/UwSlave.s` (`make whdload` writes `build/whdload/`), adapted from Wing Commander
2's `whdload/Wc2Slave.s` at `bd4f356`, with X-Wing's choices at `871ea0a`
(`manifest/references.tsv`, [upstream](upstream.md)). The merged rules behind it are in
AmigaXDev's `docs/playbooks/new-port-playbook.md` §13 and the donors' `docs/whdload.md`.
Test: `tools/test_whdload.py`. Packaging: [release.md](release.md).

## Model

- **Kickemu:** `kick31.s` boots Kickstart 3.1 in WHDLoad's space. `BOOTDOS` and `HDINIT`
  mount `slv_CurrentDir` (`data`) through kickfs: the installed game directory, which the
  runtime reads as `C:\UW` (`dos.c`).
- **Start:** `_bootdos` loads `data/UltimaUnderworld` (the stripped release image), locks the current
  drawer as PROGDIR, and runs the image through `RunCommand` with a 16 KiB stack and an
  empty argument line, as a Shell does. The program opens `UW.EXE` itself (`machine.c`
  `exec_root`) and the overlay manager reads overlays from it during play
  ([vroomm](vroomm.md)).
- **Loader:** Wing Commander 2's `_load`: the hunk header and the file in one read each
  into one block that `resload_Relocate` relocates in place (`ws_DontCache` `(UltimaUnderworld)` keeps
  the executable out of PreLoad's cache; `UW.EXE` stays cached); `dos.LoadSeg` for
  anything it does not take.
- **Failure:** a nonzero result, from a failed start or a runtime stop, gives
  `TDREASON_FAILMSG` ("Ultima Underworld stopped"). A missing executable gives
  `TDREASON_DOSREAD`.
- **Header:**
  - `slv_Version` 17, with `WHDLF_NoError|WHDLF_Req68020|WHDLF_ReqAGA` (D2: AGA, a 68030
    minimum; WHDLoad has no 68030 flag);
  - `BLACKSCREEN`, `INITAGA`, `SEGTRACKER` and `NO68020`;
  - no `STACKSIZE` (kick31's A600 patch);
  - an empty `slv_config`, as X-Wing's: no Custom options (Wing Commander 2's Custom1
    analog joystick is not taken; this game is played with the mouse and keyboard);
  - `slv_info` "Version 0.1 pre-alpha (01.12.2026)", `$VER: UltimaUnderworld.slave 0.1 (01.12.2026)`.
- **Quit key:** Help (`$5f`), which has no entry in `Input.cpp`'s key table.
- **Caches:** `CACHE`. `_bootdos` reads CACR and, if the instruction cache is off (WHDLoad
  without the MMU), sets `CACHECHIP`'s value.

## Memory

PROVISIONAL: nothing here is measured for this game yet.

- **Reservation:** `CHIPMEMSIZE` `$C0000` and `FASTMEMSIZE` `$700000` (ExpMem `$780000`
  with the Kickstart image), Wing Commander 2's: the largest that still lets an 8 MiB
  Zorro II board hold kickemu, the owner's 8 MB Fast RAM (D2,
  [design](design.md)). `tools/check_release.py` holds the archive's slave to these values.
- **What Fast must hold (DERIVED from the sources and the stale 2026-11-21 image):** the
  program's loaded hunks (2,365,452 bytes in that image), guest RAM `RT_GUEST_BYTES`
  (1,114,112), the EMS store `RT_EMS_PAGES` × 16 KiB (188 pages, 3,080,192: the reference's
  free pages at the entry), the guest stack (65,536) and the state block: about 6.6 MB of
  the 7 MiB, before the sound's buffers. Chip: two screens, the copper lists, the pointer
  and the audio pool.
- **To measure:** `make -C whdload memfree` builds `MemFree.slave`, which saves kickemu's
  lowest largest free Chip and Fast chunks at `$100`; `tools/test_whdload.py --mode run
  --slave build/whdload/MemFree.slave` reads them, once the game runs live. A sizing variant
  escapes the `$` for make and the shell: `make -C whdload memfree 'FASTSIZE=\$$600000'`.

## Tests

`tools/test_whdload.py` uses FS-UAE with WHDLoad, Kickstart 3.1 A1200 and the installed
tree (`tmp/dos/installed/UW`) as `data/`:

| Mode | Slave | Positive signal |
|---|---|---|
| `smoke` | AmigaXDev's shared `SmokeSlave.s` | the harness slave returns |
| `boot` | `BootTest.slave` | Kickstart 3.1 kickemu boots, `TDREASON_OK` |
| `load` | `LoadTest.slave` | the relocated block equals the executable relocated independently |
| `run` | `UltimaUnderworld.slave` | the TIMEOUT reason (not a fault), most `UW.EXE` load-image blocks in guest RAM (reversed), CACR as the cache policy says |

- `make t-whdload` runs `smoke`, `boot` and `load`, the last with the helper
  (`UltimaUnderworldInstallData.exe`) as the program the slave loads; `make test-whdload` runs all four on
  the release image.
- `--sabotage` (`make t-sab-whdload`): `BootTest.slave` in the load mode (no relocated
  block) and a changed executable (`--plant-flip`) must each fail the load oracle.
- `--setup a1200` (the default) is a 68030 without MMU emulation, 8 MiB Zorro II and
  8 MiB Zorro III Fast; `a1200-030`, `a1200-040` and `a1200-060` emulate the MMU and data
  cache on `$FSUAE_MMU`.

MEASURED 2026-11-25 on the 68030 without MMU: `smoke`, `boot` and `load` pass (the load
with a release image of that day's working tree: 6 hunks, 2,387,984 bytes relocated, equal
to the executable; with the helper: `t-whdload`), and both plants fail the load oracle;
`run` is not measured yet (open work, pre-alpha item 2); the image itself plays live under
`amiga/debug.sh`.
