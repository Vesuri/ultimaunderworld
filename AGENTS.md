# Ultima Underworld

Amiga port of Ultima Underworld: The Stygian Abyss, from the owner's four-floppy DOS release.
Current state: project setup, the disk inventory (`make inspect`,
`docs/source-inventory.md`), the port plan (`docs/port-plan.md`) with its step IDs, decisions
1 and 2 (`docs/design.md`, `docs/feasibility.md`), the pinned reference DOSBox-X, the
scripted install, AdLib configuration and play copy of the original (`make dos-install`,
`dos-configure`, `dos-play`; `make test-dos`), reference milestones m00–m36 and m40–m46 from the
entry to the first level's lower floor (`make dos-reference`, `reference/milestones.csv`,
their scenes in `reference/scenes.csv`), and the import (S4): Wing Commander 2's translator,
runtime, host and Amiga layers with an empty scope (`make gen`, `test`, `test-sabotage`,
`host`, `amiga`, `smoke`; `docs/upstream.md`) and the tiered check runner (`make status`),
and the map (S7, gate 2): the recursive descent, code writes, external surface, VROOMM model,
drivers and hot loops over the reference set (`make map`, `test-map`; `docs/map.md`), and
semantics and backend (S8, gates 3 and 4): UW.EXE, SBFM.ADV and SBDIG.ADV generated whole,
the self-modified regions as entry guards and the scaler's exact cell walk; host lockstep
from the entry to the 3D view and the Amiga replay of it from generated code (S9, gate 5,
`make test-host`, `test-amiga-replay`, the sync set fixed in `tests/sync-set.csv`), the Amiga image playable live from the entry through character creation
into the first level (walking, turning, the panels), keys through IRQ 1 to the game's own
handler, and the
0.1 pre-alpha (S12, without gate 6 by the owner's decision; published with `make publish`): the release tooling, the slave's
memory measured and the release matrix (`docs/release.md`, `docs/whdload.md`). Read
`docs/open-work.md` first.

## Rules

- Commit directly to `main`, one verified coherent change per commit. Author and
  committer: Vesa Halttunen <vesuri@jormas.com>. Unsigned (`commit.gpgsign` and
  `tag.gpgsign` false, repository-local), `core.hooksPath=/dev/null`, no Co-Authored-By
  or other trailers. Never change global Git settings.
- Never commit original or byte-derived material: the archive, floppy images, installed
  files, executables, drivers, unpacked data, disassembly and listings, generated code or
  tables, captures, traces, saves or emulator state. They live in ignored `tmp/`, `ref/`
  and `build/`. Check `git status --ignored` before adding new files. Commit names and
  hashes only.
- The original DOS execution under the pinned reference emulator is the ground truth.
  Preserve the original's decisions; implement the services it calls. Unknown calls,
  control flow, code writes, ports, device accesses and interrupts are named loud stops,
  never guessed successes. A fallback or a no-op is not evidence that a path is safe.
- Third-party descriptions of the game's formats or engine (fan documentation,
  reimplementations) are hints only: anything taken from them is INFERRED until the
  original's code or the reference confirms it, and no third-party code is copied.
- Correctness needs tests against the original and positive completion signals. A
  timeout or an unreached probe is not a pass; a negative observation needs a control.
  Plant defects in every new gate and see it fail.
- No performance claims without matched-workload measurements.
- Never kill emulators or debuggers by process name (`pkill dosbox-x`, `pkill fs-uae`,
  `pkill gdb`); other projects run them. Kill only this project's recorded PIDs through
  the shared `FSUAE_COMMON` helper. DOSBox-X ignores SIGTERM. Never edit a running shell
  launcher.
