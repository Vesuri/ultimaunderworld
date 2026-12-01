#!/usr/bin/env python3
# Adapted from X-Wing tools/test_release_installer.py at 871ea0a, with Wing Commander 2's floppies mode at bd4f356 (manifest/references.tsv).
"""Run release/Install in real Installer 43 under FS-UAE with scripted answers.

    python3 tools/test_release_installer.py [mode ...] [--archive LHA] [--exe EXE] [--keep DIR]

The installation files are the package members (tools/package_release.py from the current
build, the executable from --exe, default amiga/out/Uw-release.exe), or with --archive
those decoded from a release archive. --keep copies the last mode's installed UltimaUnderworld drawer
to DIR (it holds game data: local only). --sabotage runs the plant: the package's Install
with the direct icon's default tool changed (data/Uw to data/UW.EXE), in the fresh mode;
the check must refuse the installed icon.

Modes: fresh (images), files (the four disks' files in one drawer), floppies (the PC0:
loop: each "insert disk" request is answered by assigning PC0: to that disk's files),
keep (Use existing), replace (images over a damaged install), remove, bad-disks (Replace
with a corrupted image: refused). UltimaUnderworldInstallData runs on the emulated 68020; the installed
game files must equal the original installer's tree (tmp/dos/installed/UW, UW.CFG
included: speech on, test_install.expected), saved games
must survive Keep and Replace, a refused source must leave the install as it was, and the
two icons must carry their default tools, tool types and stack. Inputs are local: the
floppy images and the installed tree (as tools/install-data/test_install.py), Installer 43,
WHDLoad, Kickstart 3.1, the Workbench floppy. Each emulator is stopped by its own PID.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/install-data'))
sys.path.insert(0, str(ROOT / 'tools'))
from test_install import FILES, IMAGES, INSTALLED, expected as installed_bytes  # noqa: E402
from test_install import tree as host_tree  # noqa: E402
from dos_inspect import Fat12  # noqa: E402
from package_release import PREFIX, members  # noqa: E402

AMIGA = Path.home() / '.local/share/amiga'
WORKBENCH = Path(os.environ.get('WORKBENCH_ADF', AMIGA / 'Workbenchv2.04rev37.67Workbench.adf'))
INSTALLER = Path(os.environ.get('INSTALLER43', AMIGA / 'Installer43/Installer'))
WHDLOAD = Path(os.environ.get('WHDLOAD', AMIGA / 'WHDLoad')) / 'C/WHDLoad'
SETPATCH = Path(os.environ.get('SETPATCH', AMIGA / 'SetPatch'))
KICK = Path(os.environ.get('KICKSTART_A1200', AMIGA / 'Kickstarts/kick40068.A1200'))
SCRIPT = os.environ.get('INSTALL_SCRIPT')  # sabotage override of the package's Install
PACKAGE = {}
MODES = ('fresh', 'files', 'floppies', 'keep', 'replace', 'remove', 'bad-disks')
SAVE = b'saved game written by the game'
DAMAGED = 'DATA/PALS.DAT'


def tree(base):
    # FS-UAE keeps Amiga protection bits and dates in .uaem sidecar files.
    return {k: p for k, p in host_tree(base).items() if not k.endswith('.UAEM')}


def replace_form(text, start, replacement):
    a = text.index(start)
    depth, quoted, i = 0, False, a
    while i < len(text):
        c = text[i]
        if quoted and c == '\\':
            i += 2
            continue
        if c == '"':
            quoted = not quoted
        elif not quoted:
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return text[:a] + replacement + text[i + 1:]
        i += 1
    raise ValueError('unbalanced Installer form: ' + start)


def mark(name, then=''):
    return f'((textfile (dest "DH2:{name}") (append "yes")) {then})'


def script(mode):
    s = (Path(SCRIPT).read_bytes() if SCRIPT else PACKAGE['Install']).decode('latin-1')
    s = replace_form(s, '(welcome)', '(if 0 (welcome))')
    s = replace_form(s, '(set #source', '(set #source "DH0:")')
    s = s.replace('SYS:Utilities/MultiView', 'Execute DH0:multiview').replace('SYS:Utilities/More', 'Execute DH0:more')
    s = replace_form(s, '(set #parent', mark('parent-asked', '(set #parent "DH2:out")'))
    s = replace_form(s, '(set #remove-existing', mark('remove-asked', f'(set #remove-existing {int(mode == "remove")})'))
    s = replace_form(s, '(set #install-data\n', mark('reuse-asked', f'(set #install-data {int(mode in ("replace", "bad-disks"))})'))
    s = replace_form(s, '(set #from-floppies', mark('source-asked', f'(set #from-floppies {int(mode == "floppies")})'))
    disks = 'DH2:files' if mode == 'files' else 'DH2:disks'
    s = replace_form(s, '(set #disks\n', mark('disks-asked', f'(set #disks "{disks}")'))
    s = replace_form(s, '(message ("Insert Ultima Underworld disk',
                     mark('floppy-asked', '(run ("Assign PC0: DH2:floppy%ld" #n))'))
    s = replace_form(s, '(abort "The Ultima Underworld disks', mark('disks-refused', '(exit (quiet))'))
    s = replace_form(s, '(exit)', '(exit (quiet))')
    return s.encode('latin-1')


def fixture(mode, base):
    boot, out = base / 'boot', base / 'out'
    for p in (boot / 's', boot / 'env', boot / 'devs/Kickstarts', out, base / 'state'):
        p.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(INSTALLER, boot / 'Installer')
    shutil.copyfile(WHDLOAD, boot / 'WHDLoad')
    for name, data in PACKAGE.items():
        (boot / name).write_bytes(data)
    (boot / 'Install').write_bytes(script(mode))
    (boot / 'devs/Kickstarts/kick40068.A1200').touch()
    (boot / 'devs/Kickstarts/kick40068.A1200.RTB').touch()
    for viewer, rc in (('multiview', 20 if mode == 'fresh' else 0), ('more', 0)):
        (boot / viewer).write_text(f'.key FILE/A\nEcho "<FILE>" >DH2:{viewer}-readme\nQuit {rc}\n')
    (boot / 'env/WHDLInstPath').write_text('DH2:previous parent')
    images = [IMAGES / f'disk{n}.img' for n in range(1, 5)]
    (base / 'disks').mkdir()
    for n, image in enumerate(images, 1):
        data = bytearray(image.read_bytes())
        if mode == 'bad-disks' and n == 3:
            data[900000] ^= 1
        (base / f'disks/disk{n}.img').write_bytes(data)
    if mode in ('files', 'floppies'):
        for n, image in enumerate(images, 1):
            fat = Fat12(image.read_bytes())
            target = base / ('files' if mode == 'files' else f'floppy{n}')
            target.mkdir(exist_ok=True)
            for name in fat.files:
                (target / name).write_bytes(fat.read(name))
    data = out / 'UltimaUnderworld/data'
    if mode in ('keep', 'replace', 'remove', 'bad-disks'):
        data.mkdir(parents=True)
        for name, path in REFERENCE_FILES.items():
            (data / name).parent.mkdir(parents=True, exist_ok=True)
            (data / name).write_bytes(installed_bytes(name, path))
        (data / 'SAVE1').mkdir()
        (data / 'SAVE1/PLAYER.DAT').write_bytes(SAVE)
        if mode in ('keep', 'replace'):
            (data / DAMAGED).write_bytes(b'damaged')
        (data.parent / 'old-marker').touch()
    (out / 'unrelated').write_text('keep')
    # SetPatch first, as a real installation does (X-Wing 044cb48).
    (boot / 'c').mkdir(exist_ok=True)
    shutil.copyfile(SETPATCH, boot / 'c/SetPatch')
    (boot / 's/startup-sequence').write_text(
        'DH0:c/SetPatch QUIET\nCD DH0:\nStack 16384\nDF0:C/Assign C: DF0:C\nDF0:C/Assign LIBS: DF0:Libs\n'
        'DF0:C/Assign DEVS: DH0:devs\nDF0:C/Assign ENV: RAM:\nDF0:C/Assign ENVARC: DH0:env\n'
        'Copy ENVARC:WHDLInstPath ENV:WHDLInstPath\nDF0:C/Assign T: RAM:\nPath DH0: ADD\nC:LoadWB\n'
        'Installer SCRIPT DH0:Install APPNAME "Ultima Underworld" MINUSER NOVICE DEFUSER NOVICE '
        'LOGFILE DH2:installer.log NOPRETEND >DH2:console.log\nEcho done >DH2:finished\n')


def emulate(base, seconds):
    with (base / 'emulator.log').open('w') as log:
        emu = subprocess.Popen([os.environ.get('FSUAE', 'fs-uae'), '--amiga_model=A1200', '--cpu=68020',
            '--uae_cpu_model=68020', '--jit_compiler=0', '--chip_memory=2048', '--fast_memory=8192',
            '--kickstart_file=' + str(KICK), '--hard_drive_0=' + str(base / 'boot'), '--hard_drive_0_priority=10',
            '--hard_drive_2=' + str(base), '--floppy_drive_0=' + str(WORKBENCH), '--audio_driver=dummy',
            '--warp_mode=1', '--fullscreen=0', '--automatic_input_grab=0',
            '--base_dir=' + str(base / 'fsuae'), '--state_dir=' + str(base / 'state')],
            stdout=log, stderr=log, env=dict(os.environ, SDL_AUDIODRIVER='dummy'))
        try:
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline and not (base / 'finished').exists():
                if emu.poll() is not None:
                    raise SystemExit(f'FAIL: emulator exited ({base})')
                time.sleep(.25)
            time.sleep(1)
        finally:
            emu.terminate()
            try:
                emu.wait(timeout=5)
            except subprocess.TimeoutExpired:
                emu.kill()
                emu.wait()
    assert (base / 'finished').exists(), f'Installer did not finish: {base}'


def check(mode, base):
    asked = lambda name: (base / name).exists()
    dest = base / 'out/UltimaUnderworld'
    data = dest / 'data'
    assert (base / 'multiview-readme').read_text().strip() == 'DH0:ReadMe'
    assert asked('more-readme') == (mode == 'fresh')
    assert (base / 'boot/env/WHDLInstPath').read_text().strip() == 'DH2:out'
    assert (base / 'out/unrelated').read_text() == 'keep'
    assert not (dest / 'InstallStaging').exists(), 'staging drawer left behind'
    assert not (dest / 'InstallDisks').exists(), 'floppy copies left behind'
    existing = mode not in ('fresh', 'files', 'floppies')
    assert asked('remove-asked') == existing
    assert asked('reuse-asked') == (mode in ('keep', 'replace', 'bad-disks'))
    assert asked('floppy-asked') == (mode == 'floppies')
    if mode == 'bad-disks':
        # Refused before anything was copied: the earlier install is unchanged.
        assert asked('disks-refused')
        assert not (data / 'UltimaUnderworld').exists() and not (dest / 'UltimaUnderworld.slave').exists()
        files = {k: p for k, p in tree(data).items() if k != 'SAVE1/PLAYER.DAT'}
        assert files.keys() == REFERENCE_FILES.keys()
        assert (data / 'SAVE1/PLAYER.DAT').read_bytes() == SAVE
        return
    assert asked('disks-asked') == (mode in ('fresh', 'files', 'replace', 'remove'))
    files = tree(data)
    assert files.pop('ULTIMAUNDERWORLD') and (data / 'UltimaUnderworld').read_bytes() == PACKAGE['UltimaUnderworld']
    kept = mode in ('keep', 'replace')
    save = files.pop('SAVE1/PLAYER.DAT', None)
    assert (save is not None) == kept and (not kept or save.read_bytes() == SAVE), 'SAVE1/PLAYER.DAT'
    assert files.keys() == REFERENCE_FILES.keys(), sorted(files.keys() ^ REFERENCE_FILES.keys())[:8]
    # The game's save directories, which WHDLoad's file system cannot create (docs/whdload.md).
    assert all((data / f'SAVE{n}').is_dir() for n in range(5)), 'data/SAVE0 to SAVE4'
    for name, path in REFERENCE_FILES.items():
        expected = b'damaged' if mode == 'keep' and name == DAMAGED else installed_bytes(name, path)
        assert files[name].read_bytes() == expected, name
    assert (dest / 'UltimaUnderworld.slave').read_bytes() == PACKAGE['UltimaUnderworld.slave']
    assert (dest / 'ReadMe').exists() and (dest / 'ReadMe.info').exists()
    assert (dest / 'old-marker').exists() == kept
    # UltimaUnderworld.info starts the program directly, UltimaUnderworld(WHDLoad).info through the slave; both are
    # the package's game icon (a project icon, do_Type 4) with a 16 KiB stack.
    direct, whdload = ((dest / 'UltimaUnderworld.info').read_bytes(),
                       (dest / 'UltimaUnderworld(WHDLoad).info').read_bytes())
    for icon in (direct, whdload):
        assert icon[:4] == b'\xe3\x10\0\1' and icon[48] == 4 and icon[74:78] == (16384).to_bytes(4, 'big')
    assert b'data/UltimaUnderworld\0' in direct and b'WHDLoad' not in direct and b'Slave' not in direct
    assert b'WHDLoad\0' in whdload
    whdload = whdload.lower()
    assert b'slave=ultimaunderworld.slave\0' in whdload and b'preload\0' in whdload


REFERENCE_FILES = {}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('modes', nargs='*', default=MODES)
    p.add_argument('--archive', type=Path)
    p.add_argument('--exe', type=Path, default=ROOT / 'amiga/out/Uw-release.exe')
    p.add_argument('--keep', type=Path)
    p.add_argument('--sabotage', action='store_true')
    args = p.parse_args()
    assert set(args.modes) <= set(MODES), args.modes
    if args.archive:
        names = subprocess.run(['lha', 'lq', str(args.archive)], check=True, capture_output=True, text=True).stdout
        for line in names.splitlines():
            m = re.search(r' \d\d:\d\d (.+)$', line)  # lha lq: ... Nov 25 00:00 NAME
            name = m[1] if m else ''
            if name.startswith(PREFIX + '/'):
                PACKAGE[name[len(PREFIX) + 1:]] = subprocess.run(['lha', 'pq', str(args.archive), name],
                                                                 check=True, capture_output=True).stdout
        assert {'Install', 'UltimaUnderworld', 'UltimaUnderworld.slave', 'UltimaUnderworldInstallData'} <= PACKAGE.keys(), sorted(PACKAGE)
    else:
        PACKAGE.update(members(args.exe))
    REFERENCE_FILES.update(host_tree(INSTALLED))
    assert len(REFERENCE_FILES) == FILES, len(REFERENCE_FILES)
    (ROOT / 'tmp').mkdir(exist_ok=True)
    if args.sabotage:
        global SCRIPT
        text = PACKAGE['Install'].decode('latin-1')
        save_dirs = '(makedir (tackon #data ("SAVE%ld" #n)) (help @makedir-help))'
        assert text.count('(setdefaulttool "data/UltimaUnderworld")') == 1 and text.count(save_dirs) == 1
        plants = (('the changed default tool',
                   text.replace('(setdefaulttool "data/UltimaUnderworld")', '(setdefaulttool "data/UW.EXE")')),
                  ('no save directories', text.replace(save_dirs, '(set #made 0)')))
        missed = []
        for label, planted_text in plants:
            planted = Path(tempfile.mkdtemp(prefix='installer-plant-', dir=ROOT / 'tmp')) / 'Install'
            planted.write_bytes(planted_text.encode('latin-1'))
            SCRIPT = str(planted)
            base = Path(tempfile.mkdtemp(prefix='installer-sabotage-', dir=ROOT / 'tmp'))
            fixture('fresh', base)
            emulate(base, 1800)
            try:
                check('fresh', base)
            except AssertionError:
                print(f'SABOTAGE PASS: {label} is refused')
                shutil.rmtree(base)
                shutil.rmtree(planted.parent)
                continue
            missed.append(f'{label} ({base})')
        if missed:
            raise SystemExit('MISSED: the planted Install passed: ' + ', '.join(missed))
        return
    for mode in args.modes:
        base = Path(tempfile.mkdtemp(prefix=f'installer-{mode}-', dir=ROOT / 'tmp'))
        print(base, flush=True)
        fixture(mode, base)
        emulate(base, 1800)
        check(mode, base)
        print(f'PASS: Installer {mode}', flush=True)
        if args.keep and mode == args.modes[-1]:
            shutil.rmtree(args.keep, ignore_errors=True)
            shutil.copytree(base / 'out/UltimaUnderworld', args.keep, ignore=shutil.ignore_patterns('*.uaem'))
            shutil.copyfile(base / 'out/UltimaUnderworld.info', args.keep.with_name(args.keep.name + '.info'))
            print('Installed drawer:', args.keep)
        shutil.rmtree(base)


if __name__ == '__main__':
    main()
