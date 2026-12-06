# Port design

## Owner decisions

Only the owner changes this table. "Open" rows are decided by the owner. Where a row has a
proposal, it is a default to put to the owner, not a decision.

| Decision | Status |
|---|---|
| Port Ultima Underworld to the Amiga | Requested (owner, 2026-11-19) |
| Installation source | The four-floppy DOS release in `000409_ultima_underworld.7z` (owner, 2026-11-19); [source inventory](source-inventory.md) |
| Earlier work to build on | The learnings of Secret Weapons of the Luftwaffe, Wing Commander 2, X-Wing and AmigaXDev are taken into account (owner, 2026-11-19); [port plan](port-plan.md) |
| Current scope | Through the 0.1 alpha: plan S1–S12, with the speed bar and the 1.0 release left to decision 2 and later (owner, 2026-11-19); [open work](open-work.md) is the queue |
| 0.1 pre-alpha | A first release before the plan's alpha (owner, 2026-11-25): it skips gate 6 (the whole game in lockstep, S10), the six-workload profile and the cost-meter baseline, and the full release matrix. It needs host lockstep to the 3D view (m00–m05), the Amiga image running the game live, play-tested on the host and one Amiga configuration (a fast CPU, PreLoad on), and the release tooling of S12 without the matrix; labelled pre-alpha, with no speed figure: the ReadMe says in words that a 50 MHz 68030 plays it acceptably (owner, 2026-11-30) ([open work](open-work.md)) |
| 0.1 alpha | Labelled once S12 passes, without gate 6, as the pre-alpha (owner, 2026-12-01): S12's release tooling, the memory measured under the slave and the release matrix (plan rule 12), with X-Wing's released pipeline as the release donor; gates 5 and 6 stay open work. Released as 0.1 pre-alpha dated 02.12.2026 instead and published on GitHub with X-Wing's `make publish` (owner, 2026-12-02); the README and the ReadMe say what to expect, as X-Wing's and Comanche's do |
| Frame cap | Off: the game's mouse polls are not held to one per field (WC2's `rt_frame_cap`), so its loop runs as on the PC (owner, 2026-11-28). MEASURED, cycle-exact 68030, 520 fields of turning: 49 3D frames copied uncapped against 38–39 capped |
| Timer ticks in a long service | Consecutive ticks share one interrupt-ring entry with a count, delivered once per count in order, and a post to a full ring is a stop; the donors' fixes ported as bug fixes (owner, 2026-12-01: X-Wing `2029582`'s decision there, with WC2 `377426a`, X-Wing `044cb48` and WC2 `8bd3dd4`) |
| Base version | Open: the disks hold `UW.EXE` dated 1992-03-11, English; no version string found yet ([source inventory](source-inventory.md)); the reference reads it from the screen (open work S5) |
| Approach | Translate the DOS program offline to 68020 assembly, copying and adapting the sibling translator lineage at pinned commits, as Wing Commander 2 and X-Wing did (owner, 2026-11-19). Evidence: a linear-sweep census of `UW.EXE` found no 386 or x87 code above chance and 80186 forms present, so the 16-bit real-mode contract fits (INFERRED; the executed-code census in the plan's S7 confirms, and a 386 path found there comes back to the owner) |
| Donor port | Wing Commander 2 as the base (Borland VROOMM overlays, EMS, runtime-loaded drivers, Sound Blaster, C lockstep hooks), with X-Wing's DOS reference tooling, resume from saves and FAT12 reader, and Secret Weapons of the Luftwaffe's FM re-hoster and speed method, at the commits in `manifest/references.tsv` (owner, 2026-11-19; [port plan](port-plan.md#donors)) |
| Amiga CPU | A 68030 minimum, a 68040 recommended (owner, 2026-11-19, decision 2). The [feasibility](feasibility.md) estimates put a straight translation of the turning 3D view at about 550 ms a frame on a 50 MHz 68030 and 180–325 ms on a 68040, against 53 ms on the reference machine (DERIVED), so the speed work carries this choice |
| Chipset | AGA (owner, 2026-11-19, decision 2): the game draws 256-colour VGA |
| Memory | 8 MB Fast RAM (owner, 2026-11-19, decision 2). The original uses 530 KiB conventional and 1,072 KiB of EMS and makes no XMS call ([feasibility](feasibility.md)) |
| Speech in 0.1 | On: the installer writes the original's `DATA/UW.CFG` for the reference answers, Sound Blaster speech, so the introduction is narrated on Paula (S11e) and the installed tree equals the pinned one (owner, 2026-12-01; before, off with the captions, 2026-11-30); [release](release.md) |
| FM effects | Re-hosted live, as the music, for now: no prerendering at the sound init and no HLE rows for it (owner, 2026-12-01; S11d) |
| FM level | Halved (owner, 2026-12-01, as X-Wing `251d5b0`): the FM music and effects play 6 dB lower, the speech unchanged, as the music was too loud against the speech ([translator design](translator-design.md#sound-d10)) |
| Sound | The Sound Blaster driver's FM music and digitized sound, re-hosted on Paula (owner, 2026-11-19, decision 2). The release also has drivers for PC speaker, Tandy, AdLib, Sound Blaster Pro, Pro Audio Spectrum and MT-32 ([source inventory](source-inventory.md)); no donor covers MT-32 |
| Speed bar | Set after the first profile of the translated build on the target (plan S9) (owner, 2026-11-19, decision 2). For now (owner, 2026-12-02): S13 works through the queued Speed items 1–5 and the natives below, then reports the measured figures for the owner to set the bar |
| S13 speed items | Authorized (owner, 2026-12-02), each taken only if it wins when measured on UW's profile: copy-free EMS (WC2/X-Wing D17), the changed-block present and c2p (WC2 D19), native replacements of the renderer's hot loops (`annotations/hle.csv` compute rows, the original x86 as each one's oracle), and the 3D view's row copy to VGA memory replaced so the c2p reads the game's view buffer. The VGA status port keeps following the beam: the palette setter's retrace wait stays faithful. In order (owner, 2026-12-02, after the first report): whole-routine natives of the three span fillers (UW.EXE+00ADA, +00E45 and the shading pass +01877, their setup with their loops), then the per-game translator tables, the full copy-free EMS model, and a c2p without the chunky copies it does not need, as Secret Weapons of the Luftwaffe's 1.3 did (or what suits UW). The three fillers' natives keep their loop heads as sync points in the sync image (owner, 2026-12-03; [native compute](native-compute.md#loops-and-the-sync-set-rc5)): there the native returns at each head, where the generated code polls, so the sync set and the host references stay as recorded; production has no polls and runs the loops whole. Copy-free EMS in UW's form (owner, 2026-12-06): DS and ES accesses guarded only in listed routines (those behind the load sites that copy most frame pages in, and the nibble expander), their loads copying nothing, the natives handed the store base; not WC2's guard on every ES access, which UW removed (`d2f15f2`) |
| Copy protection | Open; no string in `UW.EXE` points to any, but the game's text is compressed, so the reference settles it (open work S5) |
| Reference machine | The pinned DOSBox-X, 386 normal core, `cycles=fixed 12000` set once before any visit-count input, 640 KiB plus EMS, XMS only if the game needs it, Sound Blaster and a mouse (owner, 2026-11-19; shared `reference/dos-reference.md`). If the game needs XMS or cannot run in this shape, that comes back to the owner |
| Reference set | m00–m36 and m40 for now (owner, 2026-11-21), with m41 and m42 for the paths of the owner's live play (owner, 2026-11-30): the route down to level 2 (m37–m39) is rebuilt later, after the player's hit points no longer run out on it ([open work](open-work.md)) |

## Faithfulness boundary

The original DOS execution is the correctness reference for the port. Preserve game logic,
data interpretation and decisions; port-owned services handle Amiga display, audio, input
and platform integration. Any behaviour-changing departure needs an explicit owner decision
and validation against the original. The faithfulness-seam rule
(`docs/faithfulness-seam.md`) is written once the approach is chosen, before the first
twin or generated routine.
