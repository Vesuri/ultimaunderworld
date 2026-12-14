# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S8 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md); the map, [map](map.md),
`make test-map`; the whole program generated, `make gen`, `make test`, `make test-sabotage`). S9 is done (gate 5): host lockstep m01–m09 (`make test-host`) and the Amiga replay of m01-title and m05-level1, the 3D view, from generated code on the 68030 (`make test-amiga-replay`); the first profile on six workloads ([feasibility](feasibility.md)) and the cost meter's baseline on UW's own weights ([speed plan](speed-plan.md#6-cost-model)). S11 is done: the display, the input, the music, the speech and the effects re-hosted live
(S11d not taken, owner 2026-12-01; [design](design.md)). S12 is done: the 0.1
alpha, labelled without gate 6 (owner, 2026-12-01; [release](release.md), [whdload](whdload.md)
for its release matrix). S13 runs at the owner's approval; S14 waits for the owner. `make status` shows which
checks are green for the current inputs.

- **0.1 pre-alpha and alpha** (owner decisions 2026-11-25 and 2026-12-01, [design](design.md)):
  both before S10. The Amiga image plays live under FS-UAE from generated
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
     loading it from the pinned copy; and m43-resave, m07's slot saved over, equal; and m44-tab, Tab and Shift+Tab through the
     view's hot spots (the far table call at UW.EXE+1B9C2 to +1CA9B); and m45-bash, P three
     times (the call to the attack handler +23464). Left on the host: m10-look (a routine that returns
     past two frames at UW.EXE+470C, MEASURED), m11-walk (eight reads of the INT 09h
     handler's key state at UW.EXE+1DC39 not in `irq-sync.csv`; a new row re-records every
     host reference), m12 and later. The introduction opens on black pages under the
     narration in the reference too (its first snapshot, during CS000.N01, has both pages
     zero; N02 opens 3,985 timer ticks after N01), and on the Amiga (measured before S11e,
     when that stretch was silent) the 68060 production image's first picture comes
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
     the owner's live play (2026-11-30, 68030 production image, `amiga/run.sh`) found three
     paths no reference run took, each a loud stop, and the reference now takes all three:
     m41-captions (speech off, `UW_SPEECH=0`; the original draws the introduction's captions
     with Sound Blaster music and no speech, MEASURED) brings +050E2 and +04F53, +04F68 and
     +04FA7 into `jmp [4CF8h]`'s targets at UW.EXE+04E3D; m42-arrows (the name typed with
     Shift held for its first letter, the arrows under the 3D view clicked) brings
     UW.EXE+2EEA9, the stop's 36DB:0339, into `lcall [bx+0Eh]`'s at +1B936, and the keyboard
     handler's `int 2` at UW.EXE+208A8 (AX=001Eh, Shift+A; DOS's IRET, every register
     unchanged, MEASURED; not run without Shift in m04). On the 68060 production image the
     Shift name and the three arrows play with no stop, and the speech-off introduction
     draws its captions with no stop for 4,665 fields (MEASURED, `amiga/pc_profile.sh`), its
     two jumps through `[4CF8h]` taking every block start of their tables (53 and 16,
     DERIVED in `annotations/code-vars.csv`; the reference set traces 30); the owner's live
     play on the 68030 image (2026-11-30, `amiga/run.sh`, `UW_SPEECH=0`) has the captions,
     the Shift name and the arrows with no stop. The owner's live play of the 0.1 pre-alpha
     (2026-12-02: the open mode, then the small door right-clicked) stopped with "UW_STOP
     return site reached with IP/CS 5b26 3ea1": the polygon clipper's empty-polygon exit
     (UW.EXE+0470C, `pop ax; pop ax; ret`) returns from its caller's caller, to +06426
     (0090:5B26, the renderer's `call bp`; MEASURED: the reference's edges +0470E ->
     +06426 in m10, m11 and m27). Fixed by `annotations/frame-pops.csv` (each pop drops its
     call's native frame); its three blocks equal the x86 oracle (`m68k_blocks.py --only`).
     The owner's door retried (2026-12-04, 68060 production image) plays with no stop.
     Walking on stopped with "return site reached with IP/CS 4acc 0b10" (caught under gdb,
     `rt_stop` with R_0B938's native return under it): the token interpreter's texture
     loader (+0EA2A) gives up by `add sp,4` and a jump to the next token, returning into
     the interpreter's call [bx+2738h] at +0B938 (DERIVED). `frame-pops.csv` names it and,
     from a stack-depth sweep of every routine entry (`tmp/s13/probe/frame_depth.py`, not
     tracked), the two clip tests' and the second clipper's `pop ax; ret` exits; the owner's
     walk retried is the check. Left from that sweep: the INT 0 recovery routines'
     `add sp,6` (06E7:03F8, 06E7:28EB, code-vars row 4D5h) drop an exception frame and
     are not looked at. A static sweep of the table-indexed indirect sites (not tracked)
     finds targets with no dispatch row: 116 of the token table's 148 entries (488D:2738,
     88 distinct handlers, 51 traced) and 79 in the clipping and text tables (3ACD:44A4,
     4988, 49C2, 4C22, cs 06E7:6960, es 2732), each a loud stop if reached; the sweep's
     tables need a table-address column in `tables.csv` before they can seed the
     translation (DERIVED, the image and the m01-m42 snapshots). The same sweep reads the
     root's data at 5C0Fh, not `tools/indirect_review.py`'s DGROUP 1976h (unchecked);
     the owner's live play (2026-12-05, Amiga image at `aa99c65`, `amiga/run.sh`) found two
     more, both fixed; P (bash) stopped the same way at 2A46:1244 (UW.EXE+23464), fixed too.
     The call at UW.EXE+1B9C2 dispatches the game's key-binding table (DS:[22E0h]: 59 records
     of id, key code, mode mask, argument and far handler; 17 handlers; read from the
     reference's RAM, MEASURED): every handler of it has a dispatch row now, so no key of the
     table stops on a missing entry (DERIVED from the generated rows). Their bodies are run
     only by the keys the reference set presses: a run of the others (Shift+W, F1, F7–F10,
     Ctrl+D, Alt+F4, Alt+F7, Alt+F8, Esc in a conversation) reached their handlers and 4,256
     new instruction starts, and host lockstep stopped on unsynced reads of the handler's
     state (UW.EXE+2EEB4, Shift+W) and of the INT 09h key state (+1DC39, below); those runs
     join the reference set after the sync rows. Alt+X (key code 278h, +5B3EE) quits to DOS,
     so a milestone needs the program's exit as its completion signal. Keys handled outside
     the table (the numpad's mouse buttons) are in no run yet. The owner's live play
     (2026-12-07, the image at `bcd92cc`) pressed every key, P included, with no stop.
  2. the release ([release](release.md), [whdload](whdload.md)): the owner's run of the alpha
     on the A1200. Started directly, the 0.1 dated 09.12.2026 plays on the owner's A1200 with a
     68040 (owner, 2026-12-09); left: the WHDLoad start there. A runtime stop under WHDLoad now returns to the slave's failure
     message (MEASURED 2026-12-09, [whdload](whdload.md)), as the ReadMe says. PreLoad off passes 12 of 12 runs into the introduction
     after `1ea670d`'s interrupt race fix (MEASURED 2026-12-09; it stopped once in three at
     the 0.1 image);
     the icon sets PreLoad and the ReadMe says to keep it, which can be dropped once the
     owner's A1200 run agrees.

  Acceptance: the alpha installed from the owner's floppies plays from the entry into the
  first level on the owner's A1200, started directly and with WHDLoad.

- **The compass a frame late** (postponed by the owner 2026-12-07: not noticed in play).
  The display can lag the picture: on the turning bench (68030 production image, three
  presents a run, each right after its conversion) the back bitmap differed from the
  image it was converted from in one present of three, about 610 pixels at x 112–163,
  y 131–156 where the compass is, the same colours a frame older, with either c2p kernel
  (MEASURED 2026-12-06, a diagnostic gdb fixture dumping both; the other presents equal
  pixel for pixel). Writes there that mark no block (`rt_vga_blocks`) would leave the
  compass stale until the next marked write (INFERRED): which path draws it, and why it
  marks no block.

- **Donor fixes after the pins** (X-Wing to `37b2b71`, Wing Commander 2 to `873977c`,
  Comanche to `3fdc048`, read 2026-12-02; every commit read is in
  [upstream](upstream.md#the-donors-after-their-pins-read-2026-12-02)). Each was read
  against UW's code; the I/O window flush, the owed block ends and the WHDLoad test's
  MMU setups are taken ([upstream](upstream.md)). Left:
  1. The launch's text-mode palette through the I/O windows: the first 148 windows (to
     the game's first mode 13h) show colours other than `rt_dac`'s, at most 144
     components, with and without X-Wing `022ec55`'s flush (MEASURED, the introduction
     on the 68060, `rt_dac` against `amiga_colours` at `Uw::endIO`); the flush presents
     mode 13h only. Whether the text mode's shown palette is the DAC's is to be read in
     `video.c` (INFERRED: the text mode's own palette path).

- **Speed** (S13, rounds at the owner's approval; [perf method](perf-method.md)). Each step
  is measured on the cycle-exact 68030 against its parent on the turning bench (`make
  perf-turn`: the owner's save turning, 3D frames in two 500-field windows, interleaved
  arms, kept only if the ranges are disjoint in its favour; one frame is about 0.4%), with
  its own oracle checks. The bench stands at about 195 and 184 3D frames (MEASURED
  2026-12-14, the windows from field 1600). The owner's scene's PC profile (`amiga/pc_profile.sh`, 6,152
  samples, MEASURED 2026-12-07, before `edge_walk` and the palette below): generated code
  39.7% over 143 routines, no routine above 4.2%; the shading pass 11.5%; the fillers about
  12%; the c2p 10.2%; the port reads about 7.7% (3DAh and the DSP status); the EMS copies
  about 6.2%. A DAC change the present carries (`plat_palette_next`): its colours patched
  into the back list's copper palette for the changed entries only (`palette_copper`, X-Wing
  `54e312b`), one handoff with the picture, no palette-only conversion (on the bench the
  game's colour cycling, 40 changes a 500-field window, each had converted and handed off
  the picture already shown, 2.5% of the time): 185 and 178 3D frames against 179 and 173
  at the same layout, 185 and 177 against 181 and 171 as built (MEASURED 2026-12-14, three
  runs each, all four ranges disjoint).
  1. The natives' per-record and per-line work: 16.5% of the bench's first window, about
     as much as their pixel loops (15.6%), at 5-6 cycle units an instruction against the
     loops' 2.5 (MEASURED 2026-12-14: `monitor profile` of window 1's first 100 fields,
     cycle-exact 68030 with the MMU off, one run). The shading pass's 14,177 records 7.1%
     (99 instructions and 498 units each), the table filler's 10,289 lines 7.1% (its edge
     steps 1.1%), the textured filler's 3,445 lines 2.3%. By kind: frame operands (the
     working set spilled to the stack frame) 4.0%, branches 2.9%, immediates 2.3% (`and.l
     #$ffff` and `eori.w #$7fff` 0.9% of it), the original's divides 2.3% (the table
     filler's two a line 1.0%, the shading pass's two a gradient record 0.7%, the textured
     filler's three a line 0.5%), `movem` 0.7% (the shading pass's five-register save
     0.26%), other memory operands 1.4%, register-only 3.0%. The working set held in
     registers, the masks and flips folded: at most about 4% if the frame operands,
     immediates and saves ran at the register-only cost (DERIVED, an upper bound; the
     registers are few). The divides stay (exact quotients); one reciprocal for a line's
     shared divisor saves under a frame (DERIVED). Taken in cost order, each its own bench
     step against its parent:
     a. The shading pass's per record (7.1%), done: the graded run's replaced CS:[0F25h]
        store dropped, the run kind and the first record derived in `sp_out` (F_CF, SI),
        the pushes through one pointer set once a call, the graded run falling through,
        SI's two end checks joined, the masks and the row offset's constants folded: 191-192
        and 178-181 3D frames against 186-188 and 175-176 at the same layout, 192-193 and
        180-181 as built (MEASURED 2026-12-14, three runs each, the ranges disjoint).
     b. The table filler's per line (7.1%, its edge steps 1.1%), done: the four edges held in
        d4 and a1-a3 across scanlines (SP and the bases in the frame; the pass saves two), the
        checks and the commit sharing SI, DI and CX, the end checks as 16-bit carries, the
        pointers from the bases + 8000h, the first scanline told by Y: 197 and 183-185 3D
        frames against 191-193 and 180-182 at the same layout, 195 and 184-185 as built
        (MEASURED 2026-12-14, three runs each, the ranges disjoint).
     c. The textured filler's per line (2.3%): as b.

  Measured and not taken (details in Git): the retrace wait skipped (UW.EXE+1EC9B's poll of
  3DAh, 2.0-2.2% of the bench's time after the palette change, MEASURED; the copper loads the
  palette at the frame's top, so on the Amiga it guards nothing, but the fades are paced by
  it, and the owner keeps it faithful, 2026-12-02, [design](design.md)), the guarded
  copy-free EMS (2026-12-06, the bench level, write-backs up), Kalms' c2p1x1_8_c5_030_2, `plat_mouse` without
  `Disable()`, the graded runs' fast form, +0CF99's projection native, the donors'
  translator tables and short REP strings (each under 0.15%). Not needed: the changed-block
  present (the present's form already), the view copy skipped (the game reads the planes
  back). Not pursued, each under a frame: the shading pass's five-register save alone (0.26%), the FM, the palette build alone, the speech
  conversion (cutscenes only), +1FCA5 (no loop).

