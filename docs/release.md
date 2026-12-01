# Release

Adapted from X-Wing's `docs/release.md` at `871ea0a` and Wing Commander 2's at `bd4f356`
(`manifest/references.tsv`; the imported files are in [upstream](upstream.md)). The release
set is plan step S12: the 0.1 alpha, labelled without gate 6 (owner, 2026-12-01,
[design](design.md)), with X-Wing's released pipeline as its donor. The slave and the release
matrix (plan rule 12) are described in [whdload.md](whdload.md).

The Amiga release ships no game data. The user installs it from their own four-floppy DOS
release with `UltimaUnderworldInstallData` ([tools/install-data](../tools/install-data/README.md)), which
writes the 297 files Origin's installer writes for the reference machine's answers: Sound
Blaster music and speech, animating cut scenes (`manifest/dos-installed.sha256`;
[source inventory](source-inventory.md), "The installed tree"), `DATA/UW.CFG` included:
speech on, narrated on Paula ([design](design.md)).

## State (2026-12-01)

Built and tested (MEASURED):

- `make release` at `d48c9ed`: `dist/UltimaUnderworld-0.1-prealpha.lha`, 751,108 bytes,
  SHA-256 `af0a728f…ce2ca3`; the audit passes (10 members, no original block among 443,268,
  forward or reversed).
- Real Installer 43 installs that archive in FS-UAE (`test_release_installer.py fresh
  --archive`): the game files equal the pinned tree but for `UW.CFG`'s speech device, and
  `data/UltimaUnderworld` equals the release image. That drawer, packed, is
  `dist/UltimaUnderworld-0.1-prealpha-preinstalled.lha` (303 files, the owner's test copy).
- `UWInstallData` (now `UltimaUnderworldInstallData`) on the host and on the 68020, its
  plants and a planted speech-on helper caught; Installer 43 in every mode and its plant; the
  slaves' `smoke`, `boot` and `load` and their plants; the audit's plants.
- The release image on a cycle-exact 68040 (FS-UAE `a1200-040`) runs the logo, the title
  and the introduction's captions; the owner's real A1200 lost every wait, click and key to
  an empty joystick port read as pressed (fixed in `d48c9ed`, not yet re-run there).

Not yet:

- the archive rebuilt with speech on (owner, 2026-12-01): the archive above writes
  `UW.CFG` with no speech device;
- the release image with the port 2 fix on the owner's A1200 (the preinstalled copy);
- `test_whdload.py --mode run`: the game played under the slave;
- the slave's memory: `CHIPMEMSIZE` and `FASTMEMSIZE` are PROVISIONAL until the MemFree
  slave measures them ([whdload.md](whdload.md#memory)).

## Pipeline

- **Version:**
  - `VERSION` holds `0.1`.
  - The literal version and date 01.12.2026 appear in the game's `$VER`
    (`src/platform/amiga/version.s`), in the slave's `slv_info` and `$VER`, in the helper's
    `$VER` (`tools/install-data/install_config.h`), in `Install`'s `$VER`, in the ReadMe's
    History and in the archive's LHA date stamp.
  - Nothing is stamped at build time, so `tools/check_release.py` asserts all of them.
- **Label:** alpha: the archive's name (`UltimaUnderworld-0.1-alpha.lha`), the slave's
  `slv_info`, the ReadMe's notice; the audit refuses a pre-alpha label left. No speed
  figure: the ReadMe says in words that a 50 MHz 68030 plays it acceptably (the owner's
  play), and the audit refuses a rate or timing figure in it.
- **Release image:**
  - `make amiga-release` builds `build/amiga-release` with `RELEASE=1` (`UW_RELEASE`: the
    Shell template and tool types take `ANALOGJOYSTICK` only).
  - It is stripped with `elf2hunk -s` to `amiga/out/Uw-release.exe`;
    `tools/hunk_size.py --release-of` checks that no symbol or debug record remains and
    every loadable record equals the unstripped `build/amiga-release/out/Uw.exe`.
  - `make release-repro` makes a second build in its own directory and `cmp`s the
    stripped images.
- **Package:** `tools/package_release.py`:
  - takes an explicit allowlist: `UltimaUnderworld` (the stripped image), `UltimaUnderworld.slave`, `UltimaUnderworld.inf`,
    `UltimaUnderworldInstallData`, `Install`, `Install.info`, `ReadMe`, `ReadMe.info` and
    `LICENSE.LGPL.txt`, under `UltimaUnderworld Install/` with the drawer icon;
  - packs them with AmigaXDev's `amigaxdev.release`: LH5, level-0 headers, sorted members
    and the DOS stamp of 01.12.2026;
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
    sections and alpha notice and no speed figure, the slave header (flags, Chip,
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
  - installed: `UltimaUnderworld/{UltimaUnderworld.info, UltimaUnderworld(WHDLoad).info, UltimaUnderworld.slave, ReadMe, ReadMe.info,
    data/{UltimaUnderworld, the 297 game files}}`. `UltimaUnderworld.info` starts the program directly (default tool
    `data/UltimaUnderworld`; on a Workbench start the program makes the tool's drawer current,
    `amiga_platform.c` `wb_options`); `UltimaUnderworld(WHDLoad).info` has WHDLoad as its default tool
    and `Slave=UltimaUnderworld.slave` and `PreLoad`; both a 16 KiB stack.
  - `data/SAVE0`-`SAVE4`, the game's save directories, made by the script: WHDLoad's
    file system cannot create a directory ([whdload](whdload.md#files)); the installer
    test requires them and plants their absence.
  - `make t-release-workbench` (`amiga/workbench_check.sh`, X-Wing's
    `test-release-workbench`): the drawer installed by real Installer 43 from the release
    files, started from its `UltimaUnderworld.info` in `SYS:WBStartup` on the 68030, must
    reach m01-title's label with the Workbench message held; a tool icon, the `BENCH`
    refusals, the Shell arguments and the release image's refusals besides; its plant run
    inverts every case.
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
  `dist/UltimaUnderworld-$(cat VERSION)-alpha.lha` and writes its `.sha256`; `make release-check`
  audits that archive again.

- **Preinstalled copy (the owner's test machine only):** `tools/test_release_installer.py
  fresh --archive dist/UltimaUnderworld-0.1-alpha.lha --keep tmp/preinstalled/UltimaUnderworld` installs the release
  archive with real Installer 43 in FS-UAE and keeps the drawer; `tools/package_preinstalled.py
  tmp/preinstalled/UltimaUnderworld dist` packs it, with its drawer icon, as
  `dist/UltimaUnderworld-0.1-alpha-preinstalled.lha`. It holds the installed game files: never
  published or committed.

Publishing (X-Wing's `tools/publish_release.py`) is not imported: the owner decides how the
alpha is published.
