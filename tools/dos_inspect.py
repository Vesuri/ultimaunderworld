#!/usr/bin/env python3
"""Read-only inventory of the four floppy images (make inspect; docs/source-inventory.md).

  python3 tools/dos_inspect.py [--disks DIR] [--print-manifests]

Per image: the FAT12 boot sector and BPB, the volume label, and every file with its
SHA-256, read by this file's own FAT12 reader. Per LHA archive: every member's header
(method, sizes, CRC-16) parsed here, the member decoded by 7-Zip and by LHa for UNIX, and
both decodings required to equal each other and the header's CRC-16. Then UW.EXE's MZ
header and FBOV block (tools/bc_exe.py) and a linear-sweep census of its root image and
overlay area against random bytes of the same length.

Nothing is written outside a scratch directory under tmp/, removed on exit. INSPECT PASS
needs every member to decode and both manifests (manifest/dos-disk-files.sha256,
manifest/dos-lha-members.sha256) to match; every difference is named.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile

import bc_exe

ROOT = Path(__file__).resolve().parent.parent
DISKS = ROOT / 'tmp/dos/disks'
IMAGES = [f'disk{n}.img' for n in range(1, 5)]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def pins(path):
    result = {}
    for line in path.read_text().splitlines():
        digest, name = line.split('  ', 1)
        result[name] = digest
    return result


class Fat12:
    """Root-directory files of a FAT12 floppy; any subdirectory is a loud stop."""

    def __init__(self, image):
        self.raw = image
        b = image
        (self.bps, self.spc, self.reserved, self.fats, self.root_entries, self.sectors,
         self.media, self.spf) = struct.unpack_from('<HBHBHHBH', b, 11)
        self.oem = b[3:11].decode('ascii', 'replace')
        self.extended = b[38] == 0x29
        self.root = (self.reserved + self.fats * self.spf) * self.bps
        self.data = self.root + self.root_entries * 32
        self.fat = b[self.reserved * self.bps:(self.reserved + self.spf) * self.bps]
        self.label, self.files = None, {}
        for i in range(self.root_entries):
            e = b[self.root + 32 * i:self.root + 32 * i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] == 0x0F:
                continue
            name = e[0:8].decode('ascii').rstrip()
            ext = e[8:11].decode('ascii').rstrip()
            if e[11] & 0x08:
                self.label = (name + ext).rstrip()
                continue
            if e[11] & 0x10:
                raise ValueError(f'FAT12 / SUBDIRECTORY {name}: not expected on these disks')
            cluster, size = struct.unpack_from('<HI', e, 26)
            full = name + ('.' + ext if ext else '')
            self.files[full] = (cluster, size, struct.unpack_from('<HH', e, 22))

    def next_cluster(self, n):
        v = struct.unpack_from('<H', self.fat, n * 3 // 2)[0]
        return v >> 4 if n & 1 else v & 0xFFF

    def extents(self, name):
        """Image offsets of the file's bytes, cluster by cluster."""
        cluster, size, _ = self.files[name]
        unit, out, seen = self.bps * self.spc, [], set()
        while size > 0:
            if cluster < 2 or cluster >= 0xFF0 or cluster in seen:
                raise ValueError(f'FAT12 / BAD CHAIN in {name} at cluster {cluster}')
            seen.add(cluster)
            start = self.data + (cluster - 2) * unit
            out.append((start, min(unit, size)))
            size -= unit
            cluster = self.next_cluster(cluster)
        return out

    def read(self, name):
        return b''.join(self.raw[a:a + n] for a, n in self.extents(name))


def crc16(data, crc=0):
    table = crc16.table
    for byte in data:
        crc = (crc >> 8) ^ table[(crc ^ byte) & 0xFF]
    return crc


crc16.table = []
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = (_c >> 1) ^ 0xA001 if _c & 1 else _c >> 1
    crc16.table.append(_c)


