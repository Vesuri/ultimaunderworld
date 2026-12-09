# Copied from Wing Commander 2 tests/test_host_launch.py at bd4f356 (manifest/references.tsv).
"""DOS shell launch inputs, checked before executing the first guest instruction.

UW's reference launch is `UW` with no argument (tools/pc_run.py); machine.c
builds that PSP (FCBs, command tail), compared at the MZ entry (UW.EXE+0EC50) with
the reference's m00-entry snapshot, taken there."""
import argparse
import host_run as H
import uw_model


def check(sabotage=False):
    h = H.Host(H.image.M.REF)
    script = {'keys': [], 'snapshots': [H.trigger('UW.EXE+0EC50')], 'irqs': [], 'releases': []}
    h.run(script, 30)
    assert h.stopped_at == H.emit.label('UW.EXE', 0x0EC50), h.stopped_at
    psp = (h.u32(h.syms['load_segment']) - 0x10) * 16
    actual = h.gmem(psp, 256)
    runs = uw_model.runs('reference:m00-entry')
    assert runs, 'no reference m00-entry: make dos-reference'
    expected = (runs[0] / 'snap-m00-entry-0/ram.bin').read_bytes()[psp:psp + 256]
    if sabotage:
        actual = actual[:0x80] + bytes([14]) + actual[0x81:]
    assert actual[0x5c:0x7c] == expected[0x5c:0x7c], 'FCBs'
    assert actual[0x80:] == expected[0x80:], 'command tail'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sabotage', action='store_true')
    args = ap.parse_args()
    if args.sabotage:
        check()
        try:
            check(True)
        except AssertionError as exc:
            assert exc.args == ('command tail',), exc
        else:
            raise AssertionError('wrong command-tail length escaped')
        print('sabotage: wrong command-tail length caught')
    else:
        check()
        print('host launch: the no-argument PSP inputs match DOSBox-X')
