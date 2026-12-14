#!/usr/bin/env python3
"""The table polygon filler's scanline loop as a native (annotations/hle.csv service
table_fill, src/runtime/compute_table_fill.s) against the original x86.

    python3 tests/test_table_fill.py [--sabotage] [--plant TEXT]

The form of tests/test_tex_fill.py. Each case: the original under tools/compute_oracle.py
from UW.EXE+010DA to the first of its endpoints (+0118C and +011D1, the edge setups), or,
where the native resumes at the loop head +010DA, to that head after as many scanlines as
it ran; its patched operands are exempt from the entry boundary (compute_oracle.run
operands), their written set still compared. The native in the 68k harness;
compute_oracle.compare over all RAM, every register, the live flags (none: emit.Program
live_in) and the code write-address set. A declined case must leave every register,
flag and byte untouched (d7 = 0) and call no runtime; a handled one must call rt_ems_seg_read
exactly when the table is at D001h or above and a span was drawn.

Entries: the recorded ones (tools/native_entries.py tablefill UW.EXE+010da 1,57,1000
--milestones m05-level1,m09-turn; missing ones fail), and synthetic polygons over the
first m05 entry's (its RAM holds the original code, the row table, the source rows, the
view buffer and a table): random edges and steps, each endpoint first, a zero-width
scanline (one pixel, BP the register's), scanlines ending before their start (no span),
negative steps and carries, the table in the EMS frame; the declines (TF, DF, DS not
SS:[7D4h], ES or the table in the VGA window or below the cell caches' limit, ES in the
EMS frame or meeting the variables, the operands or SS:[7D4h], at the first scanline a
divide error or a span past ES's or SS's end) and the same after handled scanlines (the
loop-head resume).

Every case runs on both images' forms (annotations/hle.csv sync head; owner, 2026-12-03):
production, assembled without UW_SYNC, runs the loop whole and must reach the original's
resume (the head only where a case declines a later scanline); the sync image's form
(UW_SYNC) must stop at the first of the original's resumes and the head after one scanline.
A span drawn (rt_ems_seg_read's condition) is a write of the original's into the view buffer.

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

CS = LOADSEG + 0x90
FIRST = 0x010DA
HEAD = (CS, FIRST - 0x900)
ENDS = {1: (CS, 0x088C), 2: (CS, 0x08D1)}   # +0118C, +011D1
HEAD_ID = 3
RESUME = {**ENDS, HEAD_ID: HEAD}    # d7: the endpoints ascending, then the loop head
HITS = 3
MILESTONES = ('m05-level1', 'm09-turn')
LIVE = ()
TF, DF = 1 << FLAG_BIT['TF'], 1 << FLAG_BIT['DF']
SYM_AT = 0xD00000
SOURCE = ROOT / 'src/runtime/compute_table_fill.s'
TAG = 'tablefill'
VARS = dict(xl=0x7b7, xr=0x7c3, y=0x7cf, ul=0x7bd, ur=0x7c9, xlf=0x7b9, ulf=0x7c1, xrf=0x7c5,
            urf=0x7cd, tab=0x7af)
# the patched operands (IP in CS): the span's, the edges' (lo, hi pairs), the two vertex ys
OPS = dict(mask=0x830, bp=0x838, dx=0x83c, e_ulf=0x84d, e_ul=0x853, e_xlf=0x859, e_xl=0x85f,
           e_urf=0x865, e_ur=0x86b, e_xrf=0x871, e_xr=0x877, left=0x87f, right=0x885)

PLANTS = (
    ('TF not declined', '\ttst.b\tG_TF(a6)\n\tbne\ttl_no\n', ''),
    ('DF not declined', '\ttst.b\tG_DF(a6)\n\tbne\ttl_no\n', ''),
    ('DS unchecked', '\tbne\ttl_no\t\t\t; DS not SS:[7D4h]\n', ''),
    ('ES in the EMS frame', '\tcmp.w\t#$d001,d7\n\tbcc\t.no\t\t\t; ES in the EMS frame\n', ''),
    ('ES unchecked', '\tmove.w\tG_ES(a6),d7\n\tbsr\ttl_seg\n\tbcs\t.no\n', ''),
    ('the table unchecked', '\tmove.w\t($7ffe-TABSEG,a3),d7\n\tbsr\ttl_seg\n\tbcs\t.no\n', ''),
    ('the VGA window narrowed', '\tcmp.w\t#$2fff,d4', '\tcmp.w\t#$0001,d4'),
    ("the cell caches' limit unchecked", '\tcmp.w\tsmc_seg_limit,d7\n\tbcs.s\t.bad\n', ''),
    ('ES over the variables', '\tmovea.w\tG_ES(a6),a0\n\tmove.w\tG_DS(a6),d7\n\tmove.l\t#VARS_LO,d4\n\tmove.l\t#VARS_HI,d5\n\tbsr\ttl_apart\n\tbcs\t.no\n', '\tmovea.w\tG_ES(a6),a0\n'),
    ('ES over the operands', '\tmove.l\t#OPS_LO,d4\n\tmove.l\t#OPS_HI,d5\n\tbsr\ttl_apart\n\tbcs\t.no\n\tmove.w\tG_SS(a6),d7\n', '\tmove.w\tG_SS(a6),d7\n'),
    ('ES over SS:[7D4h]', '\tmove.l\t#DSWORD+1,d5\n\tbsr\ttl_apart\n\tbcs\t.no\n', '\tmove.l\t#DSWORD+1,d5\n'),
    ('the table over the variables', '\tmovea.w\t($7ffe-TABSEG,a3),a0\n\tmove.w\tG_DS(a6),d7\n\tmove.l\t#VARS_LO,d4\n\tmove.l\t#VARS_HI,d5\n\tbsr\ttl_apart\n\tbcs\t.no\n', '\tmovea.w\t($7ffe-TABSEG,a3),a0\n'),
    ('the table over the operands', '\tmove.l\t#OPS_LO,d4\n\tmove.l\t#OPS_HI,d5\n\tbsr\ttl_apart\n\tbcs\t.no\n\tmove.l\t(sp)+,d6\n', '\tmove.l\t(sp)+,d6\n'),
    ('the divide error unchecked', '\tcmp.w\t#$8000,d6\n\tbeq\ttl_out\t\t\t; IDIV of 8000h by FFFFh\n', ''),
    ('the span end unchecked', "\tbcs\ttl_out\t\t\t; the span past ES's end\n", ''),
    ('the source end unchecked', "\tbcs\ttl_out\t\t\t; the source past SS's end\n", ''),
    ('the source over the variables unchecked', '\tMEETS\tF_VLO\t\t\t; the source over the variables\n', ''),
    ('the source over the operands unchecked', '\tMEETS\tF_OLO\t\t\t; the source over the operands\n', ''),
    ("SS's meeting the variables not seen", '\tmoveq\t#1,d1\t\t\t; SS meets the variables\n', ''),
    ("SS's meeting the operands not seen", '\tmoveq\t#1,d1\t\t\t; SS meets the operands\n', ''),
    ('the row table misread', '\tmove.w\t#$7ffe-ROWS,d7\n', '\tmove.w\t#$7ffe-ROWS-2,d7\n'),
    ('the row table of Y once', '\tadd.w\td6,d6\n\tmove.w\t#$7ffe-ROWS,d7\n', '\tmove.w\t#$7ffe-ROWS,d7\n'),
    ('the span end from SI', 'tl_es:\tmove.w\ta0,d6\n', 'tl_es:\tmove.l\ta1,d6\n\tswap\td6\n'),
    ('DI the guest before the scanline', '\tmovea.w\td7,a0\t\t\t; DI, for the scanline', '\tmovea.w\td7,a5\t\t\t; DI, for the scanline'),
    ('DI one short after the pass', '\tsub.l\ta5,d7\n\tmovea.w\td7,a5', '\tsub.l\ta5,d7\n\tsubq.w\t#1,d7\n\tmovea.w\td7,a5'),
    ('BP loaded with CX 0', '\tmove.w\td7,d1\t\t\t; CX\n\tbeq.s\t.skip\n\tmove.l\td4,d6\n\tswap\td6\t\t\t; BP = [7BDh]\n\tmove.w\td6,d5\n\teori.w\t#$7fff,d5\n', '\tmove.l\td4,d6\n\tswap\td6\n\tmove.w\td6,d5\n\teori.w\t#$7fff,d5\n\tmove.w\td7,d1\n\tbeq.s\t.skip\n'),
    ('the DX step unstored', "\tmove.w\td6,(F_DXS,sp)\t\t; CS:083Ch, DX's step\n", ''),
    ('the remainder unshifted', '\tasl.l\t#8,d7\n\tasl.l\t#7,d7\t\t\t; r shl 15 (SAR DX,1; RCR AX,1)\n', ''),
    ('CWD skipped', '\text.l\td7\t\t\t; CWD\n', ''),
    ("the carry into DX's step lost", '\tadd.w\td7,d6\t\t\t; CS:083Ch + DX\n', ''),
    ('DX not the high word', '\tswap\td7\n\tmove.w\td7,d2\t\t\t; DX', '\tmove.w\td7,d2'),
    ('the skip one late', '\taddq.w\t#1,d1\t\t\t; INC CX\n\tble\ttl_edges', '\taddq.w\t#1,d1\n\tblt\ttl_edges'),
    ('DX not BP', '\tmove.w\td5,d2\n\teori.w\t#$7fff,d2\t\t; DX = BP\n', ''),
    ('the source offset dropped', '\tadd.w\t#SRC,d7\t\t\t; SI + 7F2h\n', ''),
    ('BP not [7C1h]', '\tmove.w\td4,d5\t\t\t; BP = [7C1h]', '\tmove.w\td2,d5\t\t\t; BP = [7C1h]'),
    ('the table not exposed', "\tjsr\trt_ems_seg_read\t\t; the table's frame pages, as its load copies them in (read only)\n", ''),
    ('the table exposed as written', '\tjsr\trt_ems_seg_read\t', '\tjsr\trt_ems_seg\t'),
    ('the table base not offset', '\tsub.l\t#$7fff+$8000,d6', '\tsub.l\t#$7fff,d6'),
    ('BX not masked', '\tand.w\td4,d3\t\t\t; BX = DX and mask\n', ''),
    ('XLAT skipped', '\tmove.b\t(a1,d7.l),-(a5)\t\t; XLAT, STOSB\n', '\tmove.b\td3,-(a5)\n'),
    ('AL not the last byte', '\tmove.b\t(a5),d0\t\t\t; AL the last byte stored\n', ''),
    ('one pass too many', '\tsubq.w\t#1,d1\t\t\t; the passes - 1 (DBF)\n', ''),
    ('the carry dropped', '\taddx.w\td6,d2\t\t\t; DX += step + carry', '\tadd.w\td6,d2'),
    ('SI one short after the pass', '\tsub.l\ta4,d7\n\tmovea.w\td7,a4', '\tsub.l\ta4,d7\n\tsubq.w\t#1,d7\n\tmovea.w\td7,a4'),
    ('Y not stepped', '\tsubq.w\t#1,d1\t\t\t; DEC [7CFh]\n', ''),
    ("an edge's carry dropped", '\tadd.l\t(F_S+E_V,sp),d4\t\t; the four edges: ADD lo, ADC hi\n', '\tmove.l\t(F_S+E_V,sp),d7\n\tadd.w\td7,d4\n\tswap\td7\n\tswap\td4\n\tadd.w\td7,d4\n\tswap\td4\n'),
    ('the right x unstepped', '\tadda.l\t(F_S+E_XR,sp),a3\n', ''),
    ('Y not written back', '\tmove.w\t(F_Y,sp),($7ffe-Y,a0)\n', ''),
    ('the left x not written back', '\tEDGE_OUT\ta1,$07b7,$07b9\n', ''),
    ("the DX step's operand not written back", '\tmove.w\t(F_DXS,sp),(-DX_IP-1,a0)\t; CS:083Ch\n', ''),
    ('the operands written uncomputed', '\ttst.b\t(F_OPS,sp)\n\tbeq.s\t.done\n', ''),
    ('the left compare unsigned', '\tble.s\t.left', '\tbls.s\t.left'),
    ('the exits swapped', '\tmoveq\t#EXIT_R,d7\n', '\tmoveq\t#EXIT_L,d7\n'),
    ('the sync form loops on', '\tbgt\ttl_out\t\t\t; the head, to poll\n', '\tbgt\ttl_line\t\t\t; the head, to poll\n'),
    ('production returns at every head', '\telse\n\tbgt\ttl_line\n\tendif\n', '\telse\n\tbgt\ttl_out\n\tendif\n'),
    ('the edges not kept over the pass', '\tmovem.l\t(sp)+,d4/a1\n', '\taddq.l\t#8,sp\n'),
    ('the bases not restored', '.done:\tmovem.l\t(F_K,sp),d4/a1-a3\n', '.done:\n'),
    ('the entry Y not kept', '\tmove.w\td7,(F_Y0,sp)\n', ''),
    ('CX lost with no span', '\tmoveq\t#-1,d7\t\t\t; CX\n', ''),
    ('CX not recomputed after the source check', '\tsub.w\td6,d7\t\t\t; CX again\n', ''),
    ('the source end one short', '\tadd.w\t#SRC,d6\n', '\tadd.w\t#SRC+1,d6\n'),
    ('the remainder shifted by 7', '\tasl.l\t#8,d7\n', ''),
    ('the table exposed when below the frame', '\tscs\t(F_EMS,sp)', '\tscc\t(F_EMS,sp)'),
)

EXPECTED: dict = {}


def native_binary(work: Path, text: str, limit: int, sync: bool = False):
    """production, or the sync image's form (UW_SYNC: one scanline a call, then the head)"""
    body = [line for line in text.split('\n')
            if not line.strip().startswith(('include', 'xdef', 'xref', 'section'))]
    src = [equates()] + [f'{n}\tequ\t${a:x}' for n, a in D.STUB_AT.items()]
    src += [f'smc_seg_limit\tequ\t${SYM_AT:x}']
    src += [f'\torg\t${D.CODE:x}', '\tjsr\trt_hle_table_fill',
            '\tjmp\tT_END'] + body
    defs = D.ASM_DEFS   # the harness's: -DUW_SYNC=1, the sync build's
    D.ASM_DEFS = defs if sync else tuple(d for d in defs if not d.startswith('-DUW_SYNC'))
    try:
        return D.assemble('\n'.join(src), work / f'native{int(sync)}.bin'), limit, sync
    finally:
        D.ASM_DEFS = defs


