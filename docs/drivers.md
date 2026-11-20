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
| SBFM.ADV | 16325 | 38: 64h–68h, 96h–9Fh, AAh–ABh, ADh–C2h | linear 88610h, paragraph 8861h (every reference trace); `DRIVER_SEG` 803Fh with load segment 0822h |
| SBDIG.ADV | 4264 | 17: 64h–66h, 68h, 78h–84h | not loaded in the reference set (below) |

The driver makes no far calls back into the game (no callbacks, DERIVED from the sweep and
MEASURED over the traces). Its interrupt-time entry is function AEh, called from the game's
IRQ0 handler at UW.EXE+2182A; the game owns the timer (PIT divisor 1235h, 255.99 Hz).

## The reference machine has no working Sound Blaster

MEASURED over every reference trace (`MACHINE` in `tools/dos_reference.py`: `sblaster
sbtype=sb2`, base 220h, IRQ 7, DMA 1, no `oplmode`; `pc_run.py` adds `mixer nosound=true`):

- SBFM.ADV's OPL detection reads FFh at 228h (SBFM.ADV+19B6, +1A04, +1A18), fails, and the
  driver executes only 203 instruction starts (206 bytes): functions 64h, 65h and AEh. No
  OPL register is written past detection, so no reference run plays FM music.
- SBDIG.ADV is never loaded.

Controls (15 s runs from the entry, `pc_run.py --set`):

| Run | Settings over `MACHINE` | 228h | SBFM bytes executed | SBDIG.ADV | DSP (226h reset, 22Ah, 22Eh) |
|---|---|---|---|---|---|
| `s7-opl-nosound` | none | FFh | 206 | not loaded | — |
| `s7-opl-sound` | `mixer nosound=false` | FFh | 206 | not loaded | — |
| `s7-opl-opl2` | `sblaster oplmode=opl2` | 06h, then the timer test | 2354 | loaded, 122 bytes | FFh: no DSP |
| `s7-opl-dsp` | `oplmode=opl2`, `nosound=false` | as `opl2` | 2354 | loaded, 122 bytes | FFh: no DSP |

So `oplmode=opl2` gives the FM driver its chip, and the game then loads SBDIG.ADV, whose
DSP reset fails in every shape tried. The machine D1 names (Sound Blaster FM music and
digitized sound) needs both; why the emulated DSP does not answer is not settled. Fixing
the machine changes every reference run (re-recording m00–m40 and the hot-loop counts),
so it waits for the owner ([open work](open-work.md)). Until then the map of SBFM.ADV
covers its detection only, and SBDIG.ADV is unmapped beyond its table.
