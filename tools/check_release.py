#!/usr/bin/env python3
# Adapted from X-Wing tools/check_release.py at 871ea0a, with Wing Commander 2's at bd4f356 (manifest/references.tsv).
"""Audit the exact minimal LHA release, its checksums and its members.

    python3 tools/check_release.py dist/UltimaUnderworld-$(cat VERSION)-alpha.lha [--exe amiga/out/Uw-release.exe]

Every member is decoded independently with Lhasa (`lha pq`) and must equal its build
output. No member may equal an original (package_release.py's lists) or hold any 64-byte
block (more than 8 distinct bytes) of the installed DOS tree (tmp/dos/installed/UW, all
297 files: the Sound Blaster tree the release's helper writes, UW.EXE among them) or of
the four floppy images (tmp/dos/disks), forward or byte-reversed (guest RAM order), at
any offset. Then the HUNK and icon magics, the version strings, the alpha label, the
ReadMe's sections (and no speed figure), the slave header and the member names.
"""
import argparse
import hashlib
import os
import re
import struct
import subprocess
from pathlib import Path
from package_release import ORIGINAL_HASHES, PREFIX, ROOT, archive_name, crc16, members

DATE = '01.12.2026'
STAMP = (((2026 - 1980) << 9) | (12 << 5) | 1) << 16
INSTALL = Path(os.environ.get('UW_INSTALLED', ROOT / 'tmp/dos/installed/UW'))
IMAGES = Path(os.environ.get('UW_IMAGES', ROOT / 'tmp/dos/disks'))
CHIP, EXP = 0xC0000, 0x700000 + 0x80000     # the slave's BaseMem; ExpMem: game plus Kickstart
SIZE = 64
# Each executable's $VER name: the game's is its title.
EXECUTABLES = {'UltimaUnderworld': 'Ultima Underworld', 'UltimaUnderworld.slave': 'UltimaUnderworld.slave',
               'UltimaUnderworldInstallData': 'UltimaUnderworldInstallData'}
# The original's file kinds (docs/source-inventory.md): never a member's name.
ORIGINAL_SUFFIXES = ('.exe', '.lzh', '.img', '.ima', '.7z', '.cfg', '.dat', '.ark', '.gr', '.tr', '.pak', '.byt',
                     '.cmb', '.xmi', '.adv', '.voc', '.ad', '.mt', '.olb', '.doc', '.anm', '.bit', '.ovl')


def original_blocks():
    files = sorted(p for p in INSTALL.rglob('*') if p.is_file())
    files += sorted(IMAGES.glob('disk[1-4].img'))
    assert len(files) == 301, f'expected the 297 installed files and 4 images, found {len(files)}'
    out = set()
    for p in files:
        d = p.read_bytes()
        for a in range(0, len(d) - SIZE + 1, SIZE):
            b = d[a:a + SIZE]
            if len(set(b)) > 8:
                out.update((b, b[::-1]))
    assert len(out) > 200000, 'original blocks missing'
    return out


def contains_block(data, blocks):
    # Any aligned original block occurs whole in data, so slide by one over data.
    return next((i for i in range(len(data) - SIZE + 1) if data[i:i + SIZE] in blocks), None)


def decode(archive, expected):
    raw = archive.read_bytes()
    pos, payloads = 0, {}
    while pos < len(raw) and raw[pos]:
        size = raw[pos]
        header = raw[pos + 2:pos + 2 + size]
        assert len(header) == size and sum(header) & 255 == raw[pos + 1], 'bad header checksum'
        assert header[:5] == b'-lh5-' and header[18] == 0, 'expected level-zero LH5'
        packed, unpacked = struct.unpack_from('<II', header, 5)
        assert struct.unpack_from('<I', header, 13)[0] == STAMP, 'wrong release date'
        n = header[19]
        assert size == 22 + n
        archive_name_ = header[20:20 + n].decode('ascii').replace('\\', '/')
        if archive_name_ == PREFIX + '.info':
            name = '@drawer'
        else:
            assert archive_name_.startswith(PREFIX + '/'), 'wrong installation drawer'
            name = archive_name_[len(PREFIX) + 1:]
        assert name in set(expected) | {'@drawer'} and name not in payloads, 'unexpected or duplicate file: ' + name
        pos += size + 2
        assert len(raw[pos:pos + packed]) == packed, 'truncated payload'
        data = subprocess.run(['lha', 'pq', str(archive.resolve()), archive_name_],
                              check=True, capture_output=True).stdout
        assert len(data) == unpacked and crc16(data) == struct.unpack_from('<H', header, 20 + n)[0], 'bad payload CRC'
        payloads[name] = data
        pos += packed
    assert raw[pos:] == b'\0' and set(payloads) == set(expected) | {'@drawer'}, 'wrong archive contents'
    return payloads


