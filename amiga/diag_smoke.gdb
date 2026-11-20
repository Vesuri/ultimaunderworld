# Copied from Wing Commander 2 amiga/diag_smoke.gdb at bd4f356 (manifest/references.tsv).
# Smoke fixture: the empty image boots and quits. The takeover is live once the VERTB
# vector has counted 100 frames (UW_SMOKE_LIVE); then the image hands back after its
# 200 fields (UW_SMOKE_OK). A hand-back before 100 frames (an exit or a loud stop) fails.
# gdb aborts the whole file at the first unknown symbol: keep in step with the source.
break Uw::verticalBlank if amiga_frames >= 100
commands
  silent
  printf "UW_SMOKE_LIVE amiga_frames=%u\n", amiga_frames
  delete 1
  continue
end
break Uw::handBack
commands
  silent
  if amiga_frames >= 100
    printf "UW_SMOKE_OK amiga_frames=%u\n", amiga_frames
    quit 0
  end
  printf "UW_SMOKE_EARLY_EXIT amiga_frames=%u\n", amiga_frames
  quit 1
end
continue
