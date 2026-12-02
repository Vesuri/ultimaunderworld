#!/usr/bin/env python3
"""The renderer's span loops as natives (annotations/hle.csv services tex_span,
table_span, shade_run, shade_dither; src/runtime/compute_tex_span.s, compute_shade.s)
against the original x86.

    python3 tests/test_span_natives.py [NATIVE ...] [--sabotage] [--plant TEXT]

The form of X-Wing's tests/test_starfield.py at b7314849. Each case: the original under
tools/compute_oracle.py from the entry to the row's continuation, and the native in the
68k harness; compute_oracle.compare over all RAM, every register, the live flags (none
at any of the four continuations: emit.Program live_in) and the code write-address set.
The native must keep the segment bases and its stack. A declined case must leave every
register, flag and byte untouched (d7 = 0) and call no runtime.

Entries per native: the recorded ones (tools/native_entries.py TAG MODULE+HEX
1,997,100003 --milestones m05-level1,m09-turn; missing ones fail), and synthetic ones
built on the first m05 entry (its RAM holds the original code): random registers, the
patched operands of each sign (the filler's masks and any), counts 1, 2, random, 0
(65536 passes) where the run fits, runs to their segment's end, offsets wrapping, and each
decline (TF, DF where the loop has a string instruction, a run one past its segment's
end). The original's results are computed once and kept for the plants.

--sabotage: plants in each native's source, each caught (--plant TEXT: only those whose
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
from tools import compute_oracle as O  # noqa: E402
from translator.ir import FLAG_BIT, FLAGS  # noqa: E402
from translator.lower import LOADSEG  # noqa: E402
from translator.support import equates  # noqa: E402

CS = LOADSEG + 0x90                 # the renderer's code segment (UW.EXE+00900 is 0090:0000)
HANDLED = 1                         # d7: the row's continuation
HITS = 3
MILESTONES = ('m05-level1', 'm09-turn')
LIVE = ()                           # no flag is live at any continuation (emit.Program live_in)
TF, DF = 1 << FLAG_BIT['TF'], 1 << FLAG_BIT['DF']


def put(ram, linear, value):
    ram[linear] = value & 0xff
    ram[linear + 1] = value >> 8 & 0xff


def r16(rng):
    return rng.randrange(1 << 16)


# ---- tex_span: UW.EXE+00BDF ------------------------------------------------------------

def tex_cases(span, rng, flags):
    ops = lambda **o: dict(dict(mask=rng.choice((0xff00, 0x7f00, 0x3f00, r16(rng))), dx=r16(rng),
                                bp=r16(rng), ax=r16(rng)), **o)
    regs = lambda **r: dict(dict(ax=r16(rng), dx=r16(rng), bp=r16(rng), bx=r16(rng), si=r16(rng),
                                 cx=rng.randrange(1, 320), di=rng.randrange(0x8000)), **r)
    for k in range(24):
        span(f'random {k}', ops(), regs())
    span('count 1', ops(), regs(cx=1))
    span('count 2', ops(), regs(cx=2))
    span('to ES\'s end', ops(), regs(cx=0x100, di=0xff00))
    span('count 0 at DI 0', ops(), regs(cx=0, di=0))
    span('SI wraps', ops(mask=0xffff, ax=1, bp=0), regs(ax=0xfff0, bx=0x00ff, cx=40))
    span('a carry every pass', ops(bp=0xffff, ax=0), regs(bp=0x8000, cx=64))
    span('no carry', ops(bp=0, ax=0x0101), regs(cx=64))
    span('negative steps', ops(dx=0xff80, ax=0xfffe, bp=0x9000), regs(cx=200))
    span('TF', ops(), regs(flags=flags | TF), handled=False)
    span('DF', ops(), regs(flags=flags | DF), handled=False)
    span('one past ES\'s end', ops(), regs(cx=0x101, di=0xff00), handled=False)
    span('count 0 at DI 1', ops(), regs(cx=0, di=1), handled=False)


TEX_PLANTS = (
    ('BL from DL', '\tlsr.w\t#8,d7\n\tmove.b\td7,d3', '\tnop\n\tmove.b\td7,d3'),
    ('the mask ignored', '\tand.w\td4,d7\n', '\n'),
    ('BX not added', '\tadd.w\td3,d7\t\t\t; SI\n', '\n'),
    ('the byte from DS:SI+1', '\tmove.b\t(a3,d7.w),-(a5)', '\tmove.b\t(-1,a3,d7.w),-(a5)'),
    ('DX not stepped', '\tadd.w\ta0,d2\t\t\t; DX += step\n', '\n'),
    ('BP not stepped', '\tadd.w\ta2,d5\t\t\t; BP += step: X the carry\n', '\tand.b\t#$ef,ccr\n'),
    ('the carry dropped', '\taddx.w\td6,d0\t\t\t; AX += step + carry', '\tadd.w\td6,d0'),
    ('BP left unconverted', '\teori.w\t#$7fff,d5\n\teori.w\t#$7fff,d7\n', '\teori.w\t#$7fff,d7\n'),
    ('SI not past the last byte', '\taddq.w\t#1,d7\n\tmovea.w\td7,a4', '\tmovea.w\td7,a4'),
    ('DI not advanced', '\tadd.w\t(sp)+,d7\n\tmovea.w\td7,a5', '\tmove.w\t(sp)+,d7\n\tmovea.w\td7,a5'),
    ('the mask from the DX step', '\tmove.w\t(-MASK_IP-1,a0),d4', '\tmove.w\t(-DX_IP-1,a0),d4'),
    ('one pass short', '\tsubq.w\t#1,d1\n\tbne.s\t.pass',
     '\tsubq.w\t#1,d1\n\tbeq.s\t.out\n\tsubq.w\t#1,d1\n\tbne.s\t.pass\n.out:'),
    ('TF not declined', '\ttst.b\tG_TF(a6)\n\tbne\t.no\n', '\n'),
    ('DF not declined', '\ttst.b\tG_DF(a6)\n\tbne\t.no\n', '\n'),
    ('the end of ES not declined', '\tcmp.l\t#$ffff,d7\n\tbhi\t.no\n', '\n'),
    ('d7 not the continuation', '\tmovem.l\t(sp)+,d4/a1-a2\n\tmoveq\t#1,d7',
     '\tmovem.l\t(sp)+,d4/a1-a2\n\tmoveq\t#2,d7'),
)


# ---- table_span: UW.EXE+0112C ----------------------------------------------------------

def table_cases(span, rng, flags):
    ops = lambda **o: dict(dict(mask=rng.choice((0xff00, 0x7f00, 0x3f00, r16(rng))), bp=r16(rng),
                                dx=r16(rng)), **o)
    regs = lambda **r: dict(dict(ax=r16(rng), dx=r16(rng), bp=r16(rng), bx=r16(rng),
                                 si=rng.randrange(0x8000), cx=rng.randrange(1, 320),
                                 di=rng.randrange(0x8000)), **r)
    for k in range(24):
        span(f'random {k}', ops(), regs())
    span('count 1', ops(), regs(cx=1))
    span('count 2', ops(), regs(cx=2))
    span('to SS\'s end', ops(), regs(cx=0x100, si=0xff00))
    span('to ES\'s end', ops(), regs(cx=0x100, di=0xff00))
    span('count 0 at SI and DI 0', ops(), regs(cx=0, si=0, di=0))
    span('the lookup wraps', ops(mask=0xffff), regs(dx=0xffc0, cx=80))
    span('a carry every pass', ops(bp=0xffff, dx=0), regs(bp=0x8000, cx=64))
    span('negative steps', ops(bp=0x9000, dx=0xff00), regs(cx=200))
    span('TF', ops(), regs(flags=flags | TF), handled=False)
    span('DF', ops(), regs(flags=flags | DF), handled=False)
    span('one past SS\'s end', ops(), regs(cx=0x101, si=0xff00), handled=False)
    span('one past ES\'s end', ops(), regs(cx=0x101, di=0xff00), handled=False)


TABLE_PLANTS = (
    ('BX not masked', '\tand.w\td4,d3\t\t\t; BX = DX and mask\n', '\n'),
    ('AL signed', '\tmoveq\t#0,d7\n\tmove.b\t-(a4),d7\t\t; LODSB SS:\n',
     '\tmove.b\t-(a4),d7\n\text.w\td7\n'),
    ('the source from DS', '\tmove.b\t-(a4),d7\t\t; LODSB SS:', '\tmove.b\t-(a4),d7\n\tmove.b\t(a3,d7.w),d7'),
    ('XLAT skipped', '\tmove.b\t(a3,d7.w),d0\t\t; XLAT\n', '\tmove.b\td7,d0\n'),
    ('BP not stepped', '\tadd.w\ta0,d5\t\t\t; BP += step: X the carry\n', '\tand.b\t#$ef,ccr\n'),
    ('the carry dropped', '\taddx.w\td6,d2\t\t\t; DX += step + carry', '\tadd.w\td6,d2'),
    ('SI not advanced', '\tadd.w\td6,d7\n\tmovea.w\td7,a4\t\t\t; SI + count', '\tmovea.w\td7,a4'),
    ('DI not advanced', '\tadd.w\td6,d7\n\tmovea.w\td7,a5\t\t\t; DI + count', '\tmovea.w\td7,a5'),
    ('the steps swapped', '\tmove.w\t(-TS_DX-1,a0),d6\t; DX\'s step', '\tmove.w\t(-TS_BP-1,a0),d6'),
    ('TF not declined', 'rt_hle_table_span:\n\ttst.b\tG_TF(a6)\n\tbne\tts_no\n', 'rt_hle_table_span:\n'),
    ('DF not declined', '\ttst.b\tG_DF(a6)\n\tbne\tts_no\n', '\n'),
    ('the end of SS not declined', '\tRUNEND\ta4,d1\t\t\t; SI\'s last\n\tcmp.l\t#$ffff,d7\n\tbhi\tts_no\n', '\n'),
    ('the end of ES not declined', '\tRUNEND\ta5,d1\t\t\t; DI\'s last\n\tcmp.l\t#$ffff,d7\n\tbhi\tts_no\n', '\n'),
)


# ---- shade_run: UW.EXE+01867 ------------------------------------------------------------

def run_cases(span, rng, flags):
    regs = lambda **r: dict(dict(ax=r16(rng), dx=r16(rng), bp=r16(rng), bx=r16(rng), si=r16(rng),
                                 cx=rng.randrange(1, 320), di=rng.randrange(0x8000)), **r)
    for k in range(24):
        span(f'random {k}', {}, regs())
    span('count 1', {}, regs(cx=1))
    span('count 2', {}, regs(cx=2))
    span('to DS\'s end', {}, regs(cx=0x100, di=0xff00))
    span('count 0 at DI 0', {}, regs(cx=0, di=0))
    span('the table offset wraps', {}, regs(dx=0xff00 | r16(rng) & 0xff, cx=80))
    span('DF set (no string op)', {}, regs(flags=flags | DF))
    span('TF', {}, regs(flags=flags | TF), handled=False)
    span('one past DS\'s end', {}, regs(cx=0x101, di=0xff00), handled=False)


RUN_PLANTS = (
    ('DL not read', '\tmove.b\t(a0),d2\t\t\t; DL = DS:[DI]\n', '\n'),
    ('the table offset dropped', '\tadd.w\t#SHADES,d7\n', '\n'),
    ('the byte not stored', '\tmove.b\td6,(a0)\t\t\t; DS:[DI] = BH\n', '\n'),
    ('BH not the last byte', '\tlsl.w\t#8,d6\n\tmove.b\td3,d6\n\tmove.w\td6,d3\t\t\t; BH the last byte stored\n', '\n'),
    ('DI not advanced', '\tadd.w\td7,a5\t\t\t; DI + count (its low word)\n\tmoveq\t#1,d7\n\trts\nsr_no:',
     '\tmoveq\t#1,d7\n\trts\nsr_no:'),
    ('TF not declined', 'rt_hle_shade_run:\n\ttst.b\tG_TF(a6)\n\tbne\tsr_no\n', 'rt_hle_shade_run:\n'),
    ('the end of DS not declined', '\tRUNEND\ta5,d1\t\t\t; DI\'s last\n\tcmp.l\t#$ffff,d7\n\tbhi\tsr_no\n', '\n'),
)


# ---- shade_dither: UW.EXE+0195E ---------------------------------------------------------

def dither_cases(span, rng, flags):
    regs = lambda **r: dict(dict(ax=rng.randrange(1, 320), dx=r16(rng), cx=r16(rng), bp=r16(rng),
                                 bx=r16(rng), si=rng.choice((0x696e, r16(rng))),
                                 di=rng.randrange(0x8000)), **r)
    for k in range(24):
        span(f'random {k}', {}, regs())
    span('count 1', {}, regs(ax=1))
    span('count 2', {}, regs(ax=2))
    span('count 3', {}, regs(ax=3))
    span('to DS\'s end', {}, regs(ax=0x100, di=0xff00))
    span('count 0 at DI 0', {}, regs(ax=0, di=0))
    span('the table offset wraps', {}, regs(si=0xffff, ax=60))
    span('TF', {}, regs(flags=flags | TF), handled=False)
    span('one past DS\'s end', {}, regs(ax=0x101, di=0xff00), handled=False)


DITHER_PLANTS = (
    ('BH from DL', '\tmove.w\td2,d3\t\t\t; BH = DH\n', '\tmove.w\td2,d3\n\tlsl.w\t#8,d3\n'),
    ('CH not used', '\tmove.w\td1,d3\t\t\t; BH = CH\n', '\tmove.w\td2,d3\n'),
    ('SI not added', '\tadd.w\ta4,d7\t\t\t; BX + SI\n', '\n'),
    ('DX not stepped', '\tadd.w\td6,d2\t\t\t; DX += BP\n', '\n'),
    ('CX not stepped', '\tadd.w\td6,d1\t\t\t; CX += BP\n', '\n'),
    ('BP unconverted', '\tmove.w\td5,d6\n\teori.w\t#$7fff,d6\t\t; BP\n', '\tmove.w\td5,d6\n'),
    ('the odd exit skipped', '\tsubq.w\t#1,d0\n\tbeq.s\t.out\n', '\tsubq.w\t#1,d0\n'),
    ('BL not the byte read', '\tmove.b\td3,d7\n\tmove.w\td7,d3\t\t\t; BX: BH it, BL the byte read\n',
     '\tmove.w\td7,d3\n'),
    ('DI not advanced', '\tadd.w\td7,a5\t\t\t; DI + count (its low word)\n\tmoveq\t#1,d7\n\trts\nsd_no:',
     '\tmoveq\t#1,d7\n\trts\nsd_no:'),
    ('TF not declined', 'rt_hle_shade_dither:\n\ttst.b\tG_TF(a6)\n\tbne\tsd_no\n', 'rt_hle_shade_dither:\n'),
    ('the end of DS not declined', '\tRUNEND\ta5,d0\t\t\t; DI\'s last\n\tcmp.l\t#$ffff,d7\n\tbhi\tsd_no\n', '\n'),
)


NATIVES = {
    'tex_span': dict(source='compute_tex_span.s', tag='texspan', first=0x00BDF, resume=0x02F7,
                     operands={'mask': 0x02E3, 'dx': 0x02EC, 'bp': 0x02F0, 'ax': 0x02F3},
                     cases=tex_cases, plants=TEX_PLANTS),
    'table_span': dict(source='compute_shade.s', tag='tablespan', first=0x0112C, resume=0x0840,
                       operands={'mask': 0x0830, 'bp': 0x0838, 'dx': 0x083C},
                       cases=table_cases, plants=TABLE_PLANTS),
    'shade_run': dict(source='compute_shade.s', tag='shaderun', first=0x01867, resume=0x0F75,
                      operands={}, cases=run_cases, plants=RUN_PLANTS),
    'shade_dither': dict(source='compute_shade.s', tag='shadedither', first=0x0195E, resume=0x107C,
                         operands={}, cases=dither_cases, plants=DITHER_PLANTS),
}

EXPECTED: dict = {}


def native_binary(work: Path, text: str, service: str) -> bytes:
    body = [line for line in text.split('\n')
            if not line.strip().startswith(('include', 'xdef', 'xref', 'section'))]
    src = [equates()] + [f'{n}\tequ\t${a:x}' for n, a in D.STUB_AT.items()]
    src += [f'\torg\t${D.CODE:x}', f'\tmove.l\t#${CS:x},d6', f'\tjsr\trt_hle_{service}',
            '\tjmp\tT_END'] + body
    return D.assemble('\n'.join(src), work / 'native.bin')


def native(binary: bytes, ram, regs: dict):
    m = D.M68k(ram)
    try:
        m.load(binary)
        O.watch_native(m)
        flags = {f: regs['flags'] >> FLAG_BIT[f] & 1 for f in FLAGS}
        got, fl, fx, mem, outs, writes, info = m.run(D.CODE,
            (regs, flags, regs['flags'] & 0xf000, regs['ip'], []), random.Random(7), irq=False)
        word = fx | sum(fl[f] << FLAG_BIT[f] for f in FLAGS)
        return got, word, writes, m.gread(0, D.X.RAM), info
    finally:
        D.U.uc.uc_close(m.e.h)


def first_difference(a: bytes, b: bytes):
    for k in range(len(a)):
        if a[k] != b[k]:
            return f'RAM {k:05x}: {a[k]:02x} {b[k]:02x}'
    return None


def case(binary, ram, regs, handled, label, code, resume):
    if handled and label not in EXPECTED:
        EXPECTED[label] = O.run(ram, regs, resume, limit=2_000_000)
    expected = EXPECTED.get(label)
    got, word, writes, after, info = native(binary, ram, regs)
    assert not info['err'] and info['stop'] == 'T_END', (label, info['stop'])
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
        assert not info['ems'], (label, 'runtime called', info['ems'])
        return
    assert d7 == HANDLED, (label, 'declined or wrong resume', d7)
    got.update(cs=resume[0], ip=resume[1])
    actual = dict(registers=got, flags=word, writes=writes, ram=after)
    errors = O.compare(expected, actual, LIVE, code)
    assert not errors, (label, errors, {k: (hex(v), hex(actual['registers'].get(k, -1)))
                                        for k, v in expected['registers'].items()
                                        if actual['registers'].get(k) != v},
                        first_difference(expected['ram'], after))


def entries(name, n):
    out = []
    for milestone in MILESTONES:
        for k in range(HITS):
            path = ROOT / f'ref/dosbox/runs/native-{n["tag"]}-{milestone}/trace/snap-entry{k}'
            if not path.exists():
                raise SystemExit(f'{path.relative_to(ROOT)} missing: tools/native_entries.py {n["tag"]} '
                                 f'UW.EXE+{n["first"]:05x} 1,997,100003 --milestones {",".join(MILESTONES)}')
            ram, regs = O.load_entry(path)
            if (regs['cs'], regs['ip']) != (CS, n['first'] - 0x900):
                raise SystemExit(f'{path}: not at UW.EXE+{n["first"]:05X}')
            out.append((f'{name} {milestone}/entry{k}', ram, regs))
    return out


def synthetic(name, n, base_ram, base_regs):
    out = []
    rng = random.Random(name)
    cs = base_regs['cs'] * 16

    def span(label, ops, regs, handled=True):
        ram = bytearray(base_ram)
        for k, ip in n['operands'].items():
            put(ram, cs + ip, ops[k])
        r = dict(base_regs, **regs)
        out.append((f'{name} {label}', O.CapturedRAM(bytes(ram), base_ram.captured_bytes, base_ram.holes),
                    r, handled))

    n['cases'](span, rng, base_regs['flags'] & ~(TF | DF))
    return out


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('natives', nargs='*', default=list(NATIVES))
    ap.add_argument('--sabotage', action='store_true')
    ap.add_argument('--plant', default='')
    args = ap.parse_args()
    from translator import emit
    import m68k_blocks as B
    p = emit.Program()
    code = O.code_addresses(p, B.SEG0)
    missed = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        for name in args.natives:
            n = NATIVES[name]
            resume = (CS, n['resume'])
            if p.hle.get(('UW.EXE', n['first']), (None, None))[1] != f'rt_hle_{name}' or \
                    ('UW.EXE', n['first']) not in p.compute_rows:
                raise SystemExit(f'{name}: no compute row at UW.EXE+{n["first"]:05X} in annotations/hle.csv')
            if p.live_in[p.hle[('UW.EXE', n['first'])][0]] - set(LIVE):
                raise SystemExit(f'{name}: flags live at the continuation')
            recorded = entries(name, n)
            cases = [(label, ram, regs, True) for label, ram, regs in recorded]
            cases += synthetic(name, n, recorded[0][1], recorded[0][2])
            text = (ROOT / 'src/runtime' / n['source']).read_text()
            binary = native_binary(work, text, name)
            for label, ram, regs, handled in cases:
                case(binary, ram, regs, handled, label, code, resume)
            print(f'{name}: {len(cases)} cases ({len(recorded)} recorded) equal the original or declined',
                  flush=True)
            if not args.sabotage:
                continue
            for plant, old, new in n['plants']:
                if args.plant not in plant:
                    continue
                if text.count(old) != 1:
                    raise SystemExit(f'{name} plant {plant!r}: its text occurs {text.count(old)} times')
                try:
                    planted = native_binary(work, text.replace(old, new), name)
                    for label, ram, regs, handled in cases:
                        case(planted, ram, regs, handled, label, code, resume)
                except AssertionError as e:
                    print(f'caught {name}: {plant}: {str(e)[:90]}', flush=True)
                    continue
                missed.append(f'{name}: {plant}')
    if missed:
        raise SystemExit(f'MISSED: {missed}')
    if args.sabotage:
        print('SABOTAGE PASS: every plant caught')
    return 0


if __name__ == '__main__':
    sys.exit(main())
