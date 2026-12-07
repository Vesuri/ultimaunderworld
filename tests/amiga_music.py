#!/usr/bin/env python3
# Adapted from tests/amiga_speech.py (itself from Wing Commander 2 3d6f0dc, manifest/references.tsv).
"""The music's notes on their timer ticks (make test-amiga-music): the production
image on the cycle-exact 68030 model, Esc at the opening until OPSCR.BYT (the main
menu) opens, its music played until NOTES key-on restarts have been counted
(Audio.cpp: amiga_audio_tick_restarts, started from the CIA tick
amiga_audio_keyon_delay ticks after the key-on's IRQ0 delivery, and
amiga_audio_late_restarts, the field task past that tick, started at the vertical
blank). Checks: at least MIN_TICK of the restarts on their tick. The control runs
an image built with the delay 0 (KEYON_DELAY, Audio.cpp; FS-UAE's gdb stub takes
no memory writes): every restart is then late, none on its tick.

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
MIN_TICK = 0.90             # of the restarts on their tick (MEASURED at 10: 196, 194, 187 and 186 of 200)
TIMEOUT = 1800              # wall seconds; a timeout fails

FIXTURE = r'''set pagination off
set confirm off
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
break Audio::service if amiga_audio_tick_restarts + amiga_audio_late_restarts >= @NOTES@
continue
printf "UW_MUSIC delay=%u tick=%u late=%u slack=%u restarts=%u ticks=%u async=%u runs=%u frames=%u\n", amiga_audio_keyon_delay, amiga_audio_tick_restarts, amiga_audio_late_restarts, amiga_audio_keyon_slack, amiga_audio_restarts, amiga_ticks, amiga_ticks_async, rt_irq0_runs, amiga_frames
printf "UW_MUSIC_DONE\n"
quit 0
'''


def report(log: str) -> dict | None:
    m = re.search(r'^UW_MUSIC (.*)$', log, re.M)
    if not m or 'UW_MUSIC_DONE' not in log:
        return None
    print(m.group(0), flush=True)
    return {k: int(v) for k, v in (f.split('=') for f in m.group(1).split())}


def image(delay: int | None) -> tuple[Path, Path] | str:
    """The production image (amiga/out, the built-in delay), or one built with
    KEYON_DELAY=delay in build/amiga-music-<delay> (test_amiga_smoke.py's plant build)."""
    if delay is None:
        where, cmd = ROOT / 'amiga', ['make', '-s', '-C', str(ROOT / 'amiga')]
    else:
        where = ROOT / f'build/amiga-music-{delay}'
        where.mkdir(parents=True, exist_ok=True)
        mk = where / 'Makefile'
        if not mk.exists():
            mk.symlink_to(ROOT / 'amiga/Makefile')
        cmd = ['make', '-s', '-C', str(where), 'REPO=../..', f'PLANT_CFLAGS=-DKEYON_DELAY={delay}']
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        return f'build ({delay}): ' + (r.stdout + r.stderr)[-1500:]
    return where / 'out/Uw.elf', where / 'out/Uw.exe'


def run(delay: int | None, keep: bool) -> tuple[dict | None, str]:
    built = image(delay)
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
    print(f'Diagnostic logs: {run} (delay {delay})', flush=True)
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
    delay = r['delay']
    total = r['tick'] + r['late']
    found = []
    if total < NOTES:
        found.append(f'{total} key-on restarts counted, not {NOTES}')
    elif r['tick'] < MIN_TICK * total:
        found.append(f'{r["tick"]} of {total} key-on restarts on their tick, under {MIN_TICK:.0%}')
    if '--no-control' not in sys.argv and not found:
        c, why = run(0, keep)
        if c is None:
            found.append('control: ' + why)
        elif c['tick'] or c['late'] < NOTES:
            found.append(f'control (delay 0): {c["tick"]} on their tick, {c["late"]} late')
    for p in found:
        print('FAIL:', p)
    if found:
        return 1
    control = '' if '--no-control' in sys.argv else '; the control (delay 0) none on its tick'
    print(f'PASS: {r["tick"]} of {total} key-on restarts on their tick ({delay} ticks after the key-on), '
          f'{r["late"]} late{control}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
