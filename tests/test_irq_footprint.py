# Copied from Wing Commander 2 tests/test_irq_footprint.py at bd4f356 (manifest/references.tsv).
"""IRQ footprint proof (docs/irq-plan.md I2, translator/irq.py) for UW's handlers.

The proof holds on the program, matches build/gen/irq-footprint.csv and keeps the
facts the later steps rest on: every handler in irq.HANDLERS proved (INT 08h at
UW.EXE+2182A, INT 09h at +209CE, SBDIG.ADV's INT 0Fh at +04C4 and +052D); the ports;
the INT 08h handler's busy word, its saved SS:SP (save rows) and its private stack,
the tick counter it increments through DGROUP:2190 (203A:0710) and the keyboard's
scan code ring (578E:0300..033F) as handler-written; the call gate's two SBFM.ADV
functions; the voice-steal search's two stale reads (irq-stale.csv); SBFM.ADV's
sequence table as a far pointer table (irq-bounds.csv width `far`); the sync
instructions that meet handler-written memory in more than one 68k access held
(irq-hold.csv) and bracketed by `st`/`sf rt_irq_hold` in the generated text; and the
host monitor's buffer rule per byte (tests/irq_monitor.py buffer_races).

--sabotage: each SB plant edits one decoded instruction of SBDIG.ADV's INT 0Fh
handler at +04C4 (the smallest) and must fail its analysis with its message; each
UW plant takes one proof feature away from the INT 08h handler's proof (the stale
rows, the far table rows, LOOP's unrolling, caller words kept whole across a joined
call, the timer slots' segment rows) and must fail it; each buffer-rule and hold
plant must fail its check."""
from pathlib import Path
import argparse
import dataclasses
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from translator import cfg, emit, irq
sys.path.insert(0, str(ROOT / 'tests'))
import irq_monitor

EXE, SBFM, SBDIG = 'UW.EXE', 'SBFM.ADV', 'SBDIG.ADV'
TICK = (EXE, 0x2182A)      # the INT 08h handler
SB = (SBDIG, 0x004C4)      # SBDIG.ADV's IRQ 7 test handler (8 instructions)
WRITTEN = [('2142', 0x0002, 0x0003),     # the busy word (+21835, +218DD)
           ('2142', 0x03B4, 0x03B7),     # the saved SS:SP (+21846, +2184B)
           ('2142', 0x01B4, 0x03B3),     # the private stack
           ('203A', 0x0710, 0x0713),     # the tick counter (+1CC30, +1CC34)
           ('578E', 0x0300, 0x033F)]     # the scan code ring (+209D9)
PORTS = {0x20, 0x21, 0x60, 0x61, 0x228, 0x229, 0x22C, 0x22E, 0x02, 0x03, 0x0A, 0x0B, 0x0C, 0x83}
STALE = {irq.site((SBFM, 0x023FC)), irq.site((SBFM, 0x0241E))}


def edit(prog, node, **change):
    u = prog.units[node[0]]
    u.insns[node[1]] = dataclasses.replace(u.insns[node[1]], **change)


def operand(prog, node, k, **change):
    i = prog.node_insn(node)
    ops = list(i.operands)
    ops[k] = dataclasses.replace(ops[k], **change)
    edit(prog, node, operands=tuple(ops))


def unsaved_register(prog):
    # push dx -> push cx: dx is popped from a slot that never held it
    operand(prog, (SBDIG, 0x004C4), 0, name='cx')
    return 'dx'


def undeclared_port(prog):
    # the EOI's out 20h,al -> out 22h,al
    operand(prog, (SBDIG, 0x004DF), 0, value=0x22)
    return 'not in PORTS'


def far_return(prog):
    # the handler's IRET -> RETF: the frame's flags word is left behind
    edit(prog, (SBDIG, 0x004E3), op='retf')
    return 'return'


PLANTS = {'unsaved-register': unsaved_register, 'undeclared-port': undeclared_port,
          'far-return': far_return}


class Swap:
    """Replace module attributes for one proof run."""

    def __init__(self, **values):
        self.values = values

    def __enter__(self):
        self.old = {k: getattr(irq, k) for k in self.values}
        for k, v in self.values.items():
            setattr(irq, k, v)

    def __exit__(self, *exc):
        for k, v in self.old.items():
            setattr(irq, k, v)


