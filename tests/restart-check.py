#!/usr/bin/env python3
"""lib/session.py's poll_until()/session_gone(): down/up/restart used to
spend a fixed handful of seconds (sleep(2), sleep(1)...) waiting on things
that are almost always already done well before the deadline -- kill-session,
delete-session, a SIGTERM/SIGKILL round, the deck coming back up. Polling
instead keeps the same worst case but resolves in a fraction of the time
the common case actually needs.

    python3 tests/restart-check.py

No zellij, no systemd: session_live()/session_gone() are the only things
that touch a real subprocess, and here they run against a fake zellij
script; the real one is in tests/hotswap-live-check.py and, for the live
deck itself, a real `phosphor restart` timed before and after (not
something a test does).
"""
import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import session as phosphor_cli

fails = []
def check(what, ok):
    if not ok:
        fails.append(what)

# 1. poll_until(): returns as soon as the check passes, not at the deadline.
calls = []
def becomes_true_on_third_try():
    calls.append(1)
    return len(calls) >= 3

t0 = time.time()
ok = phosphor_cli.poll_until(becomes_true_on_third_try, timeout=5, interval=0.05)
elapsed = time.time() - t0
check("returns True once the condition is met", ok)
check("returns well before the timeout, not at it", elapsed < 1.0)
check("checked at least 3 times", len(calls) >= 3)

# 2. poll_until(): a condition that never comes true still respects the
#    timeout (the same worst case a blind sleep(timeout) always had).
t0 = time.time()
ok = phosphor_cli.poll_until(lambda: False, timeout=0.3, interval=0.05)
elapsed = time.time() - t0
check("a condition that never passes returns False", ok is False)
check("but never blocks past its own timeout", elapsed < 0.6)

# 3. poll_until(): true on the very first check returns immediately.
t0 = time.time()
ok = phosphor_cli.poll_until(lambda: True, timeout=5, interval=1)
check("an already-true condition needs no polling at all", ok and time.time() - t0 < 0.2)

# 4. session_gone()/session_live(): real zellij list-sessions output, no
#    real zellij process -- deckconf.exe swapped for a tiny fake script.
import tempfile, stat
fd, fake_zj = tempfile.mkstemp(prefix="fake-zellij-")
os.write(fd, b'#!/bin/sh\necho "deck"\necho "old-session EXITED"\n')
os.close(fd)
os.chmod(fake_zj, os.stat(fake_zj).st_mode | stat.S_IEXEC)
try:
    check("session_live() sees a real, non-exited session", phosphor_cli.session_live(fake_zj, "deck"))
    check("session_live() is false for one marked EXITED", not phosphor_cli.session_live(fake_zj, "old-session"))
    check("session_live() is false for one that isn't listed at all", not phosphor_cli.session_live(fake_zj, "nope"))
    check("session_gone() is false for a live one", not phosphor_cli.session_gone(fake_zj, "deck"))
    check("session_gone() is still false for a merely EXITED one (it's cache, not gone)",
          not phosphor_cli.session_gone(fake_zj, "old-session"))
    check("session_gone() is true for one not listed at all", phosphor_cli.session_gone(fake_zj, "nope"))
finally:
    os.unlink(fake_zj)

# 5. panel_count(): restart's summary counts each phosphor program by its
#    whole name (#112): a `phosphor panels mattermost` tab isn't a second
#    `phosphor panel`, and the `phosphor run` watching a pane isn't the pane.
ps = [(1, "python3 /opt/phosphor/phosphor panel"),
      (2, "python3 /opt/phosphor/phosphor panels mattermost"),
      (3, "/opt/phosphor/phosphor run fleet -- phosphor fleet"),
      (4, "python3 /opt/phosphor/phosphor fleet"),
      (5, "phosphor notes"),
      (6, "python3 /opt/phosphor/phosphor panel --tab sys")]
check("panel_count: 'panels' isn't 'panel'", phosphor_cli.panel_count("panel", ps) == 2)
check("panel_count: the watching `phosphor run` isn't counted", phosphor_cli.panel_count("fleet", ps) == 1)
check("panel_count: a bare argv[0] counts", phosphor_cli.panel_count("notes", ps) == 1)
check("panel_count: 'note' isn't 'notes'", phosphor_cli.panel_count("note", ps) == 0)

# 6. --dry-run / -n (audit of 2.9.43, #203): the manifest promises it, so
#    it must touch nothing. updown() is what stops and starts things.
import io, contextlib
tmp = tempfile.mkdtemp(prefix="restart-dry-")
prof = os.path.join(tmp, "deck.toml")
open(prof, "w").write('[deck]\nsession = "nimbus"\n\n[[hosts]]\nname = "nimbus"\nlocal = true\nrole = "brain"\n')
os.environ["PHOSPHOR_PROFILE"] = prof
real_updown = phosphor_cli.updown
phosphor_cli.updown = lambda cmd: fails.append("--dry-run ran updown(%s)" % cmd) or 0
for cmd in ("restart", "up", "down"):
    for flag in ("--dry-run", "-n"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = phosphor_cli.run(cmd, [flag])
        check("%s %s exits 0" % (cmd, flag), rc == 0)
        check("%s %s says it's a dry run" % (cmd, flag), "dry run" in out.getvalue() and "nimbus" in out.getvalue())
phosphor_cli.updown = real_updown

# 7. restart's parent-chain walk reads the ppid after the name's last ")".
check("ppid_of: a plain name", phosphor_cli.ppid_of("4242 (bash) S 4200 4242 4242 0") == 4200)
check("ppid_of: a name with spaces and parens", phosphor_cli.ppid_of("77 (tmux: server (x)) S 1 77 77 0") == 1)

if fails:
    print("FAILED:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok")
