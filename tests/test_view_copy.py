#!/usr/bin/env python3
"""The 3D view's copy to the shown page as a native (annotations/hle.csv service
view_copy, ports 3C5h; src/runtime/compute_view_copy.s) against the original x86.

    python3 tests/test_view_copy.py [--sabotage] [--plant TEXT]

The form of X-Wing's tests/test_starfield.py at b7314849. Each case: the original under
tools/compute_oracle.py with its unchained VGA model (compute_oracle.VGA) from the loop
head UW.EXE+01496 to the continuation +014DA, and the native in the 68k harness with the
runtime's VGA state mapped (rt_vga_planes, rt_vga_blocks, rt_vga_dirty, rt_vga_regs,
rt_vga_fast; rt_out8 the harness's port stub). compute_oracle.compare over all RAM, every
register, the live flags (all six at the continuation: emit.Program live_in), the code
write-address set; and the planes, the groups of 8 offsets marked (those written), the
dirty flag (any written) and the map mask (the native's one port write, the original's
last). The native must keep the segment bases and its stack. A declined case leaves every
register, flag, byte, plane and mark untouched and writes no port.

Entries: the recorded ones (tools/native_entries.py viewcopy UW.EXE+01496 1,57,1000
--milestones m05-level1,m09-turn: the first row of a copy, rows inside one; missing ones
fail), and synthetic ones on the first m05 entry (its RAM holds the original code): runs
of 0, 1, 2, 43, 79 and 80 pairs, one row (BP at or below the limit) to many, BP 0 and
7B50h, the limit -1, DI's and SI's runs ending at 10000h, DI wrapping between rows, SP 0,
random registers and table words; and each decline (TF, DF, ES, DS meeting the window, DX,
the write logic, no planes, the sequencer index, SP 1, a pair's byte, a RET inside a pair,
a pair past the region, BP, the limit, DI's run and SI's run one past 10000h).

--sabotage: plants in the native's source, each caught (--plant TEXT: only those whose
name holds it).
"""
from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
import m68k_diff as D  # noqa: E402
import uc as U  # noqa: E402
from tools import compute_oracle as O  # noqa: E402
from translator.ir import FLAG_BIT, FLAGS  # noqa: E402
from translator.lower import LOADSEG  # noqa: E402
from translator.support import equates  # noqa: E402

CS = LOADSEG + 0x90                 # UW.EXE+00900 is 0090:0000
FIRST, RESUME = 0x01496, 0x0BDA     # the row's hook (module offset) and continuation (IP)
CELLS, PAIRS, TABLE, LIMIT = 0x0BEC, 80, 0x095E, 0x3DF8
PAIR = bytes.fromhex('a483c603')
TAG, MILESTONES, HITS = 'viewcopy', ('m05-level1', 'm09-turn'), 3
TF, DF = 1 << FLAG_BIT['TF'], 1 << FLAG_BIT['DF']
STATUS6 = ('CF', 'PF', 'AF', 'ZF', 'SF', 'OF')

# the runtime's VGA state in the harness
VGA_AT = 0xD00000
SYMS = {'rt_vga_fast': VGA_AT, 'rt_vga_dirty': VGA_AT + 1, 'rt_vga_regs': VGA_AT + 4,
        'rt_vga_planes': VGA_AT + 0x10, 'rt_vga_blocks': VGA_AT + 0x100}
PLANES_AT = VGA_AT + 0x10000
GROUPS = 0x10000 // 8
PLANES = bytes(random.Random('planes').randrange(256) for _ in range(0x40000))

