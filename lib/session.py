"""phosphor restart, up, down and attach: the deck's session, from the
brain. Kept out of the dispatcher so it reads as a table of commands, and so
hotswap can tell this code apart from the dispatcher's own."""
import os, sys
import deckconf, proc
from ui import DIM as DIM_, RST as RST_

HERE = os.path.dirname(os.path.abspath(os.path.realpath(__file__)))
PHOSPHOR = os.path.join(os.path.dirname(HERE), "phosphor")
RESTARTING = os.path.expanduser("~/.cache/phosphor/restarting")

def load_profile():
    prof, p = deckconf.load()
    if prof is None:
        print("can't read the profile (%s): %s" % (p, deckconf.ERR))
    return prof, p

def session_live(zj, sess):
    """The session exists and isn't a dead one left in zellij's cache."""
    out = proc.run([zj, "list-sessions", "-n"], timeout=30).stdout
    return any(l.split()[:1] == [sess] and "EXITED" not in l for l in out.splitlines())

def session_gone(zj, sess):
    """Not just not-live: not even a dead entry left in zellij's cache."""
    out = proc.run([zj, "list-sessions", "-n"], timeout=30)
    if out.returncode == -1:
        return True                          # can't tell either way: don't block on it
    return not any(l.split()[:1] == [sess] for l in out.stdout.splitlines())

def panel_count(name, procs):
    """How many of procs ([(pid, args)]) run `phosphor NAME`, the word
    whole: `phosphor panels ...` isn't `phosphor panel` (#112). The
    `phosphor run` watching over a pane isn't the pane."""
    import re
    pat = re.compile(r"(?:^|[\s/])phosphor %s(?:\s|$)" % re.escape(name))
    return sum(1 for _, a in procs if pat.search(a) and " run " not in a)


def zlog():
    """zellij's log, one for every session of this user ($TMPDIR, or /tmp)."""
    return os.path.join(os.environ.get("TMPDIR") or "/tmp", "zellij-%d" % os.getuid(),
                        "zellij-log", "zellij.log")

def zlog_size():
    try: return os.path.getsize(zlog())
    except OSError: return 0                 # not written yet: all of it will be new

def dropped(sess, since):
    """The attach that just returned was zellij dropping this client as
    too slow, not a detach: the last goodbye a client logged since the log
    was `since` bytes long is "lost connection", naming sess. zellij
    0.45: 'Bye from Zellij!' on a detach, 'Your zellij client lost
    connection to the zellij server. ... `zellij attach SESS`' on a drop.
    No log, or another wording: False, so nobody is pulled back in."""
    if since is None:
        return False
    try:
        with open(zlog(), "rb") as f:
            size = f.seek(0, 2)
            start = since if size >= since else 0     # rotated meanwhile: all of it is new
            f.seek(max(start, size - 262144))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    lost = text.rfind("lost connection to the zellij server")
    if lost < 0 or text.rfind("Bye from Zellij!") > lost:
        return False
    return ("zellij attach %s`" % sess) in text[lost:lost + 2000]


def poll_until(check, timeout, interval=0.15):
    """True as soon as `check()` is, sleeping `interval` between tries --
    same worst case as a blind `sleep(timeout)`, usually a lot less: down
    and up used to spend a fixed handful of seconds waiting on things that
    are almost always already done well before the deadline."""
    import time
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(interval)
    return check()


def run(cmd, argv):
    """restart, up, down, attach or deck (attach's other name)."""
    rc = viewer(cmd)
    if rc is not None:
        return rc
    if cmd in ("attach", "deck"):
        return attach(argv)
    if "--dry-run" in argv or "-n" in argv:
        return dry_run(cmd)
    return updown(cmd)


def dry_run(cmd):
    """restart/up/down --dry-run: what it would do, touching nothing (the
    manifest promises it, and an assistant reads that before running one)."""
    prof, _ = load_profile()
    sess = ((prof or {}).get("deck") or {}).get("session", "deck")
    import kinds
    screens_ = kinds.all_sessions(prof) if cmd in ("restart", "down") else []
    steps = []
    if cmd in ("restart", "down"):
        steps += ["stop %s.timer and %s.service" % (sess, sess),
                  "end the zellij session%s %s" % ("s" if screens_ else "", ", ".join([sess] + screens_)),
                  "stop what those sessions left running"]
    if cmd == "down":
        steps.append("end the web face's own tabs")
    if cmd in ("restart", "up"):
        steps += ["start %s.service and %s.timer (the watchdog)" % (sess, sess)]
    if cmd == "restart":
        steps.append("every screen that came in with `deck` goes back in by itself")
    print("  dry run: phosphor %s would" % cmd)
    for st in steps:
        print("    " + st)
    print("  " + DIM_ + "nothing was changed" + RST_)
    return 0

