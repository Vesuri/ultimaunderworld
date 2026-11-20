# VROOMM overlays

Borland's VROOMM overlay manager as linked into `UW.EXE`, with its EMS cache on. Adapted
from Wing Commander 2's `docs/vroomm.md` at `bd4f356` ([upstream](upstream.md)): the
facts below are UW's, re-derived from UW.EXE's bytes (segment 39A0h read whole, MEASURED
by reading) and the reference corpus, unless a line says it is WC2's. `seg:off` values
are link values; `UW.EXE+x` is an image offset (the root's load image, then the FBOV area
at file offset − 3200h). The shared code is WC2's at UW.EXE = WC2.EXE + 2A8DEh (the move,
read and relocation routines, MEASURED); the routine offsets inside the segment are WC2's
− 2, and the data fields moved (below).

The model (`tools/vroomm_check.py`, the constants in `tools/uw_model.py`) holds over the
41 runs of the reference set (m00 ends before the manager starts): 15566 traps (6233
return traps), 1166 reads, 17244 moves, 1523 EMS store and 17688 EMS load copies (one per
mapped page), 80 snapshots; 0 violations (MEASURED).

## Pieces

| Piece | Where | Fact |
|---|---|---|
| Manager code | `39A0:0000..1247` = `UW.EXE+39A00..3AC47` | the last root code segment: its end is `ROOT_CODE_END` |
| Manager data | `5A4C:0000` = `UW.EXE+5A4C0` (the word at `39A0:0009`) | `[02]`/`[04]` INT 3Fh saved; `[10]` cache flags (bit 1 EMS, bit 0 extended memory); `[20]` the eviction hook (near: the RET at `0D17` in the image, `0D01` the cache store after EMS init); `[22]`, `[24]` exit hooks; `[26]` far debugger hook (`0EC5:3C50`); `[2C]` the file name; `[110]` the word CD3Fh; `[114]` the FBOV data position; `[118]` a quarter of the buffer; `[11A]` the largest need + 2; `[11C]` traps; `[120]` the allocation point; `[124]`, `[126]` the buffer; `[128]` the file handle; `[12A]` loads; `[12C]` the queue head; `[C0]` the EMS page frame, `[C2]` its handle; `[140]` the EMS cache descriptor, `[130]` the extended memory one |
| Segment table | `5A66:0000..04F8` = `UW.EXE+5A660..5AB58` | 159 records of 8 bytes (link segment, size, flags, 0), walked by init from data `[1A0]` to `[698]` |
| Stubs | `UW.EXE+5AB90..5C0E4` | 53 overlays, 602 entries, paragraph-aligned, in file order |
| Pseudo stub | `5A5D:0000` = data + 110h | its words 10h, 12h, 1Ch are `[120]`, `[122]`, `[12C]`: the list heads |
| Buffer size | `_ovrbuffer` at `5C0F:123E` = `UW.EXE+5D32E` | 300h paragraphs; the buffer is it unless `[11A]` (29Ch) is not smaller, then 2 × `[11A]` (`0D19`). It sits at 6D6Fh–706Fh with load segment 0822h, `[118]` = C0h (MEASURED, every snapshot) |
| Start-up | `0D19` (the init record) → `0014` | allocates the buffer (`0EC5:3418`), opens the file, checks the MZ and FBOV headers, builds the list, hooks INT 3Fh, preloads |
| EMS init | `_OvrInitEms(0, 0, 0)` from `UW.EXE+37308` → `08DB` | opens `EMMXXXX0`, needs EMM 3.2 and its page frame, allocates its own handle (2 in the traces) of ⌈FBOV size / 16 KiB⌉ pages if free (9: FBOV size 22710h, DERIVED; the descriptor end 24000h, MEASURED) |

The extended-memory cache (`0AA5`, `0BBF`, `0BEE`, `0EBE`), the exit (`018A`, `0E94`) and
the far routines at `07B5` (buffer segment to stub), `07EB` (a frame walk for longjmp) and
`0883` (load the overlay of a far pointer) never ran in any trace (MEASURED, executed
marks); `[10]` & 3 is 2 at every snapshot.

### Stub

A stub is a 32-byte header and `n` 5-byte entries. The file holds the header with
words 0Eh–1Fh zero, and each entry as `CD 3F off 00`.

| Offset | Field |
|---|---|
| `+0` | `CD 3F`: the return trap |
| `+2` | the saved return offset (written when frames are redirected) |
| `+4` | file offset of the code, from the FBOV data (dword; init adds `[114]`) |
| `+8` | code size (bytes) |
| `+0A` | relocation size (bytes) |
| `+0C` | entry count |
| `+0E` | next in the EMS cache's list |
| `+10` | buffer segment of the code; 0 when not in memory |
| `+12` | next stub in record order (init list) |
| `+14` | the code's offset in the EMS cache (dword; kept when overwritten) |
| `+18` | loader (near): `04B6` the file reader, `0A3B` the EMS cache's |
| `+1A` | flags: bit 2 called while in memory but trapped; bit 3 set while it is being loaded; bits 0–1 add to probation after a load (always 0 here, MEASURED) |
| `+1B` | probation |
| `+1C` | next in the queue (kept when evicted) |
| `+20 + 5k` | entry k: `CD 3F off 00` while trapped, `EA off seg` while in the buffer |

