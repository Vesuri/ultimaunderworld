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
static volatile bool muted = false;
static bool running = false;
static const int8_t* shownLoop[FM_VOICES];
static uint16_t shownBytes[FM_VOICES], shownPeriod[FM_VOICES];

extern "C" {
volatile uint32_t amiga_audio_restarts = 0;   // channel restarts (diagnostics)
volatile uint32_t amiga_audio_sb_linear = 0;   // the last speech block's guest address (diagnostics)
volatile uint32_t amiga_audio_sb_bytes = 0;    // and its length (diagnostics)
}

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
    static uint8_t keyon[9];
    Disable();
    for (uint16_t k = 0; k < 256; k += 4) *(Long*)(opl + k) = *(const Long*)(rt_opl + k);
    for (uint16_t k = 0; k < 9; ++k) keyon[k] = rt_opl_keyon[k];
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
    Disable();
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        // a restart the vertical blank has not staged yet still happens
        if (fresh && pending[c].restart) v[c].restart = 1;
        pending[c] = v[c];
    }
    fresh = true;
    Enable();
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

void Audio::verticalBlank()
{
    if (!running || !fresh) return;
    fresh = false;
    uint16_t restart = 0, outgoing = 0;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        const struct fm_voice& v = pending[c];
        if (muted || !v.loop) {
            PAULA[c].vol = 0;   // silence: the loop plays on, unheard
            continue;
        }
        // A silent attack still starts its PCM and latches its repeat segment.
        if (v.restart) {
            restart |= DMAF_AUD0 << c;
            if (shownPeriod[c] > outgoing) outgoing = shownPeriod[c];
            PAULA[c].vol = 0;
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
    if (!restart) return;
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

void Audio::mute(bool on)
{
    muted = on;
    if (on) {
        for (uint16_t c = 0; c < FM_VOICES; ++c) {
            PAULA[c].vol = 0;
        }
    } else {
        fresh = true;   // the next vertical blank restores the volumes
    }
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
