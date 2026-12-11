/* Ultima Underworld: the shared audio's options (src/audio, AmigaXDev dosaudio; the
 * meanings in ~/.local/share/amiga/dos-runtime/PORT.md, "Audio"). The game's own sound
 * driver, SBFM.ADV, plays its effects live on the FM re-hoster (S11d not taken, owner
 * 2026-12-01): the effect constants describe the game's timer for the shared header only. */
#ifndef UW_PORT_CONFIG_H
#define UW_PORT_CONFIG_H
/* The game's timer: PIT divisor 1235h, 255.99 Hz (docs/drivers.md); 16572 Hz output
 * samples per tick, 64.73622 (16443/254 within 1e-6). */
#define FM_EFFECT_TICK_NUM 16443u
#define FM_EFFECT_TICK_DEN 254u
#define FM_EFFECT_TAIL_TICKS 512u    /* 2 s at most */
#define FM_EFFECT_TICK_HZ (1193182.0 / 4661)
#define FM_EFFECT_FIXES 0
#define FM_STATICS_ALIGNED 0
#define FM_LEVEL_SHIFT 6             /* the FM 6 dB below the speech (owner 2026-12-01) */
#define FM_RESERVE_SLOTS 0
#ifndef FILE_BUFFER_BYTES            /* tools/file_buffer_sweep.py builds other sizes */
#define FILE_BUFFER_BYTES 16384u
#endif
#define FILE_BUFFER_EOF_STOP 0
#define FILE_BUFFER_RELEASE 0
#define FM_LOOP_INDEX 1               /* 256 slots, a hashed index: renders about 60% fewer (AmigaXDev cdeccad) */
#define FM_EFFECT_ATTACK_END 0
#define FM_EFFECT_SHORT_FADE 0
#define SB_QUEUE 1                   /* the 0.2 player's: a same-rate block queued behind */
#endif
