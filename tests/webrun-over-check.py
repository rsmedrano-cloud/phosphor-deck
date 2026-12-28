#!/usr/bin/env python3
"""A restart run from the web face finishes, and leaves the watchdog on (#197).

    python3 tests/webrun-over-check.py

No zellij, no systemd, no restart: the face runs in this process with a
stand-in for its runs and for dump-screen; the restart's detach is caught
at its Popen; HOME and the runtime dir are temp folders.
- Runs.over(): one blank or failed read is zellij busy, never the end; a
  pane closed or a session gone, seen twice, is.
- The face's stream of a run: a read that fails while the run goes on
  neither kills it nor tells the browser it ended; once over() agrees, it
  says `gone` and lets the run go, once.
- `phosphor restart` from the face's console (PHOSPHOR_FROM_WEB=1) runs
  detached, as from inside the deck: its own session, restart.log.
- The restart starts the watchdog right after the deck's service, before
  it waits for the tabs.
- doctor: the deck's timer off while the deck isn't put down is a warning
  with its fix; on, or the deck put down on purpose, says nothing.
"""
import json, os, subprocess, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith(("ZELLIJ", "PHOSPHOR"))]:
    del os.environ[k]                        # never the live deck's session
os.environ["HOME"] = tmp
os.environ["XDG_RUNTIME_DIR"] = os.path.join(tmp, "run")
os.makedirs(os.environ["XDG_RUNTIME_DIR"])
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_PROFILE"] = os.path.join(tmp, "deck.toml")
open(os.environ["PHOSPHOR_PROFILE"], "w").write('[deck]\nsession = "nosuch-over"\n')

import webrun, webface, webtabs, proc, doctor, deckconf, session
fails = []
def need(what, ok, got=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or got is None else ": %r" % (got,)))
    if not ok:
        fails.append(what)

# ── Runs.over ────────────────────────────────────────────────────
def runs_with(ended, listed, missing):
    """A Runs whose zellij answers come from these lists, one per look."""
    r = webrun.Runs.__new__(webrun.Runs)
    r.prefix = "nosuch-over-run-"
    e, l, m = list(ended), list(listed), list(missing)
    r.ended = lambda rid: e.pop(0) if e else False
    r.listing = lambda: ({r.sess("abcd1234"): False} if (l.pop(0) if l else True) else {})
    r.missing = lambda rid: m.pop(0) if m else False
    return r
need("over: a session that failed one read, there on the next look, isn't over",
     runs_with([False, False], [False, True], [True, False]).over("abcd1234", gap=0) is False)
need("over: listed and busy (a blank screen) isn't over",
     runs_with([False, False], [True, True], [False, False]).over("abcd1234", gap=0) is False)
need("over: a pane closed, twice, is", runs_with([True, True], [], []).over("abcd1234", gap=0) is True)
need("over: closed once, then not (a partial listing), isn't",
     runs_with([True, False], [True, True], [False, False]).over("abcd1234", gap=0) is False)
need("over: a session gone (not listed, dump-screen failing), twice, is",
     runs_with([False, False], [False, False], [True, True]).over("abcd1234", gap=0) is True)
need("over: not listed but dump-screen reads it (list-sessions under load, #137) isn't",
     runs_with([False, False], [False, False], [False, False]).over("abcd1234", gap=0) is False)

# ── the face's stream of a run ───────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie == "t=yes"
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Keeper:
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
class Runs:
    def __init__(self):
        self.gone_calls, self.over_says, self.over_calls = [], False, 0
    def known(self, rid): return rid == "abcd1234" and not self.gone_calls
    def sess(self, rid): return "nosuch-over-run-" + rid
    def watch(self, rid, on): pass
    def over(self, rid):
        self.over_calls += 1
        return self.over_says
    def gone(self, rid): self.gone_calls.append(rid)
    def stop(self, rid): self.gone_calls.append(rid)
webtabs.Keeper = Keeper
reads = []                                   # what dump-screen answers, one per look; then the last again
def fake_screen(sess, pane, *flags, wait=2.0):
    return reads.pop(0) if len(reads) > 1 else reads[0]
webface.proc.screen = fake_screen
runs = Runs()
deck = webface.Deck("nosuch-over", None)
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch-over", runs=runs))
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]

