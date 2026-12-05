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
     loading it from the pinned copy. Left on the host: m10-look (a routine that returns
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
  2. the release ([release](release.md), [whdload](whdload.md)): the owner's run of the alpha
     on the A1200; under WHDLoad a runtime stop does not return (MEASURED: the stop of a
     refused `SAVE0`, the program never back in the slave, every task waiting in the core
     dump; the ReadMe says Help quits there): to be found from a debugger on the relocated
     program or from the dump's tasks; PreLoad off stopped once in three runs with an
     Illegal Instruction at $0 at interrupt level 3 (SR `$2308`, the moved VBR) (MEASURED;
     the icon sets PreLoad, the ReadMe says to keep it).

  Acceptance: the alpha installed from the owner's floppies plays from the entry into the
  first level on the owner's A1200, started directly and with WHDLoad.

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
  +014EC 9.3% with `rt_vga_rows` 1.8% (item 4); the retrace wait's port reads about 9%
  (`rt_port_in`, `port_in`, `rt_vga_in`, `plat_vga_status`; kept faithful, owner
  2026-12-02); the EMS copies 5.9% (`copy`, item 2); `derive` 3.4%. The 3D view's copy to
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
  m09-turn host reference faced 35.3 degrees, not 60.8, MEASURED 2026-12-02). `make
  t-tex-fill t-table-fill t-shade-pass` and their plants: 59, 53 and 63 cases equal to the
  original x86 in both forms, 37, 37 and 50 plants caught; host lockstep m01–m09 passes
  against the references recorded with that sync set. On the turning bench against the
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

  The plan, biggest win first. Each step is measured on the cycle-exact 68030 against its
  parent (the turning bench, `make perf-turn`, [perf method](perf-method.md): 3D frames in
  two 500-field turning windows, interleaved pairs, ranges disjoint) with its own oracle
  checks, and kept only if it wins:
  3. The present without `rt_vga_rows`' copy, the c2p reading the planes (item 4 below):
     10.8% now; about 2% from X-Wing's bench ratios (INFERRED until UW's bench).
  4. INT 33h and the interrupt path, 3.7%: the turn makes 3,998 INT 33h AX=0003 calls and
     1,553 INT 67h AX=44xx (the m09 reference). A direct service when the vector is still
     the runtime's own, with no guest IRET frame built. About 1.5–2% (DERIVED).
  5. The translator tables and the short REP strings (items 1 and 6 below) over the
     generated code outside the fillers: WC2 measured −0.4% to −1.2% each there.
  6. The fillers' natives rewritten as native code ("Natives that are transliterations"
     below; their span loops 11.3% before they were whole), each against its oracle test,
     after a new 68030 profile.
  7. Small items: the palette for changed entries only (item 5), the speech conversion
     (item 7), FM (1.1%).

  From the donors' newer work ([upstream](upstream.md#the-donors-after-their-pins-read-2026-12-01)),
  each priced on UW's own profile before it is taken:
  1. the per-game translator tables UW has empty (R6 BP regions, R27 cold ranges, R30
     segment loads, proved PUSHF/POPF pairs; WC2 −0.6% to −1.2% each there, MEASURED
     there), with WC2's branch sizing from the sync image that R6's copies need;
  2. the EMS page copies (75 MB to m09, two 16 KiB copies per INT 67h map, 2,530 maps;
     `copy` and `rt_ems_segments` 1.7% of the 68040 turning profile): WC2's copy-free
     EMS (E1–E6 from X-Wing `5f720a2`, D17 there) guards DS accesses in listed code, and
     UW reads the frame through DS in the scaler's texel loop (UW.EXE+01134's `xlat`,
     1,237,094 of m09's 3,678,266 generated frame accesses, MEASURED), where a guard per
     read likely costs more than the copies (INFERRED, not priced); the write-backs are
     now only of pages written (above), the copies in remain. An owner decision, as D17 was
     there. Priced (m09, `tools/ems_frame_profile.py`, MEASURED 2026-12-02): 76 MB copied
     (38 MB in at segment loads, 38 MB written back at maps) for 2.45M generated frame
     accesses of 2.46 MB and 1.24M by `rt_hle_table_span`; the copies in by the loading
     site: +0E8D9 10.0 MB, +1B34C 8.0 MB, +3A47E 6.6 MB (the game's EMS-to-conventional
     copy, `rep movsb` from DS E000h after INT 67h 4400h), +0E82E 5.7 MB, +2D534 3.4 MB,
     the rest 3.7 MB. A native of +3A47E's copy reading the store page would remove at
     most about a sixth of them (DERIVED: 1.6-3% of the 68030 time); the whole 9.5% needs
     the copy-free model;
  3. the changed-block present and c2p (WC2 D19): an owner decision; little for the 3D view,
     more for panels, menus and still frames.
  4. The 3D view reaches the c2p through two chunky copies (owner's question, 2026-12-01;
     DERIVED from the code): the game's own view buffer to VGA memory (UW.EXE+0145D, the
     row copy above; the planes are interleaved, so unchained memory is already chunky in
     `rt_vga_planes`), then at each present `rt_vga_rows` copies the changed groups into
     `frame`, where the pointer is drawn (`rt_pointer_mask`) and `c2p1x1_8_c5_bm` reads
     it. The conversion runs in the field task (SOFTINT, requested by each VBI, which
     only flips to an already converted bitmap) or on the main thread when the driver
     call returns; either way the guest's main thread is not running, so the copy is not
     a snapshot (the guest's timer handler can preempt the field task: to be checked that
     it never stores to video memory). The second copy is the port's: the c2p can read
     the planes (rows contiguous unless the page wraps at 64 KiB; the c2p's 32-byte
     lookahead) once the pointer, now drawn into `frame` so the planes the game reads
     stay clean, has another home (sprites, or a c2p of its box). The first copy is now
     the `view_copy` native (above), which keeps VGA memory as the original leaves it
     (the game reads the planes back, as its pointer's save does), so skipping it is not
     taken. The second is priced at `rt_vga_rows`' 1.8% of the 68030 profile (above).
     Where the 3D view's pixels are written (MEASURED, 2026-12-02): both fillers store into
     the game's view buffer, segment 48D9h in conventional memory, through ES. Row y
     starts at the offset in SS:[95Eh + 2y], with a stride of 174 bytes, and x comes from
     [7B7h]. The shading pass rewrites that buffer in place through DS = SS:[95Ah].
     `view_copy` then copies it to the planes. X-Wing's `c2p_vga_030.s` (committed in
     `9d3b303`, which Wing Commander 2's `8331aad` took unchanged) does not fit as it is: its changes to Kalms' c2p1x1_8_c5_030_2 read
     X-Wing's reversed guest window (`-(a0)`, the byte positions complemented), and UW's
     planes are an ascending host buffer (`rt_vga_planes`, plane p of offset a at 4a + p),
     which Kalms' kernel reads unchanged. What carries over: X-Wing's row-run wrapper
     (source stride 320, destination stride 40, a full-width run in one call), or the
     chunky modulo X-Wing `54e312b` added to `c2p1x1_8_c5_bm` (committed, pinnable), so
     a run of rows converts from the planes at `planes + 4 × ((start + 80y) & FFFFh) + x`.
     UW's own parts: the buffer allocated 32 bytes long for the kernel's lookahead; a row
     across the 64 KiB end converted in two parts; the groups under the game's pointer
     converted from a small buffer with the masked pixels (`rt_pointer_mask` writes the
     game's saved background there); `frame` kept for the host and replay. Which kernel,
     c5_bm or c5_030_2, by X-Wing's C2P bench (`tools/c2p-bench`, `tools/c2p_bench.py`,
     committed in `9d3b303`) on a 68030 and a 68040. On X-Wing's film workload (a1200-030,
     MEASURED there) a frame took 14.08 ms with the copy and c5_bm, 12.37 ms with the copy
     and the unmodified 030 kernel, and 11.47 ms with `c2p_vga_030`. Wing Commander 2's
     `8331aad` gives the pointer another home: masked into VGA memory for the conversion,
     then put back (`rt_pointer_unmask`), the palette following the mask. Comanche's
     planar c2p (`3fdc048`) was 2–4% slower in flight there, its c2p paced by Chip stores
     (MEASURED there); UW's planes are already chunky, so it does not apply here.
  5. The 3DAh reads are the palette setter's retrace wait: UW.EXE+1EC9B polls bit 3 at
     +1ECA3 until the vertical retrace, then writes DAC entries (3C8h/3C9h; m09's
     reference: 2,975,401 reads there, 359 of them in the retrace, MEASURED), pacing
     rather than work; on the Amiga the status follows the beam (`plat_vga_status`). The
     palette rebuilt at presents follows those DAC writes: whether they change entries
     each frame (cycling) or rewrite unchanged ones, and X-Wing's copper palette rebuilt
     for changed entries only (`palette_copper.c`, committed there in `54e312b`).
  6. Short REP strings through the element body (Wing Commander 2 `20179c2`, from X-Wing
     `b44568b`): a REP MOVS or STOS with CX at most `REP_SHORT` (3) branches to the
     element body instead of paying the fast path's fixed cost; −0.42% and −0.59% model
     cycles at WC2's m4 and m5f (MEASURED there). UW's `lower.string_fast` has no such
     branch. To price from UW's own counts first (`tools/host_census.py m09-turn --strops`).
  7. Speech blocks converted a long at a time into a Chip cache (X-Wing `29a94dc`): UW's
     `amiga_audio_sb_block` (`Audio.cpp`) converts each block a byte at a time into one of
     two Chip buffers. There, a 24,519-byte block went from 17.8 ms to 6.7 ms on the
     68030 model (MEASURED there; a hit not measured, since no window starts a block
     twice). To price first: the conversion's share of the introduction's narration.

