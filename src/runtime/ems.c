/* Copied from Wing Commander 2 src/runtime/ems.c at bd4f356 (manifest/references.tsv). */
/* INT 67h EMS 4.0 as the reference machine answers it
 * (docs/external-surface.md). */
#include "runtime.h"

#define EMS_FRAME 0xe000
#define EMS_HANDLES 16
#define EMS_PHYS 4

/* Store pages live after the state block (RT_EMS_PAGES): they are the truth.
 * A frame page holds its mapped page's bytes only while it is live (EMS model,
 * docs/translator-design.md): a map writes a live page back and leaves the new
 * one in the store. Accesses copy it in first: the runtime's own accessors
 * report theirs (rt_ems_touch, runtime.h), and a page ES, DS or SS addresses is
 * copied in at once (generated accesses are not guarded: rt_ems_segments, the
 * translator's check at a segment load, lower.py putseg). A page mapped
 * at two frame pages is two copies (writes through one are not seen through
 * the other): the game's only map site slides a 4-page window, which aliases
 * one page only until the next call. Handles take store pages as DOSBox-X's
 * MEM_AllocatePages does, so after a release a handle's pages can be split
 * across free runs; a release leaves the frame mapped (tests/test_ems.py).
 *
 * UW (S13): a map writes a live page back only if it was written since it was
 * copied in (rt_ems_dirty). The runtime's stores report themselves (rt_wrote,
 * runtime.h); generated stores are not seen, so a page counts as written while
 * a segment register whose write bit is set (rt_ems_w, SEGBIT: DS 1, SS 2, ES 4)
 * meets it. A load sets the bit when a store may go through the register before
 * its next load (translator/emit.py seg_liveness; rt_ems_ds_w, rt_ems_ds_r);
 * a service that changes a register sets it; a guest handler's return restores
 * the bits of the values it restores (rt_ems_back). The sync image checks each
 * write-back it skips: the frame page must equal its store page. */
#if RT_EMS_PAGES > 256
#error "store page numbers are bytes"
#endif
static uint16_t ems_free = RT_EMS_PAGES;
static uint16_t pages[EMS_HANDLES];   /* 0: free; handle 0 is the operating system's */
static uint8_t page_of[EMS_HANDLES][RT_EMS_PAGES], used[RT_EMS_PAGES];
static uint8_t names[EMS_HANDLES][8];   /* AH=53h: each handle's name, DOSBox-X's */
uint16_t rt_ems_mapped[EMS_PHYS];     /* store page + 1, 0: none */
uint8_t rt_ems_live[EMS_PHYS];        /* the frame page holds the mapped page's bytes */
#define mapped rt_ems_mapped
#define live rt_ems_live
uint8_t rt_ems_w = 7;                 /* SEGBIT: a store may go through it (all, until a load says) */
uint8_t rt_ems_dirty[EMS_PHYS];       /* the live frame page may differ from its store */
#define dirty rt_ems_dirty
/* AH=47h/48h: a handle's saved frame mappings (DOSBox-X EMM_SavePageMap) */
static uint16_t saved_map[EMS_HANDLES][EMS_PHYS];
static uint8_t saved[EMS_HANDLES];

static uint8_t *store(uint16_t slot)
{
    return rt_guest + 1 + RT_STATE_BYTES + (uint32_t)(slot - 1) * RT_EMS_PAGE;
}

/* DOSBox-X BestMatch(1): the first free run of one page, else the first of
 * the shortest; RT_EMS_PAGES when none. *largest: the longest run. */
static uint16_t free_run(uint16_t *largest)
{
    uint16_t at = RT_EMS_PAGES, best = 0xffff, k = 0;
    *largest = 0;
    while (k < RT_EMS_PAGES) {
        uint16_t first = k;
        while (k < RT_EMS_PAGES && !used[k]) {
            ++k;
        }
        uint16_t n = k - first;
        if (n > *largest) {
            *largest = n;
        }
        if (n && n < best) {
            best = n;
            at = first;
        }
        k += k < RT_EMS_PAGES;
    }
    return at;
}

/* (rt_span itself: the frame is reached here without rt_ems_touch) */
static uint8_t *frame_page(uint8_t phys)
{
    return rt_guest - (lin(EMS_FRAME, 0) + (uint32_t)(phys + 1) * RT_EMS_PAGE) + 1;
}

/* One page. Frame pages and the store share their address mod 4 (both are
 * rt_guest + 1 mod 4), so after the head bytes both run long-aligned. */
