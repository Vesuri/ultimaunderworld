#!/usr/bin/env python3
# Adapted from tests/amiga_speech.py (itself from Wing Commander 2 3d6f0dc, manifest/references.tsv).
"""The music's notes on their timer ticks (make test-amiga-music): the production
image on the cycle-exact 68030 model, Esc at the opening until OPSCR.BYT (the main
menu) opens, its music played until NOTES key-on restarts have been counted by the
shared Paula backend (src/audio/paula_out.c po_stats: timed, on their tick's time plus
PO_DELAY + 1.5 fields; late, that time passed when the field task came; untimed, no tick
kept: at the vertical blank). Checks: NOTES counted, under 1 in 20 late, none untimed,
and no field's commands after their vertical blank by more than 1 in 20 (stale). The
control runs an image built with UW_PLANT_FIELD_ONSETS (Audio.cpp: no key-on's tick
known; FS-UAE's gdb stub takes no memory writes): every restart untimed, none timed.

Exit 0 on PASS. Usage: tests/amiga_music.py [--keep] [--delay N] [--no-control]
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = int(os.environ.get('MUSIC_NOTES', '200'))
MAX_LATE = 1 / 20           # of the key-on restarts (AmigaXDev PORT.md: the lowest delay under it)
TIMEOUT = 1800              # wall seconds; a timeout fails

FIXTURE = r'''set pagination off
set confirm off
# po_stats is also a C++ type name in Audio.cpp's debug information, and a breakpoint's
# condition parses in its location's language: the counts through Audio.cpp's probe
# (paula_out.h: fields, restarts, timed, late, untimed, lines_max, steps, stale)
set language c
set $pst = (unsigned *)amiga_audio_probe.stats
break plat_exit
commands
  silent
  printf "UW_MUSIC_EXIT\n"
  quit 1
end
break *rt_stop
commands
  silent
  x/s *(char **)($sp+4)
  printf "UW_MUSIC_STOP a=%x b=%x\n", *(unsigned *)($sp+8), *(unsigned *)($sp+12)
  quit 1
end
break amiga_start_return
commands
  silent
  printf "UW_PROGRAM_RETURNED %d\n", *(int *)($sp+4)
  quit 1
end
# each field's commands: stop once NOTES key-on restarts are counted
break Audio::service if $pst[2] + $pst[3] + $pst[4] >= @NOTES@
continue
printf "UW_MUSIC timed=%u late=%u untimed=%u lines=%u restarts=%u fields=%u stale=%u steps=%u waits=%u wait_lines=%u renders=%u ticks=%u runs=%u frames=%u\n", $pst[2], $pst[3], $pst[4], $pst[5], $pst[1], $pst[0], $pst[7], $pst[6], amiga_audio_waits, amiga_audio_wait_lines, fm_renders, amiga_ticks, rt_irq0_runs, amiga_frames
printf "UW_MUSIC_DONE\n"
quit 0
'''


def report(log: str) -> dict | None:
    m = re.search(r'^UW_MUSIC (.*)$', log, re.M)
    if not m or 'UW_MUSIC_DONE' not in log:
        return None
    print(m.group(0), flush=True)
    return {k: int(v) for k, v in (f.split('=') for f in m.group(1).split())}


def image(delay: int | None, plant: bool = False) -> tuple[Path, Path] | str:
    """The production image (amiga/out, the built-in PO_DELAY), or one built with
    PO_DELAY=delay (and the onsets' plant) in build/amiga-music-<name> (test_amiga_smoke.py's
    plant build)."""
    if delay is None and not plant:
        where, cmd = ROOT / 'amiga', ['make', '-s', '-C', str(ROOT / 'amiga')]
    else:
        flags = ([f'-DPO_DELAY={delay}'] if delay is not None else []) + (['-DUW_PLANT_FIELD_ONSETS'] if plant else [])
        where = ROOT / ('build/amiga-music-' + ('plant' if plant else str(delay)))
        where.mkdir(parents=True, exist_ok=True)
        mk = where / 'Makefile'
        if not mk.exists():
            mk.symlink_to(ROOT / 'amiga/Makefile')
        cmd = ['make', '-s', '-C', str(where), 'REPO=../..', 'PLANT_CFLAGS=' + ' '.join(flags)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        return f'build ({delay}, plant {plant}): ' + (r.stdout + r.stderr)[-1500:]
    return where / 'out/Uw.elf', where / 'out/Uw.exe'


def run(delay: int | None, keep: bool, plant: bool = False) -> tuple[dict | None, str]:
    built = image(delay, plant)
    if isinstance(built, str):
        return None, built
    elf, exe = built
    tmp = ROOT / 'tmp'
    tmp.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='music-', dir=tmp))
    fixture = run / 'music.gdb'
    fixture.write_text(FIXTURE.replace('@NOTES@', str(NOTES)))
    env = dict(os.environ, FSUAE_RUN=os.path.relpath(run, ROOT / 'amiga'), FSUAE_CLAIM_STRICT='1',
               AMIGA_CPU=os.environ.get('AMIGA_CPU', '68030'), AMIGA_SETUP='a1200-030',
               JOY0='none', JOY1='none', UW_ARGS='KEYS=uOPSCR.BYT:esc', UW_ELF=str(elf))
    print(f'Diagnostic logs: {run} (delay {delay}, plant {plant})', flush=True)
    with (run / 'gdb.log').open('w') as log:
        process = subprocess.Popen(['bash', str(ROOT / 'amiga/debug.sh'), '', str(fixture), str(exe)], env=env,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, 15)
            process.wait()
            return None, f'no report within {TIMEOUT} s ({run})'
    text = (run / 'gdb.log').read_text(errors='replace')
    r = report(text)
    if r is None:
        return None, 'no music report: ' + ' | '.join(text.splitlines()[-12:])
    if not keep:
        shutil.rmtree(run)
    return r, ''


def main() -> int:
    keep = '--keep' in sys.argv
    delay = int(sys.argv[sys.argv.index('--delay') + 1]) if '--delay' in sys.argv else None
    r, why = run(delay, keep)
    if r is None:
        print('FAIL:', why)
        return 1
    total = r['timed'] + r['late'] + r['untimed']
    found = []
    if total < NOTES:
        found.append(f'{total} key-on restarts counted, not {NOTES}')
    if r['late'] >= MAX_LATE * total:
        found.append(f'{r["late"]} of {total} key-on restarts late, not under {MAX_LATE:.0%}')
    if r['untimed']:
        found.append(f'{r["untimed"]} key-on restarts untimed')
    if r['stale'] >= MAX_LATE * max(r['fields'], 1):
        found.append(f'{r["stale"]} of {r["fields"]} fields stale')
    if '--no-control' not in sys.argv and not found:
        c, why = run(delay, keep, plant=True)
        if c is None:
            found.append('control: ' + why)
        elif c['timed'] or c['untimed'] < NOTES:
            found.append(f'control (no key-on tick): {c["timed"]} timed, {c["untimed"]} untimed')
    for p in found:
        print('FAIL:', p)
    if found:
        return 1
    control = '' if '--no-control' in sys.argv else '; the control (no key-on tick) none timed'
    print(f'PASS: {r["timed"]} of {total} key-on restarts on their time, {r["late"]} late, '
          f'the latest {r["lines"]} lines after it; {r["stale"]} of {r["fields"]} fields stale{control}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
