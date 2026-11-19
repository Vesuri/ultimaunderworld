# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason. Decision 1 (approach, donor, scope, reference machine) is with the owner;
items 1–3 do not wait for it, item 4 does. Items 2–3 (track A) and item 4 (track B) touch
disjoint files and can run in parallel sessions. Steps 7–14 become items here from the
donor's `docs/phases.md` in item 4.

1. Inventory as a make target (plan step 1).
   Reproduce the read-only inventory in [source inventory](source-inventory.md) from the
   local images, nothing written outside `tmp/`:
   - FAT12 boot sectors and volume labels;
   - per-disk file lists with SHA-256 (`manifest/dos-disk-files.sha256`);
   - every LHA member with its method, CRC-16 and SHA-256, decoded by 7-Zip and by LHa for
     UNIX (`manifest/dos-lha-members.sha256`);
   - the MZ header and the FBOV block;
   - the census of `UW.EXE`'s root image and overlay area against a random control of
     the same length.

   Acceptance:
   - `make inspect` prints the labels, the lists, the headers and the census, and prints
     INSPECT PASS only when both manifests match;
   - the two LHA decoders agree on every member;
   - a copy of an image with one flipped byte in a member fails, naming the member;
   - `docs/source-inventory.md` cites the target for each number.
2. The pinned DOSBox-X (plan step 2).
   - Copy X-Wing's `tools/build_dosbox_x.sh`, `tools/build_dosbox_x_debug.sh`,
     `tools/dosbox_x.py` and `tools/patches/` at the commit in `manifest/references.tsv`:
     the 12 generic patches plus `script`, `key-wait`, `retrace` and `watch`.
   - Add WC2's `idle-irq` patch, rename everything to `UW_`, and give each file a
     provenance header.
   - Add a game-patch skeleton: the entry from the MZ header, no PLINK probe.
   - Build under `~/.local/src/uw-dosbox-x`, linked from the ignored
     `tools/vendor/dosbox-x`. Pin tag `dosbox-x-v2026.08.31`, commit `4f19017c`.

   Acceptance:
   - `make dos-emulator` prints BUILD PASS;
   - the tree check passes before every run;
   - the tree check fails on a planted edit to a patched source file and on a stale binary.
3. Install, configure and play (plan step 3).
   - Script Origin's installer as X-Wing's `tools/dos/install.script` does: waits on
     emulated time and the text screen, keys, four disk swaps. Run it from fresh read-only
     copies of the images, installing every `INSTALL.DAT` group.
   - A separate configure step writes `data/uw.cfg` for the Sound Blaster and for the
     AdLib.

   Acceptance:
   - `make dos-install` prints INSTALL PASS only from the script's DONE line;
   - the installed tree equals `manifest/dos-installed.sha256`, and two independent
     installs are identical;
   - a missing disk 3 fails;
   - `make dos-configure` pins each variant in `manifest/dos-configured-*.sha256`;
   - a report lists which installed files equal LHA members byte for byte and which do
     not;
   - `make dos-play` opens a window on the persistent play copy with sound, and
     `FRESH=1` moves the old copy to `.replaced/`;
   - `make dos-shell` opens a DOS prompt there.
4. P0, the import (plan step 4; after decision 1).
   - Import as WC2 and X-Wing did: one commit per donor file set at its pinned commit,
     then one rename commit to `UW_`.
   - Empty the annotation tables to their headers, drop the donor's game modules, banner
     the copied docs, and start `docs/upstream.md`.
   - Copy the donor's translator rules into `AGENTS.md`, its `docs/phases.md`, and
     `docs/translator-design.md` with each decision marked kept or changed.
   - Add the tiered check runner with stored results and `make status` (plan rule 6).

   Acceptance:
   - the donor's synthetic tests pass and every plant fails;
   - regeneration is byte-identical;
   - empty host and Amiga builds boot and quit;
   - `make status` lists every check;
   - changing one declared input of a stored green check makes it stale, and a stamp
     audit of a check with an undeclared input fails;
   - `docs/port-plan.md`'s donor table matches the commits imported.
5. P1, the reference loop (plan step 5).
   - Milestones from the MZ entry to a level change (plan step 5's list), with input on
     visits of named poll sites.
   - Saves written by the reference, pinned and used as seeds.
   - Copy protection answered by script with a wrong-answer control, if there is any.

   Acceptance:
   - `make dos-reference` reaches every milestone by guest state;
   - RAM, VRAM and DAC captures reproduce in a second invocation;
   - the image proof holds over the root, the VROOMM overlays and the loaded drivers;
   - every service call has its return;
   - `make dos-run`, `make dos-shot` and `make dos-play FROM=` work.
6. Feasibility and decision 2 (plan step 6).
   - Run the frame-limiter probe at N and 2N cycles on the first level's heaviest scene.
   - Measure EMS and XMS call rates and the renderer's x86 instructions per frame.
   - Estimate the 68030, 68040 and 68060 from the donors' ratios, labelled DERIVED.

   Acceptance: the numbers in `docs/feasibility.md` with their commands; CPU, chipset,
   memory, sound and the speed bar put to the owner and recorded in `docs/design.md`.
