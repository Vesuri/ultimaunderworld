#!/usr/bin/env python3
"""The scripted install's negative control: with disk 3 missing it must not pass.

Disk 4 stands in A: where disk 3 belongs. Origin's installer checks the label and asks
for disk 3 again, so the script must stop waiting for the disk 4 prompt, the screen must
show the disk 3 prompt, and nothing is kept. 400 s emulated: a good install finishes at
about 298 s (INSTALL PASS's figure).
"""
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent

name = 'install-nodisk3-' + time.strftime('%Y%m%d-%H%M%S')
result = subprocess.run([sys.executable, str(ROOT / 'tools/dos_reference.py'), 'install', '--name', name,
                         '--images', 'disk1.img,disk2.img,disk4.img,disk4.img', '--limit-ms', '400000'],
                        capture_output=True, text=True)
screen = (ROOT / 'ref/dosbox/runs' / name / 'screen.log').read_text(errors='replace')
last = screen[screen.rfind('\n@'):]
ok = (result.returncode != 0 and 'SCRIPT NOT DONE' in result.stderr and 'Please insert Disk 4' in result.stderr
      and 'Please insert Disk 3' in last and 'INSTALL PASS' not in result.stdout)
print(result.stdout + result.stderr)
print('SABOTAGE PASS: missing disk 3 caught' if ok else 'MISSED: missing disk 3')
sys.exit(0 if ok else 1)
