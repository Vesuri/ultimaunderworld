#!/usr/bin/env python3
# Adapted from Wing Commander 2 tests/amiga_speech.py at 3d6f0dc (manifest/references.tsv).
"""The introduction's speech on Paula (make test-amiga-speech, S11e): the
production image on the 68030 model, started from the Shell with the pinned
install's UW.CFG (speech on, as Origin's installer writes it), Esc at the
opening until OPSCR.BYT (the main menu) opens, then a click on Introduction
(my-16 from the menu's pointer), runs into the narration until SBDIG.ADV's
IRQ 7 handler for its transfers (+052D, docs/drivers.md) is entered for the
(ENDS + 1)th time: ENDS blocks have ended (X-Wing's speech fixture stops with
an ignore count too). Checks, each with its control:

- blocks: every block the DSP model started (amiga_sb_blocks, timed for its
  IRQ 7) was handed to the player (sb_started), at least MIN_BLOCKS; all but
  the one playing have ended (sb_ended): each block followed the last without
  a cut (sb_play.c). Controls: a player not called gives started 0; a restart
  for each block ended 6 of 41 (MEASURED, before the follow-on).
- speaker: on (rt_sb_speaker; the game sends D1h at its detection), so the
  voice is heard (sb_play.c volume).
- samples: the Chip block the player plays (Audio.cpp) holds the last block's
  guest bytes (amiga_audio_sb_linear, _bytes) with the sign flipped; the same
  comparison against the unflipped bytes must fail.

Exit 0 on PASS. Usage: tests/amiga_speech.py [--keep]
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
ENDS = int(os.environ.get('SPEECH_ENDS', '20'))
MIN_BLOCKS = ENDS + 1
TIMEOUT = 1200              # wall seconds; a timeout fails
SB_BLOCK_BYTES = 65536      # sb_play.h

FIXTURE = r'''set pagination off
set confirm off
break plat_exit
commands
  silent
  printf "UW_SPEECH_EXIT\n"
  quit 1
end
break *rt_stop
commands
  silent
  x/s *(char **)($sp+4)
  printf "UW_SPEECH_STOP a=%x b=%x started=%u ended=%u\n", *(unsigned *)($sp+8), *(unsigned *)($sp+12), sb_started, sb_ended
  quit 1
end
break amiga_start_return
commands
  silent
  printf "UW_PROGRAM_RETURNED %d\n", *(int *)($sp+4)
  quit 1
end
# SBDIG.ADV's IRQ 7 handler for its transfers (+052D) at each block's end: stop
# at entry ENDS + 1, so ENDS blocks have ended
break *SD_0052D
ignore $bpnum @ENDS@
continue
set $g = *(unsigned char **)&rt_guest
set $chip = *(signed char **)&'Audio.cpp'::sbChip + (*(unsigned char *)&'Audio.cpp'::sbNext ^ 1) * @BLOCK@
set $lin = amiga_audio_sb_linear
set $len = amiga_audio_sb_bytes
set language c
printf "UW_SPEECH blocks=%u started=%u ended=%u restarts=%u speaker=%u linear=%x bytes=%u\n", amiga_sb_blocks, sb_started, sb_ended, ((unsigned *)amiga_audio_probe.stats)[1], rt_sb_speaker, $lin, $len
printf "UW_CHIP free=%u largest=%u\n", amiga_chip_free, amiga_chip_largest
if $len > 0
  eval "dump binary memory @OUT@/chip.bin %lu %lu", (unsigned long)$chip, (unsigned long)($chip + $len)
  eval "dump binary memory @OUT@/guest.bin %lu %lu", (unsigned long)($g - $lin - $len + 1), (unsigned long)($g - $lin + 1)
end
printf "UW_SPEECH_DONE\n"
quit 0
'''


def problems(log: str, out: Path) -> list[str]:
    m = re.search(r'^UW_SPEECH blocks=(\d+) started=(\d+) ended=(\d+) restarts=(\d+) speaker=(\d+) '
                  r'linear=([0-9a-f]+) bytes=(\d+)$', log, re.M)
    if not m or 'UW_SPEECH_DONE' not in log:
        return ['no speech report: ' + ' | '.join(log.splitlines()[-12:])]
    blocks, started, ended, restarts, speaker, _, length = (int(m.group(k), 16 if k == 6 else 10)
                                                             for k in range(1, 8))
    print(m.group(0))
    chip_free = re.search(r'^UW_CHIP .*$', log, re.M)
    if chip_free:
        print(chip_free.group(0))
    out_ = []
    if started != blocks or started < MIN_BLOCKS:
        out_.append(f'blocks: {started} played of {blocks} timed (at least {MIN_BLOCKS})')
    if not started - 1 <= ended <= started:
        out_.append(f'blocks: {ended} ended of {started} started')
    if speaker != 1:
        out_.append(f'speaker {speaker}')
    chip, guest = (out / 'chip.bin').read_bytes(), (out / 'guest.bin').read_bytes()[::-1]
    if len(chip) != length or len(guest) != length:
        return out_ + [f'samples: dumps {len(chip)}, {len(guest)} bytes, not {length}']
    flipped = bytes(b ^ 0x80 for b in guest)
    if chip != flipped:
        k = next(i for i in range(length) if chip[i] != flipped[i])
        out_.append(f'samples: Chip byte {k} {chip[k]:02x}, guest {guest[k]:02x}')
    if chip == guest:
        out_.append('samples: control failed, the unconverted bytes compare equal')
    return out_


def main() -> int:
    tmp = ROOT / 'tmp'
    tmp.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='speech-', dir=tmp))
    out = run / 'out'
    out.mkdir()
    fixture = run / 'speech.gdb'
    # gdb runs in amiga/ (debug.sh); a relative path keeps the project's spaces out
    fixture.write_text(FIXTURE.replace('@OUT@', os.path.relpath(out, ROOT / 'amiga')).replace('@BLOCK@', str(SB_BLOCK_BYTES))
                       .replace('@ENDS@', str(ENDS)))
    keys = 'uOPSCR.BYT:esc,d300:my-16,d10:lmb*30'
    fast = ('--uae_cpu_speed=max --uae_cpu_cycle_exact=false --uae_cpu_memory_cycle_exact=false '
            '--uae_blitter_cycle_exact=false')
    env = dict(os.environ, FSUAE_RUN=os.path.relpath(run, ROOT / 'amiga'), FSUAE_CLAIM_STRICT='1',
               AMIGA_CPU=os.environ.get('AMIGA_CPU', '68030'), AMIGA_SETUP='a1200-030',
               JOY0='none', JOY1='none', EXTRA_ARGS=os.environ.get('EXTRA_ARGS', fast),
               UW_ARGS=f'KEYS={keys}')
    env.pop('UW_SPEECH', None)     # the pinned install's speech device (debug.sh)
    print(f'Diagnostic logs: {run}', flush=True)
    with (run / 'gdb.log').open('w') as log:
        process = subprocess.Popen(['bash', str(ROOT / 'amiga/debug.sh'), '', str(fixture)], env=env,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, 15)
            process.wait()
            print(f'FAIL: no report within {TIMEOUT} s')
            return 1
    found = problems((run / 'gdb.log').read_text(errors='replace'), out)
    for p in found:
        print('FAIL:', p)
    if found:
        return 1
    print("PASS: the introduction's speech plays on Paula: every block timed was played, its samples "
          'converted in Chip, the speaker on')
    if '--keep' not in sys.argv:
        shutil.rmtree(run)
    return 0


if __name__ == '__main__':
    sys.exit(main())