In the buffer the code is at `[10]`, IP 0 = its first byte; the word at offset 0Eh of the
paragraph before it is the stub's segment. An overlay takes `(size + 11h) >> 4`
paragraphs (`uw_model.paras`); a load needs that plus `(relocation size + 0Fh) >> 4`
(`uw_model.need`).

## Relocation

As WC2's (`0411`, `0456`): each segment word w of a load from the file becomes the load
segment plus word 0 of record `w & FFF8h`; bit 0 marks a far pointer `mov r,seg; push r;
mov r,off; push r` to retarget through the stub. No relocation word in UW has bit 0 set
(of 3789, DERIVED). The EMS cache holds relocated code, so its loads skip relocation.

## Start-up (`030B`)

From the first stub in record order, each overlay is placed at the next paragraph by
the distance of its file offset to the next one's while that still fits the buffer; they
are read in one pass (7616 bytes in every trace, MEASURED), relocated, queued in order and
their entries patched to far jumps.

## Trap (`04E4`, the INT 3Fh handler)

INT 3Fh comes from a stub entry (IP after the INT = 22h + 5k) or from the stub header (a
return into an evicted overlay, IP = 2). An odd BP goes to "Runtime overlay error"
(`0EC5:3C33`, never ran). The handler calls the load routine (`0594`), then the debugger
hook, and IRETs (`39A0:0549`) to the stub, whose entry now jumps into the buffer, or for
a return trap straight to the overlay (the frame walk put the buffer segment and the saved
offset in the IRET frame). Return trapping (`06A1`, `0743`, `074F`) is WC2's.

Load (`0594`), for stub S; `[11C]` counts every call:
1. S's code still in the buffer (its entries were reset by the sweep): probation 1, flags
   bit 2.
2. Else: flags bit 3; make room for S's need (`054A`, which counts `[12A]`); S goes at
   `[120]` with its back pointer; S's loader runs: the file reader reads code and
   relocations in one DOS read and relocates, the cache loader copies the code back from
   EMS; S is queued at the tail and `[120]` advances by its paragraphs.
3. The entries become far jumps (`0662`); probation += flags & 3.
4. The sweep: from the queue head, while the free space plus what it has counted is under
   `[118]` and the element is not the tail, an overlay with probation 0 has its entries
   reset and its paragraphs counted; one on probation counts nothing.

Make room (`054A`), for n paragraphs, while the free space is short of n: the free space
runs from `[120]` to the queue head's segment, or to the buffer's end when there is no
head or it is below `[120]`, and then the buffer wraps first (`0627`: every queued overlay
moves, in queue order, to the top; `[120]` back to the start). The head leaves the queue.
With probation 0 it is evicted (`060F`): its entries reset, then the eviction hook if its
loader is still the file reader (the cache store), then segment 0. Otherwise its
probation drops by one and it moves to `[120]` and is queued again (a second chance).

Move (`06D4`): `(size + 1) >> 1` words by `rep movsw` at `UW.EXE+3A0FD`, downward or
upward as the addresses need, then the back pointer and the jumps and frames.

## The EMS cache

The descriptor (data + 140h): dword start (0), end (24000h), allocation point; word the
loader (`0A3B`); word the head of the cached stubs' list, linked through stub word 0Eh in
store order. All MEASURED by reading, and against every snapshot.

Store (`0D01` → `09BB`), for an evicted overlay whose loader is the file reader:
1. Allocate (`0C1E`): `(size + 1) & ~1` bytes. If they do not fit before the end, the
   list's leading stubs cached at or after the allocation point move to its tail and the
   point goes back to the start. Then the leading stubs cached inside the new range get
   the file loader back and leave the list. The stub gets the offset, the cache loader,
   and the list's tail.
2. Copy: save the page map (INT 67h AH=47h), map each logical page in turn to physical
   page 0 (AH=44h) and copy the code's `size` bytes with `rep movsb` at `UW.EXE+3A41D`,
   up to the page's end a pass; restore the map (AH=48h).

Load (`0A3B`): the same, back into the buffer at `UW.EXE+3A488`. A stub keeps its cached
copy across later evictions (no second store) until a store overwrites it. In the traces
the allocation point reaches 1C296h of 24000h at most, so the ring never wraps and no copy
is overwritten (MEASURED: `cache wraps 0`; `0C41` and `0C8E` never ran). That path is
read, not tested.

## Tracer events and the check

The trace patch (`tools/patches/dosbox-x-uw-vroomm.patch`) writes `vroomm.csv`:
`trap` (the IP after the INT, as module + offset), `read` (buffer linear, image offset,
bytes; the root file's reads), `move` (destination, source, bytes), `ems_store` and
`ems_load` (destination, source, bytes, handle, logical page, page offset). It has no
stub writes and no entered addresses, unlike WC2's.

`tools/vroomm_check.py` runs the algorithm on the traced traps and checks, in order, every
read, move, EMS store and EMS load. It also checks that each trap hits a stub the model holds
trapped, that each entry and each return trap jumps into its overlay (`edges.csv`), and that
at every snapshot the manager's data, the cache descriptor, the page frame, every stub
and the buffer's residency match. The 80 snapshots are at the runs' ends. `--sabotage`
breaks one rule and must then fail in every trace where the rule decides:
`second-chance`, `wrap`, `sweep`, `position`, `cache` (a cached overlay read from the
file), `store` (stored at every eviction). Each decides in 40 traces and is caught in 40.
The ring's wrap and overwrite have no plant: no trace uses them.
