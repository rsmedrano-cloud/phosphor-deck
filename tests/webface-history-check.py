#!/usr/bin/env python3
"""The web face draws the fleet's last 24 hours as sparklines (#185).

    python3 tests/webface-history-check.py

A throwaway HOME with a profile and a history.json written here; no
poller, no zellij, no server:
- history.web(): per host a mark a column (a reading, down, nothing), per
  series its values, peak, when, latest and its [warn, bad] lines (the
  profile's [alerts]); latency has no lines. A row written before latency
  was recorded has none, and doesn't break the rest.
- webface.fleet_day() (/face/api/history): only the profile's fleet hosts,
  a width clamped to the day's slots, a bad width taken as the default.
- face.js, in node with a small DOM stub: a card gets a line per series
  and a tile only CPU's; a run of readings is one path, a gap splits it, a
  down column is a red tick; the peak past the red line is drawn bad; a
  host with nothing recorded draws nothing.
"""
import json, os, shutil, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
fails = []

def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

home = tempfile.mkdtemp()
for d in (".config/phosphor", ".cache/phosphor"):
    os.makedirs(os.path.join(home, d))
prof_path = os.path.join(home, ".config/phosphor/deck.toml")
open(prof_path, "w").write('[deck]\nsession = "history-check-nosuch"\n\n'
                           '[alerts]\ncpu = [50, 80]\n\n'
                           '[[hosts]]\nname = "nebula"\nssh = "nebula"\n\n'
                           '[[hosts]]\nname = "atlas"\nssh = "atlas"\n')
os.environ.update(HOME=home, PHOSPHOR_PROFILE=prof_path, PHOSPHOR_CACHE=os.path.join(home, ".cache/phosphor"))
for k in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
    os.environ.pop(k, None)
import deckconf, history, webface

