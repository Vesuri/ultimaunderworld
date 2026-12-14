#!/usr/bin/env python3
"""The shading pass as a whole-routine native (annotations/hle.csv service shade_pass,
src/runtime/compute_shade_pass.s) against the original x86.

    python3 tests/test_shade_pass.py [--sabotage] [--plant TEXT]

The form of X-Wing's tests/test_starfield.py at b7314849. Each case: the original under
tools/compute_oracle.py from UW.EXE+01877 to its RET at +01824 (or, where the native
resumes at the loop head +01877, to that head after as many records as it ran), and the
native in the 68k harness; compute_oracle.compare over all RAM, every register, every
status flag (all live at the RET: emit.Program live_in) but the SHL's undefined AF, and the
code write-address set. The native must keep the segment bases and its stack. A declined
case must leave every register, flag and byte untouched (d7 = 0) and call no runtime; a
handled one must call rt_ems_seg exactly when the view buffer is at D001h or above and a
run was stored.

Entries: the recorded ones (tools/native_entries.py shadepass UW.EXE+01877 1,57,1000
--milestones m05-level1,m09-turn; missing ones fail), and synthetic record lists written
over the first m05 entry's (its RAM holds the original code, the row table and the shade
table): random lists of shade and graded runs, each run alone (rising, falling, swapped
ends, count 1, w0's bit 0 both ways), a shade difference of 8000h with a count dividing
32768, the terminator alone and in its forms, the view buffer in the EMS frame; the
declines (TF, DF, each routine word another, SP below 6, the records and the view buffer
in the VGA window, at the first record a divide error, a count of 8000h, a run past the
view buffer's end, records past SI's end) and the same records after handled ones (the
loop-head resume).

Every case runs on both images' forms (annotations/hle.csv sync head; owner, 2026-12-03):
production, assembled without UW_SYNC, runs the loop whole and must reach the original's
resume (the head only where a case declines a later record); the sync image's form
(UW_SYNC) must stop at the first of the original's RET and the head after one record.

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
FIRST = 0x01877
RET = (CS, 0x0F24)                  # UW.EXE+01824
HEAD = (CS, 0x0F77)                 # UW.EXE+01877, the loop head
RESUME = {1: RET, 5: HEAD}          # d7: the row's resumes (the RET, then its loop heads)
HITS = 3
MILESTONES = ('m05-level1', 'm09-turn')
LIVE = ('CF', 'PF', 'AF', 'ZF', 'SF', 'OF')
TF, DF = 1 << FLAG_BIT['TF'], 1 << FLAG_BIT['DF']
SYM_AT = 0xD00000
SOURCE = ROOT / 'src/runtime/compute_shade_pass.s'

PLANTS = (
    ('TF not declined', '\ttst.b\tG_TF(a6)\n\tbne\tsp_no\n', ''),
    ('DF not declined', '\ttst.b\tG_DF(a6)\n\tbne\tsp_no\n', ''),
    ('the shade routine word unchecked', '\tcmp.w\t#SP_RUN,(-SP_F27-1,a0)\n\tbne\tsp_no\n', ''),
    ('the graded routine word unchecked', '\tcmp.w\t#SP_GRAD,(-SP_F29-1,a0)\n\tbne\tsp_no\n', ''),
    ('SP below 6 not declined', '\tcmp.w\t#6,d6\n\tbcs\tsp_no', '\tcmp.w\t#0,d6\n\tbcs\tsp_no'),
    ('records in the VGA window', '\tsub.w\t#$9001,d7\n\tcmp.w\t#$2fff,d7\n\tbcs\tsp_no',
     '\tsub.w\t#$9001,d7\n\tcmp.w\t#$0000,d7\n\tbcs\tsp_no'),
    ('the VGA window unchecked', '\tcmp.w\t#$2fff,d6\n\tbcs.s\t.bad', '\tcmp.w\t#$0000,d6\n\tbcs.s\t.bad'),
    ('records past SI\'s end', '\tcmp.w\t#$fff6,d7\n\tbhi\tsp_si_end', '\tcmp.w\t#$fffe,d7\n\tbhi\tsp_si_end'),
    ('the swap on w2 = w1', '\tble.s\t.count\t\t\t; w2 >= w1', '\tblt.s\t.count\t\t\t; w2 >= w1'),
    ('the swap unsigned', '\tble.s\t.count\t\t\t; w2 >= w1', '\tbls.s\t.count\t\t\t; w2 >= w1'),
    ('s0 unswapped', '\texg\td3,d5\t\t\t; s0 w4, s1 w3\n', ''),
    ('the count not checked', '\tcmp.w\t#$7ffe,d7\n\tbhi\tsp_out', '\tcmp.w\t#$fffe,d7\n\tbhi\tsp_out'),
    ('the count one short', '\taddq.w\t#1,d7\t\t\t; the count\n', ''),
    ('the row table misread', '\tmove.w\t#$7ffe-ROWS,d6\n', '\tmove.w\t#$7ffe-ROWS-2,d6\n'),
    ('the run end unchecked', '\tbne\tsp_out\t\t\t; the run past DS\'s end', '\tnop'),
    ('the run end off by one', '\tbcc.s\t.in\n', '\tbcc.s\t.in\n\tbeq\tsp_out\n'),
    ('the falling step not negated', '\ttst.w\td5\n\tbpl.s\t.step\n\tneg.w\td6\t\t\t; a falling shade\n',
     '\tbra.s\t.step\n'),
    ('the fraction byte low', '\tlsr.l\t#8,d6\t\t\t; BH q1', '\tnop\t\t\t; BH q1'),
    ('the quotient dropped', '\tmove.w\ta0,d6\n\tswap\td6\t\t\t; q1:fraction', '\tclr.w\td6\n\tswap\td6\t\t\t; q1:fraction'),
    ('the divide error not caught', '\ttst.w\td6\n\tbne\tsp_out\t', '\ttst.w\td6\n\tnop\t'),
    ('the 8000h quotient unsigned', '\tneg.w\td6\t\t\t; IDIV\'s quotient of -8000h\n', ''),
    ('the run end check loses DI', '.in:\tsub.w\td7,d6\t\t\t; DI\n', '.in:\n'),
    ('the graded run\'s step lost', '\tmove.l\td7,d5\n\tswap\td5\t\t\t; the step (BX)', '\tmove.w\td7,d5\n\tswap\td5\t\t\t; the step (BX)'),
    ('the view buffer not exposed past D001h', '\tscs\t(F_EMS,sp)', '\tst\t(F_EMS,sp)'),
    ('the view buffer exposed below D001h', '\tscs\t(F_EMS,sp)', '\tsf\t(F_EMS,sp)'),
    ('w0 not stored', '\tmove.w\td0,(-SP_F25-1,a1)\t; CS:[0F25h] = w0\n', ''),
    ('s0 not stored', '\tmove.w\td3,($7ffe-S0,a2)\t; s0\n', ''),
    ('x not stored', '\tmove.w\td1,($7ffe-X0,a2)\t; the start x\n', ''),
    ('DS not pushed', '\tmove.w\tG_DS(a6),(a1)\t\t; PUSH DS\n', ''),
    ('the pushes misplaced', '\tlea\t(-1,a2,a0.w),a0', '\tlea\t(1,a2,a0.w),a0'),
    ('ES not pushed (shade)', '\tmove.w\tG_ES(a6),(2,a1)\t\t; PUSH ES (below DS\'s)\n', ''),
    ('SI not pushed', '\tmove.w\ta4,(2,a1)\t\t; PUSH SI\n', ''),
    ('ES not pushed (graded)', '\tmove.w\tG_ES(a6),(4,a1)\t\t; PUSH ES\n', ''),
    ('the view buffer not exposed', '\tjsr\trt_ems_seg\t\t; the view buffer\'s frame pages, as its load copies them in\n', ''),
    ('SI not past the record', '\tlea\t(10,a4),a4\t\t; SI past the record', '\tlea\t(8,a4),a4'),
    ('BP not the record\'s', '\tmove.w\td2,d5\n\teori.w\t#$7fff,d5\t\t; BP the end x', '\tmove.w\td1,d5\n\teori.w\t#$7fff,d5\t\t; BP the end x'),
    ('DH not s0', '\tlsl.w\t#8,d2\t\t\t; DH s0', '\tlsl.w\t#7,d2\t\t\t; DH s0'),
    ('the wrap test off', '\tcmp.w\t#$ff00,d6\n\tbhi.s\t.wrap', '\tcmp.w\t#$ff6e,d6\n\tbhi.s\t.wrap'),
    ('the wrap never taken', '\tbhi.s\t.wrap\t\t\t; DL\'s would wrap', '\tnop\t\t\t; DL\'s would wrap'),
    ('the fast table off by one', '\tadda.l\t#$7fff-$ff,a1', '\tadda.l\t#$7fff-$fe,a1'),
    ('the fast byte not inverted', '\tnot.b\td7\n\tmove.b\t(a1,d7.w),(a0)', '\tmove.b\t(a1,d7.w),(a0)'),
    ('CX not cleared (fast)', '\tdbf\td1,.run\n\tclr.w\td1\n', '\tdbf\td1,.run\n'),
    ('DL not the last byte (fast)', '\tnot.b\td7\n\tmove.b\td7,d2\t\t\t; DL', '\tmove.b\td7,d2\t\t\t; DL'),
    ('BH not the last stored (fast)', '\tmove.b\t(1,a0),d6\t\t; BH the last byte stored', '\tmove.b\t(a0),d6\t\t; BH the last byte stored'),
    ('the shade table offset dropped', '\tadd.w\t#SHADES,d7\n\teori.w\t#$7fff,d7\n\tmove.b\t(a1,d7.w),d6',
     '\teori.w\t#$7fff,d7\n\tmove.b\t(a1,d7.w),d6'),
    ('AX not the table segment', '\tmove.w\t(F_SEG1,sp),d0\t; AX the table\'s segment\n', ''),
    ('the shade run\'s DI not advanced', '\tadd.w\td7,a5\t\t\t; DI + count (its low word)\n\tmove.w\td2,d6\n',
     '\tmove.w\td2,d6\n'),
    ('BP not doubled', '\tadd.w\td5,d5\t\t\t; SHL BP,1\n', ''),
    ('BL not 80h', '\tmove.b\t#$80,d3\t\t\t; BH s0, BL 80h', '\tmove.b\t#$00,d3'),
    ('the parity swap inverted', '\tbeq.s\t.keep', '\tbne.s\t.keep'),
    ('F25 not shifted', '.keep:\tlsr.w\t#1,d0\n', '.keep:\n'),
    ('the graded table not inverted', '\tadd.w\ta4,d7\t\t\t; BX + SI\n\tnot.w\td7\n', '\tadd.w\ta4,d7\t\t\t; BX + SI\n'),
    ('CH row unstepped', '\tadd.w\td5,d1\t\t\t; CX += BP\n', ''),
    ('the last carry from DX always', '\tcmp.w\td5,d1\t\t\t; the last ADD\'s carry', '\tcmp.w\td5,d2\t\t\t; the last ADD\'s carry'),
    ('the last carry dropped', '.cf:\tscs\t(F_CF,sp)\n', '.cf:\n'),
    ('BP not restored', '\teori.w\t#$7fff,d5\t\t; BP\n\tmovea.l\td6,a4', '\tmovea.l\td6,a4'),
    ('the graded run\'s DI not advanced',
     '\tadd.w\td7,a5\t\t\t; DI + count (its low word)\n\tmovea.l\t(F_T2,sp),a1', '\tmovea.l\t(F_T2,sp),a1'),
    ('the SHL flags dropped', '\tmove.w\tccr,G_FL(a6)\n\tmove.b\td0,G_PF(a6)\n\taddq.l\t#2,a4', '\taddq.l\t#2,a4'),
    ('SI not past the terminator', '\taddq.l\t#2,a4\n', ''),
    ('the terminator not stored', '\tmove.w\td0,(-SP_F25-1,a0)\n\tasl.w', '\tasl.w'),
    ('the registers not saved', '\tmovem.l\td0-d3/d5,(F_REGS,sp)\t; the last run\'s', '\tnop\t; the last run\'s'),
    ('the registers not put back', 'sp_out:\tmovem.l\t(F_REGS,sp),d0-d3/d5\n', 'sp_out:\n'),
    ('the head\'s CF from the INC', '\tandi.w\t#$000e,G_FL(a6)\t\t; CF (and X) 0 from the SUB\n', ''),
    ('the head\'s ZF dropped', '\tmoveq\t#$04,d7\t\t\t; DEC AX to 0', '\tmoveq\t#$00,d7\t\t\t; DEC AX to 0'),
    ('a mid-list record declined', '\tcmpa.l\t(F_SI0,sp),a4\n\tbeq.s\t.none', '\tbra.s\t.none'),
    ('the entry SI not kept', '\tmove.l\ta4,(F_SI0,sp)', '\tmove.l\ta5,(F_SI0,sp)'),
    ('the shade run not marked', '\tmove.b\t#1,(F_CF,sp)\t\t; the last run a shade run\n', ''),
    ('the terminator at SI\'s end missed', '\tmove.w\t(a3,d6.w),d0\t\t; w0\n\tbmi\tsp_term\n\tbra\tsp_out', '\tbra\tsp_out'),
    ('the wrong loop head', 'LOOP_ID\tequ\t5', 'LOOP_ID\tequ\t4'),
    ('the sync form loops on', '\tbne\tsp_out\t\t\t; one record a call', '\tnop\t\t\t; one record a call'),
    ('production returns at the head', '\tifd\tUW_SYNC\n\tcmpa.l\t(F_SI0,sp),a4\n\tbne\tsp_out\t\t\t; one record a call: the head, to poll\n\tendif\n',
     '\tcmpa.l\t(F_SI0,sp),a4\n\tbne\tsp_out\n'),
)

EXPECTED: dict = {}


def native_binary(work: Path, text: str, limit: int, sync: bool = False):
    """production, or the sync image's form (UW_SYNC: one record a call, then the head)"""
    body = [line for line in text.split('\n')
            if not line.strip().startswith(('include', 'xdef', 'xref', 'section'))]
    src = [equates()] + [f'{n}\tequ\t${a:x}' for n, a in D.STUB_AT.items()]
    src += [f'smc_seg_limit\tequ\t${SYM_AT:x}']
    src += [f'\torg\t${D.CODE:x}', f'\tmove.l\t#${CS:x},d6', '\tjsr\trt_hle_shade_pass',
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


def case(binary, c, code):
    label, ram, regs, want = c['label'], c['ram'], c['regs'], c['want']
    sync = binary[2]
    key = (label, sync)
    if want and key not in EXPECTED:
        # production: the RET, or the head after the records handled; the sync form: the
        # first of the RET and the head after one record
        heads = 1 if sync else c['records'] if want == 5 else None
        try:
            EXPECTED[key] = O.run(ram, regs, RET, returns=(HEAD,) if heads else (),
                                  skip={HEAD: heads} if heads else None, limit=4_000_000)
        except ValueError as e:
            raise SystemExit(f'{label}: the original: {e}')
    expected = EXPECTED.get(key)
    if want:
        want = {v: k for k, v in RESUME.items()}[expected['at']]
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
    assert d7 == want, (label, 'declined or wrong resume', d7, want)
    view = regs['ss'] * 16 + 0x95a
    vseg = ram[view] | ram[view + 1] << 8
    assert len(ems) == (1 if vseg >= 0xd001 and c.get('stored', True) else 0), (label, 'rt_ems_seg calls', ems,
                                                                                  'sync' if sync else '')
    got.update(cs=RESUME[want][0], ip=RESUME[want][1])
    actual = dict(registers=got, flags=word, writes=writes, ram=after)
    errors = O.compare(expected, actual, LIVE, code)
    assert not errors, (label, errors, {k: (hex(v), hex(actual['registers'].get(k, -1)))
                                        for k, v in expected['registers'].items()
                                        if actual['registers'].get(k) != v},
                        hex(expected['flags']), hex(word), first_difference(expected['ram'], after))


def entries():
    out = []
    for milestone in MILESTONES:
        for k in range(HITS):
            path = ROOT / f'ref/dosbox/runs/native-shadepass-{milestone}/trace/snap-entry{k}'
            if not path.exists():
                raise SystemExit(f'{path.relative_to(ROOT)} missing: tools/native_entries.py shadepass '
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
    rng = random.Random('shade_pass')
    ds, si, ss, cs = base_regs['ds'], base_regs['si'], base_regs['ss'], base_regs['cs']
    plain = base_regs['flags'] & ~(TF | DF)

    def add(label, records, want=1, term=0xffff, regs=None, at=None, ram_edit=None, done=None,
            stored=True, write=True, limit=None):
        ram = bytearray(base_ram)
        r = dict(base_regs, **dict(dict(flags=plain), **(regs or {})))
        p = r['ds'] * 16 + (r['si'] if at is None else at)
        if at is not None:
            r['si'] = at
        for rec in records if write else ():
            for k, w in enumerate(rec):
                put(ram, p + 2 * k, w & 0xffff)
            p += 10
        if write:
            put(ram, p, term)
        if ram_edit:
            ram_edit(ram)
        out.append(dict(label=label, ram=O.CapturedRAM(bytes(ram), base_ram.captured_bytes, base_ram.holes),
                        regs=r, want=want, records=done if done is not None else len(records) - (want == 5),
                        stored=stored, limit=limit))

    def rec(flat=None, count=None, rising=None, swap=None):
        flat = rng.random() < 0.4 if flat is None else flat
        n = rng.randrange(1, 100) if count is None else count
        x0 = rng.randrange(0, 172 - n + 1)
        s0 = rng.randrange(0, 32)
        s1 = s0 if flat else rng.choice([v for v in range(32) if v != s0])
        if rising is not None and not flat:
            s0, s1 = sorted((s0, s1)) if rising else sorted((s0, s1), reverse=True)
        w0 = rng.randrange(0, 100)
        if swap if swap is not None else rng.random() < 0.5:
            return (w0, x0 + n - 1, x0, s1, s0)
        return (w0, x0, x0 + n - 1, s0, s1)

    for k in range(12):
        add(f'random list {k}', [rec() for _ in range(rng.randrange(1, 40))])
    add('the terminator alone', [])
    add('the terminator 8000h', [rec()], term=0x8000)
    add('a shade run', [rec(flat=True)])
    add('a shade run of one', [rec(flat=True, count=1)])
    add('a shade run swapped', [rec(flat=True, swap=True)])
    add('a rising run', [rec(flat=False, rising=True, swap=False)])
    add('a falling run', [rec(flat=False, rising=False, swap=False)])
    add('a rising run swapped', [rec(flat=False, rising=True, swap=True)])
    add('a graded run of one', [rec(flat=False, count=1)])
    add('a graded run of two', [rec(flat=False, count=2)])
    add('w0 odd', [(41, 10, 60, 3, 20)])
    add('w0 even', [(40, 10, 60, 3, 20)])
    add('a steep step', [(30, 20, 24, 0, 255)])
    add('a fraction only', [(31, 20, 150, 4, 5)])
    add('a shade difference of 8000h over 4', [(20, 10, 13, 0, 0x8000)])
    add('a shade difference of 8000h over 1', [(20, 10, 10, 0x8000, 0)])
    add('shade words above a byte', [(22, 5, 90, 0x1234, 0x1300)])
    # the shade run's table offset (s0's low byte, the byte) + 696Eh: 95h's cannot wrap, 96h's can
    add('a shade run at s0 95h', [(22, 5, 90, 0x95, 0x95)])
    add('a shade run at s0 96h (the offset wraps)', [(23, 5, 90, 0x96, 0x96)])
    add('a shade run at s0 12FFh (the offset wraps)', [(24, 0, 171, 0x12ff, 0x12ff)])
    add('a start x below 0 (signed ends)', [(20, -2, 5, 3, 9), (21, 6, -1, 9, 3)])
    add('a shade difference of 8000h over 1024', [(5, 0, 1023, 0, 0x8000)])   # BH 20h or E0h
    add('the row table of a negative w0 bit', [(0x7fff, 0, 3, 1, 1)],
        ram_edit=lambda ram: put(ram, ss * 16 + ((2 * 0x7fff + 0x95e) & 0xffff), 0x100))
    add('the view buffer in the EMS frame', [(10, 5, 50, 2, 9), (20, 30, 40, 4, 4)],
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95a, 0xe800))    # page 2, the one captured
    add('a mixed list', [rec(flat=True), rec(flat=False), rec(flat=True), rec(flat=False)])
    # declines
    add('TF', [rec()], want=0, regs=dict(flags=plain | TF))
    add('DF', [rec()], want=0, regs=dict(flags=plain | DF))
    add('the shade routine +0182B', [rec()], want=0,
        ram_edit=lambda ram: put(ram, cs * 16 + 0xf27, 0x0f2b))
    add('the graded routine +018F7', [rec()], want=0,
        ram_edit=lambda ram: put(ram, cs * 16 + 0xf29, 0x0ff7))
    add('SP 4', [rec()], want=0, regs=dict(sp=4))
    add('the records in the VGA window', [], want=0, regs=dict(ds=0xa000), write=False)
    add('the view buffer in the VGA window', [rec()], want=0,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95a, 0xa000))
    # the generated program has no cell cache (smc_seg_limit 0): a limit of its own here
    add('the view buffer below the cell caches', [rec()], want=0, limit=0x4900,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95a, 0x48ff))
    add('a shade table below the cell caches', [rec()], want=0, limit=0x0f0c)
    add('a shade table at the cell caches\' limit', [rec()], limit=0x0f0b)
    fault = (20, 10, 12, 0, 0x8000)          # count 3: 32768 / 3 leaves a remainder
    add('a divide error first', [fault], want=0)
    add('a divide error after three', [rec(), rec(flat=True), rec(flat=False), fault], want=5)
    add('a divide error after a shade run', [rec(flat=True), fault], want=5)
    add('a divide error after a graded run', [rec(flat=False), fault], want=5)
    # s0 FFh, count 4, step 40h (BP 80h): DX's last ADD carries, CX's (the last) does not
    add('a divide error after a graded run ending on CX', [(40, 10, 13, 0xff, 0x100), fault], want=5)
    add('a divide error after a shade run to DS\'s end', [(20, 0, 3, 5, 5), fault], want=5,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95e + 40, 0xfffc))
    add('a divide error after a graded run to DS\'s end', [(20, 0, 3, 5, 9), fault], want=5,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95e + 40, 0xfffc))
    add('a count of 8000h first', [(20, 0, 0x7fff, 1, 2)], want=0)
    add('a count of 8000h after one', [rec(), (20, 0, 0x7fff, 1, 2)], want=5)
    add('a run past DS\'s end first', [(20, 0, 3, 1, 2)], want=0,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95e + 40, 0xfffe))
    add('a run past DS\'s end after one', [(30, 0, 3, 1, 2), (20, 0, 3, 1, 2)], want=5,
        ram_edit=lambda ram: put(ram, ss * 16 + 0x95e + 40, 0xfffe))
    add('records past SI\'s end', [(20, 0, 3, 1, 2)], want=0, at=0xfff8)
    add('a terminator at SI FFFEh', [], want=1, at=0xfffe)
    add('a terminator at SI FFFFh', [], want=0, at=0xffff, term=0x0000,
        ram_edit=lambda ram: put(ram, ds * 16 + 0xffff, 0xffff))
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
    if p.hle.get(row, (None, None))[1] != 'rt_hle_shade_pass' or row not in p.compute_rows:
        raise SystemExit(f'no compute row shade_pass at UW.EXE+{FIRST:05X} in annotations/hle.csv')
    if row not in p.compute_sync_head:
        raise SystemExit('shade_pass: annotations/hle.csv no longer keeps the head (sync head)')
    resumes = p.compute_resumes[row]
    if (resumes[0], resumes[4]) != (('UW.EXE', 0x01824), row):
        raise SystemExit(f'shade_pass resumes moved: {resumes}')
    if set(p.live_in[p.hle[row][0]]) != set(LIVE):
        raise SystemExit('shade_pass: the flags live at the RET changed')
    limit = p.smc_limit
    cases = entries()
    cases += synthetic(cases[0]['ram'], cases[0]['regs'])
    missed = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        text = SOURCE.read_text()
        for sync in (False, True):
            binary = native_binary(work, text, limit, sync)
            for c in cases:
                case(binary, c, code)
        print(f'shade_pass: {len(cases)} cases ({HITS * len(MILESTONES)} recorded) equal the original '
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
                            case(planted, c, code)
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
