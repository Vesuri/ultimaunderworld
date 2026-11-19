# Open work

In playbook order (AmigaXDev `docs/playbooks/new-port-playbook.md`). Only the project setup
has been done: the archive and the four floppy images are pinned (`make dos-disks`). Items
1–3 need no owner decision; item 4 brings the owner the evidence for theirs. Later phases
are added from the donor's `docs/phases.md` in item 4.

1. Inventory the disks without running them.
   Read the four images directly (FAT12 is expected for 1.44 MB DOS floppies, still to
   confirm; X-Wing's and WC2's installer helpers have FAT12 readers; no mounting, nothing
   written outside `tmp/`): boot sectors, volume labels, file lists, sizes, dates.
   Identify the installer and its catalog format ([port plan](port-plan.md#settle-these-about-this-game-first)),
   the executables (`python3 -m amigaxdev.dos.mz_info`), packers, overlays, driver files,
   and the release (version and date strings, language). Run the opcode census on every
   executable code image.
   Acceptance: `make inspect` reproduces the labels, the per-disk file list with SHA-256
   (`manifest/dos-disk-files.sha256`) and the headers from the local images, and prints the
   census. `docs/source-inventory.md` records the findings with evidence classes, and
   says whether the game needs anything beyond 16-bit real mode with 80186/286 forms.
2. Build the scripted reference DOSBox-X.
   Copy X-Wing's `tools/build_dosbox_x.sh`, `tools/dosbox_x.py` (tree check) and the generic
   patches in `tools/patches/` at a pinned commit, renamed to `UW_`; build outside the repo
   path. Pin DOSBox-X by commit in `manifest/references.tsv`.
   Acceptance: `make dos-emulator` builds it; the tree check passes before every run and
   fails on a planted edit to a patched source file and on a stale binary.
3. Install and configure the game with its original installer.
   Script the installer as X-Wing's `tools/dos/install.script` does (waits on emulated
   time, text and video mode; keys; disk swaps), from fresh copies of the images.
   Acceptance: `make dos-install` prints INSTALL PASS only from a positive DONE marker; the
   installed tree equals `manifest/dos-installed.sha256`, and two independent installs are
   identical. A separate configure step (sound and memory choices) is pinned in
   `manifest/dos-configured.sha256` if the game has one. A negative control (a wrong
   answer or a missing disk) fails. `make dos-play` opens a window on a fresh copy.
4. Feasibility and the owner decisions.
   With the installed game: the frame-limiter probe on the heaviest scene the first
   minutes reach ([port plan](port-plan.md#feasibility-before-the-owner-sets-the-cpu)),
   and the memory, EMS and XMS use. Put the approach, donor and commit, CPU, chipset,
   memory, sound and copy-protection rows to the owner with this evidence.
   Acceptance: the owner's choices are in `docs/design.md`. Then P0 lands as one commit:
   the donor's translator rules into `AGENTS.md`, its `docs/phases.md` and
   `docs/translator-design.md` copied with each decision marked kept or changed, the
   donor pinned in `manifest/references.tsv`, `docs/upstream.md` started, and
   `docs/port-plan.md` rewritten from draft to the plan.
5. P1, the reference loop: the gate 1 exit in the donor's `docs/phases.md`.
   Acceptance (before the copy): one command boots the installed game from a disposable
   copy, reaches the first named milestones past the intro by guest state, writes
   reproducible RAM, VRAM and DAC captures, and the entry dump agrees with the image
   rebuilt from the files and the loader model.
6. P2, the static and live map: the gate 2 exit in the donor's `docs/phases.md`.
   Acceptance (before the copy): the overlay or module mechanism, entry points, indirect
   targets, interrupts, ports, VGA use and driver interface are mapped; static map and
   traces agree, and no executed byte is unclassified.
