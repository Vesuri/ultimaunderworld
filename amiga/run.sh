#!/usr/bin/env bash
# Copied from Wing Commander 2 amiga/run.sh at bd4f356 (manifest/references.tsv).
# Boot the Amiga build on the target A1200 configuration. Left mouse button quits.
#   ./run.sh [path-to-kickstart-rom]
# Run a different binary with $UW_EXE; extra fs-uae args via $EXTRA_ARGS (they win);
# AMIGA_CPU=68030 (the a1200-030 preset, amiga/env.sh) for the development model;
# DEBUG=1 adds the gdb stub; UW_SPEECH=0 turns the speech off (below).
set -euo pipefail
cd "$(dirname "$0")"
. ./env.sh
. "$FSUAE_COMMON"

ROM="${1:-$KICKSTART}"
EXE="${UW_EXE:-out/Uw.exe}"
[ -f "$ROM" ] || { echo "Kickstart ROM not found: $ROM"; exit 1; }
[ -f "$EXE" ] || { echo "not found: $EXE  (build first: make)"; exit 1; }

# KS 3.1 sets the AGA bits in GfxBase only after SetPatch (docs/amiga-lessons.md L8).
[ -f "$SETPATCH" ] || { echo "SetPatch not found: $SETPATCH"; exit 1; }
RUN="$FSUAE_RUN"; DH0="$RUN/dh0"; DH1="$RUN/dh1"
mkdir -p "$DH0/c" "$DH0/s" "$DH1" "$RUN/state"
# The `cd` form is load-bearing for the GDB harnesses; keep both scripts alike.
printf 'C:SetPatch QUIET\ncd dh1:\nUw %s\n' "${UW_ARGS:-}" > "$DH0/s/startup-sequence"
cp -f "$SETPATCH" "$DH0/c/SetPatch"
cp -f "$EXE" "$DH1/Uw"
rsync -a ../tmp/dos/installed/UW/ "$DH1/" && chmod -R u+w "$DH1"  # the pinned install (make dos-install)
# UW_SPEECH=0: the speech device on UW.CFG's second line (0 none, 1 Sound Blaster),
# as the installed INSTALL.EXE sets it; the pinned install is left as it is.
if [ -n "${UW_SPEECH:-}" ]; then
  sed -i '' "2s/^-*[0-9]*/$UW_SPEECH/" "$DH1/DATA/UW.CFG"
fi
# A resumed .uss saved by a halted GDB session makes any build look frozen.
rm -f "$RUN"/state/*.uss

fsuae_prepare
# Model, memory, sound and window: fsuae_options in $FSUAE_COMMON.
# A preset brings its own ROM (KICKSTART_A1200); a ROM argument still names it.
uw_machine
[ -z "${1:-}" ] || export KICKSTART_A1200="$ROM"
KICKSTART="$ROM" AMIGA_MODEL=A1200 CPU="${CPU:-}"
CHIP_KB=2048 FAST_KB="${FAST_KB:-${FAST_MEMORY:-8192}}"
fsuae_options
fsuae_exec \
  --hard_drive_0="$DH0" --hard_drive_1="$DH1" \
  --joystick_port_0=mouse --joystick_port_1=nothing \
  --window_width=720 --window_height=568 --state_dir="$RUN/state"
