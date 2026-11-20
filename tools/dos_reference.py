#!/usr/bin/env python3
"""Install, configure and run the original DOS floppy release under the patched DOSBox-X.

Adapted from X-Wing tools/dos_reference.py at 4094375555199d2183f457e410e6b9f714951c4c.

install    run Origin's INSTALL.EXE with the four images in A: (tools/dos/install.script),
           verify C:\\UW against manifest/dos-installed.sha256 and keep tmp/dos/installed/UW
configure  run the installed INSTALL.EXE to select the AdLib (tools/dos/configure-adlib.script),
           verify and keep tmp/dos/configured/adlib/UW. The Sound Blaster variant is the
           installed tree itself
compare    report which installed files equal an LHA member byte for byte
play       open a window, with sound, on the persistent play copy tmp/dos/play/<sound>/UW;
           --from MILESTONE first places the pinned saves that milestone writes or loads
           (tools/seeds.py; a differing slot of the play copy moves to .replaced/)
shell      the same window at a DOS prompt in C:\\UW

Scripted runs never reuse a directory: each gets ref/dosbox/runs/<name>, and only the
script's DONE line passes. Inputs are driven by the patched DOSBox-X's script
(tools/patches), triggered by the text screen and emulated time.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from dosbox_x import DOSBOX, ROOT, verify as verify_emulator

DISKS = ROOT / 'tmp/dos/disks'
INSTALLED = ROOT / 'tmp/dos/installed'
CONFIGURED = ROOT / 'tmp/dos/configured'
PLAY = ROOT / 'tmp/dos/play'
RUNS = ROOT / 'ref/dosbox/runs'
IMAGES = [f'disk{n}.img' for n in range(1, 5)]
VARIANTS = ('sb', 'adlib')
# The reference machine (docs/design.md): a 386 at a fixed 12,000 cycles/ms, 640 KiB plus
# EMS with XMS off, a Sound Blaster 2.0 at 220h, IRQ 7, DMA 1, and a mouse.
MACHINE = ['cpu core=normal', 'cpu cputype=386', 'cpu cycles=fixed 12000', 'dosbox memsize=4',
           'dos xms=false', 'dos ems=true', 'sblaster sbtype=sb2', 'sblaster sbbase=220',
           'sblaster irq=7', 'sblaster dma=1', 'dosbox quit warning=false', 'sdl output=surface']
ADLIB_MACHINE = [s for s in MACHINE if not s.startswith('sblaster ')] + [
    'sblaster sbtype=none', 'sblaster oplmode=opl2']


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pins(path):
    result = {}
    for line in path.read_text().splitlines():
        digest, name = line.split('  ', 1)
        if name in result or len(digest) != 64:
            raise ValueError('MANIFEST / INVALID ENTRY: ' + name)
        result[name] = digest
    return result


def hashes(directory):
    result = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise ValueError('OUTPUT / SYMLINK: ' + str(path))
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = sha256(path)
    return result


def keep_output(output, destination):
    """Move output to destination; a differing previous tree moves to .replaced/."""
    if destination.is_symlink():
        raise ValueError('DESTINATION / SYMLINK')
    if destination.exists():
        if destination.is_dir() and hashes(destination) == hashes(output):
            shutil.rmtree(output)
            return
        backup = ROOT / '.replaced'
        backup.mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix=destination.name + '-', dir=backup))
        destination.rename(holder / destination.name)
        print('Previous output retained at', (holder / destination.name).relative_to(ROOT))
    destination.parent.mkdir(parents=True, exist_ok=True)
    output.rename(destination)


def verify_disks():
    expected = pins(ROOT / 'manifest/dos-disks.sha256')
    actual = {name: sha256(DISKS / name) for name in IMAGES if (DISKS / name).is_file()}
    if actual != expected:
        raise ValueError('DISKS / SHA-256 OR FILE SET MISMATCH; run make dos-disks')


def expected_tree(variant):
    expected = pins(ROOT / 'manifest/dos-installed.sha256')
    if variant == 'adlib':
        expected.update(pins(ROOT / 'manifest/dos-configured-adlib.sha256'))
    return expected


def verify_tree(directory, variant='sb'):
    actual = hashes(directory)
    expected = expected_tree(variant)
    if actual != expected:
        changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise ValueError(f'{variant.upper()} TREE / SHA-256 OR FILE SET MISMATCH: ' + ', '.join(changed[:20]))
    return actual


def pinned_tree(variant):
    source = INSTALLED / 'UW' if variant == 'sb' else CONFIGURED / variant / 'UW'
    verify_tree(source, variant)
    return source


def new_run(kind, name):
    name = name or f'{kind}-' + time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:8]
    if any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in name):
        raise ValueError('RUN / INVALID NAME')
    run = RUNS / name
    if run.exists():
        raise ValueError('RUN / ALREADY EXISTS; choose a new run name')
    (run / 'c').mkdir(parents=True)
    (run / 'capture').mkdir()
    return run


def dosbox(run, drive_c, script, commands, limit_ms, deadline, machine=MACHINE, window=False):
    """Run the emulator. Headless: until the script's DONE, anything else a named failure.
    Window: start it and return the process."""
    settings = list(machine)
    args = [str(DOSBOX), '-defaultconf', '-nomenu', '-fastlaunch', '-set', f'log logfile={run / "dosbox.log"}',
            '-set', f'dosbox captures={run / "capture"}']
    if not window:
        settings += ['cpu turbo=true', 'mixer nosound=true']
        args += ['-nogui', '-time-limit', str(limit_ms // 1000)]
    for setting in settings:
        args += ['-set', setting]
    args += ['-c', f'mount c "{drive_c}"']
    for command in commands:
        args += ['-c', command]
    env = dict(os.environ)
    if script:
        env.update(UW_SCRIPT=str(script), UW_SCRIPT_LOG=str(run / 'script.log'),
                   UW_SCREEN_LOG=str(run / 'screen.log'))
    if not window:
        env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
    pidfile = run / 'dosbox-x.pid'
    output = (run / 'session.log').open('wb')
    process = subprocess.Popen(args, cwd=run, env=env, stdout=output, stderr=subprocess.STDOUT)
    pidfile.write_text(str(process.pid) + '\n')
    if window:
        return process
    try:
        process.wait(timeout=deadline)
    except BaseException:
        # DOSBox-X ignores SIGTERM. The shared helper checks the pid's identity and kills it.
        subprocess.run(['/bin/bash', '-c', '. amiga/env.sh; . "$FSUAE_COMMON"; fsuae_kill_recorded "$1" dosbox-x',
                        'reference', str(pidfile)], cwd=ROOT, check=True)
        process.wait()
        raise ValueError(f'RUN / HOST DEADLINE {deadline}s; see {run.relative_to(ROOT)}')
    finally:
        output.close()
    log = (run / 'script.log').read_text() if (run / 'script.log').exists() else ''
    lines = log.splitlines()
    if not lines or lines[-1].split('\t')[1:] != ['DONE'] or '\tFAIL\t' in log:
        last = next((l for l in reversed(lines) if '\tBEGIN\t' in l), 'no step started')
        raise ValueError(f'RUN / SCRIPT NOT DONE (waiting at: {last.split(chr(9), 2)[-1]}); '
                         f'see {run.relative_to(ROOT)}')
    return int(lines[-1].split('\t')[0])


def print_manifest(entries):
    for name, digest in entries.items():
        print(digest + '  ' + name)


def install_game(name, show_manifest, images=IMAGES, limit_ms=1_200_000):
    verify_emulator()
    verify_disks()
    run = new_run('install', name)
    disks = ' '.join(f'"{DISKS / image}"' for image in images)
    done = dosbox(run, run / 'c', ROOT / 'tools/dos/install.script',
                  [f'imgmount a {disks} -t floppy', 'a:', 'install.exe'], limit_ms, 900)
    output = run / 'c/UW'
    if show_manifest:
        return print_manifest(hashes(output))
    result = verify_tree(output)
    staged = Path(tempfile.mkdtemp(prefix='installed-', dir=ROOT / 'tmp'))
    shutil.copytree(output, staged / 'UW', copy_function=shutil.copy2)
    keep_output(staged, INSTALLED)
    verify_tree(INSTALLED / 'UW')
    print(f'INSTALL PASS: original INSTALL.EXE finished at {done} ms emulated; '
          f'{len(result)} files verified in', INSTALLED.relative_to(ROOT))


def configure_game(name, show_manifest):
    verify_emulator()
    run = new_run('configure', name)
    shutil.copytree(pinned_tree('sb'), run / 'c/UW', copy_function=shutil.copy2)
    dosbox(run, run / 'c', ROOT / 'tools/dos/configure-adlib.script', ['c:', 'cd \\uw', 'install'],
           300_000, 300, machine=ADLIB_MACHINE)
    output = run / 'c/UW'
    if show_manifest:
        installed = pins(ROOT / 'manifest/dos-installed.sha256')
        return print_manifest({k: v for k, v in hashes(output).items() if installed.get(k) != v})
    result = verify_tree(output, 'adlib')
    staged = Path(tempfile.mkdtemp(prefix='configured-', dir=ROOT / 'tmp'))
    shutil.copytree(output, staged / 'UW', copy_function=shutil.copy2)
    keep_output(staged, CONFIGURED / 'adlib')
    verify_tree(CONFIGURED / 'adlib/UW', 'adlib')
    print(f'CONFIGURE PASS: AdLib selected; {len(result)} files verified in',
          (CONFIGURED / 'adlib').relative_to(ROOT))


def compare():
    """Installed files against the LHA members, by SHA-256 (manifest/dos-lha-members.sha256)."""
    installed = pins(ROOT / 'manifest/dos-installed.sha256')
    members = {}
    for archive_member, digest in pins(ROOT / 'manifest/dos-lha-members.sha256').items():
        members.setdefault(digest, []).append(archive_member)
    equal = {k: members[v] for k, v in installed.items() if v in members}
    other = sorted(k for k in installed if k not in equal)
    print(f'{len(equal)} of {len(installed)} installed files equal an LHA member byte for byte.')
    print('Not from a member:' if other else 'Every installed file is a member.')
    for name in other:
        print('  ' + name)


def play_copy(variant, fresh):
    destination = PLAY / variant
    if destination.exists() and fresh:
        backup = ROOT / '.replaced'
        backup.mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix=f'play-{variant}-', dir=backup))
        destination.rename(holder / variant)
        print('Previous play copy retained at', (holder / variant).relative_to(ROOT))
    if not destination.exists():
        staged = Path(tempfile.mkdtemp(prefix='play-', dir=ROOT / 'tmp'))
        shutil.copytree(pinned_tree(variant), staged / 'UW', copy_function=shutil.copy2)
        destination.parent.mkdir(parents=True, exist_ok=True)
        staged.rename(destination)
    return destination


def seed_play(drive, milestone):
    import csv
    import reference
    import seeds
    with reference.TABLE.open() as f:
        rows = {r['name']: r for r in csv.DictReader(f)}
    if milestone not in rows:
        raise ValueError(f'unknown milestone {milestone}')
    pins = dict(reversed(line.split(None, 1)) for line in reference.PINS.read_text().splitlines())
    names = reference.writers(rows, milestone) + ([milestone] if seeds.saves(milestone) else [])
    paths = [p for w in names for p in seeds.pinned(w, pins)]
    paths = list({p.name: p for p in paths}.values())  # a later writer's slot replaces an earlier one's
    if not paths:
        raise ValueError(f'{milestone} writes and loads no save (reference/seeds.csv)')
    game = drive / 'UW'
    for path in paths:
        target = game / path.name
        if target.exists() and seeds.digests(target) != seeds.digests(path):
            backup = ROOT / '.replaced'
            backup.mkdir(exist_ok=True)
            holder = Path(tempfile.mkdtemp(prefix=f'play-{path.name}-', dir=backup))
            target.rename(holder / path.name)
            print(f'Previous {path.name} retained at', (holder / path.name).relative_to(ROOT))
        print(f'{path.name} from', path.relative_to(ROOT))
    seeds.place(paths, game)


def window(kind, variant, fresh, cycles, start=None):
    verify_emulator()
    drive = play_copy(variant, fresh)
    if start:
        seed_play(drive, start)
    run = new_run(kind, None)
    machine = MACHINE if variant == 'sb' else ADLIB_MACHINE
    if cycles:
        machine = [s for s in machine if not s.startswith('cpu cycles=')] + [f'cpu cycles=fixed {int(cycles)}']
    commands = ['c:', 'cd \\uw'] + (['uw'] if kind == 'play' else [])
    process = dosbox(run, drive, None, commands, 0, 0, machine=machine, window=True)
    print(f'{kind.upper()}: DOSBox-X pid {process.pid} on', drive.relative_to(ROOT),
          '(saves persist; FRESH=1 starts over); log in', run.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('command', choices=['install', 'configure', 'compare', 'play', 'shell'])
    parser.add_argument('--name', help='run directory name under ref/dosbox/runs')
    parser.add_argument('--print-manifest', action='store_true',
                        help='print the output hashes instead of verifying them')
    parser.add_argument('--images', help='comma-separated disk images for install (negative controls)')
    parser.add_argument('--limit-ms', type=int, default=1_200_000, help='emulated limit for install')
    parser.add_argument('--sound', choices=VARIANTS, default='sb')
    parser.add_argument('--fresh', action='store_true')
    parser.add_argument('--cycles', help='cycles per ms for play and shell')
    parser.add_argument('--from', dest='start', help='milestone whose pinned saves the play copy gets')
    args = parser.parse_args()
    try:
        if args.command == 'install':
            install_game(args.name, args.print_manifest, args.images.split(',') if args.images else IMAGES,
                         args.limit_ms)
        elif args.command == 'configure':
            configure_game(args.name, args.print_manifest)
        elif args.command == 'compare':
            compare()
        else:
            window(args.command, args.sound, args.fresh, args.cycles, args.start)
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
