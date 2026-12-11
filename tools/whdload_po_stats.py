#!/usr/bin/env python3
"""The shared Paula backend's statistics (src/audio/paula_out.h struct po_stats) from a
WHDLoad core dump, where no debugger runs: Audio.cpp's amiga_audio_probe (the magic
"UWPA" "PSTA", its own address, po_stats's address) found in the dumped memory, the
dump's base from where the record lies, po_stats read from there.

    python3 tools/whdload_po_stats.py GAME_DIR      # holds .whdl_memory and .whdl_expmem

Prints one line of the fields and exits 1 when no probe or no po_stats is in the dump.
"""
import struct
import sys
from pathlib import Path

MAGIC = struct.pack('>II', 0x55575041, 0x50535441)
FIELDS = ('fields', 'restarts', 'timed', 'late', 'untimed', 'lines_max', 'steps', 'stale', 'scans',
          'max_field', 'max_line', 'max_gap')


def stats(dumps):
    """po_stats from the dumps (name -> bytes); None without a probe."""
    probes = [(name, data, at) for name, data in dumps.items()
              for at in [data.find(MAGIC)] if at >= 0]
    if len(probes) != 1 or any(d.find(MAGIC, a + 1) >= 0 for _, d, a in probes):
        return None
    _, data, at = probes[0]
    self_addr, stats_addr = struct.unpack_from('>II', data, at + 8)
    off = stats_addr - (self_addr - at)     # the dump's base from where the record lies
    if not 0 <= off <= len(data) - 4 * len(FIELDS):
        return None
    return dict(zip(FIELDS, struct.unpack_from('>' + 'I' * len(FIELDS), data, off)))


def main():
    game = Path(sys.argv[1])
    dumps = {n: (game / n).read_bytes() for n in ('.whdl_memory', '.whdl_expmem') if (game / n).exists()}
    s = stats(dumps)
    if s is None:
        print(f'no audio probe or po_stats in the dumps of {game}')
        return 1
    print('PO_STATS ' + ' '.join(f'{k}={v}' for k, v in s.items()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
