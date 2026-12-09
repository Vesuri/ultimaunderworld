# Feasibility

The inputs to decision 2 (open work S6): what the original costs on the reference machine,
and what that implies for each Amiga target. MEASURED numbers come from the commands
named; estimates are DERIVED from the donors' measured ratios and say which.

## The 3D view's frame cost

Command: `make dos-frame-time` (`tools/frame_time.py`). Each run loads m07-save's pinned
save through m08-load's inputs, with every visit count scaled by the cycle ratio, then
stands still or holds a turn (the cursor clamped to the corner, then at the view's left
edge; the run fails unless the facing changes across the window, and for a still view
unless it stays). The window is 200 frames after the first 30. The frame
marker is `UW.EXE+147D`, in the far routine that copies the view's chunky buffer into the
four VGA planes. The scene is the first level's start, a light one: a corridor and a
room, no creatures in view. The machine plays the Sound Blaster's FM music and digitized
sound ([drivers](drivers.md#the-reference-machines-sound-blaster)); the drivers' interrupt
work is in the counts.

| Run | Frame interval (median, p10–p90) | x86 instructions a frame | Retrace spin |
|---|---|---|---|
| turn, 12,000 cycles | 54.9 ms (49.8–77.2) | 570 k | 2.1% |
| turn, 24,000 cycles | 27.6 ms (24.9–33.3) | 562 k | 0.3% |
| stand, 12,000 cycles | 55.4 ms (52.3–85.0) | 608 k | 2.1% |
| stand, 24,000 cycles | 62.5 ms (53.6–71.6) | 1,358 k | 0.3% |

(MEASURED.) What it shows:
- While turning, the view is CPU-bound: twice the cycles halve the frame, and the work
  stays at about 560 k instructions a frame (all code, interrupt handlers included).
- Standing still, the mean frame is 62.5 ms at both speeds (16 a second), and at 24,000
  cycles the spare instructions are spent waiting: a still view is paced, a turning one
  is not. The turning frame is the one to price.
- The only retrace wait in the frame is the palette upload at `UW.EXE+1EC9B`, called on
  about every other frame. It costs 2% of the instructions at the reference speed.
- The view copy writes each plane with an unrolled `movsb` from every fourth byte of a
  chunky buffer. On the Amiga this becomes the chunky-to-planar step the donors already
  have.

### A creature in view

The same command from m40-rat-view (`tools/frame_time.py --start m40-rat-view`): Fight
mode, the giant rat in front of the player in the pack room, before the first swing. The
turn sweeps the room, so the rat is in view for part of the window; standing, it stays in
view and moves. At 24,000 cycles the scaled inputs end about a quarter of a tile from the
12,000-cycle pose (MEASURED from the snapshots), so the two speeds see nearly, not exactly,
the same scene.

| Run | Frame interval (median, p10–p90) | x86 instructions a frame | Retrace spin |
|---|---|---|---|
| turn, 12,000 cycles | 61.5 ms (52.4–86.0) | 648 k | 2.0% |
| turn, 24,000 cycles | 29.8 ms (26.0–35.2) | 610 k | 0.4% |
| stand, 12,000 cycles | 62.3 ms (60.3–86.5) | 647 k | 2.3% |
| stand, 24,000 cycles | 62.5 ms (53.4–71.1) | 1,337 k | 0.4% |

(MEASURED.) The turning frame costs 8–14% more than in the light scene, and it stays
CPU-bound (twice the cycles halve it). The still view is paced at 62.5 ms as before. EMS
mapping stays at about seven INT 67h calls a frame.

## Memory and expanded memory

From the same runs' service logs (MEASURED, 12,000 cycles, from the entry to the 3D view):
- **Conventional memory.** The program grows its block with INT 21h AH=4Ah to 8480h
  paragraphs (530 KiB including the PSP). It makes no AH=48h allocation.
- **EMS.** With 188 pages (3 MiB) free, it allocates 58 pages (928 KiB), then 9 more
  (144 KiB): 1,072 KiB in all. In the 3D view it maps about four pages a frame (INT 67h
  AX=4402h and 4403h). The title and introduction map far more often: 587,760 AX=5000h
  calls in their first 40 s ([source inventory](source-inventory.md)).
- **XMS.** None: no INT 2Fh call in the whole run, so no XMS probe on this machine.
- So the game needs about 1.6 MiB of program and data memory before the port's own needs.

## Estimates for the Amiga (DERIVED)

These use Wing Commander 2's measured translated cost (its feasibility page, "Translated
cost on the target", before its speed work): about 50 cycles per x86 instruction all in on a 50 MHz 68030, and 9.9 68k
instructions per x86 instruction. The 68040 and 68060 cycles per 68k instruction are
INFERRED. UW's instruction mix is not measured; it is INFERRED to be alike.

| Target | Turning frame, light (560 k x86 instructions) | With the rat (650 k) | Frames a second (light) |
|---|---|---|---|
| Reference machine (386, 12,000 cycles) | 54 ms (MEASURED) | 59 ms (MEASURED) | 19 |
| 68030, 50 MHz (50 cycles an x86 instruction) | 560 ms | 650 ms | 1.8 |
| 68040, 25 MHz (1.3–1.5 cycles a 68k instruction) | 290–335 ms | 335–385 ms | 3.0–3.4 |
| 68040, 40 MHz | 180–210 ms | 210–240 ms | 4.8–5.5 |
| 68060, 50 MHz (about 1 cycle a 68k instruction) | 110 ms | 130 ms | 9 |

What follows:
- A straight translation runs the light scene 10× slower than the reference on a 68030
  and 3–6× slower on a 68040. A creature in view adds up to 14%; scenes with more walls or
  several creatures are unmeasured.
- The cost sits in the renderer. Wing Commander 2's speed work replaces whole hot routines
  with native ones. That is the lever here: the texture-mapped wall and floor spans and
  the chunky-to-planar copy, priced in S7j.
- The numbers come from two scenes and one donor ratio. They give an order of magnitude,
  not a bar. The first profile on the target (below) replaces them.

## The first profile on the target (S9)

The production image on the cycle-exact 68030 (FS-UAE, `AMIGA_CPU=68030`), the PC sampler
(`amiga/pc_profile.sh`, [perf method](perf-method.md)), one 500-field window from field 1400
of the owner's save (`owner-past-locked-door`, loaded from the menu as the turning bench
does); the cut scene from the introduction's CS000.N02 without the save. Shares of wall-time
samples (MEASURED 2026-12-09):

| Workload | Runtime and platform | Generated code | c2p | Frames shown | Entry guards | Cell walks |
|---|---|---|---|---|---|---|
| Standing | 46.9% | 42.5% | 10.4% | 167 | 1.21% | 0.83% |
| Walking | 51.8% | 35.7% | 12.2% | 196 | 1.42% | 1.03% |
| Turning | 52.4% | 35.8% | 11.6% | 181 | 1.34% | 0.67% |
| Combat (an attack every 40 fields) | 45.8% | 43.5% | 10.4% | 166 | 1.31% | 0.95% |
| Inventory (the pull chain every 40 fields) | 71.0% | 22.4% | 5.8% | 82 | 0.64% | 0.54% |
| Cut scene (CS000.N02) | 29.4% | 58.2% | 11.2% | 384 | 0 | 0 |

- The runtime's largest items in play are the EMS model's page copies (`copy`, 4–8%) and
  the span and texture fillers' runtime halves (`sp_rec`, `sp_grad`, `tf_go1`, `tl_go1`,
  3–7% each). The inventory is the EMS model's: `written` 16.1%, `rt_ems_segments` 15.5%,
  `expose` 5.4%, `ems_load` 3.6%: a lead for the speed work, not priced.
- Of the generated code, the state block (flags and segments) is 2.75% of all samples
  standing, return checks 1.56%, segment bases 0.42%, polls 0.16%.
- The entry guards of the self-modified regions cost 0.6–1.4% and the scaler's exact cell
  walks 0.5–1.0%. Most guard samples fall in the fallback forms (57 of 74 standing): testing
  the common form first is a lead.
- Interrupts: the sampler cannot see the level-6 path. The exact profile of the turn
  (aprof, 121 fields, [speed plan](speed-plan.md#6-cost-model)) gives the runtime's
  interrupt functions 0.9% and Kickstart 0.5% of the cycles; the guest's own handlers run
  as generated code and count there (MEASURED). UW never reads the PIT counter (m01, m05,
  m09, m16).
- The cut scene's last frame is black (N02's fade), but 384 frames were shown in the
  window, so the animation ran.
