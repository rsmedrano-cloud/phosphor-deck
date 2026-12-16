#!/usr/bin/env python3
"""Channels: `phosphor update --channel nightly` follows dev, `stable` goes
back to main, and a clone that never had dev gets it from the remote.

    python3 tests/update-check.py

A scratch remote with main and dev, and a clone of it; no network. Needs git
(CI runs it in the install job, whose image has it).
"""
import os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

if not shutil.which("git"):
    print("no git here: skipped"); sys.exit(0)
import contextlib, io, update
def switch(d, name):
    with contextlib.redirect_stdout(io.StringIO()):
        return update.switch_channel(d, name)

fails = []
def need(what, ok):
    if not ok: fails.append(what)

d = tempfile.mkdtemp(prefix="update-check-")
env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.org", GIT_CONFIG_GLOBAL="/dev/null")
os.environ.update(env)
def git(*a, cwd=None):
    return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, env=env)

src, remote, clone = (os.path.join(d, x) for x in ("src", "remote.git", "clone"))
git("init", "-q", "-b", "main", src)
open(os.path.join(src, "VERSION"), "w").write("0.1.0\n")
git("add", "-A", cwd=src); git("commit", "-q", "-m", "0.1.0", cwd=src)
git("switch", "-q", "-c", "dev", cwd=src)
open(os.path.join(src, "VERSION"), "w").write("0.1.1-dev\n")
git("commit", "-qam", "dev work", cwd=src)
git("clone", "-q", "--bare", src, remote)
git("clone", "-q", "-b", "main", remote, clone)

branch = lambda: git("rev-parse", "--abbrev-ref", "HEAD", cwd=clone).stdout.strip()
version = lambda: open(os.path.join(clone, "VERSION")).read().strip()

need("starts on stable", branch() == "main")
need("nightly: a clone without dev gets it", switch(clone, "nightly") and branch() == "dev")
need("nightly brings dev's code", version() == "0.1.1-dev")
need("stable goes back to main", switch(clone, "stable") and branch() == "main" and version() == "0.1.0")
need("nightly again, dev already there", switch(clone, "nightly") and branch() == "dev")
need("an unknown channel is refused", not switch(clone, "beta") and branch() == "dev")

# a pull whose remote never answers (a dead link, a credential helper waiting
# on a window nobody sees) stops at the timeout instead of hanging update
import time
hung = os.path.join(d, "hung")
git("clone", "-q", remote, hung)
git("remote", "set-url", "origin", "ssh://nowhere.invalid/x.git", cwd=hung)
os.environ["GIT_SSH_COMMAND"] = "sleep 30 </dev/null >/dev/null 2>&1 #"
update.PULL_TIMEOUT = 2
t0 = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    ok = update.pull(hung)
need("a hung pull fails instead of hanging", not ok and time.time() - t0 < 10)
del os.environ["GIT_SSH_COMMAND"]
with contextlib.redirect_stdout(io.StringIO()):
    need("a pull that works still works", update.pull(clone))

shutil.rmtree(d, ignore_errors=True)

# refresh(): the restart-or-refresh decision `phosphor update` makes after
# a pull. apply, hotswap and deckconf.load() are patched -- this is only the
# control flow, not hotswap's own judgement (tests/hotswap-check.py covers
# that against the real lib/ directory).
import update, apply as applymod
real_apply, real_load = update.hotswap.apply, update.deckconf.load
real_base, real_record = update.hotswap.baseline, update.hotswap.record
real_units, real_run = update.hotswap.apply_units, applymod.run
NONE = {"swapped": [], "kept": []}

def reset():
    update.hotswap.apply = real_apply
    update.deckconf.load = real_load
    update.hotswap.baseline, update.hotswap.record = real_base, real_record
    update.hotswap.apply_units, applymod.run = real_units, real_run

def quiet(full):
    with contextlib.redirect_stdout(io.StringIO()):
        return update.refresh(full)

