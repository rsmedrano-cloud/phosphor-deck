#!/usr/bin/env python3
"""A shell or ssh pane comes back where it was after a restart (#193).

Under a pty, as a pane would run it: a shell cd's somewhere and starts an
assistant (a stub `claude`); the pane is hung up the way a restart ends it;
the next start is in that folder, with `claude --continue` and the flags it
had, the typed prompt left out. The same through a stub `ssh` that runs the
remote command here, the way sshd hands it to a login shell. And gen gives
each shell and ssh pane of a tab its own --place.

    python3 tests/place-check.py
"""
import os, pty, select, shutil, signal, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
os.environ["PHOSPHOR_PLACE_EVERY"] = "0.3"     # place.script() reads it here, where wrap() runs
import place

fails = []
def check(what, ok):
    if not ok: fails.append(what)

tmp = tempfile.mkdtemp(prefix="place-check-")
home, bin_ = os.path.join(tmp, "home"), os.path.join(tmp, "bin")
work = os.path.join(home, "work", "deep")
for d in (home, bin_, work): os.makedirs(d)
log = os.path.join(tmp, "claude.log")
BASH = shutil.which("bash") or "/bin/sh"

def stub(name, body):
    p = os.path.join(bin_, name)
    with open(p, "w") as f: f.write("#!/bin/sh\n" + body)
    os.chmod(p, 0o755)

# claude notes where and how it started; resumed, it ends at once
# (in Python: its cmdline is `python3 .../claude ...`, as npm's node ones are)
with open(os.path.join(bin_, "claude"), "w") as f:
    # this python by its path: the test's PATH may not reach the one env
    # would find (CI's image keeps it in /usr/local/bin, #203)
    f.write("#!%s\nimport os, sys, time\n" % sys.executable +
            "open(%r, 'a').write(os.getcwd() + '|' + ' '.join(sys.argv[1:]) + '\\n')\n"
            "'--continue' in sys.argv or time.sleep(300)\n" % log)
os.chmod(os.path.join(bin_, "claude"), 0o755)
# ssh -t HOST CMD: CMD through a login shell, as sshd does
stub("ssh", 'shift 2; exec /bin/sh -c "$1"\n')
# the login shell, without /etc/profile (it resets PATH, losing the stubs)
stub("lsh", 'exec %s --noprofile --norc "$@"\n' % BASH)
LSH = os.path.join(bin_, "lsh")

env = dict(os.environ, HOME=home, PATH=bin_ + ":/usr/bin:/bin", SHELL=LSH, PS1="$ ",
           PHOSPHOR_PLACE_EVERY="0.3", ZELLIJ_SESSION_NAME="probe", TERM="dumb")
env.pop("BASH_ENV", None); env.pop("ENV", None)

def start(argv, leader):
    """argv in a pty of its own. leader: argv is the session leader (sshd's
    shell); otherwise a parent holds the pty, as `phosphor run` does."""
    if not leader:
        argv = [sys.executable, "-c", "import subprocess,sys; sys.exit(subprocess.call(sys.argv[1:]))"] + argv
    pid, fd = pty.fork()
    if pid == 0:
        # a hangup ends it as it would a pane, even when this test runs
        # under nohup or tests/audit.py, which ignore SIGHUP (#203)
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        os.chdir(home)
        os.execvpe(argv[0], argv, env)
    return pid, fd

def drain(fd, secs):
    end, out = time.time() + secs, b""
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            try: out += os.read(fd, 4096)
            except OSError: break
    return out

def ours(sid):
    """Every pid of that pty's session: the test's own, nothing else."""
    r = []
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            st = open("/proc/%s/stat" % p).read()
            # after the name: state ppid pgrp session tty_nr... (#203: [4] was tty_nr)
            if int(st.rsplit(")", 1)[1].split()[3]) == sid: r.append(int(p))
        except (OSError, ValueError, IndexError):
            pass
    return r

def hangup(pid, fd):
    """What a restart does to a pane: its terminal goes away."""
    os.close(fd)
    try: os.waitpid(pid, 0)
    except ChildProcessError: pass
    time.sleep(1.2)                       # the note loop's last ticks, if any
    for p in ours(pid):                   # anything that outlived the hangup
        try: os.kill(p, signal.SIGKILL)
        except OSError: pass