- **Iteration speed** (owner, 2026-12-04): the lockstep's time limit in emulated instructions instead of wall-clock seconds (an 1800 s limit fails a passing run under load: m03–m07 on 2026-12-04, MEASURED); `irq.prove` (171 of 233 profiled seconds of `make gen`, MEASURED) is AmigaXDev's, in the shared translator tree with a cache of the proof keyed by its inputs, taken at the migration; `tools/affected.py` becomes a wrapper of AmigaXDev's `x86tr affected record/plan` (the same selection, one copy; installed, 2026-12-04): its `--rest` list from the checks.csv expansion and the run-time annotations, tests/test_affected.py on the wrapper.
- **A red check** (MEASURED, 2026-11-30): `blocks` (all eight shards: ordinary blocks with
  VGA-window segments stopping at the `rt_ega_*` stubs where the x86 side runs on, the
  UW.EXE+00AF8 and +00E6D cases, and +2101E's `rt_vdrv_return` protocol; the cell walks'
  VGA-window cases now pass, the harness flipping those segments out of the window).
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
- **Natives that are transliterations** (the native-code rule, AGENTS.md; audit
  2026-12-05, read from the source): `tex_fill`, `table_fill` and `shade_pass`
  (`src/runtime/compute_*.s`) replicate the 8086 code. In the span loops the texture
  coordinates stay 16-bit register pairs (BP:AX and DX in `tex_fill`, BP:DX in
  `table_fill`, ADD then ADDX per texel) with DH and BL extracted a byte at a time, not
  one 32-bit accumulator each. Per scanline the filler variables and edge sums are read
  and written in guest RAM (word ADD/ADDX pairs), the steps go into the patched operands
  and come back from them, and each CMP builds PF and AF though only the last one's flags
  are read. `shade_pass` keeps each record in a stack frame of word temporaries and runs
  its loops on BH:BL and DH:DL halves. `view_copy` conforms: a long copy with the byte
  order turned at the guest-RAM boundary. Each was measured faster as a whole (the span
  natives +2%, the fillers whole +7%, `view_copy` +25%; above), but the span loops were
  never profiled against the generated code they replace (the meter's A/B was unusable),
  and they are still 11.3% of the profile. Rewrite each as native code: working set in
  registers, guest state written once at its exit. Keep its oracle test and plants, then
  profile it against its parent on the turning bench (speed plan step 6).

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
