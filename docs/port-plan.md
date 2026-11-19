# Port plan (draft)

Nothing here is decided: the approach, the donor and the target are open owner decisions
([design](design.md)). This page collects what the three earlier DOS→Amiga ports learned,
so the plan made after open work items 1–4 starts from their end state and not from their
first attempts. Each fact names the project and document it comes from; re-read the source
at the commit pinned in `manifest/references.tsv` before relying on a number. Facts about
those games are theirs until re-derived here. The shared method is AmigaXDev's
`docs/playbooks/new-port-playbook.md`, §2–§14, "x86 translated or recovered".

## What the earlier ports have

| Port | State at the pinned commit | Take from it |
|---|---|---|
| Secret Weapons of the Luftwaffe (SWOTL) | Released (1.2). The root of the lineage: 8086 decoder, IR and Unicorn differential, 68020 backend, host lockstep, asynchronous IRQ0, EMS, cell-walk self-modifying code, OPL→Paula re-hoster (`fm_paula.c`, Nuked OPL oracle `fm_check.cpp`), prerendered FM effects, WHDLoad and Installer 43 release tooling | the release and WHDLoad tooling, the FM re-hoster, the measured dead ends (`docs/speed-plan.md` §10), the speed method (`docs/perf-method.md`, `tools/cost_meter.py`) |
| Wing Commander 2 (WC2) | Gate 6 (whole game in lockstep), Amiga display and input, native installer helper | Origin-specific pieces: the `INSTALL.DAT` file table, the Origin container and its LZW and speech codecs (`tools/origin_pak.py`), Borland VROOMM overlays (`docs/vroomm.md`, `tools/bc_exe.py`, `tools/vroomm_check.py`), runtime-loaded `.DRV` drivers (`docs/drivers.md`), the Sound Blaster DSP/DMA/IRQ 7 model, the INT 15h keyboard intercept; the feasibility method (`docs/feasibility.md`); the import discipline (`docs/upstream.md`) |
| X-Wing | Gate 6, music and effects on Paula, native installer for the user's floppies | the newest translator (80186/286 forms) and test ladder, the scripted DOSBox-X with its pinned-tree check (`tools/dosbox_x.py`, `tools/patches/`), the install and configure scripts (`tools/dos_reference.py`, `tools/dos/*.script`), the milestone table and image proof, the native installer with a FAT12 reader (`tools/install-data/`), `tools/hunk_relocs.py` |

Wing Commander 2 reached gate 6 about two and a half weeks after setup by copying SWOTL
whole at one commit and taking X-Wing's 80186 work, not by rewriting (WC2
`docs/port-plan.md`). The pattern to repeat: copy as-is at one pinned commit, make one
mechanical rename commit (`SWOTL_`→`WC2_`, here `UW_`), empty the annotation tables to
their headers, drop the donor's game-specific modules, put a "rules apply, facts are the
donor's until re-derived" banner on copied docs, and log each later change to an imported
file in `docs/upstream.md` so that fixes can flow back. Check the sibling ports' newer
commits before building any surface; bugs crossed between them that way.

## Choices the donors made late, made here first

| Choice | Why (source) |
|---|---|
| The final register and memory contract before any generation: byte-reversed guest RAM with biased segment bases in a1–a3, AX CX DX BX SP BP in d0–d5 with SP/BP mirrored (offset ^ 7FFFh), SI/DI in a4/a5, upper words undefined, virtual flags fused with the next reader's CCR | SWOTL changed it on days 8–10, which re-plumbed the harness and retired about 10 sabotage plants (SWOTL `docs/speed-plan.md` §8) |
| Asynchronous IRQ0 from a CIA-B timer programmed from the guest's PIT divisor, on a private guest stack, with a generation-time footprint proof, a host monitor and an "in service" guard | SWOTL's first design polled at every loop head (5.15% of all cycles) and native routines needed exact-poll contracts that were later thrown away; the handler reaches STI before EOI, so a tick can re-enter it (SWOTL `docs/irq-plan.md`) |
| Fix the test sync set (loop heads included) and the `irq0-backlog` patch before recording long references; record a `polls=` fingerprint with each re-recording | each change of the sync set re-recorded all 94 SWOTL references twice; deferring ticks to the footprint points alone moved the original's trajectory (SWOTL `docs/irq-plan.md`) |
| An EMS map is a page-table change, with lazy frame pages and ES-guarded store accesses | SWOTL found EMS copies at 25% of CPU in heavy scenes on day 21; WC2's lazy pages cut copies from 82 MB to 5.7 MB to one milestone |
| Present at the game's own last per-frame call (its mouse poll, for these games), dirty rows from guest stores inside driver-call brackets, never from comparing frames | SWOTL measured shadow-frame comparison as a dead end |
| A deterministic cost meter on the target before the first speed step; price steps in code bytes and data accesses, not instructions | SWOTL's speed round 1 stalled on trajectory modes and layout noise (SWOTL `docs/speed-plan.md` §5) |
| FM effects prerendered from the driver's own OPL writes; live FM for music through the re-hoster | live FM gunfire cost about 19M cycles a shot in SWOTL; real-time software OPL took 15–35% of the CPU |
| Host-lockstep memory hooks in C, stopping at the first difference, with a watchdog | WC2's Python hooks were too slow and moved to C in P6 |
| Keys, mouse and snapshots triggered on the Nth visit of a guest instruction (a poll site), never DOSBox-X `autotype` | `autotype` runs on host wall time and lost or misplaced keys (X-Wing `docs/dos-reference.md`, SWOTL `docs/pc-reference-loop.md`) |
| The patched DOSBox-X tree pinned and verified before every run: HEAD at the pinned tag's commit, the patch series equal to every touched file, the binary newer than its sources | X-Wing `tools/dosbox_x.py`; SWOTL and WC2 pinned only a tag |
| Validation scoped by dependency, with `t-NAME` / `t-sab-NAME` pairs and logs in `tmp/test/` | SWOTL's full `make gates` takes hours |
| The release-test matrix (CPUs, chipsets, PreLoad on and off, Installer 43 modes) built before the first release | WC2 `docs/port-plan.md` C7 |

