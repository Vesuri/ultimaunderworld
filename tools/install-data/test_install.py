#!/usr/bin/env python3
# Adapted from Wing Commander 2 tools/install-data/test_install.py at bd4f356 (manifest/references.tsv).
"""Host test of UltimaUnderworldInstallData against the original installer's tree, and its plants.

    python3 tools/install-data/test_install.py build/install-data/UltimaUnderworldInstallData
    python3 tools/install-data/test_install.py --sabotage HELPER PLANT_HELPER

Local inputs (never committed):
  UW_IMAGES     disk1.img..disk4.img (tmp/dos/disks, make dos-disks)
  UW_INSTALLED  the original installer's tree (tmp/dos/installed/UW, make dos-install),
                itself held to manifest/dos-installed.sha256 here
The copied-files source is made here from the images by tools/dos_inspect.py's own FAT12
reader, not the helper's.

Cases: images and files install byte-identical to UW_INSTALLED but for DATA/UW.CFG's
speech device, which is none (CONFIG; compared byte by byte here, not by the helper's own
hashes); refusals of an existing destination, a damaged
disk file, a missing file and a missing image, each leaving no destination behind.

--sabotage: the plants of the member gates. PLANT_HELPER is the plant build
(INSTALL_PLANT_NO_SHA: its SHA-256 gates off), so the LHA gates must refuse alone: a
member's header CRC-16 changed (its header checksum kept valid), a byte of a stored
-lh0- member's data flipped (only its CRC-16 can see it), an -lh5- stream damaged, a
bad header checksum and an unknown method. The control is the plant build installing
the clean files to the same tree; the normal helper refuses every planted source too.
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from dos_inspect import Fat12, lha_headers  # noqa: E402

IMAGES = Path(os.environ.get('UW_IMAGES', ROOT / 'tmp/dos/disks'))
INSTALLED = Path(os.environ.get('UW_INSTALLED', ROOT / 'tmp/dos/installed/UW'))
FILES = 297
# DATA/UW.CFG as the helper writes it: the original's for the reference answers with the
# speech device 0 (none) for its 1 (the Sound Blaster).
CONFIG_NAME = 'DATA/UW.CFG'
CONFIG = b'3 -1 -1 -1 sound\r\n0 -1 -1 -1 speech\r\n0 cuts\r\n'


def expected(name, path):
    """The bytes the helper installs for the installed tree's file NAME at PATH."""
    if name == CONFIG_NAME:
        original = path.read_bytes()
        assert original == CONFIG.replace(b'\n0 -1', b'\n1 -1'), 'the original UW.CFG changed'
        return CONFIG
    return path.read_bytes()


def run(helper, source, dest):
    p = subprocess.run([str(helper), str(source), str(dest)], capture_output=True, text=True, timeout=900)
    return p.returncode, p.stdout


def tree(d):
    return {str(p.relative_to(d)).upper(): p for p in sorted(Path(d).rglob('*')) if p.is_file()}


def pinned():
    out = {}
    for line in (ROOT / 'manifest/dos-installed.sha256').read_text().splitlines():
        digest, name = line.split('  ', 1)
        out[name.upper()] = digest
    return out


def same_as_installed(dest):
    got, want = tree(dest), tree(INSTALLED)
    if set(got) != set(want):
        return f'files differ: {sorted(set(got) ^ set(want))[:5]}'
    for k in want:
        if got[k].read_bytes() != expected(k, want[k]):
            return f'{k} differs'
    return None


def disk_files(target):
    """The 53 files of the four images, copied into one drawer (upper-case names)."""
    target.mkdir()
    for n in range(1, 5):
        fat = Fat12((IMAGES / f'disk{n}.img').read_bytes())
        for name in fat.files:
            (target / name).write_bytes(fat.read(name))
    return target


def member(files, archive, method):
    """(header offset, data offset, header size, name) of the first member of METHOD."""
    data = (files / archive).read_bytes()
    pos = 0
    for name, m, packed, size, crc, end in lha_headers(data, archive):
        if m == method:
            return pos, end, data[pos] + 2, name, packed
        pos = end + packed
    raise SystemExit(f'no {method} member in {archive}')


def checksum(data, pos):
    data[pos + 1] = sum(data[pos + 2:pos + data[pos] + 2]) & 0xFF