try:
    reset()
    update.deckconf.load = lambda: ({"deck": {"session": "deck"}}, "")
    update.hotswap.baseline = lambda session: {}
    update.hotswap.record = lambda *a: None
    update.hotswap.apply_units = lambda *a: []
    applied = []
    applymod.run = lambda argv, restart_ok=False, result=None: applied.append(restart_ok)

    update.hotswap.apply = lambda *a: {"swapped": [(3, "fleet", ["lib/checks.py"])], "kept": []}
    need("a swap means no restart is needed", quiet(False) is False)
    need("apply judged what gen writes first, its restart without asking", applied == [True])

    update.hotswap.apply = lambda *a: NONE
    need("nothing runs an old copy: no restart needed", quiet(False) is False)

    calls = []
    def restarted(argv, restart_ok=False, result=None):
        result["restarted"] = True
    applymod.run = restarted
    update.hotswap.apply = lambda *a: calls.append(a) or NONE
    need("apply restarted the deck: done, nothing left to swap", quiet(False) is False and calls == [])
    applymod.run = lambda argv, restart_ok=False, result=None: None

    need("--full skips the judgement entirely", quiet(True) is True)
    need("--full never even calls hotswap.apply", calls == [])

    update.hotswap.baseline = lambda session: None
    need("a deck with no record of the code it started with gets a real restart", quiet(False) is True)
    update.hotswap.baseline = lambda session: {}

    def raising(*a, **k):
        raise RuntimeError("zellij isn't installed here")
    update.hotswap.apply = raising
    need("an unexpected error still falls back to a real restart, never crashes update",
         quiet(False) is True)
    update.hotswap.apply = lambda *a: NONE
    applymod.run = raising
    need("apply stopping short falls back to a real restart too", quiet(False) is True)
finally:
    reset()

# handover: after the pull, the rest is the new code's (#192): it runs
# `phosphor update` again, told the code is in and since when.
argv, env = update.handover_cmd(["--full"])
need("the new code's own update, the flags kept",
     argv[1:] == [os.path.join(update.REPO, "phosphor"), "update", "--full"])
need("told the code is in, and since when", float(env["PHOSPHOR_UPDATE_PULLED"]) == update.BEGAN)

# offer_migrate() (the old two-pane DECK tab is a migrate step now): tests/migrate-check.py

# main(): its exit status is the whole answer for an unattended update. A
# failed install never restarts the deck; a restart that stopped short (the
# old deck not fully down, see tests/down-gate-check.py) fails the update.
repo = tempfile.mkdtemp(prefix="update-main-")
real = (update.REPO, update.from_git, update.refresh, update.hotswap.snapshot, os.environ.get("HOME"),
        update.handover)
update.handover = lambda flags: None         # the exec couldn't start: this process goes on
try:
    os.environ["HOME"] = repo                  # version.forget() drops a cache under it
    open(os.path.join(repo, "install.sh"), "w").write('exit "${FAKE_INSTALL_RC:-0}"\n')
    open(os.path.join(repo, "phosphor"), "w").write(
        'import os, sys\nopen(os.environ["FAKE_LOG"], "a").write(" ".join(sys.argv[1:]) + "\\n")\n'
        'sys.exit(int(os.environ.get("FAKE_RESTART_RC", "0")))\n')
    log = os.path.join(repo, "log")
    os.environ["FAKE_LOG"] = log
    update.REPO, update.from_git = repo, lambda: True
    update.refresh = lambda full: True       # a real restart is needed
    update.hotswap.snapshot = lambda: {}
    def main(install_rc, restart_rc):
        os.environ["FAKE_INSTALL_RC"], os.environ["FAKE_RESTART_RC"] = str(install_rc), str(restart_rc)
        try: os.remove(log)
        except OSError: pass
        argv, sys.argv = sys.argv, ["phosphor-update"]
        try: rc = update.main()
        finally: sys.argv = argv
        return rc, os.path.exists(log) and "restart" in open(log).read()
    rc, restarted = main(0, 0)
    need("install and restart fine: exit 0", rc == 0 and restarted)
    rc, restarted = main(0, 1)
    need("a restart that stopped short fails the update", rc == 1 and restarted)
    rc, restarted = main(1, 0)
    need("a failed install fails the update and never restarts the deck", rc == 1 and not restarted)
finally:
    update.REPO, update.from_git, update.refresh, update.hotswap.snapshot, home, update.handover = real
    if home is not None: os.environ["HOME"] = home
    shutil.rmtree(repo, ignore_errors=True)

# installed from the tarball (no git): update hands the download to install.sh
tb = tempfile.mkdtemp()
real_tb = update.TARBALL
update.TARBALL = os.path.join(tb, ".phosphor-tarball")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        need("not a tarball install: from_tarball says so (None)", update.from_tarball() is None)
        open(update.TARBALL, "w").write("https://example.org/main.tar.gz\n")
        need("a tarball install: update goes on, the installer downloads", update.from_tarball() is True)
finally:
    update.TARBALL = real_tb
    shutil.rmtree(tb, ignore_errors=True)

if fails:
    print("failed: " + "; ".join(fails)); sys.exit(1)
print("ok")
