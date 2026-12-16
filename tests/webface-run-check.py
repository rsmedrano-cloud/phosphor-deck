#!/usr/bin/env python3
"""The DECK's actions run from the web face, never in the terminal deck (#148).

    python3 tests/webface-run-check.py

Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
a throwaway zellij web server and the face on ports of their own; the only
processes it stops are the ones it started:
- POST /face/api/run takes only the face's own JSON, from a login that may
  type, and only a DECK key; r and u say what the face asks first, and
  only they take "confirmed".
- A run is a session of its own (SESS-run-ID): the action's screen streams
  from /face/api/run/ID, keys typed reach it, /stop ends it, and two at
  once is the most. The deck's own tabs never move.
Needs zellij with web support; without it, it says so and passes.
"""
import http.client, json, os, re, signal, socket, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "lib"))
from zjprobe import Probe, zellij
fails = []

def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)
    return ok

# the layout a run gets: the action, out of the deck's way; confirmed only when asked
import webrun
lay = webrun.layout("h", False)
need("a run's pane runs the DECK's action, ZELLIJ variables out of its way",
     '"--act" "h"' in lay and '"-u" "ZELLIJ_SESSION_NAME"' in lay and "--confirmed" not in lay, lay)
need("and closes with it", "close_on_exit=true" in lay)
need("confirmed reaches it only when asked", '"--confirmed"' in webrun.layout("r", True))

Z = zellij()
if not Z or "--create-token" not in subprocess.run([Z, "web", "--help"], capture_output=True, text=True).stdout:
    print("webface-run-check: no zellij with web support here, skipped")
    sys.exit(1 if fails else 0)

SESS = "runcheck"
PROFILE = '''
[deck]
session = "%s"
web = true

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "DECK"
panes = [ { cmd = "phosphor panel" } ]

[[tabs]]
name  = "WAIT"
panes = [ { cmd = "sleep", args = ["900"] } ]
''' % SESS

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

