#!/usr/bin/env python3
"""A game saved and loaded under WHDLoad (S12's release matrix: preserved saves; the
role of X-Wing's tools/test_save_exit.py, through tools/test_whdload.py --mode script).

    python3 tools/test_whdload_save.py [--sabotage]

The data drawer is the pinned install (tmp/dos/installed/UW) with SAVE0 to SAVE4 made,
as release/Install makes them: WHDLoad's file system cannot create a directory, and the
game makes them when it first needs them (docs/whdload.md). Two runs of the stripped
diagnostic image (make amiga-diag) under KeysTest.slave, at the emulator's top speed:
  1. save: m03-m05's route into the first level (the production image's y moves
     doubled), then m06's options icon and m07's Save Game, slot I, described "one".
     Pass: data/SAVE1 holds the four files m07 writes, DESC and BGLOBALS.DAT equal to the
     reference's (manifest/milestones.sha256; LEV.ARK and PLAYER.DAT hold this run's
     character, not the reference's).
  2. load: that SAVE1 in a fresh drawer, m08's Journey Onward and slot I. Pass: FILELOG
     shows SAVE1/PLAYER.DAT and SAVE1/LEV.ARK read, then DATA/PANELS.GR (the 3D view's
     panels) after them.
--sabotage: the save run in a drawer without the save directories must fail (the game's
directory creation is refused and the runtime stops before the main menu).
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLED = ROOT / 'tmp/dos/installed/UW'
TOOL = ROOT / 'tools/test_whdload.py'
LEVEL = ('uOPSCR.BYT:esc,d300:my+36,d10:lmb*30,fCHARGEN.BYT,d300:mx+280,d10:my-28,d10:lmb*30,'
         'd300:my+40,d10:lmb*30,d300:my-160,d10:lmb*30,d300:my+120,d10:lmb*30,d300:my-20,d10:lmb*30,'
         'd300:my+20,d10:lmb*30,d300:my-154,d10:lmb*30,d300:my+154,d10:lmb*30,'
         'd300:a,d30:v,d30:a,d30:t,d30:a,d30:r,d50:enter,d300:lmb*30')
SAVE = LEVEL + ',d1000:mx-440,d10:my-166,d10:lmb*30,d300:lmb*30,d300:my+32,d10:lmb*30,d300:o,d30:n,d30:e,d30:enter'
LOAD = 'uOPSCR.BYT:esc,d300:my+116,d10:lmb*30,d300:mx+130,d10:my-100,d10:lmb*30,d1500:d*200'
SAVED = ('BGLOBALS.DAT', 'DESC', 'LEV.ARK', 'PLAYER.DAT')


def reference(name):
    for line in (ROOT / 'manifest/milestones.sha256').read_text().splitlines():
        digest, path = line.split(None, 1)
        if path == f'm07-save/SAVE1/{name}':
            return digest
    raise SystemExit(f'no m07-save/SAVE1/{name} in manifest/milestones.sha256')


def drawer(base, dirs=True):
    data = base / 'data'
    shutil.copytree(INSTALLED, data)
    for f in (data, *data.rglob('*')):
        f.chmod(0o644 if f.is_file() else 0o755)
    if dirs:
        for n in range(5):
            (data / f'SAVE{n}').mkdir()
    return data


def run(keys, data, ticks, *extra):
    r = subprocess.run([sys.executable, str(TOOL), '--mode', 'script', '--keys', keys, '--data', str(data),
                        '--expect', 'timeout', '--ticks', str(ticks), '--max-speed', '--seconds', '1800', *extra],
                       capture_output=True, text=True)
    print(*[l for l in r.stdout.splitlines() if not l.startswith(('$', '   '))][-14:], sep='\n')
    return r


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sabotage', action='store_true')
    args = p.parse_args()
    (ROOT / 'tmp').mkdir(exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix='whdload-save-', dir=ROOT / 'tmp'))
    checks = [f'--expect-file=SAVE1/{n}={reference(n)}' for n in ('DESC', 'BGLOBALS.DAT')]
    if args.sabotage:
        r = run(SAVE, drawer(base / 'save', dirs=False), 14000, *checks)
        shutil.rmtree(base)
        if r.returncode == 0:
            raise SystemExit('MISSED: the save passed in a drawer without the save directories')
        print('SABOTAGE PASS: no save without the save directories')
        return
    saves = base / 'saves'
    r = run(SAVE, drawer(base / 'save'), 14000, *checks, '--saves-out', str(saves))
    if r.returncode:
        raise SystemExit(f'FAIL: save ({base})')
    missing = [n for n in SAVED if not (saves / 'SAVE1' / n).is_file()]
    if missing:
        raise SystemExit(f'FAIL: SAVE1 lacks {missing} ({base})')
    data = drawer(base / 'load')
    for n in SAVED:
        shutil.copyfile(saves / 'SAVE1' / n, data / 'SAVE1' / n)
    r = run(LOAD, data, 9000, '--expect-read', 'SAVE1/PLAYER.DAT', '--expect-read', 'SAVE1/LEV.ARK', '--keep')
    fixture = re.search(r'Fixture: (\S.*)', r.stdout)
    if r.returncode or not fixture:
        raise SystemExit(f'FAIL: load ({base})')
    log = (Path(fixture[1]) / 'game/.whdl_log').read_text(errors='replace').splitlines()
    player = max(i for i, l in enumerate(log) if 'name=SAVE1/PLAYER.DAT' in l and '[Read' in l)
    if not any('name=DATA/PANELS.GR' in l for l in log[player:]):
        raise SystemExit(f'FAIL: no 3D view after the load ({fixture[1]})')
    print('the 3D view after the load: DATA/PANELS.GR read after SAVE1/PLAYER.DAT')
    shutil.rmtree(fixture[1])
    shutil.rmtree(base)
    print('PASS: saved and loaded under WHDLoad')


if __name__ == '__main__':
    main()
