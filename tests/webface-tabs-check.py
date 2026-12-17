#!/usr/bin/env python3
"""The web face's tabs come from the profile, not from zellij's live tabs
(#158): zellij is only asked where each pane's process is.

    python3 tests/webface-tabs-check.py

No zellij: its listings are stubbed, so the "engine" is up or down at will.
- engine down: every profile tab is listed, in order (tabs.d's after); the
  deck cards and the notebook keep their kind; a live tab says the engine
  is down; no pane has an id to stream.
- a container's panes are opened up; a tab's kind comes from its specs
  (dash, phosphor notes, a shell or ssh that keeps something, a viewer).
- engine up: each pane is matched to the zellij pane running the same
  program, whatever order zellij lists them in; the deck's key bar never
  counts; a profile tab the running deck doesn't have yet says so.
- [screens.web] tabs picks and orders them; terminal_views = false leaves
  the viewers out.
- the page has the door down to a tab's real pane (#NAME/terminal).
- the rail's readouts and alerts lead to the card they count (#154).
- a phone types into the pane itself (#166): a tap takes the keys, its
  keyboard's Enter and Backspace come as input events, the keys it lacks
  are a row, and the keyboard never covers them. (Driven for real in a
  browser on the demo machine; CI has none.)
- btop and its kin carry draws = "system" (#159): the page draws them from
  the brain's readings, zellij up or down. ctop and its kin carry
  "containers" (#160), on the brain; `phosphor containers HOST` on HOST.
  gping with targets carries "latency" on them (#161); one with none streams.
- a drawn tab says what it draws, pane by pane (#153): a dash row's cards,
  the fleet (every disk, containers, what wants a look), the DECK's panel,
  the adjutant's events; a pane drawn on its own (btop, gping) isn't among them.
  USAGE shows each plan's windows, SCREENS the command's own line.
"""
import json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_TABS_D"] = os.path.join(tmp, "tabs.d")
os.makedirs(os.environ["PHOSPHOR_TABS_D"])
with open(os.path.join(os.environ["PHOSPHOR_TABS_D"], "extra.toml"), "w") as f:
    f.write('[[tabs]]\nname = "EXTRA"\npanes = [ { cmd = "nvim" } ]\n')
import tomllib
import webface, proc, hotswap

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

PROFILE = tomllib.loads('''
[deck]
session = "nosuch"

[[tabs]]
name  = "SYS"
split = "rows"
panes = [ { dash = ["fleet"], size = 5 },
          { split = "cols", panes = [ { cmd = "btop" }, { cmd = "gping", args = ["203.0.113.7"] } ] } ]

[[tabs]]
name  = "NOTES"
panes = [ { cmd = "phosphor notes" } ]

[[tabs]]
name  = "MON"
panes = [ { cmd = "btop" }, { cmd = "ctop" } ]

[[tabs]]
name  = "AI"
panes = [ { cmd = "" }, { cmd = "phosphor ask" } ]

[[tabs]]
name  = "BOX"
panes = [ { ssh = "db-box" } ]

[[tabs]]
name  = "NEW"
panes = [ { cmd = "" } ]

[[tabs]]
name  = "BOXES"
panes = [ { cmd = "phosphor containers", args = ["--select", "web", "db-box"] } ]
''')

listing = {"tabs": [], "panes": []}
proc.listing = lambda sess, *args, **kw: listing["tabs"] if "list-tabs" in args else listing["panes"]
proc.screen = lambda sess, pane, *a, **kw: "last line of %s\n" % pane
hotswap.argv_of = lambda sess, pid: None

def state(prof):
    d = webface.Deck("nosuch", prof)
    d.cards = lambda *a: {}
    d.panel = lambda prof: [{"title": "screens", "rows": [{"key": "v", "name": "screens", "value": "0", "st": "ok",
                                                           "note": "", "cmd": "phosphor screens"}]}]
    d.events = lambda: [{"when": 1, "tab": "SYS", "what": "db-box is back"}]
    d.refresh()
    return d.state, {t["name"]: t for t in d.state["tabs"]}

# ── the engine down: the profile alone ──────────────────────────
st, tabs = state(PROFILE)
need("engine down: up is false", st.get("up") is False, st.get("up"))
need("every profile tab, in order, tabs.d's after", [t["name"] for t in st["tabs"]]
     == ["SYS", "NOTES", "MON", "AI", "BOX", "NEW", "BOXES", "EXTRA"], [t["name"] for t in st["tabs"]])
