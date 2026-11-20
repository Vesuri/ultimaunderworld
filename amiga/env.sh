#!/bin/bash
# Source in the same shell as builds and runs; AmigaXDev's make setup installs the shared tools.
# Project values that differ from the shared defaults go before the source line.
. "${AMIGA_ENV:-$HOME/.local/share/amiga/env.sh}"
# Emulator: the shared native arm64 FS-UAE (as Wing Commander 2). Measurements compare one binary only.
export FSUAE="${FSUAE:-$FSUAE_ARM}"
