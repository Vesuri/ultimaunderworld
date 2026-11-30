# Source inventory

What the owner supplied, as received. Git ignores every file named here; `manifest/` pins
their SHA-256 and `make verify-input` / `make dos-disks` check them before use.

## The installation source

| Path | Bytes | SHA-256 | What |
|---|---:|---|---|
| `tmp/originals/000409_ultima_underworld.7z` | 5,385,682 | `e503f59f7c07732a4ef847ec099356f5fdf40ee76cb1dc50e0794e0dacfafa85` | 7-Zip (LZMA, solid) holding one folder `000409_ultima_underworld/` with four floppy images, dated 1996-12-24 23:32 inside the archive |

`make dos-disks` extracts the images, read-only, into `tmp/dos/disks/`:

| Image | Bytes | SHA-256 |
|---|---:|---|
| `disk1.img` | 1,474,560 | `673ac05c3cb570edb758d6667de64c4acd8b7544f07dad2abaed8be8e7b6660d` |
| `disk2.img` | 1,474,560 | `d74ca21ec4e12ff85fbdd671cca8e4ccf44827d75f237309bcee2e3809630ae6` |
| `disk3.img` | 1,474,560 | `6d0faae3d06892a476b6ed92d2ad4261d285e3fcf73e03109ffcbf8529444530` |
| `disk4.img` | 1,474,560 | `eae87371f58a17272edc0aad26e3a4d98bb0ce91a30c8ad36169e0dc22bce6dd` |

## What the disks hold

`make inspect` (`tools/dos_inspect.py`) reproduces every number in this section from the
images, read-only: its own FAT12 reader, its own LHA header parser, both 7-Zip 26.05 and LHa
for UNIX decoding every member, each decoding checked against the other and the header's
CRC-16, `tools/bc_exe.py` for the overlays, and a capstone 5.0.7 sweep. It prints INSPECT
PASS only when `manifest/dos-disk-files.sha256` (53 files) and `manifest/dos-lha-members.sha256`
(326 members) match; `make test-dos` flips a byte in a member and in a plain file and sees
each named.

### Disks

- **File system.** All four are FAT12 1.44 MB floppies (MEASURED, from the BPB):
  - 512-byte sectors, 1 sector per cluster, 2 FATs of 9 sectors;
  - 224 root entries, 2,880 sectors, media F0h.
- **Boot sectors.** Disks 1 and 4 carry `MSDOS5.0` boot sectors with an extended BPB.
  Disk 2 carries `IBM PNCI` and disk 3 `MSDOS3.3`, neither with an extended BPB.
- **Volume labels.** The root-directory labels are `UNDERWORLD1` to `UNDERWORLD4`
  (MEASURED, 7-Zip). They differ, so the installer's disk swaps are scripted.
- **Files.** 53 files, every name unique (MEASURED):

| Disk | Files | Bytes | Contents |
|---|---:|---:|---|
| 1 | 11 | 1,450,178 | `INSTALL.EXE`, `INSTALL.OLB`, `INSTALL.DAT`, `LHA.EXE`, `LHA.DOC`, `UWSOUND.EXE`, five `.LZH` |
| 2 | 8 | 1,450,592 | `UW.LZH` and seven more `.LZH` |
| 3 | 10 | 1,452,200 | ten `.LZH` |
| 4 | 24 | 1,149,627 | twenty-four `.LZH` |

File dates run from 1991 (`INSTALL.EXE` 1991-03-06, `LHA.EXE` 1991-07-20) to 1992-03-11
(`UW.LZH`, `LEV.LZH`). The menus and strings are English (INFERRED).

No screen the reference reaches shows a version: not the start-up text (INT 10h teletype),
the credits, the menus or the 3D view (MEASURED). `UW.EXE` holds one version-like string,
`F1.50S` and a line feed, in its data segment (offset 1969h of segment 6431h at run time).
Its only user is a far routine in the VROOMM overlay at image 7E620h (offset 0A9Eh) that
prints a game string and then it. Nothing calls that routine: no far call or far pointer
names its stub (image 5BB70h, entry 61h), and no near call in the overlay reaches it, and
no Ctrl, Alt or Shift letter, digit or function key in the 3D view runs it (MEASURED,
execution counts). So the release reads as 1.50 only by that string (INFERRED), never from
the screen.

