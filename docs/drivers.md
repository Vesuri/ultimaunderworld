# Sound drivers

The `.ADV` drivers UW.EXE loads at run time, from S7's map ([map](map.md); the traced calls
and ports in [external surface](external-surface.md#driver-interface-measured-docsdriversmd)).
`tools/uw_model.py` `DRIVERS` lists the drivers in the map; `translator/emit.py` gives each a
module tag and a load segment.

## The interface (AIL)

Both Sound Blaster drivers are AIL drivers (DERIVED from their bytes, the layout INFERRED
from the name and confirmed by the traced calls):

- word 0 of the file is the offset of the function table (20h in both);
- the table is (function, offset) word pairs up to FFFFh (`uw_model.driver_table`);
- UW.EXE loads the file whole and calls through its AIL dispatcher at UW.EXE+21812: the
  lookup loop at +217E4 finds the function's offset, then `push dx; push ax; retf` at
  +21828 enters the driver (MEASURED: every traced edge into a driver leaves +21828, and
  the IRQ0 handler's call at +218FC).

| Driver | Size | Functions in the table | Loaded at |
|---|---|---|---|
| SBFM.ADV | 16325 | 38: 64h–68h, 96h–9Fh, AAh–ABh, ADh–C2h | linear 88630h in every reference trace that loads it; `DRIVER_SEG` 803Fh with load segment 0824h |
| SBDIG.ADV | 4264 | 17: 64h–66h, 68h, 78h–84h | linear 8C610h; `DRIVER_SEG` 843Dh |

The drivers make no far calls back into the game (no callbacks, DERIVED from the sweep and
MEASURED over the traces). Both have interrupt-time entries called from the game's IRQ0
handler at UW.EXE+2182A (SBFM.ADV's AEh and BAh, SBDIG.ADV's 7Ah and 7Dh, through
UW.EXE+218FC); the game owns the timer (PIT divisor 1235h, 255.99 Hz). The functions each
driver is called with are in [external surface](external-surface.md#driver-interface-measured-docsdriversmd).

## The reference machine's Sound Blaster

`MACHINE` in `tools/dos_reference.py`: `sblaster sbtype=sb2`, base 220h, IRQ 7, DMA 1, no
`oplmode`. `pc_run.py` adds `cpu turbo=true` and `midi mididevice=none`; headless runs are
silent through SDL's dummy audio driver. Over the reference set (MEASURED, `make map`):

- SBFM.ADV detects the OPL at 228h and plays FM music: 3,149 of its 4,366 instruction
  starts executed, 228h/229h written 362,545 times in the set.
- SBDIG.ADV is loaded and the DSP answers (226h reset, 22Ah, 22Ch/22Eh), with DMA channel
  1 programmed (ports 02h, 03h, 0Ah–0Ch, 83h) and IRQ 7 taken: 1,022 of its 1,707 starts
  executed. Its IRQ 7 handlers are SBDIG.ADV+04C4 (74 entries: twice a run, while it finds
  the card's interrupt) and +052D (103, its transfers). It sets vector 0Fh itself, not
  through INT 21h AH=25h, at a computed address (INFERRED: no constant 3Ch or 3Eh in its
  bytes); `translator/irq.py` lists both handlers.
- With the card present DOSBox-X adds `BLASTER` to the environment, and the game's load
  segment moves from 822h to 824h (DGROUP 6433h, the drivers two paragraphs higher than without it;
  INFERRED cause, MEASURED segments). `tools/reference.py` `dgroup` reads it from each run.
- With digitized sound the introduction plays its speech and shows no captions (m16;
  [source inventory](source-inventory.md)).

Two DOSBox-X settings break this card, and the reference runs use neither:

- `-silent` removes the Sound Blaster whatever `sbtype` says (`sblaster.cpp`:
  `if (control->opt_silent) type = SBT_NONE`; DERIVED from the pinned source). It also
  forces `mixer nosound` and turns off the PC speaker, the GUS and MIDI. Without a card
  SBFM.ADV reads FFh at 228h, fails its detection after 203 instruction starts and plays
  nothing, and SBDIG.ADV is never loaded (MEASURED, controls below).
- `mixer nosound=true` keeps the card but its digitized sound never completes: the
  introduction stays on its first picture from 3,000 to 403,000 polls, and with the mixer
  running it plays on in the same run (MEASURED, m16; two runs with the mixer running
  repeat byte-exactly). The cause in the mixer is not yet traced (INFERRED: the card's DMA
  output does not advance).

Controls for `-silent` (15 s runs from the entry; `pc_run.py --set`):

| Run | Change from the `-silent` machine | 228h | SBFM bytes executed | SBDIG.ADV | DSP |
|---|---|---|---|---|---|
| `s7-opl-nosound` | none | FFh | 206 | not loaded | — |
| `s7-opl-sound` | `mixer nosound=false` | FFh | 206 | not loaded | — |
| `s7-opl-opl2` | `sblaster oplmode=opl2` | 06h, then the timer test | 2354 | loaded, 122 bytes | FFh: no card |
| `s7-opl-dsp` | `oplmode=opl2`, `nosound=false` | as `opl2` | 2354 | loaded, 122 bytes | FFh: no card |
| `s7-sb-loud` | no `-silent` | 06h, C6h | 2354 | loaded, 672 bytes | answers: speaker on (D1h), 8-bit DMA output (14h), D3h |

`dos_reference.py`'s own headless runs (the scripted install and configuration) keep `mixer
nosound`: they never reach the game's sound.

GOG's release (the CD version, a different `UW.EXE`; identical drivers) is configured for
MT-32 music and Sound Blaster Pro speech in DOSBox 0.74, so it says nothing about FM.