started = []
def spawn(argv, env):
    p = subprocess.Popen(argv, env=env, cwd=env["HOME"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    started.append(p)
    return p

def stop_all():
    for p in started:
        if p.poll() is None:
            try: os.killpg(p.pid, signal.SIGTERM)       # its own session: only what this test started
            except OSError: pass
            try: p.wait(10)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL); p.wait()

def req(port, method, path, body=None, headers=None, timeout=40):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request(method, path, body, headers or {})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data, r.getheaders()

def wait_port(port, secs=20):
    end = time.time() + secs
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close(); return True
        except OSError:
            time.sleep(0.2)
    return False

def sse(port, path, cookie, want, secs=25):
    s = socket.create_connection(("127.0.0.1", port), timeout=secs)
    s.sendall(("GET %s HTTP/1.1\r\nHost: x\r\nCookie: %s\r\n\r\n" % (path, cookie)).encode())
    buf, end = b"", time.time() + secs
    try:
        while time.time() < end:
            s.settimeout(max(0.1, end - time.time()))
            try:
                chunk = s.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
            if want(buf.decode("utf-8", "replace")):
                break
    finally:
        s.close()
    return buf.decode("utf-8", "replace")

def sessions(env):
    out = subprocess.run([Z, "list-sessions", "-n"], env=env, capture_output=True, text=True).stdout
    return {l.split(" ", 1)[0]: "EXITED" in l for l in out.splitlines() if l.strip()}

def has(env, name, want=True, secs=8):
    """Whether the session is there (want) or gone (not want), asked until it
    agrees or secs pass: list-sessions leaves out a live one under load (#137)."""
    end = time.time() + secs
    while True:
        there = sessions(env).get(name) is False
        if there == want or time.time() >= end:
            return there
        time.sleep(0.5)

def tabs(env):
    return subprocess.run([Z, "--session", SESS, "action", "query-tab-names"], env=env,
                          capture_output=True, text=True).stdout

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))
try:
    with Probe(PROFILE, session=SESS) as z:
        env = dict(z.env, PHOSPHOR_WEB_NO_SCOPE="1")    # a test's runs stay out of systemd
        WEBP, FACEP = free_port(), free_port()
        with open(z.config, "a") as f:
            f.write("\nweb_server_port %d\n" % WEBP)
        spawn([Z, "--config", z.config, "web", "--start", "--port", str(WEBP)], env)
        need("zellij's web server starts", wait_port(WEBP))
        spawn([sys.executable, os.path.join(ROOT, "phosphor"), "web", "serve", "--port", str(FACEP),
               "--upstream", str(WEBP), "--session", SESS], env)
        need("the face starts", wait_port(FACEP))

        def login(flag):
            out = subprocess.run([Z, "--config", z.config, "web", flag], env=env, capture_output=True, text=True)
            m = re.search(r"token:\s*(\S+)", out.stdout + out.stderr) or \
                re.findall(r"[A-Za-z0-9_-]{16,}", out.stdout + out.stderr)
            tok = m.group(1) if hasattr(m, "group") else (m[-1] if m else "")
            st, _, raw = req(FACEP, "POST", "/command/login",
                             json.dumps({"auth_token": tok, "remember_me": True}).encode(),
                             {"Content-Type": "application/json"})
            ck = next((v for k, v in raw if k.lower() == "set-cookie" and "session_token=" in v), "")
            return ck.split(";")[0]
        cookie = login("--create-token")
        need("a login that may type", cookie.startswith("session_token="), cookie)
        watcher = login("--create-read-only-token")

        st, body, _ = req(FACEP, "GET", "/face/api/state", headers={"Cookie": cookie})
        state = json.loads(body) if st == 200 else {}
        rows = {r["key"]: r for g in state.get("panel", []) for r in g["rows"] if r.get("key")}
        need("the DECK's rows say which ask first: r and u",
             rows.get("r", {}).get("confirm") and rows.get("u", {}).get("confirm")
             and not rows.get("h", {}).get("confirm"), {k: rows[k].get("confirm") for k in rows if k in "ruh"})
        before = tabs(env)

        face = {"Content-Type": "application/json", "X-Phosphor-Face": "run", "Cookie": cookie}
        go = lambda key, h=face, extra=None: req(FACEP, "POST", "/face/api/run",
                                                 json.dumps(dict({"key": key}, **(extra or {}))).encode(), h)
        need("no run without a login", req(FACEP, "POST", "/face/api/run", b'{"key":"h"}',
                                           {"Content-Type": "application/json", "X-Phosphor-Face": "run"})[0] == 401)
        need("nor without the face's header", go("h", dict(face, **{"X-Phosphor-Face": ""}))[0] == 403)
        need("nor from another site", go("h", dict(face, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", go("h", dict(face, Cookie=watcher))[0] == 403)
        need("nor a key the DECK hasn't", go("Q")[0] == 400 and go("hh")[0] == 400)
        need("the API's GET never starts one", req(FACEP, "GET", "/face/api/run", headers={"Cookie": cookie})[0] == 405)

        st, body, _ = go("h")
        rid = (json.loads(body) if st == 200 else {}).get("id", "")
        need("a run starts", st == 200 and re.fullmatch(r"[0-9a-f]{8}", rid or ""), (st, body[:200]))
        need("in a session of its own", has(env, SESS + "-run-" + rid), list(sessions(env)))
        txt = sse(FACEP, "/face/api/run/" + rid, cookie, lambda b: "tour" in b)
        need("its screen streams: phosphor help's topics", "tour" in txt, txt[-300:])
        st, _, _ = req(FACEP, "POST", "/face/api/run/%s/keys" % rid, json.dumps({"text": "", "keys": ["Down"]}).encode(),
                       dict(face, **{"X-Phosphor-Face": "type"}))
        need("keys typed reach it", st == 200, st)

        st2, body2, _ = go("h")
        rid2 = (json.loads(body2) if st2 == 200 else {}).get("id", "")
        need("a second at once", st2 == 200 and rid2, body2[:200])
        need("a third waits for one to close", go("h")[0] == 503)
        need("a run's stop is the face's own too",
             req(FACEP, "POST", "/face/api/run/%s/stop" % rid2, b"{}", {"Cookie": cookie, "Content-Type": "application/json"})[0] == 403)
        st, _, _ = req(FACEP, "POST", "/face/api/run/%s/stop" % rid2, b"{}", face)
        need("stop ends it, and only it", st == 200 and not has(env, SESS + "-run-" + rid2, False)
             and has(env, SESS + "-run-" + rid) and has(env, SESS), (st, sessions(env)))
        need("a stopped run is gone", req(FACEP, "GET", "/face/api/run/" + rid2, headers={"Cookie": cookie})[0] == 404)

        # the action ends: its session goes with it, and the stream says so
        import threading
        got = {}                           # watched while it ends, as the console does
        th = threading.Thread(target=lambda: got.update(t=sse(FACEP, "/face/api/run/" + rid, cookie,
                                                               lambda b: "event: gone" in b, secs=30)))
        th.start(); time.sleep(1.5)
        end = time.time() + 25
        while th.is_alive() and time.time() < end:
            # help's pager, then the DECK's "any key": a q until it ends, not three blind
            # ones (under check.sh's load they came before the pager was up and it stayed)
            req(FACEP, "POST", "/face/api/run/%s/keys" % rid, json.dumps({"text": "q", "keys": []}).encode(),
                dict(face, **{"X-Phosphor-Face": "type"}))
            th.join(1)
        th.join()
        need("the stream says it ended", "event: gone" in got.get("t", ""), got.get("t", "")[-400:])
        time.sleep(1)
        need("the action ended: its session closed with it",
             not has(env, SESS + "-run-" + rid, False, 15), sessions(env))
        need("the deck's own tabs never moved", tabs(env) == before, (before, tabs(env)))
finally:
    stop_all()

print("webface-run-check: %s" % ("FAIL (%d)" % len(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
