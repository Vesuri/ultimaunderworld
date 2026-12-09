# Release

Adapted from X-Wing's `docs/release.md` at `871ea0a` and Wing Commander 2's at `bd4f356`
(`manifest/references.tsv`; the imported files are in [upstream](upstream.md)). The release
set is plan step S12, without gate 6 (owner, 2026-12-01, [design](design.md)), with X-Wing's
released pipeline as its donor: 0.1, an alpha dated 09.12.2026 (owner, 2026-12-09; the published pre-alpha was dated 02.12.2026). The slave and the release
matrix (plan rule 12) are described in [whdload.md](whdload.md).

The Amiga release ships no game data. The user installs it from their own four-floppy DOS
release with `UltimaUnderworldInstallData` ([tools/install-data](../tools/install-data/README.md)), which
writes the 297 files Origin's installer writes for the reference machine's answers: Sound
Blaster music and speech, animating cut scenes (`manifest/dos-installed.sha256`;
[source inventory](source-inventory.md), "The installed tree"), `DATA/UW.CFG` included:
speech on, narrated on Paula ([design](design.md)).

## State (2026-12-09)

Built and tested (MEASURED):

- `make release` at `1f2a5d6`: `dist/UltimaUnderworld-0.1.lha`, 756,124 bytes,
  SHA-256 `9f0ab260…7ca66cf5`. The audit passes: 10 members, and no original block among
  443,268, forward or reversed. The archive dated 02.12.2026 is in `.replaced/dist-20261209`.
- `tools/package_preinstalled.py`: `dist/UltimaUnderworld-0.1-preinstalled.lha`, 5,850,372
  bytes, the drawer real Installer 43 installed from that archive in FS-UAE from the owner's
  floppy images (`test_release_installer.py fresh --archive --keep`); the owner's copy only,
  never published.
- Real Installer 43 installs that archive in FS-UAE (`test_release_installer.py fresh
  --archive`), the save drawers `SAVE0`–`SAVE4` included. The release image runs under
  WHDLoad on the 68030 (`test_whdload.py --mode run`).
- The release matrix under WHDLoad ([whdload](whdload.md#release-matrix)) passed on the
  alpha build at `559c704`, each case with its plant: the 68030, the 68030 with its MMU, the
  68040, the 68060 and NTSC; a game saved and loaded; the Workbench start; Installer 43 in
  every mode. The S13 speed commits came after it.
- The FM music and effects 6 dB below the speech (owner, 2026-12-01, [design](design.md)).

Not yet:

- the owner's run of the release on the A1200 with WHDLoad: started directly, it plays on
  the owner's A1200 with a 68040 (owner, 2026-12-09; [open work](open-work.md));

## Pipeline

- **Version:**
  - `VERSION` holds `0.1`.
  - The literal version and date 09.12.2026 appear in the game's `$VER`
    (`src/platform/amiga/version.s`), in the slave's `slv_info` and `$VER`, in the helper's
    `$VER` (`tools/install-data/install_config.h`), in `Install`'s `$VER`, in the ReadMe's
    History and in the archive's LHA date stamp.
  - Nothing is stamped at build time, so `tools/check_release.py` asserts all of them.
- **Label:** alpha (owner, 2026-12-09): the slave's `slv_info` and the ReadMe's notice; the
  archive's name (`UltimaUnderworld-0.1.lha`) carries none, as X-Wing's and Comanche's; the
  audit refuses a pre-alpha notice or slave info left. The published 0.1 is the pre-alpha. No speed figure: the ReadMe says in words that a 50 MHz 68030 plays
  it acceptably (the owner's play), and the audit refuses a rate or timing figure in it.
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
    and the DOS stamp of 09.12.2026;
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
  `dist/UltimaUnderworld-$(cat VERSION).lha` and writes its `.sha256`; `make release-check`
  audits that archive again.

- **Preinstalled copy (the owner's test machine only):** `tools/test_release_installer.py
  fresh --archive dist/UltimaUnderworld-0.1.lha --keep tmp/preinstalled/UltimaUnderworld` installs the release
  archive with real Installer 43 in FS-UAE and keeps the drawer; `tools/package_preinstalled.py
  tmp/preinstalled/UltimaUnderworld dist` packs it, with its drawer icon, as
  `dist/UltimaUnderworld-0.1-preinstalled.lha`. It holds the installed game files: never
  published or committed.

## Publishing

`make publish` is X-Wing's (`tools/publish_release.py` at `149d927`, from the WHDLoad
project's `make release PUBLISH=1`).

- **Dry run:** without `PUBLISH=1` it prints the tag, title, files and notes.
- **Checks:** it needs a clean tree. It remakes the build outputs at HEAD, audits the
  archive against them and checks the `.sha256`.
- **Publishing:** with `PUBLISH=1` it also checks the GitHub account (Vesuri) and that HEAD
  is on `main` on GitHub. It pushes a lightweight tag, the version (`0.1`), on HEAD, and
  creates the GitHub release `Ultima Underworld <version> (dd.mm.yyyy)` on
  `Vesuri/ultimaunderworld`, a normal release marked latest.
- **Notes:** the alpha notice with a link to the README's "What to expect from 0.1",
  then the items of the version's ReadMe history entry, then that the game files come
  from the player's own floppies.
- **Assets:** it uploads the archive and its `.sha256`, then downloads the archive again
  to compare.
