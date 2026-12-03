/* Copied from X-Wing src/platform/amiga/file_buffer.h at fdd5436 (manifest/references.tsv).
 * Read-ahead for the game's files (amiga_platform.c plat_read, plat_seek). UW reads
 * small pieces: a music track's start reads its timbres from SOUND\UW.AD 6 bytes at a
 * time (MEASURED: 639 reads in one 500-field turning window of the 68030 profile,
 * docs/open-work.md Speed), and every
 * dos.library call runs in an I/O window of the takeover (Uw.cpp beginIO), which
 * hands the vectors back to Exec. A handle's reads therefore go through a buffer of
 * FILE_BUFFER_BYTES filled in one Read: a read or a seek the buffer holds runs
 * without a window. A read the buffer cannot finish runs in one window, the rest
 * read straight into the caller's memory when it is at least the buffer's size.
 * A raw read that comes back short marks the file's end, and reads there return
 * what they get with no window: the game reads some files past their end (MEASURED:
 * 3,373 reads of 0 bytes to m17, 3,368 of them INPUT.SPL's before the combat film).
 *
 * The file position the game sees is `pos`; the real one is start + fill, always.
 * A seek outside the buffered span, any seek from the end, a write, a truncation
 * and anything that changes a file's contents through another handle drop the
 * buffer (file_buffer_sync, file_buffer_drop, file_buffer_moved), so DOS's own results (a seek past
 * either end failing, a write's position, a file grown elsewhere) stay those of
 * the unbuffered calls. Plain C, no Amiga headers: the raw calls are the
 * platform's hooks below, each called inside its I/O window. */
#ifndef UW_FILE_BUFFER_H
#define UW_FILE_BUFFER_H

#include <stdint.h>

/* 16 KiB: tools/file_buffer_sweep.py over m42's reference (ms-20261130-174620-86036a):
 * windows 1,111 at 8 KiB, 772 at 16, 713 at 32, 5,457 unbuffered; at most 5 buffers
 * held, within the 427,184 bytes of Fast left free (docs/whdload.md, MEASURED). */
#ifndef FILE_BUFFER_BYTES          /* tools/file_buffer_sweep.py builds other sizes */
#define FILE_BUFFER_BYTES 16384u
#endif

struct file_buffer {
    uint8_t *data;                  /* FILE_BUFFER_BYTES, allocated at the first fill */
    uint32_t start, fill, pos;
    uint32_t ended;                 /* start + fill is the file's end: a raw read came back short */
};

/* The platform's raw calls on its file token `f`: read up to n bytes (the count,
 * 0 at the end, -1 on an error); seek (whence 0 beginning, 1 current, 2 end),
 * the new position or -1 with the position unchanged; the buffer's memory. */
int32_t file_buffer_raw_read(int32_t f, void *dst, uint32_t n);
int32_t file_buffer_raw_seek(int32_t f, int32_t offset, int32_t whence);
uint8_t *file_buffer_raw_alloc(void);
void file_buffer_raw_free(uint8_t *data);

/* A newly opened file, at position 0. */
void file_buffer_open(struct file_buffer *b);
/* The memory freed (in an I/O window). */
void file_buffer_close(struct file_buffer *b);
/* No window: what the buffer holds of the read, from pos (0 to n). */
uint32_t file_buffer_take(struct file_buffer *b, void *dst, uint32_t n);
/* No window: after file_buffer_take returned got < n, nonzero when pos is the file's
 * end, which the last raw read found (got is then the read's count, as DOS's). */
int file_buffer_ended(const struct file_buffer *b);
/* In a window, after file_buffer_take returned got < n and file_buffer_ended 0: the rest of the read. The
 * bytes read in all, or -1 on an error. */
int32_t file_buffer_fill(struct file_buffer *b, int32_t f, uint8_t *dst, uint32_t got, uint32_t n);
/* No window: a seek inside the buffered span (whence 0 or 1); the new position,
 * or -1 when it needs the file (file_buffer_seek). */
int32_t file_buffer_seek_held(struct file_buffer *b, int32_t offset, int32_t whence);
/* In a window: any other seek, as dos.library's; the buffer dropped when it moves. */
int32_t file_buffer_seek(struct file_buffer *b, int32_t f, int32_t offset, int32_t whence);
/* In a window, before a write or a truncation through this handle: the real
 * position moved to pos and the buffer dropped. 0, or -1 if the seek failed. */
int32_t file_buffer_sync(struct file_buffer *b, int32_t f);
/* In a window, when another handle may have changed the file: as sync. */
#define file_buffer_drop file_buffer_sync
/* In a window, after a write or a truncation through this handle: pos from the
 * real position. 0, or -1 if it cannot be read. */
int32_t file_buffer_moved(struct file_buffer *b, int32_t f);

#endif
