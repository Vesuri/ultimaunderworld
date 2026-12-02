#!/usr/bin/env python3
"""The release audit's plants (tools/check_release.py, tools/package_release.py).

    python3 tools/test_release_audit.py [--exe amiga/out/Uw-release.exe]

Packages the release members into a temporary directory and audits them: the control
must pass, each plant must fail with its own reason. Without --exe (or when the release
image is not built) the executable is a stand-in: a one-hunk HUNK file with the release's
$VER, so the gates are exercised before the game image exists. Plants:
  - a 64-byte block of UW.EXE at an odd offset of the executable, forward and reversed:
    caught; 63 bytes of it (below the block size): not caught (the size control);
  - a block of a floppy image (disk 3) in the slave: caught;
  - a member byte-identical to an original (INSTALL.DAT): refused by the packager;
  - a ReadMe with a speed figure, and one without the pre-alpha notice: refused;
  - a slave whose ExpMem differs from the provisional reservation: refused.
Inputs are local: the installed tree and the images (check_release.py's), the slaves and
the helper (make whdload install-data).
"""
import argparse
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_release  # noqa: E402
import package_release  # noqa: E402

ROOT = package_release.ROOT


def stand_in():
    """A minimal HUNK executable holding the release's $VER (never packaged for release)."""
    version = (ROOT / 'VERSION').read_text().strip()
    # Compressible filler of at most 8 distinct bytes, so never an original block itself.
    body = b'\x4e\x75\0\0' + f'$VER: Ultima Underworld {version} ({check_release.DATE})'.encode() + b'\0' + b'stand-in ' * 2000
    body += bytes(-len(body) % 4)
    n = len(body) // 4
    return struct.pack('>6I', 0x3f3, 0, 1, 0, 0, n) + struct.pack('>2I', 0x3e9, n) + body + struct.pack('>I', 0x3f2)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--exe', type=Path)
    args = p.parse_args()
    version = (ROOT / 'VERSION').read_text().strip()
    blocks = check_release.original_blocks()
    uw = (check_release.INSTALL / 'UW.EXE').read_bytes()
    block = next(uw[a:a + 64] for a in range(0x4000, len(uw), 64) if len(set(uw[a:a + 64])) > 40)
    disk = (check_release.IMAGES / 'disk3.img').read_bytes()
    disk_block = next(disk[a:a + 64] for a in range(0x10000, len(disk), 64) if len(set(disk[a:a + 64])) > 40)
    real = check_release.members
    (ROOT / 'tmp').mkdir(exist_ok=True)
    fails = 0

    with tempfile.TemporaryDirectory(prefix='release-audit-', dir=ROOT / 'tmp') as t:
        t = Path(t)
        exe = t / 'UltimaUnderworld'
        if args.exe:
            exe.write_bytes(args.exe.read_bytes())
            print(f'executable: {args.exe}')
        else:
            exe.write_bytes(stand_in())
            print('executable: the stand-in (no release image given)')

        def audit(label, edit=None, expect=None):
            nonlocal fails
            files = real(exe)
            if edit:
                edit(files)
            out = t / label
            out.mkdir()
            try:
                archive = package_release.package(files, out, version)
                check_release.members = lambda _exe: files
                check_release.check(archive, exe, blocks)
                result = None
            except (AssertionError, SystemExit, ValueError, RuntimeError) as e:
                result = str(e) or type(e).__name__
            finally:
                check_release.members = real
            ok = result is None if expect is None else (result is not None and expect in result)
            print(f'{"ok  " if ok else "FAIL"} {label}: ' + ('passes' if result is None else result), flush=True)
            fails += not ok

        def plant(name, data, at=4097):
            def edit(files):
                b = bytearray(files[name])
                b[at:at] = data
                files[name] = bytes(b)
            return edit

        audit('control')
        audit('block-forward', plant('UltimaUnderworld', block), 'original bytes in UltimaUnderworld')
        audit('block-reversed', plant('UltimaUnderworld', block[::-1]), 'original bytes in UltimaUnderworld')
        audit('block-63-bytes', plant('UltimaUnderworld', block[:63]))
        audit('disk-block-in-slave', plant('UltimaUnderworld.slave', disk_block, 1001), 'original bytes in UltimaUnderworld.slave')
        audit('original-file', lambda f: f.update({'ReadMe': (check_release.INSTALL / 'INSTALL.DAT').read_bytes()}),
              'refusing to package original game data: ReadMe')
        audit('readme-speed', lambda f: f.update({'ReadMe': f['ReadMe'].replace(b'partly optimized', b'partly optimized; 12 fps')}),
              'speed figure')
        audit('readme-label', lambda f: f.update({'ReadMe': f['ReadMe'].replace(b'THIS IS A PRE-ALPHA', b'THIS IS A RELEASE')}),
              'THIS IS A PRE-ALPHA')

        def expmem(files):
            s = bytearray(files['UltimaUnderworld.slave'])
            h = s.index(b'\x70\xff\x4e\x75WHDLOADS')
            struct.pack_into('>I', s, h + 32, 0x880000)
            files['UltimaUnderworld.slave'] = bytes(s)
        audit('slave-expmem', expmem, 'expected ExpMem')
    print('RELEASE AUDIT PLANTS PASS' if not fails else f'RELEASE AUDIT PLANTS FAIL: {fails}')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
