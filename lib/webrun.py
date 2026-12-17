"""The DECK's actions, run from the web face (#148).

Each run is a zellij session of its own, made in the background with no
screen attached: one pane running the action as the DECK tab does
(`panel.py --act KEY`), its pickers and questions included. The terminal
deck never sees it: no tab, no client, no resize. The face streams that
pane and types into it like any other, and the session ends with the
action, or when the face lets it go (nobody watching for IDLE seconds, or
the console closed).

A run starts in a systemd scope of its own when there's a user bus: what it
starts (a restart's new deck, among others) must not live in the face's
cgroup, which systemd empties whenever the face restarts. A run left by an
earlier face is adopted by its name, never killed blind: it may be the
restart that restarted the face."""
import os, re, secrets, shutil, sys, tempfile, threading, time
import deckconf, proc

HERE = os.path.dirname(os.path.abspath(__file__))
MAX = 2              # runs at once
IDLE = 120           # seconds nobody streams a run before it's stopped
PANE = "terminal_0"  # a run's only pane


def layout(key, confirmed, argv=None):
    """A one-pane layout running the action, the ZELLIJ variables out of its
    way: it acts on the deck as a shell on the brain would, never on the run's
    own session. argv (the fleet's, #184, already checked by lib/fleetact.py)
    runs instead of a DECK action, held open when it ends (hold)."""
    q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    what = ([sys.executable, os.path.abspath(__file__), "hold", "--"] + list(argv) if argv else
            [sys.executable, os.path.join(HERE, "panel.py"), "--act", key] + (["--confirmed"] if confirmed else []))
    args = ["-u", "ZELLIJ", "-u", "ZELLIJ_SESSION_NAME", "-u", "ZELLIJ_PANE_ID", "PHOSPHOR_FROM_WEB=1"] + what
    return ("layout {\n    pane command=%s close_on_exit=true {\n        args %s\n    }\n}\n"
            % (q(shutil.which("env") or "/usr/bin/env"), " ".join(q(a) for a in args)))


