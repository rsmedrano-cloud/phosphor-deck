#!/usr/bin/env python3
"""Tabs only the web face has: + adds one, each in a session of its own (#181).

    python3 tests/webface-webtabs-check.py

First without zellij: [[screens.web.extra]] is read the way the face lists
it (a name the deck's tabs use, no panes, a repeated name: left out), and
the block + writes parses back. Then against a throwaway deck
(tests/zjprobe.py: its own HOME and socket dir), a throwaway zellij web
server and the face on ports of their own; the only processes it stops are
the ones it started:
- a web-only tab of the profile gets a session of its own (SESS-web-NAME)
  and shows in the face marked web; a SESS-web-* session no tab wants goes;
  the deck's session and any other stay.
- /face/api/catalog is the + menu's entries; POST /face/api/tabs takes only
  the face's own JSON from a login that may type, and only an entry of that
  list. It writes [[screens.web.extra]] (deck.toml.bak first), never
  [[tabs]]; a name taken gets a number.
- its pane streams and takes keys at /face/api/web/NAME/pane/ID; a pane
  that isn't one of its own is refused. The deck's own tabs never move.
- its block out of the profile: its session goes.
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

# ── without zellij: what the face reads, what + writes ──
import deckconf, webtabs
need("a tab's name as a session's last word", webtabs.slug("My Tab!") == "my-tab" and webtabs.slug("***") == "tab")
prof = {"tabs": [{"name": "SYS", "panes": [{}]}],
        "screens": {"web": {"extra": [{"name": "SYS", "panes": [{}]}, {"name": "BARE"},
                                       {"name": "TOP", "panes": [{"cmd": "btop"}]}, {"name": "top", "panes": [{}]},
                                       {"name": "NEW", "panes": [{"cmd": "sleep", "args": ["9"]}]}]}}}
need("listed: named, with panes, not a deck tab's name, one per session",
     [t["name"] for t in webtabs.listing(prof)] == ["TOP", "NEW"], webtabs.listing(prof))
need("nothing listed without the section", webtabs.listing({"tabs": []}) == [] and webtabs.listing(None) == [])
blk = webtabs.block("LAZY", {"cmd": "lazygit", "args": ["-p", 'a "q"']})
back = deckconf.tomllib.loads('[[tabs]]\nname = "SYS"\npanes = [{}]\n\n' + blk)
need("the block + writes parses back as a web-only tab, not a deck tab",
     [t["name"] for t in webtabs.listing(back)] == ["LAZY"] and [t["name"] for t in back["tabs"]] == ["SYS"]
     and back["screens"]["web"]["extra"][0]["panes"][0]["args"] == ["-p", 'a "q"'], blk)
lay = webtabs.layout({"name": "NEW", "panes": [{"cmd": "sleep", "args": ["9"]}]}, {})
need("its session's layout is the tab alone: no tab bar, no key bar",
     "sleep" in lay and "tab-bar" not in lay and '"bar"' not in lay, lay)
need("a session name is the deck's, -web-, the tab's", webtabs.session_of("deck", "LAZY GIT") == "deck-web-lazy-git")

Z = zellij()
if not Z or "--create-token" not in subprocess.run([Z, "web", "--help"], capture_output=True, text=True).stdout:
    print("webface-webtabs-check: no zellij with web support here, skipped")
    sys.exit(1 if fails else 0)

SESS = "wtcheck"
PROFILE = '''
[deck]
session = "%s"
web = true

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "WAIT"
panes = [ { cmd = "sleep", args = ["900"] } ]

[[screens.web.extra]]
name  = "NAP"
panes = [ { cmd = "sleep", args = ["901"] } ]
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

def bg_session(env, name, d):
    lay = os.path.join(d, name + ".kdl")
    with open(lay, "w") as f:
        f.write('layout {\n    pane command="sleep" { args "902"; }\n}\n')
    subprocess.run([Z, "--layout", lay, "attach", "--create-background", name], env=env,
                   capture_output=True, timeout=30)

def state(cookie):
    st, body, _ = req(FACEP, "GET", "/face/api/state", headers={"Cookie": cookie})
    return json.loads(body) if st == 200 else {}

def tab_in(cookie, name, secs=30, pane=True):
    """The face's tab of that name, once it shows (with a pane, when asked)."""
    end = time.time() + secs
    while True:
        t = next((t for t in state(cookie).get("tabs", []) if t["name"] == name), None)
        if (t and (not pane or any(p.get("src") for p in t["panes"]))) or time.time() >= end:
            return t
        time.sleep(1)

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))
try:
    with Probe(PROFILE, session=SESS) as z:
        env = dict(z.env, PHOSPHOR_WEB_NO_SCOPE="1")    # a test's sessions stay out of systemd
        prof_path = env["PHOSPHOR_PROFILE"]
        bg_session(env, SESS + "-web-ghost", z.home)    # one no tab wants: the face ends it
        bg_session(env, "bystander-web-x", z.home)      # not the deck's: never touched
        need("the leftover and the bystander are up", has(env, SESS + "-web-ghost") and has(env, "bystander-web-x"),
             sessions(env))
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
        before = tabs(env)

        nap = tab_in(cookie, "NAP")
        need("the profile's web-only tab shows, marked web, its pane at its own address",
             nap and nap.get("web") and nap["panes"][0]["id"] is not None
             and nap["panes"][0]["src"] == "/face/api/web/nap/pane/%d" % nap["panes"][0]["id"], (nap, sessions(env)))
        need("in a session of its own", has(env, SESS + "-web-nap"), sessions(env))
        need("the deck's own tab isn't web", not next((t for t in state(cookie)["tabs"] if t["name"] == "WAIT"), {}).get("web"))
        need("the leftover SESS-web-* went", not has(env, SESS + "-web-ghost", False, 20), sessions(env))
        need("the deck and the bystander stayed", has(env, SESS) and has(env, "bystander-web-x"), sessions(env))

        st, body, _ = req(FACEP, "GET", "/face/api/catalog", headers={"Cookie": cookie})
        cat = (json.loads(body) if st == 200 else {}).get("entries", [])
        need("the catalog is the + menu's entries", any(e["label"] == "shell" and e["note"] == "box" for e in cat), cat[:5])
        need("and nothing that asks first (layout, workspace, cards)",
             not any(e["label"] in ("layout", "workspace", "cards") for e in cat))
        need("the catalog wants a login", req(FACEP, "GET", "/face/api/catalog")[0] == 401)

        face = {"Content-Type": "application/json", "X-Phosphor-Face": "tab", "Cookie": cookie}
        add = lambda body, h=face: req(FACEP, "POST", "/face/api/tabs", json.dumps(body).encode(), h)
        shell = {"label": "shell", "note": "box"}
        need("no tab without a login", req(FACEP, "POST", "/face/api/tabs", json.dumps(shell).encode(),
                                           {"Content-Type": "application/json", "X-Phosphor-Face": "tab"})[0] == 401)
        need("nor without the face's header", add(shell, dict(face, **{"X-Phosphor-Face": ""}))[0] == 403)
        need("nor from another site", add(shell, dict(face, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", add(shell, dict(face, Cookie=watcher))[0] == 403)
        need("nor an entry the menu hasn't", add({"label": "rm", "note": "-rf"})[0] == 400
             and add({"label": ["shell"], "note": "box"})[0] == 400)
        need("a GET never adds one", req(FACEP, "GET", "/face/api/tabs", headers={"Cookie": cookie})[0] == 405)
        need("refused ones wrote nothing", not os.path.exists(prof_path + ".bak"))

        st, body, _ = add(shell)
        name = (json.loads(body) if st == 200 else {}).get("name")
        need("+ adds a shell tab", st == 200 and name == "SHELL", (st, body[:200]))
        st2, body2, _ = add(shell)
        need("a name taken gets a number", st2 == 200 and json.loads(body2).get("name") == "SHELL2", body2[:200])
        text = open(prof_path).read()
        new = deckconf.tomllib.loads(text)
        need("written as web-only tabs, never deck tabs",
             [t["name"] for t in new["screens"]["web"]["extra"]] == ["NAP", "SHELL", "SHELL2"]
             and [t["name"] for t in new["tabs"]] == ["WAIT"], text[-400:])
        need("the profile kept a .bak first", os.path.exists(prof_path + ".bak"))

        sh = tab_in(cookie, "SHELL")
        need("it shows in the face, marked web", sh and sh.get("web") and sh["panes"][0].get("src"), sh)
        need("in a session of its own", has(env, SESS + "-web-shell"), sessions(env))
        src = sh["panes"][0]["src"] if sh else "/face/api/web/shell/pane/0"
        tp = dict(face, **{"X-Phosphor-Face": "type"})
        time.sleep(1.5)                       # the shell's prompt
        st, _, _ = req(FACEP, "POST", src + "/keys", json.dumps({"text": "echo web-$((6*7))", "keys": ["Enter"]}).encode(), tp)
        need("keys typed reach its pane", st == 200, st)
        txt = sse(FACEP, src, cookie, lambda b: "web-42" in b)
        need("its pane streams what it ran", "web-42" in txt, txt[-300:])
        need("typing takes the face's own JSON only",
             req(FACEP, "POST", src + "/keys", json.dumps({"text": "x", "keys": []}).encode(), dict(tp, Cookie=watcher))[0] == 403)
        need("a pane that isn't one of its own is refused",
             req(FACEP, "GET", "/face/api/web/shell/pane/9999", headers={"Cookie": cookie})[0] == 404
             and req(FACEP, "GET", "/face/api/web/nosuch/pane/0", headers={"Cookie": cookie})[0] == 404)

        # SHELL2's block out of the profile: its session goes, the others stay
        cut = text[:text.index("[[screens.web.extra]]\nname  = \"SHELL2\"")].rstrip("\n") + "\n"
        open(prof_path, "w").write(cut)
        need("its block out, its session goes", has(env, SESS + "-web-shell2", True, 20)
             and not has(env, SESS + "-web-shell2", False, 30), sessions(env))
        need("the other web-only tabs stay", has(env, SESS + "-web-shell") and has(env, SESS + "-web-nap"), sessions(env))
        need("the deck's own tabs never moved", tabs(env) == before, (before, tabs(env)))
finally:
    stop_all()
    try:                                   # the sessions this test made, in its own socket dir
        for s_ in list(sessions(env)):
            subprocess.run([Z, "kill-session", s_], env=env, capture_output=True, timeout=10)
    except Exception:
        pass

print("webface-webtabs-check: %s" % ("FAIL (%d)" % len(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