PLANTS = (
    ('no TF decline', '\ttst.b\tG_TF(a6)\n\tbne\tvc_no\n', ''),
    ('no DF decline', '\ttst.b\tG_DF(a6)\n\tbne\tvc_no\n', ''),
    ('no ES decline', '\tcmp.w\t#$a000,G_ES(a6)\n\tbne\tvc_no\n', ''),
    ('DS window narrowed', 'cmp.w\t#$1fff,d7', 'cmp.w\t#$0001,d7'),
    ('no DX decline', '\tcmp.w\t#$3c5,d2\n\tbne\tvc_no\n', ''),
    ('no write-logic decline', '\ttst.b\trt_vga_fast\n\tbeq\tvc_no\n', ''),
    ('no planes decline', '\ttst.l\trt_vga_planes\n\tbeq\tvc_no\n', ''),
    ('no sequencer-index decline', '\tcmp.b\t#2,rt_vga_regs\t\t; seq_index, the struct\'s first byte (vga.c)\n\tbne\tvc_no\n', ''),
    ('no SP 1 decline', '\tcmp.w\t#1,d7\n\tbeq\tvc_no\t\t\t; SP 1\n', ''),
    ('a pair past the region', 'cmp.w\t#VC_PAIRS,d0', 'cmp.w\t#VC_PAIRS+1,d0'),
    ('no RET check', '\tbne\tvc_out\n\tmove.w\td5,d2\n', '\tmove.w\td5,d2\n'),
    ('BP bound widened', 'cmp.w\t#$7b50,d2', 'cmp.w\t#$7fff,d2'),
    ('limit bound widened', 'cmp.w\t#-1,d6', 'cmp.w\t#-2,d6'),
    ('no DI run check', '\tbhi\tvc_out\t\t\t; DI\'s run\n', ''),
    ('no SI run check', '\tbhi\tvc_out\t\t\t; SI\'s run\n', ''),
    ('bytes not reversed', '\tswap\td7\n\tror.w\t#8,d7\n\tmove.l\td7,(a5)+', '\tswap\td7\n\tmove.l\td7,(a5)+'),
    ('source off by one', '\taddq.l\t#1,a0\n\tsuba.l\td6,a0', '\tsuba.l\td6,a0'),
    ('BX not reloaded', 'move.w\t(12+2,sp),d3', 'move.w\t(12,sp),d3'),
    ('no marks', '.mark:\tst\t(a4,d7.l)', '.mark:\tnop'),
    ('last group unmarked', '\tsubq.l\t#1,d1\n\tlsr.l\t#3,d1', '\tsubq.l\t#8,d1\n\tlsr.l\t#3,d1'),
    ('not dirty', '\tst\trt_vga_dirty\n', ''),
    ('one row too few', '\tble.s\t.rows\n\tmove.w\td2,d1\n\tsub.w\td6,d1\n',
     '\tble.s\t.rows\n\tmove.w\td2,d1\n\tsub.w\td6,d1\n\tsubq.w\t#1,d1\n\tbne.s\t.rows\n\tmoveq\t#1,d1\n'),
    ('CX not the last row\'s', '\tmove.w\td6,d1\t\t\t; CX\n', ''),
    ('SI wrong', 'lsl.w\t#2,d7\n\tadd.w\td6,d7', 'lsl.w\t#1,d7\n\tadd.w\td6,d7'),
    ('DI wrong', '\tsub.w\t#80,d7\n\tadd.w\td0,d7', '\tadd.w\td0,d7'),
    ('AF not finished', '\tmove.b\td6,G_PF(a6)\n\teor.b\td6,G_AF(a6)\n', '\tmove.b\td6,G_PF(a6)\n'),
    ('flags of the wrong compare', '\tsub.w\td7,d6\n\tmove.w\tccr,G_FL(a6)', '\tsub.w\td6,d7\n\tmove.w\tccr,G_FL(a6)'),
    ('AL kept', '\tmove.b\t#1,d0\t\t\t; AL\n', ''),
    ('wrong return IP', '#VC_RET,(-1,a2,d7.w)', '#VC_RET+4,(-1,a2,d7.w)'),
    ('wrong map mask', '\tmoveq\t#1,d6\n\tjsr\trt_out8', '\tmoveq\t#2,d6\n\tjsr\trt_out8'),
    ('no port write', '\tjsr\trt_out8\t\t\t; the map mask 1\n', ''),
)

EXPECTED: dict = {}


def put(ram, linear, value):
    ram[linear] = value & 0xff
    ram[linear + 1] = value >> 8 & 0xff


