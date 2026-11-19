#!/usr/bin/env python3
"""The image proof's plants: a flipped byte of a VROOMM overlay in the buffer, and one of
the root, must each fail the proof and be named by module and offset.

Runs m08-load (overlays moved and brought back from VROOMM's EMS cache, MEASURED in its
vroomm.csv), then proves its last snapshot as it is (must pass, so the failures are the
plants') and with one RAM byte flipped: in the first overlay row (module offset past the
root image) and in the root's first row, the first byte that equals the model with no CPU
writer.
"""
import csv
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import load_image  # noqa: E402
import uw_model  # noqa: E402

name = 'image-proof-' + uuid.uuid4().hex[:8]
run = subprocess.run([sys.executable, str(ROOT / 'tools/reference.py'), '--name', name, 'm08-load'],
                     capture_output=True, text=True)
print(run.stdout)
snap = ROOT / f'ref/dosbox/runs/{name}-m08-load/trace/snap-m08-load-1'
root_bytes = len(uw_model.root_image(0, snap.parent.parent / 'c/UW'))
with (snap / 'residency.csv').open() as f:
    rows = list(csv.DictReader(f))
regs = dict(kv.split('=') for kv in (snap / 'regs.txt').read_text().split())
ram = (snap / 'ram.bin').read_bytes()
want = load_image.Expected(snap.parent.parent / 'c/UW', int(regs['load_seg'], 16), {r['module'] for r in rows})
written = set()
with (snap / 'writes.csv').open() as f:
    for w in csv.DictReader(f):
        written.update(range(int(w['first_linear'], 16), int(w['last_linear'], 16) + 1))


def target(row):
    """The first byte of a row that equals the model with no CPU writer, outside the row's
    last paragraph (which may hold bytes outside the module)."""
    lo, off = int(row['first_para'], 16) * 16, int(row['module_offset'], 16)
    for k in range(16 * (int(row['last_para'], 16) - int(row['first_para'], 16))):
        if lo + k not in written and want.byte('UW.EXE', off + k) == ram[lo + k]:
            return lo + k, off + k
    raise SystemExit(f'no plant target in {row}')


overlay = next(r for r in rows if r['module'] == 'UW.EXE' and int(r['module_offset'], 16) >= root_bytes
               and int(r['last_para'], 16) > int(r['first_para'], 16))
root = next(r for r in rows if r['module'] == 'UW.EXE' and int(r['module_offset'], 16) == 0)
ok, _ = load_image.prove(snap)
results = [ok and run.returncode == 0]
for r in (overlay, root):
    linear, off = target(r)
    planted, lines = load_image.prove(snap, plant=linear)
    named = any(f'UW.EXE+{off:05X}' in l for l in lines if 'unexplained' in l)
    print(f'plant at {linear:06X} (UW.EXE+{off:05X}): {"FAIL" if not planted else "pass"}, named={named}')
    results.append(not planted and named)
print('SABOTAGE PASS: flipped overlay and root bytes caught' if all(results) else 'MISSED: image proof plant')
sys.exit(0 if all(results) else 1)
