#!/usr/bin/env python3
"""The web face's containers view (ctop's place, #160) reads a machine's
containers.

    python3 tests/ctrview-check.py

No real docker, no ssh: a made-up `docker` first in PATH answers.
- sizes and percentages as docker and podman print them (MiB, kB, GB, --).
- the listing and one `stats --no-stream` read together: running first,
  busiest first; health apart from the uptime; numbers only for the running.
- a stats that hangs costs its numbers, not the list.
- no engine, or a broken `ps`, says so instead of an empty list.
- a host that isn't the profile's is refused; the reading is served again
  within FRESH instead of read anew.
- GET /face/api/containers: behind the login (401 without), 404 for a host
  the profile doesn't have, the reading with it.
"""
import json, os, stat, sys, tempfile, threading, time, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
import ctrview, webface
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

# ── what the engines print ──────────────────────────────────────
need("binary units", ctrview.size("12MiB") == 12 * 1024 ** 2 and ctrview.size("1.5GiB") == int(1.5 * 1024 ** 3))
need("decimal units (podman)", ctrview.size("512kB") == 512000 and ctrview.size("2GB") == 2 * 10 ** 9)
need("bytes and nonsense", ctrview.size("0B") == 0 and ctrview.size("--") is None and ctrview.size("") is None)
need("percentages", ctrview.pct("3.25%") == 3.25 and ctrview.pct("--") is None)
st = ctrview.parse_stats("web\t1.50%\t12MiB / 1GiB\t1.17%\nbad line\n")
need("a stats line", st == {"web": {"cpu": 1.5, "mem": 12 * 1024 ** 2, "mem_limit": 1024 ** 3, "mem_pct": 1.17}}, st)

# ── a made-up docker ────────────────────────────────────────────
bin_ = os.path.join(tmp, "bin")
os.makedirs(bin_)
FAKE = r"""#!/bin/sh
case "$1 $2" in
  "ps -q") exit 0 ;;
  "ps -a") [ -n "$PS_FAIL" ] && { echo "permission denied while trying to connect"; exit 1; }
           printf 'web\trunning\tUp 3 days (healthy)\tcaddy:2\n'
           printf 'db\trunning\tUp 2 hours (unhealthy)\tpostgres:16\n'
           printf 'job\texited\tExited (0) 4 hours ago\tbusybox\n'
           printf 'cron\texited\tExited (137) 40 minutes ago\tbusybox\n'
           printf 'new\trunning\tUp 5 seconds (health: starting)\tredis:7\n' ;;
  "stats --no-stream") [ -n "$STATS_HANG" ] && sleep 30
           printf 'web\t0.40%%\t20MiB / 1GiB\t1.95%%\n'
           printf 'db\t7.25%%\t300MiB / 1GiB\t29.30%%\n'
           printf 'new\t--\t--\t--\n' ;;
esac
"""
with open(os.path.join(bin_, "docker"), "w") as f:
    f.write(FAKE)
os.chmod(os.path.join(bin_, "docker"), stat.S_IRWXU)
PATH = os.environ["PATH"]
os.environ["PATH"] = bin_ + os.pathsep + PATH

r = ctrview.fetch("nimbus", None)
names = [c["name"] for c in r["containers"]]
need("a good reading", r["engine"] == "docker" and r["problem"] is None and r["total"] == 5 and r["running"] == 3, r)
need("running first, busiest first, then the rest", names == ["db", "web", "new", "cron", "job"], names)
c = {c["name"]: c for c in r["containers"]}
need("health apart from the uptime", c["web"]["since"] == "3 days" and c["web"]["health"] == "healthy"
     and c["db"]["health"] == "unhealthy" and c["new"]["health"] == "starting", c["web"])
need("numbers for the running", c["db"]["cpu"] == 7.25 and c["db"]["mem"] == 300 * 1024 ** 2, c["db"])
need("none for the stopped, none where stats says --", c["job"]["cpu"] is None and c["new"]["cpu"] is None)
need("the exit code and its tag", c["cron"]["exit"] == 137 and c["cron"]["tag"] == "exit 137"
     and c["job"]["tag"] == "exited", (c["cron"], c["job"]))
need("totals", r["cpu"] == 7.65 and r["mem"] == 320 * 1024 ** 2, (r["cpu"], r["mem"]))

ctrview.STATS_T = 1
os.environ["STATS_HANG"] = "1"
t0 = time.time()
r = ctrview.fetch("nimbus", None)
need("a hung stats costs its numbers, not the list", r["total"] == 5 and r["problem"] is None
     and r["cpu"] is None and time.time() - t0 < 8, (r["total"], r["cpu"], time.time() - t0))
del os.environ["STATS_HANG"]

os.environ["PS_FAIL"] = "1"
r = ctrview.fetch("nimbus", None)
need("a broken ps says why", r["containers"] == [] and "permission denied" in (r["problem"] or ""), r["problem"])
del os.environ["PS_FAIL"]

bare = os.path.join(tmp, "bare")                   # a shell, and no engine at all
os.makedirs(bare)
os.symlink("/bin/sh", os.path.join(bare, "sh"))
os.environ["PATH"] = bare
r = ctrview.fetch("nimbus", None)
os.environ["PATH"] = bin_ + os.pathsep + PATH
need("no engine says so", r["engine"] is None and "no docker or podman" in (r["problem"] or ""), r)

# ── the profile's hosts only; served again within FRESH ─────────
PROF = {"hosts": [{"name": "nimbus", "local": True}, {"name": "db-box", "ssh": "db-box"}]}
need("a host the profile doesn't have is refused", ctrview.read(PROF, "elsewhere") is None)
a = ctrview.read(PROF, None)
need("no host: the brain", a["host"] == "nimbus" and a["total"] == 5, a["host"])
need("served again within FRESH", ctrview.read(PROF, "nimbus") is a)
d = ctrview.read(PROF, "db-box", demo=True)
need("another host is its own reading", d is not a and d["host"] == "db-box")

# ── the endpoint ────────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie == "t=yes"
    def types(self, cookie): return False
    def revoked(self, cookie): return not self.ok(cookie)
deck = webface.Deck("nosuch", PROF)
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/face/api/containers" % srv.server_address[1]
def get(url):
    try:
        resp = urllib.request.urlopen(urllib.request.Request(url, headers={"Cookie": "t=yes"}), timeout=10)
        return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, None
try:
    urllib.request.urlopen(base, timeout=5)
    need("401 without the login", False)
except urllib.error.HTTPError as e:
    need("401 without the login", e.code == 401, e.code)
code, body = get(base)
need("with it: the brain's containers", code == 200 and body["host"] == "nimbus" and body["total"] == 5, (code, body))
code, _ = get(base + "?host=elsewhere")
need("404 for a host the profile doesn't have", code == 404, code)
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page asks /face/api/containers", '"/face/api/containers"' in js)
need("for the pane's host", "containersView(v, p.on)" in js)

if fails:
    print("ctrview-check: %d failed" % len(fails)); sys.exit(1)
print("ctrview-check: ok")
