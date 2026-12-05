#!/usr/bin/env python3
"""UW's changed-row conversion (src/runtime/vga.c rt_vga_rows) against the whole
page's (rt_vga_frame).

vga.c built natively with its runtime surface stubbed, then random plane
writes through the model's write logic under random map masks, CRTC start
changes (multiples of 8 and not, pages at and past the planes' 64 KiB end),
mode sets, chained memory switched on and off, and pointer boxes. After each rt_vga_rows a screen updated only
inside its rectangles, from the image it returns (the planes, or its copy into
the frame) with the pointer's box scribbled over and put back as
rt_pointer_mask and rt_pointer_unmask do, must equal rt_vga_frame's conversion
of the same planes outside that box, and most presents must read the planes
themselves. The host
lockstep checks the same on the game's own presents (tests/host_run.py
check_present). --sabotage: each planted fault must fail.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

RUNTIME = r'''
#include <stdint.h>
struct rt_regs { uint16_t ax, cx, dx, bx, sp, bp, si, di; };
extern struct rt_regs rt_r;
extern uint8_t *rt_guest;
#define G_DF   (rt_guest[12])
#define G_ES   (*(uint16_t *)(rt_guest + 5))
#define G_SS   (*(uint16_t *)(rt_guest + 3))
#define G_DS   (*(uint16_t *)(rt_guest + 1))
static inline uint32_t lin(uint16_t seg, uint16_t off) { return ((uint32_t)seg << 4) + off; }
static inline uint8_t rd8(uint32_t a) { return *(rt_guest - a); }
static inline void wr8(uint32_t a, uint8_t v) { *(rt_guest - a) = v; }
void rt_stop(const char *what, uint32_t a, uint32_t b) __attribute__((noreturn));
void rt_video_start(void);
struct rt_vga_regs {
    uint8_t seq_index, map_mask, memory_mode, gc_index, set_reset, enable_set_reset,
            color_compare, data_rotate, read_map, mode, misc, color_dont_care, bit_mask;
    uint8_t crtc_index, max_scan, underline, mode_control, pad;
    uint16_t start;
    uint8_t latch[4];
};
extern uint8_t *rt_vga_planes;
extern volatile uint8_t rt_vga_dirty;
extern uint8_t rt_vga_blocks[];
struct plat_rect;
int32_t rt_vga_rows(uint8_t **image, uint8_t *frame, struct plat_rect *rects, const uint16_t box[4]);
extern struct rt_vga_regs rt_vga_regs;
void rt_vga_mode(void);
void rt_vga_frame(uint8_t *out);
int rt_vga_out(uint32_t port, uint32_t value, uint32_t width);
void rt_ega_write_c(uint32_t a, uint32_t n);
'''

PLATFORM = r'''
#include <stdint.h>
struct plat_rect { uint16_t x0, y0, x1, y1; };
void *plat_alloc(uint32_t n);
'''

HARNESS = r'''
#include "runtime.h"
#include "platform.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct rt_regs rt_r;
static uint8_t guest[0x110000 + 32];
uint8_t *rt_guest = guest + 0x110000 + 16;
void rt_stop(const char *what, uint32_t a, uint32_t b) { fprintf(stderr, "stop: %s %x %x\n", what, a, b); exit(2); }
void rt_video_start(void) {}
/* past the end zeroed, so a row read past the planes differs from its wrap */
void *plat_alloc(uint32_t n) { return calloc(n + 4096, 1); }
static uint8_t frame[64000 + 32], want[64000 + 32], shown[64000];
static struct plat_rect rects[200];
static uint32_t seed = 14;
static uint32_t rnd(uint32_t n) { seed = seed * 1103515245u + 12345u; return (seed >> 8) % n; }
static void out16(uint32_t port, uint8_t index, uint8_t v) { rt_vga_out(port, (uint32_t)v << 8 | index, 16); }
static void unchained(void)
{
    out16(0x3c4, 4, 0x06);          /* the game's mode: unchained, byte mode */
    out16(0x3d4, 0x14, 0x00);
    out16(0x3d4, 0x17, 0xe3);
}
static void put(uint16_t off, uint8_t v)
{
    uint32_t a = 0xa0000u + off;
    *(rt_guest - a) = v;
    rt_ega_write_c(a, 1);
}
int main(void)
{
    unsigned presents = 0, partial = 0, converted = 0, direct = 0;
    uint16_t box[4] = {0, 0, 0, 0};
    rt_vga_mode();
    unchained();
    for (unsigned step = 0; step < 3000; ++step) {
        unsigned what = rnd(100);
        if (what < 2) {                 /* a mode set: the planes cleared */
            rt_vga_mode();
            unchained();
        } else if (what < 3) {          /* chained memory and back, no mode set */
            out16(0x3c4, 4, (rt_vga_regs.memory_mode & 8) ? 0x06 : 0x0e);
        } else if (what < 6) {          /* a page flip, aligned or not */
            /* 49536: its last row ends at 64 KiB; 49544 and 56000: rows wrap there */
            static const uint16_t starts[] = {0, 16000, 32000, 49536, 49544, 56000};
            uint16_t start = rnd(4) ? starts[rnd(6)] : (uint16_t)rnd(0x10000);
            out16(0x3d4, 0x0c, start >> 8);
            out16(0x3d4, 0x0d, start & 0xff);
        } else if (what < 16) {
            out16(0x3c4, 2, (uint8_t)(1 + rnd(15)));
        }
        unsigned writes = rnd(4) ? rnd(40) : rnd(4000);
        uint16_t page = rt_vga_regs.start;
        for (unsigned k = 0; k < writes; ++k) {
            /* mostly the displayed page, some elsewhere and across its wrap */
            uint16_t off = rnd(8) ? (uint16_t)(page + rnd(16000)) : (uint16_t)rnd(0x10000);
            if (rnd(3) == 0) {          /* a run along a row, as the view's copy */
                uint16_t n = (uint16_t)rnd(80);
                for (uint16_t j = 0; j < n; ++j) put((uint16_t)(off + j), (uint8_t)rnd(256));
            } else {
                put(off, (uint8_t)rnd(256));
            }
        }
        uint8_t *image = 0;
        int32_t n = rt_vga_rows(&image, frame, rects, box);
        ++presents;
        if (image != frame) {
            if (image != rt_vga_planes + 4u * rt_vga_regs.start) {
                fprintf(stderr, "present %u: the image neither the frame nor the page in the planes\n", presents);
                return 1;
            }
            ++direct;
        }
        partial += !(n == 1 && rects[0].x0 == 0 && rects[0].y0 == 0 && rects[0].x1 == 320 && rects[0].y1 == 200);
        /* rt_pointer_mask: the image's pixels in the new box changed for the
         * conversion, put back after it (rt_pointer_unmask); its box presented
         * from the planes at the next call */
        uint16_t nb[4] = {0, 0, 0, 0};
        if (rnd(2)) {
            nb[0] = (uint16_t)rnd(304); nb[1] = (uint16_t)rnd(184);
            nb[2] = (uint16_t)(nb[0] + 1 + rnd(16)); nb[3] = (uint16_t)(nb[1] + 1 + rnd(16));
            for (uint16_t y = nb[1]; y < nb[3]; ++y)
                for (uint16_t x = nb[0]; x < nb[2]; ++x) image[y * 320 + x] ^= 0x5a;
        }
        for (int32_t k = 0; k < n; ++k) {
            if (rects[k].x0 >= rects[k].x1 || rects[k].x1 > 320 || rects[k].y0 >= rects[k].y1 ||
                rects[k].y1 > 200 || (rects[k].x0 & 31) || (rects[k].x1 & 31)) {
                fprintf(stderr, "present %u: rectangle %d not whole 32-pixel groups on the page\n", presents, (int)k);
                return 1;
            }
            for (uint16_t y = rects[k].y0; y < rects[k].y1; ++y) {
                memcpy(shown + y * 320 + rects[k].x0, image + y * 320 + rects[k].x0, rects[k].x1 - rects[k].x0);
                converted += rects[k].x1 - rects[k].x0;
            }
        }
        for (uint16_t y = nb[1]; y < nb[3]; ++y)
            for (uint16_t x = nb[0]; x < nb[2]; ++x) image[y * 320 + x] ^= 0x5a;
        rt_vga_frame(want);
        for (unsigned a = 0; a < 64000; ++a) {
            unsigned x = a % 320, y = a / 320;
            if (y >= nb[1] && y < nb[3] && x >= nb[0] && x < nb[2]) continue;
            if (shown[a] != want[a]) {
                fprintf(stderr, "present %u: pixel x=%u y=%u shown %02x planes %02x\n",
                        presents, x, y, shown[a], want[a]);
                return 1;
            }
        }
        memcpy(box, nb, sizeof box);
    }
    if (partial < presents / 2) {
        fprintf(stderr, "only %u of %u presents converted part of the page\n", partial, presents);
        return 1;
    }
    if (direct < presents / 2) {
        fprintf(stderr, "only %u of %u presents read the planes\n", direct, presents);
        return 1;
    }
    printf("%u presents, %u of them partial, %u from the planes, %u of %u pixels converted\n",
           presents, partial, direct, converted, presents * 64000u);
    return 0;
}
'''


def run(source, good):
    (ROOT / 'tmp').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='vga-rows-', dir=ROOT / 'tmp') as name:
        p = Path(name)
        (p / 'runtime.h').write_text(RUNTIME)
        (p / 'platform.h').write_text(PLATFORM)
        (p / 'vga.c').write_text(source)
        (p / 'test.c').write_text(HARNESS)
        subprocess.run(['cc', '-std=c11', '-O2', '-I', str(p), str(p / 'vga.c'), str(p / 'test.c'),
                        '-o', str(p / 'test')], check=True)
        r = subprocess.run([str(p / 'test')], capture_output=True)
        assert (r.returncode == 0) == good, (r.stdout + r.stderr).decode()
        print(f'vga rows: {r.stdout.decode().strip()}' if good else
              f'vga rows: planted fault caught: {r.stderr.decode().strip()}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sabotage', action='store_true')
    args = ap.parse_args()
    vga = (ROOT / 'src/runtime/vga.c').read_text()
    run(vga, True)
    if args.sabotage:
        for old, new in [
                # a write not marked; the mode set's clear not invalidating the rows
                ('    rt_vga_blocks[off >> 3] = 1;\n', ''),
                ('    rows_valid = 0;\n', ''),
                # a new start converted by the old start's marks
                (' || g->start != rows_start', ''),
                # the pointer's box not converted again
                ('&& box_lo < box_hi', '&& 0'),
                # a page whose last row wraps at 64 KiB read from the planes
                ('g->start <= VGA_WINDOW - 16000u', 'g->start <= VGA_WINDOW - 15992u'),
                # a copied page's rows converted by the marks
                ('if (!direct || (g->start & 7)', 'if ((g->start & 7)'),
                # the rectangle one group short of its last converted group
                ('x1 = (uint16_t)(hi * 32);', 'x1 = (uint16_t)(hi * 32 - 32 * (hi - lo > 1));')]:
            assert old in vga, old
            run(vga.replace(old, new, 1), False)
