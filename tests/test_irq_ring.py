#!/usr/bin/env python3
"""The interrupt ring's counted ticks (machine.c rt_irq_post and irq_take; X-Wing 2029582).

The two functions are compiled out of src/runtime/machine.c with a harness that posts and
takes as the platform and rt_irq_c do: every vector is delivered once and in order, a run
of ticks takes at most two entries however long a service holds them, the head entry is
never counted onto (the consumer's alone), a count stops short of wrapping, and a post to
a full ring (of keys, which are never counted) is the stop. --sabotage plants each fault
and must see the harness fail.
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACHINE = ROOT / 'src/runtime/machine.c'

HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define RT_IRQ_RING 32
%(code)s
static uint8_t queued(void) { return (uint8_t)(rt_irq_tail - irq_head); }
static void expect(uint8_t vector) {
    assert(irq_head != rt_irq_tail);
    uint8_t got = irq_take();
    if (got != vector) { printf("took %%02x, wanted %%02x\n", got, vector); assert(0); }
}
int main(void) {
    /* A tick at the head, then one behind it: appended, the head never counted onto. */
    rt_irq_post(8);
    assert(queued() == 1);
    rt_irq_post(8);
    assert(queued() == 2 && rt_irq_counted == 0);
    /* A long service: 70,000 more ticks (past a 16-bit count) in a few entries, in order. */
    for (unsigned k = 0; k < 70000; ++k) rt_irq_post(8);
    assert(!irq_stop_what && queued() <= 3 && rt_irq_counted >= 65535);
    rt_irq_post(9);
    rt_irq_post(8);
    rt_irq_post(0x89);
    for (unsigned k = 0; k < 70002; ++k) expect(8);
    expect(9);
    expect(8);
    expect(0x89);
    assert(irq_head == rt_irq_tail && !irq_stop_what);
    /* Ticks behind a key count onto the newest tick only, not across the key. */
    rt_irq_post(8); rt_irq_post(9); rt_irq_post(8); rt_irq_post(8); rt_irq_post(8);
    expect(8); expect(9); expect(8); expect(8); expect(8);
    assert(irq_head == rt_irq_tail);
    /* Taking the head's counted ticks while more are posted behind it. */
    rt_irq_post(8); rt_irq_post(8); rt_irq_post(8);
    expect(8);
    rt_irq_post(8);
    expect(8); expect(8); expect(8);
    assert(irq_head == rt_irq_tail);
    /* Keys are never counted: 32 fill the ring and the 33rd is the stop. */
    for (unsigned k = 0; k < RT_IRQ_RING; ++k) rt_irq_post(k & 1 ? 0x89 : 9);
    assert(!irq_stop_what && queued() == RT_IRQ_RING);
    rt_irq_post(9);
    assert(irq_stop_what && irq_stop_a == 9 && queued() == RT_IRQ_RING);
    for (unsigned k = 0; k < RT_IRQ_RING; ++k) expect(k & 1 ? 0x89 : 9);
    puts("interrupt ring: ticks counted in order, keys kept, a full ring stops");
    return 0;
}
'''

PLANTS = [
    ('(uint8_t)(rt_irq_tail - irq_head) >= 2', '(uint8_t)(rt_irq_tail - irq_head) >= 1'),   # the head counted onto
    ('        --rt_irq_more[slot];\n', '        rt_irq_more[slot] = 0;\n'),                  # a count's ticks lost
    (' &&\n            rt_irq_more[last] != 0xffff', ''),                                      # a count wraps
    ('vector == 8 && (uint8_t)(rt_irq_tail', '(uint8_t)(rt_irq_tail'),                         # keys counted
    ('            irq_stop_what = "hardware', '            (void)"hardware'),                    # a full ring silent
    ('        rt_irq_more[rt_irq_tail % RT_IRQ_RING] = 0;\n        rt_irq_ring',
     '        rt_irq_ring'),                                                                  # a stale count kept
]


def extract(source: str) -> str:
    """The ring's state, irq_take and rt_irq_post, as machine.c has them."""
    start = source.index('volatile uint8_t rt_irq_ring[RT_IRQ_RING];')
    post = source.index('void rt_irq_post(uint8_t vector)', start)
    end = source.index('\n}\n', post) + 3
    code = source[start:end]
    return re.sub(r'\bvolatile\s+', '', code)


def run(source: str, expected_ok: bool, stale: bool = False) -> None:
    code = extract(source)
    main = HARNESS % {'code': code}
    if stale:   # the slots hold old counts, as after a host post or a restored state
        main = main.replace('int main(void) {\n',
                            'int main(void) {\n    for (unsigned k = 0; k < RT_IRQ_RING; ++k) rt_irq_more[k] = 7;\n')
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / 'ring.c'
        c.write_text(main)
        subprocess.run(['cc', '-std=c99', '-O1', '-Wall', '-Wno-unused-function', str(c), '-o',
                        str(Path(d) / 'ring')], check=True)
        result = subprocess.run([str(Path(d) / 'ring')], capture_output=True, text=True)
    ok = result.returncode == 0
    assert ok == expected_ok, result.stdout + result.stderr
    print(result.stdout.strip() if expected_ok else 'planted ring fault caught')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sabotage', action='store_true')
    args = parser.parse_args()
    source = MACHINE.read_text()
    run(source, True)
    run(source, True, stale=True)
    if args.sabotage:
        for old, new in PLANTS:
            assert source.count(old) == 1, old
            planted = source.replace(old, new)
            stale = 'rt_irq_more[rt_irq_tail' in old
            run(planted, False, stale=stale)