need("dash is the deck's cards", tabs["SYS"]["kind"] == "deck", tabs["SYS"])
need("a container's panes are opened up", sorted(p["prog"] for p in tabs["SYS"]["panes"]) == ["btop", "dash", "gping"],
     tabs["SYS"]["panes"])
need("phosphor notes is the notebook", tabs["NOTES"]["kind"] == "notes")
need("viewers only: a view", tabs["MON"]["kind"] == "view", tabs["MON"]["kind"])
need("a shell and ask keep something: live", tabs["AI"]["kind"] == "live"
     and all(p["keeps"] for p in tabs["AI"]["panes"]), tabs["AI"])
need("ssh is live", tabs["BOX"]["kind"] == "live")
need("an editor from tabs.d is live", tabs["EXTRA"]["kind"] == "live")
need("a live tab says the engine is down", tabs["AI"]["last"] == "the engine is down", tabs["AI"]["last"])
need("no pane has an id to stream", all(p["id"] is None for t in st["tabs"] for p in t["panes"]))
draws = {p["prog"]: p["draws"] for t in st["tabs"] for p in t["panes"]}
need("btop is drawn from the brain's readings (#159), ctop from its containers (#160), gping from its pings (#161), others aren't",
     draws.get("btop") == "system" and draws.get("ctop") == "containers" and draws.get("gping") == "latency"
     and draws.get("dash") is None, draws)
on = {p["prog"]: p["on"] for t in st["tabs"] for p in t["panes"] if p["draws"] == "containers"}
need("ctop's are the brain's, `phosphor containers HOST`'s that host's", on == {"ctop": None, "containers": "db-box"}, on)

# ── the engine up: zellij only says where each process is ───────
PH = "/opt/phosphor/phosphor"
def run(*argv):
    return " ".join([PH, "run", "--", *argv])
listing["tabs"] = [{"tab_id": 0, "position": 0, "name": "SYS"}, {"tab_id": 1, "position": 1, "name": "NOTES ✎"},
                   {"tab_id": 2, "position": 2, "name": "MON"}, {"tab_id": 3, "position": 3, "name": "AI"},
                   {"tab_id": 4, "position": 4, "name": "BOX"}, {"tab_id": 5, "position": 5, "name": "EXTRA"}]
def pane(pid, tab, cmd, rows=20, cols=80, **kw):
    return dict({"id": pid, "tab_id": tab, "terminal_command": cmd, "pane_rows": rows, "pane_columns": cols,
                 "pane_content_rows": rows - 2, "pane_content_columns": cols - 2}, **kw)
listing["panes"] = [
    pane(1, 0, run("/usr/bin/gping", "203.0.113.7"), 40, 60),       # zellij's order, not the profile's
    pane(2, 0, run(PH, "dash", "fleet"), 5, 120),
    pane(3, 0, run("/usr/bin/btop"), 30, 60),
    pane(4, 0, run(PH, "bar"), 2, 120, title="BAR"),                 # the deck's own bar: never a pane
    pane(5, 1, run(PH, "notes")),
    pane(6, 2, run("/usr/bin/ctop"), 30, 100), pane(7, 2, run("/usr/bin/btop"), 10, 100),
    pane(8, 3, run("/bin/bash", "-l")), pane(9, 3, run(PH, "ask"), 40, 100),
    pane(10, 4, run("ssh", "-t", "db-box")),
    pane(11, 5, run("/usr/bin/nvim")),
]
import bar as barmod
barmod_is = barmod.is_bar
barmod.is_bar = lambda p: p.get("title") == "BAR" or barmod_is(p)
st, tabs = state(PROFILE)
need("engine up: up is true", st.get("up") is True)
ids = {p["prog"]: p["id"] for p in tabs["SYS"]["panes"]}
need("each pane matched by what it runs", ids == {"dash": 2, "btop": 3, "gping": 1}, ids)
need("the bar is never a pane", all(p["id"] != 4 for t in st["tabs"] for p in t["panes"]))
need("a tab name with the deck's marks still matches", [p["id"] for p in tabs["NOTES"]["panes"]] == [5])
need("the biggest pane first: the one a tab opens on", [p["id"] for p in tabs["MON"]["panes"]] == [6, 7],
     tabs["MON"]["panes"])
