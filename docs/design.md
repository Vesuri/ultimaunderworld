# Port design

## Owner decisions

Only the owner changes this table. "Open" rows are decided by the owner. Where a row has a
proposal, it is a default to put to the owner, not a decision.

| Decision | Status |
|---|---|
| Port Ultima Underworld to the Amiga | Requested (owner, 2026-11-19) |
| Installation source | The four-floppy DOS release in `000409_ultima_underworld.7z` (owner, 2026-11-19); [source inventory](source-inventory.md) |
| Earlier work to build on | The learnings of Secret Weapons of the Luftwaffe, Wing Commander 2, X-Wing and AmigaXDev are taken into account (owner, 2026-11-19); [port plan](port-plan.md) |
| Current scope | Project setup, a read-only inventory of the disks and the port plan (owner, 2026-11-19). The next scope is the owner's to set: decision 1 in the [port plan](port-plan.md#decision-1-owner-now); [open work](open-work.md) lists the next steps in order |
| Base version | Open: the disks hold `UW.EXE` dated 1992-03-11, English; no version string found yet ([source inventory](source-inventory.md)); the reference reads it from the screen (open work 5) |
| Approach | Open. Proposal: translate the DOS program offline to 68020 assembly, copying and adapting the sibling translator lineage at a pinned commit, as Wing Commander 2 and X-Wing did. A linear-sweep census of `UW.EXE` found no 386 or x87 code above chance and 80186 forms present, so the 16-bit real-mode contract fits (INFERRED; the executed-code census in plan step 7 confirms) |
| Donor port | Open; follows the approach. Proposal: Wing Commander 2 as the base (Borland VROOMM overlays, EMS, runtime-loaded drivers, Sound Blaster, C lockstep hooks), with X-Wing's DOS reference tooling, resume from saves and FAT12 reader, and Secret Weapons of the Luftwaffe's FM re-hoster and speed method, at the commits in `manifest/references.tsv` ([port plan](port-plan.md#donors)) |
| Amiga CPU | Open; decision 2, after the feasibility probe (open work 6). The earlier 3D DOS ports chose a 68030 minimum with a 68040 recommended; Secret Weapons of the Luftwaffe missed its 68020 bar, and Wing Commander 2's alpha runs 2.2× too slow on a 68030/50. A texture-mapped renderer is expected to cost more |
| Chipset | Open; a 256-colour VGA mode implies AGA |
| Memory | Open; sized from measurements of the original's conventional, EMS and XMS use. The program probes both EMS and XMS ([source inventory](source-inventory.md)) |
| Sound | Open. The release has AIL-style drivers for PC speaker, Tandy, AdLib, Sound Blaster and Pro, Pro Audio Spectrum (FM and digital) and MT-32 ([source inventory](source-inventory.md)). Proposal: the Sound Blaster FM and digital drivers on the reference machine, re-hosted on Paula; no donor covers MT-32 |
| Copy protection | Open; no string in `UW.EXE` points to any, but the game's text is compressed, so the reference settles it (open work 5) |
| Reference machine | Open. Proposal: the pinned DOSBox-X, 386 normal core, `cycles=fixed 12000` chosen once before any visit-count input, 640 KiB plus EMS, XMS only if the game needs it, Sound Blaster and a mouse ([port plan](port-plan.md#decision-1-owner-now); shared `reference/dos-reference.md`) |

## Faithfulness boundary

The original DOS execution is the correctness reference for the port. Preserve game logic,
data interpretation and decisions; port-owned services handle Amiga display, audio, input
and platform integration. Any behaviour-changing departure needs an explicit owner decision
and validation against the original. The faithfulness-seam rule
(`docs/faithfulness-seam.md`) is written once the approach is chosen, before the first
twin or generated routine.
