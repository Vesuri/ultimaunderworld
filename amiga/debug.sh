#!/usr/bin/env bash
# Copied from Wing Commander 2 amiga/debug.sh at bd4f356 (manifest/references.tsv).
# Source-level debug the Amiga build via FS-UAE's GDB stub.
#   ./debug.sh [path-to-kickstart] [fixture.gdb] [executable]
# AMIGA_CPU=68030 (make test-amiga; the a1200-030 preset, amiga/env.sh) for the
# development model.
# UW_WORKBENCH=1: started from its icon by Workbench (SYS:WBStartup), tool
# types from UW_TOOLTYPES (words), instead of UW_ARGS from the Shell.
# UW_WORKBENCH=DRAWER: an installed UltimaUnderworld drawer (tools/test_release_installer.py
# --keep) started by Workbench from its UltimaUnderworld.info (SYS:WBStartup), as X-Wing's
# XWING_WORKBENCH: the drawer's data/ is the game directory, data/UltimaUnderworld the
# program, both as installed.
# UW_SPEECH: the speech device (amiga/run.sh).
# UW_INPUT: the Shell start's input (redirected from S:swotl-input), e.g. the
# line a ReadArgs `?` prompt reads.
# Without a fixture: interactive gdb; `continue` runs the program.
# The stub serves memory reads but silently drops writes: inject inputs from C.
set -uo pipefail
cd "$(dirname "$0")"
. ./env.sh
. "$FSUAE_COMMON"

GDB="${GDB:-m68k-amiga-elf-gdb}"
ROM="${1:-$KICKSTART}"
[ -f "$ROM" ] || { echo "Kickstart ROM not found: $ROM"; exit 1; }
ELF="${UW_ELF:-out/Uw.elf}"
[ -f "$ELF" ] || { echo "build first: make"; exit 1; }

# KS 3.1 sets the AGA bits in GfxBase only after SetPatch (docs/amiga-lessons.md L8).
[ -f "$SETPATCH" ] || { echo "SetPatch not found: $SETPATCH"; exit 1; }
RUN="$FSUAE_RUN"; DH0="$RUN/dh0"; DH1="$RUN/dh1"; GDBHOME="$RUN/gdbhome"
mkdir -p "$DH0/c" "$DH0/s" "$DH1" "$RUN/state" "$GDBHOME"
# Do not simplify to `dh1:Uw`: with the path form gdb resolves symbols
# against the wrong base and no breakpoint is ever hit (Rescue on Fractalus).
# MUSIC: fixtures check the guest path, which the references hold (music_skip off);
# UW_RELEASE=1 leaves it out for the release image, which refuses it.
GAME="$DH1"; BOOT=(); TRIGGER=Uw; INSTALLED=
[ -n "${UW_WORKBENCH:-}" ] && [ "$UW_WORKBENCH" != 1 ] && INSTALLED="$UW_WORKBENCH"
if [ -n "$INSTALLED" ]; then
  [ -f "$WORKBENCH_ADF" ] || { echo "Workbench floppy not found: $WORKBENCH_ADF"; exit 1; }
  [ -f "$INSTALLED/UltimaUnderworld.info" ] && [ -f "$INSTALLED/data/UltimaUnderworld" ] ||
    { echo "not an installed drawer: $INSTALLED"; exit 1; }
  WB="$DH0/WBStartup"; rm -rf "$WB" "$DH1"; mkdir -p "$WB" "$DH1"
  BOOT=(--floppy_drive_0="$WORKBENCH_ADF" --hard_drive_0_priority=10)
  printf '%s\n' 'DH0:c/SetPatch QUIET' 'DF0:C/Assign C: DF0:C' 'Assign LIBS: DF0:Libs' \
    'MakeDir RAM:ENV' 'Assign ENV: RAM:ENV' 'LoadWB' 'EndCLI >NIL:' > "$DH0/s/startup-sequence"
  cp -f "$INSTALLED/UltimaUnderworld.info" "$WB/"
  rsync -a "$INSTALLED/data/" "$WB/data/" && chmod -R u+w "$WB"
  # Workbench names the process after the default tool as the icon writes it (X-Wing,
  # MEASURED there: the program's own name never matched).
  TRIGGER=data/UltimaUnderworld; GAME="$WB/data"
elif [ -n "${UW_WORKBENCH:-}" ]; then
  # Workbench 2.04's C: and Libs: (LoadWB); ENV: as a startup-sequence makes it.
  GAME="$DH0/WBStartup"; rm -rf "$GAME"; mkdir -p "$GAME"
  BOOT=(--floppy_drive_0="$WORKBENCH_ADF" --hard_drive_0_priority=10)
  printf '%s\n' 'DH0:c/SetPatch QUIET' 'DF0:C/Assign C: DF0:C' 'Assign LIBS: DF0:Libs' \
    'MakeDir RAM:ENV' 'Assign ENV: RAM:ENV' 'LoadWB' 'EndCLI >NIL:' > "$DH0/s/startup-sequence"
  # shellcheck disable=SC2086  # one tool type per word
  python3 ../tools/tool_icon.py "$GAME/Uw.info" ${UW_TOOLTYPES:-} || exit 1