def lha_headers(data, archive):
    """(name, method, packed, size, crc, data offset) for each member, levels 0-2."""
    out, pos = [], 0
    while pos < len(data) and data[pos] != 0:
        level = data[pos + 20]
        method = data[pos + 2:pos + 7].decode('ascii')
        packed, size = struct.unpack_from('<II', data, pos + 7)
        if level in (0, 1):
            hsize = data[pos] + 2
            n = data[pos + 21]
            name = data[pos + 22:pos + 22 + n].decode('latin-1').replace('\xff', '/')
            crc = struct.unpack_from('<H', data, pos + 22 + n)[0]
            if sum(data[pos + 2:pos + hsize]) & 0xFF != data[pos + 1]:
                raise ValueError(f'LHA / {archive}: HEADER CHECKSUM of {name}')
            end = pos + hsize
            if level == 1:   # extended headers follow and count in packed
                ext = struct.unpack_from('<H', data, end - 2)[0]
                while ext:
                    kind = data[end]
                    if kind == 2:
                        name = data[end + 1:end + ext - 2].decode('latin-1').replace('\xff', '/') + name
                    end += ext
                    packed -= ext
                    ext = struct.unpack_from('<H', data, end - 2)[0]
        elif level == 2:
            hsize = struct.unpack_from('<H', data, pos)[0]
            crc = struct.unpack_from('<H', data, pos + 21)[0]
            name, directory, end = '', '', pos + 24
            ext = struct.unpack_from('<H', data, end)[0]
            end += 2
            while ext:
                kind, body = data[end], data[end + 1:end + ext - 2]
                if kind == 1:
                    name = body.decode('latin-1')
                elif kind == 2:
                    directory = body.decode('latin-1').replace('\xff', '/')
                end += ext
                ext = struct.unpack_from('<H', data, end - 2)[0]
            name, end = directory + name, pos + hsize
        else:
            raise ValueError(f'LHA / {archive}: UNKNOWN HEADER LEVEL {level}')
        name = name.replace('\\', '/').upper()
        out.append((name, method, packed, size, crc, end))
        pos = end + packed
    return out


def decoded_tree(directory):
    return {p.relative_to(directory).as_posix().upper(): p.read_bytes()
            for p in sorted(directory.rglob('*')) if p.is_file()}