# Each UW plant: the irq attributes it replaces and the message its INT 08h proof must
# then fail with (MEASURED on the clean proof's features, S9)
UW_PLANTS = {
    'no-stale-rows': (dict(stale=lambda: {}), 'SBFM.ADV+023FC: reads the stack'),
    'no-far-tables': (dict(far_tables=lambda: {}), 'segment register from [803F:29E1-2A00]'),
    'no-segs-rows': (dict(segs=lambda: []), 'segment register from'),
    'no-loop-unroll': (dict(DEC_UNROLL=0), 'SBFM.ADV+030EF: segment register from'),
    'no-caller-words': (dict(caller_word=lambda v: False), 'reads interrupted'),
}


def check(proof):
    proof.raise_errors()
    assert set(proof.fps) == set(irq.HANDLERS), sorted(proof.fps)
    for e, fp in proof.fps.items():
        assert not fp.errors and fp.nodes, (irq.site(e), fp.errors[:3])
    ports = {p for p, _ in proof.fp.ports}
    assert PORTS <= ports <= set(irq.PORTS), sorted(map(hex, ports))
    for cls, a, b in WRITTEN:
        spans = [(lo, hi) for (c, lo, hi, kind) in proof.fp.mem if c == cls and kind == 'w']
        missing = [x for x in range(a, b + 1) if not any(lo <= x <= hi for lo, hi in spans)]
        assert not missing, f'{cls} bytes not handler-written: {[hex(x) for x in missing][:4]}'
    assert {(c, lo) for c, lo, hi in proof.fp.saves} == {('2142', 0x03B4), ('2142', 0x03B6)}, \
        dict(proof.fp.saves)
    runtime = set(proof.fp.runtime)
    for row in ('call gate function BAh', 'call gate function C1h', 'rt_bios_int08',
                'far table 803F:29E1-2A00 offset load'):
        assert any(r.startswith(row) for r in runtime), (row, sorted(runtime))
    assert set(proof.fp.stale) == STALE, sorted(proof.fp.stale)
    assert proof.held <= {n for n, *_ in proof.sync}, sorted(proof.held)
    csv = ROOT / 'build/gen/irq-footprint.csv'
    if csv.exists():
        want = csv.read_text().splitlines()[1:]
        assert proof.rows() == want, 'build/gen/irq-footprint.csv is stale: run make gen'
        assert emit.held_points() == proof.held, 'build/gen/irq-hold.csv is stale: run make gen'
        texts = {m: (ROOT / f'build/gen/{m}.s').read_text() for m in {n[0] for n in proof.held}}
        held_text(texts, proof.held)
    return len(proof.sync)


def held_text(texts, held):
    """Each held instruction's code starts with `st rt_irq_hold` and has its one
    `sf rt_irq_hold` where irq.hold_span puts it: after its last line before the
    next label, or after a far call's pointer loads (then only stack pushes)."""
    for mod, off in sorted(held):
        lines = texts[mod].split('\n')
        at = next((k for k, x in enumerate(lines) if x.startswith(emit.label(mod, off) + ':')), None)
        assert at is not None, f'{irq.site((mod, off))}: no label in the generated text'
        np = emit.label(mod, off) + '_np:'     # a sync point: its poll test comes first
        if any(x.startswith(np) for x in lines[at + 1:at + 8]):
            at = next(k for k in range(at + 1, at + 8) if lines[k].startswith(np))
        body = []
        for x in lines[at + 1:]:
            if x and not x[0].isspace():
                break
            body.append(x.strip())
        inner = [x for x in body if x not in ('st rt_irq_hold', 'sf rt_irq_hold')]
        k = irq.hold_span(['\t' + x for x in inner])
        assert k is not None and body == ['st rt_irq_hold', *inner[:k], 'sf rt_irq_hold', *inner[k:]], \
            f'{irq.site((mod, off))} is not held: {body[:3]}'


