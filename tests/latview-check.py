#!/usr/bin/env python3
"""The web face's latency view (gping's place, #161) pings the pane's own targets.

    python3 tests/latview-check.py

No zellij, nothing on the network (a stub `ping` first on PATH):
- the targets out of a pane's args: gping's hosts (its value-taking options
  skipped, @hosts/@role expanded as gen does, --cmd panes not drawn),
  ping's and mtr's one host; nothing that reads as an option.
- the window: gping's -b/--buffer, else a minute.
- ping's lines (iputils, busybox, an unreachable) land in the second their
  seq was sent in; a missing one is a gap; a second run goes on the same line.
- the face: a gping pane draws "latency" on its targets; GET
  /face/api/latency is behind the login (401), answers only for an `on` a
  drawn pane has (404 otherwise), and carries the stub's replies with the
  profile's host name; a ping that can't resolve says why.
- stop_all() leaves no ping running.
"""
import json, os, stat, sys, tempfile, threading, time, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
stub = os.path.join(tmp, "bin")
os.makedirs(stub)
with open(os.path.join(stub, "ping"), "w") as f:     # replies for 1..3, then a held reply; no such host for "nohost"
    f.write("""#!/bin/sh
for a; do t=$a; done
if [ "$t" = nohost ]; then echo "$0: nohost: Name or service not known"; exit 2; fi
echo "PING $t ($t) 56(84) bytes of data."
echo "64 bytes from $t: icmp_seq=1 ttl=64 time=12.5 ms"
echo "64 bytes from $t: icmp_seq=2 ttl=64 time=14.0 ms"
echo "64 bytes from $t: icmp_seq=3 ttl=64 time=13.1 ms"
exec sleep 30
""")
os.chmod(os.path.join(stub, "ping"), 0o755)
os.environ["PATH"] = stub + os.pathsep + os.environ.get("PATH", "")
import latview, webface
import webtabs
class _NoWebTabs:
    """Never the web-only tabs of a real profile: a face here once made the
    maintainer's, ssh to a real fleet host included (#198)."""
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
webtabs.Keeper = _NoWebTabs

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

PROF = {"hosts": [{"name": "nimbus", "role": "brain", "local": True},
                  {"name": "db-box", "role": "work", "ip": "203.0.113.7", "ssh": "db"},
                  {"name": "relay", "role": "server", "ssh": "relay"}]}

# ── the targets ─────────────────────────────────────────────────
T = latview.targets
need("gping @hosts: every host, as gen expands it",
     T({"cmd": "gping", "args": ["@hosts"]}, "gping", PROF) == ["nimbus", "203.0.113.7", "relay"],
     T({"cmd": "gping", "args": ["@hosts"]}, "gping", PROF))
need("gping's value options skipped, flags too",
     T({"cmd": "gping -b 120 --color #33ff44 -s", "args": ["203.0.113.9", "@work"]}, "gping", PROF) == ["203.0.113.9", "db"],
     T({"cmd": "gping -b 120 --color #33ff44 -s", "args": ["203.0.113.9", "@work"]}, "gping", PROF))
need("gping --cmd pings nothing", T({"cmd": "gping", "args": ["--cmd", "curl x"]}, "gping", PROF) is None)
need("ping: its one host", T({"cmd": "ping", "args": ["-c", "5", "-i", "2", "203.0.113.9"]}, "ping", PROF) == ["203.0.113.9"])
need("mtr: its host, past a long option's value",
     T({"cmd": "mtr", "args": ["--report-cycles", "10", "-n", "relay"]}, "mtr", PROF) == ["relay"],
     T({"cmd": "mtr", "args": ["--report-cycles", "10", "-n", "relay"]}, "mtr", PROF))
need("nothing that reads as an option or holds a shell character",
     T({"cmd": "gping", "args": ["a;b", "$(x)", "ok.example"]}, "gping", PROF) == ["ok.example"],
     T({"cmd": "gping", "args": ["a;b", "$(x)", "ok.example"]}, "gping", PROF))
need("no target: not drawn", T({"cmd": "gping", "args": ["@nosuchrole"]}, "gping", PROF) is None)
need("window: gping -b", latview.window({"cmd": "gping", "args": ["-b", "120", "x"]}, "gping") == 120)
need("window: --buffer=", latview.window({"cmd": "gping", "args": ["--buffer=30", "x"]}, "gping") == 30)
need("window: a minute by default", latview.window({"cmd": "ping", "args": ["x"]}, "ping") == latview.WINDOW == 60)
need("labels: a host's ip and ssh name it", latview.labels(PROF).get("203.0.113.7") == "db-box"
     and latview.labels(PROF).get("relay") == "relay")

