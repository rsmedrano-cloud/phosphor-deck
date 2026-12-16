#!/usr/bin/env python3
"""ASK and MIC from the web face, over the pane on screen (#148).

    python3 tests/webface-ask-check.py

Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
a throwaway zellij web server and the face on ports of their own, with a
stub assistant, a stub ffmpeg and a stub whisper first in PATH (no real
assistant is ever asked); the only processes it stops are the ones it
started:
- the state says who'd answer an ASK and how long MIC records;
- POST /face/api/ask takes only the face's own JSON, from a login that may
  type; over a pane, its screen and its tab go along (Alt-q's own
  context); a "MISSING:" answer can be saved as a request, once, by the
  deck from the answer it kept, never from text the page sends;
- POST /face/api/voice takes only the face's own sound, from a login that
  may type, for a pane the face shows; what whisper writes down is typed
  into that pane without Enter.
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
    print("webface-ask-check: no zellij with web support here, skipped")
    sys.exit(0)

SESS = "askcheck"
PROFILE = '''
[deck]
session = "%s"
web = true

[[hosts]]
name = "box"
role = "brain"
local = true

[voice]
enabled = true
max_seconds = 42
whisper = "whisper-cli"
model = "MODEL"

[[tabs]]
name  = "CAT"
panes = [ { cmd = "sh", args = ["-c", "echo SCREEN-MARK-42; exec cat"] } ]
''' % SESS

# the assistant: says what reached it, and asks for something Phosphor lacks
CLAUDE = r'''#!/bin/sh
for a; do q="$a"; done
case "$q" in *SCREEN-MARK-42*) echo "saw the pane";; *) echo "no pane";; esac
case "$q" in *"tab CAT"*) echo "and its tab";; esac
echo "MISSING: a teleporter"
'''
FFMPEG = r'''#!/bin/sh
while [ $# -gt 1 ]; do [ "$1" = "-i" ] && in="$2"; shift; done
cp "$in" "$1"
'''
WHISPER = r'''#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = "-f" ] && f="$2"; shift; done
cat "$f"; echo; echo "[BLANK_AUDIO]"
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
    with Probe(PROFILE.replace("MODEL", "/nonexistent"), session=SESS) as z:
        env = dict(z.env, PHOSPHOR_WEB_NO_SCOPE="1")
        bin_ = os.path.join(z.home, ".local", "bin")
        os.makedirs(bin_, exist_ok=True)
        for name, body in (("claude", CLAUDE), ("ffmpeg", FFMPEG), ("whisper-cli", WHISPER)):
            with open(os.path.join(bin_, name), "w") as f:
                f.write(body)
            os.chmod(os.path.join(bin_, name), 0o755)
        model = os.path.join(z.home, "model.bin")
        open(model, "w").write("stub")
        with open(env["PHOSPHOR_PROFILE"], "w") as f:
            f.write(PROFILE.replace("MODEL", model))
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

        pid, state = None, {}
        end = time.time() + 20
        while time.time() < end and pid is None:
            st, body = req(FACEP, "GET", "/face/api/state", headers={"Cookie": cookie})
            state = json.loads(body) if st == 200 else {}
            pid = next((p["id"] for t in state.get("tabs", []) if t["name"] == "CAT" for p in t["panes"]), None)
            if pid is None:
                time.sleep(0.5)
        need("the CAT tab's pane is in the state", pid is not None, state.get("tabs"))
        need("the state says who'd answer an ASK", state.get("ask") == "claude", state.get("ask"))
        need("and how long MIC records ([voice] max_seconds)", state.get("mic") == 42, state.get("mic"))
        screen = lambda: subprocess.run([Z, "--session", SESS, "action", "dump-screen", "-p", "terminal_%d" % pid],
                                        env=env, capture_output=True, text=True).stdout
        end = time.time() + 15
        while time.time() < end and "SCREEN-MARK-42" not in screen():
            time.sleep(0.3)

        # ── ASK ──
        face = {"Content-Type": "application/json", "X-Phosphor-Face": "ask", "Cookie": cookie}
        ask = lambda m, h=face: req(FACEP, "POST", "/face/api/ask", json.dumps(m).encode(), h)
        need("no ASK without a login", ask({"question": "hi"}, dict(face, Cookie=""))[0] == 401)
        need("nor without the face's header", ask({"question": "hi"}, dict(face, **{"X-Phosphor-Face": "type"}))[0] == 403)
        need("nor from another site", ask({"question": "hi"}, dict(face, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", ask({"question": "hi"}, dict(face, Cookie=watcher))[0] == 403)
        need("nor an empty question", ask({"question": "  "})[0] == 400)
        need("nor a pane the face doesn't show", ask({"question": "hi", "pane": 9999})[0] == 404)
        need("the API's GET asks nothing", req(FACEP, "GET", "/face/api/ask", headers={"Cookie": cookie})[0] == 405)

        st, body = ask({"question": "why so quiet?\nreally", "pane": pid, "web": None})
        m = json.loads(body) if st == 200 else {}
        need("over a pane, its screen goes along", st == 200 and "saw the pane" in m.get("answer", ""), body[:300])
        need("and its tab (the deck's own context)", "and its tab" in m.get("answer", ""), m.get("answer"))
        need("the MISSING line comes apart, as a request",
             m.get("request") == "a teleporter" and "MISSING" not in m.get("answer", ""), m)
        st2, body2 = ask({"question": "and in general?"})
        m2 = json.loads(body2) if st2 == 200 else {}
        need("with no pane, just the question", st2 == 200 and "no pane" in m2.get("answer", ""), body2[:300])

        saveh = face
        need("SAVE AS REQUEST takes only an answer the deck kept",
             req(FACEP, "POST", "/face/api/ask/request", json.dumps({"id": "deadbeef"}).encode(), saveh)[0] == 404)
        need("and not from a login that only watches",
             req(FACEP, "POST", "/face/api/ask/request", json.dumps({"id": m.get("id")}).encode(),
                 dict(saveh, Cookie=watcher))[0] == 403)
        st, _ = req(FACEP, "POST", "/face/api/ask/request", json.dumps({"id": m.get("id")}).encode(), saveh)
        need("it saves", st == 200, st)
        need("once", req(FACEP, "POST", "/face/api/ask/request", json.dumps({"id": m.get("id")}).encode(), saveh)[0] == 404)
        nb = subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "notes"], env=env,
                            capture_output=True, text=True).stdout
        need("the notebook has it: an idea, the request", "Request: a teleporter" in nb, nb[-500:])

        # ── MIC ──
        vh = {"Content-Type": "audio/webm", "X-Phosphor-Face": "voice", "Cookie": cookie}
        voice = lambda q, body=b"lights on please", h=vh: req(FACEP, "POST", "/face/api/voice" + q, body, h)
        need("no MIC without the face's header", voice("?pane=%d" % pid, h=dict(vh, **{"X-Phosphor-Face": "ask"}))[0] == 403)
        need("nor anything but sound", voice("?pane=%d" % pid, h=dict(vh, **{"Content-Type": "application/json"}))[0] == 403)
        need("nor from another site", voice("?pane=%d" % pid, h=dict(vh, Origin="https://evil.example"))[0] == 403)
        need("nor from a login that only watches", voice("?pane=%d" % pid, h=dict(vh, Cookie=watcher))[0] == 403)
        need("nor for a pane the face doesn't show", voice("?pane=9999")[0] == 404)
        need("nor with no pane at all", voice("")[0] == 404)
        st, body = voice("?pane=%d" % pid)
        m = json.loads(body) if st == 200 else {}
        need("whisper's words come back, its [sounds] left out", st == 200 and m.get("text") == "lights on please", body[:300])
        end = time.time() + 10
        txt = ""
        while time.time() < end:
            txt = screen()
            if "lights on please" in txt:
                break
            time.sleep(0.3)
        rows = [l for l in txt.splitlines() if "lights on please" in l]
        need("and are typed into the pane", bool(rows), txt[-300:])
        time.sleep(1)
        txt = screen()
        need("without Enter: cat hasn't echoed them back", txt.count("lights on please") == 1, txt[-300:])
finally:
    stop_all()

print("webface-ask-check: %s" % ("FAIL (%d)" % len(fails) if fails else "ok"))
sys.exit(1 if fails else 0)
