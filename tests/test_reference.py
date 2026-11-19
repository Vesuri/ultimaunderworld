#!/usr/bin/env python3
"""tools/reference.py's plant: one changed pin must fail the milestone, naming the part.

Runs m01-title against a copy of manifest/milestones.sha256 whose m01-title/ram digest
has one hex digit changed, and against the true pins (which must pass, so the failure
is the plant's).
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
pins = (ROOT / 'manifest/milestones.sha256').read_text()
line = next(l for l in pins.splitlines() if l.endswith('  m01-title/ram'))
planted = pins.replace(line, ('0' if line[0] != '0' else '1') + line[1:])
with tempfile.NamedTemporaryFile('w', suffix='.sha256', dir=ROOT / 'tmp', delete=False) as f:
    f.write(planted)
cmd = [sys.executable, str(ROOT / 'tools/reference.py'), 'm01-title']
good = subprocess.run(cmd, capture_output=True, text=True)
bad = subprocess.run(cmd + ['--pins', f.name], capture_output=True, text=True)
Path(f.name).unlink()
print(good.stdout, bad.stdout)
ok = good.returncode == 0 and bad.returncode != 0 and 'ram differs from its pin' in bad.stdout
print('SABOTAGE PASS: changed pin caught' if ok else 'MISSED: changed pin')
sys.exit(0 if ok else 1)
