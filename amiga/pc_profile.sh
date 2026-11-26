#!/usr/bin/env bash
# Adapted from Slicks'n'Slide amiga/pc_profile.sh at 406e212 (manifest/references.tsv).
# Target-side PC profile (src/platform/amiga/pc_sampler.s) of the windows a key
# script opens: each shot step opens a window of FIELDS fields, the quit step
# dumps the samples (amiga/pc_profile.gdb). Wall time on any CPU model.
#   amiga/pc_profile.sh LABEL FIELDS KEYS
# Writes tmp/pcprof/LABEL.{log,bin,elf} and LABEL-NN-{frame,dac}.bin; report a
# window with
#   tools/profile_report.py tmp/pcprof/LABEL.bin tmp/pcprof/LABEL.elf \
#     --samples tmp/pcprof/LABEL.log --window K
# Started from its icon (debug.sh UW_WORKBENCH): the tool types carry the
# script, with no Shell line limit. AMIGA_CPU defaults to 68060. Leave a
# window's FIELDS before the next shot or the quit. Each run has its own
# emulator files, dump directory and claimed debugger port (as
# tools/gate_launch.py), so runs can go in parallel. PC_FIXTURE replaces
# amiga/pc_profile.gdb (its ../tmp/pcprof-latest paths are pointed the same way).
set -uo pipefail
cd "$(dirname "$0")/.."
LABEL="${1:?label}"; FIELDS="${2:?fields per window}"; KEYS="${3:?key script}"
mkdir -p tmp/pcprof
run=$(mktemp -d "$PWD/tmp/pcprof-run.XXXXXX")
rel="../tmp/${run##*/}"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
export FSUAE_RUN="$rel/emu" FSUAE_CLAIM_STRICT=1 FSUAE_PORT_PINNED=1 DEBUG_PORT="$port"
export AMIGA_CPU="${AMIGA_CPU:-68060}"
export UW_WORKBENCH=1 UW_TOOLTYPES="PCPROF=$FIELDS KEYS=$KEYS"
sed "s#\.\./tmp/pcprof-latest#$rel/out#g" "${PC_FIXTURE:-amiga/pc_profile.gdb}" > "$run/fixture.gdb"
bash amiga/debug.sh "" "$run/fixture.gdb" > "tmp/pcprof/$LABEL.log" 2>&1
status=$?
[ -f "$run/out.bin" ] && mv "$run/out.bin" "tmp/pcprof/$LABEL.bin"
for f in "$run"/out-*.bin; do
  [ -f "$f" ] && mv "$f" "tmp/pcprof/$LABEL-${f##*/out-}"
done
rm -rf "$run"
cp -f "${UW_ELF:-amiga/out/Uw.elf}" "tmp/pcprof/$LABEL.elf"   # symbols for this exact layout
grep -E '^PC_(SAMPLES|SHOT|STOP|BASE)' "tmp/pcprof/$LABEL.log"
exit $status
