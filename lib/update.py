"""phosphor update - bring in a newer version and apply it.

Three steps people forget: get the code, run the installer (new binaries,
the deck command, completion), restart the deck so the panes stop running
the code they started with.

    phosphor update              git pull if this is a clone, then install
    phosphor update FOLDER       take the code from a folder you copied
                                 (remembered: next time plain `update` goes back there)
    phosphor update --no-restart
    phosphor update --full       always a real restart -- skip hotswap's own judgement
    phosphor update --channel nightly   follow dev: what's done, not yet released
    phosphor update --channel stable    back to releases

Nothing of yours is touched: the profile, the notes and the fleet stay.

After the pull the new code's own update takes over (handover()): it
runs the installer, then refresh() brings the running deck up to it
without a restart when it can (#192): `phosphor apply`'s plan for what
gen writes differently, then lib/hotswap.py for the processes that still
run an old copy of a changed file. A real `phosphor restart` only when
zellij itself must reread something. `--full` skips the judgement call and
always restarts.
"""
import json, os, shlex, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import *
import deckconf, proc
import hotswap, time

BEGAN = time.time()                         # when this update began (see refresh)

# A copy has no .git: this file says which folder it came from, so a plain
# `phosphor update` (and the version check) can go back there.
SOURCE = os.path.join(REPO, ".phosphor-source")

def remembered():
    try:
        return json.load(open(SOURCE)).get("src")
    except (OSError, ValueError):
        return None

def remember(src):
    commit = proc.run(["git", "-C", src, "rev-parse", "HEAD"]).stdout.strip() \
        if os.path.isdir(os.path.join(src, ".git")) else ""
    json.dump({"src": src, "commit": commit}, open(SOURCE, "w"))

def is_clone(d):
    # a worktree's .git is a file, not a folder
    return bool(d) and os.path.exists(os.path.join(d, ".git"))

PULL_TIMEOUT = int(os.environ.get("PHOSPHOR_PULL_TIMEOUT", "120"))

def pull(where):
    """git pull --ff-only in the open: git's own output and any prompt it needs
    (a passphrase, a credential) reach the terminal, and a pull that never
    finishes (a dead network, a credential helper waiting on a window nobody
    sees) stops with a message instead of hanging silently."""
    print("  " + DIM + "git pull   " + where + RST, flush=True)
    p = subprocess.Popen(["git", "-C", where, "pull", "--ff-only"])
    try:
        rc = p.wait(timeout=PULL_TIMEOUT)
    except subprocess.TimeoutExpired:
        # git's own children (ssh, a credential helper) outlive a plain kill of
        # git and keep its output open: take the whole tree down. Not a new
        # process group: git has to keep the terminal to ask for a passphrase.
        import screens
        for pid in reversed(screens.descendants(p.pid)):
            try:
                os.kill(pid, 9)
            except OSError:
                pass
        p.wait()
        print(row(BAD, "git pull", "no answer in %ds" % PULL_TIMEOUT,
                  note="try it by hand: git -C %s pull" % where))
        return False
    return rc == 0

def from_git():
    if not is_clone(REPO):
        return None
    before = proc.run(["git", "-C", REPO, "rev-parse", "--short", "HEAD"]).stdout.strip()
    if not pull(REPO):
        print(row(BAD, "git pull", "failed", note="nothing was installed")); return False
    after = proc.run(["git", "-C", REPO, "rev-parse", "--short", "HEAD"]).stdout.strip()
    print(row(OK, "git pull", ("%s → %s" % (before, after)) if before != after else "already up to date (%s)" % after))
    return True

TARBALL = os.path.join(REPO, ".phosphor-tarball")

def from_tarball():
    """Installed by downloading (no git on the machine): install.sh, which
    runs next, downloads the newer copy over this one. None if it wasn't."""
    if not os.path.isfile(TARBALL):
        return None
    print(row(OK, "download", "the installer brings the newest copy", note="no git: a tarball"))
    return True

def from_folder(src):
    src = os.path.abspath(os.path.expanduser(src))
    if not os.path.isfile(os.path.join(src, "phosphor")):
        print(row(BAD, src, "no phosphor there")); return False
    if shutil.which("rsync"):
        r = proc.run(["rsync", "-a", "--delete", "--exclude", ".git", "--exclude", ".phosphor-source",
                      src + "/", REPO + "/"])
    else:
        # tar, not cp -r: cp would carry the source's .git into the install
        r = proc.run("cd %s && tar --exclude=.git -cf - . | (cd %s && tar -xf -)"
                     % (shlex.quote(src), shlex.quote(REPO)))
    print(row(OK if r.returncode == 0 else BAD, "code", "%s → %s" % (src, REPO)))
    if r.returncode == 0:
        remember(src)
    return r.returncode == 0

