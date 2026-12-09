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
  - `slv_info` "Version 0.1 pre-alpha (02.12.2026)", `$VER: UltimaUnderworld.slave 0.1 (02.12.2026)`.
- **Quit key:** Help (`$5f`), which has no entry in `Input.cpp`'s key table.
- **Caches:** `CACHE`. `_bootdos` reads CACR and, if the instruction cache is off (WHDLoad
  without the MMU), sets `CACHECHIP`'s value.

## Memory

- **Reservation:** `CHIPMEMSIZE` `$C0000` and `FASTMEMSIZE` `$700000` (ExpMem `$780000`
  with the Kickstart image), Wing Commander 2's: the largest that still lets an 8 MiB
  Zorro II board hold kickemu, the owner's 8 MB Fast RAM (D2,
  [design](design.md)). `tools/check_release.py` holds the archive's slave to these values.
- **What Fast holds (DERIVED from the sources):** the program's loaded hunks, guest RAM
  `RT_GUEST_BYTES` (1,114,112), the EMS store `RT_EMS_PAGES` × 16 KiB (188 pages,
  3,080,192: the reference's free pages at the entry), the guest stack (65,536), the state
  block and the sound's buffers. Chip: two screens, the copper lists, the pointer and the
  audio pool.
- **Measured** (MEASURED 2026-12-01, `KeysMemFree.slave` with the diagnostic image, the
  68030 at the emulator's top speed, `tools/test_whdload.py --mode script --expect
  timeout`): kickemu's lowest largest free chunks over the route into the first level,
  turning and walking there, then m07's save, are Chip 450,688 and Fast 427,184 bytes.
  `make -C whdload memfree` builds `MemFree.slave` (the `run` mode reads its `$100` slot),
  `keys-memfree` the scripted one; a sizing variant escapes the `$` for make and the shell:
  `make -C whdload keys-memfree 'FASTSIZE=\$$600000'`.

## Files

kickfs (the SDK's `kickfs.s`) mounts `data`. It cannot create a directory: `CreateDir`
answers `ERROR_OBJECT_EXISTS` or `ERROR_DISK_FULL`. The game makes `SAVE0` (the game in
play) and `SAVE1`-`SAVE4` (the slots) when it first needs them (INT 21h AH=39h at
UW.EXE+10B18), and the runtime stops on a refusal (`dos.c` `make_dir`), so under WHDLoad
a new game stopped after the title's start-up loads (MEASURED: FILELOG's last entries the
`SAVE0` probes, no main menu in 40,000 fields). `release/Install` makes the five
directories; with them the route goes on to the main menu, character creation and the
first level (MEASURED). SWOTL's `docs/whdload.md` lists kickfs's other missing packets.

## Tests

`tools/test_whdload.py` uses FS-UAE with WHDLoad, Kickstart 3.1 A1200 and the installed
tree (`tmp/dos/installed/UW`) as `data/`:

| Mode | Slave | Positive signal |
|---|---|---|
| `smoke` | AmigaXDev's shared `SmokeSlave.s` | the harness slave returns |
| `boot` | `BootTest.slave` | Kickstart 3.1 kickemu boots, `TDREASON_OK` |
| `load` | `LoadTest.slave` | the relocated block equals the executable relocated independently |
| `run` | `UltimaUnderworld.slave` | the TIMEOUT reason (not a fault), most `UW.EXE` load-image blocks in guest RAM (reversed), CACR as the cache policy says, and FILELOG's reads of the introduction (`CUTS/`); the drawer has `SAVE0`–`SAVE4`, as `release/Install` makes them |
| `script` | `KeysTest.slave` (`-DKEYS`, Wing Commander 2's `1d4d5e6`: `data/keys` as the argument line) running the stripped diagnostic image (`make amiga-diag`) under a key script | `--expect timeout` or `exit`; `--expect-log` and `--expect-read` (FILELOG), `--expect-file NAME=SHA256`; `--saves-out` keeps the saved games |

- `make t-whdload` runs `smoke`, `boot` and `load`, the last with the helper
  (`UltimaUnderworldInstallData.exe`) as the program the slave loads; `make test-whdload` runs all four on
  the release image.
- `--sabotage` (`make t-sab-whdload`): `BootTest.slave` in the load mode (no relocated
  block) and a changed executable (`--plant-flip`) must each fail the load oracle, and run
  mode looking for an introduction file that does not exist (`--plant-marker`) must fail.
- Before 2026-12-09 run mode had no save directories and no introduction check: the game
  stopped at its start-up's `SAVE0` and, the stop hanging behind a hidden requester, ran
  into TIMEOUT, so every run-mode pass before then showed the start-up only.
- `make t-whdload-save` (`tools/test_whdload_save.py`): a game saved (m07's route) and
  loaded (m08's) under WHDLoad; its plant, a drawer without the save directories, must
  fail (`t-sab-whdload-save`).
- `make t-whdload-matrix`: the matrix's CPU and option rows below.
- `--setup a1200` (the default) is a 68030 without MMU emulation, 8 MiB Zorro II and
  8 MiB Zorro III Fast; `a1200-030`, `a1200-040` and `a1200-060` emulate the MMU and data
  cache on the native build (`$FSUAE`; AmigaXDev `c93726b` retired `$FSUAE_MMU`).

## Release matrix

Plan rule 12; X-Wing's `b731484` rows. The release slave and image unless the row says
otherwise. MEASURED 2026-12-09 (the release image at `214c492` with this change), every
run row past the start-up into the introduction.

| Row | Run | Result |
|---|---|---|
| 68030 without the MMU | `--mode run` | PASS: CACR `2011`, the introduction read |
| 68030 with WHDLoad's MMU | `--setup a1200-030 --whdload-mmu` | PASS: CACR `2111` |
| 68040, 68060 | `--setup a1200-040`, `a1200-060` | PASS: CACR `80008000`, `A0808000` |
| NTSC | `--ntsc` | PASS: CACR `2011` |
| PreLoad off | `--no-preload` | PASS, 12 of 12 runs into the introduction (2026-12-09, MEASURED). At the 0.1 image 2 of 3 runs without the save directories passed (the start-up to the `SAVE0` stop) and one stopped with an Illegal Instruction at $0 at interrupt level 3 (SR `$2308`), the moved VBR in place; on that same start-up 12 of 12 passed after `1ea670d`, which closed a race in which a nested CIA-B interrupt took an IRQ0 run its interrupt had claimed (the idle main menu's gurus on the 68020). That the race explains the stop is INFERRED: at the old rate twelve passes happen by chance under 1% of the time |
| Save and load | `make t-whdload-save` | PASS on the 68030: `SAVE1`'s DESC and BGLOBALS.DAT equal to the reference's m07 files, then loaded from the main menu into the 3D view; the plant fails |
| Mouse at a high frame rate | the save route's clicks on the 68060 | the INT 33h position sums every count whatever the poll rate and UW sets no `rt_mouse_scale` (DERIVED, `input.c`); MEASURED, PASS: on the 68060 the save route's clicks land and `SAVE1/DESC` equals the reference's |
| Workbench start | `make t-release-workbench` | PASS: the installed icon, a tool icon, the refusals and the Shell arguments, 11 cases; the plant run fails all 11 |
| Installer 43 | `make test-release-installer` | PASS in every mode (files, floppies, keep, replace, remove, bad disks), `SAVE0`–`SAVE4` made; both plants (a changed default tool, no save directories) fail |
| A runtime stop under WHDLoad | a refused directory (no save directories) | PASS (2026-12-09, MEASURED): the slave's `TDREASON_FAILMSG`, "Ultima Underworld stopped". It hung before: kickfs refuses `CreateDir`, DOS opened its requester behind the game's display, and the task waited in intuition.library on its window's signal (the core dump's task lists); the process's `pr_WindowPtr` is now -1 in the I/O windows, and a stop returns 20 to the slave (it returned 0, Secret Weapons of the Luftwaffe `da15dfd`) |
| Chipsets | AGA only (D2) | the slave's `WHDLF_ReqAGA` |
