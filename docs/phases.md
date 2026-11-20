# Phases and gates

> Copied from Wing Commander 2 `docs/phases.md` at `bd4f356` ([upstream](upstream.md)). Its rules
> and methods apply here; its addresses, measurements, history and decisions are WC2's (or
> SWOTL's, where it says so) until a step of this port re-derives them.

> Copied from Secret Weapons of Luftwaffe `658fc60` ([upstream.md](upstream.md)). Its rules
> and methods apply here; its addresses, measurements, step history and decisions are
> SWOTL's, kept for reference until a WC2 phase re-derives them.

In this port the phases are the plan's steps ([port plan](port-plan.md#step-ids)): P0 is S4,
P1 S5, P2 S7, P3 and P4 S8, P5 S9, P6 S10, P6b S11, P7 S13, and P8 S12 and S14.

Each gate must pass before work of the next phase is committed. Exit
criteria name generated-code coverage, not pictures. Subsequent changes rerun
only affected gates under AGENTS.md; completed phases do not require blanket
revalidation for an isolated subsystem change.

| # | Phase | Exit |
|---|---|---|
| 1 | PC reference loop | Original runs unattended from a disposable copy of `ref/`; deterministic input; root image and each in-scope overlay captured at a named state; capture reproduced from file + loader semantics. |
| 2 | Static/live map | PLINK mechanism, overlay load areas, entry points, indirect targets, interrupts, ports and VGA use mapped; static and trace agree; no executed byte unclassified. |
| 3 | x86 semantics | Decoder + IR cover every opcode present; randomized instruction and short-block differential vs Unicorn is clean. |
| 4 | 68020 backend | Generated blocks match the x86 oracle on the host 68k core; audits pass (no unexpected spills, full-flag materializations, dispatcher exits). |
| 5 | First vertical slice | A traced subgraph runs on the A1200 model from generated code only, with the minimum runtime; RAM/frame matches the reference at a named point. |
| 6 | Whole game | All overlays translated; runtime surfaces complete; lockstep vs DOSBox clean over the reference milestones; coverage report shows HLE share and zero unclassified. |
| 7 | Performance | Profiled on target; optimizations in translator or G3 table only; all relevant fidelity gates green. |
| 8 | Package | WHDLoad slave, installer for the user's own data, release audits ([release.md](release.md), [whdload.md](whdload.md)). |
