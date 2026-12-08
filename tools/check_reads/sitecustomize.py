"""The check runner's read log (tools/checks.py): loaded into every Python process a check
starts (the runner puts this directory first on PYTHONPATH), it appends to $UW_CHECK_READS
each file under a watched directory ($UW_CHECK_WATCH, absolute, colon-separated) that the
process opens, and each subprocess argument naming one, once per process:

  open RELPATH        a file opened (read or written)
  arg RELPATH         a subprocess argument (a compiler, assembler or make reading it)

RELPATH is relative to $UW_CHECK_ROOT. Paths only: the log never holds file contents.
"""
import os
import sys

_LOG = os.environ.get("UW_CHECK_READS")
_ROOT = os.environ.get("UW_CHECK_ROOT")
_WATCH = tuple(w.rstrip("/") + "/" for w in os.environ.get("UW_CHECK_WATCH", "").split(":") if w)


def _install() -> None:
    seen = set()
    busy = [False]

    def note(kind, path, cwd=None):
        try:
            p = os.fsdecode(path)
        except TypeError:
            return
        if not p:
            return
        p = os.path.normpath(os.path.join(cwd or os.getcwd(), p))
        if not (p + "/").startswith(_WATCH):
            return
        line = f"{kind} {os.path.relpath(p, _ROOT)}\n"
        if line in seen:
            return
        seen.add(line)
        busy[0] = True
        try:
            fd = os.open(_LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                os.write(fd, line.encode())
            finally:
                os.close(fd)
        finally:
            busy[0] = False

    def hook(event, args):
        if busy[0]:
            return
        if event == "open":
            if isinstance(args[0], (str, bytes, os.PathLike)):
                note("open", args[0])
        elif event == "subprocess.Popen":
            argv, cwd = args[1], args[2]
            if isinstance(argv, (str, bytes, os.PathLike)):
                argv = [argv]
            for a in argv or ():
                if isinstance(a, (str, bytes, os.PathLike)):
                    s = os.fsdecode(a)
                    # `-Ipath` and `name=path` forms name a path too
                    for part in (s, s[2:] if s.startswith("-I") else "", s.partition("=")[2]):
                        if part and ("/" in part or os.sep in part):
                            note("arg", part, os.fsdecode(cwd) if cwd else None)

    sys.addaudithook(hook)


if _LOG and _ROOT and _WATCH:
    _install()
