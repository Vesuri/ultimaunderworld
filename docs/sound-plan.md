# Sound (D10)

> Copied from Wing Commander 2 `docs/sound-plan.md` at `bd4f356` ([upstream](upstream.md)). Its rules
> and methods apply here; its addresses, measurements, history and decisions are WC2's (or
> SWOTL's, where it says so) until a step of this port re-derives them.

> Copied from Secret Weapons of Luftwaffe `658fc60` ([upstream.md](upstream.md)). Its rules
> and methods apply here; its addresses, measurements, step history and decisions are
> SWOTL's, kept for reference until a WC2 phase re-derives them.

Music stays enabled through the FM re-hoster in both effect modes.

## Facts (2026-10-21)

- Audio is AdLib OPL2 FM only (SPAZ + `ADLIB.SFX`); no sampled sound. SPAZ
  runs translated; its OPL writes reach `rt_opl` (`src/runtime/ports.c`),
  read by the FM re-hoster.
- SPAZ API (far C calls, SPAZ file offsets): init `+0246`, shutdown `+02EE`,
  play(id·4) `+03D5` (id ≥ 100: delayed by game `[CFA8]`/4 effect ticks;
  record byte 6 = 80h: music), stop(id) `+05AF`, stop all `+0666`, engine
  query `+06F9`, engine stop `+06D8`, engine pitch(val, base, div) `+0713`,
  detect `+12D4`. Game side: FLIGHT wrapper `+38EC..+3F9F` (same source as
  TFH `bob:2ec0..324c`); engine query + pitch once per flight frame.
- Effects: 39 ids, all starting through SPAZ `+048C` (play and the gun
  delay tick), slot 0 (OPL ch 0–2) for engines, slots 1–2 (ch 3–5, 6–8) by
  priority. 0 single piston, 1 multi-engine, 2 wind (gliding), 3 jet, 4
  rocket (engines by aircraft class, pitch(val, base, div): F = (49000 −
  val)/div + base, val = 51840 − 64·mph); 7–18 guns, 4 kinds × own /
  other near / other far (FLIGHT `sfx_var`: near below 8000h, far below
  20000h, octagonal distance), only guns delayed (id + 100); 19 rockets
  fired, 20 bomb whistle, 21/26 flak near/far, 23 plane blows up, 24
  explosion, 25 ground impact, 28/29 player hit, 30/31 splash near/far,
  32 gear, 34 touchdown, 37 click, 38 weapon arming; 5, 6, 22, 27, 33, 36
  never played; 35's slot holds the anthem. 1–3 OPL channels per effect,
  plain 2-op FM, feedback 7 in 35 of 101 patches, no rhythm mode.
- FM levels of every id: `tools/sfx_levels.py` (the original SPAZ under
  Unicorn x86 from the c6 snapshot, Nuked render) → `tmp/sound/sfx-levels.csv`;
  e.g. light MG own/near/far −24.7/−33.6/−39.9 dB.
- Music: anthems on the title and the side choice only; it stops all
  effects and effects are ignored while it plays.
- The SPAZ timer (`+07CC`, 236.7 Hz) also advances game clocks: SPAZ keeps
  running with sound off. Alt-S all sound, Alt-E engine, Alt-P pause.
- Their Finest Hour (Amiga): 13 sampled sounds in `data/sfx.rsc` (≈ 107 KB),
  20 game ids, 4-channel priority driver on the vertical blank. `sfx.rsc`:
  long 0 = directory offset D; at D+4 a word count, then (word id, long
  offset); each resource a word length, 2 unused bytes, the payload.
  Descriptors 1001–1013 (33 bytes): +12 loop offset (0 one-shot, the loop
  runs to the sample end), +18 period, +20 priority, +22/+25 attack/decay
  rate, step, level, +28 sustain (60 Hz fields, FFFFh forever; PAL ×5/6, NTSC as is),
  +30 release. Samples 2001–2013: signed 8-bit PCM. Envelope once a field:
  acc += rate, over 255 one step. Engine period 800 → 320 with airspeed.
- Effects use 2-op FM only (never additive), waveforms 0-3, feedback 7 in
  most noise patches; SPAZ ramps carrier TL itself on its 236.7 Hz tick
  (fast decays) and slides F-numbers (engines, sweeps).
