# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids). Decisions D1 and D2 are
made ([design](design.md)); S1–S3 are done. S4 (track B) and S5 (track A) touch disjoint files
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
  - `reference/milestones.csv` m00–m16: the MZ entry, the title, the menu, character
    creation, the first level's 3D view, the options panel, a save to slot I (m07-save),
    its reload through Journey Onward (m08-load, seeded), a turn, a look, steps, taking
    the sack, putting it in the backpack, opening it, the level map, the introduction's
    cut scene, and a fist swing (m17);
  - seeds: `reference/seeds.csv`, kept under `ref/saves/` and verified against the
    writer's file pins before use, with a plant (`make t-sab-seeds`);
  - `make dos-reference`, `dos-run`, `dos-shot` and `dos-play FROM=`, with RAM, VRAM and
    DAC pins that repeat across invocations and run names, and a planted pin that fails;
  - the image proof over the root, the VROOMM overlays (followed through moves and the
    EMS cache) and `SBFM.ADV` in every milestone, with plants (`make t-sab-image-proof`).

  Next:
  - combat against a creature, a conversation and a level change, each seeded from a save
    near it. They need routes through the first level. What is known:
    - the map screen marks the player at about 3 pixels a tile from (6, 191), which
      read (32,2) at the start (MEASURED), and the cursor clamps at the screen edges, so
      a large move to the top left gives an absolute cursor position. Opening the map
      after any input gives a position check to the tile;
    - `DATA/LEV.ARK`, read with a third-party layout (INFERRED, for planning only),
      gives a coherent level 1 tile map with the start room at (32,2), and three
      teleport traps with move triggers towards level 2. The nearest trigger, at
      (27,20), is 39 tiles away in six straight runs: N6 E5 N14 W11 S2 E1;
    - the turn a key tap gives is not constant, and the start room stops a walk after
      about a tile, so steering needs a finer readout: the player's position and heading
      in RAM, not yet found;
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
- **S6.** Decision 2 is made ([design](design.md)), from [feasibility](feasibility.md)
  (`make dos-frame-time`). Left: measure a heavier scene (creatures in view) once a
  milestone reaches one (`tools/frame_time.py --start` that milestone).
