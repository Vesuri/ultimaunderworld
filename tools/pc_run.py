#!/usr/bin/env python3
"""Run the original under the instrumented DOSBox-X, headless, from a fresh installation.

Adapted from X-Wing tools/pc_run.py at 4094375555199d2183f457e410e6b9f714951c4c (itself
from Secret Weapons of the Luftwaffe's). The run directory ref/dosbox/runs/<name> must be
new. It holds c/UW (a fresh copy of the pinned installation, Sound Blaster variant unless
--sound adlib), trace/ (hook outputs), dosbox.log, stdout.txt and result.txt.

The machine is tools/dos_reference.py's MACHINE (docs/design.md, reference machine). The
tracer arms at UW.EXE's MZ entry and sets the BIOS tick count (UW_BIOS_TICKS, default 0);
the date patch fixes the DOS date at 1992-04-01, so no host clock reaches the guest.

Exit status: 0 success (the --exit-after snapshot was reached), 2 time limit, 3 guest
fault, 4 emulator failure. A time limit is never success.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from dos_reference import ADLIB_MACHINE, MACHINE, ROOT, new_run, pinned_tree
from dosbox_x import DOSBOX, verify as verify_emulator
import seeds

LAUNCH = ['c:', 'cd \\uw', 'uw']

EXIT_SUCCESS, EXIT_LIMIT, EXIT_FAULT, EXIT_EMULATOR = 0, 2, 3, 4


def classify(run: Path, returncode: int) -> tuple[int, str]:
    trace = run / 'trace'
    exit_file = trace / 'exit.txt'
    if exit_file.exists():
        return EXIT_SUCCESS, exit_file.read_text().strip()
    summary = trace / 'summary.txt'
    if summary.exists() and 'fault' in summary.read_text(errors='replace').lower():
        return EXIT_FAULT, 'guest fault (trace/summary.txt)'
    if not summary.exists():
        return EXIT_EMULATOR, f'emulator exited {returncode} without trace output'
    return EXIT_LIMIT, 'time limit'


def kill(run: Path) -> None:
    """DOSBox-X ignores SIGTERM; the shared helper checks the pid's identity and kills it."""
    subprocess.run(['/bin/bash', '-c',
                    '. amiga/env.sh; . "$FSUAE_COMMON"; fsuae_kill_recorded "$1" dosbox-x',
                    'pc_run', str(run / 'dosbox-x.pid')], cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('name')
    parser.add_argument('--time-limit', type=int, default=60, help='emulated seconds')
    parser.add_argument('--deadline', type=int, default=0,
                        help='host seconds before the recorded pid is killed (default: 3x limit + 60)')
    parser.add_argument('--snapshots', default='', help='name@MODULE+HEX[#N],...')
    parser.add_argument('--exit-after', default='', help='snapshot name that ends the run')
    parser.add_argument('--keys', default='',
                        help='MODULE+HEX[#N]=key/mx+N/my-N/mb0..7,... (mouse actions are immediate)')
    parser.add_argument('--key-hold', type=int, default=None)
    parser.add_argument('--bios-ticks', type=int, default=0)
    parser.add_argument('--services', action='store_true',
                        help='log every software INT from module code with entry/return registers')
    parser.add_argument('--retrace', action='store_true',
                        help='record every VGA input status (3DAh) read by module code (trace/retrace.csv)')
    parser.add_argument('--counts', action='store_true',
                        help='write per-byte execution counts (trace/counts-<module>.bin, uint32)')
    parser.add_argument('--opl', action='store_true',
                        help='log every OPL register write with emulated ms (trace/opl.csv)')
    parser.add_argument('--replay-ports', action='store_true',
                        help='record the PIT, 3DAh and DSP status reads by module code, run-length '
                             'coded per service event (trace/replay-ports.csv; host lockstep replays them)')
    parser.add_argument('--rep-chunks', action='store_true',
                        help="record DOSBox-X's slices of every REP at a poll point (trace/rep.csv)")
    parser.add_argument('--polls', type=Path, default=None,
                        help='hardware interrupts only at these poll points (build/gen/poll-points.csv)')
    parser.add_argument('--probes', default='',
                        help='MODULE+HEX:N=name,...: log entry ms and N far-call stack words')
    parser.add_argument('--sound', choices=['sb', 'adlib'], default='sb')
    parser.add_argument('--set', action='append', default=[], help='extra DOSBox-X setting')
    parser.add_argument('--speech', type=int, default=None,
                        help="the run copy's speech device (DATA\\UW.CFG line 2; 0: none, the captions)")
    parser.add_argument('--seed', action='append', default=[], type=Path,
                        help='a pinned save directory placed in C:\\UW before the run (tools/seeds.py)')
    args = parser.parse_args()

    verify_emulator()
    run = new_run('pc', args.name)
    shutil.copytree(pinned_tree(args.sound), run / 'c/UW', copy_function=shutil.copy2)
    seeds.place(args.seed, run / 'c/UW')
    if args.speech is not None:
        cfg = run / 'c/UW/DATA/UW.CFG'
        lines = cfg.read_bytes().split(b'\r\n')
        if not lines[1].endswith(b' speech'):
            raise SystemExit(f'{cfg}: line 2 is not the speech device')
        lines[1] = b' '.join([str(args.speech).encode()] + lines[1].split(b' ')[1:])
        cfg.write_bytes(b'\r\n'.join(lines))
    (run / 'trace').mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith('UW_')}
    env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy', UW_TRACE='1',
               UW_TRACE_DIR=str(run / 'trace'), UW_FIXED_FILE_CLOCK='1',
               UW_BIOS_TICKS=str(args.bios_ticks), UW_SNAPSHOTS=args.snapshots,
               UW_EXIT_AFTER=args.exit_after, UW_KEYS=args.keys)
    if args.retrace:
        env['UW_RETRACE'] = '1'
    if args.services:
        env['UW_SERVICES'] = '1'
    if args.opl:
        env['UW_OPL'] = '1'
    if args.counts:
        env['UW_COUNTS'] = '1'
    if args.probes:
        env['UW_PROBES'] = args.probes
    if args.replay_ports:
        env['UW_REPLAY_PORTS'] = '1'
    if args.rep_chunks:
        env['UW_REP_CHUNKS'] = '1'
    if args.polls is not None:
        env['UW_POLLS'] = str(args.polls.resolve())
    if args.key_hold is not None:
        env['UW_KEY_HOLD'] = str(args.key_hold)
    machine = MACHINE if args.sound == 'sb' else ADLIB_MACHINE
    # No -silent: it removes the Sound Blaster and the OPL whatever the machine says
    # (DOSBox-X sblaster.cpp, opt_silent; MEASURED, docs/drivers.md). No mixer nosound
    # either: under it the card's digitized sound never completes and the introduction
    # waits on it for good (MEASURED, docs/drivers.md). Headless runs stay quiet through
    # the dummy SDL audio driver and no MIDI device instead.
    command = [str(DOSBOX), '-defaultconf', '-nogui', '-nomenu', '-fastlaunch',
               '-time-limit', str(args.time_limit),
               '-set', f'log logfile={run / "dosbox.log"}',
               '-set', f'dosbox captures={run / "capture"}']
    for setting in machine + ['cpu turbo=true', 'midi mididevice=none'] + args.set:
        command += ['-set', setting]
    # Relative to the run directory (DOSBox-X's working directory): the guest sees the same
    # command text in every run and checkout. The shell's reading of a longer host path
    # costs emulated time before the entry, which moved the timer phase (MEASURED: the
    # pins depended on the length of the run's path).
    command += ['-c', 'mount -q c c']
    for line in LAUNCH:
        command += ['-c', line]
    command += ['-c', 'exit']
    (run / 'clock-inputs.json').write_text(json.dumps({
        'dos_date': '1992-04-01', 'basis': 'tools/patches/dosbox-x-uw-date.patch',
        'bios_ticks': args.bios_ticks, 'machine': machine + args.set,
        'speech': args.speech}, indent=2) + '\n')
    deadline = args.deadline or args.time_limit * 3 + 60
    with open(run / 'stdout.txt', 'w') as out:
        proc = subprocess.Popen(command, cwd=run, env=env, stdout=out, stderr=subprocess.STDOUT)
        (run / 'dosbox-x.pid').write_text(f'{proc.pid}\n')
        try:
            returncode = proc.wait(timeout=deadline)
        except BaseException:
            kill(run)
            proc.wait()
            returncode = -1
    status, reason = classify(run, returncode)
    if returncode == -1 and status != EXIT_SUCCESS:
        status, reason = EXIT_EMULATOR, f'host deadline {deadline}s'
    (run / 'result.txt').write_text(f'{status} {reason}\n')
    print(f'{args.name}: {reason}')
    return status


if __name__ == '__main__':
    sys.exit(main())