- UW's sound runs on AmigaXDev's shared audio (`src/audio`, vendored unedited at `194be58`
  with `python3 -m amigaxdev.dosaudio`; `make -C amiga verify-audio` holds it to its
  `VENDOR` hashes): the FM re-hoster `fm_paula.c`, the Paula backend `paula_out.c`, the
  speech player `sb_play.c` and the file read-ahead `file_buffer.c`. UW's options are in
  `src/platform/amiga/port_config.h` (the meanings in AmigaXDev's `dos-runtime/PORT.md`,
  "Audio"; `FM_RHYTHM` left at its default 0): the FM 6 dB below the speech (`FM_LEVEL_SHIFT` 6), the older effect render
  (UW plays its effects live on the re-hoster, S11d not taken), the loop cache's hashed
  index (`FM_LOOP_INDEX` 1: 256 slots, a third of the renders), a 16 KiB read-ahead, the
  speech queue on. UW's music never sets rhythm mode (BDh C0h in every reference OPL trace),
  so the runtime counts the nine channels' key-ons and no drum kit is built.
- Check `make test-fm`: AmigaXDev's `fm-check` with UW's options on the four reference OPL
  traces against Nuked OPL, each voice's level within 3 dB on 95% of fields and its pitch
  within 10 cents on 99% of checks (MEASURED, 2026-12-12, `194be58`, as `afdbe11`, `422a08f` and `01dcf2b`): m02 99.4% and 100%,
  m05 99.3% and 100%, m16 99.4% and 100%, m20 97.2% and 99.8%; 188, 277, 300 and 1,254
  renders (`0cd405e` to `dfee553` 99.2%, 99.2%, 99.3% and 97.1%, 188, 278, 301 and 1,255; `e1eb715` 192, 280, 301 and 1,364; 545, 739, 784 and 3,087 without the index). Its pitch and level plants (`t-sab-fm-paula`, on m16) fail it. The re-hoster's
  internals are checked by AmigaXDev's own oracles (`scripts/test_fm_oracles.py`).
