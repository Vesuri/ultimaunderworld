#!/usr/bin/env python3
"""The footprint proof's cache (translator/irqcache.py, the shared translator's) on UW's
program, in a scratch copy of the cache (make t-unit-test_irq_cache):

  1. control: the cached proof's footprints and rows equal the uncached proof's;
  2. plant: an entry with a row no handler access gives is used while nothing the proof
     reads changed, which shows the cache is consulted;
  3. plant: an annotation the proof reads (irq-stops.csv) changed: the code part of the key
     changes, so the stored entries miss;
  4. plant: an irq module that reads an annotation it does not name turns the cache off;
  5. plant: a changed driver segment (modules.csv, emit.DRIVER_SEG) changes the key;
  6. plant: a changed program edge changes the program part of the key;
  7. plant: the proof's program view refuses an attribute the key leaves out.
"""
from __future__ import annotations

import pickle
import shutil
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from translator import emit, image, irq, irqcache  # noqa: E402

FAILS = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="uw-irq-cache-") as d:
        d = Path(d)
        cache = d / "cache"
        irqcache.directory = lambda: cache
        prog = irq.proof_program()
        plain = irq.Proof(prog)
        first = irq.Proof(prog, gen=True)
        again = irq.Proof(prog, gen=True)
        check("control: a cold cache runs every handler", first.cache_note.startswith("irq cache: 0 of"))
        check("control: a warm cache reuses every handler run",
              again.cache_note == f"irq cache: {len(again.handlers)} of {len(again.handlers)} handler runs reused")
        check("control: cached footprints and rows equal the uncached proof's",
              first.rows() == plain.rows() and again.rows() == plain.rows()
              and all(vars(again.fps[e]) == vars(plain.fps[e]) for e in plain.fps))

        for f in cache.glob("*.pickle"):
            k, fp = pickle.loads(f.read_bytes())
            fp["mem"][("PLANT", 0, 1, "w")] = {"PLANT+00000"}
            f.write_bytes(pickle.dumps((k, fp)))
        planted = irq.Proof(prog, gen=True)
        check("plant: a stored entry is used while nothing changed",
              ("PLANT", 0, 1, "w") in planted.fp.mem)

        code = irqcache.code_digest(irq)
        ann = d / "annotations"
        shutil.copytree(image.ANNOTATIONS, ann)
        (ann / "irq-stops.csv").write_text((ann / "irq-stops.csv").read_text() + "\n")
        real, image.ANNOTATIONS = image.ANNOTATIONS, ann
        try:
            changed = irqcache.code_digest(irq)
        finally:
            image.ANNOTATIONS = real
        e = sorted(irq.handler_entries())[0]
        program = irqcache.program_digest(irqcache.View(prog))
        check("plant: a changed irq-stops.csv changes the key, the entries miss",
              changed != code and irqcache.load(e, irqcache.key(changed, program, e, irq.cache_extra())) is None
              and irqcache.load(e, irqcache.key(code, program, e, irq.cache_extra())) is not None)

        seg = dict(emit.DRIVER_SEG)
        emit.DRIVER_SEG["SBFM.ADV"] += 1
        try:
            moved = irq.cache_extra()
        finally:
            emit.DRIVER_SEG.clear()
            emit.DRIVER_SEG.update(seg)
        check("plant: a changed driver segment (modules.csv) changes the key, the entries miss",
              irqcache.load(e, irqcache.key(code, program, e, moved)) is None)

        fake = d / "irq_fake.py"
        fake.write_text(Path(irq.__file__).read_text() + "\nimage.rows(NAME)\n")
        check("plant: an unnamed image.rows turns the cache off",
              irqcache.code_digest(types.SimpleNamespace(__file__=str(fake), __name__="fake")) is None)

        n = next(iter(prog.succ))
        prog.succ[n] = list(prog.succ[n]) + [("PLANT", 0)]
        check("plant: a changed program edge changes the program digest",
              irqcache.program_digest(irqcache.View(prog)) != program)
        try:
            irqcache.View(prog).compute_rows
            check("plant: the view exposes an attribute the key leaves out", False)
        except AttributeError:
            check("plant: the view refuses an attribute the key leaves out", True)
    print(f"{len(FAILS)} failures")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
