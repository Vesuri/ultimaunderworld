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
  - `reference/milestones.csv` m00–m24: the MZ entry, the title, the menu, character
    creation, the first level's 3D view, the options panel, a save to slot I (m07-save),
    its reload through Journey Onward (m08-load, seeded), a turn, a look, steps, taking
    the sack, putting it in the backpack, opening it, the level map, the introduction's
    cut scene, a fist swing (m17); then a route to the pack room's door with a save
    (m18-door) and its reload (m19-load2), the fight with the giant rat to its death with
    a save (m20-rat, m21-load3), the pack's key on the west door with a save (m22-key,
    m23-load4), and a conversation with the man behind it (m24-talk);
  - seeds: `reference/seeds.csv`, kept under `ref/saves/` and verified against the
    writer's file pins before use, with a plant (`make t-sab-seeds`);
  - `make dos-reference`, `dos-run`, `dos-shot` and `dos-play FROM=`, with RAM, VRAM and
    DAC pins that repeat across invocations and run names, and a planted pin that fails;
  - the image proof over the root, the VROOMM overlays (followed through moves and the
    EMS cache) and `SBFM.ADV` in every milestone, with plants (`make t-sab-image-proof`).

  Next:
  - a level change. The nearest move trigger towards level 2, at (27,20), is behind the
    door at (26,21), whose lock reads 514, so it needs key 2 (INFERRED from the lock and
    key fields that the red key confirmed). Key 2 lies at (10,33), 59 tiles from the man's
    room through two unlocked doors, then about 47 tiles back to (26,21) and the trigger.
    Walk it in stages from m23-load4, with a save at the key. The milestones' inputs come
    from a planner that replays, reads the pose from DS:25A6h and DS:7078h and the
    creatures from the object table, and corrects each step; the milestones hold its
    output, so replaying them needs no planner. It is scratch so far: move it into
    `tools/` with the level-change milestones;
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
