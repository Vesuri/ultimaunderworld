#!/usr/bin/env python3
"""make inspect's plants: one flipped byte must fail and name what it hit.

Copies the four pinned images into a scratch directory under tmp/, then for each plant
flips one byte on a fresh copy and runs tools/dos_inspect.py --disks on it:
- inside UW.LZH's compressed UW.EXE (disk 2): fails naming UW.LZH:UW.EXE;
- inside INSTALL.EXE (disk 1, not an archive): fails naming disk1/INSTALL.EXE.
The unplanted copy must pass first, so a failure is the plant's.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import dos_inspect  # noqa: E402

PLANTS = [('disk2.img', 'UW.LZH', 100_000, 'UW.LZH:UW.EXE'),
          ('disk1.img', 'INSTALL.EXE', 1_000, 'disk1/INSTALL.EXE')]


def inspect(disks):
    return subprocess.run([sys.executable, str(ROOT / 'tools/dos_inspect.py'), '--disks', str(disks),
                           '--no-census'], capture_output=True, text=True)


def main():
    scratch = Path(tempfile.mkdtemp(prefix='inspect-plant-', dir=ROOT / 'tmp'))
    failed = False
    try:
        for image in dos_inspect.IMAGES:
            shutil.copyfile(dos_inspect.DISKS / image, scratch / image)
        if inspect(scratch).returncode:
            raise SystemExit('the unplanted copy fails; nothing to compare against')
        for image, name, offset, expect in PLANTS:
            path = scratch / image
            raw = bytearray(path.read_bytes())
            original = bytes(raw)
            fat = dos_inspect.Fat12(original)
            for start, n in fat.extents(name):   # file offset -> image offset
                if offset < n:
                    raw[start + offset] ^= 0x01
                    break
                offset -= n
            path.write_bytes(raw)
            result = inspect(scratch)
            path.write_bytes(original)
            ok = result.returncode != 0 and f'  {expect}:' in result.stderr
            print('caught' if ok else 'MISSED', expect, '->', result.stderr.strip().splitlines()[1:3])
            failed |= not ok
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if failed:
        sys.exit(1)
    print(f'SABOTAGE PASS: {len(PLANTS)} plants caught')


if __name__ == '__main__':
    main()
