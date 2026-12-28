"""Which lib/ modules a running phosphor process has loaded (#192).

The dispatcher calls start() first thing: from then on each lib/ module the
process imports for the first time is a line in ~/.cache/phosphor/loaded/PID,
with the file's signature as it was loaded (inode, mtime, size: a pull, a
copy or an editor that writes a new file changes at least one). After an
update, lib/hotswap.py reads it to know, exactly, which processes still run
the old copy of a file: a static reading of the imports can't say (every
lazy import inside a function would count), and a file's mtime alone
can't either (rsync and tar keep the source's). A process that
ends normally takes its file with it; prune() clears what a killed one left
(now and then at a start, and when a session starts or an update runs).

No imports of the deck's own here: everything before start() goes unseen.
"""
import atexit, os, sys

LIB = os.path.dirname(os.path.abspath(__file__))


def folder():
    base = os.environ.get("PHOSPHOR_CACHE") or os.path.expanduser("~/.cache/phosphor")
    return os.path.join(base, "loaded")


def sig(name):
    """lib/NAME.py's signature now, or None (it's gone)."""
    try:
        st = os.stat(os.path.join(LIB, name + ".py"))
        return (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _note(f, name):
    s = sig(name)
    if s:
        f.write("%s %d %d %d\n" % ((name,) + s))


class _Seen:
    """A meta path finder that finds nothing: it notes the name and lets
    the real finders do their job. Asked only for a module not loaded yet."""

    def __init__(self, f, pid):
        self.f, self.pid = f, pid

    def find_spec(self, name, path=None, target=None):
        if self.pid == os.getpid() and "." not in name:
            try:
                _note(self.f, name)
            except (OSError, ValueError):
                pass
        return None


def start():
    """Note this process's lib/ imports from now on, and the ones already
    in (this module's, the dispatcher's own before it called this)."""
    pid = os.getpid()
    path = os.path.join(folder(), str(pid))
    try:
        os.makedirs(folder(), exist_ok=True)
        try:
            os.unlink(path)                 # a dead process's, under a reused pid
        except OSError:
            pass
        # append: a reader that rewrites the file (a test does) never leaves
        # this writer filling a gap with NULs at its old offset
        f = open(path, "a", buffering=1)
    except OSError:
        return
    for name in list(sys.modules):
        if "." not in name:
            _note(f, name)
    sys.meta_path.insert(0, _Seen(f, pid))
    if pid % 64 == 0:                       # now and then: what killed ones left
        prune()

    def gone():
        if os.getpid() == pid:
            try:
                os.unlink(path)
            except OSError:
                pass
    atexit.register(gone)


def read(pid):
    """{module: its signature when loaded} for process `pid`, or None: no
    record (it started before records existed, or isn't phosphor)."""
    try:
        with open(os.path.join(folder(), str(pid))) as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    out = {}
    for l in lines:
        w = l.split()
        if len(w) == 4 and w[0].isidentifier() and all(x.isdigit() for x in w[1:]):
            out[w[0]] = tuple(int(x) for x in w[1:])
    return out


def stale(rec):
    """The modules of a record whose file isn't the one loaded any more."""
    return sorted(m for m, s in rec.items() if sig(m) != s)


def prune():
    """Drop the records of processes that are gone."""
    try:
        names = os.listdir(folder())
    except OSError:
        return
    for n in names:
        if n.isdigit() and not os.path.exists("/proc/" + n):
            try:
                os.unlink(os.path.join(folder(), n))
            except OSError:
                pass