static void copy(uint8_t *d, const uint8_t *s)
{
    uint32_t n = RT_EMS_PAGE;
    while (n && ((uintptr_t)d & 3)) {
        *d++ = *s++;
        --n;
    }
    if (n >= 32) {
        uint16_t k = n / 32 - 1;    /* dbra count, at most 511 */
        __asm__ volatile(
            "1:\tmove.l (%0)+,(%1)+\n\tmove.l (%0)+,(%1)+\n\t"
            "move.l (%0)+,(%1)+\n\tmove.l (%0)+,(%1)+\n\t"
            "move.l (%0)+,(%1)+\n\tmove.l (%0)+,(%1)+\n\t"
            "move.l (%0)+,(%1)+\n\tmove.l (%0)+,(%1)+\n\t"
            "dbra %2,1b"
            : "+a"(s), "+a"(d), "+d"(k) : : "memory");
    }
    for (n &= 31; n; --n) {
        *d++ = *s++;
    }
}

static uint8_t map_slot(uint8_t phys, uint16_t slot);

static uint8_t map(uint8_t phys, uint16_t page, uint16_t handle)
{
    if (phys >= EMS_PHYS) {
        return 0x8b;
    }
    if (page != 0xffff && (handle == 0 || handle >= EMS_HANDLES || !pages[handle])) {
        return 0x83;
    }
    if (page != 0xffff && page >= pages[handle]) {
        return 0x8a;
    }
    return map_slot(phys, page == 0xffff ? 0 : page_of[handle][page] + 1);
}

static int addresses(uint16_t seg, uint8_t phys)
{
    uint32_t first = lin(EMS_FRAME, 0) + phys * RT_EMS_PAGE;
    return lin(seg, 0) <= first + RT_EMS_PAGE - 1 && first <= lin(seg, 0xffff);
}

/* Generated stores may reach frame page k: a register with its write bit meets
 * it. Separate and not inlined: host_run.py's sabotage "ems-written" answers 0. */
static int __attribute__((noinline)) written(uint8_t k)
{
    return ((rt_ems_w & 1) && addresses(G_DS, k)) || ((rt_ems_w & 2) && addresses(G_SS, k)) ||
           ((rt_ems_w & 4) && addresses(G_ES, k));
}

/* Every live page a register with its write bit meets counts as written. */
static void mark(void)
{
    for (uint8_t k = 0; k < EMS_PHYS; ++k) {
        if (live[k] && written(k)) {
            dirty[k] = 1;
        }
    }
}

/* The frame page shows its mapped page's bytes from now on. */
static void expose(uint8_t phys)
{
    if (live[phys] || !mapped[phys]) {
        return;
    }
    rt_wrote_code(lin(EMS_FRAME, 0) + phys * RT_EMS_PAGE, RT_EMS_PAGE);
    copy(frame_page(phys), store(mapped[phys]));
    live[phys] = 1;
    dirty[phys] = (uint8_t)written(phys);
}

/* Frame page k's bytes into its slot's store, if they may differ from it. */
static void write_back(uint8_t k, uint16_t slot)
{
    if (dirty[k]) {
        copy(store(slot), frame_page(k));
        dirty[k] = 0;
        return;
    }
#ifdef UW_SYNC
    const uint8_t *f = frame_page(k), *t = store(slot);
    for (uint32_t n = 0; n < RT_EMS_PAGE; ++n) {
        if (f[n] != t[n]) {
            rt_stop("EMS write-back skipped for a written page", k, RT_EMS_PAGE - 1 - n);
        }
    }
#endif
}

/* Frame page phys shows store slot (0: unmapped). */
static uint8_t map_slot(uint8_t phys, uint16_t slot)
{
    if (slot && mapped[phys] == slot) {
        /* Write-back then reload of the same page leaves the frame unchanged
         * (every remap writes back before the store is read), unless another
         * frame page holds an alias whose bytes the reload would bring in. */
        int alias = 0;
        for (int k = 0; k < EMS_PHYS; ++k) {
            alias |= k != phys && mapped[k] == slot;
        }
        if (!alias) {
            return 0;
        }
    }
    if (mapped[phys]) {
        /* an unmapped frame page keeps the bytes it showed */
        if (!slot) {
            expose(phys);
        }
        if (live[phys]) {
            write_back(phys, mapped[phys]);
        }
        mapped[phys] = 0;
    }
    live[phys] = 0;
    dirty[phys] = 0;
    if (!slot) {
        return 0;
    }
    for (int k = 0; k < EMS_PHYS; ++k) {
        if (mapped[k] == slot && live[k]) {
            write_back((uint8_t)k, slot);   /* an alias's writes reach the new mapping */
        }
    }
    mapped[phys] = slot;
    for (int k = 0; k < EMS_PHYS; ++k) {
        if (mapped[k] == slot && (addresses(G_ES, (uint8_t)k) || addresses(G_DS, (uint8_t)k) ||
                                   addresses(G_SS, (uint8_t)k))) {
            expose((uint8_t)k);
        }
    }
    mark();
    return 0;
}

