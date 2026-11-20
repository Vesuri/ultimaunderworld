# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S6 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md)). The current scope ends
at S12, the 0.1 alpha; S13 and S14 wait for the owner after it. `make status` shows which
checks are green for the current inputs.

- **S7.** P2, the map (track B).
  - Recursive descent over the root, every VROOMM overlay and every loaded sound driver;
    the sweep (`tools/sweep.py`), code writes (`tools/code_writes.py`) and the surface
    (`tools/surface.py`) adapted to UW.EXE's traces.
  - The executed census: no 386 forms; the 80186 forms the decoder lacks; any CPU probe
    and its path.
  - The external surface (INT 21h, 67h, 2Fh, 33h, 10h, 16h, 1Ah; VGA, PIT, PIC, keyboard,
    Sound Blaster and OPL ports), the driver ABI from ports and callers, the game's
    interrupt handlers (`translator/irq.py` `HANDLERS`), the module tags and driver
    segments (`translator/emit.py`, `tools/uw_model.py` `DRIVERS`).
  - The VROOMM model over every trace with its plants (`tools/vroomm_check.py`): the root
    code end, the stub range and the segment records in `tools/uw_model.py` checked.
  - Static tables and far pointers (X-Wing `423b2dd`, `62eee0b` if needed); mode 13h or
    unchained from the VGA aggregates, the frame's writer sites; spin-waits; the debug
    switches; the renderer's hot loops by executed counts.

  Acceptance: gate 2: static and live agree, no executed byte unclassified; the map's
  plants fail.

- **S8.** P3 and P4, semantics and backend (track B).
  - UW.EXE in `X86_SCOPE` and `SCOPE`; any form S7 found missing, with boundary cases
    and plants.
  - The whole program generated; the `forms` and `blocks` corpora and the `program` and
    `walk` plants (now deferred) in `make test`; `test_undefined_flags` with UW's rows.
  - The sync set with its loop heads fixed and its fingerprint recorded.

  Acceptance: gates 3 and 4: `make test` and `make test-sabotage` green with UW.EXE in
  scope, regeneration byte-identical, the audits clean.

- **S9.** P5, the vertical slice: host lockstep from the entry to the 3D view (the synced
  host references recorded once; `machine.c`'s launch environment, BIOS data area and
  memory chain and `dos.c`'s game directory re-derived), the Amiga replay to the 3D view
  drawn by generated code, the IRQ footprint proofs (`test_irq_footprint`, `t-sab-irq`),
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
