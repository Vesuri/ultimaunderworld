# Adapted from Slicks'n'Slide amiga/diag_pc_sample.gdb at 406e212 (manifest/references.tsv).
# The PC sampler's fixture (amiga/pc_profile.sh, which points the
# pcprof-latest paths into its run directory): at each shot step the frame
# and DAC, at the quit step the samples with each code section's runtime base for
# tools/profile_report.py --samples. No stop inside a window: the shot's own
# stop comes before the window opens (amiga_platform.c amiga_script_mark).
set pagination off
set confirm off
set $k = 0
break *rt_stop
commands
  silent
  printf "PC_STOP k=%d\n", $k
  x/s *(char **)($sp+4)
  printf "PC_ARGS a=%x b=%x\n", *(unsigned *)($sp+8), *(unsigned *)($sp+12)
  detach
  quit 1
end
break amiga_script_mark
commands
  silent
  if quit
    printf "PC_SAMPLES count=%lu capacity=%lu missed=%lu window=%u fields=%u shown=%u\n", amiga_pc_sample_count, amiga_pc_sample_capacity, amiga_pc_sample_missed, amiga_pc_window, amiga_frames, amiga_display_count
    printf "PC_BASE rt_stop=0x%x\n", (unsigned)&rt_stop
    printf "PC_BASE c2p1x1_8_c5_bm=0x%x\n", (unsigned)&c2p1x1_8_c5_bm
    if amiga_pc_sample_count
      eval "dump binary memory ../tmp/pcprof-latest.bin 0x%x 0x%x", amiga_pc_samples, amiga_pc_samples+amiga_pc_sample_count*8
    end
    detach
    quit 0
  end
  eval "dump binary memory ../tmp/pcprof-latest-%02d-frame.bin 0x%x 0x%x", $k, (char *)'video.c'::last_image, (char *)'video.c'::last_image+64000
  eval "dump binary memory ../tmp/pcprof-latest-%02d-dac.bin 0x%x 0x%x", $k, (char *)rt_dac, (char *)rt_dac+768
  printf "PC_SHOT k=%d fields=%u samples=%lu shown=%u\n", $k, amiga_frames, amiga_pc_sample_count, amiga_display_count
  set $k = $k + 1
  continue
end
continue
