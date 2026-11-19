#!/usr/bin/env python3
"""The seed gate's plant: a kept save that differs from its pins must stop the milestone.

Runs m08-load (which loads m07-save's SAVE1) against a copy of manifest/milestones.sha256
whose m07-save/SAVE1/PLAYER.DAT digest has one hex digit changed, and against the true
pins (which must pass, so the failure is the plant's). The kept save is not touched.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
pins = (ROOT / 'manifest/milestones.sha256').read_text()
line = next(l for l in pins.splitlines() if l.endswith('  m07-save/SAVE1/PLAYER.DAT'))
planted = pins.replace(line, ('0' if line[0] != '0' else '1') + line[1:])
with tempfile.NamedTemporaryFile('w', suffix='.sha256', dir=ROOT / 'tmp', delete=False) as f:
    f.write(planted)
cmd = [sys.executable, str(ROOT / 'tools/reference.py'), 'm08-load']
good = subprocess.run(cmd, capture_output=True, text=True)
bad = subprocess.run(cmd + ['--pins', f.name], capture_output=True, text=True)
Path(f.name).unlink()
print(good.stdout, bad.stdout)
ok = (good.returncode == 0 and bad.returncode != 0
      and 'ref/saves/m07-save/SAVE1 differs from its pins' in bad.stdout)
print('SABOTAGE PASS: changed seed caught' if ok else 'MISSED: changed seed')
sys.exit(0 if ok else 1)