order = [p["prog"] for p in tabs["SYS"]["panes"]]
need("a drawn pane before a bigger streamed one: the tab opens on what the web draws (#165)",
     max(order.index("btop"), order.index("gping")) < order.index("dash"), order)
need("ask matched to ask, the shell to the shell", {p["prog"]: p["id"] for p in tabs["AI"]["panes"]}.get("ask") == 9,
     tabs["AI"]["panes"])
need("a live tab's last line is its main pane's", tabs["AI"]["last"] == "last line of terminal_9", tabs["AI"]["last"])
need("ssh matched", [p["id"] for p in tabs["BOX"]["panes"]] == [10])
need("a profile tab the running deck lacks says so", "phosphor apply" in tabs["NEW"]["last"]
     and tabs["NEW"]["panes"][0]["id"] is None, tabs["NEW"])

# ── [screens.web] ───────────────────────────────────────────────
prof = dict(PROFILE, screens={"web": {"tabs": ["AI", "SYS", "MON"]}})
st, _ = state(prof)
need("[screens.web] tabs picks and orders", [t["name"] for t in st["tabs"]] == ["AI", "SYS", "MON"],
     [t["name"] for t in st["tabs"]])
prof = dict(PROFILE, screens={"web": {"terminal_views": False}})
st, tabs = state(prof)
need("terminal_views = false leaves viewers out, a drawn btop stays", "MON" in tabs and "SYS" in tabs and "AI" in tabs, list(tabs))
prof = dict(PROFILE, screens={"web": {"terminal_views": False}},
            tabs=PROFILE["tabs"] + [{"name": "NET", "panes": [{"cmd": "gping"}]}])
_, tabs = state(prof)
need("...and a tab of streamed viewers only goes (a gping with no target streams)", "NET" not in tabs, list(tabs))
need("terminal_views is on unless set", webface.look(PROFILE)["views"] is True)

# ── what a drawn tab draws, pane by pane (#153) ─────────────────
st, tabs = state(PROFILE)
need("SYS draws its dash row; btop and gping aren't views", tabs["SYS"]["views"] == [{"view": "cards", "cards": ["fleet"]}],
     tabs["SYS"]["views"])
need("only a deck tab has views", all(t["views"] == [] for t in st["tabs"] if t["kind"] != "deck"))
need("no panel or events when no tab shows them", "panel" not in st and "events" not in st)
def kinds(*specs):
    return webface.views_of([(sp, webface.spec_kind(sp, PROFILE)) for sp in specs])
need("fleet, panel, adjutant, a card's own command, `phosphor dash A B`",
     kinds({"cmd": "phosphor fleet"}, {"cmd": "phosphor panel"}, {"cmd": "phosphor adjutant"},
           {"cmd": "phosphor services"}, {"cmd": "phosphor dash", "args": ["usage", "ci"]}, {"cmd": "gping"},
           {"dash": ["version", "screens"]})
     == [{"view": "fleet"}, {"view": "panel"}, {"view": "events"}, {"view": "cards", "cards": ["services"]},
         {"view": "cards", "cards": ["usage", "ci"]}, {"view": "cards", "cards": ["version", "screens"]}],
     kinds({"cmd": "phosphor fleet"}, {"cmd": "phosphor panel"}, {"cmd": "phosphor adjutant"}))
prof = dict(PROFILE, tabs=PROFILE["tabs"] + [
    {"name": "DECK", "panes": [{"cmd": "phosphor panel"}]},
    {"name": "WATCH", "split": "rows", "panes": [{"cmd": "phosphor fleet"}, {"cmd": "phosphor adjutant"}]}])
st, tabs = state(prof)
need("SYS and DECK draw different things", tabs["DECK"]["views"] == [{"view": "panel"}]
     and tabs["DECK"]["views"] != tabs["SYS"]["views"], (tabs["DECK"]["views"], tabs["SYS"]["views"]))
need("a tab with the panel brings its groups, one with the adjutant its events",
     st.get("panel", [{}])[0].get("title") == "screens" and st.get("events", [{}])[0].get("what") == "db-box is back",
     (st.get("panel"), st.get("events")))
need("a tab's cards are fetched with the rail's", "\n        cards = self.cards([c for v in shown" in open(webface.__file__).read())

# the DECK as `phosphor panel` lays it out: its groups, read-only
import card, panel as panelmod
class FakeLive:
    names = []
    def __init__(self, names, every=15): pass
    def get(self, n): return ("3", True) if n == "services" else (None, False)
