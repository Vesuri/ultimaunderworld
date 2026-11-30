#!/usr/bin/env python3
# Adapted from X-Wing tools/package_release.py at 871ea0a, with Wing Commander 2's at bd4f356 (manifest/references.tsv).
"""Create the minimal deterministic Amiga LHA distribution (LH5).

    python3 tools/package_release.py amiga/out/Uw-release.exe dist

  dist/UltimaUnderworld-<version>-prealpha.lha   the release, labelled pre-alpha (docs/release.md)

The members are an explicit allowlist; none may equal an original: the hashes of
release/originals.sha256 (the floppy images and their archive) and of every manifest
that pins original or byte-derived material.
"""
import argparse
from pathlib import Path
import _amigaxdev  # noqa: F401  (puts AmigaXDev's pylib on the path)
from amigaxdev import release
from amigaxdev.release import crc16  # noqa: F401  (check_release.py imports it from here)

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL_LISTS = ['release/originals.sha256'] + [f'manifest/{n}.sha256' for n in (
    'originals', 'dos-disks', 'dos-disk-files', 'dos-lha-members', 'dos-installed',
    'dos-configured-adlib', 'milestones')]
ORIGINAL_HASHES = {line.split()[0] for name in ORIGINAL_LISTS
                   for line in (ROOT / name).read_text().splitlines() if line.strip()}
PREFIX = 'UltimaUnderworld Install'
LABEL = 'prealpha'
STAMP = release.dos_stamp(2026, 12, 1)
ICONS = ROOT / 'release/icons'


def archive_name(version):
    return f'UltimaUnderworld-{version}-{LABEL}.lha'


def installer_icon(game=False):
    # UltimaUnderworld.inf is distributed as is; Installer copies it to both game icons and configures them.
    return release.installer_icon(ICONS, 'Ultima Underworld', game=game)


def members(executable, root=ROOT):
    return {
        'UltimaUnderworld': Path(executable).read_bytes(),
        'UltimaUnderworld.slave': (root / 'build/whdload/UltimaUnderworld.slave').read_bytes(),
        'UltimaUnderworld.inf': installer_icon(game=True),
        'UltimaUnderworldInstallData': (root / 'build/install-data/UltimaUnderworldInstallData.exe').read_bytes(),
        'Install': (ROOT / 'release/Install').read_bytes(),
        'Install.info': installer_icon(),
        'ReadMe': (ROOT / 'release/ReadMe').read_bytes(),
        'ReadMe.info': release.template_icon(ICONS, 'readme.info.b64'),
        'LICENSE.LGPL.txt': (ROOT / 'tools/install-data/COPYING.LIB').read_bytes(),
    }


def package(files, output_directory, version):
    release.refuse_originals(files, ORIGINAL_HASHES)
    return release.write(Path(output_directory) / archive_name(version),
                         release.archive(PREFIX, files, release.template_icon(ICONS, 'drawer.info.b64'), STAMP),
                         refuse_overwrite=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('executable', type=Path)
    parser.add_argument('output_directory', type=Path)
    args = parser.parse_args()
    version = (ROOT / 'VERSION').read_text().strip()
    files = members(args.executable)
    archive = package(files, args.output_directory, version)
    print(f'{archive}: {len(files)} drawer contents plus drawer icon, {archive.stat().st_size} bytes')


if __name__ == '__main__':
    main()
