# Open work

In the order of the [port plan](port-plan.md#the-steps), which gives each step's track,
budget and reason; items carry its [step IDs](port-plan.md#step-ids) and close at the
donor's phase gates ([phases](phases.md)). Decisions D1 and D2 are made ([design](design.md));
S1–S8 are done (the reference milestones, `make dos-reference`; the frame cost,
[feasibility](feasibility.md); the import, [upstream](upstream.md); the map, [map](map.md),
`make test-map`; the whole program generated, `make gen`, `make test`, `make test-sabotage`). S12 is done: the 0.1
alpha, labelled without gate 6 (owner, 2026-12-01; [release](release.md), [whdload](whdload.md)
for its release matrix). S13 runs at the owner's approval; S14 waits for the owner. `make status` shows which
checks are green for the current inputs.

- **0.1 pre-alpha and alpha** (owner decisions 2026-11-25 and 2026-12-01, [design](design.md)):
  both before S10 and the rest of S9. The Amiga image plays live under FS-UAE from generated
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
     on the A1200; under WHDLoad a runtime stop does not return (MEASURED: the stop of a
     refused `SAVE0`, the program never back in the slave, every task waiting in the core
     dump; the ReadMe says Help quits there): to be found from a debugger on the relocated
     program or from the dump's tasks. PreLoad off passes 12 of 12 runs after `1ea670d`'s
     interrupt race fix (MEASURED 2026-12-09; it stopped once in three at the 0.1 image);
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

- **Speed** (resumed by the owner 2026-12-03, toward the alpha; the steps the owner
  approved): the PC sampler, interleaved planes, cell-wide VGA writes, the 3D view presented
  at its copy's return with the frame cap off, presents of the changed groups only, the
  inline single-plane VGA byte stores, the cell walks' call copies with no flags stored and
  the 3D view's row copy as one strided run per call (`smc.vga_run`: UW.EXE+014EC's
  `movsb; add si,3` pairs matched by one long each, the store conditions tested once) are
  done (cycle-exact 68030, two 500-field windows of turning right: 143 and 159 3D frames
  copied against 81 and 89 without the run, run side by side; three runs with it within
  1 frame, MEASURED). The 68040 profile (FS-UAE 68040, not cycle-exact; `amiga/pc_profile.sh`,
  wall-time samples, windows of 500 fields turning right and 310 walking, 45 and 47 frames
  shown; MEASURED 2026-12-01): generated guest code 65% and 69% (turning: UW.EXE+00ADA 14%,
  +01877 12%, +00E45 11%, +014EC 7.5%, +017FF 5.3%; the state block 5.3% of all samples),
  the c2p 13%, port reads 5% (3DAh through `plat_vga_status`; whether it is a retrace wait,
  idle time, is not yet known), the EMS page copies 3% (`copy`, `rt_ems_segments`),
  `rt_vga_rows` 2.7%, live FM 3%, the palette rebuilt at presents 1.5% (`buildPalette`,
  `setPalette24Bit`), `rt_ega_string_c` 1.5%; the items below follow these shares.
  X-Wing's EMS store layout does not fit (owner's condition, 2026-11-29): the game maps 7
  pages per 3D frame with INT 67h AX=4402h and 4403h, frame pages 0 and 1 never remapped,
  page 2 among logical pages 4, 7 and 6 and page 3 among 13h, 10h and 0Dh, so the two
  remapped frame pages never hold consecutive store pages (MEASURED, 532 calls in the window).
  A map writes a frame page back only if it was written since its copy-in (the segment
  loads' write bits, [translator design](translator-design.md) EMS model): m09's write-backs
  36.7 MB to 4.8 MB, the copies 73.7 MB to 42.8 MB (MEASURED, `tools/ems_frame_profile.py`;
  1.7 MB of the 4.8 MB written), and on the turning bench against `0207be2` (68030, three
  interleaved runs) 223–225 and 224–225 frames against 217–219 and 218–219, about +2.5%
  (MEASURED 2026-12-05, ranges disjoint; DERIVED beforehand: about 4%).
  The c2p reads the shown page from the VGA planes themselves, whose rows are already
  320-byte chunky runs (`rt_vga_rows` hands over `planes + 4 × start` with the changed
  groups, the copy into `frame` kept for chained memory and a page past the planes' 64 KiB
  end; the pointer's mask written into that image and put back before the guest runs, as
  WC2 `8331aad`): on the turning bench against `2da9931` (68030, three interleaved runs)
  227–229 and 228–231 frames against 222–223 and 224–227, about +2.2% (MEASURED
  2026-12-05, ranges disjoint; INFERRED beforehand from `rt_vga_rows`' 1.8%: about 2%).
  INT 33h and 67h take a short path while their vectors are the runtime's (WC2 `615b6f3`:
  no owner lookup, AX–DX reloaded, the EMS segment pass only for a segment above D000h):
  the turn makes about 2,450 INT 33h and 905 INT 67h a 500-field window (MEASURED, 11 mouse
  calls a frame, not a wait loop); on the turning bench against `ce7ba6f` 230–232 and
  231–232 frames against 228 and 229–230, about +1.2% (MEASURED 2026-12-05, ranges
  disjoint; DERIVED beforehand 1.5–2%).
  The donors' translator tables and short REP strings are not taken: priced on m09's
  meter (`tools/cost_meter.py`, 114.5M model cycles, the generated code and walk 36.3M of
  them, 2026-12-06): R6's BP regions 49 components with a gain, 150,208 executed bytes
  (about 0.05%, DERIVED from WC2's −0.65% for 6.05M bytes); R27's cold ranges 27 sites of
  7,719 worth 168,283 cycles (0.15%, the tool's estimate; `outline_sites.py` needs the
  meter's own image and stops at R32-fused sites, which WC2 `f0bcd9c` skips); PUSHF 18
  executions (430 cycles; the proved pairs buy nothing here); R30 refused by
  `putseg_repeat` under the EMS write bits (WC2 −0.06% to −0.09% there); REP MOVS and STOS
  through the element body at CX ≤ 3 (WC2 `20179c2`) +14,537 cycles, +0.013% (MEASURED:
  UW's REP counts are long). Each is under the turning bench's one frame (0.43%).
  The census (`tools/cost_meter.py m09-turn`, the lockstep check metered, then
  `tools/overhead_census.py`; DERIVED: the model's weights are still WC2's, S9f): m09's
  500 polls of the 3D view, 6.78M guest instructions, 122.1M model cycles; of the
  generated and walk cycles the guest's own work 77.5%, address arithmetic 8.4%, flags
  6.6% (most in +00BE9..+00BEE and +01132..+01136), the sync image's polls 6.3%
  (production has none), return checks 0.3%, video checks 0.2%. ES is checked at its
  loads as DS and SS are, with no guard per access ([translator design](translator-design.md),
  the EMS model): m09 −5.27% model cycles (MEASURED, the meter, same guest instructions;
  the guard had been 6.9% of the generated cycles), the EMS model's copies 74.5 MB to
  75.1 MB (MEASURED, `tools/ems_frame_profile.py`), and on the Amiga (68030, the m09 turn, two interleaved
  pairs plus two runs of the change alone, 500 fields a window) 145–146 and 162–163 frames
  in the two windows against 142–143 and 159 before, about +2.5% (MEASURED, ranges
  disjoint).
  The renderer's four span loops were natives first (owner, 2026-12-02; the rows
  `tex_span` +00BDF, `table_span` +0112C, `shade_run` +01867, `shade_dither` +0195E, each
  equal to the original x86, now inside the whole fillers below): on the cycle-exact 68030, two
  interleaved pairs, 147–148 and 162–163 frames against 144–145 and 161, about +2%
  (MEASURED, ranges disjoint). The meter's A/B is not usable here: the host references
  were re-recorded without the four loop heads, and the runtime's functions outside the
  natives rose by about a third per present (`rt_vga_rows` 5.75K to 7.49K model cycles), so
  its attribution in the new image is in doubt (to be checked before the meter accepts a
  native again). The 68030 profile with them (`amiga/pc_profile.sh`, 500 fields turning
  right, MEASURED): generated code 46%, runtime and platform 44%, the c2p 10%; the natives
  10.0% together; the rest of their routines is per-span setup (+01877 6.0%, +00ADA 4.4%,
  +00E45 4.2%, divisions and operand writes, the spans short); the row copy's cell walk
  +014EC 9.3% with `rt_vga_rows` 1.8% (its copy since gone, above); the retrace wait's port reads about 9%
  (`rt_port_in`, `port_in`, `rt_vga_in`, `plat_vga_status`; kept faithful, owner
  2026-12-02); the EMS copies 5.9% (`copy`, item 1); `derive` 3.4%. The 3D view's copy to
  the shown page is a native too (`view_copy`, the row loop +01496..+014D8 of UW.EXE+0145D;
  the row declares its map-mask port, [native compute](native-compute.md#port-writes);
  `make t-view-copy`: equal to the original x86 with the oracle's VGA model on 6 recorded
  entries and 40 synthetic runs and declines, 31 plants caught): each row one copy into
  the planes instead of four walk calls; on the cycle-exact 68030, two interleaved pairs,
  185 and 203–204 frames against 148 and 162, about +25% (MEASURED, ranges disjoint). The 68030
  profile with it (500 fields turning right, MEASURED): generated code 50%, runtime and
  platform 38%, the c2p 10.5%; the EMS page copies (`copy`) 9.5%, the largest runtime item;
  the span natives 11.4%, the view copy's 1.1%; the fillers' per-span setup (+01877 6.7%,
  +00ADA 5.9%, +00E45 4.0%); `rt_vga_rows` 1.8%; the retrace wait's port reads about 3.5%;
  the palette build 0.3% (`setPalette24Bit`).
  The three fillers are whole-loop natives (owner, 2026-12-02 and 2026-12-03;
  `annotations/hle.csv` `tex_fill` +00B7E, `table_fill` +010DA, `shade_pass` +01877,
  [native compute](native-compute.md)): production runs each loop in one call; in the sync
  image each native returns at its loop head every iteration, where the generated code
  polls (`sync` `head`), so the sync set keeps the three heads (with them dropped, the
  m09-turn host reference faced 35.3 degrees, not 60.8, MEASURED 2026-12-02). Each is
  native code ([native compute](native-compute.md)): the working set in registers and a
  frame, guest state written back once at its exit. `make t-tex-fill t-table-fill
  t-shade-pass` and their plants: 62, 59 and 67 cases equal to the original x86 in both
  forms, 47, 51 and 64 plants caught; host lockstep m01–m09 passes against the references
  recorded with that sync set. Rewritten as native code, against the INT 33h/67h short
  path (two interleaved pairs, MEASURED 2026-12-06): 240–241 and 239–242 frames against
  230–231 and 230–232, about +4% (ranges disjoint). The 68030 profile at `ccabd68` (500 fields turning,
  6,127 samples, MEASURED 2026-12-06): generated code 45.1%, runtime and platform 44.3%,
  the c2p 10.2%; the EMS copies (`copy`) 5.1%; the fillers 17.7% (`shade_pass` 8.0%,
  `tex_fill` 5.3%, `table_fill` 4.4%, their span loops); INT 33h's path 4.6% (`rt_int33`
  1.4%, `plat_mouse` 1.1%, `rt_int_short_c` 1.1%, `push_frame` 1.0%); the palette 1.1%
  (`setPalette24Bit`, `finishDisplayUpdate`). `plat_mouse`'s samples fall on the
  instruction after its `Enable()` (53 of 67): read without `Disable()` (motion totals,
  the latch cleared by one AND) it gave 237 and 239, 238 and 238 frames against 241 and
  239, 239 and 240 (two interleaved pairs, MEASURED): no gain, so not taken; those
  samples are the interrupts held over the window, taken at its end (INFERRED). On the turning bench against the
  span natives (two interleaved pairs, MEASURED 2026-12-04): 216 and 215 frames against
  203 and 202 without I/O, 218 and 218 against 202 and 202 with the track start, about
  +7% (ranges disjoint). The profile below predates them.
  The 68030 profile of HEAD `087b3c5` (2026-12-02, `amiga/pc_profile.sh` with
  `tmp/pcprof/turn-keys.txt`: into the first level, the left button held at the view's
  right edge, one 500-field window; 6,145 wall-time samples, 148 presents, MEASURED):
  generated code 45.0% (the three fillers' setup +01877 6.1%, +00ADA 5.2%, +00E45 4.0%;
  the rest spread, no other routine above 2.3%; the state block 3.5%, return checks
  1.2%), the present 11.8% (`c2p1x1_8_c5_bm` 9.1%, `rt_vga_rows` 1.7%), the span and view
  natives 11.3%, the EMS model 9.1% (`copy` 8.3%), interrupt and INT delivery 3.7%, port
  reads 3.0% (the retrace wait, kept faithful), FM 1.1%. Another 11.0% fell outside the
  executable and ROM, plus 1.6% in Kickstart: the game's DOS reads. When a music track
  starts (`SOUND/AW04.XMI` opened in this window), the driver reads the timbre bank
  `UW.AD` 6 bytes at a time, as the original does (1,550 such reads to m09 in the
  reference). The window held 639 reads, 15 seeks, 2 opens and 2 closes, each its own
  I/O window (658, 20 fields inside them), and each paid FS-UAE's indirect-trap wait
  (`$EB2260`..`$EB2294`: a status poll, then `FindTask` and `SetTaskPri`; MEASURED by a
  fixture copy counting `amiga_io_begin`'s callers). That share follows the host's load
  and where the window falls in the music: 0, 67, 169 and 663 samples in four profiles.
  The buffered DOS reads (X-Wing `00183a9`, the 16 KiB read-ahead): the introduction with
  speech to the same mark makes 1,298 I/O windows against 5,522 before (MEASURED, the
  68060 image, `Uw::endIO` counted), and no window mutes the sound. On the turning bench
  against its parent (two interleaved pairs, MEASURED 2026-12-03): the window with
  AW03.XMI's start 203 and 203 frames against 200 and 198, its I/O windows 10 against 310
  and 658, about +2% (ranges disjoint); the window without I/O 200 and 201 against 202 and
  202, at the bench's one-frame noise. The music plays in field time from the start, so
  the bench's windows start at an absolute field: placed after the level's entry, they
  met the music at different passages in arms that load at different speeds, and the
  FM driver's register writes (each followed by its status reads, SBFM.ADV+01966) moved
  a window 6% (MEASURED: the parent 195–200 frames against 181–185 there, every frame
  with a key-on in both).

  The owner's scene (2026-12-07, m46-owner-load's save, `UW_SAVES`, `fWEAPONS.DAT` then `d`
  held; `amiga/perf_turn.gdb`'s R_0145D count, two 500-field windows): 169 and 170 3D frames
  on the cycle-exact `a1200-030`, about 17 a second, against 74 and 71 on `a1200-060`
  (MEASURED). The owner's "about 4 a second" came from `a1200-060`, whose non-cycle-exact
  core charges a flat cost per instruction (AmigaXDev headless-fsuae.md: no speed figures
  from it); real hardware is unmeasured. Its PC profile (`amiga/pc_profile.sh owner-turn`,
  6,152 samples, MEASURED): generated code 39.7% over 143 routines (the top 20 two-thirds
  of it; UW.EXE+06A59 4.2%, +1FCA5 1.9%, +0CF99 1.8%), the shading pass 11.5% (`sp_rec`
  6.3%, most of it the per-record setup: the five-register save, the record's words, the
  range checks; the plain run's loop about 0.5%; `sp_grad` 5.1%), the fillers about 12%
  (`tf_go1` 4.9%, a third of it on its span loop's texel read and byte store; `tl_go1`
  3.7%), the c2p 10.2%, the port reads about 7.7% (3DAh, the DSP status), the EMS copies
  about 6.2%. Routines are grouped at direct generated call targets, the overlay entries
  behind called stub cells, the indirect call targets and the entry seeds
  (`routine_entries`, `test_profile_entries`); regrouped, one row of the top 30 moves
  (UW.EXE+21812 to +2182A, 0.54%), the rest stand (MEASURED).

  The plan, biggest win first. Each step is measured on the cycle-exact 68030 against its
  parent (the turning bench, `make perf-turn`, [perf method](perf-method.md): the owner's
  save turning, 3D frames in two 500-field windows, interleaved pairs, ranges disjoint; the
  figures dated before 2026-12-09 are the earlier bench's, from character creation into the
  first level, and compare only with each other) with its own oracle
  checks, and kept only if it wins:
  3. Small items, priced on the `ccabd68` profile (MEASURED unless marked), each under the
     bench's resolution so far (a frame is 0.4%; `plat_mouse`'s 0.9% gave none): the
     palette 0.5% (`setPalette24Bit`; `finishDisplayUpdate`'s 0.6% is its row scan and one
     c2p call per changed row, X-Wing `54e312b`'s chunky modulo joining runs of rows with
     the same columns), FM 0.7% (`fm_field`), the speech conversion only while speech plays
     (cutscenes): at X-Wing's 0.73 us a byte, 0.8–1.6% of that time at 11–22 kHz, 60% of
     it saved by long-at-a-time conversion (DERIVED; no reference holds a sound trace).
  4. The natives tightened (owner, 2026-12-07, first), `test_shade_pass`, `test_tex_fill`,
     `test_table_fill` and their plants the oracle. Kept (MEASURED, `make perf-turn` on the
     68030, interleaved pairs): the fillers (2026-12-08: 241 and 243 3D frames against 238
     and 239, both ranges disjoint), a scanline's row looked up once, the span's ends in
     registers, `tex_fill`'s texel loop in 10 instructions; the shading pass's per-record
     setup (2026-12-09, six pairs: window 1 241-244 against 240-242, overlapping, medians
     242 and 243 against 241; window 2 245-246 against 241-244, disjoint), its temporaries
     in registers instead of the stack (the run-end check, DI, the step, the counts, SI),
     the view buffer's EMS test once a call. Not kept: the graded runs' fast form (234 and
     235 against 238 and 239: the runs are short, its per-run checks cost more than the
     loop saved). Left, unpriced: the five-register save once a record (the registers a
     declined record puts back), the fillers' per-line edge steps through the frame and
     their three divides (the original's).
  5. Copy-free EMS (donor item 1 below; owner order 2026-12-07, second). The copies are
     5.5% (`copy`) and `rt_ems_segments` 0.7% of the owner's scene on the 68030 (MEASURED
     2026-12-09, the PC profile), about 0.8% in the turning bench's windows. Few of them
     repeat bytes (host m09-turn resumed, MEASURED 2026-12-09, a scratch hook on `copy`
     comparing its pages): 47 of 2,316 copies in leave the frame page as it was, 202 of 295
     write-backs the store, so skipping those saves at most a tenth of the copies (about
     0.5% of the scene, DERIVED). `copy` is already eight long moves a loop; a page's
     16 KiB exceed the data cache, so it is bound by the memory (INFERRED, not measured).
     What remains is the copy model itself, and the guarded model priced against it lost
     (below): not pursued until a model that guards less is found.
  6. The changed-block present (donor item 2 below; approved 2026-12-07, third) is already
     the present's form: the c2p converts only the 32-pixel groups written since the last
     present (`rt_vga_rows`) and the pointer's box. In host m09-turn (MEASURED 2026-12-08,
     507 presents) the first 19 convert the whole page (the opening flips), and every later
     one the 3D view's groups (x 32-224, y 19-131, 21,504 pixels), with the strip below it
     (x 96-192, y 131-157) in 95: no present converts more. What is left is the groups'
     rounding at the view's sides, under 1% of the frame (DERIVED), so nothing is built.
  7. Natives of the three hottest translated routines (owner, 2026-12-07, authorized):
     UW.EXE+06A59 4.2%, +1FCA5 1.9%, +0CF99 1.8% on the owner's scene, grouped at every
     routine entry (MEASURED). +06A59, the shaded polygon's edge walk, kept (2026-12-09,
     MEASURED, `make perf-turn`, three pairs: 180, 180 and 180 3D frames against 175 to 177
     in window 1, 176 to 177 against 170 to 172 in window 2, both disjoint): the row
     `edge_walk` to the shading pass's CALL, `test_edge_walk` and its plants the oracle; its
     five loop heads left the sync set, and the synced host references were re-recorded
     once (owner, 2026-12-09). Not kept: +0CF99's vertex projection loop (+0CFC8..+0CFFC,
     where most of its samples fall; the head kept in the sync set) as a native equal to
     the original on 71 cases with 43 plants caught, 2026-12-09, MEASURED, five pairs: 181
     to 183 3D frames against 180 to 182 in window 1, 173 to 174 against 173 to 174 in
     window 2, both overlapping. Skipped (owner, 2026-12-09): +1FCA5, whose 116 samples
     are spread over about 70 of its labels across 1.8 KiB with no loop among them. The
     step is closed.

  From the donors' newer work ([upstream](upstream.md#the-donors-after-their-pins-read-2026-12-01)),
  each priced on UW's own profile before it is taken:
  1. the EMS page copies (75 MB to m09, two 16 KiB copies per INT 67h map, 2,530 maps;
     `copy` and `rt_ems_segments` 1.7% of the 68040 turning profile): WC2's copy-free
     EMS (E1–E6 from X-Wing `5f720a2`, D17 there) guards DS accesses in listed code, and
     UW reads the frame through DS in the scaler's texel loop (UW.EXE+01134's `xlat`,
     1,237,094 of m09's 3,678,266 generated frame accesses, MEASURED), where a guard per
     read likely costs more than the copies (INFERRED, not priced); the write-backs are
     now only of pages written (above), the copies in remain. Authorized as copy-free EMS
     (owner, 2026-12-02, [design](design.md)), but WC2's model as it stands assumes every ES
     access guarded, and UW removed that guard (`d2f15f2`: +2% frames, MEASURED then); all
     864k DS-relative and 148k ES-relative executions of the m09-turn window guarded at
     about 19 model cycles each cost more than the copies (DERIVED). Seven load sites copy
     84% of the pages in (m09-turn from boot, 43.7 MB in, 4.8 MB written back, MEASURED
     2026-12-06, a copy of `tools/ems_frame_profile.py` counting by site): +0E8D9 (DS)
     9.96 MB for 2 byte reads a visit, +1B34C (LES) 7.98 MB, +3A47E (DS, one `rep movsb`)
     6.55 MB, +0E82E (DS) 5.64 MB, +2D534 (LES) 3.44 MB, +0E863 2.13 MB, +108E3 1.13 MB,
     about 30k accesses between them plus the nibble expander's 120k (+06ED3, its
     `ems-deferred.csv` row). Guarding only those routines' DS and ES accesses (E1 with an
     ES list, E3, E4; E2 if a handler maps; the natives handed the store base by
     `rt_ems_seg_read`) priced at +3–4.5% frames (DERIVED). Built (owner, 2026-12-06: nine
     listed ranges, a guard table per frame page, lazy loads and counted range exits; the
     m68k differential, host lockstep m01–m09 and their plants passed) and not taken: on
     the 68030 turning bench 238 and 236, 238 and 239 frames against 239 and 242, 240 and
     240 (two interleaved pairs, MEASURED). The listed sites stopped copying (37.5 MB), but
     to m09-turn from boot all copies fell only from 42.8 to 28.8 MB: the renderer's DS load
     +01394 then copied 9.3 MB and `rt_ems_seg_read` 4.1 MB, and write-backs rose from 4.8
     to 13.1 MB, 12.0 MB of pages unchanged (the exits' write bits, INFERRED); in the
     bench's windows `copy` is about 0.8% of the model cycles. The change is kept as a patch
     (`tmp/s20/keep/ems-guarded.patch`, ignored). It also found INT 21h AH=3Fh copying in
     only the first byte's page of each 4 KiB chunk (`dos.c` read_file), harmless while a
     frame DS load copies all four pages in (INFERRED). Priced (m09, `tools/ems_frame_profile.py`, MEASURED 2026-12-02): 76 MB copied
     (38 MB in at segment loads, 38 MB written back at maps) for 2.45M generated frame
     accesses of 2.46 MB and 1.24M by `rt_hle_table_span`; the copies in by the loading
     site: +0E8D9 10.0 MB, +1B34C 8.0 MB, +3A47E 6.6 MB (the game's EMS-to-conventional
     copy, `rep movsb` from DS E000h after INT 67h 4400h), +0E82E 5.7 MB, +2D534 3.4 MB,
     the rest 3.7 MB. A native of +3A47E's copy reading the store page would remove at
     most about a sixth of them (DERIVED: 1.6-3% of the 68030 time); the whole 9.5% needs
     the copy-free model;
  2. the changed-block present and c2p (WC2 D19): UW's present already has it (item 6 above).
  3. The 3D view reaches the c2p through one chunky copy: the game's own view buffer
     (segment 48D9h, row y at SS:[95Eh + 2y], stride 174; both fillers store there through
     ES, the shading pass rewrites it through DS = SS:[95Ah], MEASURED 2026-12-02) to VGA
     memory by the `view_copy` native, which keeps the planes as the original leaves them
     (the game reads them back, as its pointer's save does), so skipping it is not taken.
     The c2p then reads the planes (above). The conversion runs in the field task or on
     the main thread when the driver call returns, the guest's main thread not running
     either way; the guest's timer handler can preempt the field task: to be checked that
     it never touches video memory, the pointer's mask being in the planes during a
     conversion. The kernel stays `c2p1x1_8_c5_bm`: Kalms' c2p1x1_8_c5_030_2 unmodified
     through AmigaXDev's rectangle adapter (pinned, its output equal to the image pixel for
     pixel at the bench's presents, MEASURED) gave 241 and 237, 239 and 240 frames against
     241 and 239, 239 and 240 (the 68030 turning bench, two interleaved pairs, MEASURED
     2026-12-06): no gain, so not taken (the adapter converts a row a call, the kernel's
     initializer each rectangle; X-Wing's 12.37 against 14.08 ms was a whole film frame
     with its copy). Comanche's planar c2p (`3fdc048`) does not apply: UW's planes are
     already chunky.
  4. The 3DAh reads are the palette setter's retrace wait: UW.EXE+1EC9B polls bit 3 at
     +1ECA3 until the vertical retrace, then writes DAC entries (3C8h/3C9h; m09's
     reference: 2,975,401 reads there, 359 of them in the retrace, MEASURED), pacing
     rather than work; on the Amiga the status follows the beam (`plat_vga_status`). The
     palette rebuilt at presents follows those DAC writes: whether they change entries
     each frame (cycling) or rewrite unchanged ones, and X-Wing's copper palette rebuilt
     for changed entries only (`palette_copper.c`, committed there in `54e312b`).
  5. Speech blocks converted a long at a time into a Chip cache (X-Wing `29a94dc`): UW's
     `amiga_audio_sb_block` (`Audio.cpp`) converts each block a byte at a time into one of
     two Chip buffers. There, a 24,519-byte block went from 17.8 ms to 6.7 ms on the
     68030 model (MEASURED there; a hit not measured, since no window starts a block
     twice). To price first: the conversion's share of the introduction's narration.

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
- **`tests/test_ems.py` unregistered** (WC2's EMS model against DOSBox-X): its frame dumps,
  write-backs, aliases and the sliding window agree and its seven plants are caught, but the
  free-page counts differ (A4h against BCh: S9a raised `RT_EMS_PAGES` for UW's reference
  machine, the oracle still runs WC2's `memsize=4`; MEASURED 2026-12-04). The oracle's
  memory as UW's reference, then a `checks.csv` row and the Makefile's unit list.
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
  guarded; resume fingerprints, with the Sound Blaster replay's state kept in the save as
  X-Wing's host resume does (`badc082`: without it, every resumed run failed its DSP checks
  there).

  Acceptance: gate 6: every milestone in lockstep, the plants fail.

- **S11.** P6b, the Amiga platform (from S9, beside S10). Done: S11a's display (AGA through
  c2p, the changed groups presented, `test_display_palette` green), S11b's mouse and
  keyboard, S11e's digital sound through the DSP/DMA model to Paula (`sb_play.c`; `make
  test-amiga-speech`: 23 blocks of the introduction's narration timed and played on the
  68030 preset, MEASURED), S11c's FM re-hoster against Nuked OPL on UW's music (`make
  test-fm` on the OPL references of m02, m05, m16 and m20: level 96.5-98.3%, pitch
  99.9-100%, MEASURED), S11f's `make amiga-play`, and speech in the release (owner, 2026-12-01). Left:
  1. S11d: the game's effects are FM, AIL notes with `SOUNDS.DAT`'s timbres through
     SBFM.ADV, played by the live re-hoster (owner, 2026-12-01: kept for now, no
     prerendering; [design](design.md)). Every key-on to m09 is written while
     `rt_irq0_running` (5,689 writes, 263 outside it, none a key-on; MEASURED), so the
     effects are not told apart from the music by the interrupt; pricing them alone
     needs the effect start in UW.EXE, if the owner reopens prerendering.

  Acceptance: playbook §11's display, input and audio contracts on the target.
