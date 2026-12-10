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
"""
import os, re, sys, tempfile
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
    d.cards = lambda: {}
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
need("btop is drawn from the brain's readings (#159), ctop from its containers (#160), others aren't",
     draws.get("btop") == "system" and draws.get("ctop") == "containers" and draws.get("gping") is None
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
     order.index("btop") < order.index("gping"), order)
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
need("...and a tab of streamed viewers only goes", "NET" not in tabs, list(tabs))
need("terminal_views is on unless set", webface.look(PROFILE)["views"] is True)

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
need("the deck view's cards can be landed on", 's.id = "card-" + k; s.tabIndex = -1;' in js and 's.id = "card-fleet"' in js)
need("...in view and focused once drawn, the same address too",
     "deckView(v); landed();" in js and "s.focus({preventScroll: true})" in js and "render(true);    // the same address" in js)
need("a door looks like one", "a.door:hover" in css and "section.landed" in css)

if fails:
    print("webface-tabs-check: %d failed" % len(fails)); sys.exit(1)
print("webface-tabs-check: ok")
