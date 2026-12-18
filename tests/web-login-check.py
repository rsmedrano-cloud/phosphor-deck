#!/usr/bin/env python3
"""A browser that logged in once stays in across restarts, and revoking its
token locks it out (#144). And every menu choice answers a tap as well as a
key, so tokens are made and revoked from the deck with one click.

    python3 tests/web-login-check.py

Against a throwaway zellij web server (its own HOME, socket dir and port;
the only process it stops is the one it started):
- zellij's login keeps a session 5 minutes without "Remember me" and weeks
  with it: what web.md and `phosphor web token` tell people to tick.
- with Remember me, the browser's cookie still works after the web server
  is stopped and started again.
- `phosphor web tokens --json` lists the token (its name, never the secret);
  `phosphor web revoke NAME` revokes it and the cookie gets 401; an unknown
  name is refused.
- form.choice in a terminal: a click on an option answers with its key, a
  click on the prompt goes back, a key still works.
Needs zellij with web support; without it, it says so and passes.
"""
import json, os, pty, re, select, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, time
import urllib.request, urllib.error
from datetime import datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
fails = []

def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)
    return ok

Z = shutil.which("zellij")
if not Z or "--create-token" not in subprocess.run([Z, "web", "--help"], capture_output=True, text=True).stdout:
    print("web-login-check: no zellij with web support here, skipped")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="phosphor-weblogin-")
home = os.path.join(tmp, "home")
os.makedirs(os.path.join(home, ".config", "zellij"))
os.makedirs(os.path.join(tmp, "sock")); os.makedirs(os.path.join(tmp, "run")); os.makedirs(os.path.join(tmp, "t"))
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]
# without a config file zellij's web server says it started and quits
open(os.path.join(home, ".config", "zellij", "config.kdl"), "w").write("web_server_port %d\n" % PORT)
ENV = {k: v for k, v in os.environ.items() if not k.startswith("ZELLIJ")}
ENV.update(HOME=home, XDG_DATA_HOME=os.path.join(home, ".local", "share"),
           XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_CACHE_HOME=os.path.join(home, ".cache"),
           XDG_RUNTIME_DIR=os.path.join(tmp, "run"), ZELLIJ_SOCKET_DIR=os.path.join(tmp, "sock"),
           TMPDIR=os.path.join(tmp, "t"),  # zellij's log: not the user's own (#196)
           PHOSPHOR_PROFILE=os.path.join(tmp, "no-profile.toml"))
BASE = "http://127.0.0.1:%d" % PORT
server = None

def start():
    global server
    server = subprocess.Popen([Z, "web", "--start", "--port", str(PORT)], env=ENV, cwd=tmp,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        try:
            urllib.request.urlopen(BASE + "/info/version", timeout=1); return True
        except urllib.error.HTTPError:
            return True
        except OSError:
            if server.poll() is not None: return False
            time.sleep(0.25)
    return False

def stop():
    if server and server.poll() is None:
        os.killpg(server.pid, signal.SIGTERM)       # its own session: only what this test started
        try: server.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL); server.wait()

def login(token, remember):
    req = urllib.request.Request(BASE + "/command/login", method="POST",
                                 data=json.dumps({"auth_token": token, "remember_me": remember}).encode(),
                                 headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=5)
    m = re.search(r"session_token=([^;]+)", r.headers.get("Set-Cookie") or "")
    return m and m.group(1)

def code(cookie):
    req = urllib.request.Request(BASE + "/session-list", headers={"Cookie": "session_token=" + cookie})
    try:
        return urllib.request.urlopen(req, timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code

def phosphor(*a):
    return subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "web"] + list(a),
                          env=ENV, capture_output=True, text=True, timeout=60)

