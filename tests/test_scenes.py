#!/usr/bin/env python3
"""tools/scenes.py's plants: a moved pose, a changed frame and a dead player must each fail.

One invocation of tools/reference.py runs m01-title (a frame row) and m05-level1 (a pose
row) against the true scene table and pins (the control, which must pass), then:
- the same runs re-recorded (--print-manifest, which accepts any pins) against a scene
  table whose m05-level1 x is one tile off: must fail, naming the place;
- the same with a pin manifest whose m01-title/vram digest has one hex digit changed:
  must fail on the frame, which a re-record holds to its pin;
- m05-level1's last snapshot with the player's hit points (tools/uw_state.py) set to 0,
  through scenes.check directly: must name the dead player.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import reference  # noqa: E402
import scenes  # noqa: E402
import uw_state  # noqa: E402

NAMES = ['m01-title', 'm05-level1']
BASE = 'scenes-' + uuid.uuid4().hex[:6]


def call(*extra):
    r = subprocess.run([sys.executable, str(ROOT / 'tools/reference.py'), *NAMES, *extra],
                       capture_output=True, text=True)
    print(r.stdout[-1500:])
    return r


def temp(text, suffix):
    with tempfile.NamedTemporaryFile('w', suffix=suffix, dir=ROOT / 'tmp', delete=False) as f:
        f.write(text)
    return Path(f.name)


good = call('--name', BASE + '-good')
table = scenes.TABLE.read_text()
row = next(l for l in table.splitlines() if l.startswith('m05-level1,'))
f = row.split(',')
f[2] = f'{float(f[2]) + 1:.2f}'
moved = temp(table.replace(row, ','.join(f)), '.csv')
pins = reference.PINS.read_text()
line = next(l for l in pins.splitlines() if l.endswith('  m01-title/vram'))
changed = temp(pins.replace(line, ('0' if line[0] != '0' else '1') + line[1:]), '.sha256')
try:
    bad_pose = call('--print-manifest', '--scenes', str(moved), '--name', BASE + '-moved')
    bad_frame = call('--print-manifest', '--pins', str(changed), '--name', BASE + '-frame')
finally:
    moved.unlink()
    changed.unlink()

rows = {r['name']: r for r in __import__('csv').DictReader(reference.TABLE.open())}
last = len(rows['m05-level1']['snapshots'].split()) - 1
snap = ROOT / f'ref/dosbox/runs/{BASE}-good-m05-level1/trace/snap-m05-level1-{last}'
ram = bytearray((snap / 'ram.bin').read_bytes())
ds = reference.dgroup(snap.parent)
live = scenes.check(scenes.load()['m05-level1'], bytes(ram), ds, None, None)
ram[uw_state.record(uw_state.tile_map(bytes(ram)), uw_state.PLAYER) + 8] = 0
dead = scenes.check(scenes.load()['m05-level1'], bytes(ram), ds, None, None)
print('live:', live, 'dead:', dead)

checks = {
    'control passes': good.returncode == 0 and not live,
    'moved pose caught': bad_pose.returncode != 0 and 'm05-level1' in bad_pose.stdout
    and 'tiles from' in bad_pose.stdout,
    'changed frame caught': bad_frame.returncode != 0 and 'the frame differs from its VRAM pin' in bad_frame.stdout,
    'dead player caught': 'scene: the player is dead' in dead,
}
for k, v in checks.items():
    print(('ok     ' if v else 'MISSED ') + k)
ok = all(checks.values())
print('SABOTAGE PASS: scene plants caught' if ok else 'MISSED: a scene plant')
sys.exit(0 if ok else 1)
