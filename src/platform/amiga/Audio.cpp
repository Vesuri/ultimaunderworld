/* Copied from Wing Commander 2 src/platform/amiga/Audio.cpp at bd4f356 (manifest/references.tsv). */
#include <proto/exec.h>
#include <proto/dos.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <hardware/dmabits.h>
extern "C" {
#include "runtime.h"
#include "fm_paula.h"
#include "sb_play.h"
#include "amiga_platform.h"
}
#include "Audio.h"
#include "AmigaHardware.h"

// Voice v plays on Paula channel v (the donor's voice assignment, port-plan P6b.2;
// UW's sound is S11's); a Sound Blaster block (speech, S11e) voice SB_VOICE
// (sb_play.c: Wing Commander 2 3d6f0dc, from X-Wing baea334).
#define POOL_BYTES (FM_POOL_BYTES)
#define SILENCE_BYTES 4
#define AUDIO_DMA (DMAF_AUD0 | DMAF_AUD1 | DMAF_AUD2 | DMAF_AUD3)
#define PERIOD_FLOOR 124
// A restart's DMA-off window: Paula goes idle only at the end of a period in
// its second-byte state, up to two outgoing periods (AUDxPER does not cut a
// countdown short; Revs, Rescue on Fractalus, Vette), capped; a loop
// restarted late still plays valid samples (fm_paula.c keeps the last
// field's loops).
#define RESTART_LINES_MAX 16

// AUDxLC, LEN, PER, VOL, DAT, 16 bytes a channel
struct Channel {
    const int8_t* volatile lc;
    volatile uint16_t len, per, vol, dat;
    uint16_t pad[2];
};
#define PAULA ((volatile Channel*)aud0ptrPointer)

static int8_t* pool = 0;
static const int8_t* silence = 0;
static struct fm_voice pending[FM_VOICES];
// Speech: two Chip blocks, the next converted while the last may still be
// latched on Paula
static int8_t* sbChip = 0;
static uint8_t sbNext = 0;
#define SB_CHIP_BYTES (2 * SB_BLOCK_BYTES)
static volatile bool fresh = false;
static bool running = false;
static const int8_t* shownLoop[FM_VOICES];
static uint16_t shownBytes[FM_VOICES], shownPeriod[FM_VOICES];

extern "C" {
volatile uint32_t amiga_audio_restarts = 0;   // channel restarts (diagnostics)
volatile uint32_t amiga_audio_sb_linear = 0;   // the last speech block's guest address (diagnostics)
volatile uint32_t amiga_audio_sb_bytes = 0;    // and its length (diagnostics)
}

// Key-on restarts on their tick (SWOTL b70b2b8, AmigaXDev 5fb1bb8 and its
// share/dos-runtime/PORT.md): UW's 256 Hz timer is no fraction of the field,
// so a note started at the next vertical blank puts a beat of one tick count on
// two field counts (the 34-tick beat of m02, m05 and m16 on 6 or 7 fields, the
// reference OPL traces). A voice fm_field restarts for a key-on edge starts
// amiga_audio_keyon_delay CIA ticks after the edge's IRQ0 delivery
// (rt_opl_keyon_at), from that tick's interrupt (amiga_audio_tick); a restart
// without an edge this field (a new channel, the speech voice), or one the
// field task reached past its tick, starts at the vertical blank as before.
// The delay (MEASURED, cycle-exact 68030, the menu music, 200 key-on restarts a
// run; tests/amiga_music.py): 4 ticks 83 on their tick, 6 152, 8 169-189 in five
// runs, 10 186-196 in four; 10 is also the most under UW's shortest note gap on a channel, 11
// ticks (m20's OPL reference; 16 in the menu music), past which a second key-on
// would re-arm a note before it starts. A constant 39 ms latency.
#ifndef KEYON_DELAY      // tests/amiga_music.py builds other delays and the control's 0
#define KEYON_DELAY 10
#endif
#define ARMED_FIELDS 3      // no tick reached it (no CIA timer): the vertical blank starts it
extern "C" {
__attribute__((aligned(4))) volatile uint32_t amiga_audio_keyon_delay = KEYON_DELAY;
__attribute__((aligned(4))) volatile uint32_t amiga_audio_tick_restarts = 0;  // key-on restarts on their tick (diagnostics)
__attribute__((aligned(4))) volatile uint32_t amiga_audio_late_restarts = 0;  // key-on restarts at the field: past their tick (diagnostics)
__attribute__((aligned(4))) volatile uint32_t amiga_audio_keyon_slack = 0xffffffffu;  // fewest ticks left when armed (diagnostics)
volatile uint16_t amiga_audio_armed = 0;    // voices waiting for their tick
}
__attribute__((aligned(4))) static uint32_t armedAt[FM_VOICES];
static uint8_t armedFields[FM_VOICES];
static int16_t armedChannel[FM_VOICES];

