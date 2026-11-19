# Ultima Underworld

An Amiga port of Ultima Underworld: The Stygian Abyss (Blue Sky Productions / Origin
Systems, 1992), from the DOS release. Only the project setup exists: the owner's floppy
images are pinned and extracted. Nothing has been installed, run or analysed, and there
is no port code yet.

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
make check          # the inputs, the m68k toolchain, amigaxdev, dosbox-x and 7zz
```

See the [source inventory](docs/source-inventory.md), [design](docs/design.md),
[port plan](docs/port-plan.md), [open work](docs/open-work.md) and the
[agent rules](AGENTS.md).
