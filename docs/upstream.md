# Upstream

Where the translator, runtime, host and Amiga layers, tests, tools and contract docs came
from, and every local change since, so fixes can move between the ports (S4,
[port plan](port-plan.md#donors)). The donors' commits are in `manifest/references.tsv`.
Paths are the same in both repositories unless a row says otherwise. Each copied code file
starts with a one-line provenance comment; each copied doc carries a banner.

## Imported

| Donor | Commit | Paths | Treatment |
|---|---|---|---|
| Wing Commander 2 | `3115328` here, from `bd4f356` | `translator/`, `src/main.cpp`, `src/runtime/`, `src/platform/host/`, `src/platform/amiga/` (with WC2's vendored `framework/`, its README says why), the generic `tests/` and `tools/`, the `amiga/` launchers, probes and `Makefile` | copied as is with a provenance line (none in `framework/README.md` and `tools/cost_model.json`, which take no comment) |
| Wing Commander 2 | `3115328` | `annotations/*.csv` | header line only; every row is re-derived for this game |
| Wing Commander 2 | `a2a85ea` | `docs/`: `translator-design`, `translation-lessons`, `x86-notes`, `vroomm`, `irq-plan`, `pointer-plan`, `sound-plan`, `native-compute`, `amiga-arch`, `amiga-lessons`, `headless-fsuae`, `toolchain`, `phases`, `method-lessons` | copied with a banner: the rules apply, the facts are WC2's (or SWOTL's) until re-derived |
| Secret Weapons of the Luftwaffe | `14ac81f`, from `b6fbf17` | `src/platform/amiga/fm_paula.{c,h}`, `tools/fm_check.cpp`, `tests/test_fm_render.py`, `tests/test_fm_envelope.py` | over WC2's older copies (SWOTL's later re-hoster: additive loops at both operators' levels, aligned globals; fm_check's shallow vibrato and released channels) |
| Secret Weapons of the Luftwaffe | `14ac81f` | `docs/speed-plan.md`, `perf-method.md`, `native-plan.md` | with a banner |
| X-Wing | `bfb6043`, from `4094375` | `translator/gen.py` | `b949d7f`: `hle.csv`'s reason and oracle digested as presence only |
| Wing Commander 2 | `bd4f356` | `tools/install-data/` (`install.c`, `hashes.py`, `install_config.h`, `Makefile`, `README.md`, `test_install.py`, `test_amiga.py`) | adapted for this game's four FAT12 floppies: `INSTALL.DAT`'s groups, an LHA level-0/1 reader and `-lh5-`/`-lh0-` decoder with the CRC-16 gate (new), the plant build `INSTALL_PLANT_NO_SHA`, `DATA/UW.CFG`; tables from `manifest/dos-disk-files.sha256` and `dos-installed.sha256` |
| Wing Commander 2 | `bd4f356` | `tools/install-data/{io.h,io_amiga.c,io_unix.c,sha256.c,sha256.h,start.s,COPYING.LIB,vendored.sha256}` | unchanged (AmigaXDev install-data, pinned in `vendored.sha256`; no provenance line) |
| Wing Commander 2, X-Wing | `bd4f356`, `871ea0a` | `whdload/` (`UwSlave.s`, `Makefile`, `smoke_name.i`), `tools/test_whdload.py` | WC2's slave, loader and tests; X-Wing's empty `slv_config` (no Custom1); the names, `slv_info` pre-alpha; Fast and Chip PROVISIONAL ([whdload](whdload.md#memory)); `--sabotage` plants of the load oracle (new) |
| X-Wing, Wing Commander 2 | `871ea0a`, `bd4f356` | `release/Install`, `release/ReadMe`, `release/icons/`, `release/originals.sha256`, `VERSION`, `tools/package_release.py`, `tools/check_release.py`, `tools/test_release_installer.py` | X-Wing's two icons and audit; WC2's `PC0:` floppy loop, `ws_DontCache` check and `floppies` mode; labelled pre-alpha, no speed figure in the ReadMe; the audit's blocks from the 297 installed files and the four images ([release](release.md)) |
| Wing Commander 2 | `bd4f356` | `tools/tool_icon.py` | copied as is (`amiga/debug.sh` calls it) |
| X-Wing, Wing Commander 2 | `871ea0a`, `bd4f356` | the Makefile's release block (`amiga-release`, `whdload`, `install-data`, `release`, `release-check`, `release-repro`, the `t-` checks) | appended as one block; `print-release-checks` is a prerequisite of `print-checks` |

Already here before S4, from the same donors (their rows are the files' own provenance
lines): the DOS reference tooling (`tools/pc_run.py`, `reference.py`, `seeds.py`,
`dos_reference.py`, `snap_png.py`, `build_dosbox_x*.sh`, `dosbox_x.py`, the patches; X-Wing
`4094375`), `tools/bc_exe.py`, and the loader model and image proof (`tools/uw_model.py`,
`load_image.py`; WC2 `bd4f356`).

## X-Wing's translator after WC2's merge

X-Wing's translator commits after `49b792b`, the last one WC2 merged, read against WC2
`bd4f356`:

| X-Wing | What | Here |
|---|---|---|
| `b949d7f` | `hle.csv` prose columns digested as presence only | taken |
| `13b7086` | lazy EMS frame pages from WC2, with two fixes: `rt_ems_touch` for accesses that miss the frame; the divide lowering keeps a guard stub already in cold | WC2 has both |
| `928cab5` | far targets two overlays share go to `rt_dispatch_far` | not needed: WC2 sends overlay targets to `rt_dispatch_far` through dynamic CS, so its compare chains have no shared keys |
| `423b2dd`, `62eee0b` | data tables, far pointers and functions after a RETF found statically (`data-tables.csv`, `code-pointers.csv`) | S7f takes them if this game's indirect sites need them |
| `5f720a2` | copy-free EMS: listed code guards its DS accesses (an owner decision there) | S9d, if this game's code runs with DS in the frame |
| `6e1e46b` | a driver's far callback proved at interrupt level | S9c, if this game's driver calls back |
| `b7c8a8c` | gate 6 bookkeeping | — |

## Not imported

| WC2 path | Why |
|---|---|
| `tools/wc2_model.py` | the game model: its generic parts are in `tools/uw_model.py` (below) |
| `tools/wc_compare.py`, `origin_pak.py`, `extract_originals.sh`, `pc_install.sh`, `tests/test_load_image.py`, `tests/audit.csv` | WC2's game, data and installer |
| X-Wing `871ea0a`: `tools/publish_release.py`, `install_reference_volume.py`, `tools/install-data/xwunpack.*`; WC2 `bd4f356`: `tools/pc_install.sh`, the whdload.de archive without the executable | publishing waits for the owner; X-Wing's volume format; WC2's DOS install script (this repository has `tools/dos_reference.py install`); one archive for the pre-alpha |
| `tools/pc_run.py`, `reference.py`, `snap_png.py`, `frame_time.py`, `load_image.py`, `bc_exe.py`, `_amigaxdev.py`, `build_dosbox_x.sh`, `tools/patches/`, `amiga/env.sh` | this repository's own, from X-Wing and WC2 before S4 |
| `docs/`: `external-surface`, `drivers`, `indirect-coverage`, `wc1-wc2-comparison`, `pc-reference-loop`, `release`, `whdload`, `design`, `port-plan`, `open-work`, `source-inventory`, `feasibility` | WC2's own findings, plan and state; links into them in the copied docs stay until those docs are adapted |

## Imported tests not yet in `make test`

Copied because their harness is generic; each needs what the named step brings (MEASURED in
S4: every one fails before it, for the reason given). Each enters `make test` and
`tests/checks.csv` in that step.

| Tests | Need | Step |
|---|---|---|
| `test_cell_cache`, `test_dos_sda`, `test_dos_search`, `test_ems`, `test_far_return_protocol`, `test_file_dates`, `test_host_launch`, `test_irq_in_service`, `test_mouse_irq`, `test_interrupt_frame_mask`, `test_key_chords`, `test_keyboard_prefix` | the host launch of the game: `host_run.Host` launches `WC2.EXE` and `machine.c`/`dos.c` hold WC2's environment and directory (MEASURED in S8 with UW.EXE in scope: `UW_STOP WC2.EXE not found`; `test_cell_cache`: `rt_start` leaves WC2's caches) | S9a |
| `test_pointer_model` | the same, and the pointer rows in `annotations/pointer.csv` | S10 |
| `test_irq_footprint` and its plants (`t-sab-irq`) | the game's interrupt handlers (`translator/irq.py` `HANDLERS`, empty) | S9c |
| `test_replay_hooks` | WC2's hook sites; the game's own | S9b |
| `test_undefined_flags` | a row of UW's own in `undefined-flags.csv`: masks come from host lockstep against the reference at an INT site (WC2's row is gone, the file is header only) | S9a |
| `test_profile_tools` | generated guest call targets | S9e |
| `test_audio`, `test_fm_effect_asm` | Their Finest Hour's samples and SWOTL's effect capture | S11d |
| `test_display_palette` | its C++ extract does not compile (`Pointer` undeclared; so in SWOTL `658fc60` too): an upstream fix | S11a |
| `test_joystick_cli`, `test_joystick_recorder` | WC2's joystick recorder in its `pc_run.py` and SWOTL's trace patch source; this game's input is the mouse and keyboard; it polls the game port once at start-up (S7, [map](map.md)) and the reference fits no joystick | S10, if a reference fits one |
| 20 `m68k_sabotage` plants: the 2 mov-run and 9 cell-cache plants on the `walk` corpus, and on the `program` corpus the 5 CS-store and segment-load cell-cache plants, `BP mirror store dropped across an exit`, the 2 outline plants and `copy exit enters no leader` | their target is not in UW's program: SWOTL's cached walk and its cell cache (UW's scaler is the exact cell walk, with its own `program` plants), no BP-range copy, no outline row; they leave the program text unchanged and print `deferred` (MEASURED, S8) | when a target appears |

The differential corpora `forms` and `blocks` come from the game's code (S8: UW.EXE and both
drivers); `space` and `boundary` are synthetic.

## Local changes

One line per change to an imported file, newest last: what, files, and whether it applies
upstream (`up`), is this port's only (`uw`) or is a rename (`ren`).

| Change | Files | Kind |
|---|---|---|
| Rename `WC2_` → `UW_`, `Wc2` → `Uw`, `wc2-gen` → `uw-gen`, `wc2_model` → `uw_model`, `wc2.elf` → `uw.elf`, `SWOTL_FM_PAULA_H`; `Wc2.{cpp,h}` → `Uw.{cpp,h}` (`52b4224`) | 65 imported files | ren |
| Empty scope before S8: `tools/uw_model.py` takes WC2's generic model (the module list, two empty scopes, `Module`, the code ranges, `load_modules`, the trace-corpus helpers) on UW's loader model, with UW's root code end, stub range and segment records (DERIVED from UW.EXE); no drivers until S7e | `tools/uw_model.py` | uw |
| WC2's facts emptied: the module tags (`R` for UW.EXE only), the driver segments, the VRAM-writing modules, the interrupt handlers and their entry states | `translator/emit.py`, `translator/irq.py` | uw |
| `tests/audit.csv`: header only | `tests/audit.csv` | uw |
| The unit tests' synthetic fixtures name the root `UW.EXE` (the only module tag) | `tests/{test_rep_replay,test_block_boundary,test_key_release}.py` | uw |
| `test_decode` passes on the opcode space alone while `X86_SCOPE` is empty | `tests/test_decode.py` | up (WC2 had it at its P0) |
| Guard plant: a planted module name uses the root's (`uwexe…`) | `tests/test_guards.py` | uw |
| The x86 oracle's debugger console is the unpatched heavy-debug DOSBox-X (`make dos-oracle`, `UW_DOSBOX_X_DEBUG_SRC`); the reference build has no debugger here | `tests/dosbox_retf.py` | uw |
| The host entry with no dispatch rows logs `UW_EMPTY` and calls `plat_exit(0)`: the empty host build boots and quits (`tests/host_smoke.py`, new, with plants) | `src/platform/host/host.c` | up |
| The Amiga smoke: live at 100 fields (`UW_SMOKE_LIVE`), then `UW_SMOKE_OK` at the empty image's hand-back; `EMPTY_FIELDS` and the Makefile's `PLANT_CFLAGS` for the early-quit plant (`tests/test_amiga_smoke.py`, new) | `amiga/diag_smoke.gdb`, `src/platform/amiga/amiga_platform.c`, `amiga/Makefile` | up |
| `version.s`'s provenance line in gas's comment syntax (`|`) | `src/platform/amiga/version.s` | uw |
| Log strings and interrupt names say `UW` | `src/platform/amiga/{Uw.cpp,amiga_platform.c}` | uw |
| The launchers copy the pinned install (`tmp/dos/installed/UW`) | `amiga/debug.sh`, `amiga/run.sh` | uw |
| `AMIGA_CPU=68030/68040/68060` is the shared preset `a1200-030/040/060` (`amiga/env.sh` `uw_machine`; WC2 `ee235d4`): a bare `--cpu` emulated no data cache and booted the A600 ROM | `amiga/debug.sh`, `amiga/run.sh` | up |
| The sabotage pools take `UW_JOBS` (a third of the cores, AGENTS.md) | `tests/x86_sabotage.py`, `tests/m68k_sabotage.py` | uw |
| VROOMM on UW (S7d): UW's addresses; the EMS cache modelled (stores on eviction, the ring, loads from it) with `cache` and `store` plants; UW's trace (no stub writes or entered addresses): stub state at snapshots, a trap only on a trapped stub, entries by `edges.csv`, residency of the buffer; the manager description re-derived | `tools/vroomm_check.py`, `docs/vroomm.md` | uw |
| The sweep on UW (S7a): UW's startup ranges, units and root code segments by size; the INT 0 thunk; two-form cells (hidden IRET, TEST skip) and the cell walk (class 8); form cells with `@offset+length` templates; far code variables (`SSSS:IP` targets); `--check-annotations` and five plants | `tools/sweep.py` | uw (the plants and two-form cells up) |
| Code writes on UW (S7a): the manager's offsets moved by 2A8DEh plus UW's EMS and stub-word writes; the load segment from `summary.txt`; `vroomm.csv` columns fixed; `smc` and `manager` plants | `tools/code_writes.py` | uw (the column fix up) |
| The surface on UW (S7c): gzipped events, CPU-exception rows, PIT divisor pairing, the AIL driver table, the OPL ports classed before the DSP range, video-memory sites, `--check` and two plants | `tools/surface.py` | uw (the plants and `--check` up) |
| SBFM.ADV in the model (S7e): `DRIVERS`, `driver_table`, root code segments by size, the reference-set corpus tokens, the overlay manager's constants | `tools/uw_model.py` | uw |
| UW's module tags (`SB` for SBFM.ADV) and its driver segment; UW's interrupt handlers and the two non-hardware vectors (S7c) | `translator/emit.py`, `translator/irq.py` | uw |
| `--counts`: execution counts per instruction start, for the hot loops (S7j) | `tools/reference.py` | up |
| The reference machine's Sound Blaster works: no `-silent` (it removes the card) and no `mixer nosound` (the card's digitized sound never completes); `midi mididevice=none`, silent through SDL's dummy audio driver | `tools/pc_run.py` | up |
| DGROUP from each run's load segment (`dgroup`: 822h without the card, 824h with it); the scene check at every run's last snapshot, re-records included (`reference/scenes.csv`, `tools/scenes.py`; `--scenes` for its plant) | `tools/reference.py` | uw (the scene check up) |
| The facing read at the run's DGROUP (`tools/uw_state.py`) | `tools/frame_time.py` | uw |
| SBDIG.ADV in the model: `DRIVERS` | `tools/uw_model.py`, `tools/sweep.py` | uw |
| SBDIG.ADV's module tag `SD` and segment 843Dh, SBFM.ADV's 803Fh at load segment 824h; SBDIG.ADV's IRQ 7 handlers at +04C4 and +052D | `translator/emit.py`, `translator/irq.py` | uw |
| S8 scope: UW.EXE and both drivers in `X86_SCOPE` and `SCOPE`; the INT 0 thunk (578E:04D0) as a code range | `tools/uw_model.py`, `tools/sweep.py` | uw |
| `outs` (6Eh/6Fh) decoded, with its semantics (to port DX from DS:SI) and lowering (`rt_out`), a port access in the footprint proof; boundary and string-layout cases; plants `outsw as outsb` (x86) and `outs reads below [SI]` (68020) | `translator/{decode,sem,lower,irq}.py`, `tests/{test_decode,x86_diff,m68k_blocks,x86_sabotage,m68k_sabotage}.py` | up |
| Run-time operands: `RtImm` (an immediate read from guest RAM) and `Mem.disp_at` (a displacement read from guest RAM), proved by re-decoding with probe bytes (`Program.rt_operands`, generalizing `operand_insn` beyond `mov`); a relocated 16-bit ALU immediate lowered as `#LOADSEG+` | `translator/{decode,lower,emit}.py` | up |
| Self-modified regions the image holds one form of (the longest form fills them): decoded behind an entry guard that compares guest RAM with the image form, the other forms out of line (a whole instruction lowered with every flag stored, a template branching to its own position-independent code, else a stop); `@offset+length` templates and `bb` operands in forms; WC2's start-up switch (`smc_switch_text`) removed | `translator/{image,cfg,emit}.py` | up |
| The exact cell walk (`smc.cells`): each listed cell matched from guest RAM in order, inside the region, lowered with every flag live, a byte operand from `_imm`, any other byte a stop | `translator/{smc,emit}.py` | up |
| cfg: CS stores into decoded code must lie in listed regions (`check_code_stores`), templates are straight-line code to a RET (`check_templates`), the overlapping two-form cells (hidden IRET, TEST skip) flow as both instructions (a run that holds one ends in a branch), a far call to a noreturn routine ends the flow | `translator/{cfg,emit}.py` | up |
| A far jump through a proved complete table (the INT 0 thunk) stops on any other target (`rt_stop_unknown`) | `translator/lower.py` | up |
| `handler_entries`: interrupt handler rows of `entries.csv` must be the listed handlers or non-hardware vectors | `translator/irq.py` | uw |
| `IRQ_PROOF` off: the footprint proof fails on UW's handlers until S9c proves them; the poll points are the loop heads | `translator/gen.py` | uw |
| Long modules split into sections of at most 400,000 lines (vasm 1.9 stops at its pass limit on UW.EXE's 716,000), branches that cross a section made `.l`, a PC-relative reference across sections rejected | `translator/emit.py` | up |
| `tests/audit.csv`: UW's counts and reasons | `tests/audit.csv` | uw |
| Blocks: the guarded regions (every listed form, an unlisted one), the exact cell walk (snapshot images, random chains, unknown cells, the bound), and the far table's targets and a stop; WC2's start-up switch cases removed; plants `guard misses the image's own form`, `guard runs another form unchecked`, `cell walk admits one past the region`, `cell walk operand read from the opcode` and `far table dispatches any target` replace `start-up switch runs its first form` | `tests/{m68k_blocks,m68k_sabotage}.py` | up |
| The `forms` and `blocks` corpora in `make test`, the block test in eight shards; `test_sync_set` (new) | `Makefile` | uw |
| Blocks: one flat image without the code sections' directives; a guarded region's whole bytes patched (the slot's byte past its RET); an operand after a call (its return site starts no block) compared from the instruction holding it; operand and guarded regions in no generated code named, not compared | `tests/m68k_blocks.py` | uw |
| `test_smc_flow`: the fixture's `guard_nodes`; a guard node takes every flag | `tests/test_smc_flow.py` | up |
| The EMS model: `rt_ems_seg` makes the frame bytes a DS or SS window reaches current (ems.c `rt_ems_segments`), so an ES store through the store and a DS read of it after a DS load agree (UW.EXE+07F00; before, the shadowed bytes stayed inverted) | `tests/m68k_diff.py` | up |
| `rt_start` runs under `plat_exit`'s unwind (`amiga_guest_start`): a loud stop in the start (UW's launch before S9a) unwound to an unset stack and faulted in ROM; `GUEST_START_UNGUARDED` restores the old call for the smoke's plant | `src/platform/amiga/{amiga_run.s,amiga_platform.c,amiga_platform.h}` | up |
| The smoke fixture with the program: the start's loud stop (`UW_SMOKE_STOP`), then the clean return to `start.c` (`UW_SMOKE_OK`); host and Amiga smokes (`tests/host_smoke.py`, `tests/test_amiga_smoke.py`, this port's own) check the program image's start to the launch's stop, with plants | `amiga/diag_smoke.gdb` | uw |

Still WC2's facts in the imported code, re-derived in their step: the launch environment,
BIOS data area and memory chain of `src/runtime/machine.c` and the game directory
`C:\WING2` and `WC2.EXE` in `machine.c` and `dos.c` (S9a, from the host references); the
cost model's coefficients (`tools/cost_model.json`, S9f).