card_Live, panel_state = card.Live, panelmod.state
card.Live = FakeLive
panelmod.state = lambda prof: {"timer": False, "screens": 2, "web": True, "web_local": False, "web_mismatch": False,
                               "tunnels": [], "migrate": 0, "offers": 0, "news": ""}
try:
    groups = webface.Deck("nosuch", PROFILE).panel(PROFILE)
finally:
    card.Live, panelmod.state = card_Live, panel_state
titles = [g["title"] for g in groups]
need("DECK: the panel's own groups, in its order", titles[0] == "deck" and titles[-len(panelmod.GROUPS):]
     == [t for t, _ in panelmod.GROUPS], titles)
rows = {r["name"]: r for g in groups for r in g["rows"]}
need("...a stopped watchdog wants a look", rows["watchdog"]["st"] == "warn" and rows["watchdog"]["value"] == "OFF",
     rows.get("watchdog"))
need("...each action: its key, value, what it does, its command", rows["screens"]["key"] == "v"
     and rows["screens"]["value"] == "2" and rows["screens"]["cmd"] == panelmod.command("v") and rows["screens"]["note"],
     rows.get("screens"))
need("...a value a command's --json gives, warn when its why says so", rows["services"]["value"] == "3"
     and rows["services"]["st"] == "warn", rows.get("services"))
need("...next steps, done or still to do", {r["st"] for g in groups if g["title"] == "next steps" for r in g["rows"]}
     <= {"done", "todo"})

# a host as `phosphor fleet` draws it
h = webface.host_of({"ok": True, "cpu": 12, "memory": {"used_mb": 512, "total_mb": 2048}, "load": [0.5, 0.25, 1.0],
                     "uptime": "3d", "disks": [{"mount": "/", "pct": 40, "size": "100G"},
                                                {"mount": "/srv", "pct": 93, "size": "2T"}],
                     "containers": {"engine": "podman", "running": 4, "exited": 2},
                     "gpus": [{"name": "Failed to initialize NVML", "util": None}, {"name": "AMD", "util": 7}],
                     "failed_units": 1, "failed_names": ["web.service"], "reboot": True,
                     "updates": {"pending": 3, "security": 1}, "temp": 61,
                     "checks": [{"name": "grafana", "ok": False}, {"name": "dns", "ok": True}]})
need("a host: CPU, memory, load and uptime", (h["pct"], h["mem"], h["load"], h["up"]) == (12, 25, "0.50 0.25 1.00", "3d"), h)
need("...every disk with its share and size", h["disks"] == [{"mount": "/", "pct": 40, "size": "100G"},
                                                              {"mount": "/srv", "pct": 93, "size": "2T"}], h["disks"])
need("...containers, a GPU that reads (a driver's error isn't one)", h["ctr"] == "podman · 4 up · 2 exited"
     and h["gpu"] == "AMD 7%", (h.get("ctr"), h.get("gpu")))
need("...what wants a look", h["flags"] == ["1 failed: web.service", "3 updates (1 security)", "reboot pending",
                                           "61°C", "grafana down"] and h["st"] == "warn", h["flags"])
need("a full disk alone wants a look", webface.host_of({"ok": True, "disks": [{"mount": "/", "pct": 95, "size": "1T"}]})["st"] == "warn")
d = webface.host_of({"ok": False, "error": "no route to host"})
need("a host that's down says why, no bars", d == {"st": "bad", "note": "no route to host"}, d)
rows = webface.rows_of("fleet", {"db-box": {"ok": True, "cpu": 3, "disks": []}, "nimbus": {"ok": False}}, 32)
need("fleet rows carry the host's detail", rows[0]["name"] == "db-box" and rows[0]["pct"] == 3 and rows[1]["st"] == "bad", rows)
u = webface.rows_of("usage", [{"name": "claude", "windows": [{"label": "5h", "used": 26.0, "resets_at": 1800000000.5},
                                                             {"label": "week", "used": 95}], "error": None},
                              {"name": "agy", "windows": [], "error": "token expired"}])
need("USAGE: each plan's windows, when they reset", u[0]["windows"] == [{"label": "5h", "used": 26, "resets": 1800000000},
     {"label": "week", "used": 95, "resets": None}] and u[0]["note"] == "5h 26% · week 95%" and u[0]["st"] == "warn", u[0])
need("...a plan that can't say, its error", u[1]["note"] == "token expired" and u[1]["windows"] == [], u[1])

