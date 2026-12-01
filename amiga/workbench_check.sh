#!/usr/bin/env bash
# Adapted from Wing Commander 2 amiga/workbench_check.sh at bd4f356, with X-Wing's
# make test-release-workbench (amiga/workbench.gdb.in) at 871ea0a (manifest/references.tsv).
#   amiga/workbench_check.sh [INSTALLED]
# Workbench start (docs/amiga-lessons.md L84, L86), the program's result at start.c's
# reply seam, and its Shell arguments through ReadArgs. UW has no reference exit route, so
# a Workbench start passes at the m01-title poll point (tests/host_run.py --label) with the
# WBStartup message held: the program found UW.EXE and the game's files in the icon's
# drawer (amiga/workbench.gdb.in).
#   installed  INSTALLED, a drawer the release installer wrote (tools/test_release_installer.py
#              --keep), started by Workbench from its UltimaUnderworld.info: the release image
#              as installed reaches the label (debug.sh UW_WORKBENCH=DRAWER)
#   icon       the production image from a tool icon with the tool type MUSIC: the label,
#              the music records on
#   bench      the tool type BENCH, which the production image refuses: result 20
#   shell      the argument BENCH from the Shell: result 20, no message
# Shell arguments, stopped at rt_start once parsed:
#   lower      analogjoystick keys=1:shot in lower case: both taken
#   prompt     `?`, then analogjoystick read from the Shell input (UW_INPUT)
#   bad        an unknown argument: ReadArgs fails with IoErr 118 (wrong number of
#              arguments) for PrintFault, result 20
# The release image (make amiga-release), its own symbols:
#   release      analogjoystick taken, no key script
#   release-keys a diagnostic argument (KEYS, MUSIC, BENCH): IoErr 118, result 20
# A runtime stop (rt_stop) fails every case. Without INSTALLED the installed case is
# skipped and said so. UW_WB_CASES (words) runs those cases only; UW_WB_PLANT=1 plants a
# defect in each: the expected result or condition inverted, so every case must fail.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p tmp
run=$(mktemp -d "$PWD/tmp/workbench-check.XXXXXX")
export AMIGA_CPU="${AMIGA_CPU:-68030}" JOY0=none JOY1=none FSUAE_CLAIM_STRICT=1
export DEBUG_PORT="${DEBUG_PORT:-2591}"
installed="${1:-}"
[ -z "$installed" ] || installed=$(cd "$installed" && pwd)
plant="${UW_WB_PLANT:-}"
printf 'Diagnostic logs: %s\n' "$run"
label=$(python3 tests/host_run.py --label --milestone m01-title)
release=(UW_RELEASE=1 UW_ELF="$PWD/build/amiga-release/out/Uw.elf" UW_EXE="$PWD/amiga/out/Uw-release.exe")

wanted() { [ -z "${UW_WB_CASES:-}" ] || case " $UW_WB_CASES " in *" $1 "*) ;; *) return 1 ;; esac; }

# $1 case, $2 gdb condition at the label.
at_label() {
  local check=$2
  [ -z "$plant" ] || check="!($2)"
  # sed's replacement takes & as the match: escape it (the conditions' &&).
  check=$(printf '%s' "$check" | sed 's/&/\\&/g')
  sed -e "s|@LABEL@|$label|" -e "s|@CASE@|$1|" -e "s|@CHECK@|$check|" amiga/workbench.gdb.in > "$run/$1.gdb"
}

# $1 case, $2 expected result, $3 1 if a Workbench message is expected.
result() {
  local want=$2
  [ -z "$plant" ] || want=$((20 - $2))
  {
    echo 'set pagination off'
    echo 'set confirm off'
    printf 'break *rt_stop\ncommands\n  silent\n  printf "UW_WB_STOP\\n"\n  detach\n  quit 1\nend\n'
    echo 'break amiga_start_return'
    echo 'continue'
    echo 'printf "UW_WB_RESULT case='"$1"' result=%d message=%d\n", result, amiga_wb_startup != 0'
    printf 'if result != %s || (amiga_wb_startup != 0) != %s\n  detach\n  quit 1\nend\n' "$want" "$3"
    echo 'printf "UW_WB_OK\n"'
    echo 'detach'
    echo 'quit 0'
  } > "$run/$1.gdb"
}

