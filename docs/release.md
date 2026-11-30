# Release

Adapted from X-Wing's `docs/release.md` at `871ea0a` and Wing Commander 2's at `bd4f356`
(`manifest/references.tsv`; the imported files are in [upstream](upstream.md)). The release
set is plan step S12's track C, brought forward for the 0.1 pre-alpha ([design](design.md),
[open work](open-work.md)); the release matrix (plan rule 12) is not part of it. The slave
is described in [whdload.md](whdload.md).

The Amiga release ships no game data. The user installs it from their own four-floppy DOS
release with `UWInstallData` ([tools/install-data](../tools/install-data/README.md)), which
writes the 297 files Origin's installer writes for the reference machine's answers: Sound
Blaster music and speech, animating cut scenes (`manifest/dos-installed.sha256`;
[source inventory](source-inventory.md), "The installed tree"), but `DATA/UW.CFG` with no
speech device: the port plays no speech yet, and with speech off the game draws the
introduction's captions ([design](design.md)).

## State (2026-11-25)

Built and tested now (MEASURED):

- `UWInstallData` on the host, from the images and from the copied files, equals the
  pinned tree byte for byte; its refusals and the plants of its LHA gates pass
  (`t-install-data`, `t-sab-install-data`). The 68020 build installs the same tree in
  FS-UAE (`t-install-data-amiga`).
- The slaves build; `smoke`, `boot` and `load` pass on the 68030 (`t-whdload`), and the
  load oracle's plants fail as they should (`t-sab-whdload`).
- `release/Install` runs in Installer 43 in every mode (`t-release-installer`), with the
  helper standing in for the game executable; a planted script (the direct icon's default
  tool changed) is refused (`t-sab-release-installer`).
- The audit and the packager catch their plants on a stand-in executable
  (`t-sab-release`); the slave, the helper, the icons, `Install` and the ReadMe hold no
  original block.
- A release image built on 2026-11-25 from the working tree of that day (not a release
  candidate: the generated program was still changing) strips to 2,215,744 bytes with no
  symbol or debug record, holds no 64-byte original block forward or reversed
  (`tools/test_release_audit.py --exe amiga/out/Uw-release.exe`: the control passes and
  the plants are caught in it), and the slave's loader relocates it (`--mode load`: 6 hunks,
  2,387,984 bytes).