def check(archive, exe, blocks=None):
    expected = members(exe)
    version = (ROOT / 'VERSION').read_text().strip()
    assert archive.name == archive_name(version), f'archive name: {archive.name} is not {archive_name(version)}'
    payloads = decode(archive, expected)
    for name, data in expected.items():
        assert payloads[name] == data, 'member differs from build output: ' + name
    blocks = original_blocks() if blocks is None else blocks
    for name, data in payloads.items():
        assert hashlib.sha256(data).hexdigest() not in ORIGINAL_HASHES, 'original file: ' + name
        at = contains_block(data, blocks)
        assert at is None, f'original bytes in {name} at offset {at}'
    for name in EXECUTABLES:
        assert payloads[name][:4] == b'\0\0\3\xf3', 'not an Amiga HUNK executable: ' + name
    for name, kind in (('UltimaUnderworld.inf', 4), ('ReadMe.info', 4), ('Install.info', 4), ('@drawer', 2)):
        assert payloads[name][:4] == b'\xe3\x10\0\1' and payloads[name][48] == kind, 'bad icon: ' + name
    v = version.encode()
    for name, title in EXECUTABLES.items():
        assert b'$VER: ' + title.encode() + b' ' + v + b' (' + DATE.encode() + b')' in payloads[name], 'version: ' + name
    assert b'$VER: Install ' + v + b' (' + DATE.encode() + b')' in payloads['Install'], 'version: Install'
    readme = payloads['ReadMe']
    assert b'version ' + v + b' (' + DATE.encode() + b'):' in readme, 'version: ReadMe History'
    for heading in (b'THIS IS AN ALPHA', b'What to expect:', b'Requirements:', b'Starting:',
                    b'Installation:', b'Playing:', b'History:', b'Contact:', b'Credits:',
                    b'https://github.com/Vesuri/ultimaunderworld'):
        assert heading in readme, heading
    assert b'TODO' not in readme, 'ReadMe placeholder left'
    # No speed claim in the alpha, as in the pre-alpha (owner, docs/design.md): no rate or timing figure.
    claim = re.search(rb'\d[\d.,]*\s*(fps|frames? (per|a) second|ms\b|percent|%|times faster)', readme, re.I)
    assert not claim, f'speed figure in the ReadMe: {claim[0]!r}' if claim else ''
    info = payloads['UltimaUnderworld.slave']
    assert b' alpha (' in info and b'pre-alpha' not in info.lower(), 'slave info: alpha'
    assert b'PRE-ALPHA' not in readme.upper(), 'ReadMe: the pre-alpha label left'
    # WHDLoadSlave header, whdload.i: flags +14, BaseMem +16, keyexit +31, ExpMem +32.
    slave = payloads['UltimaUnderworld.slave']
    signature = b'\x70\xff\x4e\x75WHDLOADS'
    assert slave.count(signature) == 1, 'ambiguous WHDLoad header'
    header = slave.index(signature)
    flags = struct.unpack_from('>H', slave, header + 14)[0]
    assert flags & 0x32 == 0x32, 'UltimaUnderworld.slave must set NoError, Req68020 and ReqAGA'
    assert struct.unpack_from('>I', slave, header + 16)[0] == CHIP, f'expected {CHIP >> 10} KiB Chip'
    assert struct.unpack_from('>I', slave, header + 32)[0] == EXP, f'expected ExpMem {EXP:#x}'
    assert slave[header + 31] == 0x5f, 'Help must be the quit key'
    # ws_DontCache (+28, relative to the header): the executable stays out of the file cache.
    dont = struct.unpack_from('>h', slave, header + 28)[0]
    pattern = b'(UltimaUnderworld)\0'
    assert dont and slave[header + dont:header + dont + len(pattern)] == pattern, 'ws_DontCache pattern'
    assert b'APPNAME=Ultima Underworld\0' in payloads['Install.info']
    assert not any(n.lower().endswith(ORIGINAL_SUFFIXES) for n in payloads), 'an original file name'
    print(f'PASS: {archive.name}: {len(payloads)} allowlisted LH5 members; independent decompression, CRCs, '
          f'build identity, no original files or blocks ({len(blocks):,} forward and reversed), versions, '
          'alpha label, ReadMe, slave header and icons')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--exe', type=Path, default=ROOT / 'amiga/out/Uw-release.exe')
    args = parser.parse_args()
    check(args.archive, args.exe)


if __name__ == '__main__':
    main()
