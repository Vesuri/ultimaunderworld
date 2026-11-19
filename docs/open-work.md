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
  - `reference/milestones.csv` m00–m05, from the MZ entry through the title, the menu and
    character creation to the first level's 3D view, driven by mouse-poll visits;
  - `make dos-reference`, `dos-run` and `dos-shot`, with RAM, VRAM and DAC pins that
    repeat across invocations and run names, and a planted pin that fails.

  Next:
  - milestones in the 3D view: walking and turning, inventory, combat, a conversation,
    the map, saving and loading, a cutscene, a level change. Pinned saves seed the later
    ones (`make dos-play FROM=`);
  - the image proof, which needs WC2's VROOMM move and EMS tracking at UW's manager
    addresses;
  - the release version from the screen.

  - Milestones from the MZ entry to a level change (the plan's S5 list), with input on
    visits of named poll sites.
  - Saves written by the reference, pinned and used as seeds.
  - Copy protection answered by script with a wrong-answer control, if there is any.

  Acceptance:
  - `make dos-reference` reaches every milestone by guest state;
  - RAM, VRAM and DAC captures reproduce in a second invocation;
  - the image proof holds over the root, the VROOMM overlays and the loaded drivers;
  - every service call has its return;
  - `make dos-run`, `make dos-shot` and `make dos-play FROM=` work.
- **S6.** Feasibility and decision 2.
  - Run the frame-limiter probe at N and 2N cycles on the first level's heaviest scene.
  - Measure EMS and XMS call rates and the renderer's x86 instructions per frame.
  - Estimate the 68030, 68040 and 68060 from the donors' ratios, labelled DERIVED.

  Acceptance: the numbers in `docs/feasibility.md` with their commands; CPU, chipset,
  memory, sound and the speed bar put to the owner and recorded in `docs/design.md`.