# ── the page: a door down to a drawn tab's real pane ────────────
html = open(os.path.join(ROOT, "share", "web", "index.html")).read()
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page has the door down", 'id="down"' in html)
need("it leads to #NAME/terminal and back", '"/terminal"' in js and "‹ DRAWN" in js)
need("a drawn pane opens with the engine down: picked without a zellij id", "p.id != null || !!p.draws" in js)

# ── the page: a phone types into the pane itself (#166) ──────────
css = open(os.path.join(ROOT, "share", "web", "face.css")).read()
need("no line to type into: every screen types into the pane", "typeBar" not in js and "if (canType) {" in js)
need("a phone's Enter and Backspace come from beforeinput",
     '"beforeinput"' in js and 'insertLineBreak: "Enter"' in js and 'deleteContentBackward: "Backspace"' in js)
need("a word being composed goes when it ends", '"compositionend"' in js and '"compositionupdate"' in js)
need("on a phone the sink is never empty, so Backspace always fires", 'pad = touch ? " " : ""' in js)
need("the keys a phone lacks are a row under the pane", "Keys a phone's keyboard lacks" in js and ".keys button" in css)
need("a tap outside stops, iOS too", 'closest(".term, .keys")' in js)
need("16px sink: iOS doesn't zoom on focus", bool(re.search(r"\.sink \{[^}]*font-size: 16px", css)))
need("the keyboard doesn't cover the screen", "interactive-widget=resizes-content" in html and "var(--vvh" in css)

# ── the page: readouts and alerts lead to what they count (#154) ──
need("each readout and alert is a door to the tab that shows it",
     "box.append(door(s, key," in js and "ab.append(door(r, key," in js and 'el("a", node.className + " door")' in js)
need("...nowhere to go, it stays text", "if (!d) return node;" in js)
need("the deck view's cards can be landed on", 's.id = "card-" + k; s.tabIndex = -1;' in js and 'mark(s, "fleet")' in js)
need("...on the tab that shows that card, else the DECK's panel",
     "w.view === key || (w.cards || []).includes(key)" in js and 'w.view === "panel"' in js)
need("...in view and focused once drawn, the same address too",
     "deckView(v, cur); landed();" in js and "s.focus({preventScroll: true})" in js and "render(true);    // the same address" in js)
need("a drawn tab draws its views, each its own way (#153)", all(f in js for f in (
     'w.view === "fleet"', 'w.view === "panel"', 'w.view === "events"', 'w.view === "cards"',
     "function fleetView", "function panelView", "function eventsView", "function cardView")))
need("...the fleet: a bar per disk, containers, flags", "for (const d of r.disks || []) h.append(meter(d.mount" in js
     and "r.flags.join" in js and ".hosts {" in css)
need("...a card as tall as what it says: USAGE's windows, SCREENS's line",
     "for (const w of r.windows)" in js and "!card.rows.length && card.line" in js)
need("a door looks like one", "a.door:hover" in css and "section.landed" in css)

# ── the page: a note's body flows as paragraphs (#177) ───────────
# it comes as the notebook's ~72-column lines; set as text, a list shows
# its commas ("every,restart")
need("a note's body goes through prose(), never set as the list",
     "const body = prose(n.body);" in js and 'el("p", "mute", n.body)' not in js)
m = re.search(r"\n  function prose\(lines\) \{.*?\n  \}\n", js, re.S)
node = shutil.which("node")
if m and node:
    r = subprocess.run([node, "-e", m.group(0) + "process.stdout.write(JSON.stringify(prose(JSON.parse(process.argv[1]))))",
                        json.dumps(["tabs come back after every", "restart. Nothing", "", "- tick it off", "  with x", "- two"])],
                       capture_output=True, text=True)
    need("...wrapped lines joined, a blank line and a list item kept",
         r.stdout == json.dumps("tabs come back after every restart. Nothing\n\n- tick it off with x\n- two"), r.stdout + r.stderr)
else:
    need("...prose() is there", bool(m))
need("the selected tab's big glow is on its name only, the small lines stay sharp",
     '.tab[aria-current="page"] .name { text-shadow: var(--glow-big); }' in css
     and not re.search(r'\.tab\[aria-current="page"\] \{[^}]*glow-big', css))

if fails:
    print("webface-tabs-check: %d failed" % len(fails)); sys.exit(1)
print("webface-tabs-check: ok")