CHANNELS = {"nightly": "dev", "dev": "dev", "stable": "main", "main": "main"}

def switch_channel(d, name):
    """Point the clone d at a channel's branch. True when it's there."""
    b = CHANNELS.get(name)
    if not b:
        print(row(BAD, "channel", name or "?", note="stable or nightly")); return False
    remotes = proc.run(["git", "-C", d, "remote"]).stdout.split()
    rem = "origin" if "origin" in remotes else (remotes[0] if remotes else "origin")
    proc.run(["git", "-C", d, "fetch", "-q", rem])
    have = proc.run(["git", "-C", d, "rev-parse", "--verify", "-q", b]).returncode == 0
    r = proc.run(["git", "-C", d, "switch", b] if have else
            ["git", "-C", d, "switch", "-c", b, "--track", "%s/%s" % (rem, b)])
    ok = r.returncode == 0
    print(row(OK if ok else BAD, "channel", "%s (%s)" % ("nightly" if b == "dev" else "stable", b),
              note="" if ok else ((r.stderr.strip().splitlines() or ["failed"])[-1][:50])))
    return ok

def main():
    argv = sys.argv[1:]
    chan = None
    if "--channel" in argv:
        i = argv.index("--channel")
        chan = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
    a = [x for x in argv if not x.startswith("-")]
    restart = "--no-restart" not in argv
    full = "--full" in argv
    if os.environ.get("PHOSPHOR_UPDATE_PULLED"):
        return installed(restart, full)     # the code came in: this is the new one
    print()
    print(BLOOM + "  phosphor update" + RST + DIM + "   " + REPO + RST)
    if chan is not None:
        d = REPO if is_clone(REPO) else remembered()
        if not is_clone(d):
            print(row(BAD, "channel", "needs a git clone", note="or a copy that remembers one"))
            return 1
        if not switch_channel(d, chan):
            return 1
    src = a[0] if a else None
    if src and os.path.realpath(os.path.expanduser(src)) == os.path.realpath(REPO):
        src = None                          # the installed copy itself: a plain update
    if not src and not is_clone(REPO) and remembered():
        src = remembered()                  # a copy: back to the folder it came from
        if is_clone(src):
            ok = pull(src)
            print(row(OK if ok else WARN, "git pull", src,
                      note="" if ok else "failed: installing what's there"))
    ok = from_folder(src) if src else from_git()
    if ok is None:
        ok = from_tarball()
    if ok is None:
        print(row(BAD, "no source", "this isn't a git clone: phosphor update FOLDER"))
        return 1
    if not ok:
        return 1
    # the rest is the new code's to do: the version just pulled decides what
    # to refresh and how, not this process's copy of it from before the pull
    handover([x for x in argv if x in ("--full", "--no-restart")])
    # it didn't: go on here, with the modules this process loaded read again (a
    # new version.py that needs a new deckconf function would fail half way)
    import importlib, version
    importlib.reload(deckconf)
    importlib.reload(version)
    return installed(restart, full)


def handover_cmd(flags):
    """The new code's `phosphor update`, told the code is in (and when this
    update began: a process younger than that runs the new code already)."""
    return ([sys.executable, os.path.join(REPO, "phosphor"), "update"] + flags,
            dict(os.environ, PHOSPHOR_UPDATE_PULLED=repr(BEGAN)))


def handover(flags):
    """Become the new code's update. Returns only if that couldn't start."""
    argv, env = handover_cmd(flags)
    try:
        os.execve(argv[0], argv, env)
    except OSError:
        pass


def installed(restart, full):
    """After the code came in: run the installer, then bring the running deck
    up to it (refresh(), or a real restart)."""
    import version
    version.forget()
    # update's own judgement needs gen's files before and after: apply runs gen
    gen_later = restart and not full and deckconf.load()[0] is not None
    inst = os.path.join(REPO, "install.sh")
    if os.path.exists(inst):
        # the installer is idempotent: it only fetches what's missing
        env = dict(os.environ, PHOSPHOR_NO_WIZARD="1", PHOSPHOR_DEST=REPO)
        env.pop("PHOSPHOR_UPDATE_PULLED", None)
        if gen_later:
            env["PHOSPHOR_NO_GEN"] = "1"
        r = subprocess.run(["sh", inst], env=env)
        if r.returncode != 0:
            # a half-done install is no base to restart the deck on: the panes keep the old code
            print(row(BAD, "install", "failed (exit %d)" % r.returncode, note="the deck wasn't touched"))
            return 1
    offer_migrate()
    if restart:
        print()
        if refresh(full):
            if gen_later:                   # a real restart starts from gen's files: write them first
                subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "gen"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # unattended updates need to know: a restart that stopped short
            # (old deck not fully down, a missing pane) fails the update too
            rc = subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "restart"]).returncode
            if rc != 0:
                print(row(BAD, "restart", "didn't finish cleanly", note="see above; phosphor logs"))
            return rc
    else:
        print("  " + DIM + "the panes keep the old code until: phosphor restart" + RST)
    return 0