/* The runtime is about to touch guest a..a+n-1. Only the frame pages it meets
 * are exposed (a range may lie below or above the frame). */
void rt_ems_touch(uint32_t a, uint32_t n)
{
    uint32_t first = lin(EMS_FRAME, 0), last = first + EMS_PHYS * RT_EMS_PAGE - 1;
    if (!n || a > last || a + n - 1 < first) {
        return;
    }
    uint32_t lo = a < first ? first : a, hi = a + n - 1 > last ? last : a + n - 1;
    for (uint32_t p = (lo - first) / RT_EMS_PAGE; p <= (hi - first) / RT_EMS_PAGE; ++p) {
        expose((uint8_t)p);
    }
}

/* The runtime stored into guest a..a+n-1, which meets the frame (rt_wrote). */
void rt_ems_wrote(uint32_t a, uint32_t n)
{
    uint32_t first = lin(EMS_FRAME, 0), last = first + EMS_PHYS * RT_EMS_PAGE - 1;
    uint32_t lo = a < first ? first : a, hi = a + n - 1 > last ? last : a + n - 1;
    for (uint32_t p = (lo - first) / RT_EMS_PAGE; p <= (hi - first) / RT_EMS_PAGE; ++p) {
        dirty[p] = 1;
    }
}

/* ES, DS or SS may address the frame (a load of D001h or above, a service, an
 * interrupt's return): their pages are live while they do, and written while a
 * register with its write bit meets them. */
void rt_ems_segments(void)
{
    for (uint8_t k = 0; k < EMS_PHYS; ++k) {
        if (addresses(G_ES, k) || addresses(G_DS, k) || addresses(G_SS, k)) {
            expose(k);
        }
    }
    mark();
}

/* A native's load (rt_entry.s rt_ems_seg, the compute rows): it may store
 * through the register it set, so every register counts as written here. */
void rt_ems_native(void)
{
    uint8_t w = rt_ems_w;
    rt_ems_w = 7;
    rt_ems_segments();
    rt_ems_w = w;
}

/* A native's load of DS for reads only (rt_entry.s rt_ems_seg_read, the span
 * fillers' table): DS's bit clear for it, the bits unchanged. A native row's
 * body ends no bit (emit.py seg_liveness), so the outer DS keeps its own. */
void rt_ems_native_read(void)
{
    uint8_t w = rt_ems_w;
    rt_ems_w &= (uint8_t)~1;
    rt_ems_segments();
    rt_ems_w = w;
}

/* A service may have changed ES, DS or SS (the values before it): a changed
 * register's bit is set, then its pages are live (rt_ems_segments). */
void rt_ems_service(uint16_t ds, uint16_t ss, uint16_t es)
{
    rt_ems_w |= (uint8_t)((G_DS != ds) | (G_SS != ss) << 1 | (G_ES != es) << 2);
    rt_ems_segments();
}

/* Back from a guest handler or far call (rt_entry.s deliver_guest, deliver_int):
 * a register holding the value it held before keeps the bit it had then (the
 * code after the interrupt or call is covered by its load's bit); a changed one,
 * or any when the return went elsewhere (`elsewhere`), is set. */
struct ems_saved {
    uint8_t w, pad;
    uint16_t es, ds, ss;
};

void rt_ems_back(const struct ems_saved *s, uint32_t elsewhere)
{
    uint8_t w = rt_ems_w;
    w = (uint8_t)((w & ~1) | (G_DS == s->ds && !elsewhere ? s->w & 1 : 1));
    w = (uint8_t)((w & ~2) | (G_SS == s->ss && !elsewhere ? s->w & 2 : 2));
    w = (uint8_t)((w & ~4) | (G_ES == s->es && !elsewhere ? s->w & 4 : 4));
    rt_ems_w = w;
    mark();
}

/* Every frame page shows its mapped page (a capture). */
void rt_ems_sync(void)
{
    for (uint8_t k = 0; k < EMS_PHYS; ++k) {
        expose(k);
    }
}

