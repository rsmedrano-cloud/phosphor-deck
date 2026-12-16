#!/usr/bin/env python3
"""Web-only tabs go down with the deck (#190).

    python3 tests/webtabs-down-check.py

Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
with systemctl stubbed in its PATH; the only sessions it touches are ones
it made:
- `phosphor down` ends the deck's SESS-web-* sessions, and nothing else:
  a session of another deck (bystander-web-x) and one whose name only
  starts like the prefix (SESS-webx) stay. It leaves the deck marked down.
- while the deck stays down the face's keeper makes none of them; a deck
  that came back (its session runs again) outranks the mark, and so does
  the mark cleared (up, restart).
- webtabs.end_all is what `web off` runs: only that deck's prefix.
- `web off` runs it after the face stops (every other step stubbed:
  nothing of the live deck's web face moves, #169).
Needs zellij; without it, it says so and passes.
"""
import os, signal, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "lib"))
from zjprobe import Probe, zellij
fails = []

def need(what, ok, why=None):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or why is None else "   <- %s" % (why,)))
    if not ok:
        fails.append(what)

# -- web off: the tabs end after the face stops, never before it --
import web, webtabs
calls = []
real = (web.ts, web.zj, web.systemctl, web.subprocess.run, web.set_flag, web.live, webtabs.end_all)
web.ts = lambda *a: calls.append("ts")
web.zj = lambda *a: calls.append("zj")
web.systemctl = lambda *a: calls.append("systemctl " + " ".join(a))
web.subprocess.run = lambda *a, **k: calls.append("gen")
web.set_flag = lambda on: calls.append("flag")
web.live = lambda prof: {"published": False, "server": False, "face": False, "flag": False}
webtabs.end_all = lambda sess, zj=None: calls.append("end " + sess) or [sess + "-web-a"]
prof_path = os.path.join(os.environ.get("TMPDIR", "/tmp"), "webtabs-down-%d.toml" % os.getpid())
open(prof_path, "w").write('[deck]\nsession = "nimbus"\n')
os.environ["PHOSPHOR_PROFILE"] = prof_path
try:
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = web.off()
finally:
    (web.ts, web.zj, web.systemctl, web.subprocess.run, web.set_flag, web.live, webtabs.end_all) = real
    os.environ.pop("PHOSPHOR_PROFILE", None)
    os.remove(prof_path)
face = next((i for i, c in enumerate(calls) if c.startswith("systemctl disable")), None)
end = calls.index("end nimbus") if "end nimbus" in calls else None
need("web off ends the profile's deck's web-only tabs", end is not None, calls)
need("after the face stops (it would make them again)", face is not None and end is not None and face < end, calls)
need("and says how many", rc == 0 and "web-only tabs" in out.getvalue() and "1 ended" in out.getvalue(), out.getvalue())

Z = zellij()
if not Z:
    print("  skip  no zellij here")
    sys.exit(1 if fails else 0)

SESS = "wtdown%d" % os.getpid()
PROFILE = '''
[deck]
session = "%s"

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "WAIT"
panes = [ { cmd = "sleep", args = ["903"] } ]

[[screens.web.extra]]
name  = "NAP"
panes = [ { cmd = "sleep", args = ["904"] } ]
''' % SESS

def sessions(env):
    out = subprocess.run([Z, "list-sessions", "-n"], env=env, capture_output=True, text=True).stdout
    return {l.split(" ", 1)[0]: "EXITED" in l for l in out.splitlines() if l.strip()}

def has(env, name, want=True, secs=10):
    """There (want) or gone (not want), asked until it agrees: list-sessions
    leaves out a live one under load (#137)."""
    end = time.time() + secs
    while True:
        there = sessions(env).get(name) is False
        if there == want or time.time() >= end:
            return there
        time.sleep(0.5)

def bg_session(env, name, d):
    lay = os.path.join(d, name + ".kdl")
    with open(lay, "w") as f:
        f.write('layout {\n    pane command="sleep" { args "905"; }\n}\n')
    subprocess.run([Z, "--layout", lay, "attach", "--create-background", name], env=env,
                   capture_output=True, timeout=30)

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))
made = []
env = None
try:
    with Probe(PROFILE, session=SESS) as z:
        env = dict(z.env, PHOSPHOR_WEB_NO_SCOPE="1",     # the test's sessions stay out of systemd
                   DBUS_SESSION_BUS_ADDRESS="unix:path=" + os.path.join(z.home, "run", "no-bus"))
        z.env.update(env)
        stub = os.path.join(z.home, ".local/bin/systemctl")   # down stops units: none of the live deck's
        open(stub, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(stub, 0o755)
        NAP, OTHER, LOOK = SESS + "-web-nap", "bystander-web-x", SESS + "-webx"
        keep = "import webtabs; webtabs.Keeper(%r, loop=False).sync()" % SESS
        z.py(keep)
        made += [NAP]
        for n in (OTHER, LOOK):
            bg_session(env, n, z.home); made.append(n)
        need("the keeper made the web-only tab's session", has(env, NAP), sessions(env))
        need("the bystanders are up", has(env, OTHER) and has(env, LOOK), sessions(env))

        r = subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "down"], env=env,
                           capture_output=True, text=True, timeout=120)
        need("phosphor down goes through", r.returncode == 0, (r.stdout + r.stderr)[-600:])
        need("and says it ended the web-only tab", "web-only tabs ended: 1" in r.stdout, r.stdout[-400:])
        need("the web-only tab's session is gone", not has(env, NAP, want=False), sessions(env))
        need("another deck's and a look-alike stay", has(env, OTHER) and has(env, LOOK), sessions(env))
        cache = os.path.join(z.home, ".cache/phosphor")
        need("the deck is marked down", os.path.exists(os.path.join(cache, "down-" + SESS)), os.listdir(cache))

        z.py(keep)
        need("while it's down the keeper makes none", not has(env, NAP, want=False, secs=3), sessions(env))

        bg_session(env, SESS, z.home); made.append(SESS)  # a `deck` brought it back: the mark is old
        need("the deck's session runs again", has(env, SESS), sessions(env))
        z.py(keep)
        need("a deck that's back outranks the mark", has(env, NAP), sessions(env))

        subprocess.run([Z, "kill-session", SESS], env=env, capture_output=True, timeout=10)
        z.py("import deckconf; deckconf.set_down(%r, False)" % SESS)   # up and restart clear it
        need("up clears the mark", not os.path.exists(os.path.join(cache, "down-" + SESS)))

        got = z.py("import webtabs; print(' '.join(webtabs.end_all(%r)))" % SESS).split()
        need("end_all names what it ended", got == [NAP], got)
        need("end_all: the web-only tab's session is gone", not has(env, NAP, want=False), sessions(env))
        need("end_all: another deck's and a look-alike stay", has(env, OTHER) and has(env, LOOK), sessions(env))
except RuntimeError as e:
    need("the probe deck starts", False, str(e)[-300:])
finally:
    if env:
        for n in made + [SESS + "-web-nap"]:
            subprocess.run([Z, "kill-session", n], env=env, capture_output=True, timeout=10)
            subprocess.run([Z, "delete-session", n], env=env, capture_output=True, timeout=10)

print("webtabs-down-check: %s" % ("FAIL (%d)" % len(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