class Runs:
    def __init__(self, session, zj=None):
        self.prefix = session + "-run-"
        self.zj = zj or proc.zellij()
        self.lock = threading.Lock()
        self.runs = {}          # id -> {"key", "started", "seen", "watching"}
        self.dir = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "phosphor-web-runs")
        for rid in self.alive():                      # an earlier face's: adopted, let go when nobody looks
            self.runs[rid] = {"key": "?", "started": time.time(), "seen": time.time(), "watching": 0}
        threading.Thread(target=self.loop, daemon=True).start()

    def sess(self, rid):
        return self.prefix + rid

    def listing(self):
        """Session name -> exited?, for the runs' names only."""
        if not self.zj:
            return {}
        out = proc.run([self.zj, "list-sessions", "-n"], timeout=10).stdout or ""
        got = {}
        for line in out.splitlines():
            name = line.split(" ", 1)[0]
            if name.startswith(self.prefix) and re.fullmatch(r"[0-9a-f]{8}", name[len(self.prefix):]):
                got[name] = "EXITED" in line
        return got

    def alive(self):
        ls = self.listing()
        for name, dead in ls.items():
            if dead:                                  # a dead one stays in zellij's cache: gone for good
                proc.run([self.zj, "delete-session", name], timeout=10)
        return [n[len(self.prefix):] for n, dead in ls.items() if not dead]

    def start(self, key, confirmed=False, argv=None):
        """A new run of the action (argv: a fleet one's command line); (id,
        None) or (None, why)."""
        if not self.zj:
            return None, "no zellij on the brain"
        with self.lock:
            if len(self.runs) >= MAX:
                return None, "%d actions already open: close one first" % MAX
            rid = secrets.token_hex(4)
            self.runs[rid] = {"key": key, "started": time.time(), "seen": time.time(), "watching": 0}
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        lay = os.path.join(self.dir, rid + ".kdl")
        with open(lay, "w") as f:
            f.write(layout(key, confirmed, argv))
        cmd = [self.zj, "--layout", lay, "attach", "--create-background", self.sess(rid),
               "options", "--pane-frames", "false", "--session-serialization", "false"]
        env = {k: v for k, v in os.environ.items() if not k.startswith("ZELLIJ") or k == "ZELLIJ_SOCKET_DIR"}
        made, r = False, None
        scope = deckconf.exe("systemd-run")
        if scope and os.environ.get("PHOSPHOR_WEB_NO_SCOPE") != "1":
            r = proc.run([scope, "--user", "--scope", "--quiet", "--collect", "--"] + cmd, timeout=30, env=env)
            made = r.returncode == 0 or self.sess(rid) in self.listing()
        if not made:                                   # no user bus: in the face's own cgroup
            r = proc.run(cmd, timeout=30, env=env)
            made = r.returncode == 0 or self.sess(rid) in self.listing()
        if not made:                   # its layout stays while it runs: zellij's server reads it after the client returns
            self.forget(rid)
            return None, (r.stderr or r.stdout or "zellij said no").strip()[:200]
        return rid, None

    def known(self, rid):
        with self.lock:
            return rid in self.runs

    def watch(self, rid, on):
        with self.lock:
            r = self.runs.get(rid)
            if r:
                r["watching"] += 1 if on else -1
                r["seen"] = time.time()

    def ended(self, rid):
        """Its action is over: its pane is gone. dump-screen can't say so (a
        pane that's gone reads as a blank screen in zellij 0.45, and zellij
        keeps the session with only a plugin of its own in it); list-panes
        does. No answer at all is zellij busy (#137), never an ending: a
        session that's really gone shows as dump-screen failing."""
        panes = proc.listing(self.sess(rid), "list-panes", "-a", "-j", wait=2.0)
        return bool(panes) and all(p.get("is_plugin") for p in panes)

    def missing(self, rid):
        """Its session is gone: zellij says no such session, not busy."""
        return proc.screen(self.sess(rid), PANE, wait=0) is None

    def over(self, rid, looks=2, gap=2.0):
        """Its action is really over: its pane closed (ended), or its session
        gone (not listed, and dump-screen failing), on `looks` looks `gap`
        seconds apart. One blank or failed read is zellij busy, never an
        ending: a restart run from the face lays a whole deck out right then,
        and a stream that took one for the end killed the restart (#197)."""
        for i in range(looks):
            if i:
                time.sleep(gap)
            if not (self.ended(rid) or (self.sess(rid) not in self.listing() and self.missing(rid))):
                return False
        return True

    def forget(self, rid):
        with self.lock:
            self.runs.pop(rid, None)
        try:
            os.remove(os.path.join(self.dir, rid + ".kdl"))
        except OSError:
            pass

    def stop(self, rid):
        """Close a run: its session, and only its."""
        self.forget(rid)
        if self.zj and re.fullmatch(r"[0-9a-f]{8}", rid or ""):
            proc.run([self.zj, "kill-session", self.sess(rid)], timeout=10)
            proc.run([self.zj, "delete-session", self.sess(rid)], timeout=10)

    def gone(self, rid):
        """Its action ended: its pane closed. zellij keeps the session (a
        plugin of its own stays in it), so it goes the way stop does."""
        self.stop(rid)

    def loop(self):
        while True:
            time.sleep(15)
            try:
                live = set(self.alive())
                now = time.time()
                with self.lock:
                    idle = [i for i, r in self.runs.items() if r["watching"] <= 0 and now - r["seen"] > IDLE]
                    old = [i for i, r in self.runs.items() if now - r["started"] > 30 and i not in idle]
                # list-sessions leaves out a live one under load (#137): gone only when zellij says so
                ended = [i for i in old if i not in live and self.missing(i)]
                quiet = [i for i in old if i not in ended and self.runs.get(i, {}).get("watching", 1) <= 0]
                for i in ended:
                    self.forget(i)                # its session went
                for i in quiet:                   # its action ended with nobody streaming it
                    if self.over(i):
                        self.stop(i)
                for i in idle:
                    self.stop(i)
            except Exception:
                pass


def hold(argv):
    """Run a fleet action's command, then keep its last screen until Enter:
    the console must still show how it ended (#184)."""
    import signal, subprocess
    try:
        rc = subprocess.call(argv)
    except KeyboardInterrupt:
        rc = 130
    except OSError as e:
        print(e); rc = 127
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    print("\n\x1b[2m%s · Enter closes\x1b[0m" % ("ended" if rc == 0 else "ended, exit %d" % rc))
    try:
        input()
    except (EOFError, OSError):
        pass
    return rc


if __name__ == "__main__":
    if sys.argv[1:3] == ["hold", "--"] and len(sys.argv) > 3:
        sys.exit(hold(sys.argv[3:]))
    sys.exit("usage: webrun.py hold -- COMMAND...")