void rt_int67(void)
{
    switch (AH(rt_r.ax)) {
    case 0x40:  /* status */
        break;
    case 0x41:  /* page frame segment */
        rt_r.bx = EMS_FRAME;
        break;
    case 0x42:  /* free pages, and in DX the longest free run (DOSBox-X's "total") */
        rt_r.bx = ems_free;
        free_run(&rt_r.dx);
        break;
    case 0x43: {  /* allocate BX pages; 16 handles (DOSBox-X 200, the game opens 3) */
        uint16_t h = 1, n = rt_r.bx, largest;
        while (h < EMS_HANDLES && pages[h]) {
            ++h;
        }
        if (!n || n > ems_free || h == EMS_HANDLES) {
            SET_AH(rt_r.ax, !n ? 0x89 : n > ems_free ? 0x88 : 0x85);
            return;
        }
        for (uint16_t p = 0; p < n;) {
            for (uint16_t k = free_run(&largest); p < n && k < RT_EMS_PAGES && !used[k]; ++k) {
                used[k] = 1;
                page_of[h][p++] = (uint8_t)k;
            }
        }
        pages[h] = n;
        ems_free -= n;
        rt_r.dx = h;
        break;
    }
    case 0x44:  /* map logical page BX of handle DX at frame page AL */
        SET_AH(rt_r.ax, map(AL(rt_r.ax), rt_r.bx, rt_r.dx));
        return;
    case 0x45:  /* release handle DX; its frame pages stay mapped */
        if (rt_r.dx == 0) {     /* DOSBox-X frees the OS's pages, outside the store */
            rt_unsupported("EMS release of handle 0", 0x67, 0, 0);
            return;
        }
        if (rt_r.dx >= EMS_HANDLES || !pages[rt_r.dx]) {
            SET_AH(rt_r.ax, 0x83);
            return;
        }
        for (uint16_t p = 0; p < pages[rt_r.dx]; ++p) {
            used[page_of[rt_r.dx][p]] = 0;
        }
        ems_free += pages[rt_r.dx];
        pages[rt_r.dx] = 0;
        saved[rt_r.dx] = 0;
        for (int k = 0; k < 8; ++k) {
            names[rt_r.dx][k] = 0;
        }
        break;
    case 0x46:  /* version 4.0 */
        rt_r.ax = 0x0040;
        return;
    case 0x47:  /* save the frame mappings in handle DX (0: the OS's) */
    case 0x48:  /* restore them */
        if (rt_r.dx >= EMS_HANDLES || (rt_r.dx && !pages[rt_r.dx])) {
            SET_AH(rt_r.ax, 0x83);
            return;
        }
        if (AH(rt_r.ax) == 0x47) {
            if (saved[rt_r.dx]) {
                SET_AH(rt_r.ax, 0x8d);
                return;
            }
            for (int k = 0; k < EMS_PHYS; ++k) {
                saved_map[rt_r.dx][k] = mapped[k];
            }
            saved[rt_r.dx] = 1;
        } else {
            if (!saved[rt_r.dx]) {
                SET_AH(rt_r.ax, 0x8e);
                return;
            }
            saved[rt_r.dx] = 0;
            for (int k = 0; k < EMS_PHYS; ++k) {
                map_slot((uint8_t)k, saved_map[rt_r.dx][k]);
            }
        }
        break;
    case 0x50:  /* UW: map CX (logical, physical) word pairs at DS:SI for handle DX, in order,
                 * up to the first failure (AL=00h: physical page numbers; DOSBox-X ems.cpp) */
        if (AL(rt_r.ax) != 0) {
            rt_unsupported("EMS function", 0x67, 0, 0);
            return;
        }
        for (uint16_t k = 0; k < rt_r.cx; ++k) {
            uint16_t page = rd16(lin(G_DS, (uint16_t)(rt_r.si + 4 * k)));
            uint16_t phys = rd16(lin(G_DS, (uint16_t)(rt_r.si + 4 * k + 2)));
            uint8_t status = phys >= EMS_PHYS ? 0x8b : map((uint8_t)phys, page, rt_r.dx);
            if (status) {
                SET_AH(rt_r.ax, status);
                return;
            }
        }
        break;
    case 0x53:  /* UW: handle DX's name, 8 bytes, AL=00h to ES:DI, AL=01h from DS:SI
                 * (DOSBox-X: any handle in use, the operating system's included) */
        if (rt_r.dx >= EMS_HANDLES || (rt_r.dx && !pages[rt_r.dx])) {
            SET_AH(rt_r.ax, 0x83);
            return;
        }
        if (AL(rt_r.ax) > 1) {
            rt_unsupported("EMS function", 0x67, 0, 0);
            return;
        }
        for (uint16_t k = 0; k < 8; ++k) {
            if (AL(rt_r.ax) == 0) {
                wr8(lin(G_ES, (uint16_t)(rt_r.di + k)), names[rt_r.dx][k]);
            } else {
                names[rt_r.dx][k] = rd8(lin(G_DS, (uint16_t)(rt_r.si + k)));
            }
        }
        break;
    default:
        rt_unsupported("EMS function", 0x67, 0, 0);
    }
    SET_AH(rt_r.ax, 0);
}
