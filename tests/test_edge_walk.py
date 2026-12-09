#!/usr/bin/env python3
"""The shaded polygon's edge walk as a native (annotations/hle.csv service edge_walk,
src/runtime/compute_edge_walk.s) against the original x86.

    python3 tests/test_edge_walk.py [--sabotage] [--plant TEXT]

The form of tests/test_shade_pass.py. Each case: the original under tools/compute_oracle.py
from UW.EXE+06A59 to its CALL of the shading pass at +06C01 (the row's continuation), and
the native in the 68k harness; compute_oracle.compare over all RAM, every register, the
flags live at +06C01 (emit.Program live_in) and the code write-address set. The native must
keep the segment bases and its stack. A declined case must leave every register, flag and
byte untouched (d7 = 0) and call no runtime; no case calls the EMS model (DS below D001h).

Entries: the recorded ones (tools/native_entries.py edgewalk UW.EXE+06a59 1,57,1000
--milestones m05-level1,m09-turn; missing ones fail), and synthetic vertex lists written
over the first m05 entry's (its RAM holds the original code): random polygons, flat edges
and all-flat polygons, one and two vertices, ties at the top and on a record's ends, y
below 0 past vertex 0 (clamped), all y above 1000 (ymin stays 1000), x and shade deltas
that wrap at 16 bits, a quotient of -8000h, the extent at 4000 rows, 64 vertices, the stack
below the vertices and past the records; the declines (TF, DF, ES or SS not DS, DS in the
VGA window, below the cell caches' limit and in the EMS frame, CX 0 and 65, vertex 0's y
below 0, the extent at 4001, SP below 4, in the vertices, in the variables and in the
records).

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
from tools import compute_oracle as O  # noqa: E402
from translator.ir import FLAG_BIT, FLAGS  # noqa: E402
from translator.lower import LOADSEG  # noqa: E402
from translator.support import equates  # noqa: E402

CS = LOADSEG + 0x90                 # the renderer's code segment (UW.EXE+00900 is 0090:0000)
FIRST = 0x06A59
ENTRY = (CS, 0x6159)                # UW.EXE+06A59
END = (CS, 0x6301)                  # UW.EXE+06C01, the CALL of the shading pass
HITS = 3
MILESTONES = ('m05-level1', 'm09-turn')
TF, DF = 1 << FLAG_BIT['TF'], 1 << FLAG_BIT['DF']
SYM_AT = 0xD00000
SOURCE = ROOT / 'src/runtime/compute_edge_walk.s'
VERTS, RECS = 0x415C, 0x5690

PLANTS = (
    ('TF not declined', '\ttst.b\tG_TF(a6)\n\tbne\tew_no\n', ''),
    ('DF not declined', '\ttst.b\tG_DF(a6)\n\tbne\tew_no\n', ''),
    ('ES not checked', '\tcmp.w\tG_ES(a6),d7\n\tbne\tew_no\n', ''),
    ('SS not checked', '\tcmp.w\tG_SS(a6),d7\n\tbne\tew_no\n', ''),
    ('the cell caches unchecked', '\tbcs\tew_no\t\t\t; below the cell caches\' limit', '\tnop'),
    ('the EMS frame unchecked', '\tbcc\tew_no\t\t\t; the EMS frame', '\tnop'),
    ('the VGA window unchecked', '\tcmp.w\t#$2fff,d7\n\tbcs\tew_no', '\tcmp.w\t#$0000,d7\n\tbcs\tew_no'),
    ('CX 0 not declined', '\tmove.w\td1,d6\n\tbeq\tew_no\n', '\tmove.w\td1,d6\n'),
    ('CX above 64 not declined', '\tcmp.w\t#MAXN,d6\n\tbhi\tew_no\n', ''),
    ('vertex 0 below 0 not declined', '\tbmi\tew_no\t\t\t; vertex 0\'s y below 0', '\tnop'),
    ('the scan not clamped', '\tbpl.s\t.pos\n\tmoveq\t#0,d7\t\t\t; clamped\n', ''),
    ('the extent unchecked', '\tcmp.w\t#MAXH,d6\n\tbhi\tew_out\n', ''),
    ('the extent check one high', 'MAXH\tequ\t4000', 'MAXH\tequ\t4001'),
    ('AX lost on a decline', 'ew_out:\tmove.l\t(sp)+,d5\n\tmove.l\t(sp)+,d0\n', 'ew_out:\n\taddq.l\t#8,sp\n'),
    ('SP below 4 not declined', '\tcmp.w\t#4,d7\n\tbcs\tew_out\n', ''),
    ('the stack in the variables', '\tbhi\tew_out\t\t\t; meets the variables or the records', '\tnop'),
    ('the stack in the vertices', '\tbcs\tew_out\t\t\t; meets the vertices', '\tnop'),
    ('the closing copy\'s shade dropped', '\tmove.w\t(-4,a4),(-4,a0)\t\t; MOVSW: the shade\n', ''),
    ('the closing copy one vertex short', '\tsuba.l\td7,a0\t\t\t; vertex CX', '\tsuba.l\td7,a0\n\taddq.l\t#6,a0'),
    ('the clamp not stored', '\tclr.w\t(-2,a0)\t\t\t; MOV [SI],0\n', ''),
    ('the top vertex the first at ymax', '.cpos:\tcmp.w\td5,d7\n\tblt.s\t.clow', '.cpos:\tcmp.w\td5,d7\n\tble.s\t.clow'),
    ('ymin from 0', '\tmove.w\t#YMIN0,d0\n\tmove.w\t#YMAX0,d5\n.clamp:', '\tmoveq\t#0,d0\n\tmove.w\t#YMAX0,d5\n.clamp:'),
    ('ymax not stored', '\tmove.w\td5,(W-V_YMAX,a3)\n', ''),
    ('ymin not stored', '\tmove.w\td0,(W-V_YMIN,a3)\n', ''),
    ('the top record\'s shade at the max dropped', '\tmove.w\td3,(-8,a0)\n\tmovea.l', '\tmovea.l'),
    ('the init one row short', '\tmove.l\td7,(-4,a0)\t\t; x min 1000, x max -1000\n\tdbf\td6,.init',
     '\tmove.l\td7,(-4,a0)\t\t; x min 1000, x max -1000\n\tsubq.w\t#1,d6\n\tdbf\td6,.init'),
    ('the init ends swapped', '\tmove.l\t#$fc1803e8,d7', '\tmove.l\t#$03e8fc18,d7'),
    ('x1 not stored first', '\tmove.w\td0,(W-V_XS,a3)\n\tmove.w\td1,(W-V_SS,a3)\n\t; PUSH SI',
     '\t; PUSH SI'),
    ('the down edge from vertex i + 1', '\tbgt.s\t.down\t\t\t; y0 > y1: from vertex i', '\tnop'),
    ('CX not s0 on a down edge', '\tmove.w\td1,(F_CX,sp)\t\t; MOV CX,[SI-2]\n', ''),
    ('ys not stored', '\tmove.w\td5,(W-V_YS,a3)\n', ''),
    ('the x step not stored', '\tmove.l\td7,(L-V_XSTEP,a3)\n', ''),
    ('the shade step not stored', '\tmove.l\td7,(L-V_SSTEP,a3)\n', ''),
    ('the fractions not 8000h', '\tmove.w\t#$8000,(W-V_XF,a3)\n', ''),
    ('the row count not 0', '\tclr.w\t(W-V_ROWS,a3)\t\t; the rows counted to 0\n', ''),
    ('CX not pushed', '\tmove.w\t(F_CX,sp),(3,a2,a0.w)\t; PUSH CX\n', ''),
    ('the x sum from 0', '\tswap\td0\n\tmove.w\t#$8000,d0\t\t; the x sum xs:8000h',
     '\tswap\td0\n\tclr.w\td0\t\t; the x sum xs:8000h'),
    ('the rows from ys', '\tsubq.w\t#1,d5\t\t\t; the row ys - 1\n', ''),
    ('a row too many', '\tsubq.w\t#1,d6\t\t\t; the rows - 1 (DBF)\n', ''),
    ('the sums stepped after the store', '.row:\tmove.w\td5,(a0)\t\t\t; its y\n\tsubq.w\t#1,d5\n\tadd.l\td2,d0\n',
     '.row:\tmove.w\td5,(a0)\t\t\t; its y\n\tsubq.w\t#1,d5\n'),
    ('the min tie stored', '\tcmp.w\t(-2,a0),d7\n\tbge.s\t.max', '\tcmp.w\t(-2,a0),d7\n\tbgt.s\t.max'),
    ('the max tie stored', '\tcmp.w\t(-4,a0),d7\n\tble.s\t.nrow', '\tcmp.w\t(-4,a0),d7\n\tblt.s\t.nrow'),
    ('the min\'s shade dropped', '\tmove.w\td4,(-6,a0)\t\t; the shade at the min\n', ''),
    ('the max\'s shade dropped', '\tmove.w\td4,(-8,a0)\t\t; the shade at the max\n', ''),
    ('BX not ye - 1', '\tmove.w\td5,(F_BX,sp)\t\t; BX ye - 1\n', ''),
    ('BP not the sum\'s low word', '\tmove.w\td0,(F_BP,sp)\t\t; BP the x sum\'s low word\n', ''),
    ('DX not the step\'s high word', '\tswap\td2\n\tmove.w\td2,(F_DX,sp)', '\tmove.w\td2,(F_DX,sp)'),
    ('the step\'s fraction not doubled', '\tadd.l\td7,d7\t\t\t; twice the fraction\n', ''),
    ('the step\'s fraction from the quotient', '\tclr.w\td7\n\tasr.l\t#1,d7\t\t\t; the remainder << 15',
     '\tasr.l\t#1,d7\t\t\t; the remainder << 15'),
    ('a flat edge\'s BP', '\tmove.w\td7,(F_BP,sp)\t\t; BP s0 - s1\n', ''),
    ('a flat edge unordered', '\tcmp.w\td0,d2\n\tble.s\t.ord\n', ''),
    ('a flat edge\'s min tie skipped', '\tcmp.w\t(-2,a0),d2\n\tbgt.s\t.fmax', '\tcmp.w\t(-2,a0),d2\n\tbge.s\t.fmax'),
    ('a flat edge\'s max tie skipped', '\tcmp.w\t(-4,a0),d0\n\tblt.s\t.fregs', '\tcmp.w\t(-4,a0),d0\n\tble.s\t.fregs'),
    ('a flat edge\'s CX', '\tmove.w\td2,(F_CX,sp)\t\t; CX the smaller, DX its shade\n', ''),
    ('the edge counter not 0', '\tclr.w\t(W-V_EDGES,a3)\n', ''),
    ('the terminator on record ymax', '\tlea\t(-10,a5),a0\t\t; record ymax + 1', '\tmovea.l\ta5,a0\t\t; record ymax + 1'),
    ('the terminator\'s flags dropped', '\tmove.w\tccr,G_FL(a6)\n\tmove.b\td6,G_PF(a6)\n\tmove.b\td6,(a0)\n',
     '\tmove.b\td6,(a0)\n'),
    ('DI not pushed', '\tmove.w\ta5,(-1,a2,d4.w)\t\t; PUSH DI\n', ''),
    ('SP not lowered', '\taddq.w\t#2,d4\n\tmove.w\ta5,(-1,a2,d4.w)', '\tmove.w\ta5,(1,a2,d4.w)'),
)

EXPECTED: dict = {}


def native_binary(work: Path, text: str, limit: int):
    body = [line for line in text.split('\n')
            if not line.strip().startswith(('include', 'xdef', 'xref', 'section'))]
    src = [equates()] + [f'{n}\tequ\t${a:x}' for n, a in D.STUB_AT.items()]
    src += [f'smc_seg_limit\tequ\t${SYM_AT:x}']
    src += [f'\torg\t${D.CODE:x}', f'\tmove.l\t#${CS:x},d6', '\tjsr\trt_hle_edge_walk',
            '\tjmp\tT_END'] + body
    return D.assemble('\n'.join(src), work / 'native.bin'), limit


def native(binary, ram, regs: dict, limit=None):
    code, real = binary
    limit = real if limit is None else limit
    m = D.M68k(ram)
    try:
        m.load(code)
        m.e.map(SYM_AT, 0x1000)
        m.e.write(SYM_AT, limit.to_bytes(2, 'big'))
        O.watch_native(m)
        flags = {f: regs['flags'] >> FLAG_BIT[f] & 1 for f in FLAGS}
        got, fl, fx, mem, outs, writes, info = m.run(D.CODE,
            (regs, flags, regs['flags'] & 0xf000, regs['ip'], []), random.Random(7), irq=False)
        word = fx | sum(fl[f] << FLAG_BIT[f] for f in FLAGS)
        return got, word, writes, m.gread(0, D.X.RAM), info, list(m.ems_calls)
    finally:
        D.U.uc.uc_close(m.e.h)


def first_difference(a: bytes, b: bytes):
    for k in range(len(a)):
        if a[k] != b[k]:
            return f'RAM {k:05x}: {a[k]:02x} {b[k]:02x}'
    return None


def case(binary, c, code, live):
    label, ram, regs, want = c['label'], c['ram'], c['regs'], c['want']
    if want and label not in EXPECTED:
        try:
            EXPECTED[label] = O.run(ram, regs, END, limit=4_000_000)
        except ValueError as e:
            raise SystemExit(f'{label}: the original: {e}')
    got, word, writes, after, info, ems = native(binary, ram, regs, c.get('limit'))
    assert not info['err'] and info['stop'] == 'T_END', (label, info['stop'])
    assert info['a7'] == D.STACK - 0x100, (label, 'native stack')
    bases = {a: D.TOP - got[s] * 16 - 0x7fff for s, a in (('es', 'a1'), ('ss', 'a2'), ('ds', 'a3'))}
    assert info['segbase'] == bases, (label, 'segment bases')
    assert not info['ems'] and not ems, (label, 'runtime called', info['ems'])
    d7 = info['d7.l']
    if not want:
        assert d7 == 0, (label, 'not declined', d7)
        got.update(cs=regs['cs'], ip=regs['ip'])
        assert got == {k: v for k, v in regs.items() if k != 'flags'}, (label, 'registers changed')
        entry = regs['flags'] & 0xf000 | sum(regs['flags'] & 1 << FLAG_BIT[f] for f in FLAGS)
        assert word == entry, (label, 'flags changed', hex(word), hex(entry))
        assert not writes and after == bytes(ram), (label, 'memory changed')
        return
    expected = EXPECTED[label]
    assert expected['at'] == END, (label, 'the original stopped elsewhere', expected['at'])
    assert d7 == 1, (label, 'declined or wrong resume', d7)
    got.update(cs=END[0], ip=END[1])
    actual = dict(registers=got, flags=word, writes=writes, ram=after)
    errors = O.compare(expected, actual, live, code)
    assert not errors, (label, errors, {k: (hex(v), hex(actual['registers'].get(k, -1)))
                                        for k, v in expected['registers'].items()
                                        if actual['registers'].get(k) != v},
                        hex(expected['flags']), hex(word), first_difference(expected['ram'], after))


def entries():
    out = []
    for milestone in MILESTONES:
        for k in range(HITS):
            path = ROOT / f'ref/dosbox/runs/native-edgewalk-{milestone}/trace/snap-entry{k}'
            if not path.exists():
                raise SystemExit(f'{path.relative_to(ROOT)} missing: tools/native_entries.py edgewalk '
                                 f'UW.EXE+{FIRST:05x} 1,57,1000 --milestones {",".join(MILESTONES)}')
            ram, regs = O.load_entry(path)
            if (regs['cs'], regs['ip']) != ENTRY:
                raise SystemExit(f'{path}: not at UW.EXE+{FIRST:05X}')
            out.append(dict(label=f'{milestone}/entry{k}', ram=ram, regs=regs, want=1))
    return out


def put(ram, linear, value):
    ram[linear] = value & 0xff
    ram[linear + 1] = value >> 8 & 0xff


def synthetic(base_ram, base_regs):
    out = []
    rng = random.Random('edge_walk')
    ds = base_regs['ds']
    plain = base_regs['flags'] & ~(TF | DF)

    def add(label, verts, want=1, regs=None, ram_edit=None, limit=None):
        ram = bytearray(base_ram)
        r = dict(base_regs, **dict(dict(flags=plain, cx=len(verts)), **(regs or {})))
        for k, v in enumerate(verts):
            for j, w in enumerate(v):
                put(ram, r['ds'] * 16 + VERTS + 6 * k + 2 * j, w & 0xffff)
        for off in range(0x566C, 0x5686, 2):     # the variables stale: every one written is seen
            put(ram, r['ds'] * 16 + off, rng.randrange(0x10000))
        if ram_edit:
            ram_edit(ram)
        out.append(dict(label=label, ram=O.CapturedRAM(bytes(ram), base_ram.captured_bytes, base_ram.holes),
                        regs=r, want=want, limit=limit))

    def poly(n, ys=(0, 200), xs=(-40, 220), ss=(0, 64)):
        return [(rng.randrange(*xs), rng.randrange(*ys), rng.randrange(*ss)) for _ in range(n)]

    for k in range(24):
        add(f'random polygon {k}', poly(rng.randrange(3, 11)))
    for k in range(4):
        add(f'random tall polygon {k}', poly(rng.randrange(3, 7), ys=(0, 1200), xs=(-2000, 2000), ss=(-500, 500)))
    add('a triangle', [(10, 10, 3), (100, 50, 20), (30, 90, 7)])
    add('a quad with flat top and bottom', [(10, 20, 1), (90, 20, 2), (100, 80, 3), (5, 80, 4)])
    add('all flat', [(10, 40, 1), (90, 40, 2), (50, 40, 3)])
    add('a flat edge reversed', [(90, 40, 2), (10, 40, 1), (50, 70, 3)])
    add('a flat edge of equal x', [(50, 40, 2), (50, 40, 9), (20, 70, 3)])
    add('one vertex', [(30, 30, 5)])
    add('two vertices', [(30, 30, 5), (60, 90, 9)])
    add('two at the top', [(10, 90, 1), (40, 90, 2), (60, 10, 3)])
    add('two at the top apart', [(10, 90, 1), (50, 10, 2), (40, 90, 3), (70, 50, 4)])
    add('flat ties', [(20, 50, 1), (80, 50, 2), (50, 10, 3), (80, 50, 5), (20, 50, 9)])
    # a flat edge's smaller x equal to the x min a flat edge set before, with another shade
    add('a flat tie at the min', [(50, 10, 3), (20, 50, 1), (80, 50, 2), (50, 30, 4), (20, 50, 9), (60, 50, 7)])
    add('ties on the ends', [(20, 10, 1), (20, 60, 2), (20, 110, 3), (80, 60, 4)])
    add('y below 0 past vertex 0', [(10, 5, 1), (80, -20, 2), (60, 90, 3), (0, -1, 4)])
    add('vertex 0 at y 0', [(10, 0, 1), (80, 50, 2), (30, 90, 3)])
    add('every y above 1000', [(10, 1010, 1), (80, 1050, 2), (30, 1090, 3)])
    add('y around 1000', [(10, 990, 1), (80, 1050, 2), (30, 1001, 3)])
    add('an x delta that wraps', [(30000, 10, 1), (-30000, 60, 2), (0, 90, 3)])
    add('a shade delta that wraps', [(10, 10, 30000), (90, 60, -30000), (40, 90, 0)])
    add('a quotient of -8000h', [(16384, 10, 0), (-16384, 11, 0), (0, 30, 0)])
    add('a quotient of 7FFFh', [(-16384, 10, 0), (16383, 11, 0), (0, 30, 0)])
    add('steep and shallow', [(0, 0, 0), (319, 1, 63), (318, 199, 1), (1, 198, 62)])
    add('the extent at 4000', [(10, 0, 1), (80, 4000, 2), (30, 2000, 3)])
    add('64 vertices', [(100 + (k * 37) % 90 - 45, (k * 53) % 180, k) for k in range(64)])
    add('the stack below the vertices', [(10, 10, 3), (100, 50, 20), (30, 90, 7)], regs=dict(sp=0x4100))
    add('the stack past the records', [(10, 10, 3), (100, 50, 20), (30, 90, 7)], regs=dict(sp=0xf000))
    add('the stack just past the closed list', [(10, 10, 3), (100, 50, 20), (30, 90, 7)],
        regs=dict(sp=VERTS + 6 * 4 + 4))
    add('the stack just below the variables', [(10, 10, 3), (100, 50, 20), (30, 90, 7)], regs=dict(sp=0x566c))
    tri = [(10, 10, 3), (100, 50, 20), (30, 90, 7)]
    # declines
    add('TF', tri, want=0, regs=dict(flags=plain | TF))
    add('DF', tri, want=0, regs=dict(flags=plain | DF))
    add('ES not DS', tri, want=0, regs=dict(es=ds + 1))
    add('SS not DS', tri, want=0, regs=dict(ss=ds + 1))
    add('DS in the VGA window', tri, want=0, regs=dict(ds=0xa000, es=0xa000, ss=0xa000))
    add('DS in the EMS frame', tri, want=0, regs=dict(ds=0xd001, es=0xd001, ss=0xd001))
    add('DS below the cell caches', tri, want=0, limit=ds + 1)
    add('DS at the cell caches\' limit', tri, limit=ds)
    add('CX 0', [], want=0, regs=dict(cx=0))
    add('CX 65', [(k, k, k) for k in range(65)], want=0)
    add('vertex 0 below 0', [(10, -1, 1), (80, 50, 2), (30, 90, 3)], want=0)
    add('the extent at 4001', [(10, 0, 1), (80, 4001, 2), (30, 2000, 3)], want=0)
    add('SP 2', tri, want=0, regs=dict(sp=2))
    add('the stack in the vertices', tri, want=0, regs=dict(sp=VERTS + 6))
    add('the stack in the closing vertex', tri, want=0, regs=dict(sp=VERTS + 6 * 4 + 2))
    add('the stack in the variables', tri, want=0, regs=dict(sp=0x5680))
    add('the stack in the records', tri, want=0, regs=dict(sp=RECS + 40))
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
    code = O.code_addresses(p, B.SEG0)
    row = ('UW.EXE', FIRST)
    if p.hle.get(row, (None, None))[1] != 'rt_hle_edge_walk' or row not in p.compute_rows:
        raise SystemExit(f'no compute row edge_walk at UW.EXE+{FIRST:05X} in annotations/hle.csv')
    live = tuple(sorted(p.live_in[('UW.EXE', 0x06C01)]))
    limit = p.smc_limit
    cases = entries()
    cases += synthetic(cases[0]['ram'], cases[0]['regs'])
    missed = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        text = SOURCE.read_text()
        binary = native_binary(work, text, limit)
        for c in cases:
            case(binary, c, code, live)
        print(f'edge_walk: {len(cases)} cases ({HITS * len(MILESTONES)} recorded) equal the original '
              f'or declined; live at +06C01: {" ".join(live) or "none"}', flush=True)
        if args.sabotage:
            for plant, old, new in PLANTS:
                if args.plant not in plant:
                    continue
                if text.count(old) != 1:
                    raise SystemExit(f'plant {plant!r}: its text occurs {text.count(old)} times')
                try:
                    planted = native_binary(work, text.replace(old, new), limit)
                    for c in cases:
                        case(planted, c, code, live)
                except AssertionError as e:
                    print(f'caught: {plant}: {str(e)[:90]}', flush=True)
                    continue
                missed.append(plant)
    if missed:
        raise SystemExit(f'MISSED: {missed}')
    if args.sabotage:
        print('SABOTAGE PASS: every plant caught')
    return 0


if __name__ == '__main__':
    sys.exit(main())
