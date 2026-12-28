#!/usr/bin/env python3
"""The web face's composer for an assistant over ssh (#194).

    python3 tests/webface-remote-agent-check.py

No zellij, no network: a stand-in `ssh` on PATH runs the remote command
with sh in a far-side HOME of its own (the host's ~/.cache/phosphor/place
note written here, as place's script writes it, #193).
- place.remote_of reads the KEY back out of what place.wrap made, and
  nothing out of any other argv;
- remote_agent: the far side's note read over the pane's ssh target, a
  known assistant past its interpreter, nothing for a shell or a dead host,
  asked at most every REMOTE_FRESH seconds;
- agent_at: a local foreground as before, an ssh pane's assistant with its
  host;
- send_remote: the file in its folder's inbox/ there (made with a .gitignore
  of *), name-2 when name is taken, a short body leaves nothing;
- the endpoints: GET agent names the host; POST attach lands the file on
  the far side and says where.
"""
import io, json, os, stat, subprocess, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith("ZELLIJ")]:
    del os.environ[k]                        # never the live deck's session
os.environ["HOME"] = os.path.join(tmp, "brain")
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_PROFILE"] = os.path.join(tmp, "deck.toml")
FAR = os.path.join(tmp, "far")               # db-box's HOME
os.makedirs(os.path.join(FAR, ".cache", "phosphor", "place"))
os.makedirs(os.path.join(FAR, "work", "nimbus"))
bindir = os.path.join(tmp, "bin")
os.makedirs(bindir)
LOG = os.path.join(tmp, "ssh.log")
open(os.path.join(bindir, "ssh"), "w").write("""#!/bin/sh
# a stand-in ssh: options skipped, the host noted, the command run with sh in the far HOME
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -t) shift ;; *) break ;; esac; done
host=$1; shift
echo "$host" >> %s
[ "$host" = "db-box" ] || { echo "ssh: connect to host $host: refused" >&2; exit 255; }
cd %s && HOME=%s exec sh -c "$*"
""" % (LOG, FAR, FAR))
os.chmod(os.path.join(bindir, "ssh"), 0o755)
os.environ["PATH"] = bindir + os.pathsep + os.environ["PATH"]
open(os.environ["PHOSPHOR_PROFILE"], "w").write('[deck]\nsession = "nosuch-remote"\n')

import place, webface, webtabs, fileview, edit
fails = []
def need(what, ok, got=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or got is None else ": %r" % (got,)))
    if not ok:
        fails.append(what)

# ── which ssh pane, which KEY ────────────────────────────────────
argv = place.wrap(["ssh", "-t", "db-box"], "NIMBUS.1", "deck")
need("remote_of: the KEY back out of what wrap made", place.remote_of(argv) == ("db-box", "deck.NIMBUS.1"), argv[:3])
need("remote_of: nothing out of a bare ssh, a shell, an assistant",
     all(place.remote_of(a) is None for a in (["ssh", "-t", "db-box"], ["bash", "-l"], ["claude"], [],
                                             ["ssh", "-t", "db-box", "echo bm90IGEgcGxhY2U= | base64 -d"])))

# ── the far side's note ──────────────────────────────────────────
NOTE = os.path.join(FAR, ".cache", "phosphor", "place", "deck.NIMBUS.1")
open(NOTE, "w").write("%s/work/nimbus\nnode\n/usr/local/bin/claude\n--continue\n" % FAR)
got = webface.remote_agent("db-box", "deck.NIMBUS.1")
need("remote_agent: claude past node, in its folder there", got == ("claude", FAR + "/work/nimbus"), got)
open(LOG, "w").close()
webface.remote_agent("db-box", "deck.NIMBUS.1")
need("remote_agent: asked at most every REMOTE_FRESH seconds", open(LOG).read() == "")
webface._remote.clear()
open(NOTE, "w").write("%s/work/nimbus\n" % FAR)
need("remote_agent: the shell itself in the foreground, nothing", webface.remote_agent("db-box", "deck.NIMBUS.1") == (None, None))
webface._remote.clear()
need("remote_agent: a host that doesn't answer, nothing", webface.remote_agent("nimbus-box", "deck.NIMBUS.1") == (None, None))

