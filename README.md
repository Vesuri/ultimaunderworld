# Ultima Underworld — Amiga

An unofficial Amiga port of the 1992 PC role-playing game **Ultima Underworld: The Stygian
Abyss** by Blue Sky Productions and Origin Systems. Descend into the Stygian Abyss to rescue
the baron's daughter, in a first-person 3D dungeon you walk through freely.

The port runs the original game code, translated offline from 16-bit x86 to 68020 by this
repository's static translator; there is no x86 emulator. The game runs as the original's
VGA version (320×200, 256 colours) on AGA, set up as on a PC with a Sound Blaster: its
music and sound effects play on Paula.

Current Amiga release: **0.1 (01.12.2026), an alpha**.

## What to expect from 0.1

0.1 is an alpha. It runs the game from its start into the first level and saves and loads
there, and it is for people who want to try the port early and report what they find.

- **Checked against the original:** the translated code was compared step by step with the
  PC original under DOSBox-X from the start through the title, the main menu and character
  creation into the first level, walking, turning and saving a game. The game was then
  played on an emulated A1200 with a 50 MHz 68030: the introduction with its captions,
  character creation and the first level. Under WHDLoad it was started on an emulated
  68030, 68040 and 68060, and a game was saved in the first level and loaded again.
- **Speed:** on a 50 MHz 68030 the game is playable: the 3D view's frame rate is acceptable
  for walking and looking around, though not as smooth as on a fast PC. A faster CPU helps.
  Only the first speed work is done; there are plenty of known optimization opportunities,
  and future releases will address them.
- **Speech:** the introduction and the cut scenes are narrated, as on the PC with a Sound Blaster.
- **Unsupported paths stop the game:** where the game does something the port does not
  support yet, it stops rather than guessing. Most of the game beyond the start of the first
  level is untested.
  - Started from the **UltimaUnderworld** icon, a stop returns to Workbench without a message.
  - Under WHDLoad the game freezes at a stop: press Help to quit.
  - From a Shell (in the installed drawer's `data`, run `UltimaUnderworld`), a line starting with
    `UW_STOP` names the stop.
  - Please [report it](https://github.com/Vesuri/ultimaunderworld/issues) with that line
    and what you were doing.
- **Saving:** saved games are written as on the PC; saving and loading have been tested in
  the first level only. Keep copies of saved games you care about.
- **Testing:** on an emulated A1200 with a 68030, 68040 and 68060, started directly and with
  WHDLoad; not yet on real hardware. Under WHDLoad keep PreLoad on: without it the game
  crashed once in three test starts.
- **Memory:** 8 MB Fast RAM, started directly or with WHDLoad.
- **Sound:** the music and sound effects of the PC version with a Sound Blaster, played on
  Paula. This part is not finished: some sounds may be missing or wrong.
- **Not yet:** a joystick.

## Requirements and installation

- An AGA Amiga (A1200 or A4000) with Kickstart 3.0+ and a **68030 or better**; the faster
  the better. Installer 43+.
- **2 MB Chip RAM and 8 MB Fast RAM**.
- To start it with WHDLoad: WHDLoad 17+ and an A1200 or A4000 Kickstart 3.1 image with its
  RTB file.
- The four 1.44 MB PC floppies of **Ultima Underworld** (Origin, 1992), as `disk1.img` to
  `disk4.img`, as the files of all four disks copied into one drawer, or the floppies
  themselves in `PC0:` (CrossDOS, a high-density drive). Other releases, such as the CD-ROM
  editions, are not supported.

Extract `UltimaUnderworld-0.1-alpha.lha`, open its **UltimaUnderworld Install** drawer and run **Install**. Select
the destination and where the disks are. Every file is checked, and damaged or other disks
are refused. The game is installed as the original installer sets it up for a Sound
Blaster, with the animating cut scenes and speech. It takes about 15 MB; the
install needs 32 MB free while it runs, 38 MB from floppies. Updating keeps saved games.

The installed **UltimaUnderworld** drawer has two icons for the same program:

- **UltimaUnderworld** starts the game directly: no WHDLoad or Kickstart image needed.
- **UltimaUnderworld(WHDLoad)** starts it with WHDLoad: **Help** quits at any time and Workbench comes
  back as it was.

No original game code or data, Kickstart image or WHDLoad binary is distributed. See
[the release ReadMe](release/ReadMe) for the supported Kickstart file names and the full
instructions.

## Controls

Mouse and keyboard work as in the PC original, with keys at their US keyboard positions;
see the original manual. Under WHDLoad, the QuitKey (**Help**) quits immediately, without
saving.

## Building

The game uses `m68k-amiga-elf-gcc`, `elf2hunk` and vasm; the WHDLoad slave also needs the
WHDLoad SDK includes. The environment comes from AmigaXDev's `make setup`
(`~/.local/share/amiga/env.sh`).

```sh
make release          # dist/UltimaUnderworld-$(cat VERSION)-alpha.lha, audited; clean tree only
make amiga            # standalone executable: amiga/out/Uw.exe
make status           # every check: green, red, stale or never
```

The tests compare the port with the original running under a scripted, pinned DOSBox-X
(`make dos-emulator`). They need the inputs below, which you supply yourself, read-only, at
these paths. Git ignores them, and `manifest/` pins their SHA-256.

| Path | What |
|---|---|
| `tmp/originals/000409_ultima_underworld.7z` | the DOS release on four 1.44 MB floppy images, 5,385,682 bytes, SHA-256 `e503f59f…dfacfafa85` |
| `tmp/Ultima Underworld Players Guide and help (Origin) PC.pdf` | a scan of Origin's PC player's guide, 2,848,176 bytes, SHA-256 `2b7744b1…5ca5307b5`; used for hints on play (its walkthrough), never as evidence |

Setting up the reference and the checks:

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
make gen            # translate UW.EXE and the Sound Blaster drivers into build/gen
make gen-check      # generated headers, digests and byte-identical regeneration
make test           # lint, decoder, the x86 and 68020 differentials, guards, unit tests, the host smoke
make test-sabotage  # planted faults the differentials and the smokes must catch
make host           # the host image for Unicorn 68020 (build/host/uw.elf)
make amiga          # the Amiga image (amiga/out/Uw.exe); make smoke boots it under FS-UAE
make status         # every check: green, red, stale or never, by the hash of its inputs
make check-run      # run what is not green and store it (TIER=, NAMES=, FRESH=1)
make check-audit    # re-run stamped green checks from scratch (the control for their inputs)
```

How the port works, its gates and what comes next are in the [port plan](docs/port-plan.md),
[design](docs/design.md) and [phases](docs/phases.md). Remaining work is in
[open-work.md](docs/open-work.md), and [AGENTS.md](AGENTS.md) indexes the other docs.

## Credits and licensing

Ultima Underworld: The Stygian Abyss and its original assets belong to their respective
copyright holders. This is an unofficial fan port, not affiliated with or endorsed by them.
Amiga port by Vesa Halttunen (Vesuri).

The install helper uses the AmigaXDev installer helpers (LGPL-2.1-or-later; see
[its README](tools/install-data/README.md)). That licence applies to the helper only, not to
the original game.
