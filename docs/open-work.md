# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S8 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md); the map, [map](map.md),
`make test-map`; the whole program generated, `make gen`, `make test`, `make test-sabotage`). The current scope ends
at S12, the 0.1 alpha; S13 and S14 wait for the owner after it. `make status` shows which
checks are green for the current inputs.

- **0.1 pre-alpha** (owner decision 2026-11-25, [design](design.md)): it comes before
  S10 and the rest of S9 and S12. In order:
  1. host lockstep m00–m05 clean, the host references recorded once, the sync set fixed
     (`tests/sync-set.csv`);
  2. the Amiga image running the game live under FS-UAE to the 3D view, then playable;
  3. play-tested on the host and on one Amiga configuration (a fast CPU, PreLoad on), each
     loud stop fixed in the translator, annotations or runtime, with a lockstep milestone
     where a fix needs proof: save-game writes, EMS, INT 33h and the keyboard;
  4. the release ([release](release.md), [whdload](whdload.md); the tooling is imported):
     the slave's run mode and Fast/Chip measured with MemFree once item 2 runs (both
     PROVISIONAL in `whdload/UwSlave.s`), the ReadMe's "What has been checked" true after
     item 3, then `make release` from a committed tree with its audit.

  Acceptance: an archive labelled pre-alpha that installs from the owner's floppies and
  plays from the entry into the first level on that one configuration; the release audit
  passes.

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

- **S9.** P5, the vertical slice: host lockstep from the entry to the 3D view (the synced
  host references recorded once; `machine.c`'s launch environment, BIOS data area and
  memory chain and `dos.c`'s game directory re-derived), the Amiga replay to the 3D view
  drawn by generated code, the IRQ footprint proofs (`test_irq_footprint`, `t-sab-irq`; SBDIG.ADV's IRQ 7 handlers among
  them, installed by its own vector-table store, [drivers](drivers.md)),
  lazy EMS pages measured, the first profile on six workloads (standing, walking,
  turning, combat, inventory, a cut scene) and the cost meter's baseline. The host tests
  deferred to S9 in [upstream](upstream.md) join `make test`, `test_undefined_flags` with
  UW's own rows. From S8 ([map](map.md#how-the-translation-covers-it-s8)): the footprint
  proof back on (`gen.IRQ_PROOF`) once it proves UW's handlers, then the sync set
  re-fixed and `tests/sync-set.csv` updated before the first long reference; whether the
  reference's interrupt returns into the scaler and the 3D slot matter in lockstep; the
  guards' and the cell walk's cost in the profile.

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
