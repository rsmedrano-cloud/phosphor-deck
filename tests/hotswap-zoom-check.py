#!/usr/bin/env python3
"""phosphor update's refresh in place (lib/hotswap.py) in a tab where one
pane is zoomed (#199). zellij 0.45 can't replace a pane hidden behind the
zoom: its old id stays among the zoom's hidden panes and the next close in
that tab panics the server, the whole deck with it. hotswap leaves such a
pane alone and says so; once the tab is unzoomed it refreshes it as usual.
A throwaway session (tests/zjprobe.py), never the live deck.

    python3 tests/hotswap-zoom-check.py

Needs zellij; without it, it says so and passes.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import zjprobe
import hotswap

SESS = "zoomprobe"
PROFILE = '''
[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "Z"
panes = [ { cmd = "sleep", args = ["601"] }, { cmd = "phosphor", args = ["adjutant"] } ]
'''

fails = []
def need(what, ok):
    if not ok:
        fails.append(what)
    print("  %-4s %s" % ("ok" if ok else "FAIL", what))


def main():
    if not zjprobe.zellij():
        print("no zellij here: skipped"); return 0
    with zjprobe.Probe(PROFILE, session=SESS) as z:
        # hotswap's own `zellij -s SESS` calls find the probe's socket, and
        # loaded.py the probe's records (see tests/hotswap-live-check.py)
        lent = ("ZELLIJ_SOCKET_DIR", "XDG_CACHE_HOME", "PHOSPHOR_CACHE")
        old_env = {k: os.environ.get(k) for k in lent}
        os.environ.update({k: z.env[k] for k in lent if k in z.env})
        os.environ["PHOSPHOR_CACHE"] = os.path.join(z.home, ".cache", "phosphor")
        log = os.path.join(z.env["TMPDIR"], "zellij-%d" % os.getuid(), "zellij-log", "zellij.log")
        alive = lambda: SESS in z.run("list-sessions", "-n") and "EXITED" not in z.run("list-sessions", "-n")
        panicked = lambda: os.path.exists(log) and "Panic occurred" in open(log, errors="replace").read()
        try:
            import loaded
            adj = []
            def ready():
                run = hotswap.running(SESS)
                adj[:] = [(pid, a) for pid, a, _ in run if hotswap.tool_of_argv(a) == "adjutant"]
                procs = [pr for pid, _, pr in run if adj and pid == adj[0][0]]
                return bool(procs) and any(rec and "adjutant" in rec for _, _, rec in procs[0])
            need("the tab's two panes are up, adjutant's recorded what it loaded", z.wait(ready, 20))
            if not adj:
                return 1
            pane = adj[0][0]

            def stale():
                """adjutant's record says lib/adjutant.py changed since it loaded it."""
                for d in hotswap.pane_procs(SESS, pane):
                    rec = loaded.read(d)
                    if rec and "adjutant" in rec:
                        open(os.path.join(loaded.folder(), str(d)), "w").write("".join(
                            "%s %s\n" % (m, "0 0 0" if m == "adjutant" else " ".join(map(str, s)))
                            for m, s in rec.items()))
            before, after = {"lib/x.py": "a"}, {"lib/x.py": "b"}   # apply() acts only on a changed tree

            # zoom the other pane (the focused one): adjutant's is hidden behind it
            ps = [p for p in z.listing("list-panes", "-a", "-j") if not p.get("is_plugin")]
            need("the sleep pane is the focused one", any(p["id"] != pane and p.get("is_focused") for p in ps))
            zoomed = lambda: any(p.get("is_fullscreen") for p in z.listing("list-panes", "-a", "-j"))
            z.action("toggle-fullscreen")
            need("the sleep pane zoomed", z.wait(zoomed, 5))
            behind = getattr(hotswap, "behind_zoom", lambda ls: None)
            need("zoomed: behind_zoom() names adjutant's pane, only it",
                 behind(z.listing("list-panes", "-a", "-j")) == {pane})

            stale()
            got = hotswap.apply(SESS, before, after)
            z.pump(2.0)
            need("zoomed: nothing swapped: %r" % (got["swapped"],), got["swapped"] == [])
            need("zoomed: adjutant's pane reported behind the zoom", [x[0] for x in got.get("behind", [])] == [pane])
            need("zoomed: the server lives, no panic", alive() and not panicked())
            if fails:
                print("hotswap-zoom-check: FAILED"); return 1

            # unzoomed, the same update refreshes it in place
            z.action("toggle-fullscreen")
            need("unzoomed", z.wait(lambda: not zoomed(), 5))
            need("unzoomed: nothing behind a zoom", behind(z.listing("list-panes", "-a", "-j")) == set())
            got = hotswap.apply(SESS, before, after)
            z.pump(2.0)
            need("unzoomed: adjutant's pane swapped", [x[0] for x in got["swapped"]] == [pane] and not got.get("behind"))
            need("unzoomed: the server lives, no panic", alive() and not panicked())
            need("adjutant runs again in a fresh pane",
                 z.wait(lambda: any(hotswap.tool_of_argv(a) == "adjutant" for _, a in hotswap.live_panes(SESS)), 10))
        finally:
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    if fails:
        print("hotswap-zoom-check: FAILED"); return 1
    print("hotswap-zoom-check: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