- Paula backend: `paula_out.c` through `src/platform/amiga/Audio.cpp`. `fm_field` runs in
  the field task (`plat_service`) on an OPL snapshot, the speech block taking voice 3 first
  (lent: it plays from the next vertical blank); `po_field` queues the commands, which play
  `PO_DELAY` + 1 vertical blanks later, a music key-on's restart at its IRQ0 tick's time
  plus `PO_DELAY` + 1.5 fields (`po_tick` at each CIA tick's entry, before the game's
  handler; `po_vblank` at each vertical blank, the tick masked). The restart's DMA-off
  window waits in `plat_paula_wait`, which polls VHPOSR (the link audits it, and that
  `plat_paula_dma` writes DMACON). Steps off (`PO_STEPS` 0, AmigaXDev's default): the
  re-hoster's quarter-field steps are not played. In I/O windows the same, from the
  window's VERTB server and a software interrupt (X-Wing `00183a9`). Voices 0, 3 left,
  1, 2 right.
- The delay, `PO_DELAY` 1 (2.5 fields to a key-on's start), the lowest with under 1 in 20
  restarts late under WHDLoad (cycle-exact 68030, the menu music, MEASURED 2026-12-11):
  `194be58` started directly 200 of 201 on their time, 1 late (the latest 12 lines after it);
  `afdbe11` 200 of 200 (12 lines). `422a08f`
  started directly 200 of 200 (72 lines); under WHDLoad
  323 and 2 late, the latest 171 lines (`max_field` 781, `max_gap` 37: the field task's lateness
  again, not the interrupts). `01dcf2b` started directly 200 of 200; under WHDLoad 324 and 1 late, 165 lines
  (`max_field` 776, `max_line` 307, `max_gap` 61, one tick: the restart reached the queue 165
  lines after its time, its field task late about a field and a half, as the 8 of 3,609 fields
  stale; AmigaXDev maintenance's reading, left as it is, `PO_DELAY` 2 the owner's if heard).
  `dfee553` started directly 200 of 200 on their time at delay 1; under WHDLoad (`a1200-030`,
  4,000 fields, `tools/whdload_po_stats.py` on the core dump, three runs) 324-329 and 2 late,
  the latest 50, 59 and 12 lines (`po_stats` `max_gap`, the lines since the tick or vertical
  blank before the start's service: 100, 108, 61; a field or more would be interrupts held
  off) (`bf41cd6` 324 and 1, one start 165 lines late; `b3ab791` 330 and 1, 42 lines, 3,972 scans;
  `0cd405e` 316 and 1, 103 lines, 6,097 scans; `e1eb715` 319 and 3, 165 lines; `74e4be5` 332
  and 1). Delay 0 under WHDLoad 291 and 40 late (12%, `f0ccbae`), 287 and 35 (10.9%,
  `d29ddbf` with the index); started directly it passed (195 and 5 late, `f0ccbae`). `make test-amiga-music` checks it on the
  direct start (`po_stats`: 200 restarts, under 1 in 20 late, none untimed, under 1 in 20
  fields stale); its control, an image whose key-ons have no tick
  (`UW_PLANT_FIELD_ONSETS`), times none.
- The cost against 0.2 (the turning bench, `make perf-turn`, three arms interleaved, two runs
  each, MEASURED 2026-12-11): 0.2 178.5 (178-179) and 172.5 (172-173) 3D frames in the two
  windows, the shared audio at `74e4be5` 178.0 (177-179) and 172.0 (171-173), overlapping in
  both; the same 0.2 arm against the shared audio without the index (`f0ccbae`) equal in one
  session and 2 frames apart in another, the bench's spread. The introduction (the PC sampler,
  500 fields from CS000.N02, one run each, indicative): 326 frames shown on 0.2 and 361 on
  `74e4be5`, `fm_field` 0.88% and 1.19% of the samples.
- `422a08f` against `01dcf2b` (the turning bench, MEASURED 2026-12-12; four runs each): 179
  (179) and 172 (171-173) against `01dcf2b` padded after `fm_paula` to the same layout outside it
  179 (178-180) and 172 (172): level. Padded inside `Audio.cpp` instead (the hot routine at the
  same address, the platform code and `c2p` 2 bytes off) it ran 180.5 and 173, then 180 and 173,
  a frame or two ahead of both: the layout's, so a control pads at the changed object's end.
  `fm_field`'s changes are in the rhythm path (`FM_RHYTHM` 1) only, though compiled in without
  it until `afdbe11` and `194be58` (`fm_field` 9,318 -> 9,154 -> 7,534 bytes, `render` 3,284 ->
  3,134; not benched, the hot routine 8 mod 16 now); the introduction (one run each, indicative, about 6,100 samples)
  `fm_field` 0.36% -> 0.62% of the samples, then 0.60% -> 0.52% (`afdbe11`).
- `01dcf2b` against `dfee553` (the turning bench, MEASURED 2026-12-12; the hot routine 1,684
  bytes higher, 4 mod 16, not 0): 177 (176-179) and 171 (170-173) against 181 (181) and 173
  (173); `dfee553` padded to the same layout 179 (179) and 172 (170-173), and in a second
  session (four runs each) `01dcf2b` 179 (179-180) and 171.5 (171-173) against it 179 (179-180)
  and 171 (170-172): level at the same layout, the 2-4 frames the layout's. The introduction
  (one run each, indicative): `fm_field` 0.33% -> 0.44% of the samples, the audio's routines
  2.2% and 1.9%.
- `dfee553` against `bf41cd6` (the turning bench, three runs each, MEASURED 2026-12-12; the hot
  routine 60 bytes higher, 0 mod 16, not 4): 180 (180) and 173 (173) against 179 (179) and 173
  (170-173).
- `bf41cd6` against `b3ab791` (the turning bench, three runs each, MEASURED 2026-12-11; the
  hot routine UW.EXE+06465 1,856 bytes lower, its alignment the same to 64): 178 (178) and 171
  (171) against 179 (178-180) and 172 (170-173), overlapping in both. The introduction (one run
  each, indicative): the audio's routines 2.3% -> 2.0% of the samples, `fm_field` 0.54% ->
  0.33%.
- `b3ab791` against `0cd405e` (the turning bench, three runs each, MEASURED 2026-12-11): 178
  (176-179) and 171 (171-172) against 179 (179) and 172 (172-173), 1-2 frames under it in two
  earlier sessions too; `0cd405e` with 988 bytes
  of padding ahead of the generated code (its hot routine UW.EXE+06465 at `b3ab791`'s address,
  4 mod 16, not 8) 177 (177-178) and 170 (170-171). The frame is the layout's, not the
  audio's (DERIVED): at the same layout `b3ab791` is level or a frame ahead. The introduction (the PC
  sampler as above, one run each, indicative): the audio's routines 2.2% -> 1.9% of the
  samples, `fm_field` 0.77% -> 0.41%.
- Key-on edges: `rt_opl_keyon` (`rt_out8`). Oracle in every host run
  (`check_opl`): AdLib writes per port and value = the reference's
  `ports.csv`; `rt_opl`, `rt_opl_keyon` = a recount of the host's writes;
  sabotage `keyon`.

