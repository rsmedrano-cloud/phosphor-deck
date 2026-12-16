#!/usr/bin/env python3
"""The web face's FLEET says why it has no readings, never "reading the
fleet…" forever (#178).

    python3 tests/webface-fleet-check.py

A throwaway HOME with a demo profile; fleet.json written here, no poller,
no zellij:
- `phosphor fleet --json` carries a `line` when nobody wrote fleet.json
  (none, or older than 90 s): the poller isn't running, and what to run;
  none while it's fresh. The card reads it as the command's own words.
- a host with no reading yet is a row of its own ("no reading yet"), the
  others still drawn: one new host never empties the whole fleet.
- face.js's summary (both FLEET views): the line, warned; "reading the
  fleet…" only before the card's first answer.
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
for d in (".config/phosphor", ".cache/phosphor", ".local/share/phosphor"):
    os.makedirs(os.path.join(home, d))
prof = os.path.join(home, ".config/phosphor/deck.toml")
open(prof, "w").write('[deck]\nsession = "fleet-check-nosuch"\ndemo = true\n\n'
                      '[[hosts]]\nname = "nebula"\nssh = "nebula"\n\n'
                      '[[hosts]]\nname = "atlas"\nssh = "atlas"\n')
cache = os.path.join(home, ".cache/phosphor/fleet.json")
os.environ.update(HOME=home, PHOSPHOR_PROFILE=prof, NO_COLOR="1")
for k in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
    os.environ.pop(k, None)
import card, webface

def fleet_json():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "fleet", "--json"],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        need("fleet --json is JSON", False, (r.stdout[:200], r.stderr[-300:]))
        return {}

def write(age):
    json.dump({"t": time.time() - age, "hosts": {
        "nebula": {"ok": True, "CPU": 12, "MEMU": 100, "MEMT": 1000, "LOAD": "0.5 0.4 0.3", "UP": "3d",
                   "mnt": [["/", 41, "512G"]], "ms": 600}}}, open(cache, "w"))

# no fleet.json at all: the deck's poller never ran here
d = fleet_json()
line = d.get("line") or ""
need("no cache: stale", d.get("stale") is True)
need("no cache: the line says the poller isn't running, and what to run",
     "isn't running" in line and "phosphor doctor" in line, line)
v, _, _, words = card.fetch("fleet", said=True)
need("the card reads the line as the command's own words", words == line, words)
rows = webface.rows_of("fleet", v, 32)
need("no cache: every host a row of its own, no reading yet",
     sorted((r["name"], r["note"], r["st"]) for r in rows) == [("atlas", "no reading yet", "idle"),
                                                                ("nebula", "no reading yet", "idle")], rows)

# a reading 10 minutes old: the poller stopped
write(600)
d = fleet_json()
need("old cache: stale, the line says how old", d.get("stale") is True
     and "last reading 10 min ago" in (d.get("line") or ""), d.get("line"))
rows = webface.rows_of("fleet", d.get("hosts"), 32)
neb = next((r for r in rows if r["name"] == "nebula"), {})
need("a host with no reading doesn't empty the fleet: nebula still drawn",
     neb.get("pct") == 12 and any(r["name"] == "atlas" and r["note"] == "no reading yet" for r in rows), rows)
need("other cards keep their rule: a null entry isn't a row",
     webface.rows_of("services", {"a": None, "b": {"state": "up"}}) == [])

# fresh: no line
write(5)
d = fleet_json()
need("fresh cache: not stale, no line", d.get("stale") is False and d.get("line") is None, d.get("line"))

# face.js: the summary both FLEET views draw
js = open(os.path.join(ROOT, "share/web/face.js")).read()
need("both FLEET views draw fleetSum's summary", js.count("fleetSum(") == 3)
node = shutil.which("node")
if node:
    i = js.index("function fleetSum(")
    j = js.index("\n  }\n", i) + 4
    probe = js[i:j] + """
const out = {
  stale: fleetSum({line: "no readings: x", rows: [{st: "idle"}], read: true}, ""),
  first: fleetSum(undefined, ""),
  none: fleetSum({rows: [], read: true}, ""),
  bad: fleetSum({rows: [{st: "ok"}, {st: "bad"}], read: true}, " · all well"),
  well: fleetSum({rows: [{st: "ok"}], read: true}, " · all well"),
};
console.log(JSON.stringify(out));"""
    r = subprocess.run([node, "-e", probe], capture_output=True, text=True, timeout=20)
    try:
        o = json.loads(r.stdout)
    except ValueError:
        o = {}
        need("fleetSum runs", False, r.stderr[-300:])
    need("stale: the line, warned", o.get("stale") == ["no readings: x", True], o.get("stale"))
    need("before the card's first answer: reading", o.get("first") == ["reading the fleet…", False], o.get("first"))
    need("read, nothing: never 'reading'", (o.get("none") or [""])[0] != "reading the fleet…", o.get("none"))
    need("hosts that want a look, warned", o.get("bad") == ["2 hosts · 1 want a look", True], o.get("bad"))
    need("all well", o.get("well") == ["1 hosts · all well", False], o.get("well"))
else:
    print("  skip  no node: fleetSum not run")

shutil.rmtree(home, ignore_errors=True)
if fails:
    print("%d failed" % len(fails))
    sys.exit(1)
print("webface-fleet-check: all passed")