def ppid_of(stat):
    """The parent pid in a /proc/PID/stat line. The command name is in
    parentheses and may hold spaces ("tmux: server"), so read after its
    last ")"."""
    return int(stat.rsplit(")", 1)[1].split()[1])


def viewer(cmd):
    """A viewer holds no session: these belong to the brain. attach just
    runs this machine's connect command instead. None on the brain."""
    prof, _ = load_profile()
    loc = next((h for h in (prof or {}).get("hosts", []) if h.get("local")), None)
    if loc and loc.get("role") != "brain":
        brain = next((h["name"] for h in prof.get("hosts", []) if h.get("role") == "brain"), "the brain")
        launcher = os.path.expanduser("~/.local/bin/%s" % ((prof.get("deck") or {}).get("command", "deck")))
        if cmd in ("attach", "deck") and os.path.exists(launcher):
            os.execv(launcher, [launcher])
        print("  this machine is a viewer: the deck lives on %s." % brain)
        print("  get in with: %s   (%s runs over there)" % (os.path.basename(launcher), cmd))
        return 1

def updown(cmd):
    import subprocess as _sp, time as _t, signal as _sig, re as _re
    prof, _ = load_profile()
    sess = ((prof or {}).get("deck") or {}).get("session", "deck")
    # Run from a pane of the deck itself (a shell, an assistant), killing
    # the session would kill this command halfway, after it stopped the
    # watchdog: the deck would stay down. Detach and let it finish. The
    # same from the web face's console (a session of its own): the restart
    # restarts the face, and nothing the face does may cut it short (#197).
    inside = os.environ.get("ZELLIJ_SESSION_NAME") == sess
    from_web = os.environ.get("PHOSPHOR_FROM_WEB") == "1"
    if cmd in ("restart", "down") and (inside or from_web) and not os.environ.get("PHOSPHOR_DETACHED"):
        logp = os.path.expanduser("~/.cache/phosphor/%s.log" % cmd)
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        env = dict(os.environ, PHOSPHOR_DETACHED="1")
        env.pop("ZELLIJ", None); env.pop("ZELLIJ_SESSION_NAME", None); env.pop("ZELLIJ_PANE_ID", None)
        _sp.Popen([sys.executable, PHOSPHOR, cmd], start_new_session=True,
                  env=env, stdin=_sp.DEVNULL, stdout=open(logp, "w"), stderr=_sp.STDOUT)
        print(("  inside the deck: %s runs detached, this pane will close." if inside else
               "  from the web face: %s runs detached; the face comes back by itself.") % cmd)
        if cmd == "restart":
            print("  every screen goes back in by itself when the deck is up again.")
        print("  " + DIM_ + "log: " + logp + RST_)
        return 0
    zj = proc.zellij()
    if not zj:
        print("  zellij isn't installed: run install.sh again (it fetches it)")
        return 1
    # Never raises: a zellij wedged enough to need this restart can hang
    # kill-session past its 30 s, and an exception here would leave the
    # watchdog stopped and every screen waiting for a deck that never comes.
    R = lambda *a: proc.run(list(a), timeout=30)

    def procs():
        # /proc directly, not `ps`: it isn't installed everywhere the
        # deck (or its CI) runs, and /proc/PID/stat is already how the
        # parent-chain walk above reads it.
        r = []
        for pid in os.listdir("/proc"):
            if not pid.isdigit(): continue
            try:
                with open("/proc/%s/cmdline" % pid, "rb") as f:
                    args = f.read().replace(b"\0", b" ").strip().decode("utf-8", "replace")
            except OSError:
                continue
            if args: r.append((int(pid), args))
        return r

    if cmd == "restart":
        # Every screen gets kicked out; this tells their `deck` to wait
        # for the new session and go back in (see attach).
        os.makedirs(os.path.dirname(RESTARTING), exist_ok=True)
        open(RESTARTING, "w").close()
    if cmd in ("restart", "down"):
        # The timer first: otherwise it recreates the session mid-cleanup
        # and you end up with two of everything.
        R("systemctl", "--user", "stop", "%s.timer" % sess, "%s.service" % sess)
        import kinds
        screens_ = kinds.all_sessions(prof)       # deck-phone, deck-eink...
        for s_ in [sess] + screens_:
            R(zj, "kill-session", s_)
        poll_until(lambda: not any(session_live(zj, s_) for s_ in [sess] + screens_), 2)
        for s_ in [sess] + screens_:
            R(zj, "delete-session", s_)
        gone = poll_until(lambda: all(session_gone(zj, s_) for s_ in [sess] + screens_), 5)
        # This process and its whole parent chain match the patterns too.
        protect, cur = set(), os.getpid()
        while cur and cur != 1:
            protect.add(cur)
            try:
                cur = ppid_of(open("/proc/%d/stat" % cur).read())
            except Exception:
                break
        import reap
        for sg in (_sig.SIGTERM, _sig.SIGKILL):
            tgt = [pid for s_ in [sess] + screens_ for pid, _a in reap.targets(procs(), s_, protect)]
            for pid in tgt:
                try: os.kill(pid, sg)
                except Exception: pass
            poll_until(lambda: not any(reap.targets(procs(), s_, protect) for s_ in [sess] + screens_), 2)
        left = [t for s_ in [sess] + screens_ for t in reap.targets(procs(), s_, protect)]
        # Proof that the old deck is really gone before a new one starts:
        # otherwise new code on disk runs next to old panes still alive.
        svc = R("systemctl", "--user", "is-active", "%s.service" % sess).stdout.strip()
        problems = reap.down_problems(gone, svc, left, sess)
        import dlog
        if problems:
            print("  the old deck isn't fully down: %s" % (
                "no new one started" if cmd == "restart" else "check it before phosphor up"))
            for p in problems:
                print("    " + p)
            print("  " + DIM_ + "the watchdog stays off. Once they're gone: phosphor %s" % cmd + RST_)
            dlog.event("deck", "%s-stopped" % cmd, "problems=%d leftovers=%d" % (len(problems), len(left)))
            try: os.remove(RESTARTING)
            except OSError: pass
            return 1
        for s_ in screens_:
            kinds.forget(s_)          # a screen's `deck` makes it again when it comes back
        print("  session down%s · leftovers: 0" % (
            (" (and %s)" % ", ".join(screens_)) if screens_ else ""))
        if cmd == "down":
            # the face's web-only tabs go down with the deck, and the face
            # makes none until it's up again (#190); restart leaves them
            deckconf.set_down(sess, True)
            try:
                import webtabs
                ended = webtabs.end_all(sess, zj)
            except Exception as e:
                ended = []
                dlog.event("WEB", "web-tabs-down-failed", str(e)[:80])
            if ended:
                print("  web-only tabs ended: %d" % len(ended))
            dlog.event("deck", "down", "leftovers=0")
            print("  " + DIM_ + "the timer is stopped: phosphor up brings it back" + RST_)
            return 0

    deckconf.set_down(sess, False)            # up again: the face's web-only tabs come back (#190)
    R("systemctl", "--user", "daemon-reload")
    # enabled, so it comes back after a reboot (with linger)
    R("systemctl", "--user", "enable", "%s.service" % sess, "%s.timer" % sess)
    udir = os.path.expanduser("~/.config/systemd/user")
    mounts = [u for u in (os.listdir(udir) if os.path.isdir(udir) else [])
              if u.startswith(("fleet-", "tunnel-", "phosphor-glance", "phosphor-web")) and u.endswith(".service")]
    if mounts:
        R("systemctl", "--user", "enable", "--now", *mounts)
    if "phosphor-web.service" in mounts:      # the face runs the code the deck now runs
        R("systemctl", "--user", "try-restart", "phosphor-web.service")
        try:
            import web                         # and the address opens it, not zellij's client (#150)
            if web.repoint(deckconf.load()[0]):
                print("  browser address: now opens the face")
        except Exception as e:
            import dlog
            dlog.event("WEB", "repoint-failed", str(e)[:60])
    R("systemctl", "--user", "start", "%s.service" % sess)
    # The watchdog right away, not after the wait: a restart cut short from
    # here on (its terminal closed, a kill) leaves the deck up and watched,
    # never up with nothing to bring it back (#197).
    R("systemctl", "--user", "start", "%s.timer" % sess)
    # A loaded or slow machine can take a while to lay the deck out:
    # wait for its tabs, not just for the session's name, up to a minute.
    tabs, t0 = 0, _t.time()
    while _t.time() - t0 < 60:
        if session_live(zj, sess):
            tabs = proc.layout(sess, wait=0).count("    tab name=")
            if tabs: break
        _t.sleep(0.3)
    _t.sleep(2)
    R("systemctl", "--user", "start", "%s.timer" % sess)     # again: it costs nothing, and says it below
    print("  session up: %d tabs · timer: %s"
          % (tabs, R("systemctl", "--user", "is-active", "%s.timer" % sess).stdout.strip()))
    try: os.remove(RESTARTING)
    except OSError: pass
    # A minute with no tab laid out is a deck that didn't come up (or a
    # zellij too busy to say): not a success.
    bad = not tabs
    if bad:
        print("    " + "no tab after a minute   <- phosphor doctor, phosphor logs")
    # Compare with what the layout actually launches (the new-tab menu
    # template aside): a missing pane and a duplicated one both matter.
    try:
        lay = open(os.path.expanduser("~/.config/zellij/layouts/%s.kdl" % sess)).read()
        lay = _re.sub(r"(?s)new_tab_template \{.*?\n    \}\n", "", lay)
    except OSError:
        lay = ""
    for name in ("adjutant", "fleet", "keys", "store", "notes", "mentions", "panel"):
        want = len(_re.findall(r'phosphor" "%s"' % name, lay))
        if not want: continue
        n = panel_count(name, procs())
        note = "" if n == want else ("   <- missing" if n < want else "   <- duplicate")
        if note: bad = True
        print("    %-10s %d%s" % (name, n, note))
    # By name alone, not scoped to sess: on a machine that's also running
    # a real deck (this checkout's own tests, run on the brain, always
    # are) every one of these matches twice and falsely calls it a
    # duplicate. ZELLIJ_SESSION_NAME is the same mark reap.targets() uses.
    import reap
    mark = ("ZELLIJ_SESSION_NAME=%s" % sess).encode()
    for name in ("matterhorn", "yazi", "btop", "ctop", "gping"):
        n = sum(1 for pid, a in procs()
                if os.path.basename(a.split()[0]) == name and mark in reap.env_of(pid))
        if n > 1:
            bad = True; print("    %-10s %d   <- duplicate" % (name, n))
    import dlog
    dlog.event("deck", cmd, "tabs=%d bad=%s" % (tabs, bad))
    if not os.environ.get("ZELLIJ"):
        print("  " + DIM_ + "get in: " + RST_ + ((prof or {}).get("deck") or {}).get("command", "deck"))
    return 1 if bad else 0

