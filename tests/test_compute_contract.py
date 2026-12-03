# Adapted from Secret Weapons of the Luftwaffe tests/test_compute_contract.py at b6fbf17 (manifest/references.tsv).
"""Fail-closed compute-row admission (translator/compute.py validate); no guest routine
is replaced by this test.

    python3 tests/test_compute_contract.py [--sabotage]

SWOTL's admission cases (graph, check) on UW's module, and UW's port writes (S13,
compute.port_write): a row declaring ports admits OUT DX,AL in its root and records it
(Region.outs); OUT DX,AX, OUT imm8,AL, IN, an OUT in a callee, and an OUT in a row
declaring none still reject; emit.Program rejects a row whose ports its root never
writes, ports on a hook row, and the view copy's row (annotations/hle.csv view_copy)
without its ports. UW's range start (S13, hle.csv start): a root below the entry is
admitted from `start`, rejected without it, below it, and with a start after the entry;
emit.Program rejects the shading pass's row (annotations/hle.csv shade_pass) without its
start, and a start on a hook row. --sabotage: the effect guard removed, the port rule
widened to any OUT and to callees, the start ignored and the start's bound dropped, each
caught.
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from translator import compute
from translator.decode import decode
from translator.lower import LowerError


def graph():
    nodes = {n: ('UW.EXE', off) for n, off in enumerate((0, 10, 20, 3, 30, 40, 6, 15, 25))}
    insns = {nodes[n]: decode(bytes.fromhex(code), 0) for n, code in
             ((0, '90'), (1, '90'), (2, 'c3'), (3, 'e80000'),
              (4, '90'), (5, 'c3'), (6, 'eb00'), (7, 'cb'), (8, '90'))}
    p = NS(succ={nodes[0]: [nodes[1]], nodes[1]: [nodes[2]],
                 nodes[2]: ['ret'], nodes[3]: [nodes[4]],
                 nodes[4]: [nodes[5]], nodes[5]: ['ret'],
                 nodes[6]: [nodes[0]], nodes[7]: ['ret'], nodes[8]: [nodes[2]]},
           call_site={nodes[3]: nodes[1]}, loop_heads=set(),
           hle={}, diagnostic_hooks={},
           units={'UW.EXE': NS(manager_calls={})},
           node_insn=lambda n: insns.get(n))
    return p, nodes, insns


def check(validate):
    p, n, insns = graph()
    assert validate(p, n[0], n[2])[:2] == ({n[0], n[1]}, (n[2],))
    assert validate(p, n[3], n[2])[:2] == ({n[3], n[4], n[5], n[1]}, (n[2],))
    count = 2
    # RC5: loops are admitted; a root loop head is a resume, a callee's is not
    p, n, insns = graph()
    p.succ[n[1]] = [n[2], n[3]]
    p.loops = {n[3], n[4]}
    p.succ[n[4]] = [n[5], n[4]]
    row = validate(p, n[3], n[2])
    assert row.body == {n[3], n[4], n[5], n[1]} and row.loops == (n[3],)
    count += 1
    # U8: an early return in the range is another resume; a REP off the poll
    # set is compute; the divide-fault edge is a decline edge; `end` widens
    # the range past the return (compiled C's out-of-line loop bodies)
    p, n, insns = graph()
    p.succ[n[1]] = [n[7]]
    assert validate(p, n[3], n[2]).returns == (n[7], n[2])
    p, n, insns = graph()
    insns[n[4]] = decode(bytes.fromhex('f3aa'), 0)
    assert n[4] in validate(p, n[3], n[2]).body
    p, n, insns = graph()
    insns[n[1]] = decode(bytes.fromhex('f7f1'), 0)   # div cx; n[8] is past the range
    p.succ[n[1]], p.int0 = [n[2], n[8]], n[8]
    assert n[8] not in validate(p, n[3], n[2]).body
    p, n, insns = graph()
    p.succ[n[1]] = [n[8]]
    assert n[8] in validate(p, n[3], n[2], 26).body
    count += 4
    # user 2026-10-27: a root near call of the cell walk (its indirect rest
    # unresolved) is admitted and recorded; the walk is no callee
    p, n, insns = graph()
    p.succ[n[3]] = ['unknown', 'smc']
    row = validate(p, n[3], n[2])
    assert row.body == {n[3], n[1]} and row.walks == (n[3],), row
    count += 1
    for defect in ('sync-access', 'callee-sync', 'unknown', 'recursion', 'early-return-outside',
                   'wrong-resume', 'io', 'interrupt', 'flags-control',
                   'nested-hook', 'manager', 'empty-successors', 'outside-range',
                   'empty-body', 'rep-diagnostic', 'diagnostic', 'ss-write',
                   'fault-edge-not-divide', 'fault-edge-not-int0', 'end-before-resume',
                   'walk-in-callee', 'walk-other-target', 'walk-far'):
        p, n, insns = graph()
        first, resume, end = n[3], n[2], None
        # I2: a row meeting the handler footprint (a non-loop sync point) rejects
        if defect == 'sync-access': p.sync = {n[1]: 'access'}
        elif defect == 'callee-sync': p.sync = {n[4]: 'access'}
        elif defect == 'unknown': p.succ[n[4]] = ['unknown']
        elif defect == 'recursion': p.succ[n[4]] = [n[3]]
        elif defect == 'early-return-outside': resume = n[7]   # n[2] lies past it
        elif defect == 'wrong-resume': resume = n[1]
        elif defect == 'io': insns[n[4]] = decode(b'\xee', 0)
        elif defect == 'interrupt': insns[n[4]] = decode(b'\xcd\x21', 0)
        elif defect == 'flags-control': insns[n[4]] = decode(b'\xfb', 0)
        elif defect == 'nested-hook': p.hle[n[4]] = (n[5], 'nested')
        elif defect == 'manager': p.units['UW.EXE'].manager_calls[n[4][1]] = 'OTHER'
        elif defect == 'empty-successors': p.succ[n[4]] = []
        elif defect == 'outside-range': p.succ[n[1]] = [n[8]]
        elif defect == 'empty-body': first = resume
        elif defect == 'rep-diagnostic':   # a REP slice hook (replays) inside the body
            insns[n[4]] = decode(bytes.fromhex('f3aa'), 0)
            p.diagnostic_reps = {n[4]: 1}
        elif defect == 'fault-edge-not-divide': p.succ[n[1]], p.int0 = [n[2], n[8]], n[8]
        elif defect == 'fault-edge-not-int0':
            insns[n[1]] = decode(bytes.fromhex('f7f1'), 0)
            p.succ[n[1]] = [n[2], n[8]]
        elif defect == 'end-before-resume': end = 19
        elif defect == 'diagnostic': p.diagnostic_hooks[n[4]] = 1
        elif defect == 'ss-write': insns[n[4]] = decode(bytes.fromhex('8ed0'), 0)
        elif defect == 'walk-in-callee':     # a callee's cell walk call
            insns[n[4]] = decode(bytes.fromhex('ffd2'), 0)
            p.succ[n[4]], p.call_site[n[4]] = ['unknown', 'smc'], n[5]
        elif defect == 'walk-other-target': p.succ[n[3]] = ['smc', n[4]]
        elif defect == 'walk-far':
            insns[n[3]] = decode(bytes.fromhex('ff1f'), 0)
            p.succ[n[3]] = ['unknown', 'smc']
        try:
            validate(p, first, resume, end)
        except LowerError:
            count += 1
        else:
            raise AssertionError(f'{defect} admitted')
    return count


def ports(validate):
    """UW (S13): the port rule."""
    count = 0
    p, n, insns = graph()
    insns[n[4]] = decode(b'\xee', 0)          # out dx,al in the root (n[3] -> n[4] -> n[5])
    p.call_site = {}
    p.succ[n[3]] = [n[4]]
    insns[n[3]] = decode(b'\x90', 0)
    row = validate(p, n[3], n[5], ports=True)
    assert n[4] in row.body and row.outs == (n[4],), row
    count += 1
    for defect, code in (('out dx,ax', b'\xef'), ('out imm8,al', b'\xe6\xc5'), ('in', b'\xec'),
                         ('undeclared', b'\xee')):
        p, n, insns = graph()
        insns[n[4]] = decode(code, 0)
        p.call_site = {}
        p.succ[n[3]] = [n[4]]
        insns[n[3]] = decode(b'\x90', 0)
        try:
            validate(p, n[3], n[5], ports=defect != 'undeclared')
        except LowerError:
            count += 1
        else:
            raise AssertionError(f'{defect} admitted')
    p, n, insns = graph()                       # an OUT in the callee n[4] of the call n[3]
    insns[n[4]] = decode(b'\xee', 0)
    try:
        validate(p, n[3], n[2], ports=True)
    except LowerError:
        count += 1
    else:
        raise AssertionError('a callee OUT admitted')
    return count


def start(validate):
    """UW (S13): the range start below the entry."""
    count = 0
    p, n, insns = graph()
    p.succ[n[1]] = [n[2], n[0]]                 # n[1] (10) to n[0] (0), back to n[1]
    p.loops = {n[1]}
    row = validate(p, n[1], n[2], start=0)
    assert row.body == {n[0], n[1]} and row.loops == (n[1],), row
    count += 1
    for defect, kw in (('no start', {}), ('a start above the flow', dict(start=5)),
                       ('a start after the entry', dict(start=11))):
        p, n, insns = graph()
        p.succ[n[1]] = [n[2], n[0]]
        try:
            validate(p, n[1], n[2], **kw)
        except LowerError:
            count += 1
        else:
            raise AssertionError(f'{defect} admitted')
    return count


def rows():
    """emit.Program on annotations/hle.csv variants (in memory): the declared ports must