def main():
    sabotage = sys.argv[1] == '--sabotage'
    helper = Path(sys.argv[2 if sabotage else 1]).resolve()
    for need in (IMAGES, INSTALLED):
        if not need.is_dir():
            sys.exit(f'missing local input {need}: run make dos-disks and make dos-install')
    pins = pinned()
    want = tree(INSTALLED)
    assert len(want) == FILES and all(hashlib.sha256(p.read_bytes()).hexdigest() == pins[k]
                                      for k, p in want.items()), 'UW_INSTALLED is not the pinned tree'
    fails = 0
    (ROOT / 'tmp').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='install-data-', dir=ROOT / 'tmp') as t:
        t = Path(t)

        def case(name, ok):
            nonlocal fails
            print(f'{"ok  " if ok is True else "FAIL"} {name}' + ('' if ok is True else f': {ok}'), flush=True)
            fails += ok is not True

        files = disk_files(t / 'files')
        if sabotage:
            sabotage_cases(case, helper, Path(sys.argv[3]).resolve(), files, t)
        else:
            for name, source in (('images', IMAGES), ('files', files)):
                dest = t / ('out-' + name)
                rc, out = run(helper, source, dest)
                diff = same_as_installed(dest) if rc == 0 else out
                case(f'install from {name}', diff is None or f'rc={rc} {diff}')
            rc, _ = run(helper, files, t / 'files-out')
            rc, _ = run(helper, files, t / 'files-out')
            case('existing destination refused', rc == 20 and same_as_installed(t / 'files-out') is None or f'rc={rc}')

            damaged = t / 'damaged'
            shutil.copytree(files, damaged)
            b = bytearray((damaged / 'DATA2.LZH').read_bytes())
            b[len(b) // 2] ^= 1
            (damaged / 'DATA2.LZH').write_bytes(b)
            rc, out = run(helper, damaged, t / 'd1')
            case('damaged disk file refused', (rc == 20 and not (t / 'd1').exists() and 'DATA2.LZH' in out) or f'rc={rc} {out}')
            (damaged / 'DATA2.LZH').unlink()
            rc, out = run(helper, damaged, t / 'd2')
            case('missing disk file refused', (rc == 20 and not (t / 'd2').exists() and 'DATA2.LZH' in out) or f'rc={rc}')

            partial = t / 'partial'
            partial.mkdir()
            for n in range(1, 4):
                os.symlink(IMAGES / f'disk{n}.img', partial / f'disk{n}.img')
            rc, _ = run(helper, partial, t / 'd3')
            case('missing image refused', (rc == 20 and not (t / 'd3').exists()) or f'rc={rc}')
            os.symlink(IMAGES / 'disk3.img', partial / 'disk4.img')
            rc, _ = run(helper, partial, t / 'd4')
            case('disk 3 as disk 4 refused', (rc == 20 and not (t / 'd4').exists()) or f'rc={rc}')
    print('INSTALL_TEST_OK' if not fails else f'{fails} failed')
    sys.exit(1 if fails else 0)


def sabotage_cases(case, helper, plant, files, t):
    rc, out = run(plant, files, t / 'control')
    diff = same_as_installed(t / 'control') if rc == 0 else out
    case('control: the plant build installs the clean files', diff is None or f'rc={rc} {diff}')

    def planted(label, archive, edit, expect):
        src = t / label
        shutil.copytree(files, src)
        data = bytearray((src / archive).read_bytes())
        edit(data)
        (src / archive).write_bytes(data)
        rc, out = run(plant, src, t / (label + '-out'))
        case(f'{label}: the plant build refuses it ({expect})',
             (rc == 20 and expect in out and not (t / (label + '-out')).exists()) or f'rc={rc} {out[-300:]}')
        rc, out = run(helper, src, t / (label + '-full'))
        case(f'{label}: the helper refuses it',
             (rc == 20 and not (t / (label + '-full')).exists()) or f'rc={rc} {out[-300:]}')

    # 1. The CRC-16 field of an -lh5- member's header, its header checksum made valid again.
    pos, end, hsize, name, _ = member(files, 'DATA2.LZH', '-lh5-')

    def bad_crc(d):
        n = d[pos + 21]
        crc = struct.unpack_from('<H', d, pos + 22 + n)[0] ^ 0x0101
        struct.pack_into('<H', d, pos + 22 + n, crc)
        checksum(d, pos)
    planted('bad-crc16', 'DATA2.LZH', bad_crc, 'CRC-16 does not match')

    # 2. A byte of a stored member's data: no decoder runs, only the CRC-16 sees it.
    pos0, end0, _, name0, packed0 = member(files, 'DATA1.LZH', '-lh0-')

    def stored(d):
        d[end0 + packed0 // 2] ^= 0x40
    planted('lh0-byte', 'DATA1.LZH', stored, 'CRC-16 does not match')

    # 3. A byte late in an -lh5- stream: refused by the decoder or by the CRC-16.
    _, end5, _, _, packed5 = member(files, 'UW.LZH', '-lh5-')

    def stream(d):
        d[end5 + packed5 - 200] ^= 0x10
    planted('lh5-stream', 'UW.LZH', stream, 'UW.EXE')

    # 4. The header checksum itself.
    def header(d):
        d[pos + 1] ^= 0xFF
    planted('header-checksum', 'DATA2.LZH', header, 'header checksum is bad')

    # 5. A method the helper does not take (-lh6-), checksum valid.
    def method(d):
        d[pos + 5] = ord('6')
        checksum(d, pos)
    planted('method', 'DATA2.LZH', method, 'method not taken')


if __name__ == '__main__':
    main()