- **A red check** (MEASURED, 2026-11-30): `blocks` (all eight shards: ordinary blocks with
  VGA-window segments stopping at the `rt_ega_*` stubs where the x86 side runs on, the
  UW.EXE+00AF8 and +00E6D cases, and +2101E's `rt_vdrv_return` protocol; the cell walks'
  VGA-window cases now pass, the harness flipping those segments out of the window).
  Again on 2026-12-06 (MEASURED, shards 0 and 7 alike without that day's change), with two
  more: shard 0's 903 `ems-recheck` cases (return sites at an EMS frame segment in DS, SS
  or ES without `recheck_diffs`'s `rt_ems_<s>_w` call), and shards 4 and 6 stopping at the
  switch-table section's `cs:` assertion on the caption jumps through `ds:[4CF8h]`
  (UW.EXE+04E3D and +05446, rowed in `7e90ed7`).
  `smoke` and `sab-smoke` wait without end: `amiga/diag_smoke.gdb` still waits for the
  S8 launch's loud stop (`UW_SMOKE_STOP`), and the game has run on since S9a (MEASURED,
  2026-12-01: no stop in 900 s); the fixture needs a positive completion signal instead.
  Comanche's smoke (`1e1ed36`, `tests/amiga_smoke386.py`) is the model: it passes when a
  shown frame equals the reference's logo frame in every pixel and colour, at the start
  addresses the game's page flips write, with plants for the line stride, a 5-bit DAC and
  an early exit. Here, a shown frame against m01-title's.
  `amiga/display_audit.sh` (not a registered check) fails all 40 captures before and after
  `plat_palette_next` alike (MEASURED 2026-12-14): its comparison of the presented frame
  with A0000h reads that window as chained memory, which UW's planar mode 13h is not; its
  other two checks pass in all 40, the shown bitplanes equal to the presented frame and the
  shown colours to the queued DAC.