def native(binary, ram, regs: dict, limit=None):
    code, real, _ = binary
    limit = real if limit is None else limit
    m = D.M68k(ram)
    try:
        m.load(code)
        m.e.map(SYM_AT, 0x1000)
        m.e.write(SYM_AT, limit.to_bytes(2, 'big'))
        O.watch_native(m)
        flags = {f: regs['flags'] >> FLAG_BIT[f] & 1 for f in FLAGS}
        got, fl, fx, mem, outs, writes, info = m.run(D.CODE,
            (regs, flags, regs['flags'] & 0xf000, regs['ip'], []), random.Random(7), irq=False,
            init=dict(d6=regs['cs']))
        word = fx | sum(fl[f] << FLAG_BIT[f] for f in FLAGS)
        return got, word, writes, m.gread(0, D.X.RAM), info, list(m.ems_calls)
    finally:
        D.U.uc.uc_close(m.e.h)


def first_difference(a: bytes, b: bytes):
    for k in range(len(a)):
        if a[k] != b[k]:
            return f'RAM {k:05x}: {a[k]:02x} {b[k]:02x}'
    return None


def case(binary, c, code, operands):
    label, ram, regs, want = c['label'], c['ram'], c['regs'], c['want']
    sync = binary[2]
    key = (label, sync)
    if want and key not in EXPECTED:
        try:
            ends = list(ENDS.values())
            heads = 1 if sync else c.get('head')
            EXPECTED[key] = O.run(ram, regs, ends[0], returns=ends[1:] + ([HEAD] if heads else []),
                                  skip={HEAD: heads} if heads else None, limit=4_000_000,
                                  operands=operands)
        except ValueError as e:
            raise SystemExit(f'{label}: the original: {e}')
    expected = EXPECTED.get(key)
    got, word, writes, after, info, ems = native(binary, ram, regs, c.get('limit'))
    assert not info['err'] and info['stop'] == 'T_END', (label, info['stop'])
    assert info['a7'] == D.STACK - 0x100, (label, 'native stack')
    bases = {a: D.TOP - got[s] * 16 - 0x7fff for s, a in (('es', 'a1'), ('ss', 'a2'), ('ds', 'a3'))}
    assert info['segbase'] == bases, (label, 'segment bases')
    d7 = info['d7.l']
    if not want:
        assert d7 == 0, (label, 'not declined', d7)
        got.update(cs=regs['cs'], ip=regs['ip'])
        assert got == {k: v for k, v in regs.items() if k != 'flags'}, (label, 'registers changed')
        entry = regs['flags'] & 0xf000 | sum(regs['flags'] & 1 << FLAG_BIT[f] for f in FLAGS)
        assert word == entry, (label, 'flags changed', hex(word), hex(entry))
        assert not writes and after == bytes(ram), (label, 'memory changed')
        assert not info['ems'] and not ems, (label, 'runtime called', info['ems'])
        return
    at = expected['at']
    assert RESUME.get(d7) == at, (label, 'declined or wrong resume', d7, at)
    tab = regs['ds'] * 16 + VARS['tab']
    tseg = ram[tab] | ram[tab + 1] << 8
    es = regs['es'] * 16    # a span drawn: the original wrote the view buffer (ES) before the resume
    drew = any(es <= w < es + 0x10000 for w in expected['writes'])
    assert len(ems) == (1 if tseg >= 0xd001 and drew else 0), (label, 'rt_ems_seg_read calls', ems)
    assert all(e[0] == 'rt_ems_seg_read' for e in ems), (label, 'the read-only exposure', ems)
    got.update(cs=at[0], ip=at[1])
    actual = dict(registers=got, flags=word, writes=writes, ram=after)
    errors = O.compare(expected, actual, LIVE, code)
    assert not errors, (label, errors, {k: (hex(v), hex(actual['registers'].get(k, -1)))
                                        for k, v in expected['registers'].items()
                                        if actual['registers'].get(k) != v},
                        first_difference(expected['ram'], after))