def until(fd, cond, secs=15):
    """Drain the pty until cond() holds or secs pass, not a fixed guess."""
    end = time.time() + secs
    while time.time() < end and not cond():
        drain(fd, 0.3)
    return cond()

def note(k):
    try: return open(os.path.join(home, ".cache/phosphor/place", k)).read().split("\n")
    except OSError: return []

def calls():
    try: return open(log).read().split("\n")[:-1]
    except OSError: return []

def scenario(label, argv, leader, k):
    if os.path.exists(log): os.remove(log)
    pid, fd = start(argv, leader)
    drain(fd, 1.0)
    os.write(fd, b"cd %s\n" % work.encode())
    until(fd, lambda: note(k)[:1] == [work])
    check("%s: the folder is noted (%s)" % (label, note(k)), note(k)[:1] == [work])
    os.write(fd, b"claude --dangerously-skip-permissions 'fix the bug'\n")
    until(fd, lambda: note(k)[2:3] == [os.path.join(bin_, "claude")])
    n = note(k)
    check("%s: the assistant is noted (%s)" % (label, n),
          n[:1] == [work] and n[2:3] == [os.path.join(bin_, "claude")]
          and n[3:5] == ["--dangerously-skip-permissions", "fix the bug"])
    hangup(pid, fd)
    check("%s: the hangup kept the note (%s)" % (label, note(k)), note(k) == n)

    pid, fd = start(argv, leader)
    until(fd, lambda: calls()[-1:] == ["%s|--dangerously-skip-permissions --continue" % work])
    c = calls()
    check("%s: back in the folder with --continue, the prompt left out (%s)" % (label, c),
          c[-1:] == ["%s|--dangerously-skip-permissions --continue" % work])
    out = os.path.join(tmp, "pwd-" + label)
    os.write(fd, ("pwd > %s\n" % out).encode())
    until(fd, lambda: os.path.exists(out) and open(out).read().endswith("\n"))
    until(fd, lambda: note(k)[:2] == [work, ""], 10)
    try: here = open(out).read().strip()
    except OSError: here = None
    check("%s: the shell after it is there too (%s)" % (label, here), here == work)
    check("%s: and the note says the shell is at its prompt (%s)" % (label, note(k)), note(k)[:2] == [work, ""])
    hangup(pid, fd)

    before = len(calls())
    pid, fd = start(argv, leader)       # nothing to resume now: no claude
    drain(fd, 1.0)
    check("%s: a shell left at its prompt comes back without the assistant" % label, len(calls()) == before)
    hangup(pid, fd)

try:
    scenario("local", place.wrap([LSH, "-l"], "SHELL.0", "probe"), False, "probe.SHELL.0")
    scenario("ssh", place.wrap(["ssh", "-t", "db-box"], "DB.0", "probe"), True, "probe.DB.0")

    # what isn't a bare shell or a bare ssh is left alone
    check("a command pane isn't wrapped", place.wrap(["/usr/bin/htop"], "X.0") == ["/usr/bin/htop"])
    check("an ssh with its own command isn't wrapped",
          place.wrap(["ssh", "-t", "db-box", "top"], "X.0") == ["ssh", "-t", "db-box", "top"])
    remote = place.wrap(["ssh", "-t", "db-box"], "X.0")[-1]
    check("the remote command has no quote or ! a login shell would read",
          remote.count("'") == 2 and "!" not in remote and "\n" not in remote)

    # gen: TAB.N per shell/ssh pane, none in the new-tab template
    import gen
    ctx = gen.Ctx({"deck": {}, "hosts": [{"name": "db-box"}]})
    kdl = gen.tab_body({"name": "OPS", "panes": [{"ssh": "db-box"}, {"cmd": "htop"}, {}]}, ctx, 4)
    check("gen: the ssh pane is OPS.0", '"--place" "OPS.0"' in kdl)
    check("gen: the shell after a command pane is OPS.1", '"--place" "OPS.1"' in kdl)
    kdl = gen.tab_body({"name": "TOP", "panes": [{"cmd": "htop"}]}, ctx, 4)
    check("gen: a command pane gets no --place", "--place" not in kdl)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print("place-check FAILED:\n  " + "\n  ".join(fails)); sys.exit(1)
print("place-check ok")
