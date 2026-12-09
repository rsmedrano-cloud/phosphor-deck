#!/usr/bin/env python3
"""The web face draws the deck's tabs behind zellij's own login, and never
runs a pane's program a second time (#145).

    python3 tests/webface-check.py

Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
a throwaway zellij web server and the face (`phosphor web serve`) on ports
of their own; the only processes it stops are the ones it started:
- the page, its manifest and icon are served; the data isn't, without a
  cookie zellij accepts.
- logging in through the face (zellij's /command/login, proxied) gives a
  cookie the face then accepts; zellij's own paths answer through it as
  they do directly, a websocket handshake included.
- /face/api/state lists the tabs with their kind: a deck card tool drawn
  natively, the notebook, a viewer, a shell that keeps something; a
  viewer's last line is what it shows; the deck's bar, in every tab, is
  never listed nor named (#152).
- /face/api/events pushes the state; /face/api/pane/ID streams what the
  pane shows and keeps up with it, even in a tab no screen has open
  (#150), and the pane's program runs as many times as before.
- a stream with the browser's grid (?cols=&rows=) seats the face on the
  tab and lays the pane out at it; the seat leaves with the stream (#155).
- [screens.web] tabs = [...] picks and orders the tabs, and gets no
  session of its own; a revoked token is refused; gen writes the unit.
Needs zellij with web support; without it, it says so and passes.
"""
import http.client, json, os, re, shutil, signal, socket, subprocess, sys, time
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

Z = zellij()
if not Z or "--create-token" not in subprocess.run([Z, "web", "--help"], capture_output=True, text=True).stdout:
    print("webface-check: no zellij with web support here, skipped")
    sys.exit(0)

SESS = "facecheck"
TICK = "while :; do i=$((i+1)); echo tick-$i; sleep 1; done"
PROFILE = '''
[deck]
session = "%s"
web = true

[bar]
enabled = true

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "SYS"
panes = [ { cmd = "phosphor glance" } ]

[[tabs]]
name  = "NOTES"
panes = [ { cmd = "phosphor notes" } ]

[[tabs]]
name  = "TICK"
panes = [ { cmd = "sh", args = ["-c", "%s"] } ]

[[tabs]]
name  = "SH"
panes = [ { cmd = "" } ]

[[tabs]]
name  = "WAIT"
panes = [ { cmd = "sleep", args = ["900"] } ]
''' % (SESS, TICK)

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

def req(port, method, path, body=None, headers=None, timeout=10):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request(method, path, body, headers or {})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, dict((k.lower(), v) for k, v in r.getheaders()), data, r.getheaders()

def wait_port(port, secs=20):
    end = time.time() + secs
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close(); return True
        except OSError:
            time.sleep(0.2)
    return False

def sse(port, path, cookie, want, secs=20):
    """The lines of an event stream until want(lines) holds, or secs pass."""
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