- No personal paths or paths into other projects in tracked files. Name other projects
  by name. `~/.local` and `~/.local/share/amiga` are the allowed conventions. The repo
  path contains a space: quote every path in recipes and scripts. Trees that cannot
  live under a path with a space (DOSBox-X's autoconf build) go under `~/.local/src/`,
  linked from ignored `tools/vendor/`.
- Pin every input by SHA-256 or commit in `manifest/` and verify it before use.
  Leave the originals untouched. A differing output moves to `.replaced/`, never deleted.
- Before building any tool, emulator patch, runtime service or platform piece, check
  Secret Weapons of the Luftwaffe, Wing Commander 2 and X-Wing for it
  (`docs/port-plan.md`, "What the earlier ports have"). Copy and adapt at a commit pinned
  in `manifest/references.tsv`, with a one-line provenance header in each copied file.
  Once the import starts, keep a row per change to an imported file in `docs/upstream.md`.
- Shell scripts must work with macOS `/bin/bash` 3.2.
- Run every check, test and reference run at niceness 10 (the Makefile's `NICE`), so other
  projects' work keeps the machine; interactive play stays at normal priority.
- Parallelize, but never take the whole machine: at most a third of the cores at once
  (`JOBS` in the Makefile, 6 of 18; `UW_JOBS` carries it to the checks' own pools).
- `docs/open-work.md` is the only work queue. Remove completed items in their commit.
  Docs describe the current state; history belongs in Git.
- Names live in `disasm/symbols.csv` once analysis begins. Addresses use the original's
  own numbering, `(module, offset)` relative to the module's load image, never Amiga or
  emulator load addresses. Label evidence MEASURED, DERIVED or INFERRED.
- Owner decisions live in `docs/design.md` and change only with owner authorization. Ask
  at genuine decision points; proceed on documented defaults otherwise.

## Translator rules

From Wing Commander 2 `bd4f356` (and SWOTL before it), unchanged:

- Guest code reaches the Amiga only as translator output. Never hand-port a guest routine
  to C or assembly, never edit generated files (`build/gen/`), never fix output by hand:
  fix the translator or `annotations/` and regenerate (`make gen-check`: headers, digests
  and byte-identical regeneration).
- Hand-written code is the runtime and platform layer only, named by surface item, never
  by guest address (`make lint`). A native replacement of a guest routine needs the
  owner's per-routine authorization and an `annotations/hle.csv` row with its reason and
  oracle.
- A native routine is native 68k code (owner, AmigaXDev `1705608`, new-port-playbook §7
  "x86 translated or recovered"). One that replicates 8086-isms is a transliteration:
  working values squeezed through 16-bit registers or spilled to memory temporaries,
  register-pair or segment:offset arithmetic, working data in the guest's byte order,
  flags computed for no reader, string loops copied step by step. Hold the working set in
  data and address registers at its natural width and native byte order, and convert at
  the guest-RAM boundary only. The same holds for a routine recovered by hand into C or
  assembly.
- "It did not get faster, and we do not know why" is not a result. Profile a native
  against the code it replaces on the same workload, name where the cycles go, then fix
  it or record the measured cause.
- Phase gates (`docs/phases.md`; the steps in `docs/port-plan.md`) are hard: no work of a
  phase is committed before the previous gate passes. A milestone counts only if its
  pixels come from generated code.
- The original is the ground truth: the host and Amiga builds are never compared only with
  each other or with themselves.
- Verify the least that settles a change, as fast as it can be settled: checks stop at
  their first failure (host lockstep stops at the first difference and on a stall); a
  translator change whose generated bodies are unchanged (the sorted `; body` lines) runs
  no lockstep, and one whose bodies changed runs `make test-affected` (`tools/affected.py`:
  the milestones whose reference ran a changed label, the block differential on the
  changed labels the corpus ran); plants run when the check they test changes, at the shortest milestone
  where they fire; a poll-point change finds every row in one `--stale-polls` pass, then
  re-records once; every milestone runs only at a phase gate.
- `make status` first: a green check for unchanged declared inputs stands (`tools/checks.py`,
  `tests/checks.csv`). A new check gets its registry row, with every input it reads, in the
  commit that adds it: the runner's read log fails a run that reads an annotation, or
  generated code, its row does not declare; the stamp audit (`make check-audit`) at each
  gate is the control for the rest.
- Before building a runtime surface, harness feature or translator feature, check the
  donors' newer commits (Wing Commander 2, X-Wing, SWOTL) and start from theirs.

## Validation scope

- Run only the checks relevant to the changed code and its affected callers, consumers
  and shared contracts. State the selected checks and why before running them.
- Keep every selected check, oracle and tolerance. Scope by dependencies, never by
  whether a test passes. Green results for unchanged inputs stand.
- Docs-only changes: consistency and diff checks.

## Project docs

| Document | Read when |
|---|---|
| `README.md` | setting up a checkout: the inputs to supply and the commands |
| `docs/open-work.md` | before starting any work |
| `docs/design.md` | choosing an approach, donor or target; the owner decisions |
| `docs/port-plan.md` | before any step: the steps with their tracks, budgets and exits, the donors, the rules that save calendar time, the commands for running the original, and what to settle about this game |
| `docs/source-inventory.md` | anything about the supplied archive, disks and their contents |
| `docs/feasibility.md` | the original's measured frame cost and memory, and the target estimates (decision 2) |
| `docs/upstream.md` | changing a file imported from a donor: its row, the deferred tests |
| `docs/map.md`, `docs/drivers.md`, `docs/external-surface.md`, `docs/hot-loops.md` | what the game runs and touches: reach, self-modifying code, the CPU, the drivers, ports and interrupts, the hot loops (the last two generated by `make map`) |
| `docs/phases.md`, `docs/translator-design.md`, `docs/translation-lessons.md`, `docs/x86-notes.md`, `docs/vroomm.md` | translator work (the donors' contracts; facts theirs until re-derived) |
| `docs/amiga-arch.md`, `docs/amiga-lessons.md`, `docs/headless-fsuae.md`, `docs/toolchain.md`, `src/platform/amiga/framework/README.md` | Amiga platform work |
| `docs/irq-plan.md`, `docs/pointer-plan.md`, `docs/sound-plan.md`, `docs/speed-plan.md`, `docs/perf-method.md`, `docs/native-plan.md`, `docs/native-compute.md`, `docs/method-lessons.md` | interrupts, the pointer, sound, speed, native routines (the donors' methods) |

## Shared guidance

Shared guidance starts at `~/.local/share/amiga/docs/index.md`: read the rows that match
the task. It routes to the playbooks, references and shared tools (`docs/environment.md`,
"Shared tools"); this project follows `docs/playbooks/new-port-playbook.md` there. The
environment comes from AmigaXDev's `make setup`, and `amiga/env.sh` sources
`~/.local/share/amiga/env.sh`. Generic lessons go into AmigaXDev's docs (edit them there and
run `make share`); this repository keeps what is specific to this game.
