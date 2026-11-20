# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids). Decisions D1 and D2 are
made ([design](design.md)); S1–S3 and track A's S5 and S6 are done (the reference
milestones, `make dos-reference`; the frame cost, [feasibility](feasibility.md)). S7–S14
become items here from the donor's `docs/phases.md` in S4.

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
