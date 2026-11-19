# Feasibility

The inputs to decision 2 (open work S6): what the original costs on the reference machine,
and what that implies for each Amiga target. MEASURED numbers come from the commands
named; estimates are DERIVED from the donors' measured ratios and say which.

## The 3D view's frame cost

Command: `make dos-frame-time` (`tools/frame_time.py`). Each run loads m07-save's pinned
save through m08-load's inputs, with every visit count scaled by the cycle ratio, then
stands still or holds a turn. The window is 200 frames after the first 30. The frame
marker is `UW.EXE+147D`, in the far routine that copies the view's chunky buffer into the
four VGA planes. The scene is the first level's start, a light one: a corridor and a
room, no creatures in view.

| Run | Frame interval (median, p10–p90) | x86 instructions a frame | Retrace spin |
|---|---|---|---|
| turn, 12,000 cycles | 53.4 ms (49.6–77.7) | 565 k | 2.2% |
| turn, 24,000 cycles | 26.6 ms (24.7–30.4) | 555 k | 0.2% |
| stand, 12,000 cycles | 56.1 ms (52.1–86.3) | 612 k | 2.1% |
| stand, 24,000 cycles | 62.5 ms (53.3–72.2) | 1,371 k | 0.4% |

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

| Target | Turning frame (550 k x86 instructions) | Frames a second |
|---|---|---|
| Reference machine (386, 12,000 cycles) | 53 ms (MEASURED) | 19 |
| 68030, 50 MHz (50 cycles an x86 instruction) | 550 ms | 1.8 |
| 68040, 25 MHz (1.3–1.5 cycles a 68k instruction) | 285–325 ms | 3.1–3.5 |
| 68040, 40 MHz | 180–205 ms | 4.9–5.6 |
| 68060, 50 MHz (about 1 cycle a 68k instruction) | 110 ms | 9 |

What follows:
- A straight translation runs this light scene 10× slower than the reference on a 68030
  and 3–6× slower on a 68040. Heavier scenes (creatures, more walls in view) cost more.
- The cost sits in the renderer. Wing Commander 2's speed work replaces whole hot routines
  with native ones. That is the lever here: the texture-mapped wall and floor spans and
  the chunky-to-planar copy, priced in S7j.
- The numbers come from one scene and one donor ratio. They give an order of magnitude,
  not a bar. The donors' first profile on the target (plan S9) replaces them.
