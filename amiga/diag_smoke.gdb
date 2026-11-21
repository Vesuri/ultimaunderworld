# Copied from Wing Commander 2 amiga/diag_smoke.gdb at bd4f356 (manifest/references.tsv).
# Smoke fixture (S8: the image holds the program): the guest start runs until the
# launch stops loudly (UW_SMOKE_STOP, rt_stop's text; the launch is WC2's until S9a),
# then the program returns to start.c cleanly: UW_SMOKE_OK. A clean return without a
# stop is UW_SMOKE_NO_STOP; a crash on the way (an exception) prints neither.
# gdb aborts the whole file at the first unknown symbol: keep in step with the source.
set $uw_stops = 0
break rt_stop
commands
  silent
  printf "UW_SMOKE_STOP %s\n", what
  set $uw_stops = $uw_stops + 1
  continue
end
break amiga_start_return
commands
  silent
  if $uw_stops > 0
    printf "UW_SMOKE_OK result=%d\n", result
    quit 0
  end
  printf "UW_SMOKE_NO_STOP result=%d\n", result
  quit 1
end
continue