def _refused():
    """One line in deck.log per attach refused for no terminal: when, and
    from what (ssh or this machine, the parent's program name), never an
    address or a host -- deck.log stays safe to paste into an issue. A loop
    that outlived its screen shows up there as a line every few seconds
    (`phosphor logs attach`); stats doesn't count these (#96)."""
    import dlog
    try:
        parent = open("/proc/%d/comm" % os.getppid()).read().strip()
    except OSError:
        parent = "?"
    dlog.event("ATTACH", "no-tty", "via=%s parent=%s" % (
        "ssh" if os.environ.get("SSH_CONNECTION") else "local", parent))


def attach(argv):
    if os.environ.get("ZELLIJ"):
        print("  you're already inside a zellij session (the deck?): no need to attach")
        return 1
    # No terminal (`ssh brain deck` without -t, or a screen's reconnect loop
    # whose window is gone): zellij can't show anything there, and each try
    # still reaches the live session and makes every screen on it flicker.
    # Exit 0, so an older screen's loop (`ssh ... && break`) stops for good.
    if not sys.stdin.isatty():
        print("  no terminal here: the deck needs one (ssh -t)")
        _refused()
        return 0
    import kinds
    prof, _ = load_profile()
    sess = ((prof or {}).get("deck") or {}).get("session", "deck")
    # `deck --screen phone`: a kind with a [screens.phone] block gets its
    # own session (see lib/kinds.py); any other kind, the deck's.
    kind = kinds.arg(argv)[0]
    if kind not in kinds.kinds(prof):
        kind = ""
    target = kinds.session(prof, kind) if kind else sess
    zj = proc.zellij()
    if not zj:
        print("  zellij isn't installed: run install.sh again (it fetches it)")
        return 1
    # First time in: thirty seconds of orientation, then never again.
    mark = os.path.expanduser("~/.local/share/phosphor/.welcomed")
    if os.path.exists(mark):
        import panel, splash
        panel.mark("returned")
        splash.show(prof)
        import away
        away.show(prof)
    elif sys.stdin.isatty():
        import welcome
        for l in welcome.lines(prof): print(l)
        try: input(welcome.PROMPT)
        except (EOFError, KeyboardInterrupt): print(); return 1
        os.makedirs(os.path.dirname(mark), exist_ok=True); open(mark, "w").close()
    import subprocess as _sp, time as _t
    # Terminals name the tab after the foreground program (Konsole: %n),
    # and that's this process: python3. Call it what you typed instead.
    word = ((prof or {}).get("deck") or {}).get("command", "deck")
    try:
        import ctypes
        ctypes.CDLL(None).prctl(15, word.encode()[:15], 0, 0, 0)     # PR_SET_NAME
    except Exception:
        pass
    if sys.stdout.isatty():
        sys.stdout.write("\x1b]0;%s\x07" % word); sys.stdout.flush()
    def restarting():
        try: return _t.time() - os.path.getmtime(RESTARTING) < 180
        except OSError: return False
    # Right after boot, `phosphor up` or the watchdog, the session may
    # not exist yet: wait for it instead of zellij's "No session found".
    if not session_live(zj, sess) and proc.run(
            ["systemctl", "--user", "is-active", "-q", "%s.service" % sess, "%s.timer" % sess], timeout=30).returncode == 0:
        print("  the deck is starting...")
        # gone with the watchdog on (zellij crashed, #199): start it now, not
        # at deck.timer's next tick, up to a minute away. deck-up.sh leaves a
        # live session alone; a restart starts it itself.
        if not restarting():
            proc.run(["systemctl", "--user", "start", "--no-block", "%s.service" % sess], timeout=15)
        poll_until(lambda: session_live(zj, sess), 90)
    # Still not up: say why and offer the fixes (lib/rescue.py), instead
    # of zellij's "No session found" and an ssh from somewhere else.
    def rescued():
        if session_live(zj, sess):
            return True
        import rescue
        return rescue.screen(zj, sess, prof, lambda: session_live(zj, sess))
    if not rescued():
        return 1
    def screen_up():
        """A kind's session comes with the deck: made the first time
        that screen comes in (and again after a restart took it down),
        only while the deck itself is up."""
        if not kind or session_live(zj, target) or not session_live(zj, sess):
            return
        if not kinds.create(zj, prof, kind):
            print("  couldn't make the %s session: phosphor gen, then deck again" % kind)
            return
        poll_until(lambda: session_live(zj, target), 15)
    # Leaving is the last time you saw it (lib/away.py): on a detach, and
    # on a dropped link too, which comes as a hangup.
    import away, signal
    def hangup(*_):
        away.saw()
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGHUP)
    if os.path.exists(mark):
        signal.signal(signal.SIGHUP, hangup)
    back, drops = False, 0             # back: this attach follows a restart
    while True:
        screen_up()
        since = zlog_size() if back else None
        rc = _sp.call([zj, "attach", target])
        if not restarting():
            # A new deck draws a lot at once, and zellij drops a screen
            # that can't keep up; that client exits 0 just as a detach
            # does, so only its goodbye in zellij's log tells (#107).
            if back and drops < 2 and dropped(target, since):
                drops += 1
                print("\n  zellij dropped this screen as too slow: going back in...")
                continue
            # The new deck can be listed a moment before zellij's own
            # attach finds it: exit 1, "No session with the name ... found"
            # (#136). Wait for it again instead of leaving.
            if back and rc != 0 and drops < 2:
                drops += 1
                print("\n  the new deck isn't ready for this screen yet: going back in...")
                poll_until(lambda: session_live(zj, sess), 30)
                _t.sleep(1)
                continue
            if os.path.exists(mark):
                away.saw()
            return rc
        # kicked out by `phosphor restart`: wait for the new deck, go back in
        print("\n  the deck is restarting: you'll be back in by yourself...")
        if not poll_until(lambda: session_live(zj, sess) and not restarting(), 180) and not rescued():
            return 1
        back = True