def entries():
    out = []
    for milestone in MILESTONES:
        for k in range(HITS):
            path = ROOT / f'ref/dosbox/runs/native-tablefill-{milestone}/trace/snap-entry{k}'
            if not path.exists():
                raise SystemExit(f'{path.relative_to(ROOT)} missing: tools/native_entries.py tablefill '
                                 f'UW.EXE+{FIRST:05x} 1,57,1000 --milestones {",".join(MILESTONES)}')
            ram, regs = O.load_entry(path)
            if (regs['cs'], regs['ip']) != HEAD:
                raise SystemExit(f'{path}: not at UW.EXE+{FIRST:05X}')
            out.append(dict(label=f'{milestone}/entry{k}', ram=ram, regs=regs, want=1))
    return out


def put(ram, linear, value):
    ram[linear] = value & 0xff
    ram[linear + 1] = value >> 8 & 0xff


def synthetic(base_ram, base_regs):
    out = []
    rng = random.Random('table_fill')
    ds, ss, cs, es = base_regs['ds'], base_regs['ss'], base_regs['cs'], base_regs['es']
    assert (cs, base_regs['ip']) == HEAD, 'the synthetic base is not the head'
    plain = base_regs['flags'] & ~(TF | DF)
    r16 = lambda: rng.randrange(1 << 16)

    def add(label, want=1, head=None, regs=None, v=None, ops=None, edit=None, limit=None, drew=True):
        ram = bytearray(base_ram)
        for k, x in (v or {}).items():
            put(ram, ds * 16 + VARS[k], x)
        for k, x in (ops or {}).items():
            put(ram, cs * 16 + OPS[k], x)
        if edit:
            edit(ram)
        at = O.CapturedRAM(bytes(ram), base_ram.captured_bytes, base_ram.holes)
        r = dict(base_regs, flags=plain)
        r.update(regs or {})
        out.append(dict(label=label, ram=at, regs=r, want=want, limit=limit, drew=drew, head=head))

    def poly(rows=None, **kw):
        """a polygon of `rows` scanlines (both vertex ys below), random edges"""
        rows = rng.randrange(1, 30) if rows is None else rows
        y = kw.get('v', {}).get('y', rng.randrange(rows, 100))   # the vertex ys below a given y
        xl = rng.randrange(0, 60)
        v = dict(y=y, xl=xl, xr=xl + rng.randrange(0, 100), ul=r16(), ur=r16(),
                 xlf=r16(), ulf=r16(), xrf=r16(), urf=r16())
        ops = dict(mask=rng.choice((0xff00, 0x7f00, 0x3f00, r16())),
                   e_ulf=r16(), e_ul=rng.randrange(-3, 4) & 0xffff,
                   e_xlf=r16(), e_xl=rng.choice((0, 0, 1, 0xffff)), e_urf=r16(), e_ur=rng.randrange(-3, 4) & 0xffff,
                   e_xrf=r16(), e_xr=rng.choice((0, 0, 1, 0xffff)),
                   left=(y - rows) & 0xffff, right=(y - rows - rng.randrange(0, 3)) & 0xffff)
        v.update(kw.pop('v', {}))
        ops.update(kw.pop('ops', {}))
        return dict(v=v, ops=ops, **kw)

    def row(y, offset):
        return lambda ram: put(ram, ds * 16 + 0x95e + 2 * y, offset)

    for k in range(16):
        add(f'random polygon {k}', **poly())
    add('one scanline, the left endpoint', **poly(rows=1))
    add('the right endpoint first', **poly(rows=4, ops=dict(right=0x7fff)))
    add('the right endpoint', **poly(rows=5, ops=dict(left=0x8000)))
    add('zero-width scanlines only (no step computed)', **poly(rows=3, v=dict(xl=40, xr=40), ops=dict(e_xl=0, e_xr=0, e_xlf=0, e_xrf=0)))
    add('a zero-width scanline (one pixel, BP the register\'s)', regs=dict(bp=0x1234),
        **poly(rows=3, v=dict(xl=40, xr=40)))
    add('no span', drew=False, **poly(rows=3, v=dict(xl=40, xr=39)))
    add('a scanline before its start (no span)', drew=False, **poly(rows=8, v=dict(xl=40, xr=36, xrf=0),
                                                         ops=dict(e_xr=3, e_xrf=0, e_xl=0, e_xlf=0)))
    add('spans, then scanlines before their start', **poly(rows=8, v=dict(xl=40, xr=60, xrf=0),
                                                         ops=dict(e_xr=0xfff8, e_xrf=0, e_xl=0, e_xlf=0)))
    add('negative steps', **poly(rows=12, ops=dict(e_ul=0xfffe, e_ur=0xfffd)))
    add('the left x carry every line', **poly(rows=10, v=dict(xlf=0xffff), ops=dict(e_xlf=0xffff, e_xl=0)))
    add('steps of 8000h', **poly(rows=4, v=dict(ul=0, ur=0x8000, xl=10, xr=20)))
    # the table at E800h, its offsets masked to page 2 (the only frame page captured)
    add('the table in the EMS frame', edit=lambda ram: put(ram, ds * 16 + VARS['tab'], 0xe800),
        **poly(rows=4, ops=dict(mask=0x3f00)))
    add('the source to SS\'s end', edit=row(50, 0x1000 - 0xf7ed & 0xffff),
        **poly(rows=1, v=dict(y=50, xl=0xf7ed, xr=0xf7ed + 0x20)))
    # declines
    add('TF', want=0, regs=dict(flags=plain | TF), **poly())
    add('DF', want=0, regs=dict(flags=plain | DF), **poly())
    add('DS not SS:[7D4h]', want=0, edit=lambda ram: put(ram, ss * 16 + 0x7d4, ds + 1), **poly())
    add('ES in the VGA window', want=0, regs=dict(es=0xa000), **poly())
    add('the table in the VGA window', want=0, edit=lambda ram: put(ram, ds * 16 + VARS['tab'], 0xa800),
        **poly())
    add('ES below the cell caches', want=0, limit=es + 1, **poly())
    add('ES in the EMS frame', want=0, regs=dict(es=0xd800), **poly())
    # SS 200h above DS (SS:[7D4h] DS), so the variables and SS:[7D4h] are apart
    apart = lambda ram: put(ram, (ds + 0x200) * 16 + 0x7d4, ds)
    add('ES over the variables, SS apart', want=0, regs=dict(ss=ds + 0x200, es=ds - 0xf80), edit=apart, **poly())
    add('ES over SS:[7D4h], DS apart', want=0, regs=dict(ss=ds + 0x200, es=ds + 0x200), edit=apart, **poly())
    add('ES over the operands', want=0, regs=dict(es=cs), **poly())
    tab_at = lambda seg: (lambda ram: put(ram, ds * 16 + VARS['tab'], seg))
    add('the table over the variables', want=0, edit=tab_at(ds - 0x10), **poly())
    add('the table over the operands', want=0, edit=tab_at(cs), **poly())
    # the source row (SS:SI + 7F2h, SS = DS) wrapped onto the variables: SI = 7A9h - 7F2h
    over = dict(y=50, xl=(0x7a9 - 0x7f2) & 0xffff, xr=(0x7a9 - 0x7f2 + 0x20) & 0xffff)
    add('the source over the variables first', want=0, edit=row(50, 0x100), **poly(rows=3, v=over))
    # one handled scanline, then the left x stepped (no fraction) to put the source over
    # the variables: the loop head
    jump = (0x7a9 - 0x7f2 - 0x40) & 0xffff
    add('the source over the variables after one', head=1,
        edit=lambda ram: put(ram, ds * 16 + 0x95e + 2 * 49, 0x100),
        **poly(rows=6, v=dict(y=50, xl=0x40, xr=0x60, xlf=0, xrf=0),
               ops=dict(e_xl=jump, e_xr=jump, e_xlf=0, e_xrf=0)))
    # SS the operands' segment (SS:[7D4h] DS there), the source row at CS:0830h
    add('the source over the operands', want=0, regs=dict(ss=cs),
        edit=lambda ram: (put(ram, cs * 16 + 0x7d4, ds), put(ram, ds * 16 + 0x95e + 2 * 50, 0x100)),
        **poly(rows=3, v=dict(y=50, xl=0x3e, xr=0x5e)))
    fault = dict(v=dict(xl=10, xr=9, ul=0, ur=0x8000))
    add('a divide error first', want=0, **poly(rows=4, **fault))
    add('a span past ES\'s end first', want=0, edit=row(50, 0xfff0), **poly(rows=3, v=dict(y=50, xl=0, xr=40)))
    for k in (1, 2):   # handled scanlines, then one it does not handle: the loop head
        add(f'a span past ES\'s end after {k}', head=k, edit=row(50 - k, 0xfff0),
            **poly(rows=6, v=dict(y=50, xl=0, xr=40), ops=dict(e_xl=0, e_xr=0)))
    add('the source past SS\'s end first', want=0, edit=row(50, 0x1000 - 0xf7ee & 0xffff),
        **poly(rows=3, v=dict(y=50, xl=0xf7ee, xr=0xf7ee + 0x20)))
    # each segment's check alone
    base_tab = base_ram[ds * 16 + VARS['tab']] | base_ram[ds * 16 + VARS['tab'] + 1] << 8

    def ds_es(ram):
        put(ram, ss * 16 + 0x7d4, es)
        put(ram, es * 16 + VARS['tab'], base_tab)
    add('DS over ES (the key\'s DS)', want=0, regs=dict(ds=es), edit=ds_es, **poly())
    add('SS:[7D4h] in ES (the key\'s SS)', want=0, regs=dict(ss=es), edit=lambda ram: put(ram, es * 16 + 0x7d4, ds),
        **poly())
    add('the operands in ES (the key\'s CS)', want=0, regs=dict(cs=es), **poly())

    def zero(ram):
        put(ram, 0x7d4, 0)
        put(ram, VARS['tab'], 0)
    add('every segment 0 (the initial key)', want=0, regs=dict(cs=0, ds=0, es=0, ss=0), limit=0, edit=zero, **poly())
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
    operands = frozenset(B.SEG0[m] * 16 + o for m, lo, hi in p.smc_operands if m == 'UW.EXE'
                         for o in range(lo, hi + 1))
    row = ('UW.EXE', 0x010DA)
    if p.hle.get(row, (None, None))[1] != 'rt_hle_table_fill' or row not in p.compute_rows:
        raise SystemExit(f'no compute row table_fill at UW.EXE+{FIRST:05X} in annotations/hle.csv')
    resumes = p.compute_resumes[row]
    want = [('UW.EXE', 0x0118c), ('UW.EXE', 0x011d1), row]
    if resumes[:3] != want:
        raise SystemExit(f'table_fill resumes moved: {resumes}')
    if set(p.live_in[p.hle[row][0]]) - set(LIVE):
        raise SystemExit(f'table_fill: flags live beyond the native\'s: {p.live_in[p.hle[row][0]]}')
    limit = p.smc_limit
    cases = entries()
    cases += synthetic(*O.load_entry(ROOT / f'ref/dosbox/runs/native-{TAG}-{MILESTONES[0]}/trace/snap-entry0'))
    if row not in p.compute_sync_head:
        raise SystemExit('table_fill: annotations/hle.csv no longer keeps the head (sync head)')
    missed = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        text = SOURCE.read_text()
        for sync in (False, True):
            binary = native_binary(work, text, limit, sync)
            for c in cases:
                case(binary, c, code, operands)
        print(f'table_fill: {len(cases)} cases ({HITS * len(MILESTONES)} recorded) equal the original '
              'or declined, production and the sync form', flush=True)
        if args.sabotage:
            for plant, old, new in PLANTS:
                if args.plant not in plant:
                    continue
                if text.count(old) != 1:
                    raise SystemExit(f'plant {plant!r}: its text occurs {text.count(old)} times')
                try:
                    for sync in (False, True):
                        planted = native_binary(work, text.replace(old, new), limit, sync)
                        for c in cases:
                            case(planted, c, code, operands)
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