def native_binary(work: Path, text: str) -> bytes:
    body = [line for line in text.split('\n')
            if not line.strip().startswith(('include', 'xdef', 'xref', 'section'))]
    src = [equates()] + [f'{n}\tequ\t${a:x}' for n, a in D.STUB_AT.items()]
    src += [f'{n}\tequ\t${a:x}' for n, a in SYMS.items()]
    src += [f'\torg\t${D.CODE:x}', f'\tmove.l\t#${CS:x},d6', '\tjsr\trt_hle_view_copy',
            '\tjmp\tT_END'] + body
    return D.assemble('\n'.join(src), work / 'native.bin')


def native(binary: bytes, ram, regs: dict, vga: dict):
    m = D.M68k(ram)
    try:
        m.load(binary)
        e = m.e
        e.map(VGA_AT, 0x50000)
        e.write(SYMS['rt_vga_fast'], bytes([vga['fast']]))
        e.write(SYMS['rt_vga_regs'], bytes([vga['seq_index'], 0x08]))
        e.write(SYMS['rt_vga_planes'], (PLANES_AT if vga['planes'] else 0).to_bytes(4, 'big'))
        e.write(PLANES_AT, PLANES)
        O.watch_native(m)
        flags = {f: regs['flags'] >> FLAG_BIT[f] & 1 for f in FLAGS}
        got, fl, fx, mem, outs, writes, info = m.run(D.CODE,
            (regs, flags, regs['flags'] & 0xf000, regs['ip'], []), random.Random(7), irq=False)
        word = fx | sum(fl[f] << FLAG_BIT[f] for f in FLAGS)
        after = dict(planes=bytes(e.read(PLANES_AT, 0x40000)),
                     marked={k for k, b in enumerate(e.read(SYMS['rt_vga_blocks'], GROUPS)) if b},
                     dirty=e.read(SYMS['rt_vga_dirty'], 1)[0], outs=outs)
        return got, word, writes, m.gread(0, D.X.RAM), info, after
    finally:
        D.U.uc.uc_close(m.e.h)


def first_difference(a: bytes, b: bytes, what='RAM'):
    for k in range(len(a)):
        if a[k] != b[k]:
            return f'{what} {k:05x}: {a[k]:02x} {b[k]:02x}'
    return None


def case(binary, ram, regs, vga, handled, label, code, live):
    if handled and label not in EXPECTED:
        model = O.VGA(PLANES, vga['seq_index'], 0x08)
        result = O.run(ram, regs, (CS, RESUME), limit=4_000_000, vga=model)
        EXPECTED[label] = (result, model)
    got, word, writes, after, info, dev = native(binary, ram, regs, vga)
    assert not info['err'] and info['stop'] == 'T_END', (label, info['stop'], info['err'])
    assert info['a7'] == D.STACK - 0x100, (label, 'native stack')
    bases = {a: D.TOP - got[s] * 16 - 0x7fff for s, a in (('es', 'a1'), ('ss', 'a2'), ('ds', 'a3'))}
    assert info['segbase'] == bases, (label, 'segment bases')
    d7 = info['d7.l']
    if not handled:
        assert d7 == 0, (label, 'not declined', d7)
        got.update(cs=regs['cs'], ip=regs['ip'])
        assert got == {k: v for k, v in regs.items() if k != 'flags'}, (label, 'registers changed')
        entry = regs['flags'] & 0xf000 | sum(regs['flags'] & 1 << FLAG_BIT[f] for f in FLAGS)
        assert word == entry, (label, 'flags changed', hex(word), hex(entry))
        assert not writes and after == bytes(ram), (label, 'memory changed')
        assert dev['planes'] == PLANES and not dev['marked'] and not dev['dirty'], (label, 'VGA changed')
        assert not dev['outs'] and not info['ems'], (label, 'runtime called', dev['outs'], info['ems'])
        return
    expected, model = EXPECTED[label]
    assert d7 == 1, (label, 'declined or wrong resume', d7)
    got.update(cs=CS, ip=RESUME)
    actual = dict(registers=got, flags=word, writes=writes, ram=after)
    errors = O.compare(expected, actual, live, code)
    assert not errors, (label, errors, {k: (hex(v), hex(actual['registers'].get(k, -1)))
                                        for k, v in expected['registers'].items()
                                        if actual['registers'].get(k) != v},
                        first_difference(expected['ram'], after))
    assert dev['planes'] == bytes(model.planes), (label, 'planes',
                                                  first_difference(bytes(model.planes), dev['planes'], 'plane byte'))
    assert dev['marked'] == {a >> 3 for a in model.written}, (label, 'marks')
    assert bool(dev['dirty']) == bool(model.written), (label, 'dirty')
    assert model.outs and dev['outs'] == [(0x3c5, 8, model.map_mask)], (label, 'map mask', dev['outs'])
    assert not info['ems'], (label, 'EMS', info['ems'])


