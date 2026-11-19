# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids). Decision D1 is made
([design](design.md)); S1–S3 are done. S4 (track B) and S5 (track A) touch disjoint files
and can run in parallel sessions. S7–S14 become items here from the donor's
`docs/phases.md` in S4.

- **S4.** P0, the import.
  - Import as WC2 and X-Wing did: one commit per donor file set at its pinned commit,
    then one rename commit to `UW_`.
  - Empty the annotation tables to their headers, drop the donor's game modules, banner
    the copied docs, and start `docs/upstream.md`.
  - Copy the donor's translator rules into `AGENTS.md`, its `docs/phases.md`, and
    `docs/translator-design.md` with each decision marked kept or changed.
  - Add the tiered check runner with stored results and `make status` (plan rule 6).

  Acceptance:
  - the donor's synthetic tests pass and every plant fails;
  - regeneration is byte-identical;
  - empty host and Amiga builds boot and quit;
  - `make status` lists every check;
  - changing one declared input of a stored green check makes it stale, and a stamp
    audit of a check with an undeclared input fails;
  - `docs/port-plan.md`'s donor table matches the commits imported.
- **S5.** P1, the reference loop.
  Done so far:
  - `tools/pc_run.py` (traced headless runs), the snapshot VGA patch and unchained
    `tools/snap_png.py`;
  - `reference/milestones.csv` m00–m11: the MZ entry, the title, the menu, character
    creation, the first level's 3D view, the options panel, a save to slot I (m07-save),
    its reload through Journey Onward (m08-load, seeded), a turn, a look and two steps;
  - seeds: `reference/seeds.csv`, kept under `ref/saves/` and verified against the
    writer's file pins before use, with a plant (`make t-sab-seeds`);
  - `make dos-reference`, `dos-run`, `dos-shot` and `dos-play FROM=`, with RAM, VRAM and
    DAC pins that repeat across invocations and run names, and a planted pin that fails.

  Next:
  - taking an object: left clicks on the sack in the view (default and Get mode, 2 to 100
    poll visits, cursor on it) neither take it nor print anything (MEASURED). Find the
    view click handler from the mouse poll at `UW.EXE+20A8A` before more trials;
  - then inventory, combat, a conversation, the map, a cutscene and a level change, each
    seeded from a save near it;
  - the image proof, which needs WC2's VROOMM move and EMS tracking at UW's manager
    addresses. UW's overlay manager is the same Borland code as WC2's: the move is at
    `UW.EXE+3A0D4`, its `mov es,ax` at `+3A0FB` and its `rep movsw` at `+3A0FD` (WC2
    `+F7F6`, `+F81D`, `+F81F`; MEASURED byte for byte);
  - the release version from the screen. It is not in the start-up text (INT 10h
    teletype) nor on the credit pages, which loop back after about 15 (MEASURED);
  - copy protection: none seen up to the first steps in the 3D view; if a question
    appears later, answer it by script with a wrong-answer control.

  Acceptance:
  - `make dos-reference` reaches every milestone by guest state;
  - RAM, VRAM and DAC captures reproduce in a second invocation;
  - the image proof holds over the root, the VROOMM overlays and the loaded drivers;
  - every service call has its return;
  - `make dos-run`, `make dos-shot` and `make dos-play FROM=` work.
- **S6.** Decision 2. The measurements are in [feasibility](feasibility.md)
  (`make dos-frame-time`): the turning 3D view is CPU-bound at about 560 k x86
  instructions a frame, 53 ms on the reference machine; DERIVED estimates of 550 ms on a
  50 MHz 68030, 180–325 ms on a 68040 and about 110 ms on a 50 MHz 68060; 1.6 MiB of
  program and data memory, EMS only. Next:
  - put CPU, chipset, memory, sound and the speed bar to the owner and record the answers
    in `docs/design.md`;
  - measure a heavier scene (creatures in view) once a milestone reaches one
    (`tools/frame_time.py --start` that milestone).
