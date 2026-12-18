"""phosphor hotswap - after `phosphor update` brings new code, give a fresh
process only to what runs the code that changed (#192), instead of
restarting the whole deck.

Every pane is its own OS process, and Python only loads a module into the
process that imported it: a pane running `phosphor fleet` keeps running the
*old* lib/fleet.py in memory, but a pane running btop never loaded it. So
for each process that runs phosphor code (a tool pane, the key bar, the web
face's unit, glance's), its closure: the modules its entry imports, read
with ast (lazy imports inside functions too), plus the dispatcher's own and
`phosphor run`'s for a wrapped pane. A share/ file counts as a change to
the modules that name it. A process gets a fresh one when its closure holds
a changed file and it started before that file was written: a pane in place
(lib/edit.py's own Alt-r "swap the program": `zellij action new-pane
--in-place`, the pane's own argv), a unit with systemctl. A tool that keeps
something on screen (ask, shell, voice) is named, never swapped.

What zellij itself reads (config.kdl, the layouts, the deck's unit, how the
session starts) isn't decided here: those are files gen writes, and
`phosphor apply`'s plan says which of them need a restart. `phosphor
update` runs it right before this.
"""
import ast, hashlib, json, os, re, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import REPO
import deckconf, proc

LIB = os.path.join(REPO, "lib")

# Every `phosphor CMD` loads these before it gets to CMD's own module.
DISPATCH = {"deckconf", "cli", "stats", "dlog"}
# Commands the dispatcher runs itself, not through cli.module().
SPECIAL = {"deck": "session", "restart": "session", "up": "session", "down": "session",
           "attach": "session", "screen": "phone", "setup": "deck_setup"}
# deck tools that keep something of their own on screen: a swap would lose it
KEEPS = {"ask", "shell", "voice"}


