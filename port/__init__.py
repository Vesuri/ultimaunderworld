"""Ultima Underworld's facts for the shared x86 translator (translator/port.py).

The tables are in annotations/ (modules.csv, irq-handlers.csv, irq-ports.csv, irq-ivt.csv,
irq-stacks.csv, irq-gates.csv and the older ones); the image model is tools/uw_model.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import uw_model as MODEL  # noqa: E402

# The generator name in the G1 header.
VERSION = "uw-gen 3 (ir, 68020)"

OPTIONS = {
    "cpu": "8086+186",      # X-Wing's 80186 forms and `outs` (UW.EXE+1ECC8's DAC load)
    "overlays": "stubs",    # Borland VROOMM: stub cells and its INT 3Fh trap (docs/vroomm.md)
    "interrupts": "async",  # the footprint proof of docs/irq-plan.md (I2)
    "drivers": True,        # SBFM.ADV and SBDIG.ADV at their measured segments (S8)
    "ems": "loads",        # the EMS page frame model at segment loads
}

# The ignored inputs `make gen` reads: the pinned install (the model's REF) and the
# milestone runs (its RUNS: executed bitmaps and edges).
GEN_INPUTS = ("tmp/dos/installed/UW", "ref/dosbox/runs")

# The load segment of the milestone runs (docs/drivers.md, pc-reference-loop.md).
LOADSEG = 0x0824

# The reference BIOS's handlers, as indirect.csv traced targets (linear): the INT 08h
# chain (F000:FEA5, rt_bios_int08) and the keyboard hook's INT 15h (F000:CBA0, rt_bios_int15).
BIOS_ENTRY = 0xFFEA5
BIOS_INT15 = 0xFCBA0

# D9: UW has no graphics driver: the root writes A000h itself (docs/map.md); the brackets
# are chosen for the root in S11a, until then none.
VRAM_MODULES: tuple[str, ...] = ()


def coverage_checks(traces) -> list[str]:
    """UW: every traced video memory site has the device lowering (tools/vga_sites.py)."""
    import vga_sites
    return [f"traced video memory site {m}+{o:05X} not in annotations/vga-sites.csv (tools/vga_sites.py)"
            for m, o in vga_sites.missing(traces)]

# Vectors the game installs handlers for (INT 21h AH=25h, docs/external-surface.md); every
# other software interrupt is a runtime service.
GUEST_VECTORS = frozenset({0x00, 0x08, 0x0F, 0x15, 0x23, 0x24, 0x3F})

# The assembler symbol a sync build defines (host runs, replays, the bench).
SYNC_SYMBOL = "UW_SYNC"

# Transitional variants (translator/port.py VARIANT_DEFAULTS) where this port differs.
VARIANTS = {
    "ems_write_bits": True,     # EMS write-backs only for pages written (ems-deferred.csv)
}
