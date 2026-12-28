#!/usr/bin/env python3
"""The web face's system view (btop's place, #159) reads the brain itself.

    python3 tests/sysview-check.py

No zellij, no ssh:
- /proc/stat: whole machine then each core; busy % from two readings
  (iowait counts as idle).
- /proc/meminfo: used is total - available; swap from SwapFree.
- disks: only real filesystems (an rclone fuse mount, tmpfs, overlay never
  touched: a dead one would hang), one per device, / first.
- processes: a /proc/PID/stat line whose name holds spaces and parens;
  CPU % from tick deltas; a reused pid with a new name starts at 0.
- read() on this machine: the shape the page draws, served again within a
  second instead of read anew.
- GET /face/api/system: behind the login (401 without), the reading plus
  the profile's warn/bad lines.
"""
import json, os, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
import sysview, webface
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

# ── CPU ─────────────────────────────────────────────────────────
A = "cpu  100 0 100 700 100 0 0 0 0 0\ncpu0 50 0 50 350 50 0 0 0 0 0\ncpu1 50 0 50 350 50 0 0 0 0 0\nintr 1 2 3\n"
B = "cpu  200 0 200 1300 300 0 0 0 0 0\ncpu0 150 0 150 350 100 0 0 0 0 0\ncpu1 50 0 50 900 200 0 0 0 0 0\nintr 1 2 3\n"
a, b = sysview.cpu_times(A), sysview.cpu_times(B)
need("the machine, then each core", len(a) == 3, a)
need("iowait counts as idle", a[0] == (200, 1000), a[0])
pct = sysview.cpu_pcts(a, b)
need("busy % between two readings", pct == [20.0, 80.0, 0.0], pct)
need("no earlier reading: no numbers", sysview.cpu_pcts(None, b) == [])

# ── memory ──────────────────────────────────────────────────────
m = sysview.memory("MemTotal: 1000 kB\nMemFree: 100 kB\nMemAvailable: 400 kB\nBuffers: 10 kB\n"
                   "Cached: 90 kB\nSwapTotal: 200 kB\nSwapFree: 50 kB\n")
need("used is total - available", m["total"] == 1024000 and m["used"] == 600 * 1024, m)
need("swap used from SwapFree", m["swap_total"] == 200 * 1024 and m["swap_used"] == 150 * 1024, m)
need("cache is buffers + cached", m["cached"] == 100 * 1024, m)

# ── disks ───────────────────────────────────────────────────────
MOUNTS = """/dev/sda2 / ext4 rw 0 0
proc /proc proc rw 0 0
tmpfs /run tmpfs rw 0 0
/dev/sda1 /boot/efi vfat rw 0 0
overlay /var/lib/docker/x overlay rw 0 0
nimbus: /home/u/fleet/nimbus fuse.rclone rw 0 0
/dev/sdb1 /mnt/My\\040Media ntfs3 rw 0 0
/dev/sda2 /home ext4 rw 0 0
"""
asked = []
class S:
    f_frsize, f_blocks, f_bfree, f_bavail = 4096, 1000, 400, 300
def stat(p):
    asked.append(p)
    return S()
ds = sysview.disks(MOUNTS, stat)
need("only real filesystems are asked", sorted(asked) == ["/", "/boot/efi", "/mnt/My Media"], asked)
need("one per device, / first", [d["mount"] for d in ds] == ["/", "/boot/efi", "/mnt/My Media"], ds)
need("percent as df counts it (used over used + available)", ds[0]["pct"] == round(100 * 600 / 900, 1), ds[0])

# ── processes ───────────────────────────────────────────────────
line = "42 (tmux: client (x)) S 1 42 42 0 -1 4194560 100 0 0 0 30 20 0 0 20 0 1 0 100 1000 25 18446744073709551615"
name, st, ticks, rss = sysview.proc_stat(line)
need("a name with spaces and parens", name == "tmux: client (x)", name)
need("state, ticks (utime + stime), rss", (st, ticks, rss) == ("S", 50, 25 * sysview.PAGE), (st, ticks, rss))
T = sysview.TICK
prev = {1: ("busy", "R", 0, 4096), 2: ("idle", "S", 10, 8192), 3: ("old", "S", 0, 0)}
now = {1: ("busy", "R", T, 4096), 2: ("idle", "S", 10, 8192), 3: ("new", "S", 5 * T, 0), 4: ("fresh", "S", T, 0)}
rows = sysview.busiest(prev, now, 2.0, 8192 * 100)
by = {r["pid"]: r for r in rows}
need("CPU % from tick deltas", by[1]["cpu"] == 50.0, by[1])
need("busiest first", rows[0]["pid"] == 1, rows)
need("a reused pid with a new name starts at 0", by[3]["cpu"] == 0.0, by[3])
need("memory % of the machine", by[2]["mem"] == 1.0, by[2])

# ── this machine ────────────────────────────────────────────────
s = sysview.read()
need("a reading has what the page draws", all(k in s for k in
     ("host", "cpu", "cores", "load", "tasks", "memory", "disks", "procs", "uptime")), sorted(s))
need("one number per core", len(s["cores"]) == (os.cpu_count() or len(s["cores"])), (len(s["cores"]), os.cpu_count()))
need("percentages in range", all(0 <= c <= 100 for c in [s["cpu"]] + s["cores"]), s["cores"])
need("processes found", 0 < len(s["procs"]) <= sysview.TOP and s["tasks"] >= len(s["procs"]), s["tasks"])
need("served again within a second", sysview.read() is s)

# ── the endpoint ────────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie == "t=yes"
    def types(self, cookie): return False
    def revoked(self, cookie): return not self.ok(cookie)
deck = webface.Deck("nosuch", {"alerts": {"disk": [70, 85]}})
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/face/api/system" % srv.server_address[1]
try:
    urllib.request.urlopen(url, timeout=5)
    need("401 without the login", False)
except urllib.error.HTTPError as e:
    need("401 without the login", e.code == 401, e.code)
r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Cookie": "t=yes"}), timeout=5))
need("with it: the reading", r.get("host") == s["host"] and "procs" in r, sorted(r))
need("and the warn/bad lines, the profile's", set(r.get("limits", {})) == {"cpu", "ram", "disk"}
     and r["limits"]["disk"] == [70, 85], r.get("limits"))
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page asks /face/api/system", '"/face/api/system"' in js)
need("and stops asking when the view goes", "stopSys()" in js)

if fails:
    print("sysview-check: %d failed" % len(fails)); sys.exit(1)
print("sysview-check: ok")
