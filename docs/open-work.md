# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S8 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md); the map, [map](map.md),
`make test-map`; the whole program generated, `make gen`, `make test`, `make test-sabotage`). The current scope ends
at S12, the 0.1 alpha; S13 and S14 wait for the owner after it. `make status` shows which
checks are green for the current inputs.

- **0.1 pre-alpha** (owner decision 2026-11-25, [design](design.md)): it comes before
  S10 and the rest of S9 and S12. The Amiga image plays live under FS-UAE from generated
  code (MEASURED, 68060): the sync image (`make -C amiga SYNC=1`) and the production image
  run unattended from the entry through the title, the main menu and the whole character
  creation into the first level's 3D view (a key script of `uOPSCR.BYT:esc`,
  `fCHARGEN.BYT` and the m03/m04 mouse values; production doubles the y moves). The
  production image's keys go through IRQ 1 to the game's own INT 09h handler from the CIA
  tick: Esc through the introduction, the name typed, `s` walking, `1` tilting, `a` and
  `d` turning; the left button held at the view's left and right edges turns (m09's
  positions), and a short scripted click (`lmb*8`) selects a panel icon. In order:
  1. play-tested on the host and on one Amiga configuration (a fast CPU, PreLoad on), each
     loud stop fixed in the translator, annotations or runtime, with a lockstep milestone
     where a fix needs proof: save-game writes, EMS, INT 33h and the keyboard. On the host,
     lockstep passes to m09-turn: m07's save written equal to the reference's files, m08
     loading it from the pinned copy. Left on the host: m10-look (a routine that returns
     past two frames at UW.EXE+470C, MEASURED), m11-walk (eight reads of the INT 09h
     handler's key state at UW.EXE+1DC39 not in `irq-sync.csv`; a new row re-records every
     host reference), m12 and later. The introduction opens on black pages under the
     narration in the reference too (its first snapshot, during CS000.N01, has both pages
     zero; N02 opens 3,985 timer ticks after N01), and on the Amiga, with no digital speech
     yet (S11e), that stretch is silent: the 68060 production image's first picture comes
     1,200–1,350 fields after the click on Introduction, and its frame 4,050 fields after
     the click equals the reference's m16 VRAM pixel for pixel (MEASURED). Host lockstep
     passes to m16-cutscene (a host reference recorded 2026-11-27, not yet in
     `HOST_MILESTONES`). On the Amiga one Esc at the title at field 900 did not leave it
     (MEASURED, one run, 68060 production image; the reference's first Esc, at the 30,000th
     mouse poll, starts the introduction), and the sync image stops at its first key with
     "IRQ 1 for the program's INT 09h handler with no keyboard event". `sab-smoke`
     (`tests/test_amiga_smoke.py`) still passes only on the launch's loud stop of a file not
     found, which the playing image never makes: its good run waits in the title with no
     timeout (MEASURED, 18 minutes) and needs a new pass condition, such as the title drawn;
  2. the release ([release](release.md), [whdload](whdload.md); the tooling is imported):
     the slave's run mode and Fast/Chip measured with MemFree (both
     PROVISIONAL in `whdload/UwSlave.s`), the ReadMe's "What has been checked" true after
     item 1, then `make release` from a committed tree with its audit.

  Acceptance: an archive labelled pre-alpha that installs from the owner's floppies and
  plays from the entry into the first level on that one configuration; the release audit
  passes.

- **Speed** (the steps the owner approved): the PC sampler, interleaved
  planes, cell-wide VGA writes, the 3D view presented at its copy's return with the frame cap
  off, and presents of the changed groups only are done. Left: the EMS page copies, 3.2% of
  the samples in 520 fields of turning on the cycle-exact 68030 (771 copies of 16 KiB for 386
  INT 67h calls and 56 3D frames, about two per call: the write-back of the page a map
  replaces and the copy-in at its first touch; MEASURED). The ES and DS guards do not show in
  that profile, so X-Wing's one-entry segment caches would gain nothing measurable; fewer
  copies need X-Wing's store layout, where an access goes to the store page without its
  copy-in (a write-back only of pages written needs the unguarded DS and SS stores tracked),
  with `test_ems` and host lockstep through the m07 save and m08 load. In order (owner,
  2026-11-29): the VGA string writes first (`rt_ega_string`, 28%, nearly all the 3D view's
  copy at UW.EXE+014EC, one plane at a time, and its walk's `add si,3` flags, 12%); then
  one measurement of whether the game's INT 67h maps put consecutive store pages at
  consecutive frame pages; X-Wing's layout only if they do.

- **The route past m36** (owner decision: the reference set stops at m36 for now). The
  player loses hit points at every stage from m25 (34 at m24, 4 at m35) and meets a ranged
  creature (object 218, item 77) in m37's corridor south of the third door: with 4 left,
  two hits kill it there and its shots follow through the door into m39 (MEASURED: about
  60 start timings of m37 on the sound machine, every one dead within 2,000 polls of the
  door). The old silent machine's route only survived because its shots missed. m37-door3,
  m38-load11 and m39-level2 (the change to level 2) are out of `reference/milestones.csv`
  until a route heals the player at a safe point or keeps it out of the creature's line,
  then they are rebuilt with scene rows. S10's chain needs them.

  Acceptance: m37–m39 in the reference set, their scenes in `reference/scenes.csv` held
  with the player alive, `make test-map` green over the set with them.

- **S9.** P5, the vertical slice, after the pre-alpha: host lockstep from the entry to the
  3D view and past it passes (`make test-host`: m01–m09 against host references recorded once with the
  sync set of `tests/sync-set.csv`, the footprint proof on, its plants caught). Left: the
  Amiga replay to the 3D view drawn by generated code, lazy EMS pages measured, the first
  profile on six workloads (standing, walking, turning, combat, inventory, a cut scene)
  and the cost meter's baseline; the host tests deferred to S9 in [upstream](upstream.md)
  into `make test`, `test_undefined_flags` with UW's own rows; WC2's host plants that do
  not fit UW (`keyon`, `overlay`, `pit`, `stall` at R_0FA8F) adapted; the guards' and the
  cell walks' cost in the profile.

  Acceptance: gate 5.

- **S10.** P6, the whole game in lockstep: the milestone chain to the end of the game, each
  link under 30 minutes and seeded from pinned saves; DOS file writes for saves, EMS, the
  reference's INT 33h and BIOS keyboard; every indirect site no trace ran reviewed and
  guarded; resume fingerprints.

  Acceptance: gate 6: every milestone in lockstep, the plants fail.

- **S11.** P6b, the Amiga platform (from S9, beside S10): AGA through c2p with dirty rows
  from guest stores in the driver-call brackets and presentation at the game's last
  per-frame call; the mouse at the reference's mickey ratio, the pointer as a sprite where
  the cursor allows, the keyboard map; music through the FM re-hoster, effects prerendered
  from the driver's writes, digital sound through the DSP/DMA model to Paula, `fm_check`
  against Nuked OPL; `test_display_palette`, `test_audio` and `test_fm_effect_asm` for
  this game.

  Acceptance: playbook §11's display, input and audio contracts on the target.

- **S12.** The 0.1 alpha (track C): the native installer helper (FAT12 and lh5/lh0, equal
  to S1's two decoders and the pinned tree, refusing a bad CRC-16), the configuration
  written from the documented choice, the KickEmu slave with its memory measured, an
  Installer 43 script, the release audit forwards and byte-reversed, the release matrix
  (plan rule 12); WC2's or X-Wing's release set imported then.

  Acceptance: playbook §14's release list without the speed bar, labelled alpha.