def buffer_rule(races=irq_monitor.buffer_races):
    """Buffer bytes 100-103 read in ticks 10-20, byte 200 in ticks 10-500: a
    generated write of a byte inside its own read window races; after its last
    read (a reload of played bytes), before its first, or from a service, not."""
    reads = {a: [10, 20, 'b'] for a in range(100, 104)}
    reads[200] = [10, 500, 'b']
    w = lambda lin, tick, generated=True: (lin, 2, 'site', generated, tick)
    assert len(races(reads, [w(102, 15)])) == 1, 'write inside a byte\'s read window passed'
    assert len(races(reads, [w(199, 300)])) == 1, 'write reaching a byte still read passed'
    for quiet in (w(100, 300), w(100, 5), w(102, 15, False)):
        assert not races(reads, [quiet]), f'no race flagged: {quiet}'
    # the bytes a write changes: a write inside the window that keeps byte 102's
    # value and changes 103's races on 103 only; one that changes neither, not
    assert len(races(reads, [(102, 2, 'site', True, 15, {103})])) == 1, 'changed byte in the window passed'
    assert not races(reads, [(102, 2, 'site', True, 15, set())]), 'unchanged bytes flagged'
    return 7


def hold_plants():
    """Each held instruction's generated text with its st or its sf dropped."""
    held = emit.held_points()
    if not held:
        return
    texts = {m: (ROOT / f'build/gen/{m}.s').read_text() for m in {n[0] for n in held}}
    n = sorted(held)[0]
    lines = texts[n[0]].split('\n')
    at = next(k for k, x in enumerate(lines) if x.startswith(emit.label(*n) + ':'))
    for name, drop in (('hold: no st', '\tst rt_irq_hold'), ('hold: no sf', '\tsf rt_irq_hold')):
        k = lines.index(drop, at)
        yield name, {**texts, n[0]: '\n'.join(lines[:k] + lines[k + 1:])}, held


BUFFER_PLANTS = {
    'buffer rule: first read only': lambda reads, writes: [
        w for w in writes if w[3] and any(a in reads and reads[a][0] <= w[4] for a in range(w[0], w[0] + w[1]))],
    'buffer rule: no races': lambda reads, writes: [],
    'buffer rule: unchanged bytes race': lambda reads, writes: irq_monitor.buffer_races(
        reads, [w[:5] for w in writes]),
}


def plant(units, name):
    prog = emit.Program(units, sync={})
    expect = PLANTS[name](prog)
    fp = irq.Handler(prog, SB).run()
    hit = [e for e in fp.errors if expect in e]
    if not hit:
        raise AssertionError(f'{name} escaped ({len(fp.errors)} errors: {fp.errors[:3]})')
    return hit[0][:160]


def uw_plant(units, name):
    values, expect = UW_PLANTS[name]
    with Swap(**values):
        try:
            fp = irq.Handler(emit.Program(units, sync={}), TICK).run()
            errors = fp.errors
        except irq.Violation as e:     # a state explosion is a failed proof too
            errors = [str(e)]
    hit = [e for e in errors if expect in e]
    if not hit:
        raise AssertionError(f'{name} escaped ({len(errors)} errors: {errors[:3]})')
    return f'{len(errors)} errors, first: {hit[0][:140]}'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sabotage', action='store_true')
    ap.add_argument('--plants', help='with --sabotage: only these (comma-separated)')
    args = ap.parse_args()
    units = cfg.build()
    if args.sabotage:
        names = args.plants.split(',') if args.plants else [*PLANTS, *UW_PLANTS, *BUFFER_PLANTS, 'hold']
        for name in names:
            if name in PLANTS:
                print('caught', name, plant(units, name), flush=True)
            elif name in UW_PLANTS:
                print('caught', name, uw_plant(units, name), flush=True)
        for name, races in BUFFER_PLANTS.items():
            if name not in names:
                continue
            try:
                buffer_rule(races)
            except AssertionError as error:
                print('caught', name, error, flush=True)
            else:
                raise AssertionError(f'{name} escaped')
        for name, texts, held in hold_plants() if 'hold' in names else ():
            try:
                held_text(texts, held)
            except AssertionError as error:
                print('caught', name, error, flush=True)
            else:
                raise AssertionError(f'{name} escaped')
        print('all plants caught')
    else:
        for entry in (SB, TICK):
            clean = irq.Handler(emit.Program(units, sync={}), entry).run()
            assert not clean.errors, clean.errors[:3]     # the plants' control
        n = check(irq.Proof(emit.Program(units, sync={})))
        print(f'irq footprint: {n} sync accesses, buffer rule {buffer_rule()} cases: ok')
