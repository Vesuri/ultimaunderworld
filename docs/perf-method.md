# Performance method

> Copied from Secret Weapons of Luftwaffe `docs/perf-method.md` at `b6fbf17` ([upstream](upstream.md)). Its rules and
> methods apply here; its addresses, measurements, history and decisions are SWOTL's until a
> step of this port re-derives them.

The method (order of work, units, instruments, A/B discipline, the experiment loop, pricing,
budgets, when to stop, and the traps that made measurements lie) is maintained in AmigaXDev
`docs/reference/measurement-method.md`; 68020 cost facts in `docs/reference/m68k-optimisation.md`
and this target's cost model in [m68k-optimisation.md](m68k-optimisation.md). The speed work and
its binding rules: [speed-plan.md](speed-plan.md).

## UW instruments

- **PC sampler** (Slicks'n'Slide's, [upstream](upstream.md)): `amiga/pc_profile.sh LABEL
  FIELDS KEYS` starts the image from its icon with `PCPROF=FIELDS` and the key script; each
  `shot` step opens a window of FIELDS fields, `quit` dumps the samples; then
  `tools/profile_report.py tmp/pcprof/LABEL.bin tmp/pcprof/LABEL.elf --samples
  tmp/pcprof/LABEL.log --window K`. About 614 wall-time samples a second from the level-6
  exception frame, on any CPU model and on real hardware, where `monitor profile` records
  only the cycle-exact 68030 with the MMU off. Shares only, no execution counts; the log's
  `shown=` counts give the frames shown per window. No CIA timer is free under Kickstart 3.1
  (MEASURED), so in PCPROF images the DSP block's timer serves the sampler and times a
  block's end in software, up to 2 ms late. Checked against `monitor profile` over the
  same 100 title fields (cycle-exact 68030, MMU off; `PC_FIXTURE` with both in one run):
  the shares of the twelve largest functions and routines within two standard deviations
  of 1,208 samples but one (`rt_ega_string`, 3.2% against 1.1%), and nothing of what runs inside the level-6 interrupt, which it cannot see (the IRQ transition,
  2.3%, and its own cost, 1.3%) (MEASURED). FS-UAE's 68060 is not cycle-exact: its shares
  are indicative, its absolute times not a real 68060's.

- **Turning bench**: `make perf-freeze ARM=DIR` freezes the built tree (`tools/ab_runs.py
  freeze`); `make perf-turn SESSION=DIR ARMS="A B" [RUNS=2]` runs the arms interleaved on the
  cycle-exact 68030 (`ab_runs.py turn`: `amiga/perf_turn.gdb` with `amiga/perf_turn.keys`,
  the production image with the owner's save, `ref/saves/owner-past-locked-door/SAVE2`,
  each file checked against `manifest/owner-saves.sha256`: loaded from the menu (the slot
  clicked once the list has opened the save's DESC, not after a fixed wait: the host's
  file service stretches the loads in emulated time on a loaded machine) to its last
  file, WEAPONS.DAT (field 1229 on an idle machine), the pointer put on the view, then two
  500-field windows from field 1600 (room for a slowed load) with the left button held for
  490 of each, turning: the music plays in
  field time from the start, so an absolute start gives every arm the same passage; an arm
  that reaches the first mark late fails. Only this bench measures a speed step (owner,
  2026-12-09): the scene the PC profiles are taken in, the owner's). Per window
  the fields, frames shown, the 3D view's copies to the shown page (UW.EXE+0145D's entries,
  the figure), I/O windows and files opened, which tell a window with a track start.
  A run whose debugger has not attached after 180 s, or that outlives 1200 s
  (`UW_RUN_LIMIT`), is killed by its recorded pid and run again, up to three attempts; the
  failed attempt's directory is kept as `NAME.failed-N`, never measured (every kind).

## SWOTL instruments

- **Profile report**: `tools/profile_report.py CAPTURE ELF [--count LABEL]` decodes a
  `monitor profile N "" FILE` capture (gdb fixture, no breakpoints in the
  window) to class, module, guest routine/instruction (generated labels) and
  runtime shares; records without a PC are code outside the first hunk and
  ROM (today the Kalms c2p in hunk `code`).
  Module instruction counts include ordinary entries and R6 `_bp` copies;
  guard, poll and other helper entries add cycles but not guest instructions.
  These are label-derived counts; use lowering cost for semantic counts across aliases.
- **Lowering cost**: `tools/lowering_cost.py CAPTURE ELF` groups the
  same capture by x86 form (executions, cycles and 68k instructions per
  execution) and the generated code by 68k mnemonic and role. Use the matching
  ELF and generated `.s`/`.ir` (`--gen`). Ordinary and `_bp` entries count;
  helpers retain costs only. Shared-address entries follow the original IR
  successors and observed incoming guest edges, across host interrupt work;
  direct destination entry does not count an aliased jump. Reports distinguish
  entry-PC hits from recovered zero-code entries. Missing/ambiguous predecessors
  or unresolved indirect transfers fail loudly instead of inventing a ratio.
- **Counts**: `tools/host_census.py MILESTONE [--labels L…] [--strops]
  [--vram]` (host run between milestone snapshots: label executions, string-op
  elements, A0000h writers and rows per frame); `amiga/perf_frames.gdb` (frame
  period and a capture, [speed-plan.md](speed-plan.md) §4); `amiga/perf_flight.gdb`
  (in-game flight period, same section).
- **Call tree**: `tools/profile_tree.py ELF CAPTURE... [--gen] [--json]`: self and
  inclusive cycles per guest routine and runtime symbol, call edges, over consecutive
  captures (A7 scopes; hardware and guest interrupt delivery not charged to the
  interrupted routine). Inclusive rows overlap.
- **Interrupt path**: `tools/irq_profile.py ELF CAPTURE... [--json]`: poll-test share
  per class, and per call of `rt_irq`, `deliver_guest` (one guest handler run),
  `rt_video_refresh`, `plat_service`, `present`, `plat_present`, `fm_field`: cycles
  (mean, p50, p99, max) and native stack depth, also net of nested `rt_irq`
  ([irq-plan.md](irq-plan.md) I1); the same scopes and `rt_irq_interrupt` at
  interrupt level (supervisor stack), and tick latency from `cia_tick` to its
  `deliver_guest` (I6).
- **Paired runs**: `tools/ab_runs.py freeze ARM`, then `bench|frames|flyby|meter
  SESSION ARM...`: interleaved runs of frozen arms, tool fingerprints checked per run,
  results never overwritten, captures deleted after reporting (flyby: a
  `profile_report` per capture, for per-instruction costs) (speed-plan §4).
- **Target A/B**: `tools/ab_labels.py CAP_A ELF_A CAP_B ELF_B METER_A
  --meter-b METER_B` uses both meters' exact 68k execution counts. Each
  required target PC must match the host instruction and have samples. Changed-label
  comparisons include complete shared-address alias groups from both binaries.
  Guest-entry weighting alone confounds REP length/path changes with speed;
  per-PC weighting fixes those counts, while branch timing at a PC still
  reflects the capture's taken mix. Keep both reports; neither proves fidelity.
- Profile captures run with no breakpoint inside the window; the matching ELF is kept with the
  capture. Per-step speed decisions use the deterministic fixed-workload meter and the
  layout-blind lowering meter of [speed-plan.md](speed-plan.md) §3–4, not frame medians.