## Settle these about this game first

These decide whether the donor fits. Answer them from the files and the reference, with
evidence classes, before copying anything (open work 1–4).

- **CPU mode.** Every inherited decoder is 16-bit real mode: SWOTL's 8086, X-Wing's and
  WC2's 8086 + 80186. A census of operand- and address-size prefixes (66h, 67h), 0Fh
  opcodes and 186/286 forms by byte-pattern frequency against chance (X-Wing
  `tools/census.py`) says whether the game needs 386 instructions, 32-bit registers or a
  DOS extender. Any of those breaks the "upper words undefined" register contract and
  changes the approach. This is the first technical question.
- **Installer and packing.** Whether disk 1 has Origin's `INSTALL.DAT` table and Origin
  containers (WC2 `docs/source-inventory.md`), an INSTALIT `05 '[PVM]'` catalog (SWOTL,
  X-Wing) or something else. Read the method per record. Whether the executable is packed
  (`python3 -m amigaxdev.dos.mz_info`). Whether file names are unique and volume labels
  equal across the disks (WC2 then mounted one union directory as A:).
- **Configuration.** Which program writes the sound and memory configuration. X-Wing's
  game was silent without the configuration file the installer's second run wrote; pin
  that file separately.
- **Overlays and loaded modules.** Borland VROOMM (FBOV, INT 3Fh stubs: WC2 `tools/bc_exe.py`),
  Microsoft or Phoenix overlays (X-Wing, SWOTL), the game's own manager, or none. Modules
  loaded with INT 21h AX=4B03 are read by the emulator, not the guest, so the tracer must map
  them at the call (X-Wing). Map drivers by their ports and callers, never by name: WC2's
  plan guessed two VGA drawing drivers to be sound drivers.
- **Memory services.** Conventional, EMS (INT 67h) and XMS (INT 2Fh 4300h/4310h) use and
  rates. No donor implements XMS. Answer every service as the reference emulator does
  (EMS page order, MCBs, INT 33h, BIOS keyboard), so guest RAM compares directly.
- **Video.** Mode 13h, or an unchained (mode X) layout with plane-mask writes, which changes
  dirty tracking and the c2p input. Whether the game spins on 3DAh: WC2's profile spent 28% of
  its time in that spin, and a port read cost 364 cycles.
- **Input.** The game is mouse-driven (INT 33h). DOSBox-X counts mickeys differently from a
  real mouse (SWOTL: 2 vertical per count; X-Wing: mode 13h horizontal doubled); the pointer
  becomes a sprite (AmigaXDev playbook §9).
- **Sound.** The driver files and their ABI: Origin's own (WC2), AIL-style, or direct OPL
  and Sound Blaster code. An AdLib path that writes 388h/389h fits SWOTL's re-hoster; MT-32
  is covered by no donor.
- **Copy protection.** Whether there is any; if so, answer it from the key script under the
  pinned DOS clock with a wrong-answer control, and bring the bypass to the owner as a
  decision (X-Wing `docs/design.md`).
- **Shortcuts for reference routes.** The game's own debug switches, found in its argument
  parser (WC2's `Origin -k`), shorten deterministic routes without patching the game.
- **Cost.** A texture-mapped first-person renderer, which none of the donors had. Measure
  before the owner sets the CPU (shared playbook §2, "Price the target").

## In the shared docs

The generic lessons behind this plan are in AmigaXDev's shared docs
(`~/.local/share/amiga/docs/`), at the commit in `manifest/references.tsv`:

- the reference loop, its DOSBox-X build, patches, installer scripts, input, clocks and
  milestones: `reference/dos-reference.md`;
- the CPU-mode census, real-mode semantics and Unicorn's quirks: `reference/x86-real-mode.md`;
- the feasibility estimate before the owner sets the CPU, with the donors' measured
  ratios: `playbooks/new-port-playbook.md` §2, "Price the target";
- copying from a sibling port: the same playbook, §6, "Starting from a sibling port".