# $1 case, $2 gdb condition at rt_start.
options() {
  local check=$2
  [ -z "$plant" ] || check="!($2)"
  {
    echo 'set pagination off'
    echo 'set confirm off'
    printf 'break amiga_start_return\ncommands\n  silent\n  printf "UW_WB_RESULT case=%s result=%%d\\n", result\n  detach\n  quit 1\nend\n' "$1"
    echo 'break rt_start'
    echo 'continue'
    printf 'printf "UW_WB_ARGS case=%s joystick=%%u music_skip=%%u keys=%%d\\n", rt_joystick, rt_music_skip, key_script != 0\n' "$1"
    printf 'if !(%s)\n  detach\n  quit 1\nend\n' "$check"
    echo 'printf "UW_WB_OK\n"'
    echo 'detach'
    echo 'quit 0'
  } > "$run/$1.gdb"
}

# $1 case, $2 the IoErr (pr_Result2) at the PrintFault call.
fault() {
  local line want=$2
  [ -z "$plant" ] || want=0
  line=$(grep -n 'PrintFault' src/platform/amiga/amiga_platform.c | cut -d: -f1)
  {
    echo 'set pagination off'
    echo 'set confirm off'
    echo 'break rt_start'
    printf 'commands\n  silent\n  printf "UW_WB_PARSED\\n"\n  detach\n  quit 1\nend\n'
    echo "break amiga_platform.c:$line"
    echo 'continue'
    echo 'set $err = *(long *)(*(long *)(*(long *)4 + 276) + 148)'
    printf 'printf "UW_WB_FAULT case=%s ioerr=%%d\\n", $err\n' "$1"
    printf 'if $err != %s\n  detach\n  quit 1\nend\n' "$want"
    # The PrintFault line has more than one location.
    echo 'delete'
    echo 'break amiga_start_return'
    echo 'continue'
    printf 'printf "UW_WB_RESULT case=%s result=%%d\\n", result\n' "$1"
    printf 'if result != 20\n  detach\n  quit 1\nend\n'
    echo 'printf "UW_WB_OK\n"'
    echo 'detach'
    echo 'quit 0'
  } > "$run/$1.gdb"
}

failed=0
check() {
  local name=$1
  FSUAE_RUN="../tmp/${run##*/}/$name" nice -n 10 bash amiga/debug.sh "" "$run/$name.gdb" ${UW_EXE:+"$UW_EXE"} \
    > "$run/$name.log" 2>&1 || true
  grep '^UW_WB_' "$run/$name.log" || tail -5 "$run/$name.log"
  # A disconnected debugger or an exhausted command file is not a pass.
  if grep -q '^UW_WB_OK$' "$run/$name.log"; then
    [ -z "$plant" ] || { echo "MISSED plant: $name passed"; return 1; }
  else
    [ -n "$plant" ] && echo "plant caught: $name" || { echo "FAIL: $name"; return 1; }
  fi
}

if wanted installed; then
  if [ -n "$installed" ]; then
    at_label installed 'rt_joystick == 0 && key_script == 0'
    env "${release[@]}" UW_WORKBENCH="$installed" bash -c "$(declare -f check); run='$run' plant='$plant'; check installed" ||
      failed=1
  else
    echo 'installed: skipped (no installed drawer given)'
  fi
fi
if wanted icon; then at_label icon 'rt_music_skip == 0'; UW_WORKBENCH=1 UW_TOOLTYPES=MUSIC check icon || failed=1; fi
if wanted bench; then result bench 20 1; UW_WORKBENCH=1 UW_TOOLTYPES=BENCH check bench || failed=1; fi
if wanted shell; then result shell 20 0; UW_ARGS=BENCH check shell || failed=1; fi
if wanted lower; then
  options lower 'rt_joystick == 1 && key_script != 0 && *key_script == 0x31'
  UW_ARGS='analogjoystick keys=1:shot' check lower || failed=1
fi
if wanted prompt; then options prompt 'rt_joystick == 1'; UW_INPUT=analogjoystick UW_ARGS='?' check prompt || failed=1; fi
if wanted bad; then fault bad 118; UW_ARGS=foo check bad || failed=1; fi
if wanted release; then
  options release 'rt_joystick == 1 && key_script == 0'
  env "${release[@]}" UW_ARGS=analogjoystick bash -c "$(declare -f check); run='$run' plant='$plant'; check release" ||
    failed=1
fi
if wanted release-keys; then
  for arg in 'KEYS=1:shot' MUSIC BENCH; do
    fault release-keys 118
    env "${release[@]}" UW_ARGS="$arg" bash -c "$(declare -f check); run='$run' plant='$plant'; check release-keys" ||
      failed=1
  done
fi
if [ -n "$plant" ]; then
  [ "$failed" = 0 ] && echo 'PLANTS PASS: every planted case failed' || { echo 'PLANTS FAIL'; exit 1; }
else
  [ "$failed" = 0 ] || exit 1
  echo 'PASS: Workbench starts reach the title with the message held, refusals return 20;'\
    'Shell arguments parse; the release image takes the player options only'
fi