- TFH mode: argument `TFH` loads `sfx.rsc` from the game directory; missing,
  invalid or unallocatable samples log a fallback to FM. Sample ownership
  masks all three OPL channels of a slot, including the fourth FM voice;
  song starts clear ownership. `make t-tfh` checks routing, segments,
  envelopes, restarts, engine pitch and all 512 FM masks; sabotage covers
  masking, routing, restarts and volume. Music-hook flags/registers and
  sound-log ticks have separate tests and a reset sabotage. `t-audio` checks
  the production backend's sample merge, zero-volume attack/repeat commands
  and Chip release; its sabotage restores the dropped silent restart.
- TFH A1200/68020, 8 MiB Fast soak (2026-10-15): 1,500 fields, 199 audio
  restarts, 86 FM renders; 107,298 sample Chip bytes, 1,722,072 free Chip
  (largest block 1,721,968). `amiga/milestone.gdb.in` reports free Chip.

References: `make sound-reference` ([pc-reference-loop.md](pc-reference-loop.md)):
`opl.csv`, `probe.csv`, Nuked OPL WAVs in `tmp/sound/`; `make sound-fm`: the
re-hoster's Paula WAVs beside them (`NAME-paula.wav`). `make sound-tfh` runs
c6/c12/c13 with `--sound-log` and renders `tmp/sound/NAME-tfh.wav` using
`TFH_RSC` (default `tmp/tfh/TheirFinestHour&Missions/data/sfx.rsc`). The log
records posted IRQ0 counts: `tick,o,reg,value`, `tick,s,slot,id`,
`tick,m,0,0`.

## Decisions

- Music: enabled by default through the FM re-hoster (user 2026-10-15).
  `rt_music_skip` stays 0; `MUSIC` also selects music enabled.
- Quality budget: the user accepts the longer-loop audio at about +3.5 CPU
  percentage points in the sampled window and +48 KB Chip (2026-10-15).
- R34 quality tradeoff (user 2026-10-21): accepted canonical phase and
  0.75 dB steps, +0.0453% opening-bench median and +24 KiB ordinary RAM;
  no additional Chip.
- Effects, two modes behind one toggle, one Paula backend:
  - **FM**: OPL register re-hoster (default; user's SWOTL files only).
  - **TFH** (hybrid, user 2026-10-15): TFH samples where SWOTL's effect has
    a counterpart, FM for the rest (jet 3, rocket 4, rockets fired 19,
    unplayed 5, 6, 22, 27, 33, 36). One observe-only HLE hook at SPAZ's
    effect start (+0516: slot, id; the guest code always runs) routes each
    slot's Paula voice to the sample or the re-hoster; engine period from
    the slot's F-number. Near/far volumes from the variants' FM levels.
    The user's TFH `sfx.rsc`, copied by the installer, parsed at startup;
    never committed. Replaces the 2026-10-14 plan to replace SPAZ's entries.
- Rejected: real-time software OPL (15–35% CPU). Whole-effect pre-renders,
  first rejected for Chip, are now the plan below (user 2026-10-29).

## Prerendered effects (plan, user 2026-10-29)

Why: the live re-hoster renders a 4 KB loop per 0.75 dB modulator step; id 13
(own heavy gun) renders 192,512 bytes per 0.88 s shot (id 7: 768), about
19 M cycles: ~40% of a 50 MHz 68030, more than a 68020 (`tmp/fmcost`,
fm_check with a byte counter). Every play of an effect id is the same SPAZ
script, so each is rendered once at startup and played as a sample.

Decisions (user 2026-10-29): render at startup from the user's own files,
silently, before the title; every non-engine effect (ids 5–38; engines 0–4
and music stay live FM); in TFH mode only the ids TFH lacks; SPAZ's own
code runs out of the game's flow for it (approved); 0.91 waits for it.

- **R1 capture** (done: `src/runtime/sfx.c`, `t-sfx-capture`; SPAZ steps
  effects on every second tick, countdown `[176]`, 3 at init; 27 ids, 7,901
  writes).
  Observe-only HLE row at SPAZ init's return (`+02ED`,
  `retf`): the runtime holds the tick (game time pauses), saves the state
  SPAZ, its timer and the BIOS chain touch (SPAZ data, game counters, BDA,
  OPL shadow, PIC/PIT), then per id: stop all (`+0666`), play(id·4)
  (`+03D5`), SPAZ's INT 08h handler (`+07CC`) per tick through a guest far
  call/interrupt with a sentinel return (as `deliver_guest`), OPL writes to
  a capture buffer, not `rt_opl`; until SPAZ ends it (count DS:6564+id back
  to 0) or 8 s. Then restore. Oracle:
  the capture equals `tools/sfx_levels.py` (original SPAZ under Unicorn)
  write for write and tick for tick; host milestones still match the
  reference with the prerender on (restore complete).
