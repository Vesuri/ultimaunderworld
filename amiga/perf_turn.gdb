# Speed fixture (docs/open-work.md, Speed): the turning bench. With the key script of
# perf_turn.keys (the owner's save loaded from the menu to its last file, WEAPONS.DAT, then two 500-field windows from field 1400
# with the left button held on the view, turning; three `shot` marks), prints at each mark the PAL field, the frames shown, the 3D view's copies to the
# shown page (UW.EXE+0145D's entries), the I/O windows (amiga_io_begin) and the files
# opened (plat_open, in images with and without the read-ahead); tools/ab_runs.py turn
# takes the differences per window.
# The breakpoints stop the emulator, not the emulated machine: the fields are unchanged.
#   AMIGA_CPU=68030 UW_SAVES=../ref/saves/owner-past-locked-door/SAVE2 \
#     UW_ARGS="KEYS=$(cat perf_turn.keys)" ./debug.sh "" perf_turn.gdb
set pagination off
set confirm off
set $k = 0
set $copies = 0
set $io = 0
set $opens = 0
break *rt_stop
commands
  silent
  printf "TURN_STOP\n"
  x/s *(char **)($sp+4)
  detach
  quit 1
end
break R_0145D
commands
  silent
  set $copies = $copies + 1
  continue
end
break amiga_io_begin
commands
  silent
  set $io = $io + 1
  continue
end
break plat_open
commands
  silent
  set $opens = $opens + 1
  continue
end
break amiga_script_mark
commands
  silent
  printf "TURN_SHOT %d fields %u shown %u copies %d io %d opens %d\n", $k, amiga_frames, amiga_display_count, $copies, $io, $opens
  set $k = $k + 1
  if $k >= 3
    detach
    quit 0
  end
  continue
end
continue