S = history.STEP
now = time.time()
ns = int(now // S)
history.save({
    "nebula": [[ns - 3, [20, 40, 55, 70]],            # before latency was recorded
               [ns - 2, [85, 45, 60, 70, 150]],
               [ns - 1, None],                         # down
               [ns, [30, 50, 58, 71, 90]]],
    "atlas": [[ns, [5, 10, None, 20, 40]]],
    "gone-box": [[ns, [1, 1, 1, 1, 1]]],               # no longer in the profile
})
prof = deckconf.load()[0]

d = webface.fleet_day(prof, 288)
hosts = d.get("hosts") or {}
need("only the profile's fleet hosts", sorted(hosts) == ["atlas", "nebula"], sorted(hosts))
need("step and width", d.get("step") == S and d.get("width") == 288, (d.get("step"), d.get("width")))
neb = hosts.get("nebula") or {}
need("marks: a reading, down, nothing", neb.get("marks", "")[-4:] == "ddxd" and neb["marks"][0] == " ",
     neb.get("marks", "")[-6:])
need("downtime in minutes", neb.get("down") == S // 60, neb.get("down"))
ser = {x["key"]: x for x in neb.get("series") or []}
need("every series that has a reading", list(ser) == ["cpu", "ram", "temp", "disk", "lat"], list(ser))
cpu = ser.get("cpu") or {}
need("cpu: values, a gap where down", cpu.get("vals", [])[-4:] == [20, 85, None, 30], cpu.get("vals", [])[-4:])
need("cpu: peak, latest, when", cpu.get("peak") == 85 and cpu.get("now") == 30
     and cpu.get("at") == time.strftime("%H:%M", time.localtime((ns - 2) * S)), cpu)
need("cpu: the profile's [alerts] lines", cpu.get("lines") == [50, 80], cpu.get("lines"))
need("ram: the default lines", ser.get("ram", {}).get("lines") == [60, 90], ser.get("ram"))
lat = ser.get("lat") or {}
need("latency: no lines, ms", lat.get("lines") is None and lat.get("unit") == "ms", lat)
need("latency: none before it was recorded", lat.get("vals", [])[-4:] == [None, 150, None, 90], lat.get("vals", [])[-4:])
atl = {x["key"]: x for x in hosts.get("atlas", {}).get("series") or []}
need("a series with no reading is left out (atlas has no temp)", "temp" not in atl and "cpu" in atl, list(atl))

need("a narrow width is clamped up", webface.fleet_day(prof, 3)["width"] == 12)
need("a wide one down to the day", webface.fleet_day(prof, 10000)["width"] == history.KEEP)
need("a bad width is the default", webface.fleet_day(prof, "x")["width"] == 96)
need("the route is served", '"/face/api/history"' in open(os.path.join(ROOT, "lib/webface.py")).read())

# the terminal's own view still draws, latency among them
import re
v = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in history.view("nebula", history.load()["nebula"], 70, 40, now=now)]
need("the terminal view draws latency too", any(l.startswith(" LAT") for l in v) and all(len(l) <= 70 for l in v),
     [l for l in v if "LAT" in l])

# face.js: sparks() in node with a DOM stub
js = open(os.path.join(ROOT, "share/web/face.js")).read()
need("both FLEET views draw sparks", js.count('sparks(r.name, "all")') == 2 and js.count('sparks(r.name, "one")') == 2)
node = shutil.which("node")
if node:
    a = js.index("  const hist = {data: null")
    b = js.index("\n  }\n", js.index("function sparkSvg(")) + 4
    stub = r"""
class N { constructor(t, cls) { this.tag = t; this.attrs = {}; this.children = []; this.dataset = {}; this.hidden = false;
  this.classList = {contains: (c) => (this.attrs["class"] || "").split(" ").includes(c)};
  if (cls) this.attrs["class"] = cls; }
  setAttribute(k, v) { this.attrs[k] = String(v); } append(...c) { this.children.push(...c); }
  set className(v) { this.attrs["class"] = v; } }
const document = {createElementNS: (ns, t) => new N(t), querySelectorAll: () => [], hidden: false};
function el(t, cls, text) { const n = new N(t, cls); if (text != null) n.text = text; return n; }
function clear(n) { n.children = []; return n; }
const fetch = () => new Promise(() => {});
"""
    probe = stub + js[a:b] + r"""
hist.data = %s;
const kids = (n, t) => n.children.filter((c) => c.tag === t);
const card = sparks("nebula", "all"), tile = sparks("nebula", "one"), none = sparks("nowhere", "all");
const rows = card.children.filter((c) => (c.attrs["class"] || "").startsWith("spk "));
const cpu = rows[0], svg = kids(cpu, "svg")[0], path = kids(svg, "path")[0];
console.log(JSON.stringify({
  head: card.children[0].text,
  rows: rows.map((r) => [r.children[0].text, r.attrs["class"], r.children[2] && r.children[2].text]),
  tile: tile.children.map((r) => [r.children[0].text, r.children.length]),
  segs: (path.attrs.d.match(/M/g) || []).length,
  down: kids(svg, "rect").length,
  noneHidden: none.hidden && none.children.length === 0,
}));
""" % json.dumps(webface.fleet_day(prof, 288))
    r = subprocess.run([node, "-e", probe], capture_output=True, text=True, timeout=20)
    try:
        o = json.loads(r.stdout)
    except ValueError:
        o = None
        need("sparks runs in node", False, r.stderr[-400:])
    if o:
        need("a card: the day's head, with the downtime", o["head"] == "last 24h · peak, when · down about %d min" % (S // 60), o["head"])
        need("a card: a line per series", [x[0] for x in o["rows"]] == ["cpu", "mem", "temp", "disk", "lat"], o["rows"])
        need("cpu's peak past the profile's red line is drawn bad", o["rows"][0][1] == "spk bad", o["rows"][0])
        need("ram's peak under its lines is drawn ok", o["rows"][1][1] == "spk ok", o["rows"][1])
        need("each line says its peak and when", re.match(r"^85% \d\d:\d\d$", o["rows"][0][2] or ""), o["rows"][0])
        need("latency's line, with no red line, stays ok", o["rows"][4][1] == "spk ok", o["rows"][4])
        need("a tile: CPU only, no peak note", o["tile"] == [["24h", 2]], o["tile"])
        need("a gap splits the line in two runs", o["segs"] == 2, o["segs"])
        need("the down column is a red tick", o["down"] == 1, o["down"])
        need("a host with nothing recorded draws nothing", o["noneHidden"])
else:
    print("  skip  no node: sparks not run")

shutil.rmtree(home, ignore_errors=True)
if fails:
    print("FAIL: %d" % len(fails))
    sys.exit(1)
print("web face history ok")
