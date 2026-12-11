/* Copied from Wing Commander 2 src/platform/amiga/Audio.h at bd4f356 (manifest/references.tsv). */
#ifndef _AUDIO_H
#define _AUDIO_H

#include "Util.h"

// AdLib FM on Paula (docs/sound-plan.md): the shared FM re-hoster (src/audio/fm_paula.c)
// turns the guest's OPL registers into four voice commands in the field task; the shared
// Paula backend (src/audio/paula_out.c) plays them a fixed number of fields later, a
// key-on's restart from its CIA tick's time (Audio.cpp).
class Audio {
public:
    // The Chip loop pool and the re-hoster (before the takeover); false
    // without the Chip RAM.
    static bool begin();
    static void end();

    // DMA on for the four channels on a silent loop; off again, volume 0.
    static void takeOver();
    static void handBack();

    // The field task after a vertical blank (plat_service; in I/O windows a
    // software interrupt, Uw.cpp): the next commands.
    static void service();
    // Vertical blank (in I/O windows Exec's VERTB chain): the due commands on Paula.
    static void verticalBlank();
    // Each CIA tick's entry (amiga_audio_tick): its time, and the restarts due.
    static void tick();
};

#endif