def tick_procs(home):
    """The TICK pane's own sh, by its command line and this probe's HOME."""
    n = 0
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            cmd = open("/proc/%s/cmdline" % d, "rb").read()
            env = open("/proc/%s/environ" % d, "rb").read()
        except OSError:
            continue
        if b"tick-$i" in cmd and ("HOME=" + home).encode() in env.split(b"\0"):
            n += 1
    return n

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))   # a timeout still stops what it started
try:
    with Probe(PROFILE, session=SESS) as z:
        env = dict(z.env)
        WEBP, FACEP = free_port(), free_port()
        with open(z.config, "a") as f:
            f.write("\nweb_server_port %d\n" % WEBP)
        spawn([Z, "--config", z.config, "web", "--start", "--port", str(WEBP)], env)
        need("zellij's web server starts", wait_port(WEBP))
        spawn([sys.executable, os.path.join(ROOT, "phosphor"), "web", "serve", "--port", str(FACEP),
               "--upstream", str(WEBP), "--session", SESS], env)
        need("the face starts", wait_port(FACEP))

        # the page holds no data: anyone in the tailnet gets it; the data needs the login
        st, h, body, _ = req(FACEP, "GET", "/")
        need("/ is the face", st == 200 and b"/face/face.js" in body and SESS.encode() in body, (st, body[:80]))
        need("the page has a strict CSP", "default-src 'self'" in h.get("content-security-policy", ""))
        st, h, body, _ = req(FACEP, "GET", "/face/manifest.webmanifest")
        man = json.loads(body) if st == 200 else {}
        need("installable: a manifest, full screen, an icon", man.get("display") == "fullscreen" and man.get("icons"))
        need("its icon is served", req(FACEP, "GET", "/face/icon.svg")[0] == 200)
        st, h, body, _ = req(FACEP, "GET", "/face/look.css")
        need("the deck's theme is a stylesheet, before the login too", st == 200 and b"--ph:#" in body, body[:80])
        need("no state without a login", req(FACEP, "GET", "/face/api/state")[0] == 401)
        need("nor with a cookie zellij doesn't know",
             req(FACEP, "GET", "/face/api/state", headers={"Cookie": "session_token=nope"})[0] == 401)
        need("the API takes no writes", req(FACEP, "POST", "/face/api/state", b"{}")[0] in (401, 405))

        # the login is zellij's own, through the face
        out = subprocess.run([Z, "--config", z.config, "web", "--create-token"], env=env, capture_output=True, text=True)
        m = re.search(r"token:\s*(\S+)", out.stdout + out.stderr) or \
            re.findall(r"[A-Za-z0-9_-]{16,}", out.stdout + out.stderr)
        tok = m.group(1) if hasattr(m, "group") else (m[-1] if m else "")
        names = re.findall(r"token_\d+", out.stdout + out.stderr)
        st, h, body, raw = req(FACEP, "POST", "/command/login",
                               json.dumps({"auth_token": tok, "remember_me": True}).encode(),
                               {"Content-Type": "application/json"})
        ck = next((v for k, v in raw if k.lower() == "set-cookie" and "session_token=" in v), "")
        cookie = ck.split(";")[0]
        need("logging in through the face gives zellij's cookie", st == 200 and cookie, (st, body[:80]))
        C = {"Cookie": cookie}
        a = req(WEBP, "GET", "/info/version")
        b = req(FACEP, "GET", "/info/version")
        need("zellij's own paths answer through the face as they do directly", a[0] == b[0] == 200 and a[2] == b[2])
        need("zellij's session list too, with the cookie", req(FACEP, "GET", "/session-list", headers=C)[0] == 200)

        def handshake(port):
            st_, _, boot, _ = req(port, "POST", "/session?session=%s&welcome=false" % SESS, b"",
                                  dict(C, **{"Content-Type": "application/json"}))
            cid = (json.loads(boot) if st_ == 200 else {}).get("web_client_id", "")
            s = socket.create_connection(("127.0.0.1", port), timeout=10)
            s.sendall(("GET /ws/control?web_client_id=%s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n%s: %s\r\n\r\n"
                       % (cid, port, "Cookie", cookie)).encode())
            got = b""
            while b"\r\n" not in got:
                c_ = s.recv(1024)
                if not c_: break
                got += c_
            s.close()
            return got.split(b"\r\n")[0].decode()
        direct, via = handshake(WEBP), handshake(FACEP)
        need("a websocket goes through to zellij", via == direct and " 101 " in via + " ", (direct, via))

        # the deck, as the face sees it
        def state():
            st, _, body, _ = req(FACEP, "GET", "/face/api/state", headers=C, timeout=30)
            return json.loads(body) if st == 200 else {"status_code": st}
        s, end = state(), time.time() + 30
        while time.time() < end and not any("tick-" in (t.get("last") or "") for t in s.get("tabs", [])):
            time.sleep(1); s = state()
        tabs = {t["name"]: t for t in s.get("tabs", [])}
        need("every tab is listed, in order", [t["name"] for t in s.get("tabs", [])] == ["SYS", "NOTES", "TICK", "SH", "WAIT"],
             list(tabs))
        need("a deck card tool is drawn natively", (tabs.get("SYS") or {}).get("kind") == "deck", tabs.get("SYS"))
        need("phosphor notes is the notebook", (tabs.get("NOTES") or {}).get("kind") == "notes")
        need("a viewer is a read-only view", (tabs.get("WAIT") or {}).get("kind") == "view", tabs.get("WAIT"))
        need("a shell keeps something: the live terminal's door", (tabs.get("SH") or {}).get("kind") == "live",
             tabs.get("SH"))
        need("so does a program apply doesn't know", (tabs.get("TICK") or {}).get("kind") == "live")
        need("a viewer's last line is what it shows", "tick-" in (tabs.get("TICK") or {}).get("last", ""),
             (tabs.get("TICK") or {}).get("last"))
        # every tab has the deck's bar (#100): the face never lists or names it (#152)
        raw = [p for p in z.listing("list-panes", "-a", "-j") if not p["is_plugin"]]
        import bar
        need("the probe's tabs do have a bar", sum(1 for p in raw if bar.is_bar(p)) >= 5, len(raw))
        need("no tab lists the bar as a pane, nor names it",
             all(len(t["panes"]) == 1 and all(p["prog"] != "bar" for p in t["panes"]) and "bar" not in t["what"].split(" · ")
                 for t in s.get("tabs", [])),
             [(t["name"], t["what"], [p["prog"] for p in t["panes"]]) for t in s.get("tabs", [])])
        need("the look is the deck's theme", (s.get("look") or {}).get("palette", {}).get("bg", "").startswith("#"))

        text = sse(FACEP, "/face/api/events", cookie, lambda t: "event: state" in t and "\n\n" in t.split("event: state", 1)[1])
        need("the events stream pushes the state", "event: state" in text and '"tabs"' in text, text[:200])

        pane = ((tabs.get("TICK") or {}).get("panes") or [{}])[0].get("id")
        before = tick_procs(z.home)
        def newest(t):
            got = [int(n) for n in re.findall(r"tick-(\d+)", t)]
            return max(got) if got else 0
        firsts = []
        def moved(t):
            msgs = [l for l in t.split("\n") if l.startswith("data: {")]
            if msgs and not firsts:
                firsts.append(newest(msgs[0]))
            return len(msgs) >= 2 and firsts and newest(msgs[-1]) > firsts[0]
        text = sse(FACEP, "/face/api/pane/%s" % pane, cookie, moved, secs=25)
        lines = [json.loads(l[6:]) for l in text.splitlines() if l.startswith("data: {")]
        need("a pane's stream carries what it shows", any("tick-" in "".join(m.get("viewport") or []) for m in lines),
             text[:200])
        # TICK isn't the tab the probe's client has open: zellij renders it for nobody (#150)
        need("and keeps up with it, in a tab no screen has open",
             len(lines) >= 2 and newest("".join(lines[-1]["viewport"])) > newest("".join(lines[0]["viewport"])),
             [newest("".join(m.get("viewport") or [])) for m in lines])
        after = tick_procs(z.home)
        need("the pane's program runs as many times as before (%d)" % before, before >= 1 and after == before,
             (before, after))
        need("a pane of no tab the face shows isn't streamed",
             req(FACEP, "GET", "/face/api/pane/9999", headers=C)[0] == 404)

        # typing into a pane, from the face only, with a login that may type (#147)
        import webface
        T = dict(C, **{"Content-Type": "application/json", "X-Phosphor-Face": "type", "Origin": "http://127.0.0.1:%d" % FACEP,
                       "Host": "127.0.0.1:%d" % FACEP})
        def typed(pid, body, headers=T):
            return req(FACEP, "POST", "/face/api/pane/%s/keys" % pid, json.dumps(body).encode(), headers)[0]
        me = req(FACEP, "GET", "/face/api/me", headers=C)
        need("a full token's login may type", me[0] == 200 and json.loads(me[2]).get("types") is True, me[2])
        sh = ((tabs.get("SH") or {}).get("panes") or [{}])[0].get("id")
        seats = z.clients()
        need("typing in a pane of a tab no screen has open reaches it",
             typed(sh, {"text": "echo face-typed-$((6*7))", "keys": ["Enter"]}) == 200)
        text = sse(FACEP, "/face/api/pane/%s" % sh, cookie, lambda t: "face-typed-42" in t, secs=15)
        need("what was typed runs there, and the pane's stream shows it", "face-typed-42" in text, text[-300:])
        need("text that starts with a dash is text", typed(sh, {"text": "-x"}) == 200 and typed(sh, {"keys": ["Ctrl c"]}) == 200)
        need("no other screen moved: the probe's client is where it was", seats and z.clients() == seats,
             (seats, z.clients()))
        need("no typing without the face's header", typed(sh, {"text": "x"}, dict(T, **{"X-Phosphor-Face": ""})) == 403)
        need("nor as a form", req(FACEP, "POST", "/face/api/pane/%s/keys" % sh, b"text=x",
                                  dict(T, **{"Content-Type": "application/x-www-form-urlencoded"}))[0] == 403)
        need("nor from another site", typed(sh, {"text": "x"}, dict(T, Origin="https://elsewhere.example")) == 403)
        need("nor without a login", typed(sh, {"text": "x"}, {k: v for k, v in T.items() if k != "Cookie"}) == 401)
        need("only keys from the list", typed(sh, {"keys": ["Ctrl Alt Delete"]}) == 400)
        need("control characters go as keys, never as text", typed(sh, {"text": "\x1b[2J"}) == 400)
        need("nothing is nothing", typed(sh, {}) == 400)
        need("only into a pane the face shows", typed(9999, {"text": "x"}) == 404)
        need("typing is a POST", req(FACEP, "GET", "/face/api/pane/%s/keys" % sh, headers=C)[0] == 405)
        need("and the rest stays read-only", req(FACEP, "POST", "/face/api/state", b"{}", T)[0] == 405)
        # a stream that says the browser's grid: the face sits on the tab, the pane is that size (#155)
        text = sse(FACEP, "/face/api/pane/%s?cols=90&rows=20" % sh, cookie,
                   lambda t: re.search(r'"seated": true, "cols": 9[01], "rows": (19|20|21)\b', t), secs=30)
        need("with the browser's grid, the pane is laid out at it", re.search(r'"seated": true, "cols": 9[01]', text),
             text[-300:])
        until = time.time() + 30
        while time.time() < until and z.clients() != seats:
            time.sleep(0.5)
        need("the stream gone, its seat got up: the probe's client alone again", z.clients() == seats,
             (seats, z.clients()))
        # every key the face offers is one zellij knows (TICK's loop is done with: Ctrl c ends it)
        for i in range(0, len(webface.KEYS), 32):    # a request takes 32 keys at most
            st, _, body, _ = req(FACEP, "POST", "/face/api/pane/%s/keys" % pane,
                                 json.dumps({"keys": list(webface.KEYS[i:i + 32])}).encode(), T)
            need("every key in the list is zellij's (%d-)" % i, st == 200, body[:300])
        # a read-only token watches
        out = subprocess.run([Z, "--config", z.config, "web", "--create-read-only-token"], env=env,
                             capture_output=True, text=True)
        m = re.search(r"token(?:_\d+)?:\s*(\S+)", out.stdout + out.stderr)
        st, _, body, raw = req(FACEP, "POST", "/command/login",
                               json.dumps({"auth_token": m.group(1) if m else "", "remember_me": True}).encode(),
                               {"Content-Type": "application/json"})
        ro = next((v for k, v in raw if k.lower() == "set-cookie" and "session_token=" in v), "").split(";")[0]
        need("a read-only token logs in", st == 200 and ro, (st, out.stdout[-120:], body[:80]))
        need("and sees the deck", req(FACEP, "GET", "/face/api/state", headers={"Cookie": ro})[0] == 200)
        me = req(FACEP, "GET", "/face/api/me", headers={"Cookie": ro})
        need("but may not type", me[0] == 200 and json.loads(me[2]).get("types") is False, me[2])
        need("and its typing is refused", typed(sh, {"text": "x"}, dict(T, Cookie=ro)) == 403)
        need("a store the face can't read types nothing", webface.watches_only("x", db=os.path.join(z.home, "no.db")))

        # [screens.web]: which tabs, in which order; no session of its own
        prof = open(env["PHOSPHOR_PROFILE"]).read() + '\n[screens.web]\ntabs = ["SH", "TICK"]\ntheme = "p3"\ncrt = false\n'
        open(env["PHOSPHOR_PROFILE"], "w").write(prof)
        end = time.time() + 20
        while time.time() < end and [t["name"] for t in state().get("tabs", [])] != ["SH", "TICK"]:
            time.sleep(1)
        s = state()
        need("[screens.web] tabs picks and orders them", [t["name"] for t in s.get("tabs", [])] == ["SH", "TICK"],
             [t["name"] for t in s.get("tabs", [])])
        need("[screens.web] theme and crt", s.get("look", {}).get("theme") == "p3" and s["look"].get("crt") is False)
        need("the SYS pane isn't streamed once its tab isn't shown",
             req(FACEP, "GET", "/face/api/pane/%s" % tabs["SYS"]["panes"][0]["id"], headers=C)[0] == 404)
        import kinds, tomllib
        p_ = tomllib.loads(prof)
        need("web is the face's look, never a screen session", "web" not in kinds.kinds(p_)
             and not any(x.endswith("-web") for x in kinds.sessions(p_)))

        # revoking the token locks that browser out of the face too
        import webface
        gate = webface.Gate(WEBP, ttl=0)
        need("the gate accepts the cookie", gate.ok(cookie))
        name = (names or [""])[-1] or json.loads(subprocess.run(
            [sys.executable, os.path.join(ROOT, "phosphor"), "web", "tokens", "--json"], env=env,
            capture_output=True, text=True).stdout or '{"tokens":[{"name":""}]}')["tokens"][-1]["name"]
        subprocess.run([Z, "--config", z.config, "web", "--revoke-token", name], env=env, capture_output=True)
        need("a revoked token is refused", not gate.ok(cookie))

        # gen writes the face's unit with web = true
        import gen
        os.environ["PHOSPHOR_PROFILE"] = env["PHOSPHOR_PROFILE"]
        u = gen.units(gen.Ctx(p_))
        need("gen writes phosphor-web.service with web = true",
             "web serve --port 8083" in u.get("phosphor-web.service", ""))
        p_["deck"]["web"] = False
        need("and not without it", "phosphor-web.service" not in gen.units(gen.Ctx(p_)))
finally:
    stop_all()

print("webface-check: " + ("ok" if not fails else "%d FAILED" % len(fails)))
sys.exit(1 if fails else 0)
