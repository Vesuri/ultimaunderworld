# Ultima Underworld

An Amiga port of Ultima Underworld: The Stygian Abyss (Blue Sky Productions / Origin
Systems, 1992), from the DOS release. The project setup, a read-only inventory of the
floppies, the port plan and the pinned reference DOSBox-X exist. Nothing has been installed
or run, and there is no port code yet.

## Inputs

AmigaXDev's `make setup` supplies the shared tools (`~/.local/share/amiga/env.sh`),
including 7zz and DOSBox-X. Supply the original yourself, read-only, at the path below.
Git ignores it; `manifest/originals.sha256` pins its SHA-256.

| Path | What |
|---|---|
| `tmp/originals/000409_ultima_underworld.7z` | the DOS release on four 1.44 MB floppy images, 5,385,682 bytes, SHA-256 `e503f59f…dfacfafa85` |

## Commands

```sh
make verify-input   # the archive against manifest/originals.sha256
make dos-disks      # disk1-4.img into tmp/dos/disks, checked; prints DISKS PASS
make check          # the inputs, the m68k toolchain, amigaxdev, the DOSBox-X tree and 7zz
make dos-emulator   # the patched reference DOSBox-X under ~/.local/src/uw-dosbox-x; BUILD PASS
make dos-oracle     # the unpatched heavy-debug DOSBox-X beside it, for single-step checks
make test-dos       # the tree check and its three plants
```

See the [source inventory](docs/source-inventory.md), [design](docs/design.md),
[port plan](docs/port-plan.md), [open work](docs/open-work.md) and the
[agent rules](AGENTS.md).