def file_hash(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return None


def snapshot():
    """{relpath: hash} for every file that could matter to a running
    process: lib/*.py, share/*, phosphor, install.sh. Not __pycache__: a
    .pyc Python rewrote is no change of code. Diff with changed()."""
    out = {}
    for base in (LIB, os.path.join(REPO, "share")):
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                full = os.path.join(dirpath, f)
                out[os.path.relpath(full, REPO)] = file_hash(full)
    for f in ("phosphor", "install.sh"):
        full = os.path.join(REPO, f)
        if os.path.exists(full):
            out[f] = file_hash(full)
    return out


# What each session's panes started with: written when the session is made
# (the generated <session>-up.sh, kinds.create), read back by `phosphor
# update`. The baseline has to be the code the panes really run, not what's
# on disk when the update starts: on a dev clone the live deck runs from,
# a commit lands on disk long before any update, the pull then brings
# nothing, and a diff against "just before the pull" would see no change.
STATE = os.environ.get("PHOSPHOR_CACHE") or os.path.expanduser("~/.cache/phosphor")


def baseline_path(session):
    return os.path.join(STATE, "code-%s.json" % session)


def record(session, snap=None):
    """Remember `snap` (default: the code on disk now) as what this
    session's panes run."""
    os.makedirs(STATE, exist_ok=True)
    tmp = baseline_path(session) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(snapshot() if snap is None else snap, f)
    os.replace(tmp, baseline_path(session))


def baseline(session):
    """The code this session started with, or None if it was never
    recorded (a session made before this existed)."""
    try:
        with open(baseline_path(session)) as f:
            got = json.load(f)
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def changed(before, after):
    keys = set(before) | set(after)
    return sorted(k for k in keys if before.get(k) != after.get(k))


def module_of(relpath):
    """"lib/fleet.py" -> "fleet". Anything else -> None."""
    parts = relpath.split("/")
    if len(parts) == 2 and parts[0] == "lib" and parts[1].endswith(".py"):
        return parts[1][:-3]
    return None


_IMPORTS = {}

def imports(name):
    """The lib/ modules `name` imports, wherever in the file (a lazy import
    inside a function counts: it loads when that code runs)."""
    if name in _IMPORTS:
        return _IMPORTS[name]
    got = set()
    try:
        tree = ast.parse(open(os.path.join(LIB, name + ".py")).read())
    except (OSError, SyntaxError, ValueError):
        tree = None
    for node in ast.walk(tree) if tree else ():
        if isinstance(node, ast.Import):
            got |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            got.add(node.module.split(".")[0])
    got = {m for m in got if os.path.exists(os.path.join(LIB, m + ".py"))}
    _IMPORTS[name] = got
    return got


def closure(names):
    """`names` and everything they import, transitively."""
    seen, todo = set(), [n for n in names if n]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        todo.extend(imports(n) - seen)
    return seen


def entry(cmd):
    """The lib/ module `phosphor CMD` runs, or None."""
    if cmd in SPECIAL:
        return SPECIAL[cmd]
    try:
        import cli
        return cli.module(cmd)
    except Exception:
        return None


def phosphor_cmds(argv):
    """Every `phosphor CMD` in a command line, outer first: `phosphor run
    ... -- phosphor fleet` is ["run", "fleet"], the key bar's `phosphor
    bar` is ["bar"], a shell or btop is []. `python3 lib/X.py` is
    [":X"] (a module started directly)."""
    out = []
    for i, a in enumerate(argv or []):
        if os.path.basename(a) == "phosphor" and i + 1 < len(argv):
            out.append(argv[i + 1])
        elif a.endswith(".py") and os.path.basename(os.path.dirname(a)) == "lib":
            out.append(":" + os.path.basename(a)[:-3])
    return out


def code_of(argv):
    """The lib/ modules a process with this command line may run, read
    from the code: its entry's imports, transitively, lazy ones too (more
    than it really loaded). For a process with no record of its own
    (lib/loaded.py), one that started before records existed. A command
    line that isn't phosphor: set()."""
    mods = set()
    for c in phosphor_cmds(argv):
        mods |= {c[1:]} if c.startswith(":") else DISPATCH | {entry(c)}
    return closure(mods)


_USERS = {}

def users(relpath):
    """The lib/ modules whose code reads this file: lib/X.py is X; a
    share/ file, the modules that name it (its file name, or for
    share/web/face.js the folder: `"share", "web"`). `phosphor` and
    install.sh: nobody (the dispatcher's code is done once it has handed
    over to a module; the installer runs and ends)."""
    if relpath in _USERS:
        return _USERS[relpath]
    _USERS[relpath] = got = _users(relpath)
    return got


def _users(relpath):
    m = module_of(relpath)
    if m:
        return {m}
    parts = relpath.split("/")
    if parts[0] != "share":
        return set()
    name = re.compile(r"(?<![\w.-])%s(?![\w])" % re.escape(parts[-1]))
    folder = re.compile(r'"share",\s*"%s"|share\("%s/' % ((re.escape(parts[1]),) * 2)) if len(parts) > 2 else None
    out = set()
    for f in os.listdir(LIB):
        if not f.endswith(".py") or f[:-3] in ("hotswap", "loaded"):     # they only talk about them
            continue
        try:
            src = open(os.path.join(LIB, f)).read()
        except OSError:
            continue
        if name.search(src) or (folder and folder.search(src)):
            out.add(f[:-3])
    return out


def why(diff, procs, since=None):
    """The files a pane or unit runs an old copy of, or []. procs [(argv,
    started, rec)], one per phosphor process in it; rec is lib/loaded.py's
    record (or None). A lib/ module: one the process loaded whose file
    isn't the one it loaded any more. A share/ file in `diff` (what changed
    since the session started): read by a module it loaded. With no
    record, what its entry may import stands in for what it loaded. A
    process started after `since` (an epoch: when this update began) runs
    the new code already."""
    import loaded
    out = []
    for argv, start, rec in procs:
        if since and start and start > since:
            continue
        if rec is None:
            mods = code_of(argv)
            files = [p for p in diff if users(p) & mods]
        else:
            mods = set(rec)
            files = ["lib/%s.py" % m for m in loaded.stale(rec)] + \
                    [p for p in diff if not module_of(p) and users(p) & mods]
        out += [f for f in files if f not in out]
    return out


def tool_of(argv):
    """The deck tool a pane shows: the last `phosphor CMD` past `run`."""
    cmds = [c for c in phosphor_cmds(argv) if not c.startswith(":")]
    rest = cmds[1:] if cmds[:1] == ["run"] else cmds
    return rest[-1] if rest else (cmds[0] if cmds else None)


def plan(diff, panes, units=(), since=None, behind=()):
    """What to refresh, from the files that changed and what runs now:
    panes [(pane_id, argv, procs)], units [(unit, procs)] (procs, since:
    see why()). {"swap": [(pane_id, tool, files)], "keep": [(pane_id, tool,
    files)], "behind": [...], "units": [(unit, files)]}: keep is a tool that
    holds something on screen, named and left to the user (Alt-r, r);
    behind is a pane hidden by another one's zoom (behind_zoom()), left too."""
    out = {"swap": [], "keep": [], "behind": [], "units": []}
    for pid, argv, procs in panes:
        files = why(diff, procs, since)
        if files:
            tool = tool_of(argv)
            out["keep" if tool in KEEPS else "behind" if pid in behind else "swap"].append((pid, tool, files))
    for unit, procs in units:
        files = why(diff, procs, since)
        if files:
            out["units"].append((unit, files))
    return out


def short(files):
    """"checks.py, face.js +2": what changed, in a few words."""
    names = [os.path.basename(f) for f in files]
    return ", ".join(names[:2]) + (" +%d" % (len(names) - 2) if len(names) > 2 else "")


# ---- the live session: which panes run an affected tool, and swapping them --------

def pane_procs(session, pane_id):
    """The processes of one pane of `session` -- by environment, not by
    the calling process's own (this may run detached, outside any pane)."""
    want = [("ZELLIJ_PANE_ID=%d" % pane_id).encode(), ("ZELLIJ_SESSION_NAME=%s" % session).encode()]
    if os.environ.get("ZELLIJ_SOCKET_DIR"):  # a stray session of that name on another socket isn't this one
        want.append(("ZELLIJ_SOCKET_DIR=%s" % os.environ["ZELLIJ_SOCKET_DIR"]).encode())
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            env = open("/proc/%s/environ" % d, "rb").read().split(b"\0")
        except OSError:
            continue
        if all(w in env for w in want):
            out.append(int(d))
    return out


def argv_of(session, pane_id):
    """The command line a pane was started with, from its outermost
    process (lib/edit.py's own argv_of, session-explicit)."""
    procs = pane_procs(session, pane_id)
    for p in procs:
        try:
            ppid = int(open("/proc/%d/stat" % p).read().rsplit(")", 1)[1].split()[1])
            if ppid not in procs:
                return [a for a in open("/proc/%d/cmdline" % p).read().split("\0") if a]
        except (OSError, ValueError, IndexError):
            continue
    return None


def tool_of_argv(argv):
    """If this is `phosphor run ... -- ... phosphor TOOLNAME ...`, TOOLNAME
    -- else None (a shell, btop, an ssh pane, anything phosphor run isn't
    itself wrapping another `phosphor` invocation around)."""
    if not argv or "run" not in argv:
        return None
    try:
        dash = argv.index("--")
    except ValueError:
        return None
    tail = argv[dash + 1:]
    for i, a in enumerate(tail):
        if os.path.basename(a) == "phosphor" and i + 1 < len(tail):
            return tail[i + 1]
    return None


def started(pid):
    """When a process started, as an epoch, or None."""
    try:
        ticks = int(open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[19])
        for line in open("/proc/stat"):
            if line.startswith("btime "):
                return int(line.split()[1]) + ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        pass
    return None


def cmdline(pid):
    try:
        return [a for a in open("/proc/%d/cmdline" % pid).read().split("\0") if a]
    except OSError:
        return []


def phosphor_procs(pids):
    """[(argv, started, loaded)] for the processes among `pids` that run
    phosphor (a shell, ssh or btop among them don't)."""
    import loaded
    out = []
    for pid in pids:
        argv = cmdline(pid)
        if phosphor_cmds(argv):
            out.append((argv, started(pid), loaded.read(pid)))
    return out


def live_panes(session):
    """[(pane_id, argv)] for this session's real panes (not plugins,
    zellij's own UI), each with the argv it was actually started with."""
    out = []
    for p in proc.listing(session, "list-panes", "-a", "-j"):
        if p.get("is_plugin"):
            continue
        argv = argv_of(session, p["id"])
        if argv:
            out.append((p["id"], argv))
    return out


def behind_zoom(listing):
    """The tiled panes another pane's zoom hides (`list-panes -a -j`). zellij
    0.45 can't replace one of them in place: replace_pane() leaves its old
    id among the zoom's hidden panes, and the next close in that tab
    (unset_fullscreen) panics the server, the whole deck with it (#199)."""
    zoomed = {p.get("tab_id") for p in listing if p.get("is_fullscreen") and not p.get("is_plugin")}
    return {p["id"] for p in listing if p.get("tab_id") in zoomed and not p.get("is_plugin")
            and not p.get("is_floating") and not p.get("is_fullscreen")}


def running(session):
    """[(pane_id, argv, procs)] for this session's real panes."""
    return [(pid, argv, phosphor_procs(pane_procs(session, pid))) for pid, argv in live_panes(session)]


def unit_names():
    """The user units gen writes that run phosphor code themselves."""
    import webface, solaros
    return [webface.UNIT, solaros.UNIT]


def descendants(pid):
    """pid and every process under it."""
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                kids.setdefault(int(open("/proc/%s/stat" % d).read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
            except (OSError, ValueError, IndexError):
                continue
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        out.append(p)
        todo.extend(kids.get(p, []))
    return out


def running_units():
    """[(unit, procs)] for those of them that run now."""
    out = []
    for u in unit_names():
        r = proc.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", u], timeout=5)
        try:
            pid = int((r.stdout or "").strip() or 0)
        except ValueError:
            pid = 0
        if pid > 0:
            out.append((u, phosphor_procs(descendants(pid))))
    return out


def swap(session, pane_id, argv):
    """Replace this pane's content in place with the same argv it already
    had -- a fresh process, fresh code, nothing else in the tab or session
    touched. The exact mechanism lib/edit.py's own Alt-r "swap the
    program" (r) already uses, reused here instead of duplicated."""
    zj = proc.zellij()
    old = pane_procs(session, pane_id)
    subprocess.run([zj, "-s", session, "action", "new-pane", "--in-place",
                    "--pane-id", "terminal_%d" % pane_id, "--close-on-exit", "--"] + argv,
                   capture_output=True, timeout=15)
    time.sleep(0.5)
    for p in old:
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass


def apply(session, before, after, since=None):
    """Called once per session after `phosphor update`: swap every pane of
    `session` that still runs a changed file. Returns {"swapped": [(pane_id,
    tool, files)], "kept": [(pane_id, tool, files)]}: kept holds something
    on screen and is left to the user."""
    diff = changed(before, after)
    if not diff:
        return {"swapped": [], "kept": [], "behind": []}
    import loaded
    loaded.prune()
    panes = running(session)
    p = plan(diff, panes, since=since, behind=behind_zoom(proc.listing(session, "list-panes", "-a", "-j")))
    argv = {pid: a for pid, a, _ in panes}
    for pid, _, _ in p["swap"]:
        swap(session, pid, argv[pid])
    return {"swapped": p["swap"], "kept": p["keep"], "behind": p["behind"]}


def apply_units(before, after, since=None):
    """The units that run a changed file, restarted: [(unit, files, ok)].
    A browser on the web face reconnects by itself."""
    diff = changed(before, after)
    if not diff:
        return []
    return [(unit, files, proc.run(["systemctl", "--user", "restart", unit], timeout=30).returncode == 0)
            for unit, files in plan(diff, [], running_units(), since)["units"]]


if __name__ == "__main__":
    # `hotswap.py --record SESSION`: what the generated <session>-up.sh runs
    # right after it makes the session
    if len(sys.argv) == 3 and sys.argv[1] == "--record":
        try:
            record(sys.argv[2])
            import loaded
            loaded.prune()              # what processes the old session ran left
        except OSError:
            pass