bool Audio::begin()
{
    // largest first (amiga-arch.md "Reserve"): the speech blocks, then the pool
    sbChip = (int8_t*)AllocMem(SB_CHIP_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!sbChip) return false;
    pool = (int8_t*)AllocMem(POOL_BYTES + SILENCE_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!pool) return false;
    silence = pool + POOL_BYTES;
    fm_init(pool, POOL_BYTES);
    return true;
}

void Audio::end()
{
    sb_clear();
    if (sbChip) FreeMem(sbChip, SB_CHIP_BYTES);
    sbChip = 0;
    if (pool) FreeMem(pool, POOL_BYTES + SILENCE_BYTES);
    pool = 0;
}

void Audio::takeOver()
{
    if (!pool) return;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        PAULA[c].vol = 0;
        PAULA[c].lc = silence;
        PAULA[c].len = SILENCE_BYTES / 2;
        PAULA[c].per = PERIOD_FLOOR;
        shownLoop[c] = silence;
        shownBytes[c] = SILENCE_BYTES;
        shownPeriod[c] = PERIOD_FLOOR;
    }
    AmigaHardware::setDMAChannels(AUDIO_DMA, true);
    running = true;
}

void Audio::handBack()
{
    running = false;
    amiga_audio_armed = 0;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        PAULA[c].vol = 0;
    }
    AmigaHardware::setDMAChannels(AUDIO_DMA, false);
}

void Audio::service()
{
    if (!running) return;
    // The OPL state between two ticks' writes (docs/irq-plan.md I5): the
    // field task runs at interrupt level, the tick masked for the copy.
    typedef uint32_t __attribute__((may_alias)) Long;
    static uint8_t opl[256] __attribute__((aligned(4)));
    static uint8_t keyon[9], lastKeyon[9];
    static uint32_t keyonAt[9] __attribute__((aligned(4)));
    Disable();
    for (uint16_t k = 0; k < 256; k += 4) *(Long*)(opl + k) = *(const Long*)(rt_opl + k);
    for (uint16_t k = 0; k < 9; ++k) {
        keyon[k] = rt_opl_keyon[k];
        keyonAt[k] = rt_opl_keyon_at[k];
    }
    uint8_t speaker = rt_sb_speaker;
    Enable();
    // The speech block first: it takes its Paula voice (SB_VOICE) from the FM
    // re-hoster while it plays.
    struct fm_voice v[FM_VOICES], t[FM_VOICES];
    uint8_t ended = 0;
    Disable();
    uint16_t sb = sb_field(speaker, t, &ended);
    Enable();
    (void)ended;        // IRQ 7 comes from the DSP's own time (amiga_platform.c)
    fm_field(opl, keyon, sb, v);
    if (sb) v[SB_VOICE] = t[SB_VOICE];
    uint32_t delay = amiga_audio_keyon_delay;
    Disable();
    uint32_t now = rt_irq0_runs;
    uint16_t armed = amiga_audio_armed;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        uint16_t bit = 1u << c;
        int16_t ch = v[c].channel;
        if (!v[c].loop || ch != armedChannel[c]) {
            armed &= ~bit;      // silent, or another source on the voice: not the armed note
        }
        if (v[c].loop && v[c].restart) {
            int32_t left = (int32_t)(keyonAt[ch < 0 ? 0 : ch] + delay - now);
            if (ch < 0 || ch >= 9 || keyon[ch] == lastKeyon[ch]) {
                armed &= ~bit;  // a new channel or the speech voice: at the field
            } else if (left > 0) {
                armedAt[c] = keyonAt[ch] + delay;
                armedFields[c] = 0;
                armedChannel[c] = ch;
                armed |= bit;
                v[c].restart = 0;
                if ((uint32_t)left < amiga_audio_keyon_slack) amiga_audio_keyon_slack = left;
            } else {
                armed &= ~bit;
                ++amiga_audio_late_restarts;
            }
        }
        // a restart the vertical blank has not staged yet still happens
        if (fresh && pending[c].restart && !(armed & bit)) v[c].restart = 1;
        pending[c] = v[c];
    }
    amiga_audio_armed = armed;
    fresh = true;
    Enable();
    for (uint16_t k = 0; k < 9; ++k) lastKeyon[k] = keyon[k];
}

static void waitLines(uint16_t lines)
{
    uint16_t line = *vhposrPointer >> 8;
    while (lines) {
        uint16_t now = *vhposrPointer >> 8;
        if (now != line) {
            line = now;
            --lines;
        }
    }
}