- **The route past m36** (owner decision: the reference set stops at m36 for now). The
  player loses hit points at every stage from m25 (34 at m24, 4 at m35) and meets a ranged
  creature (object 218, item 77) in m37's corridor south of the third door: with 4 left,
  two hits kill it there and its shots follow through the door into m39 (MEASURED: about
  60 start timings of m37 on the sound machine, every one dead within 2,000 polls of the
  door). The old silent machine's route only survived because its shots missed. m37-door3,
  m38-load11 and m39-level2 (the change to level 2) are out of `reference/milestones.csv`
  until a route heals the player at a safe point or keeps it out of the creature's line,
  then they are rebuilt with scene rows. S10's chain needs them.

  The owner's save "Past the locked door" (slot II, written by the Amiga port's live play
  2026-12-07: past the locked doors near the entrance, a key, food and weapons taken, a
  goblin killed) is a seed (`owner-past-locked-door`, `manifest/owner-saves.sha256`), and
  m46-owner-load loads it in the original (MEASURED); later milestones can start from it.

  Acceptance: m37–m39 in the reference set, their scenes in `reference/scenes.csv` held
  with the player alive, `make test-map` green over the set with them.

- **S10.** P6, the whole game in lockstep: the milestone chain to the end of the game, each
  link under 30 minutes and seeded from pinned saves; DOS file writes for saves, EMS, the
  reference's INT 33h and BIOS keyboard; every indirect site no trace ran reviewed and
  guarded; resume fingerprints, with the Sound Blaster replay's state kept in the save as
  X-Wing's host resume does (`badc082`: without it, every resumed run failed its DSP checks
  there).

  Acceptance: gate 6: every milestone in lockstep, the plants fail.
