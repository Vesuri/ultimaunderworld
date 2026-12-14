#!/usr/bin/env python3
# Copied from Wing Commander 2 tests/test_display_palette.py at bd4f356 (manifest/references.tsv).
"""Production display methods vs independent DAC colours across queue histories.

Compile the actual methods with hardware stubs; the existing display audit and
DOSBox replays separately cover real copper encoding and shown pixels.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'src/platform/amiga/Uw.cpp'


def body(source, start):
    at = source.index(start)
    opening = source.index('{', at)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[at:end]


PRELUDE = r'''
#include "DisplayQueue.h"
#include <cassert>
#include <cstdint>
#include <cstring>
#include <random>
#include "palette_copper.c"
struct Bitmap {};
struct BitMap {};
struct Palette24Bit {
    uint32_t* source;
    Palette24Bit(uint32_t* rgb, uint32_t*, unsigned) : source(rgb) {}
};
// CopperList::setPalette24Bit's moves with forceWrite (BPLCON3, the high
// nibbles in banks of 32 with a BPLCON3 move before each later bank, then the
// same with LOCT for the low nibbles), written into the list's own words.
static const uint32_t BPLCON3 = 0x106, COLOR00 = 0x180, BASE = 0x0c30;
struct CopperList {
    uint32_t* data;
    uint32_t setPalette24Bit(uint32_t at, const Palette24Bit& p, int, int, int, bool) {
        for (uint32_t loct = 0; loct <= 0x200; loct += 0x200) {
            data[at++] = BPLCON3 << 16 | BASE | loct;
            uint32_t reg = COLOR00;
            for (unsigned k = 0; k < 256; ++k, reg += 2) {
                if (k && k % 32 == 0) {
                    data[at++] = BPLCON3 << 16 | BASE | (k & 0xe0) << 8 | loct;
                    reg = COLOR00;
                }
                uint32_t c = p.source[k];
                uint32_t v = loct ? ((c & 0x0f0000) >> 8 | (c & 0x0f00) >> 4 | (c & 0x0f))
                                  : ((c & 0xf00000) >> 12 | (c & 0xf000) >> 8 | (c & 0xf0) >> 4);
                data[at++] = reg << 16 | v;
            }
        }
        return at;
    }
};
static void Disable() {}
static void Enable() {}
static void amiga_display_queued(uint32_t) {}
static void c2p(const void*, int, int, int, int, BitMap*) { assert(false); }
static const unsigned SCREEN_HEIGHT = 200, SCREEN_WIDTH = 320;
// The pointer's stolen colour (entry F9h shows it), varied by the harness.
static int16_t stolen_now = -1;
struct Pointer {
    static void present(uint16_t) {}
    static int16_t stolen(uint16_t) { return stolen_now; }
};
'''
DECL = r'''
struct Uw {
    DisplayState* display;
    uint32_t buildPalette(uint16_t);
    uint16_t beginDisplayUpdate();
    void setPalette(const uint8_t*, const uint8_t*);
    void setPaletteNext(const uint8_t*);
    void finishDisplayUpdate(uint16_t);
};
'''
HARNESS = r'''
static const unsigned AT = 5;       // the palette's first move in each list
static uint32_t words[2][AT + PALETTE_COPPER_MOVES + AT];
// The colour list b's copper moves show for entry c, and its register words
// as built.
static uint32_t shown_rgb(unsigned b, unsigned c) {
    unsigned at = c + (c >> 5);
    uint32_t hi = words[b][AT + PALETTE_COPPER_HI + at], lo = words[b][AT + PALETTE_COPPER_LO + at];
    assert(hi >> 16 == COLOR00 + 2 * (c & 31) && lo >> 16 == COLOR00 + 2 * (c & 31));
    return (hi >> 8 & 15) << 20 | (lo >> 8 & 15) << 16 | (hi >> 4 & 15) << 12 |
           (lo >> 4 & 15) << 8 | (hi & 15) << 4 | (lo & 15);
}
int main() {
    DisplayState d{};
    CopperList lists[2];
    for (unsigned b = 0; b < 2; ++b) {
        for (auto& w : words[b]) w = 0xdeadbeef;
        d.copper[b] = words[b];
        lists[b].data = words[b];
        d.list[b] = &lists[b];
    }
    d.paletteIndex = AT;
    Uw app{&d};
    app.buildPalette(0); app.buildPalette(1); // production constructor order
    uint8_t want[768] = {};
    static uint8_t image[2][64000 + 32];   // the frame each palette call gives
    std::mt19937 rng(17);
    unsigned flips = 0, replaced = 0, changed = 0, held = 0, same = 0, stolen = 0;
    auto check = [&](unsigned b) {
        assert(d.colours[b][0] == 256u << 16);
        assert(d.colours[b][769] == 0);
        for (unsigned k = 0; k < AT; ++k) {
            assert(words[b][k] == 0xdeadbeef);
            assert(words[b][AT + PALETTE_COPPER_MOVES + k] == 0xdeadbeef);
        }
        for (unsigned c = 0; c < 256; ++c) {
            unsigned from = c == 0xf9 && d.paletteStolen[b] >= 0 ? d.paletteStolen[b] : c;
            uint32_t rgb = 0;
            for (unsigned k = 0; k < 3; ++k) {
                unsigned v = want[from*3+k] & 63;
                // Independent six-bit-to-eight-bit replication, not the
                // production wide multiply/shift conversion.
                rgb = rgb * 256 + ((v << 2) | (v >> 4));
            }
            assert(shown_rgb(b, c) == rgb);
            for (unsigned k = 0; k < 3; ++k)
                assert((d.colours[b][1+c*3+k] >> 24) == ((rgb >> (16-k*8)) & 255));
        }
    };
    check(0); check(1);
    for (unsigned step = 0; step < 6000; ++step) {
        if (d.queue.pending >= 0 && (rng() & 1)) {
            check(d.queue.flip()); ++flips;
        }
        if (d.queue.pending >= 0) ++replaced;
        if (rng() % 5 == 0) {
            stolen_now = rng() % 3 ? (int16_t)(rng() % 256) : -1;   // the pointer's colour moves
            ++stolen;
        }
        unsigned shown = d.queue.shown;
        uint32_t old[sizeof words[0] / 4]; std::memcpy(old, words[shown], sizeof old);
        if (step % 7 < 2) {
            // Consecutive palette-only updates, every component and its
            // ignored upper bits, with/without a VBI between publications.
            for (auto& v : want) v = rng();
            const uint8_t* frame = image[step & 1];
            app.setPalette(want, frame); ++changed;
            assert(d.frame == frame);   // its conversions read the frame it was given
        } else if (step % 7 < 4) {
            // A change held for the present that follows: no handoff of its own.
            int16_t pending = d.queue.pending;
            for (unsigned n = rng() % 40; n--;) want[rng() % 768] = rng();
            if (rng() % 9 == 0) for (auto& v : want) v = rng();
            app.setPaletteNext(want); ++held;
            assert(d.queue.pending == pending && d.queue.shown == shown);
            app.finishDisplayUpdate(app.beginDisplayUpdate());
        } else {
            app.finishDisplayUpdate(app.beginDisplayUpdate()); ++same;
        }
        assert(d.queue.shown == shown);
        assert(!std::memcmp(old, words[shown], sizeof old));
        assert(d.queue.pending == (shown ^ 1));
        check(d.queue.pending);
    }
    check(d.queue.flip());
    // Both physical buffers must inherit the latest palette, even when only
    // subsequent image publications cause the second to become visible.
    for (unsigned n = 0; n < 4; ++n) {
        app.finishDisplayUpdate(app.beginDisplayUpdate());
        check(d.queue.flip());
    }
    assert(flips > 100 && replaced > 100 && changed > 100 && held > 100 && same > 100 && stolen > 100);
}
'''


def run(source, good):
    state = body(source, 'struct DisplayState {') + ';'
    names = ['uint32_t Uw::buildPalette(', 'uint16_t Uw::beginDisplayUpdate(',
             'void Uw::setPalette(', 'void Uw::setPaletteNext(', 'void Uw::finishDisplayUpdate(']
    code = PRELUDE + state + DECL + '\n'.join(body(source, n) for n in names) + HARNESS
    with tempfile.TemporaryDirectory(prefix='display-palette-', dir=ROOT / 'tmp') as name:
        p = Path(name)
        (p / 'test.cpp').write_text(code)
        subprocess.run(['c++', '-std=c++17', '-O2', '-I', str(ROOT / 'src/platform/amiga'),
                        str(p / 'test.cpp'), '-o', str(p / 'test')], check=True)
        r = subprocess.run([str(p / 'test')], capture_output=True)
        assert (r.returncode == 0) == good, r.stderr.decode()
        print('display palette: ok' if good else 'display palette: planted fault caught')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sabotage', action='store_true')
    args = ap.parse_args()
    source = SOURCE.read_text()
    run(source, True)
    if args.sabotage:
        old = 'uint32_t* table = display->colours[back];'
        assert old in source
        run(source.replace(old, 'static unsigned calls = 0; if (++calls > 2) return 0;\n    ' + old), False)

        # the palette's conversions reading the last present's frame, not the one given
        old = '    display->frame = frame;\n    for (unsigned k = 0; k < 768'
        assert old in source
        run(source.replace(old, '    for (unsigned k = 0; k < 768', 1), False)

        for old in ('display->paletteValid[0] = false;',
                    'display->paletteValid[1] = false;'):
            assert old in source
            run(source.replace(old, '', 1), False)

        # the held change (setPaletteNext): not copied; either list left valid
        held = source[source.index('void Uw::setPaletteNext('):]
        held = held[:held.index('\n}\n') + 3]
        for old in ('    for (unsigned k = 0; k < 768; ++k) display->dac[k] = dac[k];\n',
                    'display->paletteValid[0] = false;', 'display->paletteValid[1] = false;'):
            assert held.count(old) == 1
            run(source.replace(held, held.replace(old, '')), False)

        # entry F9h not the stolen colour's; the changed entries' update from the
        # DAC, not the colours shown
        for old, new in [('            shown[0xf9 * 3 + k] = display->dac[stolen * 3 + k];\n', ''),
                         ('display->built[back], shown);', 'display->built[back], display->dac);')]:
            assert source.count(old) == 1
            run(source.replace(old, new), False)
