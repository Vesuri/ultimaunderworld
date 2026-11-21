# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S7 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md); the map, [map](map.md),
`make test-map`). The current scope ends
at S12, the 0.1 alpha; S13 and S14 wait for the owner after it. `make status` shows which
checks are green for the current inputs.

- **The route past m36** (owner decision: the reference set stops at m36 for now). The
  player loses hit points at every stage from m25 (34 at m24, 4 at m35) and meets a ranged
  creature (object 218, item 77) in m37's corridor south of the third door: with 4 left,
  two hits kill it there and its shots follow through the door into m39 (MEASURED: about
  60 start timings of m37 on the sound machine, every one dead within 2,000 polls of the
  door). The old silent machine's route only survived because its shots missed. m37-door3,
  m38-load11 and m39-level2 (the change to level 2) are out of `reference/milestones.csv`
  until a route heals the player at a safe point or keeps it out of the creature's line,
  then they are rebuilt with scene rows. S10's chain needs them.

  Acceptance: m37–m39 in the reference set, their scenes in `reference/scenes.csv` held
  with the player alive, `make test-map` green over the set with them.

- **S8.** P3 and P4, semantics and backend (track B).
  - UW.EXE in `X86_SCOPE` and `SCOPE`; what S7 found missing ([map](map.md#what-s8-must-add):
    `outsb`, the self-modifying forms and the scaler's cell walk, overlapping
    instructions, the INT 0 thunk), with boundary cases and plants.
  - The whole program generated; the `forms` and `blocks` corpora and the `program` and
    `walk` plants (now deferred) in `make test`; `test_undefined_flags` with UW's rows.
  - The sync set with its loop heads fixed and its fingerprint recorded.

  Acceptance: gates 3 and 4: `make test` and `make test-sabotage` green with UW.EXE in
  scope, regeneration byte-identical, the audits clean.

- **S9.** P5, the vertical slice: host lockstep from the entry to the 3D view (the synced
  host references recorded once; `machine.c`'s launch environment, BIOS data area and
  memory chain and `dos.c`'s game directory re-derived), the Amiga replay to the 3D view
  drawn by generated code, the IRQ footprint proofs (`test_irq_footprint`, `t-sab-irq`; SBDIG.ADV's IRQ 7 handlers among
  them, installed by its own vector-table store, [drivers](drivers.md)),
  lazy EMS pages measured, the first profile on six workloads (standing, walking,
  turning, combat, inventory, a cut scene) and the cost meter's baseline. The host tests
  deferred to S9 in [upstream](upstream.md) join `make test`.

  Acceptance: gate 5.

- **S10.** P6, the whole game in lockstep: the milestone chain to the end of the game, each
  link under 30 minutes and seeded from pinned saves; DOS file writes for saves, EMS, the
  reference's INT 33h and BIOS keyboard; every indirect site no trace ran reviewed and
  guarded; resume fingerprints.

  Acceptance: gate 6: every milestone in lockstep, the plants fail.

- **S11.** P6b, the Amiga platform (from S9, beside S10): AGA through c2p with dirty rows
  from guest stores in the driver-call brackets and presentation at the game's last
  per-frame call; the mouse at the reference's mickey ratio, the pointer as a sprite where
  the cursor allows, the keyboard map; music through the FM re-hoster, effects prerendered
  from the driver's writes, digital sound through the DSP/DMA model to Paula, `fm_check`
  against Nuked OPL; `test_display_palette`, `test_audio` and `test_fm_effect_asm` for
  this game.

  Acceptance: playbook §11's display, input and audio contracts on the target.

- **S12.** The 0.1 alpha (track C): the native installer helper (FAT12 and lh5/lh0, equal
  to S1's two decoders and the pinned tree, refusing a bad CRC-16), the configuration
  written from the documented choice, the KickEmu slave with its memory measured, an
  Installer 43 script, the release audit forwards and byte-reversed, the release matrix
  (plan rule 12); WC2's or X-Wing's release set imported then.

  Acceptance: playbook §14's release list without the speed bar, labelled alpha.