def stream(secs):
    """What GET /face/api/run/abcd1234 sends in secs (or until it closes):
    (status, body), read off a plain socket."""
    import select, socket
    so = socket.create_connection(("127.0.0.1", PORT), timeout=5)
    so.sendall(b"GET /face/api/run/abcd1234 HTTP/1.1\r\nHost: x\r\nCookie: t=yes\r\n\r\n")
    got, end = b"", time.time() + secs
    while time.time() < end:
        if select.select([so], [], [], 0.2)[0]:
            b = so.recv(65536)
            if not b:
                break
            got += b
    so.close()
    head, _, body = got.partition(b"\r\n\r\n")
    st = int(head.split()[1]) if head.startswith(b"HTTP/") else 0
    return st, body.decode("utf-8", "replace")

# a restart's moment: the run's first read fails (zellij laying a deck out), then it answers
reads[:] = [None, "", "restarting the deck...\n"]
st, got = stream(4)
need("stream: a failed read while the run goes on doesn't end it", st == 200 and "event: gone" not in got
     and not runs.gone_calls, (st, got[-300:], runs.gone_calls))
need("stream: it asked over() instead of taking the read for the end", runs.over_calls >= 1, runs.over_calls)
need("stream: and goes on drawing the run", "restarting the deck" in got, got[-300:])
# the run's action really ended: over() agrees
reads[:] = [""]
runs.over_says = True
st, got = stream(6)
need("stream: once over() agrees, it says gone", "event: gone" in got, got[-300:])
need("stream: and lets the run go, once", runs.gone_calls == ["abcd1234"], runs.gone_calls)
srv.shutdown()

# ── restart from the face's console runs detached ────────────────
started = []
class FakePopen:
    def __init__(self, argv, **k):
        started.append((argv, k))
real_popen, subprocess.Popen = subprocess.Popen, FakePopen
# A restart that didn't detach must stop right here: with no zellij it
# returns before the marker, systemctl or the reaper (never a real one).
real_zellij, session.proc.zellij = session.proc.zellij, lambda: None
os.environ["PHOSPHOR_FROM_WEB"] = "1"
import io, contextlib
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out):
        rc = session.updown("restart")
finally:
    subprocess.Popen = real_popen
    session.proc.zellij = real_zellij
    del os.environ["PHOSPHOR_FROM_WEB"]
argv, kw = started[0] if started else ([], {})
need("restart from the face: detached, its own session", rc == 0 and argv[-1:] == ["restart"]
     and kw.get("start_new_session") is True and kw.get("env", {}).get("PHOSPHOR_DETACHED") == "1", (rc, argv, kw))
need("restart from the face: its output in restart.log", getattr(kw.get("stdout"), "name", "")
     == os.path.join(tmp, ".cache", "phosphor", "restart.log"), kw.get("stdout"))
need("restart from the face: says so", "from the web face: restart runs detached" in out.getvalue(), out.getvalue())

# ── the watchdog right after the deck's service ──────────────────
src = open(os.path.join(ROOT, "lib", "session.py")).read()
svc = src.index('R("systemctl", "--user", "start", "%s.service" % sess)')
timer = src.index('R("systemctl", "--user", "start", "%s.timer" % sess)', svc)
wait = src.index("while _t.time() - t0 < 60", svc)
need("restart: the timer starts before the wait for tabs", svc < timer < wait)

# ── doctor ───────────────────────────────────────────────────────
st_ok = {"state": "inactive", "since": time.time() - 30, "started": time.time() - 30}
rows = doctor.deck_start("nosuch-over", st=st_ok, log="", timer="inactive")
need("doctor: the watchdog off is a warning with its fix", [r[1] for r in rows] == ["nosuch-over.timer"]
     and rows[0][0] == doctor.WARN and "systemctl --user start nosuch-over.timer" in rows[0][3], rows)
need("doctor: on, nothing", doctor.deck_start("nosuch-over", st=st_ok, log="", timer="active") == [])
need("doctor: no answer from systemd, nothing", doctor.deck_start("nosuch-over", st=st_ok, log="",
     timer="Failed to connect to bus") == [])
deckconf.set_down("nosuch-over", True)
need("doctor: a deck put down on purpose, nothing", doctor.deck_start("nosuch-over", st=st_ok, log="", timer="inactive") == [])
deckconf.set_down("nosuch-over", False)

print("webrun-over-check: %s" % ("FAIL: " + "; ".join(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