be written, need a compute row, and the view copy needs them."""
    import csv
    import io
    from unittest.mock import patch
    from translator import emit, image
    real = image.rows
    base = real('hle.csv')
    count = 0

    def program(edit):
        rows = [dict(r) for r in base]
        edit(rows)
        with patch.object(image, 'rows', lambda name: rows if name == 'hle.csv' else real(name)):
            return emit.Program()

    def view(rows):
        return next(r for r in rows if r['service'] == 'view_copy')

    p = program(lambda rows: None)
    assert ('UW.EXE', 0x1824) in p.compute_bodies[('UW.EXE', 0x1877)].returns
    count += 1
    assert p.compute_ports[('UW.EXE', 0x1496)] == (0x3c5,)
    assert len(p.compute_bodies[('UW.EXE', 0x1496)].outs) == 4
    count += 1
    for defect, edit in (
            ('view copy without ports', lambda rows: view(rows).update(ports='')),
            ('ports on a row writing none', lambda rows: next(r for r in rows if r['service'] == 'tex_fill').update(ports='3c5')),
            ('ports on a hook row', lambda rows: view(rows).update(kind='hook', resume='')),
            ('ports not hex', lambda rows: view(rows).update(ports='3c5h')),
            ('the shading pass without its start',
             lambda rows: next(r for r in rows if r['service'] == 'shade_pass').update(start='')),
            ('a start on a hook row',
             lambda rows: next(r for r in rows if r['service'] == 'view_copy').update(
                 kind='hook', resume='', ports='', start='0x01400'))):
        try:
            program(edit)
        except LowerError:
            count += 1
        else:
            raise AssertionError(f'{defect} admitted')
    return count


def caught(what, run):
    try:
        run()
    except (AssertionError, LowerError):    # a control failed, or an admitted row rejected
        print(f'{what} caught', flush=True)
    else:
        raise AssertionError(f'{what} escaped')


def main():
    print('compute contract:', check(compute.validate), 'controls pass', flush=True)
    print('compute ports:', ports(compute.validate), 'controls pass', flush=True)
    print('compute start:', start(compute.validate), 'controls pass', flush=True)
    print('hle.csv ports and start:', rows(), 'controls pass', flush=True)
    if '--sabotage' in sys.argv:
        from unittest.mock import patch
        with patch.object(compute, 'forbidden', lambda p, n, ports=False: False):
            caught('compute contract: removed sync/effect admission guard', lambda: check(compute.validate))
        with patch.object(compute, 'port_write', lambda p, n: p.node_insn(n).op in ('out', 'in')):
            caught('compute ports: any port instruction admitted', lambda: ports(compute.validate))
        forbidden = compute.forbidden
        with patch.object(compute, 'forbidden', lambda p, n, ports=False: forbidden(p, n, True)):
            caught('compute ports: the rule outside a declaring row\'s root', lambda: ports(compute.validate))
        validate = compute.validate
        caught('compute start: ignored', lambda: start(
            lambda *a, start=None, **k: validate(*a, **k)))
        caught('compute start: its bound dropped', lambda: start(
            lambda *a, start=None, **k: validate(*a, start=0, **k)))
        print('SABOTAGE PASS: every plant caught')


if __name__ == '__main__':
    main()