def lifetimes():
    db = sqlite3.connect(os.path.join(home, ".local", "share", "zellij", "tokens.db"))
    f = lambda t: datetime.strptime(t, "%Y-%m-%d %H:%M:%S")
    out = {bool(r): (f(e) - f(c)).total_seconds()
           for r, c, e in db.execute("select remember_me, created_at, expires_at from session_tokens")}
    db.close()
    return out

def tap_check():
    """form.choice in a pty: the terminal answers where the cursor is (row 7)."""
    snippet = ("import sys; sys.path.insert(0, %r); import form\n"
               "print('GOT=%%r' %% (form.choice([('t', 'new'), ('r', 'revoke')]),))\n") % os.path.join(ROOT, "lib")
    def run(send):
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe(sys.executable, [sys.executable, "-c", snippet], dict(ENV, TERM="xterm", COLUMNS="80"))
        out, sent, end = b"", False, time.time() + 10
        while time.time() < end:
            if sent and send and b"\x1b[?1006h" in out:
                time.sleep(0.2); os.write(fd, send.pop(0)); continue
            if not select.select([fd], [], [], 0.2)[0]: continue
            try: chunk = os.read(fd, 1024)
            except OSError: break
            if not chunk: break
            out += chunk
            if not sent and b"\x1b[6n" in out:
                os.write(fd, b"\x1b[7;1R"); sent = True
        if time.time() >= end:
            os.kill(pid, signal.SIGKILL)       # it never answered: its own child, nothing else
        os.waitpid(pid, 0)
        m = re.search(rb"GOT=(\S+)", out)
        return m and m.group(1).decode()
    # "  t new · r revoke   q · Enter: back": t new is columns 3-7, r revoke 11-18, the prompt 22-36
    need("a click on 'r revoke' answers r", run([b"\x1b[<0;13;7M"]) == "'r'")
    need("a click on the prompt goes back", run([b"\x1b[<0;25;7M"]) == "None")
    need("a click on another row, or between options, does nothing",
         run([b"\x1b[<0;13;3M", b"\x1b[<0;9;7M", b"r"]) == "'r'")
    need("the key t still answers t", run([b"t"]) == "'t'")

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))   # a timeout still stops the server
try:
    need("a throwaway web server starts", start()) or sys.exit(1)
    r = subprocess.run([Z, "web", "--create-token"], env=ENV, capture_output=True, text=True, timeout=20)
    tok = re.search(r"(\S+): ([0-9a-f-]{20,})", r.stdout)
    need("a login token", tok, r.stdout + r.stderr) or sys.exit(1)
    name, secret = tok.group(1), tok.group(2)
    kept, brief = login(secret, True), login(secret, False)
    need("both logins give a cookie", kept and brief)
    life = lifetimes()
    need("without Remember me zellij keeps the login minutes, not days (why a restart asked again)",
         life.get(False, 1e9) <= 15 * 60, life)
    need("with Remember me, at least a week", life.get(True, 0) >= 7 * 86400, life)
    need("the cookie works", code(kept) == 200)
    stop()
    need("the web server starts again", start())
    need("after the restart the same browser is still in", code(kept) == 200)
    r = phosphor("tokens", "--json")
    names = [t.get("name") for t in json.loads(r.stdout or "{}").get("tokens", [])] if r.returncode == 0 else None
    need("phosphor web tokens --json lists it", names == [name], r.stdout + r.stderr)
    need("... names only, never the secret", secret not in r.stdout)
    r = phosphor("revoke", "nosuch")
    need("revoking an unknown name is refused", r.returncode == 1, r.stdout)
    need("... and the browser is still in", code(kept) == 200)
    r = phosphor("revoke", name)
    need("phosphor web revoke NAME", r.returncode == 0, r.stdout + r.stderr)
    need("after revoking, that browser is out", code(kept) == 401)
    tap_check()
finally:
    stop()
    shutil.rmtree(tmp, ignore_errors=True)

print("web-login-check: " + ("ok" if not fails else "%d FAILED" % len(fails)))
sys.exit(1 if fails else 0)