def decode_both(archive_path, scratch):
    a, b = scratch / 'sevenzip', scratch / 'lha'
    for d in (a, b):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
    subprocess.run(['7zz', 'x', '-y', f'-o{a}', str(archive_path)], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    subprocess.run(['lha', f'xqw={b}', str(archive_path)], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return decoded_tree(a), decoded_tree(b)


CLASSES = ['instructions', '186 forms', '66h operand size', '67h address size', '0Fh two-byte (386)',
           'x87 escape', 'INT 34h-3Eh (Borland FPU emulator)', 'INT 3Fh (overlay)']


def census(buf):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    c, off, n = Counter(), 0, len(buf)
    while off < n:
        ins = None
        for ins in md.disasm(buf[off:off + 4096], off):
            b, i = ins.bytes, 0
            c['instructions'] += 1
            pre = set()
            while i < len(b) and b[i] in (0x26, 0x2e, 0x36, 0x3e, 0x64, 0x65, 0x66, 0x67, 0xf0, 0xf2, 0xf3):
                pre.add(b[i])
                i += 1
            op = b[i] if i < len(b) else None
            c['66h operand size'] += 0x66 in pre
            c['67h address size'] += 0x67 in pre
            if op == 0x0f and i + 1 < len(b) and b[i + 1] not in (0x00, 0x01, 0x06, 0x20, 0x22):
                c['0Fh two-byte (386)'] += 1
            if op in (0x60, 0x61, 0x62, 0x68, 0x69, 0x6a, 0x6b, 0x6c, 0x6d, 0x6e, 0x6f, 0xc0, 0xc1, 0xc8, 0xc9):
                c['186 forms'] += 1
            if op is not None and 0xd8 <= op <= 0xdf:
                c['x87 escape'] += 1
            if op == 0xcd and i + 1 < len(b):
                c['INT 34h-3Eh (Borland FPU emulator)'] += 0x34 <= b[i + 1] <= 0x3e
                c['INT 3Fh (overlay)'] += b[i + 1] == 0x3f
        off = ins.address + ins.size if ins else off + 1
    return c


PATTERNS = [('EMS calls', 'INT 67h', b'\xcd\x67'), ('EMS driver name', 'EMMXXXX0', b'EMMXXXX0'),
            ('XMS installation check', 'mov ax,4300h', b'\xb8\x00\x43'),
            ('XMS entry point', 'mov ax,4310h', b'\xb8\x10\x43'), ('Multiplex calls', 'INT 2Fh', b'\xcd\x2f'),
            ('Mouse', 'INT 33h', b'\xcd\x33'), ('Video mode 13h', 'mov ax,0013h', b'\xb8\x13\x00'),
            ('VGA sequencer', 'mov dx,3C4h', b'\xba\xc4\x03'), ('Retrace status', 'mov dx,3DAh', b'\xba\xda\x03'),
            ('DAC writes', 'mov dx,3C8h', b'\xba\xc8\x03'), ('Keyboard port', 'in al,60h', b'\xe4\x60'),
            ('PIT', 'out 43h,al', b'\xe6\x43'), ('Interrupt controller (EOI)', 'out 20h,al', b'\xe6\x20'),
            ('Overlay stubs', 'CD 3F', b'\xcd\x3f')]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--disks', type=Path, default=DISKS)
    parser.add_argument('--print-manifests', action='store_true')
    parser.add_argument('--no-census', action='store_true', help='skip the slow census (plants)')
    args = parser.parse_args()
    errors = []
    files, members, method_of = {}, {}, {}
    exe = None
    (ROOT / 'tmp').mkdir(exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='inspect-', dir=ROOT / 'tmp'))
    try:
        print('## Disks\n')
        print('| Image | OEM | Extended BPB | Label | Files | Bytes |')
        print('|---|---|---|---|---:|---:|')
        disks = []
        for image in IMAGES:
            fat = Fat12((args.disks / image).read_bytes())
            disks.append((image, fat))
            if (fat.bps, fat.spc, fat.fats, fat.spf, fat.root_entries, fat.sectors, fat.media) != \
                    (512, 1, 2, 9, 224, 2880, 0xF0):
                errors.append(f'{image}: BPB is not a 1.44 MB FAT12 floppy')
            total = sum(s for _, s, _ in fat.files.values())
            print(f'| {image} | `{fat.oem}` | {"yes" if fat.extended else "no"} | `{fat.label}` | '
                  f'{len(fat.files)} | {total:,} |')
        print('\n## Files\n')
        for image, fat in disks:
            disk = image.split('.')[0]
            for name, (_, size, (time_, date)) in sorted(fat.files.items()):
                data = fat.read(name)
                files[f'{disk}/{name}'] = sha256(data)
                stamp = f'{1980 + (date >> 9)}-{date >> 5 & 15:02}-{date & 31:02} ' \
                        f'{time_ >> 11:02}:{time_ >> 5 & 63:02}:{(time_ & 31) * 2:02}'
                print(f'{disk}/{name:<13} {size:>9,}  {stamp}  {files[f"{disk}/{name}"]}')
                if not name.endswith('.LZH'):
                    continue
                archive = scratch / name
                archive.write_bytes(data)
                try:
                    headers = lha_headers(data, name)
                except (ValueError, IndexError, UnicodeDecodeError, struct.error) as e:
                    errors.append(f'{name}: {e}')
                    continue
                a, b = decode_both(archive, scratch)
                for member, method, packed, size_, crc, _ in headers:
                    key = f'{name}:{member}'
                    got_a, got_b = a.get(member), b.get(member)
                    if got_a is None or got_b is None:
                        errors.append(f'{key}: not decoded by {"7-Zip" if got_a is None else "LHa"}')
                    elif got_a != got_b:
                        errors.append(f'{key}: 7-Zip and LHa decode differently')
                    elif len(got_a) != size_ or crc16(got_a) != crc:
                        errors.append(f'{key}: decoded bytes fail the header CRC-16 {crc:04x}')
                    else:
                        members[key] = sha256(got_a)
                        method_of[key] = method
                        if member == 'UW.EXE':
                            exe = got_a
                    print(f'  {member:<24} {method} {packed:>9,} {size_:>9,} crc {crc:04x}')
                extra = (set(a) | set(b)) - {h[0] for h in headers}
                if extra:
                    errors.append(f'{name}: decoders wrote unlisted members {sorted(extra)}')
        methods = Counter(h for h in method_of.values())
        print(f'\n{len(members)} LHA members decoded identically by both decoders; methods '
              + ', '.join(f'{m} {n}' for m, n in sorted(methods.items())))

        if exe is not None:
            path = scratch / 'UW.EXE'
            path.write_bytes(exe)
            x = bc_exe.load(str(path))
            print('\n## UW.EXE\n')
            print(f'size {len(exe):,}; header {x.header:,} bytes with {len(x.relocs):,} relocations; '
                  f'load image {len(x.image):,} bytes (the MZ size fields end it at {x.fbov:,}); '
                  f'entry {x.cs:04X}:{x.ip:04X}; stack {struct.unpack_from("<H", exe, 14)[0]:04X}:'
                  f'{struct.unpack_from("<H", exe, 16)[0]:04X}; '
                  f'allocation min {struct.unpack_from("<H", exe, 10)[0]:04X}h max '
                  f'{struct.unpack_from("<H", exe, 12)[0]:04X}h')
            fbov = exe[x.fbov:]
            print(f'FBOV block at {x.fbov:#x}: {len(fbov):,} bytes, magic {fbov[:4]!r}, first dword '
                  f'{struct.unpack_from("<I", fbov, 4)[0]:,}; {len(x.overlays)} overlay stubs, '
                  f'{sum(o.code_size for o in x.overlays):,} bytes of overlay code, '
                  f'{sum(len(o.entries) for o in x.overlays)} entries')
            print('\n| What | Pattern | Count |\n|---|---|---:|')
            for what, text, pattern in PATTERNS:
                print(f'| {what} | `{text}` | {exe.count(pattern)} |')
            if not args.no_census:
                print('\n## Census (linear sweep; random control of the same length, seed 1)\n')
                regions = [('root image', bytes(x.image)), ('overlay area', fbov)]
                counts = []
                for label, data in regions:
                    counts.append((census(data), census(random.Random(1).randbytes(len(data)))))
                print('| Class | ' + ' | '.join(f'{l} | random' for l, _ in regions) + ' |')
                print('|---|' + '---:|' * 2 * len(regions))
                for k in CLASSES:
                    print(f'| {k} | ' + ' | '.join(f'{c[k]:,} | {r[k]:,}' for c, r in counts) + ' |')
        else:
            errors.append('UW.LZH:UW.EXE: not decoded')

        if args.print_manifests:
            print('\n## manifest/dos-disk-files.sha256')
            for k, v in files.items():
                print(f'{v}  {k}')
            print('\n## manifest/dos-lha-members.sha256')
            for k, v in members.items():
                print(f'{v}  {k}')
        else:
            for manifest, actual in (('dos-disk-files.sha256', files), ('dos-lha-members.sha256', members)):
                expected = pins(ROOT / 'manifest' / manifest)
                for k in sorted(actual.keys() | expected.keys()):
                    if actual.get(k) != expected.get(k):
                        errors.append(f'{k}: differs from manifest/{manifest}')
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if errors:
        print('\nINSPECT FAIL:', file=sys.stderr)
        for e in errors:
            print('  ' + e, file=sys.stderr)
        sys.exit(1)
    if not args.print_manifests:
        print(f'\nINSPECT PASS: {len(files)} files and {len(members)} LHA members match the manifests')


if __name__ == '__main__':
    main()
