#!/usr/bin/env python3
"""Talking to an agent from the web face (#183).

    python3 tests/webface-agent-check.py

Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
a throwaway zellij web server and the face on ports of their own, with a
stub `claude` (a python script that shows a permission prompt and says what
reached it); the only processes it stops are the ones it started:
- /face/api/agent says which assistant runs in a pane's foreground and in
  which folder; nothing for a pane running something else; only to a login
  that may type;
- the pane's stream carries the choices of the prompt on screen, and none
  for a pane with no prompt;
- POST /face/api/say takes only the face's own JSON from a login that may
  type: several lines arrive as one bracketed paste, then Enter;
- POST /face/api/attach puts a file in the agent's folder under inbox/
  (made with a .gitignore of *), never over one that's there, and says its
  path; refused for a pane with no agent, a watching login, another site.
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

Z = zellij()
if not Z or "--create-token" not in subprocess.run([Z, "web", "--help"], capture_output=True, text=True).stdout:
    print("webface-agent-check: no zellij with web support here, skipped")
    sys.exit(0)

SESS = "agentcheck"
PROFILE = '''
[deck]
session = "%s"
web = true

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "AGENT"
panes = [ { cmd = "sh", args = ["-c", "until [ -x \\"$HOME/.local/bin/claude\\" ]; do sleep 0.2; done; cd \\"$HOME/proj\\" && exec \\"$HOME/.local/bin/claude\\""] } ]

[[tabs]]
name  = "CAT"
panes = [ { cmd = "sh", args = ["-c", "echo PLAIN; exec cat"] } ]
''' % SESS

# the agent: a prompt with choices, then says what reached it (raw, bracketed paste on)
CLAUDE = r'''#!/usr/bin/env python3
import os, sys, tty
out = lambda t: (sys.stdout.write(t + "\r\n"), sys.stdout.flush())
out("Do you want to run ls?")
out("\u276f 1. Yes")
out("  2. No, and tell Claude what to do (esc)")
sys.stdout.write("\x1b[?2004h"); sys.stdout.flush()
tty.setraw(0)
buf, pasted = b"", False
while True:
    b = os.read(0, 4096)
    if not b:
        break
    buf += b
    while True:
        if buf.startswith(b"\x1b[200~") and b"\x1b[201~" in buf:
            i = buf.index(b"\x1b[201~")
            text, buf, pasted = buf[6:i], buf[i + 6:], True
            out("PASTE[" + text.decode().replace("\r", "|").replace("\n", "|") + "]")
            continue
        if buf[:1] == b"\r":
            out("ENTER" + (" after paste" if pasted else "")); buf, pasted = buf[1:], False
            continue
        if buf[:1] in (b"1", b"2"):
            out("CHOSE " + buf[:1].decode()); buf = buf[1:]
            continue
        if buf and not buf.startswith(b"\x1b"):
            out("OTHER " + repr(buf)); buf = b""
        break
'''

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

def req(port, method, path, body=None, headers=None, timeout=60):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request(method, path, body, headers or {})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data

def wait_port(port, secs=20):
    end = time.time() + secs
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close(); return True
        except OSError:
            time.sleep(0.2)
    return False

signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))
try:
    with Probe(PROFILE, session=SESS) as z:
        env = dict(z.env, PHOSPHOR_WEB_NO_SCOPE="1")
        bin_ = os.path.join(z.home, ".local", "bin")
        os.makedirs(bin_, exist_ok=True)
        proj = os.path.join(z.home, "proj")        # the pane waits for the stub: the folder first
        os.makedirs(proj, exist_ok=True)
        with open(os.path.join(bin_, "claude.tmp"), "w") as f:
            f.write(CLAUDE)
        os.chmod(os.path.join(bin_, "claude.tmp"), 0o755)
        os.rename(os.path.join(bin_, "claude.tmp"), os.path.join(bin_, "claude"))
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
            c = http.client.HTTPConnection("127.0.0.1", FACEP, timeout=20)
            c.request("POST", "/command/login", json.dumps({"auth_token": tok, "remember_me": True}).encode(),
                      {"Content-Type": "application/json"})
            r = c.getresponse(); r.read()
            ck = next((v for k, v in r.getheaders() if k.lower() == "set-cookie" and "session_token=" in v), "")
            c.close()
            return ck.split(";")[0]
        cookie = login("--create-token")
        need("a login that may type", cookie.startswith("session_token="), cookie)
        watcher = login("--create-read-only-token")
        need("and one that only watches", watcher.startswith("session_token=") and watcher != cookie, watcher)

        st = {}
        end = time.time() + 30
        while time.time() < end:
            s, b = req(FACEP, "GET", "/face/api/state", headers={"Cookie": cookie})
            st = json.loads(b) if s == 200 else {}
            tabs = {t["name"]: t for t in st.get("tabs", [])}
            if all(tabs.get(n) and tabs[n]["panes"] and tabs[n]["panes"][0].get("id") is not None for n in ("AGENT", "CAT")):
                break
            time.sleep(0.5)
        tabs = {t["name"]: t for t in st.get("tabs", [])}
        aid, cid = tabs["AGENT"]["panes"][0]["id"], tabs["CAT"]["panes"][0]["id"]

        def screen(pid):
            return subprocess.run([Z, "--config", z.config, "-s", SESS, "action", "dump-screen", "-p",
                                   "terminal_%d" % pid], env=env, capture_output=True, text=True).stdout
        def wait_screen(pid, what, secs=10):
            end = time.time() + secs
            txt = ""
            while time.time() < end:
                txt = screen(pid)
                if what in txt:
                    return txt
                time.sleep(0.3)
            return txt
        need("the stub agent is up", "Do you want to run ls?" in wait_screen(aid, "Do you want"))

        # ── which agent, where ──
        s, b = req(FACEP, "GET", "/face/api/agent?pane=%d" % aid, headers={"Cookie": cookie})
        m = json.loads(b) if s == 200 else {}
        need("the agent's name, past its interpreter", m.get("agent") == "claude", b[:200])
        need("and its folder", os.path.realpath(m.get("folder") or "") == os.path.realpath(proj), b[:200])
        s, b = req(FACEP, "GET", "/face/api/agent?pane=%d" % cid, headers={"Cookie": cookie})
        need("nothing for a pane running cat", s == 200 and json.loads(b).get("agent") is None, b[:200])
        need("not to a login that only watches",
             req(FACEP, "GET", "/face/api/agent?pane=%d" % aid, headers={"Cookie": watcher})[0] == 403)
        need("not for a pane the face doesn't show",
             req(FACEP, "GET", "/face/api/agent?pane=9999", headers={"Cookie": cookie})[0] == 404)

        # ── the prompt's choices, in the pane's stream ──
        def first_msg(pid):
            c = http.client.HTTPConnection("127.0.0.1", FACEP, timeout=15)
            c.request("GET", "/face/api/pane/%d" % pid, headers={"Cookie": cookie})
            r = c.getresponse()
            try:
                while True:
                    l = r.fp.readline()
                    if not l:
                        return {}
                    if l.startswith(b"data: "):
                        return json.loads(l[6:])
            finally:
                c.close()
        m = first_msg(aid)
        need("the stream carries the prompt's choices",
             [c["n"] for c in m.get("choices", [])] == ["1", "2"] and m["choices"][0]["text"] == "Yes", m.get("choices"))
        need("none for a pane with no prompt", first_msg(cid).get("choices") == [], None)

        # ── say ──
        sh = {"Content-Type": "application/json", "X-Phosphor-Face": "say", "Cookie": cookie}
        say = lambda body, h=sh: req(FACEP, "POST", "/face/api/say", json.dumps(body).encode(), h)
        msg = {"pane": aid, "web": None, "text": "first line\nsecond line"}
        need("no say without the face's header", say(msg, dict(sh, **{"X-Phosphor-Face": "type"}))[0] == 403)
        need("nor from another site", say(msg, dict(sh, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", say(msg, dict(sh, Cookie=watcher))[0] == 403)
        need("nor for a pane the face doesn't show", say(dict(msg, pane=9999))[0] == 404)
        need("nor with a raw escape in it", say(dict(msg, text="hi\x1b[2J"))[0] == 400)
        need("nor nothing at all", say(dict(msg, text="  \n "))[0] == 400)
        s, b = say(msg)
        need("it's sent", s == 200, b[:200])
        txt = wait_screen(aid, "ENTER")
        need("both lines arrive as one paste", "PASTE[first line|second line]" in txt, txt[-400:])
        need("then Enter", "ENTER after paste" in txt, txt[-400:])
        s, _ = req(FACEP, "POST", "/face/api/pane/%d/keys" % aid, json.dumps({"text": "1", "keys": []}).encode(),
                   {"Content-Type": "application/json", "X-Phosphor-Face": "type", "Cookie": cookie})
        need("a choice's button types its number", s == 200 and "CHOSE 1" in wait_screen(aid, "CHOSE 1"))

        # ── attach ──
        ah = {"Content-Type": "application/octet-stream", "X-Phosphor-Face": "attach", "Cookie": cookie,
              "X-File-Name": "shot%20one.png"}
        att = lambda q, body=b"\x89PNG fake", h=ah: req(FACEP, "POST", "/face/api/attach" + q, body, h)
        need("no attach without the face's header", att("?pane=%d" % aid, h=dict(ah, **{"X-Phosphor-Face": "upload"}))[0] == 403)
        need("nor from another site", att("?pane=%d" % aid, h=dict(ah, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", att("?pane=%d" % aid, h=dict(ah, Cookie=watcher))[0] == 403)
        need("nor for a pane with no agent", att("?pane=%d" % cid)[0] == 409)
        need("nor for a pane the face doesn't show", att("?pane=9999")[0] == 404)
        s, b = att("?pane=%d" % aid)
        m = json.loads(b) if s == 200 else {}
        need("it lands in the agent's inbox/, its path from the folder", m.get("path") == "inbox/shot one.png", b[:200])
        f = os.path.join(proj, "inbox", "shot one.png")
        need("with what was sent", os.path.isfile(f) and open(f, "rb").read() == b"\x89PNG fake")
        gi = os.path.join(proj, "inbox", ".gitignore")
        need("the inbox keeps itself out of git", os.path.isfile(gi) and "*" in open(gi).read().split())
        s, b = att("?pane=%d" % aid, b"second")
        need("never over a file that's there", s == 200 and json.loads(b).get("path") == "inbox/shot one-2.png"
             and open(f, "rb").read() == b"\x89PNG fake", b[:200])
        need("nothing escapes the inbox",
             att("?pane=%d" % aid, h=dict(ah, **{"X-File-Name": "..%2F..%2Fevil"}))[0] == 200
             and not os.path.exists(os.path.join(z.home, "evil")) and os.path.exists(os.path.join(proj, "inbox", "evil")))
finally:
    stop_all()

print("webface-agent-check: %s" % ("FAIL (%d)" % len(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
