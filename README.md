# Ultima Underworld

An Amiga port of Ultima Underworld: The Stygian Abyss (Blue Sky Productions / Origin
Systems, 1992), from the DOS release. The project setup, the disk inventory, the port plan,
the pinned reference DOSBox-X, a scripted install of the original, reference milestones from
the entry to the first level's lower floor, and the translator, runtime and Amiga layers imported from Wing
Commander 2 exist. The whole program is translated (`make gen`) and checked against the
original instruction by instruction and block by block (`make test`), but it does not run
yet: its launch stops loudly until the vertical slice (S9). The original can be played
(`make dos-play`).

## Inputs

AmigaXDev's `make setup` supplies the shared tools (`~/.local/share/amiga/env.sh`),
including 7zz and DOSBox-X. Supply the original yourself, read-only, at the path below.
Git ignores it; `manifest/originals.sha256` pins its SHA-256.

| Path | What |
|---|---|
| `tmp/originals/000409_ultima_underworld.7z` | the DOS release on four 1.44 MB floppy images, 5,385,682 bytes, SHA-256 `e503f59f…dfacfafa85` |
| `tmp/Ultima Underworld Players Guide and help (Origin) PC.pdf` | a scan of Origin's PC player's guide, 2,848,176 bytes, SHA-256 `2b7744b1…5ca5307b5`; used for hints on play (its walkthrough), never as evidence |

## Commands

```sh
make verify-input   # the archive against manifest/originals.sha256
make dos-disks      # disk1-4.img into tmp/dos/disks, checked; prints DISKS PASS
make check          # the inputs, the m68k toolchain, amigaxdev, the DOSBox-X tree and 7zz
make dos-emulator   # the patched reference DOSBox-X under ~/.local/src/uw-dosbox-x; BUILD PASS
make dos-oracle     # the unpatched heavy-debug DOSBox-X beside it, for single-step checks and the x86 differential's oracle (make test)
make inspect        # the disk inventory against the manifests; prints INSPECT PASS
make dos-install    # Origin's installer by script into tmp/dos/installed/UW; INSTALL PASS
make dos-configure  # an AdLib copy in tmp/dos/configured/adlib/UW; CONFIGURE PASS
make dos-compare    # which installed files are LHA members
make dos-play       # play in a window; saves persist in tmp/dos/play (FRESH=1, SOUND=adlib, CYCLES=n,
                    # FROM=m07-save adds that milestone's pinned save)
make dos-shell      # a DOS prompt in that play copy
make dos-reference  # every reference milestone, headless, against its pins; MILESTONES PASS
make dos-run M=m05-level1    # one milestone; dos-shot also writes each snapshot as PNG
make dos-frame-time # the 3D view's frame cost at 12000 and 24000 cycles (docs/feasibility.md)
make test-dos       # the tree check, the inventory and install controls, with their plants
make dos-counts     # turning, walking and combat runs with execution counts (the hot loops)
make map            # gate 2: regenerate the annotations, docs/external-surface.md and hot-loops.md
make test-map       # gate 2 over the reference set, then its plants
make gen            # translate the in-scope modules into build/gen (none yet)
make gen-check      # generated headers, digests and byte-identical regeneration
make test           # lint, decoder, the x86 and 68020 differentials, guards, unit tests, the host smoke
make test-sabotage  # planted faults the differentials and the smokes must catch
make host           # the host image for Unicorn 68020 (build/host/uw.elf)
make amiga          # the Amiga image (amiga/out/Uw.exe); make smoke boots it under FS-UAE
make status         # every check: green, red, stale or never, by the hash of its inputs
make check-run      # run what is not green and store it (TIER=, NAMES=, FRESH=1)
make check-audit    # re-run stamped green checks from scratch (the control for their inputs)
```

See the [source inventory](docs/source-inventory.md), [design](docs/design.md),
[port plan](docs/port-plan.md), [open work](docs/open-work.md), [upstream](docs/upstream.md) and
the [agent rules](AGENTS.md).