def offer_migrate():
    """gen never rewrites a profile, so a shape this update changed reaches
    an older profile only through phosphor migrate, and a new default the
    profile lacks only as its offer: say so once per update. Only a hint,
    the profile isn't touched."""
    try:
        import migrate
        todo, offs = migrate.pending(), migrate.offered()
    except Exception:
        return
    if todo:
        print()
        print(row(WARN, "profile", "%d change%s to bring it up to date" % (len(todo), "" if len(todo) == 1 else "s"),
                  note="phosphor migrate (P in the DECK tab) shows them first"))
    if offs:
        if not todo:
            print()
        for what in offs:
            print(row(OK, "new", what, note="phosphor migrate (P): take it or decline"))


def refresh(full):
    """Bring the running deck up to the new code without a restart when it
    can (#192), or say a real restart is needed: returns True then (--full,
    no record of the code the deck started with, something unexpected:
    never a silent skip of the restart on a surprise).

    1. what gen writes differently: `phosphor apply`'s plan (a changed tab
       layout reloads that tab; config.kdl's options, the bars, the deck's
       unit, how the session starts: its restart, without asking: an update
       restarts when it must).
    2. the code: each process that still runs an old copy of a changed file
       gets a fresh one (lib/hotswap.py): a deck tool's pane in place, the
       web face's or glance's unit with systemctl. What changed is measured
       against the code each session started with (hotswap's record), not
       the disk when this update began: on a dev clone the deck runs from,
       the commits are on disk long before the pull."""
    if full:
        return True
    import kinds
    prof = deckconf.load()[0]
    session = ((prof or {}).get("deck") or {}).get("session", "deck")
    base = hotswap.baseline(session)
    if base is None:
        print(row(WARN, "hotswap", "skipped", note="no record of the code the deck started with"))
        return True
    if prof is not None:
        import apply
        res = {}
        try:
            apply.run([], restart_ok=True, result=res)
        except Exception as e:
            print(row(WARN, "apply", "stopped", note="unexpected: %s" % str(e)[:60]))
            return True
        if res.get("restarted"):
            return False                  # every pane is new: nothing left to refresh
    print("\n" + rule("code"))
    since = float(os.environ.get("PHOSPHOR_UPDATE_PULLED") or BEGAN)
    now = hotswap.snapshot()
    swapped, kept, behind, done = [], [], [], []
    # the deck's own session, then any kind of screen's (deck-phone...) that's up
    for s in [session] + kinds.all_sessions(prof):
        try:
            got = hotswap.apply(s, hotswap.baseline(s) or base, now, since)
        except Exception as e:
            print(row(WARN, "hotswap", "skipped", note="unexpected: %s" % str(e)[:60]))
            return True
        swapped += [(s, x) for x in got["swapped"]]
        kept += [(s, x) for x in got["kept"]]
        behind += [(s, x) for x in got.get("behind", [])]
        done.append(s)
    try:
        units = hotswap.apply_units(base, now, since)
    except Exception as e:
        units = []
        print(row(WARN, "units", "not checked", note="unexpected: %s" % str(e)[:60]))
    for s in done:                          # their panes run this code now
        try:
            hotswap.record(s, now)
        except OSError:
            pass
    where = lambda s: "" if s == session else " (%s)" % s
    for s, (pid, tool, files) in swapped:
        print(row(OK, tool or "pane", "refreshed in place%s" % where(s), note=hotswap.short(files)))
    for s, (pid, tool, files) in kept:
        print(row(WARN, tool or "pane", "keeps the old code%s" % where(s),
                  note="it holds something: Alt-r, r gives it the new one"))
    for s, (pid, tool, files) in behind:
        print(row(WARN, tool or "pane", "keeps the old code%s" % where(s),
                  note="behind a zoomed pane: unzoom, then Alt-r, r"))
    for unit, files, ok in units:
        print(row(OK if ok else WARN, unit, "restarted" if ok else "didn't restart", note=hotswap.short(files)))
    if not (swapped or kept or behind or units):
        print(row(OK, "code", "nothing runs an old copy", note="no restart needed"))
    else:
        print(row(OK, "the deck", "not restarted", note="nothing zellij reads changed"))
    return False

if __name__ == "__main__":
    sys.exit(main() or 0)