- **R2 render** (done: `fm_effect` in `fm_paula.c`, `t-fm-effect`; 27 ids,
  28.1 s, 464,974 bytes at 16,572 Hz with the end below). Per id, the captured stream through
  the re-hoster's operator model, updated per tick, synthesised directly at
  the output rate in one pass (phase continuous; a same-tick key-off/on
  retriggers, as on the bus; one signed table lookup an operator), the
  effect's channels mixed in 16 bits, then one signed 8-bit sample
  normalised to its peak; `*level` the peak in OPL units (a full-scale voice
  is one channel at 0 dB, 4095). A channel is silent 42 dB under the peak so
  far (the scaled sample's 8-bit floor). The end: SPAZ fades many effects
  slowly before its key-off (cannon 13: 1.43 s; TFH's cannon 0.54 s), so an
  effect ends `FM_EFFECT_FADE` (0.2 s) after its last 20 ms window within
  `FM_EFFECT_END_DB` (30) of its loudest, faded out linearly (fm_paula.h,
  tunable; bump `FM_EFFECT_VERSION`); 36.2 s uncut. Trailing zeros are cut. Oracle
  `tools/fm_effect_check.cpp` vs Nuked sampled every third chip sample (the
  same waveform): AC level per 20 ms within 3 dB on >= 90% and 6 dB on all,
  pitch within 10 cents where the reference is tonal (ids 20, 32, 38;
  feedback noise and sub-audio rumble have none); the fade not compared.
  The end: the reference (to the last write and its release) has no window
  within 27 dB of its loudest after ours ends; where it still sounds within
  40 dB there, ours ends faded (last window 36 dB under; 7 ids). Plants:
  pitch, level, end (cut at half), fade (undone). `t-sab-sfx-capture`'s
  plants write their own captures (tmp/sfx-capture.csv stays the real one).
  Known: direct synthesis aliases partials above 8.3 kHz (mult 15
  modulators, feedback 7): ids 19, 30, 31 are up to 5 dB louder than the
  chip output band-limited by a 3-sample average.
- **R3 play** (done: `tfh_paula.c`, `Audio.cpp`, `t-sfx-play`, `t-audio`).
  Production (`rt_sfx_prerender_on`, not the sync image) renders the ids
  `tfh_effect_wanted` names (without TFH the 27, with TFH id 19) into one
  Chip block each at SPAZ init. A slot whose id has a sample (TFH's first)
  plays it once on the slot's voice, slot channels muted, period 214 PAL /
  216 NTSC, volume from the peak (64 at most: twelve ids peak above one
  channel, up to +9.4 dB, id 13; the live re-hoster gives a slot one
  voice); a new start restarts. Samples over one Paula loop (id 20, 72 KB)
  play in equal chunks, each latched a field after the one before starts.
- **R4 Amiga** (done: `fm_effect_run.s`, `t-fm-effect-asm`; the cache in
  `Audio.cpp`, `t-audio`, `test-whdload`). Each capture ends when SPAZ ends
  the effect (R1). The render's channel loop is hand-written 68020
  (`FM_EFFECT_ASM`, four variants: feedback x connection); oracle: fm_effect
  with it on the Unicorn 68020 core equals the C build on the 27 captured
  ids and one synthetic effect per variant, byte for byte. Plants: index
  mask, feedback, modulator history. The samples go to `sfx.cache` (game
  drawer), keyed on `FM_EFFECT_VERSION`, PAL/NTSC, the start registers and
  each wanted id's writes; written in one `Write` (under WHDLoad each write
  is a save and a write delay), refused whole if anything differs or is cut,
  then rendered and rewritten. Measured (`SWOTL_EFFECTS`, m2-choose-side;
  the end of R2 included), A1200 model 68020: capture 140 fields, render 654
  and cache write 7 at the first start (16 s), from the cache 6 (3 s with the
  capture); 68030: capture 40, render 285, write 1 (6.5 s), cached 4 (0.9 s);
  464,994 Chip bytes, file 465,226 (TFH: id 19 alone, 39,368). The end saves
  Chip, not render time: the effect is synthesised whole before its cut.
