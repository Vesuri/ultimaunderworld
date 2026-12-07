#!/usr/bin/env python3
"""The seed gate's plants: a kept save that differs from its pins must stop the milestone.

Runs m08-load (which loads m07-save's SAVE1) against a copy of manifest/milestones.sha256
whose m07-save/SAVE1/PLAYER.DAT digest has one hex digit changed, and m46-owner-load (the
owner's slot II) against a copy of manifest/owner-saves.sha256 changed the same way; each
also against the true pins (which must pass, so the failure is the plant's). The kept
saves are not touched.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
def planted(manifest: Path, key: str, flag: str, milestone: str, kept: str) -> bool:
    pins = manifest.read_text()
    line = next(l for l in pins.splitlines() if l.endswith('  ' + key))
    with tempfile.NamedTemporaryFile('w', suffix='.sha256', dir=ROOT / 'tmp', delete=False) as f:
        f.write(pins.replace(line, ('0' if line[0] != '0' else '1') + line[1:]))
    cmd = [sys.executable, str(ROOT / 'tools/reference.py'), milestone]
    good = subprocess.run(cmd, capture_output=True, text=True)
    bad = subprocess.run(cmd + [flag, f.name], capture_output=True, text=True)
    Path(f.name).unlink()
    print(good.stdout, bad.stdout)
    return (good.returncode == 0 and bad.returncode != 0
            and f'{kept} differs from its pins' in bad.stdout)


ok = planted(ROOT / 'manifest/milestones.sha256', 'm07-save/SAVE1/PLAYER.DAT', '--pins',
             'm08-load', 'ref/saves/m07-save/SAVE1')
owner = planted(ROOT / 'manifest/owner-saves.sha256', 'owner-past-locked-door/SAVE2/PLAYER.DAT',
                '--owner-pins', 'm46-owner-load', 'ref/saves/owner-past-locked-door/SAVE2')
print('SABOTAGE PASS: changed seed caught' if ok else 'MISSED: changed seed')
print('SABOTAGE PASS: changed owner seed caught' if owner else 'MISSED: changed owner seed')
sys.exit(0 if ok and owner else 1)
