"""The patched DOSBox-X reference emulator: location and verification.

Adapted from X-Wing tools/dosbox_x.py at 4094375555199d2183f457e410e6b9f714951c4c.
The tree is $UW_DOSBOX_X_SRC (default ~/.local/src/uw-dosbox-x), built by
tools/build_dosbox_x.sh. verify() requires HEAD at the commit pinned in
manifest/references.tsv, every file the patch series touches equal to tools/patches/ORDER
applied to that commit, no other tracked file changed (generated *.in files aside), and a
binary newer than every patched file. Run as a script, it verifies and prints TREE PASS.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SOURCE = Path(os.environ.get('UW_DOSBOX_X_SRC', Path.home() / '.local/src/uw-dosbox-x'))
DOSBOX = SOURCE / 'src/dosbox-x'
PATCHES = ROOT / 'tools/patches'


def pinned_commit():
    for line in (ROOT / 'manifest/references.tsv').read_text().splitlines():
        fields = line.split('\t')
        if fields[0] == 'DOSBox-X':
            return fields[1]
    raise ValueError('DOSBOX-X / NO ROW IN manifest/references.tsv')


COMMIT = pinned_commit()


def git(*args, env=None, check=True):
    return subprocess.run(['git', '-C', str(SOURCE), *args], capture_output=True, text=True,
                          env=env, check=check).stdout


def expected_tree():
    """Tree id of the pinned commit with the patch series applied, built in a scratch index."""
    with tempfile.TemporaryDirectory() as scratch:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(scratch) / 'index'))
        git('read-tree', COMMIT, env=env)
        for patch in (PATCHES / 'ORDER').read_text().split():
            result = subprocess.run(['git', '-C', str(SOURCE), 'apply', '--cached',
                                     str(PATCHES / patch)], capture_output=True, text=True, env=env)
            if result.returncode:
                raise ValueError(f'DOSBOX-X / {patch} DOES NOT APPLY IN ORDER: {result.stderr.strip()}')
        return git('write-tree', env=env).strip()


def verify():
    if git('rev-parse', 'HEAD').strip() != COMMIT:
        raise ValueError('DOSBOX-X / SOURCE IS NOT THE PINNED COMMIT; run make dos-emulator')
    tree = expected_tree()
    touched = git('diff', '--name-only', COMMIT, tree).split()
    for path in touched:
        want = git('rev-parse', f'{tree}:{path}').strip()
        have = git('hash-object', '--no-filters', path).strip() if (SOURCE / path).is_file() else ''
        if have != want:
            raise ValueError(f'DOSBOX-X / {path} DIFFERS FROM THE PATCH SERIES; run make dos-emulator')
    stray = [p for p in git('diff', '--name-only', COMMIT).split()
             if p not in touched and not p.endswith('.in')]
    if stray:
        raise ValueError('DOSBOX-X / UNEXPECTED CHANGES: ' + ', '.join(stray[:10]))
    newest = max((SOURCE / p).stat().st_mtime for p in touched)
    if not DOSBOX.is_file() or DOSBOX.stat().st_mtime < newest:
        raise ValueError('DOSBOX-X / BINARY MISSING OR OLDER THAN ITS SOURCE; run make dos-emulator')


if __name__ == '__main__':
    try:
        verify()
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    print(f'TREE PASS: {DOSBOX}')
