#!/usr/bin/env python3
"""The DOSBox-X tree check (tools/dosbox_x.py verify) passes, and fails on each plant.

Plain run: verify() passes on the built tree. --sabotage plants, one at a time, restoring
content and mtime after each: an edit to a file the patch series touches, a patched file
newer than the binary, and an edit to a tracked file the series does not touch. Each must
fail with its own named error, and verify() must pass again afterwards.
"""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import dosbox_x  # noqa: E402

PATCHED = 'src/misc/uw_script.cpp'
UNPATCHED = 'README.md'


def append_newline(path):
    path.write_bytes(path.read_bytes() + b'\n')


def plant(path, change):
    """Apply change(path), return verify()'s error or None, then restore bytes and times."""
    path = dosbox_x.SOURCE / path
    data, stat = path.read_bytes(), path.stat()
    try:
        change(path)
        dosbox_x.verify()
        return None
    except ValueError as e:
        return str(e)
    finally:
        path.write_bytes(data)
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def main():
    dosbox_x.verify()
    if '--sabotage' not in sys.argv:
        print('TREE PASS')
        return
    binary = dosbox_x.DOSBOX.stat().st_mtime
    plants = [
        ('edit to a patched file', PATCHED,
         lambda p: (append_newline(p), os.utime(p, (binary - 10, binary - 10))),
         'DIFFERS FROM THE PATCH SERIES'),
        ('patched file newer than the binary', PATCHED,
         lambda p: os.utime(p, (binary + 10, binary + 10)), 'OLDER THAN ITS SOURCE'),
        ('edit to an unpatched tracked file', UNPATCHED,
         append_newline, 'UNEXPECTED CHANGES'),
    ]
    failed = False
    for what, path, change, expect in plants:
        error = plant(path, change)
        ok = error is not None and expect in error
        print(('caught' if ok else 'MISSED'), what, '->', error)
        failed |= not ok
    dosbox_x.verify()
    if failed:
        sys.exit(1)
    print(f'SABOTAGE PASS: {len(plants)} plants caught, tree restored')


if __name__ == '__main__':
    main()
