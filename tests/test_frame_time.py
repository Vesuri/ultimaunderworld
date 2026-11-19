#!/usr/bin/env python3
"""tools/frame_time.py's plant: a frame marker that never runs in the 3D view must fail.

UW.EXE+646C copies rectangles to VRAM in the title and the menus but not in the 3D view
(MEASURED: its last call is in the first 9 s). With it as the marker the run reaches the
3D view and waits for frames that never come, so frame_time.py must report FAIL, not a
measurement. The true marker on the same short run must pass, so the failure is the
plant's.
"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
cmd = [sys.executable, str(ROOT / 'tools/frame_time.py'), '--cycles', '12000', '--actions', 'turn',
       '--frames', '20', '--skip', '5', '--time-limit', '90']
good = subprocess.run(cmd, capture_output=True, text=True)
bad = subprocess.run(cmd + ['--marker', 'UW.EXE+646c'], capture_output=True, text=True)
print(good.stdout, bad.stdout)
ok = (good.returncode == 0 and 'FRAME TIME PASS' in good.stdout
      and bad.returncode != 0 and 'FAIL run status 2' in bad.stdout)
print('SABOTAGE PASS: a marker outside the 3D view caught' if ok else 'MISSED: wrong frame marker')
sys.exit(0 if ok else 1)