// Restarts the voices in `restart` from their first sample: DMA off for up to
// two outgoing periods, then the pending loop, period and volume. Its own
// symbol: amiga/Makefile audits the VHPOSR wait between the DMACON writes.
__attribute__((noinline)) static void startVoices(uint16_t restart)
{
    uint16_t outgoing = 0;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (!(restart & (DMAF_AUD0 << c))) continue;
        if (shownPeriod[c] > outgoing) outgoing = shownPeriod[c];
        PAULA[c].vol = 0;
    }
    *dmaconPointer = restart;
    uint16_t lines = (2u * outgoing + 226) / 227 + 2;
    waitLines(lines < RESTART_LINES_MAX ? lines : RESTART_LINES_MAX);
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (!(restart & (DMAF_AUD0 << c))) continue;
        const struct fm_voice& v = pending[c];
        PAULA[c].lc = v.loop;
        PAULA[c].len = v.bytes / 2;
        PAULA[c].per = v.period;
        PAULA[c].vol = v.volume;
        shownLoop[c] = v.loop;
        shownBytes[c] = v.bytes;
        shownPeriod[c] = v.period;
        ++amiga_audio_restarts;
    }
    *dmaconPointer = DMAF_SETCLR | restart;
}

void Audio::verticalBlank()
{
    if (!running || !fresh) return;
    fresh = false;
    uint16_t restart = 0;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        const struct fm_voice& v = pending[c];
        uint16_t bit = 1u << c;
        bool due = v.restart;
        if (amiga_audio_armed & bit) {
            if (++armedFields[c] < ARMED_FIELDS) continue;     // its tick starts it
            Disable();
            due = (amiga_audio_armed & bit) != 0;
            amiga_audio_armed &= ~bit;
            Enable();
            if (!due) continue;     // a tick started it meanwhile
        }
        if (!v.loop) {
            PAULA[c].vol = 0;   // silence: the loop plays on, unheard
            continue;
        }
        // A silent attack still starts its PCM and latches its repeat segment.
        if (due) {
            restart |= DMAF_AUD0 << c;
            continue;
        }
        if (v.loop != shownLoop[c] || v.bytes != shownBytes[c]) {
            PAULA[c].lc = v.loop;   // latched at the running loop's end
            PAULA[c].len = v.bytes / 2;
        }
        PAULA[c].per = v.period;
        PAULA[c].vol = v.volume;
        shownLoop[c] = v.loop;
        shownBytes[c] = v.bytes;
        shownPeriod[c] = v.period;
    }
    if (restart) startVoices(restart);
}

// Each CIA tick's interrupt, before the guest's IRQ0 handler: the armed
// voices whose tick this is.
void Audio::tick()
{
    uint16_t armed = amiga_audio_armed, restart = 0;
    if (!running || !armed) return;
    uint32_t now = rt_irq0_runs;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if ((armed & (1u << c)) && (int32_t)(now - armedAt[c]) >= 0) {
            restart |= DMAF_AUD0 << c;
            ++amiga_audio_tick_restarts;
        }
    }
    if (!restart) return;
    amiga_audio_armed = armed & ~restart;
    startVoices(restart);
}

extern "C" void amiga_audio_tick(void)
{
    Audio::tick();
}

extern "C" void amiga_audio_service(void)
{
    Audio::service();
}

// DSP 14h (ports.c, plat_sb_block): the block's guest bytes (unsigned, guest
// RAM byte-reversed as runtime.h rd8 reads it) converted to signed in the next
// Chip block, padded with a zero to an even length, played from the next field.
extern "C" void amiga_audio_sb_block(uint32_t linear, uint32_t length, uint32_t rate)
{
    if (!sbChip || !pool) {
        rt_stop("Sound Blaster block with no Chip RAM for speech (linear, length)", linear, length);
    }
    if (length > SB_BLOCK_BYTES || linear + length > RT_GUEST_BYTES) {
        rt_stop("Sound Blaster block outside the speech buffer (linear, length)", linear, length);
    }
    // A block from the EMS page frame has its pages copied in first (X-Wing
    // d4c6f34: its game played speech from the frame; runtime.h rt_frame).
    rt_frame(linear, length);
    int8_t* chip = sbChip + sbNext * SB_BLOCK_BYTES;
    const uint8_t* src = rt_guest - linear;
    for (uint32_t k = 0; k < length; ++k) chip[k] = (int8_t)(*(src - k) ^ 0x80);
    if (length & 1) chip[length] = 0;
    sbNext ^= 1;
    amiga_audio_sb_linear = linear;
    amiga_audio_sb_bytes = length;
    Disable();
    sb_block(chip, length, rate, silence);
    Enable();
}

// DSP D0h halted the playing block (ports.c, plat_sb_halt): the voice holds,
// silent, until the next block restarts it (UW models no D4h continue).
extern "C" void amiga_audio_sb_halt(void)
{
    Disable();
    sb_pause(1);
    Enable();
}