# ── ping's lines, by second ─────────────────────────────────────
clock = [1000.4]
p = latview.Pinger("203.0.113.7", now=lambda: clock[0])
p.started = p.run = 1000.4
for line in ("PING 203.0.113.7 (203.0.113.7) 56(84) bytes of data.",
             "64 bytes from 203.0.113.7: icmp_seq=1 ttl=64 time=12.3 ms",
             "From 203.0.113.1 icmp_seq=2 Destination Host Unreachable",
             "64 bytes from 203.0.113.7: icmp_seq=4 ttl=64 time=9.75 ms"):
    p.line(line)
clock[0] = 1006.0
need("iputils: replies in their second, an unreachable and a missing one as gaps",
     p.samples(1004) == [12.3, None, None, 9.75, None], p.samples(1004))
b = latview.Pinger("x", now=lambda: clock[0])
b.started = b.run = 1000.0
b.line("64 bytes from 203.0.113.7: seq=0 ttl=64 time=0.081 ms")
b.line("64 bytes from 203.0.113.7: seq=1 ttl=64 time<1 ms")
need("busybox: seq from 0, time<", b.samples(1001) == [0.081, 1.0], b.samples(1001))
p.run, p.base = 1010.2, None                 # the next run (the deadline ended the first)
clock[0] = 1012.0
p.line("64 bytes from 203.0.113.7: icmp_seq=1 ttl=64 time=8.0 ms")
need("a second run goes on the same line", p.samples(1010)[-1] == 8.0 and p.samples(1010)[0] == 12.3, p.samples(1010))
need("at most RING seconds", len(p.samples(1000 + 5 * latview.RING)) == latview.RING)

# ── the face ────────────────────────────────────────────────────
k = ("gping", "", "view")
need("a gping pane draws latency on its targets",
     webface.draws({"cmd": "gping", "args": ["@hosts"]}, k, PROF) == ("latency", "nimbus 203.0.113.7 relay"),
     webface.draws({"cmd": "gping", "args": ["@hosts"]}, k, PROF))
need("a gping running commands streams its pane",
     webface.draws({"cmd": "gping", "args": ["--cmd", "x"]}, k, PROF) == (None, None))

class Gate:
    def ok(self, cookie): return cookie == "t=yes"
    def types(self, cookie): return False
    def revoked(self, cookie): return not self.ok(cookie)
deck = webface.Deck("nosuch", PROF)
deck.touch = lambda: None
deck.version = 1
deck.state = {"tabs": [{"name": "NET", "panes": [{"draws": "latency", "on": "203.0.113.7 nohost"}]}]}
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/face/api/latency?on=" % srv.server_address[1]
def get(on, cookie="t=yes"):
    req = urllib.request.Request(base + urllib.request.quote(on), headers={"Cookie": cookie} if cookie else {})
    try:
        return 200, json.load(urllib.request.urlopen(req, timeout=5))
    except urllib.error.HTTPError as e:
        return e.code, None
need("401 without the login", get("203.0.113.7 nohost", None)[0] == 401)
need("404 for targets no pane pings", get("203.0.113.66")[0] == 404 and not latview._pingers, latview._pingers)
r, end = None, time.time() + 8
while time.time() < end:
    code, r = get("203.0.113.7 nohost")
    got = [v for v in r["targets"][0]["samples"] if v is not None] if code == 200 else []
    if got and r["targets"][1]["error"]:
        break
    time.sleep(0.5)
t0, t1 = r["targets"]
need("the stub's replies, under the profile's name", t0["name"] == "db-box" and 12.5 in t0["samples"], t0)
need("both targets end on one second", r["end"] == int(r["end"]) and len(t0["samples"]) <= latview.RING, r["end"])
need("a ping that can't resolve says why", (t1["error"] or "").startswith("ping: nohost"), t1["error"])
procs = [q.proc for q in latview._pingers.values() if q.proc]
latview.stop_all()
need("stop_all leaves no ping running", procs and all(q.poll() is not None for q in procs), procs)
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page asks /face/api/latency for the pane's on", '"/face/api/latency?on="' in js)
need("and draws it where the pane draws latency", 'p.draws === "latency"' in js and "function drawLat" in js)

if fails:
    print("latview-check: %d failed" % len(fails)); sys.exit(1)
print("latview-check: ok")
