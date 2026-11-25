/* Copied from Wing Commander 2 tests/memwatch.c at bd4f356 (manifest/references.tsv). */
/* Memory-access filter for tests/host_run.py: Unicorn memory hooks in C that
 * pass an access to the Python hook only when a byte it touches is one the
 * host run's checks act on, so Python sees exactly the accesses it acts on
 * (a superset: the Python hooks keep their own tests).
 *
 * Reads: a machine byte (host_run.machine_ranges), a byte the IRQ monitor
 * marks with any of `rbits` (irq_monitor.WRITTEN: a handler-written byte).
 * Writes: a masked dead-stack byte, the dead PUSHF word's address, a byte the
 * monitor marks with any of `wbits` (ACCESSED; BUFFER, a byte a handler read
 * through a runtime-class pointer). Inside a delivered handler (`all`) every access goes to Python.
 * UW: a write is `rmw` when the access just before it, with no other guest access
 * between, read the same bytes and one of them was dead (a read-modify-write such
 * as AND [m],imm: its result keeps the dead input's bits).
 * UW: an access to the guest's VGA window (A0000h-AFFFFh) by generated code
 * outside the video memory sites' code (`allowed`, sorted [lo, hi) pairs) is
 * recorded (the first: stray_pc, stray_lin, stray_write); the runtime's own
 * accesses (the device model's bounce, the mode set) are outside [gen_lo, gen_hi).
 * Guest memory is reversed: linear byte a is at address top - a. */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef bool (*mem_cb)(void *uc, int type, uint64_t addr, int size, int64_t value, void *user);
typedef int (*mem_read_fn)(void *uc, uint64_t addr, void *buf, size_t size);
typedef int (*reg_read_fn)(void *uc, int regid, void *value);

struct watch {
    uint64_t top;
    uint64_t size;              /* guest bytes */
    const uint8_t *mon;         /* the monitor's mask, NULL before its layout */
    const uint8_t *machine;
    const uint8_t *dead;        /* masked dead-stack bytes */
    mem_cb read_cb;
    mem_cb write_cb;
    mem_read_fn mem_read;
    int64_t dead_flags;         /* the dead PUSHF word's linear address, -1 none */
    int64_t all;
    int64_t rbits, wbits;
    int64_t seen[2], passed[2]; /* reads, writes */
    reg_read_fn reg_read;
    int64_t pc_reg;
    uint64_t gen_lo, gen_hi;    /* the generated code */
    const uint32_t *allowed;
    int64_t n_allowed;          /* pairs */
    int64_t stray_pc, stray_lin, stray_write;   /* -1: none */
    int64_t dead_lin, dead_size, dead_at;       /* UW: the last read of a dead byte */
    int64_t rmw;                                /* UW: the passed write is its modify-write */
};

bool watch_read(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    uint64_t lin = w->top - addr - (uint64_t)size + 1;
    ++w->seen[0];
    for (int k = 0; k < size; ++k) {
        if (lin + (uint64_t)k < w->size && w->dead[lin + (uint64_t)k]) {
            w->dead_lin = (int64_t)lin;
            w->dead_size = size;
            w->dead_at = w->seen[0] + w->seen[1];
            break;
        }
    }
    if (!w->all) {
        bool hit = false;
        for (int k = 0; k < size && !hit; ++k) {
            uint64_t a = lin + (uint64_t)k;
            hit = a < w->size && (w->machine[a] || (w->mon && (w->mon[a] & w->rbits)));
        }
        if (!hit) {
            return true;
        }
    }
    ++w->passed[0];
    return w->read_cb(uc, type, addr, size, value, NULL);
}

bool watch_write(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    int64_t lin = (int64_t)(w->top - addr - (uint64_t)size + 1);
    ++w->seen[1];
    w->rmw = lin == w->dead_lin && size == w->dead_size && w->seen[0] + w->seen[1] == w->dead_at + 1;
    if (!w->all && !(w->dead_flags >= lin && w->dead_flags < lin + size)) {
        bool hit = false;
        for (int k = 0; k < size && !hit; ++k) {
            uint64_t a = (uint64_t)lin + (uint64_t)k;
            hit = a < w->size && (w->dead[a] || (w->mon && (w->mon[a] & w->wbits)));
        }
        if (!hit) {
            return true;
        }
    }
    ++w->passed[1];
    return w->write_cb(uc, type, addr, size, value, NULL);
}

bool watch_window(void *uc, int type, uint64_t addr, int size, int64_t value, struct watch *w)
{
    (void)value;
    uint32_t pc = 0;
    if (w->stray_pc >= 0 || w->reg_read(uc, (int)w->pc_reg, &pc) || pc < w->gen_lo || pc >= w->gen_hi) {
        return true;
    }
    int64_t lo = 0, hi = w->n_allowed;      /* the last pair whose lo <= pc */
    while (lo < hi) {
        int64_t mid = (lo + hi) / 2;
        if (w->allowed[2 * mid] <= pc) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    if (lo && pc < w->allowed[2 * (lo - 1) + 1]) {
        return true;
    }
    w->stray_pc = pc;
    w->stray_lin = (int64_t)(w->top - addr - (uint64_t)size + 1);
    w->stray_write = type == 17;    /* UC_MEM_WRITE */
    return true;
}
