#!/usr/bin/env python3
"""Pack an installed UltimaUnderworld drawer as an LHA archive for the owner's own test machine.

    python3 tools/test_release_installer.py fresh --archive dist/UltimaUnderworld-0.1-prealpha.lha \
        --keep tmp/preinstalled/UltimaUnderworld
    python3 tools/package_preinstalled.py tmp/preinstalled/UltimaUnderworld dist

  dist/UltimaUnderworld-<version>-prealpha-preinstalled.lha

The drawer is the one real Installer 43 installed from the release archive in FS-UAE (the
release installer test's --keep), with its drawer icon beside it (UltimaUnderworld.info). Packed as the
release is (amigaxdev.release: LH5, level-0 headers, sorted members, the release's DOS
stamp), extracted it gives UltimaUnderworld.info and UltimaUnderworld/ in place.

The archive holds the installed game files, original material: it is for the owner's own
copy only and is never published or committed (dist/ is ignored; docs/release.md).
"""
import argparse
import sys
from pathlib import Path
import _amigaxdev  # noqa: F401  (puts AmigaXDev's pylib on the path)
from amigaxdev import release

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_release import STAMP  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# What Install leaves in the drawer (docs/release.md, Installer), besides data/'s game files.
REQUIRED = ('UltimaUnderworld.info', 'UltimaUnderworld(WHDLoad).info', 'UltimaUnderworld.slave', 'ReadMe',
            'ReadMe.info', 'data/UltimaUnderworld',
            'data/UW.EXE', 'data/DATA/UW.CFG')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('drawer', type=Path, help='the installed UltimaUnderworld drawer, its .info beside it')
    parser.add_argument('output_directory', type=Path)
    args = parser.parse_args()
    drawer, icon = args.drawer, args.drawer.with_name(args.drawer.name + '.info')
    files = {str(p.relative_to(drawer)): p.read_bytes() for p in sorted(drawer.rglob('*'))
             if p.is_file() and p.suffix != '.uaem'}
    missing = [n for n in REQUIRED if n not in files]
    if missing or not icon.is_file():
        raise SystemExit(f'not an installed UltimaUnderworld drawer: missing {missing or [icon.name]}')
    left = [n for n in files if n.startswith(('InstallStaging/', 'InstallDisks/'))]
    if left:
        raise SystemExit(f'the install left its staging behind: {left[:3]}')
    version = (ROOT / 'VERSION').read_text().strip()
    out = args.output_directory / f'UltimaUnderworld-{version}-prealpha-preinstalled.lha'
    data = release.archive(drawer.name, files, icon.read_bytes(), STAMP)
    release.write(out, data, refuse_overwrite=True)
    print(f'{out}: {drawer.name}.info and {len(files)} files under {drawer.name}/, {out.stat().st_size} bytes')


if __name__ == '__main__':
    main()
