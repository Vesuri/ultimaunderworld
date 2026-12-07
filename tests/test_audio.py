#!/usr/bin/env python3
# Copied from Wing Commander 2 tests/test_audio.py at bd4f356 (manifest/references.tsv).
"""Production Paula backend (UW's Audio.cpp): zero-volume attack, the restart's
DMA-off window (two outgoing periods), Chip lifetime, the field's OPL snapshot
(taken with interrupts disabled; a tick when they return must not reach it), and
key-on restarts on their CIA tick (SWOTL b70b2b8's cases, AmigaXDev 5fb1bb8): the
edge's IRQ0 delivery + the delay; late, for the speech voice, for another source on
the voice or without ticks at the vertical blank. Mock MMIO and command producers;
the FM and Sound Blaster cores have their own gates.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src/platform/amiga'
HEADERS = {
    'proto/exec.h': '#include <stdint.h>\nvoid *AllocMem(uint32_t, uint32_t);\nvoid FreeMem(void *, uint32_t);\nvoid Disable(); void Enable();\n',
    'exec/memory.h': '#define MEMF_ANY 0\n#define MEMF_CHIP 2\n#define MEMF_CLEAR 65536\n',
    'proto/dos.h': '',
    'dos/dos.h': '',
    'hardware/dmabits.h': '#define DMAF_AUD0 1\n#define DMAF_AUD1 2\n#define DMAF_AUD2 4\n#define DMAF_AUD3 8\n#define DMAF_SETCLR 32768\n',
    'runtime.h': '''#include <stdint.h>
extern "C" {
extern uint8_t rt_opl[256], rt_opl_keyon[9], rt_sb_speaker;
extern uint32_t rt_opl_keyon_at[9];
extern volatile uint32_t rt_irq0_runs;
extern uint8_t *rt_guest;
#define RT_GUEST_BYTES 0x110000u
static inline void rt_frame(uint32_t, uint32_t) {}
void rt_stop(const char *, uint32_t, uint32_t) __attribute__((noreturn));
}
''',
    'amiga_platform.h': '',
    'Util.h': '#include <stdint.h>\n',
    'AmigaHardware.h': '''#include <stdint.h>
extern unsigned char registers[128];
extern volatile uint16_t dma;
struct Beam { unsigned n = 0; operator uint16_t() { return (++n & 255) << 8; } };
extern Beam beam;
#define aud0ptrPointer registers
#define dmaconPointer (&dma)
#define vhposrPointer (&beam)
class AmigaHardware { public: static void setDMAChannels(uint16_t, bool) {} };
''',
}
HARNESS = r'''
#include <cassert>
#include <cstdlib>
#include <map>
#include "Audio.cpp"
alignas(8) unsigned char registers[128];
volatile uint16_t dma;
Beam beam;
static std::map<void *, uint32_t> allocations;
void *AllocMem(uint32_t n, uint32_t) { void *p = calloc(1, n); allocations[p] = n; return p; }
void FreeMem(void *p, uint32_t n) { assert(allocations.at(p) == n); allocations.erase(p); free(p); }
// rt_opl[B0] at the field's first Disable (its copy; UW's service disables
// again around sb_field)
static uint8_t snapshot;
static bool copying;
void Disable() { if (copying) snapshot = rt_opl[0xb0]; copying = false; }
void Enable() { rt_opl[0xb0] ^= 0x20; }     // a tick as soon as they return
static int8_t attackPCM[16], fmPCM[16], notePCM[16], speechPCM[16];
static unsigned field;
static bool retrigger, speech, moved;
extern "C" {
uint8_t rt_opl[256], rt_opl_keyon[9], rt_sb_speaker;
uint32_t rt_opl_keyon_at[9];
volatile uint32_t rt_irq0_runs;
uint8_t *rt_guest;
void rt_stop(const char *, uint32_t, uint32_t) { abort(); }
uint8_t fm_ntsc;
void fm_init(int8_t *, uint32_t) {}
void sb_block(const int8_t *, uint32_t, uint32_t, const int8_t *) {}
void sb_pause(uint32_t) {}
void sb_clear(void) {}
// The speech voice: a block starting (restart, no OPL channel) when `speech`.
uint16_t sb_field(uint8_t, fm_voice *v, uint8_t *ended) {
    *ended = 0;
    if (!speech) return 0;
    v[SB_VOICE] = {speechPCM, 16, 400, 64, 1, -1};
    return 1;
}
// Voice 0: an attack (restart, zero volume) in the first field, then its loop;
// voices 1-3 a steady loop; voice 1 on OPL channel 6, a new note at each of its
// key-on edges.
void fm_field(const uint8_t *opl, const uint8_t *keyon, uint16_t, fm_voice *v) {
    assert(opl != rt_opl && keyon != rt_opl_keyon && opl[0xb0] == snapshot);
    v[0] = retrigger ? fm_voice{attackPCM, 16, 800, 4, 1, 0}
                     : fm_voice{attackPCM + (field ? 4 : 0), (uint16_t)(field ? 12 : 16), 800,
                                (uint8_t)(field > 1 ? 4 : 0), (uint8_t)!field, 0};
    for (int k = 1; k < 4; ++k) v[k] = {fmPCM, 16, 200, 16, 0, (int8_t)(3 + k)};
    static uint8_t last;
    if (keyon[6] != last) v[1] = {notePCM, 16, 300, 20, 1, 6};
    else if (keyon[6]) v[1] = {notePCM, 16, 300, 20, 0, 6};
    last = keyon[6];
    if (moved) v[1] = {fmPCM, 16, 200, 16, 0, 4};
    ++field;
}
}
static void service() { copying = true; Audio::service(); }
static void fields(int n) { for (int k = 0; k < n; ++k) { service(); Audio::verticalBlank(); } }
int main() {
    assert(Audio::begin());
    assert(allocations.size() == 2);
    Audio::takeOver();
    fields(1);
    // Attack starts at zero volume, but its PCM must start immediately.
    assert(amiga_audio_restarts == 1);
    assert(PAULA[0].lc == attackPCM && PAULA[0].len == 8 && PAULA[0].vol == 0);
    for (int k = 1; k < 4; ++k) assert(PAULA[k].lc == fmPCM && PAULA[k].vol == 16);
    fields(1);
    assert(amiga_audio_restarts == 1);
    assert(PAULA[0].lc == attackPCM + 4 && PAULA[0].len == 6 && PAULA[0].vol == 0);
    fields(1);
    assert(PAULA[0].lc == attackPCM + 4 && PAULA[0].vol == 4);
    // A restart keeps DMA off for two outgoing periods (Paula idles only at
    // the end of its second-byte state): 1600 colour clocks, 10 lines with
    // the margin; each mock VHPOSR read is a new line.
    retrigger = true;
    service();
    unsigned reads = beam.n;
    Audio::verticalBlank();
    assert(amiga_audio_restarts == 2 && PAULA[0].lc == attackPCM && PAULA[0].len == 8);
    assert(beam.n - reads >= 10);
    retrigger = false;
    fields(1);
    unsigned before = amiga_audio_restarts;
    // A key-on edge in IRQ0 delivery 100, the field task at 103: armed for
    // delivery 100 + the delay, started by that CIA tick, not by the vertical blank.
    rt_opl_keyon[6]++; rt_opl_keyon_at[6] = 100; rt_irq0_runs = 103;
    fields(1);
    assert(amiga_audio_armed == 2 && amiga_audio_restarts == before && PAULA[1].lc == fmPCM);
    rt_irq0_runs = 100 + KEYON_DELAY - 1;
    Audio::tick();
    assert(amiga_audio_armed == 2 && amiga_audio_restarts == before);
    rt_irq0_runs = 100 + KEYON_DELAY;
    Audio::tick();
    assert(!amiga_audio_armed && amiga_audio_restarts == before + 1 && amiga_audio_tick_restarts == 1);
    assert(PAULA[1].lc == notePCM && PAULA[1].per == 300 && PAULA[1].vol == 20 && amiga_audio_keyon_slack == KEYON_DELAY - 3);
    fields(1);
    assert(amiga_audio_restarts == before + 1);
    // The field task past the edge's tick: at the vertical blank, counted late.
    rt_opl_keyon[6]++; rt_opl_keyon_at[6] = 200; rt_irq0_runs = 200 + KEYON_DELAY;
    service();
    assert(!amiga_audio_armed && amiga_audio_late_restarts == 1);
    Audio::verticalBlank();
    assert(amiga_audio_restarts == before + 2);
    // No CIA tick reaches it (no timer): the third vertical blank starts it.
    rt_opl_keyon[6]++; rt_opl_keyon_at[6] = 300; rt_irq0_runs = 300;
    for (int k = 0; k < ARMED_FIELDS - 1; ++k) {
        fields(1);
        assert(amiga_audio_armed == 2 && amiga_audio_restarts == before + 2);
    }
    fields(1);
    assert(!amiga_audio_armed && amiga_audio_restarts == before + 3);
    // The speech voice's restart (no OPL channel) starts at the vertical blank,
    // even with a key-on edge this field.
    rt_opl_keyon[6]++; rt_opl_keyon_at[6] = 400; rt_irq0_runs = 401;
    speech = true;
    fields(1);
    assert(amiga_audio_armed == 2 && PAULA[SB_VOICE].lc == speechPCM && amiga_audio_restarts == before + 4);
    assert(amiga_audio_late_restarts == 1);
    speech = false;
    rt_irq0_runs = 400 + KEYON_DELAY;
    Audio::tick();
    assert(!amiga_audio_armed && amiga_audio_restarts == before + 5 && PAULA[1].lc == notePCM);
    // A note armed on voice 1, then another source on the voice (here
    // another channel's steady loop): disarmed, its tick
    // restarts nothing.
    rt_opl_keyon[6]++; rt_opl_keyon_at[6] = 500; rt_irq0_runs = 501;
    fields(1);
    assert(amiga_audio_armed == 2);
    moved = true;     // fm_field: voice 1 on channel 4's steady loop
    fields(1);
    assert(!amiga_audio_armed && PAULA[1].lc == fmPCM);
    rt_irq0_runs = 500 + KEYON_DELAY;
    Audio::tick();
    assert(amiga_audio_restarts == before + 5);
    Audio::handBack();
    Audio::end();
    assert(allocations.empty());
}
'''


def run(plant=None):
    with tempfile.TemporaryDirectory(prefix='uw-audio-') as tmp:
        root = Path(tmp)
        for name, text in HEADERS.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        for name in ('Audio.h', 'fm_paula.h', 'sb_play.h'):
            (root / name).write_text((SRC / name).read_text())
        source = (SRC / 'Audio.cpp').read_text()
        if plant:
            needle, fault = PLANTS[plant]
            assert source.count(needle) == 1, plant
            source = source.replace(needle, fault)
        (root / 'Audio.cpp').write_text(source)
        (root / 'test.cpp').write_text(HARNESS)
        exe = root / 'test'
        subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                        '-I', str(root), str(root / 'test.cpp'), '-o', str(exe)], check=True)
        result = subprocess.run([str(exe)], capture_output=True)
        assert bool(result.returncode) == bool(plant), f'{plant}: {result.stderr.decode()}'
        print(f'Audio: {plant} sabotage caught' if plant else
              'Audio: silent attack restart, restart window, key-on restart on its tick, late, '
              'speech and another source at the field, no tick, Chip release, OPL snapshot: ok')


PLANTS = {'silent-attack': ('if (!v.loop) {\n            PAULA[c].vol = 0;', 'if (!v.loop || !v.volume) {\n            PAULA[c].vol = 0;'),
          'restart-period': ('(2u * outgoing + 226) / 227 + 2', 'outgoing / 227 + 4'),
          'restart-wait': ('    waitLines(lines < RESTART_LINES_MAX', '    if (0) waitLines(lines < RESTART_LINES_MAX'),
          'live-opl': ('fm_field(opl, keyon, sb, v)', 'fm_field(rt_opl, rt_opl_keyon, sb, v)'),
          'field-restart': ('} else if (left > 0) {', '} else if (false) {'),
          'tick-early': ('(int32_t)(now - armedAt[c]) >= 0', '(int32_t)(now - armedAt[c]) >= -1'),
          'armed-forever': ('if (++armedFields[c] < ARMED_FIELDS) continue;', 'if (true) continue;'),
          'speech-armed': ('if (ch < 0 || ch >= 9 || keyon[ch] == lastKeyon[ch]) {', 'if (ch >= 9 || keyon[ch < 0 ? 6 : ch] == lastKeyon[ch < 0 ? 6 : ch]) {'),
          'source-kept': ('if (!v[c].loop || ch != armedChannel[c]) {', 'if (!v[c].loop) {')}

if __name__ == '__main__':
    if '--sabotage' in sys.argv:
        for name in PLANTS:
            run(name)
    else:
        run()
