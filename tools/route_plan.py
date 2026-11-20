#!/usr/bin/env python3
"""Plan a walking route on a level from a kept save's LEV.ARK (open work S5).

  route_plan.py SAVE_DIR FROM TO [--level N] [--open X,Y ...]

prints the tiles, their heights and the straight legs as waypoints for tools/route.py.

The level block layout is INFERRED (third-party descriptions of LEV.ARK): a count and
offsets, then 64x64 tile words (bits 0-3 the type: 0 solid, 1 open, 2-5 diagonal, 6-9
slopes; bits 4-7 the floor height; bits 22-31 the first object), then the object records
(27 bytes below index 256, 8 above). Confirmed so far: the RAM tile map after a level
change equals the target level's block, and the pose's z is 64 a height step, matching
the tiles walked (MEASURED, m25 and m39). A door (0x140-0x14F) linking a lock (0x10F) is
locked. A step is passable when the next tile is open or a slope, not diagonal, not a
locked door unless --open, and its floor at most one step above the current tile's top
(the climb limit is INFERRED from the walks: three steps up stopped, one passed). A step may
fall --max-drop steps (default 2): eleven killed a wounded player at (9,34) (MEASURED), while
the same fall into the water at (17,17) did not.
"""

from __future__ import annotations

import argparse
import heapq
import struct
from pathlib import Path


class Level:
    def __init__(self, ark: Path, level: int):
        d = ark.read_bytes()
        n, = struct.unpack_from('<H', d, 0)
        offs = struct.unpack_from(f'<{n}I', d, 2)
        self.b = d[offs[level - 1]:]
        self.tiles = [struct.unpack_from('<I', self.b, 4 * i)[0] for i in range(4096)]
        self.doors = {}
        for y in range(64):
            for x in range(64):
                for w in self.objects(x, y):
                    if 0x140 <= w[0] & 0x1FF < 0x150:
                        link = w[3] >> 6
                        self.doors[(x, y)] = bool(link) and self.obj(link)[0] & 0x1FF == 0x10F

    def obj(self, i: int) -> tuple[int, ...]:
        return struct.unpack_from('<4H', self.b, 0x4000 + (i * 27 if i < 256 else 256 * 27 + (i - 256) * 8))

    def objects(self, x: int, y: int):
        i, k = self.tiles[y * 64 + x] >> 22, 0
        while i and k < 64:
            w = self.obj(i)
            yield w
            i, k = w[2] >> 6, k + 1

    def kind(self, t: tuple[int, int]) -> int:
        return self.tiles[t[1] * 64 + t[0]] & 0xF

    def height(self, t: tuple[int, int]) -> tuple[int, int]:
        h = (self.tiles[t[1] * 64 + t[0]] >> 4) & 0xF
        return (h, h + 1) if 6 <= self.kind(t) <= 9 else (h, h)


def step(lev: Level, p, q, opened: set, max_drop: int) -> bool:
    if not (0 <= q[0] < 64 and 0 <= q[1] < 64) or lev.kind(q) in (0, 2, 3, 4, 5):
        return False
    if lev.doors.get(q) and q not in opened:
        return False
    return lev.height(p)[0] - max_drop <= lev.height(q)[0] <= lev.height(p)[1] + 1


def plan(lev: Level, a: tuple[int, int], g: tuple[int, int], opened: set,
         max_drop: int) -> list[tuple[int, int]] | None:
    ok = lambda p, q: step(lev, p, q, opened, max_drop)

    best, prev, pq = {}, {}, [(0, a, None)]
    while pq:  # Dijkstra with a turn penalty
        c, p, d = heapq.heappop(pq)
        if (p, d) in best:
            continue
        best[(p, d)] = c
        if p == g:
            path, k = [p], (p, d)
            while k in prev:
                k = prev[k]
                path.append(k[0])
            return path[::-1]
        for dd in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (p[0] + dd[0], p[1] + dd[1])
            if ok(p, q) and (q, dd) not in best:
                nc = c + 1 + (3 if d and dd != d else 0)
                if (q, dd) not in prev or nc < best.get(('cost', q, dd), 1e9):
                    best[('cost', q, dd)] = nc
                    prev[(q, dd)] = (p, d)
                    heapq.heappush(pq, (nc, q, dd))
    return None


def legs(lev: Level, path: list[tuple[int, int]], opened: set, margin: float = 0.3) -> list[tuple[int, int]]:
    """Merge the path into straight legs that keep a margin off unlisted tiles and never
    cross a step the path itself would not take (no climb or drop over one)."""
    on = set(path)

    def clear(a, b):
        last = a
        lo = min(lev.height(a)[0], lev.height(b)[0])
        hi = max(lev.height(a)[1], lev.height(b)[1])
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) * 8) + 1
        for i in range(n + 1):
            x, y = a[0] + .5 + (b[0] - a[0]) * i / n, a[1] + .5 + (b[1] - a[1]) * i / n
            c = (int(x), int(y))
            if c != last:
                if not step(lev, last, c, opened, 1):
                    return False
                last = c
            for dx in (-margin, 0, margin):
                for dy in (-margin, 0, margin):
                    t = (int(x + dx), int(y + dy))
                    if t in on:
                        continue
                    if lev.kind(t) in (0, 2, 3, 4, 5) or not lo <= lev.height(t)[0] <= lev.height(t)[1] <= hi:
                        return False
        return True

    out, i = [path[0]], 0
    while i < len(path) - 1:
        j = len(path) - 1
        while j > i + 1 and not clear(path[i], path[j]):
            j -= 1
        out.append(path[j])
        i = j
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('save', type=Path, help='a kept save directory (its LEV.ARK)')
    ap.add_argument('start')
    ap.add_argument('goal')
    ap.add_argument('--level', type=int, default=1)
    ap.add_argument('--open', nargs='*', default=[], help='locked doors to treat as open')
    ap.add_argument('--max-drop', type=int, default=2, help='height steps a step may fall')
    args = ap.parse_args()
    lev = Level(args.save / 'LEV.ARK', args.level)
    tile = lambda s: tuple(map(int, s.split(',')))
    opened = {tile(s) for s in args.open}
    path = plan(lev, tile(args.start), tile(args.goal), opened, args.max_drop)
    if path is None:
        print('ROUTE FAIL: no passable path')
        return 1
    print(len(path), 'tiles; heights', ' '.join(f'{p}:{lev.height(p)[0]}' for p in path))
    print('doors on the path', [p for p in path if p in lev.doors])
    print('WAYPOINTS', ' '.join(f'{x + .5},{y + .5}' for x, y in legs(lev, path, opened)[1:]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
