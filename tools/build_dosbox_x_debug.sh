#!/bin/bash
# Adapted from X-Wing tools/build_dosbox_x_debug.sh at 4094375555199d2183f457e410e6b9f714951c4c.
# Build the unpatched heavy-debug DOSBox-X, the single-step tie-breaker where Unicorn deviates
# (shared reference/x86-real-mode.md). Never used for reference runs. The tree is
# $UW_DOSBOX_X_DEBUG_SRC (default ~/.local/src/uw-dosbox-x-debug), a worktree of the reference
# tree at the same pinned commit without the patch series.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
COMMIT=$(awk -F'\t' '$1 == "DOSBox-X" {print $2}' "$REPO/manifest/references.tsv")
SRC=${UW_DOSBOX_X_SRC:-$HOME/.local/src/uw-dosbox-x}
DBG=${UW_DOSBOX_X_DEBUG_SRC:-$HOME/.local/src/uw-dosbox-x-debug}

if [ ! -d "$DBG" ]; then
	git -C "$SRC" worktree add -q --detach "$DBG" "$COMMIT"
fi
cd "$DBG"
if [ "$(git rev-parse HEAD)" != "$COMMIT" ] || ! git diff --quiet HEAD -- . ':!*.in'; then
	echo "BUILD / DEBUG DOSBOX-X IS NOT THE CLEAN PINNED COMMIT ($COMMIT)" >&2
	exit 1
fi
[ -f configure ] || ./autogen.sh
[ -f Makefile ] || ./configure --enable-debug=heavy --enable-sdl2 --disable-sdl2test \
	--disable-sdl --disable-sdltest --prefix="$DBG/local"
make -j"$(sysctl -n hw.ncpu 2>/dev/null || nproc)"
echo "BUILD PASS: $DBG/src/dosbox-x"