def entries():
    out = []
    for milestone in MILESTONES:
        for k in range(HITS):
            path = ROOT / f'ref/dosbox/runs/native-{TAG}-{milestone}/trace/snap-entry{k}'
            if not path.exists():
                raise SystemExit(f'{path.relative_to(ROOT)} missing: tools/native_entries.py {TAG} '
                                 f'UW.EXE+{FIRST:05x} 1,57,1000 --milestones {",".join(MILESTONES)}')
            ram, regs = O.load_entry(path)
            if (regs['cs'], regs['ip']) != (CS, FIRST - 0x900):
                raise SystemExit(f'{path}: not at UW.EXE+{FIRST:05X}')
            out.append((f'{milestone}/entry{k}', ram, regs))
    return out


PLAIN = dict(fast=1, planes=1, seq_index=2)


def synthetic(base_ram, base_regs):
    out = []
    rng = random.Random('view_copy')
    cs, ss = base_regs['cs'] * 16, base_regs['ss'] * 16
    status = base_regs['flags'] & ~(TF | DF)   # the declines' flags

    def row(label, n=43, bp=0x70, limit=0, bx=0x05fd, cxs=None, regs=None, vga=None,
            handled=True, cells=None):
        ram = bytearray(base_ram)
        code = bytearray(PAIR * PAIRS + b'\xc3')
        if n <= PAIRS:
            code[4 * n] = 0xc3
        if cells:
            cells(code)
        ram[cs + CELLS:cs + CELLS + len(code)] = code
        put(ram, ss + LIMIT, limit & 0xffff)
        passes = [bp] if bp <= limit else list(range(bp, limit, -1))
        for k, b in enumerate(passes):
            cx = cxs(k) if cxs else rng.randrange(0x10000 - 4 * max(n, 1) + 1)
            put(ram, ss + 2 * b + TABLE, cx)
        r = dict(base_regs, ax=rng.randrange(1 << 16), cx=rng.randrange(1 << 16),
                 si=rng.randrange(1 << 16), di=rng.randrange(1 << 16), bx=bx, bp=bp,
                 flags=rng.randrange(1 << 16) & 0x08d5 | 0x7202)   # random status, IF
        r.update(regs or {})
        out.append((label, O.CapturedRAM(bytes(ram), base_ram.captured_bytes, base_ram.holes),
                    r, dict(PLAIN, **(vga or {})), handled))

    for n in (0, 1, 2, 43, 79, 80):
        row(f'{n} pairs', n=n)
    row('one row: BP at the limit', bp=5, limit=5)
    row('one row: BP below the limit', bp=3, limit=7)
    row('BP 0, the limit -1', bp=0, limit=-1)
    row('BP 2, the limit -1', bp=2, limit=-1)
    row('BP 7B50h', bp=0x7b50, limit=0x7b4e)
    row('DI ends at 10000h', n=43, bp=1, limit=0, bx=0x10000 - 43)
    row('DI wraps between rows', n=8, bp=3, limit=0, bx=0xffb0)
    row('SI ends at 10000h', n=43, bp=2, limit=0, cxs=lambda k: 0x10000 - 4 * 43)
    row('SP 0', regs=dict(sp=0))
    row('SP 2', regs=dict(sp=2))
    for k in range(6):   # up to 200 rows whose runs stay below 10000h
        row(f'random {k}', n=rng.randrange(PAIRS + 1), bp=rng.randrange(200), limit=-1 if k == 3 else 0,
            bx=rng.randrange(0x10000 - 80 * 201 - PAIRS))
    # declines
    row('TF', regs=dict(flags=status | TF), handled=False)
    row('DF', regs=dict(flags=status | DF), handled=False)
    row('ES 9000h', regs=dict(es=0x9000), handled=False)
    row('DS 9001h', regs=dict(ds=0x9001), handled=False)
    row('DS AFFFh', regs=dict(ds=0xafff), handled=False)
    row('DX 3C4h', regs=dict(dx=0x3c4), handled=False)
    row('the write logic not plain', vga=dict(fast=0), handled=False)
    row('no planes', vga=dict(planes=0), handled=False)
    row('the sequencer index 4', vga=dict(seq_index=4), handled=False)
    row('SP 1', regs=dict(sp=1), handled=False)
    row('a pair\'s byte', cells=lambda c: c.__setitem__(4 * 7 + 3, 0x04), handled=False)
    row('RET inside a pair', n=PAIRS + 1, cells=lambda c: c.__setitem__(4 * 9 + 2, 0xc3), handled=False)
    row('a pair past the region', n=PAIRS + 1,
        cells=lambda c: c.__setitem__(slice(4 * PAIRS, 4 * PAIRS + 5), PAIR + b'\xc3'), handled=False)
    row('BP 7B51h', bp=0x7b51, limit=0x7b50, handled=False)
    row('BP 8000h', bp=0x8000, limit=0x7fff, handled=False)
    row('the limit -2', bp=0, limit=-2, handled=False)
    row('DI one past 10000h', n=43, bp=1, limit=0, bx=0x10000 - 42, handled=False)
    row('SI one past 10000h', n=43, bp=2, limit=0, cxs=lambda k: 0x10000 - 4 * 43 + k, handled=False)
    return out


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sabotage', action='store_true')
    ap.add_argument('--plant', default='')
    args = ap.parse_args()
    from translator import emit
    import m68k_blocks as B
    p = emit.Program()
    n = ('UW.EXE', FIRST)
    if p.hle.get(n, (None, None))[1] != 'rt_hle_view_copy' or n not in p.compute_rows \
            or p.compute_ports.get(n) != (0x3c5,):
        raise SystemExit(f'view_copy: no compute row at UW.EXE+{FIRST:05X} with ports 3c5 in annotations/hle.csv')
    if p.hle[n][0] != ('UW.EXE', RESUME + 0x900):
        raise SystemExit('view_copy: the continuation is not +014DA')
    live = tuple(sorted(p.live_in[p.hle[n][0]]))
    if set(live) - set(STATUS6):
        raise SystemExit(f'view_copy: live at the continuation {live}')
    code = O.code_addresses(p, B.SEG0)
    recorded = entries()
    cases = [(label, ram, regs, PLAIN, True) for label, ram, regs in recorded]
    cases += synthetic(recorded[0][1], recorded[0][2])
    text = (ROOT / 'src/runtime/compute_view_copy.s').read_text()
    missed = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        binary = native_binary(work, text)
        for label, ram, regs, vga, handled in cases:
            case(binary, ram, regs, vga, handled, label, code, live)
        print(f'view_copy: {len(cases)} cases ({len(recorded)} recorded) equal the original or declined '
              f'(live {",".join(live)})', flush=True)
        if args.sabotage:
            for plant, old, new in PLANTS:
                if args.plant not in plant:
                    continue
                if text.count(old) != 1:
                    raise SystemExit(f'plant {plant!r}: its text occurs {text.count(old)} times')
                try:
                    planted = native_binary(work, text.replace(old, new))
                    for label, ram, regs, vga, handled in cases:
                        case(planted, ram, regs, vga, handled, label, code, live)
                except AssertionError as e:
                    print(f'caught {plant}: {str(e)[:90]}', flush=True)
                    continue
                missed.append(plant)
    if missed:
        raise SystemExit(f'MISSED: {missed}')
    if args.sabotage:
        print('SABOTAGE PASS: every plant caught')
    return 0


if __name__ == '__main__':
    sys.exit(main())