Not yet (each waits for the pre-alpha's earlier items):

- the release image from a committed tree and the audit of the real archive
  (`make release`, which refuses a dirty tree);
- `test_whdload.py --mode run`: the game run live under the slave (open work, pre-alpha
  item 2; the image itself plays live under `amiga/debug.sh`);
- the slave's memory: `CHIPMEMSIZE` and `FASTMEMSIZE` are PROVISIONAL until the MemFree
  slave measures them ([whdload.md](whdload.md#memory));
- the ReadMe's "What has been checked" states the pre-alpha's acceptance; it is true only
  once the play test of item 1 holds.

## Pipeline

- **Version:**
  - `VERSION` holds `0.1`.
  - The literal version and date 30.11.2026 appear in the game's `$VER`
    (`src/platform/amiga/version.s`), in the slave's `slv_info` and `$VER`, in the helper's
    `$VER` (`tools/install-data/install_config.h`), in `Install`'s `$VER`, in the ReadMe's
    History and in the archive's LHA date stamp.
  - Nothing is stamped at build time, so `tools/check_release.py` asserts all of them.
- **Label:** pre-alpha: the archive's name (`UW-0.1-prealpha.lha`), the slave's
  `slv_info`, the ReadMe's notice. No speed figure: the ReadMe says in words that a 50 MHz
  68030 plays it acceptably (the owner's play), and the audit refuses a rate or timing
  figure in it.
- **Release image:**
  - `make amiga-release` builds `build/amiga-release` with `RELEASE=1` (`UW_RELEASE`: the
    Shell template and tool types take `ANALOGJOYSTICK` only).
  - It is stripped with `elf2hunk -s` to `amiga/out/Uw-release.exe`;
    `tools/hunk_size.py --release-of` checks that no symbol or debug record remains and
    every loadable record equals the unstripped `build/amiga-release/out/Uw.exe`.
  - `make release-repro` makes a second build in its own directory and `cmp`s the
    stripped images.
- **Package:** `tools/package_release.py`:
  - takes an explicit allowlist: `Uw` (the stripped image), `Uw.slave`, `Uw.inf`,
    `UWInstallData`, `Install`, `Install.info`, `ReadMe`, `ReadMe.info` and
    `LICENSE.LGPL.txt`, under `UW Install/` with the drawer icon;
  - packs them with AmigaXDev's `amigaxdev.release`: LH5, level-0 headers, sorted members
    and the DOS stamp of 30.11.2026;
  - refuses any member whose SHA-256 is an original's: `release/originals.sha256` (the
    four images and their archive) and every manifest that pins original or byte-derived
    material (`originals`, `dos-disks`, `dos-disk-files`, `dos-lha-members`,
    `dos-installed`, `dos-configured-adlib`, `milestones`);
  - refuses to overwrite an archive.
- **Audit:** `tools/check_release.py`:
  - decodes every member with Lhasa, and checks the CRCs, the exact member set and
    identity with the build outputs;
  - scans every member, at every offset, for any 64-byte block (more than 8 distinct
    bytes) of the 297 installed files and the four floppy images, forward or byte-reversed
    (guest RAM order): 443,268 blocks;
  - checks the HUNK and icon magics, the version strings, the archive name, the ReadMe's
    sections and pre-alpha notice and no speed figure, the slave header (flags, Chip,
    ExpMem, Help, `ws_DontCache`) and refuses the original's file names.
  - Plants (`tools/test_release_audit.py`, MEASURED 2026-11-25): a block of `UW.EXE` at an
    odd offset of the executable is caught forward and reversed, 63 bytes of it are not; a
    block of `disk3.img` in the slave is caught; a member equal to `INSTALL.DAT` is refused
    by the packager; a speed figure or a missing notice in the ReadMe and a changed ExpMem
    are refused.
- **Installer:** `release/Install`, Installer 43, with X-Wing's flow and Wing Commander 2's
  floppy loop:
  - ReadMe first (MultiView, else More), the WHDLoad and Kickstart checks (warnings: the
    direct start needs neither), `WHDLInstPath`, Remove or Keep an existing drawer, Use
    existing or Replace the game files;
  - the four disks as images or copied files in a drawer, or the PC floppies one by one in
    `PC0:` (copied into `InstallDisks`);
  - the helper unpacks into `InstallStaging`, and its output is copied into `data/` only
    after it succeeds, so a refused source leaves an install as it was;
  - installed: `UW/{UW.info, UW (WHDLoad).info, Uw.slave, ReadMe, ReadMe.info,
    data/{Uw, the 297 game files}}`. `UW.info` starts the program directly (default tool
    `data/Uw`; on a Workbench start the program makes the tool's drawer current,
    `amiga_platform.c` `wb_options`); `UW (WHDLoad).info` has WHDLoad as its default tool
    and `Slave=Uw.slave` and `PreLoad`; both a 16 KiB stack.
  - Space: about 15 MB installed (11,464 KiB of game files plus the program); 32 MB free
    while it runs, 38 MB from floppies (INFERRED from the tree and the disks' 5.5 MB).
  - `tools/test_release_installer.py` drives real Installer 43 in FS-UAE on a 68020 with
    the Amiga helper: `fresh` (images), `files`, `floppies` (each request answered by
    assigning `PC0:` to that disk's files), `keep` and `replace` (a saved game survives),
    `remove`, `bad-disks` (a refused source leaves the install unchanged). The installed
    tree must equal `tmp/dos/installed/UW`, and the two icons their default tools, tool
    types and stack. `--archive LHA` installs from a release archive.
- **Make:** `make release` refuses a tree with uncommitted changes, builds the release
  image, the slaves and the helper, then packages and audits
  `dist/UW-$(cat VERSION)-prealpha.lha` and writes its `.sha256`; `make release-check`
  audits that archive again.

- **Preinstalled copy (the owner's test machine only):** `tools/test_release_installer.py
  fresh --archive dist/UW-0.1-prealpha.lha --keep tmp/preinstalled/UW` installs the release
  archive with real Installer 43 in FS-UAE and keeps the drawer; `tools/package_preinstalled.py
  tmp/preinstalled/UW dist` packs it, with its drawer icon, as
  `dist/UW-0.1-prealpha-preinstalled.lha`. It holds the installed game files: never
  published or committed.

Publishing (X-Wing's `tools/publish_release.py`) is not imported: the owner decides how the
pre-alpha is published.
