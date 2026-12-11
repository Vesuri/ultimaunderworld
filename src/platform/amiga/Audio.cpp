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
#include "paula_out.h"
#include "amiga_platform.h"
}
#include "Audio.h"
#include "AmigaHardware.h"

#define PAULA ((volatile struct po_channel*)aud0ptrPointer)

// Voice v plays on Paula channel v (the donor's voice assignment, port-plan P6b.2;
// UW's sound is S11's); a Sound Blaster block (speech, S11e) voice SB_VOICE
// (sb_play.c: Wing Commander 2 3d6f0dc, from X-Wing baea334). The shared Paula backend
// (src/audio/paula_out.c, AmigaXDev's) plays every command PO_DELAY + 1 vertical blanks
// after the field task that made it and a music key-on's restart at its IRQ0 tick's time
// plus PO_DELAY + 1.5 fields, so notes keep SBFM.ADV's grid (UW's timer at 255.99 Hz,
// no fraction of the field) with one latency, envelopes and key-offs included; the speech
// voice (lent) takes effect at the next vertical blank. PO_STEPS 0: the re-hoster's
// quarter-field steps are not played (performance first, AmigaXDev b7e3412).
#define POOL_BYTES (FM_POOL_BYTES)
#define SILENCE_BYTES PO_SILENCE_BYTES
#ifndef PO_DELAY            // tests/amiga_music.py builds other delays
#define PO_DELAY 1
#endif
#ifndef PO_STEPS
#define PO_STEPS 0
#endif

static int8_t* pool = 0;
static const int8_t* silence = 0;
// Speech: two Chip blocks, the next converted while the last may still be
// latched on Paula
static int8_t* sbChip = 0;
static uint8_t sbNext = 0;
#define SB_CHIP_BYTES (2 * SB_BLOCK_BYTES)
static bool running = false;

extern "C" {
volatile uint32_t amiga_audio_sb_linear = 0;   // the last speech block's guest address (diagnostics)
volatile uint32_t amiga_audio_sb_bytes = 0;    // and its length (diagnostics)
volatile uint32_t amiga_audio_waits = 0;       // restart windows (plat_paula_wait; diagnostics)
volatile uint32_t amiga_audio_wait_lines = 0;  // and their raster lines
}

// paula_out's statistics found in a WHDLoad core dump (tools/whdload_po_stats.py, no
// debugger there): a magic pair, this record's own address (the dump's base from where it
// lies) and po_stats's.
extern "C" {
struct AudioProbe {
    uint32_t magic[2];
    const volatile void* self;
    const struct po_stats* stats;
};
__attribute__((used, aligned(4))) const volatile struct AudioProbe amiga_audio_probe = {
    {0x55575041u, 0x50535441u}, &amiga_audio_probe, &po_stats};   // "UWPA" "PSTA"
}

bool Audio::begin()
{
    (void)amiga_audio_probe.magic[0];  // a reference: --gc-sections keeps the probe
    // largest first (amiga-arch.md "Reserve"): the speech blocks, then the pool
    sbChip = (int8_t*)AllocMem(SB_CHIP_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!sbChip) return false;
    pool = (int8_t*)AllocMem(POOL_BYTES + SILENCE_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!pool) return false;
    silence = pool + POOL_BYTES;
    po_init(PAULA, silence, PO_DELAY, PO_STEPS);  // before fm_init: it sets fm_steps and fm_keep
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
    Disable();
    po_start();
    running = true;
    Enable();
}

void Audio::handBack()
{
    Disable();
    running = false;
    po_stop();
    Enable();
}

// The platform's half of paula_out.c: a DMACON write, a busy wait in raster lines
// (VHPOSR polled: amiga/Makefile audits it).
extern "C" void plat_paula_dma(uint16_t bits)
{
    *dmaconPointer = bits;
}

extern "C" __attribute__((noinline)) void plat_paula_wait(uint16_t lines)
{
    ++amiga_audio_waits;
    amiga_audio_wait_lines += lines;
    uint16_t line = *vhposrPointer >> 8;
    while (lines) {
        uint16_t now = *vhposrPointer >> 8;
        if (now != line) {
            line = now;
            --lines;
        }
    }
}

// The beam's line in the field (VPOSR's V8 and VHPOSR's), for paula_out's time.
static uint16_t beamLine()
{
    uint32_t pos = *(volatile uint32_t*)vposrPointer;
    return (uint16_t)((pos >> 8) & 0x1ff);
}

void Audio::service()
{
    if (!running) return;
    // The OPL state between two ticks' writes (docs/irq-plan.md I5): the
    // field task runs at interrupt level, the tick masked for the copy. UW's
    // music never sets rhythm mode (BDh C0h in every reference OPL trace): the
    // runtime counts the nine channels' key-ons, the drums' stay 0 (PORT.md).
    typedef uint32_t __attribute__((may_alias)) Long;
    static uint8_t opl[256] __attribute__((aligned(4)));
    static uint8_t keyon[FM_KEYS];
    static uint32_t keyonAt[FM_SOURCES];
    Disable();
    for (uint16_t k = 0; k < 256; k += 4) *(Long*)(opl + k) = *(const Long*)(rt_opl + k);
    for (uint16_t k = 0; k < 9; ++k) {
        keyon[k] = rt_opl_keyon[k];
        keyonAt[k] = rt_opl_keyon_at[k];
    }
    uint8_t speaker = rt_sb_speaker;
    Enable();
#ifdef UW_PLANT_FIELD_ONSETS    // the note timing's plant (tests/amiga_music.py): no key-on's tick
    for (uint16_t k = 0; k < FM_SOURCES; ++k) keyonAt[k] = 0xffffffffu;
#endif
    // The speech block first: it takes its Paula voice (SB_VOICE) from the FM
    // re-hoster while it plays.
    struct fm_voice v[FM_VOICES], t[FM_VOICES];
    uint8_t ended = 0;
    Disable();
    uint16_t sb = sb_field(speaker, t, &ended);
    Enable();
    (void)ended;        // IRQ 7 comes from the DSP's own time (amiga_platform.c)
    fm_field(opl, keyon, sb, v);
    uint8_t lent = 0;
    if (sb) {
        v[SB_VOICE] = t[SB_VOICE];
        lent = (uint8_t)(1u << SB_VOICE);
    }
    Disable();
    po_field(v, lent, keyon, keyonAt);
    Enable();
}

// Each vertical blank (level 3; in I/O windows Exec's VERTB chain), the tick held off.
void Audio::verticalBlank()
{
    Disable();
    po_vblank();
    Enable();
}

// Each CIA tick's entry, before the game's IRQ0 runs (amiga_platform.c cia_tick, CIA-B's
// level 6, above the vertical blank): the tick's time for the key-ons it delivers, then
// what is due.
void Audio::tick()
{
    po_tick(rt_irq0_runs, beamLine());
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