### Installer

- **`INSTALL.EXE`** (62,347 bytes, 1991-03-06) is Origin's installer.
- **`INSTALL.OLB`** holds its ANSI menu screens (MEASURED, strings).
- **`INSTALL.DAT`** (840 bytes) is a text table, one CR-LF line per file: a name, a disk
  number and a group number (MEASURED).
  - It lists all 53 files.
  - Groups and their counts:

    | Group | Rows | Holds |
    |---|---:|---|
    | 0 | 17 | the installer's own files and the base archives |
    | 1 | 23 | cutscene archives |
    | 2 | 4 | `VOICE*.LZH` |
    | 3 | 1 | `SOUND1.LZH` |
    | 4 | 2 | cutscene archives |
    | 5 | 6 | cutscene archives |

  - Groups 1 and 5 are the animating cut scenes, group 4 (`cuts6.lzh`, `cuts51.lzh`) the
    static ones, group 2 speech, group 3 sound (MEASURED, `make dos-compare` and the
    installer's menus). Animating and static exclude each other.
- **The archives.** The 46 `.LZH` files are ordinary LHA archives (MEASURED, 7-Zip):
  - 326 members, 315 `-lh5-` and 11 `-lh0-`;
  - stored with `DATA/`, `SOUND/`, `CUTS/` and `CRIT/` paths.
- **`LHA.EXE`** on disk 1 suggests the installer runs it (INFERRED).

### The executable

`UW.LZH` holds one member, `UW.EXE`. Its facts are MEASURED with `amigaxdev.dos.mz_info`
and `xxd`:

| Field | Value |
|---|---|
| Size | 561,744 bytes |
| Date | 1992-03-11 19:20:52 |
| SHA-256 | `b05b8d8cae54144c386070d56dfdd8dacad38869f2920a6c35813a1d75c80a7b` |
| Header | 12,800 bytes, with 3,176 relocations |
| Load image | 407,856 bytes (420,656 bytes declared) |
| Entry | `0EC5:0000` |
| Stack | `638B:0080` |
| Allocation | minimum 0, maximum FFFFh paragraphs |
| Packer | none detected |

- **Compiler.** It carries the Turbo C++ 1990 runtime's copyright string and the runtime
  overlay error message (MEASURED, strings).
- **Overlay block.** After the declared image, 141,088 bytes start with `FBOV`, Borland's
  VROOMM overlay block (MEASURED). Its first dword (141,072) is the size of the bytes after
  its 16-byte header. Wing Commander 2's `tools/bc_exe.py` reads the rest.
- **Overlay stubs.** The byte pair `CD 3F` (INT 3Fh, VROOMM overlay stubs) occurs 667
  times.

### CPU mode, preliminary

A linear capstone sweep in 16-bit mode, against random bytes of the same length (INFERRED,
because a linear sweep invents instructions from data; the port plan's S7 counts
executed code):

| Class | Root image (177,289 starts) | Random | Overlay area (54,037 starts) | Random |
|---|---:|---:|---:|---:|
| 66h operand-size prefix | 81 | 802 | 8 | 263 |
| 67h address-size prefix | 44 | 777 | 10 | 269 |
| 0Fh two-byte opcodes (386) | 43 | 704 | 32 | 249 |
| x87 escapes | 158 | 5,829 | 40 | 2,003 |
| INT 34h–3Eh (Borland FPU emulator) | 17 | 34 | 0 | 15 |

- **Where the hits fall.** Every cluster of 66h, 67h and 0Fh hits within 64 bytes lies in
  ASCII text.
- **Overlay code.** The first overlay function's bytes use `push imm8` (6Ah), an 80186
  form (MEASURED).
- **Conclusion.** The program is 16-bit real-mode code with 80186 forms, and has no 386 or
  floating-point code (INFERRED).

### Services and devices, by byte pattern over the whole file

These are INFERRED: a byte pattern can also occur in data.

| What | Pattern | Count |
|---|---|---:|
| EMS calls | `INT 67h` | 28 |
| EMS driver name | `EMMXXXX0` | 2 |
| XMS installation check | `mov ax,4300h` | 3 |
| XMS entry point | `mov ax,4310h` | 1 |
| Multiplex calls (XMS) | `INT 2Fh` | 2 |
| Mouse | `INT 33h` | 4 |
| Video mode 13h | `mov ax,0013h` | 2 |
| VGA sequencer | `mov dx,3C4h` | 7 |
| Retrace status | `mov dx,3DAh` | 3 |
| DAC writes | `mov dx,3C8h` | 2 |
| Keyboard port | `in al,60h` | 3 |
| PIT | `out 43h,al` | 3 |
| Interrupt controller (EOI) | `out 20h,al` | 3 |

### Sound

- **Drivers and music** (`SOUND1.LZH`, MEASURED):
  - drivers: `ADLIB`, `SBFM`, `SBPFM`, `PASFM`, `MT32MPU`, `PCSPKR`, `TANDY` and the
    digital `SBDIG`, `SBPDIG`, `PASDIG`, each `.ADV`;
  - timbre banks `UW.AD` and `UW.MT`, and `SOUNDS.DAT`;
  - 26 XMIDI files (`UW*.XMI`, `AW*.XMI`).
- **Speech and effects.** `VOICE1–4.LZH` hold `SOUND/*.VOC`.
- **Driver family.** The `.ADV` extension and the XMIDI music point to Miles AIL drivers
  (INFERRED).
- **Configuration.** `UWSOUND.EXE` (MEASURED, strings):
  - it configures non-default sound cards and writes `data/uw.cfg`;
  - its usage is `uwsound <card> <IRQ> <I/O> <DMA>`, with 10 added to the card number for
    speech;
  - it names PC Speaker, Adlib, Sound Blaster, Sound Blaster Pro and Roland MT-32/LAPC-1.

### Game files and saves

- **Data files.** `UW.EXE`'s strings name its data files under `DATA\`, `SOUND\`, `CRIT\`
  and `CUTS\`.
- **Saves.** It writes saves under `SAVE0\` (`lev.ark`; MEASURED string; the other slots
  INFERRED).
- **Copy protection.** No string in `UW.EXE` points to it. The game's text is in the
  compressed `STRINGS.PAK`, so that is no evidence either way.

## The installed tree

`make dos-install` runs Origin's installer by script (`tools/dos/install.script`) on the
reference machine, choosing Sound Blaster music, Sound Blaster speech, animating cut scenes
and `C:\UW`. It finishes at 298 s emulated. Two independent installs give the same 297 files
(`manifest/dos-installed.sha256`, MEASURED):
- 290 equal an LHA member of the same path byte for byte (`make dos-compare`). That is
  every member path once; the 36 paths that also occur in the static archives come from
  the animating ones;
- six are disk 1's files copied unchanged (`INSTALL.EXE`, `.OLB`, `.DAT`, `LHA.EXE`,
  `LHA.DOC`, `UWSOUND.EXE`);
- one is written: `DATA\UW.CFG`, three CR-LF lines `<card> <irq> <io> <dma> sound`,
  `... speech` and `<n> cuts`, with -1 for the defaults. Sound Blaster is card 3, AdLib 2,
  speech none 0, Sound Blaster speech 1, animating cut scenes 0.

`make dos-configure` runs the installed `INSTALL.EXE` (`tools/dos/configure-adlib.script`)
to select the AdLib with no speech, leaving the voice files. Only `DATA\UW.CFG` changes
(`manifest/dos-configured-adlib.sha256`). With disk 4 in place of disk 3 the installer
asks for disk 3 again and never finishes (`make test-dos`).

So a native installer (S12a) needs a FAT12 reader, an lh5 decoder, the install table and
a `UW.CFG` writer. The Amiga's helper writes `UW.CFG` with speech none (0) until the port
plays speech ([design](design.md)).

`UW.EXE` boots on the installed tree and sets mode 13h at 220 ms emulated (a smoke run).

## What the reference shows so far

From headless traced runs of the pinned install on the reference machine (`tools/pc_run.py`,
S5 in progress; MEASURED unless marked):
- **Start-up.** `UW.EXE` opens `UW.CFG`, then loads `SBFM.ADV` by DOS reads (a resident
  module in the trace), then its fonts, palettes and graphics.
- **Video.** Mode 13h unchained: the sequencer memory mode is 06h (chain-4 off), the CRTC
  offset 28h (80 bytes a line), and the page on screen moves (start 0000h, later 3F00h).
  Snapshots record these (`tools/patches/dosbox-x-uw-snap-vga.patch`), and
  `tools/snap_png.py` renders the page shown.
- **Input.** The mouse is polled at `UW.EXE+20A8A` (INT 33h AX=0Bh, motion: the game keeps
  its own cursor from the mickeys, scaled by 100/200) and `+20AA6` (AX=3, only the buttons),
  in the front end and in the game. The keyboard is read through port 60h at
  `UW.EXE+2099E` and `+209BC`; there is no INT 16h. Mouse moves take 2 mickeys a pixel
  horizontally and 1 vertically.
- **Front end.** Escape on the title starts the introduction; a second Escape skips it to
  the menu. The menu is mouse-only. Character creation is a sequence of mouse choices and
  a typed name, and ends in the first level's 3D view.
- **The 3D view.** The left button held in the view moves by the cursor's region (top:
  forward; left and right edges: turn; bottom: back); the right button looks at what is
  under the cursor, and the message scroll names it. Keys: `w` and `s` forward (`s` the
  smaller step), `x` back, `a` and `d` turn, `z` and `c` slide, `1`, `2` and `3` tilt the
  view down, level and up. Movement carries on briefly after a key or button is let go.
  The icon column's top icon opens the options panel (save, restore and the rest).
- **Saves.** Save Game writes `SAVEn` (`BGLOBALS.DAT`, `DESC` with the typed description,
  `LEV.ARK`, `PLAYER.DAT`); the game also keeps `SAVE0`. With a save present the main
  menu gains Journey Onward, which lists the slots by description.
- **Objects.** In the Get mode (the third icon) the right button on an object in the view
  takes it onto the cursor; the left button there does nothing, and in the default mode
  the left button on an object only moves (an execution-count diff shows it never reaches
  the object hit test that looking runs, `UW.EXE+9CE3`). Either button on a backpack slot
  puts the held object there, and the carrying capacity shown drops. In the Use mode
  (the sixth icon) either button on a container in the backpack opens it in the slots;
  Use on the map shows the level map. The icons themselves take the left button. The
  game clamps its cursor to the screen, so a move past an edge loses the excess.
- **Cut scenes.** Introduction on the main menu plays the introduction's cut scene.
- **Combat.** In the Fight mode (the fifth icon) the right button held in the view raises
  the weapon (here the fist) and letting go swings it; the left button walks. Held for
  200 polls a swing hits the giant rat at under a tile: its hit points (byte 8 of its
  27-byte record, INFERRED layout) go 4, 3, 0 and the record leaves the tile's object
  list.
- **Steering.** The player's position is in DGROUP (segment 6433h at run time with the
  Sound Blaster, whose `BLASTER` variable moves the load segment from 822h to 824h; 6431h
  without it): x at
  DS:25A6h, y at DS:25A8h, z at DS:25AAh, each 256 to a tile; the facing at DS:7078h,
  65,536 a turn, 0 north (y growing) and clockwise; the direction of motion at
  DS:25C4h. The left button held at the view's top centre walks straight ahead (about a
  tile in 40 polls at speed); at height 90 it turns on the spot, faster the further
  from the centre, with a dead zone of about 25 pixels; at the bottom it backs up. Turns
  move in steps of one frame (about 10 degrees at a fast turn). An action right after
  the button is let go is lost: each needs about 80 polls first. With the Sound Blaster
  playing, a press or click held 10 polls is often lost too; held 100 (an icon) or 300
  (a click in the view) it is taken.
- **The level in RAM.** `LEV.ARK`'s first level block sits in a far block: the tile map
  (64 by 64, 4 bytes each) at linear 809F4h and the object table at 849F4h on the
  reference machine, the same bytes as the file before play. A tile's low four bits give
  its type and the next four its floor height (INFERRED layout); the pose's z is 64 a
  height step on the tiles walked (heights 1, 8, 9 and 12 read 64, 518, 581 and 769).
- **Water and falls.** The first level's lower floor is water: the player swims there at
  about a quarter of the walking speed. A fall of eleven steps into the water does no
  harm; the same fall onto a floor kills a wounded player (the vitality flask empties and
  the view goes black). A climb of one step a tile passes, three in one tile stop.
- **Level change.** A move trigger (0x1A0) at (7,34), at the foot of the spiral stair west
  of the second key, links a teleport trap (0x181) whose quality, owner and z read 7, 38
  and 2 (INFERRED as x, y and level). Walking onto it puts the player at (7.5,38.5), and
  the tile map in RAM then equals `LEV.ARK`'s second level block in all 4,096 tiles; just
  before, it equals the first in all 4,096 and the second in 510 (MEASURED on the earlier
  silent machine's m39-level2; the current reference set stops at m36, [open
  work](open-work.md)).
- **Doors and keys.** In the Use mode the right button on a door opens it, or the message
  scroll says it is locked. A key from the backpack (Use, the key, then the right button on
  the door) unlocks a lock. A door's lock object carries 512 + n in its link field and
  key n's owner field is n (INFERRED layout; the red key, owner 1, opens the lock with 513
  and the game says so). The first room's door opens by a pull-chain beside it.
- **Conversation.** In the Talk mode (the second icon) the right button on a person opens
  the conversation screen: portraits, the scroll, and numbered answers in the message
  scroll. An answer is taken by its number key or a click on it, but the conversation
  takes input only now and then: one press or click, however long it is held or waited
  for, is often ignored, while presses 40 polls apart are taken (two give the first
  answer, three its reply).
- **Copy protection.** No question appears in any milestone, from start-up through
  character creation, saving, loading, combat, a conversation and the first level's lower
  floor (m00–m36, m40), nor on the earlier silent machine's walk to level 2. Later levels
  are untested.
- **Hit points.** Byte 8 of the player's record (object 1) is its hit points: 34 after
  character creation, then 28, 21, 16, 7 and 4 at the ends of m25, m27, m29, m31 and m33 on
  the reference route. A ranged creature (object 218, item 77) south of the third door
  hits for 2 (4, 2, 0 in m37's corridor; the death screen at 0).
- **Introduction with speech.** With digitized sound (SBDIG.ADV) the introduction shows
  no captions: no caption pixel in any frame from 3,000 to 403,000 polls, where the
  silent machine showed "Britannia is in peril!" under the face (MEASURED, m16).
- **EMS.** Heavy: in the first 40 s emulated (title and introduction), 587,760 INT 67h
  AX=5000h calls (map multiple pages) from `UW.EXE+1BB82`, and handle allocation and
  mapping calls besides. XMS is off on the reference machine, and no INT 2Fh call was
  made in that window.
- **Memory and frame cost.** [Feasibility](feasibility.md): 530 KiB conventional, 1,072 KiB
  of EMS, no XMS call; about 560 k x86 instructions a frame while turning in the 3D view.
- **Overlays.** `UW.EXE` carries 53 VROOMM overlays (132,461 code bytes) after its load
  image, managed by the same Borland code as Wing Commander 2's (UW.EXE = WC2.EXE + 2A8DEh
  over the manager). The buffer holds about 12 KiB of overlay code. VROOMM moves overlays in
  it (`UW.EXE+3A0D4`, `rep movsw` at `+3A0FD`) and caches evicted ones in EMS (its own 9
  pages): stored with `rep movsb` at `+3A41D`, loaded back with `rep movsb` at `+3A488`,
  at byte offsets that are not paragraph-aligned, between INT 67h AH=47h/48h saves and
  restores of the page map. `tools/patches/dosbox-x-uw-vroomm.patch` carries ownership
  through the moves and, by byte, through the EMS cache (`vroomm.csv` in each trace).
- **Image proof.** `tools/load_image.py` (in every `make dos-reference` milestone) checks
  the root, the overlays in the buffer and `SBFM.ADV` against the loader model
  (`tools/uw_model.py`): every milestone passes, 0–8 overlay rows and about 12,250
  overlay bytes equal to the model each. Control: the same proof over m08-load's trace from
  before the patch (identical RAM) fails, because the buffer's bytes carry VROOMM's copy
  as their writer there.

## Not yet known

- the executed instruction set;
- the sound driver ABI;
- copy protection past level 2.

Open work S5 and S7 settle these, and the [port plan](port-plan.md#settle-these-about-this-game)
lists where each one is settled.
