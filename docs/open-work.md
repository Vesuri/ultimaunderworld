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
  - `reference/milestones.csv` m00–m39: the MZ entry, the title, the menu, character
    creation, the first level's 3D view, the options panel, a save to slot I (m07-save),
    its reload through Journey Onward (m08-load, seeded), a turn, a look, steps, taking
    the sack, putting it in the backpack, opening it, the level map, the introduction's
    cut scene, a fist swing (m17); then a route to the pack room's door with a save
    (m18-door) and its reload (m19-load2), the fight with the giant rat to its death with
    a save (m20-rat, m21-load3), the pack's key on the west door with a save (m22-key,
    m23-load4), a conversation with the man behind it (m24-talk); then the route to the
    stairs west of the second key in seven stages, each a save to slot I and its reload
    (m25-ramp to m38-load11), and the step onto the move trigger that changes to level 2
    (m39-level2);
  - `tools/route_plan.py` (a height-aware route from a kept save's `LEV.ARK`) and
    `tools/route.py` (legs corrected by replays that read the pose from RAM, and a stage
    kept as a save milestone with its reload);
  - seeds: `reference/seeds.csv`, kept under `ref/saves/` and verified against the
    writer's file pins before use, with a plant (`make t-sab-seeds`);
  - `make dos-reference`, `dos-run`, `dos-shot` and `dos-play FROM=`, with RAM, VRAM and
    DAC pins that repeat across invocations and run names, and a planted pin that fails;
  - the image proof over the root, the VROOMM overlays (followed through moves and the
    EMS cache) and `SBFM.ADV` in every milestone, with plants (`make t-sab-image-proof`).

  Next:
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