else
  rm -rf "$DH0/WBStartup"
  redirect=
  if [ -n "${UW_INPUT+set}" ]; then
    printf '%s\n' "$UW_INPUT" > "$DH0/s/swotl-input"; redirect=' <S:swotl-input'
  fi
  music=' MUSIC'; [ -n "${UW_RELEASE:-}" ] && music=
  printf 'C:SetPatch QUIET\ncd dh1:\nUw%s%s %s\n' "$redirect" "$music" "${UW_ARGS:-}" > "$DH0/s/startup-sequence"
fi
cp -f "$SETPATCH" "$DH0/c/SetPatch"
if [ -z "$INSTALLED" ]; then
  cp -f "${3:-out/Uw.exe}" "$GAME/Uw" || exit 1
  # The game's own data files next to the executable (local only, never committed):
  # the pinned install (tmp/dos/installed/UW, make dos-install), the runtime's file root
  # (dos.c), writable (MODE_OLDFILE opens read-write).
  rsync -a ../tmp/dos/installed/UW/ "$GAME/" && chmod -R u+w "$GAME"
  # UW_SAVES: save directories (SAVEn, colon-separated) put in after it, such as a seed
  # tools/seeds.py has verified against its pins (ref/saves/<name>/SAVEn).
  if [ -n "${UW_SAVES:-}" ]; then
    IFS=: read -r -a saves <<< "$UW_SAVES"
    for save in "${saves[@]}"; do
      [ -d "$save" ] || { echo "save not found: $save"; exit 1; }
      rsync -a --delete "$save/" "$GAME/${save##*/}/" && chmod -R u+w "$GAME/${save##*/}" || exit 1
    done
  fi
fi
# UW_SPEECH=0: the speech device on UW.CFG's second line, as amiga/run.sh sets it.
if [ -n "${UW_SPEECH:-}" ]; then
  sed -i '' "2s/^-*[0-9]*/$UW_SPEECH/" "$GAME/DATA/UW.CFG"
fi
rm -f "$RUN"/state/*.uss

fsuae_claim_port || exit 1
# Quiet debug run (no sound, window behind the others): fsuae_options in $FSUAE_COMMON.
# A preset brings its own ROM (KICKSTART_A1200); a ROM argument still names it.
uw_machine || exit 1
[ -z "${1:-}" ] || export KICKSTART_A1200="$ROM"
KICKSTART="$ROM" AMIGA_MODEL=A1200 CPU="${CPU:-}" DEBUG=1
CHIP_KB=2048 FAST_KB="${FAST_KB:-${FAST_MEMORY:-8192}}"
fsuae_options
FSUAE_LOG="$RUN/fsuae-dbg.log" fsuae_launch \
  --hard_drive_0="$DH0" --hard_drive_1="$DH1" ${BOOT[@]+"${BOOT[@]}"} \
  --window_width=720 --window_height=568 \
  --remote_debugger_trigger="$TRIGGER" --state_dir="$RUN/state"

for i in $(seq 1 60); do
  kill -0 "$FSUAE_PID" 2>/dev/null || { echo "FS-UAE exited early; see $RUN/fsuae-dbg.log"; exit 1; }
  lsof -nP -iTCP:"$DEBUG_PORT" -sTCP:LISTEN >/dev/null 2>&1 && break
  sleep 1
done

PREAMBLE="$RUN/connect.gdb"
# The stub drops memory writes silently (docs/headless-fsuae.md): gdb refuses them
# instead, so a fixture that writes stops with an error rather than reading back the old value.
printf 'set pagination off\nset confirm off\nset remotetimeout 90\ntarget remote 127.0.0.1:%s\nset may-write-memory off\n' \
  "$DEBUG_PORT" > "$PREAMBLE"

if [ -n "${2:-}" ]; then
  [ -f "$2" ] || { echo "fixture not found: $2"; fsuae_stop; exit 1; }
  env HOME="$GDBHOME" XDG_CACHE_HOME="$GDBHOME" \
    "$GDB" -q -l 10 -x "$PREAMBLE" -x "$2" "$ELF" < /dev/null   # an error ends the run
  STATUS=$?
  fsuae_stop
  exit $STATUS
fi
exec env HOME="$GDBHOME" XDG_CACHE_HOME="$GDBHOME" \
  "$GDB" -q -l 10 -x "$PREAMBLE" "$ELF"
