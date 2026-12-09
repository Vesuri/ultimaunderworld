# Copied from Wing Commander 2 tests/test_undefined_flags.py at bd4f356 (manifest/references.tsv).
"""host_run.compare_services with annotations/undefined-flags.csv masks: at a
masked INT site its bits may differ at the INT and at its return, any other
bit there fails, and the same bit at another site fails."""
import host_run as H

# UW's _dos_findnext row (annotations/undefined-flags.csv): the FLAGS image in CX
# after INT 21h AH=4Fh, OF SF ZF AF PF dead (MEASURED: host-m07-save, cx 7212/7202).
SITE = ("UW.EXE", 0x1054D)
MASKS = {SITE: {"cx": 0x08d4}}


def row(cx, site, kind="svc"):
    r = {n: 0 for n in H.REGS + ("es", "ss", "ds")}
    r.update(vector=0x21, ax=0x4f00, cx=cx, flags=0x7213, cf=1, zf=0, df=0, site=site)
    r["if"] = 1
    return kind, r


def pair(cx_host, cx_ref, site):
    return [row(cx_host, site), row(cx_host, site, "svc_ret")], \
           [row(cx_ref, site), row(cx_ref, site, "svc_ret")]


def check():
    applied = []
    assert not H.compare_services(*pair(0x7203, 0x7213, SITE), MASKS, applied), 'masked AF failed'
    assert len(applied) == 2, applied                       # the INT and its return
    assert H.compare_services(*pair(0x7202, 0x7213, SITE), MASKS), 'an unmasked bit passed'
    assert H.compare_services(*pair(0x7203, 0x7213, ("UW.EXE", 0x10544)), MASKS), 'another site passed'
    rows = H.undefined_flags()
    assert rows.get(SITE) == {"cx": 0x08d4}, rows          # the annotation as read
    return 4


if __name__ == '__main__':
    print(f'undefined-flag masks: {check()} cases pass')
