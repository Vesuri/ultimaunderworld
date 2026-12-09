# Port plan

The plan from here to a release, step by step. Nothing in it is decided until the owner
says so in [design](design.md); the plan names the two points where the owner decides and
the default for each. Each step names what it copies, its track, its budget and its exit.
The acceptance checks of the near steps are in [open work](open-work.md), the only queue.
The shared method is AmigaXDev's `docs/playbooks/new-port-playbook.md` and
`docs/reference/dos-reference.md`. Facts about the sibling ports come from their
repositories at the commits in `manifest/references.tsv`; re-read the source before relying
on a number.

## What the disks already say

A read-only inventory on 2026-11-19 ([source inventory](source-inventory.md)) found:

- `UW.EXE` is a Turbo C++ 1990 program with Borland VROOMM overlays (an `FBOV` block after
  the load image, 667 `INT 3Fh` byte patterns). Wing Commander 2 modelled the same
  overlay manager.
- A linear sweep against a random control shows no 386 or x87 code above chance and 80186
  forms present (INFERRED until S7's recursive descent). The sibling translator's
  16-bit real-mode contract fits, so **the approach is the siblings' approach**.
- The installer is Origin's (`INSTALL.EXE`, `INSTALL.OLB`, a text `INSTALL.DAT`), and the
  data are 46 ordinary LHA archives (315 `-lh5-`, 11 `-lh0-` members). The native installer
  needs a FAT12 reader (X-Wing has one) and an lh5 decoder, not a proprietary codec.
- Sound comes from runtime-loaded AIL-style `.ADV` drivers (AdLib, Sound Blaster and Pro,
  Pro Audio Spectrum, MT-32, PC speaker, Tandy), XMIDI music and VOC speech;
  `UWSOUND.EXE` writes `data/uw.cfg`.
- The program probes EMS and XMS. No sibling implements XMS.
- It sets mode 13h and writes the VGA sequencer at seven sites, possibly an unchained
  layout. S7 settles which.
- New to this port: a texture-mapped first-person renderer. None of the donors had one.

## Where the siblings' calendar time went

| Port | Correctness (gates 1–6) | After that | The big sinks |
|---|---|---|---|
| Secret Weapons of the Luftwaffe | 3 days, from scratch (10-02 to 10-05) | speed: 22 days, about 160 commits (44%), and the 240 ms bar never met; then four releases in four days driven by tester reports | speed verdicts lost in noise until a deterministic meter existed (round 1, about 25 commits); the register contract changed on days 8–10; IRQ polling replaced by asynchronous delivery after about 6 days and 94 references re-recorded several times; EMS copies found 18 days into speed work; `make gates` (18–85 min) run on about 98 speed steps |
| Wing Commander 2 | import 11-01, gate 6 11-17; about 13 active days, with no commits 11-02 to 11-08 | alpha 11-19, silent, 2.2× too slow on a 68030/50; speed not started | m5/m6 lockstep for about 57 h: Python memory hooks took 70% of a run, and failing runs continued 14,000–40,000 s past the first difference; five re-recordings after sync-set changes; a console-wait deadlock (about 24 h) |
| X-Wing | P0 11-01, gate 6 11-12 | Paula audio 11-14 to 11-16, alpha 11-19; speed not started | a Mac detour and idle gaps (about 6 days); copy protection about 2 days, including re-recording every reference past the bypass; lockstep from boot (m14: 11,787 s, against 2,355 s resumed from a save); EMS redesigned after gate 6 (1.5 days); code the traces missed (3,120 starts) found at run time |

Copied correctness work is fast: days, not weeks. The calendar went to six things:

1. speed work without instruments, with full gates after every step;
2. long from-boot lockstep runs that did not stop at the first difference;
3. re-recording references after changing something they depended on;
4. contracts decided late: registers, interrupts, EMS and the bypass;
5. idle days waiting for direction;
6. release fixes after testers found them.

Each of the rules below answers one of these.

## Rules that save calendar time

1. **Copy at one commit, never rewrite.** The donors' synthetic tests prove the import
   before any game work starts. Before building any surface, check the siblings' newer
   commits (AGENTS.md).
2. **Make the donors' late choices on day one.** See [the table](#day-one-choices) below.
3. **Record each reference once.** Fix five things before the first long host reference:
   the cycles, the sync set with its loop heads, the trace patch, any bypass, and the
   machine shape. A change to the sync set means one `--stale-polls` pass and one
   re-record, with the `polls=` fingerprint recorded each time.
4. **Short milestones, seeded from the game's own saves.**
   - The target is 10 minutes of host lockstep per milestone. A milestone over 30 minutes
     is split.
   - Long routes become chains: the reference writes a save at the end of a milestone, the
     save is pinned, and the next milestone loads it (X-Wing `reference/seeds.csv`, resume
     `a570445`).
5. **Stop at the first difference.** Host lockstep takes the C memory hooks and the
   first-problem watchdog from the import (WC2 `tests/memwatch.c`, `e3f0f07`). A failing
   run reports in minutes, not hours.
6. **Validate in tiers, and never twice for the same inputs.**

   | Tier | When | Contents | Budget |
   |---|---|---|---|
   | 0 | every edit | lint, regeneration check of the touched modules, the touched unit tests | < 2 min |
   | 1 | every commit | the `t-NAME`/`t-sab-NAME` pairs the change reaches through its callers and contracts, and the shortest milestone that runs it | < 15 min, parallel |
   | 2 | phase gates and releases only | everything, from scratch | background, nice 10 |

   - The check runner stores each pass under a hash of the check's declared inputs.
     Translator changes key on the sorted `; body` lines of the generated code, after WC2's
     rule.
   - `make status` shows every check as green, red or stale. A new session reads it
     instead of re-running green checks to be sure.
   - Tier 2 ignores the stored results. At each gate, a stamp audit re-runs a sample of
     stamped checks and fails on any disagreement. That audit is the control for a missing
     input declaration.
   - Plants run at the shortest milestone where they fire, in parallel, stop at the first
     caught batch, and reuse the recorded x86 side (SWOTL `38d2f88`, `0661b66`,
     `1c0857e`).
7. **Speed work runs on instruments, not gates.**
   - The deterministic cost meter comes with the import.
   - Profiles cover six workloads from the first vertical slice.
   - A speed step is checked by the meter A/B, the changed routine's differential and the
     shortest milestone that runs it. Tier 2 runs once, at the end of a round.
8. **Price before choosing.**
   - The feasibility probe runs before the owner sets the CPU, and the renderer gets its
     own estimate.
   - The owner sets the speed bar from that evidence, so the speed phase has a reachable
     end.
9. **Two batched owner decisions, each with defaults.** Decision 1 comes now, decision 2
   after feasibility; a copy-protection bypass is a third decision only if the game has
   one. Each is a short question with a default. No step waits idle where the default can
   be reversed later.
10. **Parallel tracks.** The tracks touch disjoint files, so two sessions can run at once:
    - A: the reference;
    - B: the import and the translator;
    - C: the release tooling;
    - D: audio.
11. **Find statically what traces miss.** S7 reads data tables, far pointers, VROOMM
    stub targets and driver entry tables, so untranslated code is not found at run time.
12. **The release matrix before the first release:**
    - CPUs up to the 68060, including the mouse rate at high frame rates;
    - every supported chipset;
    - PreLoad on and off;
    - every Installer 43 mode;
    - preserved saves;
    - a lint for volatile custom-chip pointers.
13. **Long runs never block.** They go in the background while the next queue item
    proceeds. A run's first difference arrives within minutes, from the watchdog.

## Donors

The base donor and the file sets, as the owner chose them in decision 1:

| What | From | Why | Imported |
|---|---|---|---|
| **Base**: the translator, with SWOTL's lineage, X-Wing's 80186 decoding, semantics and lowering, and VROOMM dynamic CS. The runtime: DOS, BIOS, lazy EMS pages, PIC/PIT, INT 33h, Sound Blaster DSP/DMA/IRQ, the INT 15h intercept. Host lockstep with C memory hooks and the watchdog; the Amiga replay; `cost_meter.py`, `frame_time.py`, `bc_exe.py`, `vroomm_check.py`, `indirect_review.py`; the WHDLoad slave and the release audits | Wing Commander 2 `bd4f356` | The closest program shape: Borland VROOMM, Origin installer, EMS, runtime-loaded drivers, Sound Blaster. VROOMM support sits deep in the translator, so it is the part that is hardest to move. Merging the base into X-Wing's translator would be the bigger job | S4: `3115328` (code), `a2a85ea` (docs); `bc_exe.py` and the loader model in S5; `frame_time.py` adapted in S6. The WHDLoad slave and the release audits wait for S12 |
| The DOS reference tooling: `build_dosbox_x.sh`, `build_dosbox_x_debug.sh`, `dosbox_x.py` (tree check), the generic patches plus `script`, `key-wait`, `retrace` and `watch`, `dos_reference.py`, `pc_run.py`, `reference.py`, the milestone and seed tables, `dos-play`. Also resume from a save, the native installer's FAT12 reader, the 0.1 release pipeline, and the translator fixes made after WC2's import (diffed and logged) | X-Wing `4094375` | Self-contained files that move easily. WC2 pinned only a tag and has no script patch | S2, S3 and S5 (each file's provenance line); the translator fixes in S4, `bfb6043`; resume from a save and the release pipeline wait for S9 and S12 |
| `fm_paula.c`, `fm_check.cpp` (Nuked OPL oracle), prerendered effects, the speed method (`docs/perf-method.md`) and its measured dead ends (`docs/speed-plan.md` §10), the native-replacement table (`docs/native-plan.md`), the release matrix | Secret Weapons of the Luftwaffe `b6fbf17` | The only released sibling, and the only one that did a speed phase | S4: `14ac81f` (the re-hoster, `fm_check`, the speed and native docs); the release matrix in S12; the prerendered effects not taken (S11d: effects re-hosted live, owner 2026-12-01) |
| The framework, install-data, kalms-c2p, `amigaxdev.release`, the playbook and DOS references | AmigaXDev `b6d666f` | Shared. Switch to its DOSBox-X build, OPL re-hoster, FAT12 reader and Unicorn binding when they land (its open work 1–5) | S4 uses WC2's vendored framework copy (`src/platform/amiga/framework/README.md`); the rest when its step needs it |

The alternative is X-Wing as the base. It has the newest translator and reference tooling
but no VROOMM support. WC2's VROOMM translation (stub cells, dynamic CS, frames rewritten
along the BP chain) would then have to be merged into it.

## The steps

Budgets are in working days. They come from the siblings' measured durations and act as
timeboxes: a step at 1.5× its budget stops, the blocker goes into open work, and the
approach is reviewed (with the owner if it touches a decision) instead of ground through.

The critical path to a playable alpha runs through S1, S2, S3, S5, S7, S8, S9, S10 and S12,
about 13–14 working days. S4 runs beside S2–S3, S6 inside S5, S11
beside S10, and track C from S3 on. The speed phase (S13) follows; its length
depends on the bar from decision 2.

### Step IDs

Decisions are D, steps S, substeps take a letter. Open work names its items by these IDs.

- **D1** approach, donor, scope, reference PC (done). **D2** Amiga CPU, chipset, memory,
  sound, speed bar (after S6). **D3** copy-protection bypass (only if S5f finds a check).
- **S1** inventory (done): a boot sectors, labels, file SHA-256; b LHA members by two decoders;
  c MZ header and FBOV; d census against a control; e planted corrupt byte fails.
- **S2** DOSBox-X (done): a patches; b game patch; c build scripts; d tree check with
  plants; e `make dos-emulator`, `make dos-oracle`.
- **S3** install and play (done): a scripted installer; b pinned tree, two installs identical;
  c missing-disk control; d configure per sound card; e installed files against LHA
  members; f `make dos-play`, `make dos-shell`.
- **S4** P0 import (done): a commit per donor file set; b rename; c tables emptied, game modules
  dropped, banners; d rules, phases, design marked kept or changed; e tiered runner and
  `make status`; f donor tests pass, plants fail.
- **S5** P1 reference: a milestones; b poll-site input; c captures reproduce; d image
  proof; e pinned saves as seeds; f copy protection; g version from the screen;
  h `make dos-run`, `dos-shot`, `dos-play FROM=`.
- **S6** feasibility: a frame-time probe at N and 2N; b EMS/XMS rates; c renderer
  instructions per frame; d CPU estimates for D2.
- **S7** P2 map: a traced reach; b executed census; c DOS, BIOS, port, video surface;
  d overlay model; e sound driver interface; f static tables and far pointers; g code
  writes; h video layout; i debug switches; j renderer hot loops.
- **S8** P3+P4: a missing 80186 forms; b whole-program generation; c instruction and block
  differentials; d final sync points.
- **S9** P5 slice: a host lockstep to the 3D view; b Amiga replay under FS-UAE; c timer
  interrupt proofs; d EMS paging; e six-workload profile; f cost-meter baseline.
- **S10** P6 whole game: a milestone chain from saves; b remaining services; c unreached-path
  review; d resume checks.
- **S11** P6b platform: a display; b mouse and keyboard; c music FM→Paula; d prerendered
  effects; e digital speech; f `make amiga-play`.
- **S12** 0.1 alpha: a native installer (FAT12, LHA); b configuration; c WHDLoad slave;
  d Installer 43 script; e release audit; f release matrix.
- **S13** P7 speed rounds: a profile; b price; c implement; d measure and targeted checks;
  e round-end validation.
- **S14** 1.0.

### Decision 1 (owner, 2026-11-19)

Decided as proposed ([design](design.md)):
- the approach: translate offline to 68020 assembly;
- the base donor and file sets (above);
- the scope: through the 0.1 alpha;
- the reference machine shape.

The machine:
- the pinned DOSBox-X, 386 normal core, `cycles=fixed 12000` (SWOTL's and WC2's value, the
  one their translation ratios were measured against; X-Wing used 30,000);
- 640 KiB plus EMS, with XMS off unless the game needs it;
- Sound Blaster FM and digital, and a mouse.

### S1. Inventory as a make target (track A, ½ day)

Done: `make inspect` (`tools/dos_inspect.py`) reads the boot sectors, labels and files with
its own FAT12 reader, and decodes every LHA member with 7-Zip and LHa for UNIX. Both
decodings must be equal and match the header's CRC-16. That pair is the oracle for S12's
native decoder. It also reads the MZ header and FBOV block (WC2 `tools/bc_exe.py`) and runs
the census against a random control. It pins `manifest/dos-disk-files.sha256` and
`manifest/dos-lha-members.sha256`; the plants are in `make test-dos`.

### S2. The pinned DOSBox-X (track A, ½ day)

Done: X-Wing's build scripts, tree check and patches, renamed `UW_`, plus WC2's `idle-irq`
patch, on tag `dosbox-x-v2026.08.31` at `4f19017c`, built under `~/.local/src/`. The game
patch is a skeleton: the root module from the MZ header, the overlay file mapped as data, and
no SWOTL PLINK probe. VROOMM overlay events wait for S5, which measures the overlay
manager's addresses. `make test-dos` checks the tree and plants an edit to a patched file, a
stale binary and a stray edit.

### S3. Install, configure, play (track A, 1 day)

Done ([source inventory](source-inventory.md#the-installed-tree)):
- `make dos-install` scripts Origin's installer across three disk swaps, choosing Sound
  Blaster music and speech and animating cut scenes. That is every `INSTALL.DAT` group but
  the static cut scenes, which exclude the animating ones. Two installs are identical, and
  a missing disk 3 fails.
- `make dos-configure` reconfigures a copy for the AdLib; only `DATA\UW.CFG` changes. The
  Sound Blaster variant is the installed tree.
- `make dos-compare`: 290 of 297 installed files are LHA members, six are disk 1's files,
  and `UW.CFG` is written. The native installer is a FAT12 reader, an lh5 decoder, the
  install table and a `UW.CFG` writer.
- `make dos-play` and `make dos-shell` ([Running the original](#running-the-original)).

### S4. P0, the import (track B, 1 day, beside S2–S3)

Done ([upstream](upstream.md)), unchanged in method from the siblings' imports:
- one commit per donor file set at its pinned commit: WC2 `bd4f356`'s translator, runtime,
  host and Amiga layers, tests, tools and launchers (`3115328`) and its contract docs
  (`a2a85ea`); SWOTL `b6fbf17`'s FM re-hoster, `fm_check` and speed docs (`14ac81f`); X-Wing
  `4094375`'s translator fixes after WC2's merge, diffed and logged (`bfb6043`); then the
  mechanical rename to `UW_` (`52b4224`);
- the annotation tables at their headers, WC2's game modules and facts left out or
  emptied, banners on the copied docs;
- the translator rules in `AGENTS.md`, `docs/phases.md` mapped to these steps, and
  `docs/translator-design.md` with each decision marked kept (none changed);
- the tiered check runner: `tools/checks.py` over `tests/checks.csv`, results stored by the
  hash of each check's declared inputs, `make status`, `check-run` and `check-audit`.

The exit, met: `make test` and `make test-sabotage` pass with the empty scope and their
plants fail; `make gen-check` regenerates byte-identically; the empty host build boots and
quits on Unicorn (`tests/host_smoke.py`) and the empty Amiga build under FS-UAE (`make
smoke`), each with plants; `make status` lists every check the Makefile runs; a changed
declared input makes a stored result stale, and the stamp audit of a check with an
undeclared input fails (`tests/test_checks.py`). The imported tests that need a module in
scope wait for their step ([upstream](upstream.md#imported-tests-not-yet-in-make-test)).

### S5. P1, the reference loop (track A, 2 days)

- Milestones from the MZ entry through:
  - the intro and the main menu;
  - character creation;
  - the first level's 3D view;
  - a walking and turning route;
  - inventory, combat, a conversation and the map;
  - saving and loading;
  - a cutscene;
  - a level change.
- Input on the Nth visit of named poll sites: the INT 33h poll, the keyboard check, the
  frame.
- Captures: RAM, VRAM and DAC, reproduced in a second invocation, with the image proof
  covering the root, VROOMM overlays and loaded drivers.
- The reference writes saves at chosen milestones; they are pinned and seed later ones.
- Synced host references wait for S8's final sync set. S5's milestones are
  state-based and cheap.
- If a copy-protection question appears: answer it by script with a wrong-answer control,
  bring the bypass to the owner, and record every later reference with the bypass applied
  from the start.
- Read the release version from the screen.

### S6. Feasibility and decision 2 (½ day, as soon as S5 reaches the 3D view)

- Run WC2's frame-limiter probe (`tools/frame_time.py`) on the heaviest early scenes at N
  and 2N cycles.
- Measure EMS and XMS call rates, and the renderer's x86 instructions per frame.
- Estimate each target CPU from the donors' ratios (DERIVED).
- Put to the owner: CPU, chipset, memory, sound and the speed bar. Until then the default
  model is the donors' 68030/50 AGA, with the 68040 and 68060 priced too. Nothing waits on
  this decision.

### S7. P2, the map (track B, 1 day)

- Recursive descent over the root, every VROOMM segment and every loaded driver.
- The census from executed code:
  - confirm no 386 forms;
  - list the 80186 forms the decoder lacks;
  - find any CPU probe and pin its path.
- The external surface: INT 21h, 67h, 2Fh (XMS), 33h, 10h, 16h and 1Ah; VGA, PIT, PIC,
  keyboard, Sound Blaster and OPL ports.
- The VROOMM model replayed over every trace, with plants (WC2 `vroomm_check.py`).
- The driver ABI from ports and callers, never from file names.
- Static data tables and far pointers.
- Code writes, classified.
- Mode 13h or unchained, from the VGA aggregates.
- Spin-waits.
- The argument parser's debug switches, which shorten routes.
- The renderer's hot loops, named from executed counts as native-table candidates.

Exit: gate 2 (static and live agree; no executed byte unclassified).

### S8. P3 and P4, semantics and backend (track B, 1 day)

- The donor's decoder, semantics and lowering. Add any forms S7 found missing; X-Wing's
  decoder rejects `pusha`/`popa`, `bound` and `ins`/`outs`. Each new form gets boundary
  cases and plants.
- Generate the whole program, then run the regeneration check, the 68020 differential and
  blocks from every executed leader.
- Fix the sync set with its loop heads and record its fingerprint.

Exit: gates 3 and 4.

The exit, met: `make test` and `make test-sabotage` pass with UW.EXE and both drivers in
scope and their plants fail; `make gen-check` regenerates byte-identically; the audit counts
hold (`tests/audit.csv`); the sync set's 1,166 loop heads carry their fingerprint
(`tests/sync-set.csv`). What it added is in the [map](map.md#how-the-translation-covers-it-s8)
and [upstream](upstream.md).

### S9. P5, the vertical slice (2 days)

- Host lockstep from the entry to the 3D view; the synced host references recorded once.
- The Amiga replay to the 3D view drawn by generated code.
- The IRQ footprint proofs for the game's timer, the driver's timer and the keyboard.
- Lazy EMS pages measured.
- The first target profile on six workloads, split into runtime, generated code, c2p and
  interrupts:
  - the view standing still;
  - walking;
  - turning;
  - combat;
  - inventory;
  - a cutscene.
- The cost meter's baseline.

Exit: gate 5.

### S10. P6, the whole game in lockstep (4 days)

- The milestone chain to the end of the game, each link under 30 minutes and seeded from
  pinned saves.
- Services completed:
  - DOS file writes for saves;
  - EMS;
  - XMS, if the machine has it;
  - the reference's INT 33h semantics and BIOS keyboard.
- Every indirect site no trace ran is reviewed and guarded.
- Resume fingerprints in place.

Exit: gate 6 (every milestone in lockstep; the plants fail).

### S11. P6b, the Amiga platform (tracks B and D, 3 days, from S9, beside S10)

**Display:**
- AGA through c2p;
- dirty rows from guest stores inside the driver-call brackets;
- presentation at the game's last per-frame call;
- an unchained layout in the c2p input, if S7 found one.

**Input:**
- the mouse at the reference's mickey ratio;
- the pointer as a sprite where the game's cursor allows;
- the keyboard map.

**Audio:**
- the FM driver's OPL writes go through SWOTL's re-hoster for music;
- effects are prerendered from the driver's own writes (decided once, not done twice);
- digital VOC goes through WC2's DSP/DMA model to Paula;
- `fm_check` runs against Nuked OPL.

Exit: the display, input and audio contracts of playbook §11 on the target.

### S12. The 0.1 alpha (track C, 1–2 days; prepared from S3 on)

- The native installer helper: X-Wing's FAT12 reader plus an lh5/lh0 decoder. It must
  match S1's two host decoders and the pinned installed tree, and refuse a bad CRC-16.
- The configuration written from the documented choice.
- WC2's KickEmu slave, with memory measured.
- An Installer 43 script.
- The release audit, scanning both forwards and byte-reversed.
- The release matrix (rule 12).

Exit: playbook §14's release list without the speed bar, labelled alpha.

### S13. P7, speed (rounds of at most 2 days until decision 2's bar)

Read SWOTL's measured dead ends first. Each round:
1. Profile matched workloads.
2. Name the work a change removes and price it.
3. Implement, in this order:
   - translator improvements first, since they upgrade every routine;
   - then native replacements for the renderer's loops, each with its x86 routine as the
     in-process oracle;
   - then EMS, c2p and interrupt costs.
4. Check with the meter A/B, the routine's differential and the shortest milestones that
   run it.
5. Run tier 2 when the round ends.

### S14. 1.0 (1–2 days after the bar is met)

Exit: playbook §14 in full.

## Running the original

The siblings' developer surface, delivered in S3 (play) and S5 (runs). Play uses the
same pinned, tree-checked DOSBox-X binary with its patches disarmed, so what a person plays
is the reference machine.

| Command | Does | Step |
|---|---|---|
| `make dos-play` | opens a window, with sound, on a persistent play copy (`tmp/dos/play/`) made from the pinned configured install, so saves survive; the reference machine at real-time speed. `CYCLES=` gives a faster PC; `SOUND=sb\|adlib` picks the configured variant | 3 |
| `make dos-play FRESH=1` | starts over: the old play copy moves to `.replaced/` | 3 |
| `make dos-shell` | a DOS prompt in the play copy (`UWSOUND`, `INSTALL`, experiments) | 3 |
| `make dos-play FROM=m07-save` | the play copy with the pinned saves that milestone writes or loads (a differing slot moves to `.replaced/`) | 5 |
| `make dos-run M=m05-level1` | a headless milestone run, checked against its pins, in `ref/dosbox/runs/` | 5 |
| `make dos-shot M=m05-level1` | the same, with a PNG of each snapshot (the unchained page on screen) | 5 |
| `make dos-reference` | every milestone in `reference/milestones.csv` against `manifest/milestones.sha256`, with the image proof over the root, the VROOMM overlays and the drivers and the scene of `reference/scenes.csv` at each last snapshot | 5 |
| `make status` | every check: green, red or stale, with its input hash | 4 |
| `make amiga-play` | the port in an FS-UAE window | 11 |

## Settle these about this game

| Question | Known now | Settled in |
|---|---|---|
| CPU mode | settled (MEASURED, S7): a CPU probe finds a 386 and takes its path, but no executed instruction is a 386 or x87 form; 80186 forms executed (push imm, shifts by imm, `leave`, `outsb`) ([map](map.md#the-cpu-measured-the-executed-census)) | — |
| Installer | settled (MEASURED, S3): Origin's installer extracts the LHA members, copies six disk 1 files and writes `DATA\UW.CFG`; static and animating cut scenes exclude each other | — |
| Overlays | settled (MEASURED, S7): Borland VROOMM with its EMS cache, WC2's model replayed over every trace with 0 violations ([vroomm](vroomm.md)) | — |
| Drivers | AIL `.ADV` drivers through the game's dispatcher (MEASURED, S7, [drivers](drivers.md)); the reference machine's Sound Blaster does not answer, so only SBFM.ADV's detection is mapped | the reference-machine item in [open work](open-work.md) |
| Memory | EMS (`INT 67h`, `EMMXXXX0`) and an XMS probe (`AX=4300h`, `4310h`) in the code (byte patterns) | S5: which the game uses with which machine; then the machine shape |
| Video | settled (MEASURED, S7): mode 13h unchained, two pages flipped by CRTC start, per-plane map-mask writes, DAC by `rep outsb` after the retrace wait ([map](map.md#surface-highlights-measured-the-tables-are-in-the-surface)) | — |
| Input | the game's own IRQ1 handler (60h), INT 33h, and a game-port poll at start-up (MEASURED, S7) | S10: the reference's INT 33h and keyboard |
| Timer | PIT writes in the game, the drivers, or both | S9: footprint proofs |
| Sound | the device list and `data/uw.cfg` (MEASURED strings) | S3 and 11 |
| Copy protection | no evidence in `UW.EXE`'s strings; `STRINGS.PAK` is compressed, so that proves nothing | S5 |
| Cost | a texture-mapped renderer, unmeasured | S6 and 9 |

## Day-one choices

These are the choices the donors made late. This port makes them first.

| Choice | Why (source) |
|---|---|
| The final register and memory contract before any generation: byte-reversed guest RAM with biased segment bases in a1–a3; AX CX DX BX SP BP in d0–d5 with SP/BP mirrored (offset ^ 7FFFh); SI/DI in a4/a5; upper words undefined; virtual flags fused with the next reader's CCR | SWOTL changed it on days 8–10, which re-plumbed the harness and retired about 10 sabotage plants (SWOTL `docs/speed-plan.md` §8) |
| Asynchronous IRQ0 from a CIA-B timer programmed from the guest's PIT divisor, on a private guest stack, with a generation-time footprint proof, a host monitor and an "in service" guard | SWOTL first polled at every loop head (5.15% of all cycles) and later threw away the exact-poll contracts (SWOTL `docs/irq-plan.md`) |
| The sync set (loop heads kept) and the `irq0-backlog` patch fixed before long references; a `polls=` fingerprint with each re-recording | each sync-set change re-recorded all of SWOTL's 94 references; WC2 re-recorded five times |
| EMS as a page-table change: lazy frame pages, ES-guarded store accesses | SWOTL found EMS copies at 25% of the CPU on day 21; WC2's lazy pages cut one milestone from 82 MB to 5.7 MB of copies; X-Wing redesigned its EMS after gate 6 |
| Presentation at the game's own last per-frame call; dirty rows from guest stores inside driver-call brackets, never from comparing frames | SWOTL measured shadow-frame comparison as a dead end |
| A deterministic cost meter on the target before the first speed step; steps priced in code bytes and data accesses | SWOTL's speed round 1 stalled on trajectory modes and layout noise (SWOTL `docs/speed-plan.md` §5) |
| FM effects prerendered from the driver's own OPL writes; live FM for music through the re-hoster | live FM gunfire cost about 19M cycles a shot in SWOTL; real-time software OPL took 15–35% of the CPU |
| Host-lockstep memory hooks in C, stopping at the first difference, with a watchdog | WC2's Python hooks took 70% of a run; failing runs ran on for hours |
| Lockstep resumed from the game's own saves, with resume fingerprints | X-Wing m14: 11,787 s from boot, 2,355 s resumed |
| Keys, mouse and snapshots on the Nth visit of a guest instruction, never DOSBox-X `autotype` | `autotype` runs on host wall time and lost or misplaced keys |
| The DOSBox-X tree verified before every run: HEAD at the pinned commit, the patch series equal to every touched file, the binary newer than its sources | X-Wing `tools/dosbox_x.py`; SWOTL and WC2 pinned only a tag |
| References past a copy-protection bypass recorded with the bypass from the start | X-Wing re-recorded every reference past its bypass, because the game reads state the skipped screen leaves |
| Cycles chosen once, before the first visit-count input | visit counts do not transfer across speeds (X-Wing `81715bf`) |

## In the shared docs

The generic lessons behind this plan are in AmigaXDev's shared docs
(`~/.local/share/amiga/docs/`), at the commit in `manifest/references.tsv`:
- the reference loop, its DOSBox-X build, patches, installer scripts, input, clocks and
  milestones: `reference/dos-reference.md`;
- the CPU-mode census, real-mode semantics and Unicorn's quirks: `reference/x86-real-mode.md`;
- the feasibility estimate before the owner sets the CPU, with the donors' measured
  ratios: `playbooks/new-port-playbook.md` §2, "Price the target";
- copying from a sibling port: the same playbook, §6, "Starting from a sibling port".

Still missing there is AmigaXDev's open work 1–5:
- a shared DOSBox-X build and patch set;
- the OPL re-hoster;
- RELOC32 splitting;
- a FAT12 reader;
- a Unicorn x86-16 binding.

Until those land, this port copies them from the siblings, then switches to them. No
shared doc covers XMS or AIL drivers yet. What this port learns about them goes into
AmigaXDev's docs.