# ── agent_at ─────────────────────────────────────────────────────
fgs = {}
edit.foreground = lambda pid, sess=None: fgs.get(pid)
fgs[2] = (argv, "/home/x")
fgs[3] = (["bash"], "/home/x")
webface._remote.clear()
open(NOTE, "w").write("%s/work/nimbus\nclaude\n" % FAR)
fgs[1] = (["/usr/bin/node", "/usr/local/bin/claude"], "/home/x")
need("agent_at: on the brain, no host", webface.agent_at(1, "deck") == ("claude", "/home/x", None), webface.agent_at(1, "deck"))
need("agent_at: over ssh, its host", webface.agent_at(2, "deck") == ("claude", FAR + "/work/nimbus", "db-box"), webface.agent_at(2, "deck"))
need("agent_at: a shell, nothing", webface.agent_at(3, "deck") == (None, None, None))

# ── a file into its inbox there ─────────────────────────────────
inbox = os.path.join(FAR, "work", "nimbus", "inbox")
n = webface.send_remote("db-box", FAR + "/work/nimbus", "shot one.png", io.BytesIO(b"PNG" * 1000), 3000)
need("send_remote: in inbox/ there, under its name", n == "shot one.png" and open(os.path.join(inbox, n), "rb").read() == b"PNG" * 1000, n)
need("send_remote: a new inbox gets a .gitignore of *", open(os.path.join(inbox, ".gitignore")).read().splitlines()[-1] == "*")
n2 = webface.send_remote("db-box", FAR + "/work/nimbus", "shot one.png", io.BytesIO(b"x"), 1)
need("send_remote: never over one that's there: name-2", n2 == "shot one-2.png" and open(os.path.join(inbox, "shot one.png"), "rb").read() == b"PNG" * 1000, n2)
n3 = webface.send_remote("db-box", FAR + "/work/nimbus", "../../evil's $(name)", io.BytesIO(b"y"), 1)
need("send_remote: a name is a name: no way up, nothing run", n3 == "evil's $(name)" and os.path.exists(os.path.join(inbox, n3)), n3)
try:
    webface.send_remote("db-box", FAR + "/work/nimbus", "short.bin", io.BytesIO(b"abc"), 10)
    need("send_remote: a short body is refused", False)
except fileview.Refused as e:
    need("send_remote: a short body is refused, leaves nothing", e.code in (400, 409) and not os.path.exists(os.path.join(inbox, "short.bin")), (e.code, e.why))
try:
    webface.send_remote("nimbus-box", "/x", "a", io.BytesIO(b"a"), 1)
    need("send_remote: a host that doesn't answer", False)
except fileview.Refused as e:
    need("send_remote: a host that doesn't answer says so", e.code == 502 and "refused" in e.why, (e.code, e.why))

# ── the endpoints ───────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Keeper:
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
webtabs.Keeper = Keeper
deck = webface.Deck("nosuch-remote", {})
deck.touch = lambda: None
H = webface.handler_for(deck, Gate(), 1, "nosuch-remote")
H.pane_of = lambda self, m: ("nosuch-remote", int(m["pane"])) if m.get("pane") is not None else None
srv = webface.Server(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
api = "http://127.0.0.1:%d/face/api/" % srv.server_address[1]
def call(path, data=None, headers=None, cookie="t=yes"):
    h = dict(headers or {}, Cookie=cookie)
    try:
        r = urllib.request.urlopen(urllib.request.Request(api + path, data=data, headers=h), timeout=30)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("agent?pane=2")
need("GET agent: the assistant over ssh, its folder there and its host",
     code == 200 and body == {"agent": "claude", "folder": FAR + "/work/nimbus", "host": "db-box"}, (code, body))
code, body = call("agent?pane=1")
need("GET agent: one on the brain has no host", code == 200 and body["host"] is None and body["agent"] == "claude", body)
code, body = call("attach?pane=2", b"hello", {"Content-Type": "application/octet-stream", "X-Phosphor-Face": "attach",
                                              "X-File-Name": "notes.txt"})
need("POST attach: into inbox/ on the far side, says where",
     code == 200 and body == {"path": "inbox/notes.txt", "name": "notes.txt", "host": "db-box"}
     and open(os.path.join(inbox, "notes.txt")).read() == "hello", (code, body))
code, body = call("attach?pane=2", b"hello", {"Content-Type": "application/octet-stream", "X-Phosphor-Face": "attach",
                                              "X-File-Name": "no.txt"}, cookie="t=watch")
need("POST attach: a login that only watches sends nothing", code == 403 and not os.path.exists(os.path.join(inbox, "no.txt")))
srv.shutdown()

js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page names the host in the box and where the file went",
     '(ui.host ? " on " + ui.host : "")' in js and '(m.host ? m.host + ":" : "")' in js)

print("\n%d failed" % len(fails) if fails else "\nall ok")
sys.exit(1 if fails else 0)
