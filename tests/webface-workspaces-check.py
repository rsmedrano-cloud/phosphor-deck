#!/usr/bin/env python3
"""Workspaces in the web face (#188): see, open, look at, close.

    python3 tests/webface-workspaces-check.py

No zellij: a profile, a projects folder and a notebook in a temp HOME, a
stand-in `claude` on PATH, the face's handler with a stand-in login and a
web-tab keeper that starts nothing.
- lib/webspaces.py: a new workspace is the CLI's folder (git, AGENTS.md,
  NOTES.md, BRIEF.md) plus a web-only tab, the CLI's block under
  [[screens.web.extra]]; names, shapes, parts and assistants checked; a
  folder or tab that's taken refused; a tab's workspace from its panes'
  folders; the listing; one workspace's screen (git, BRIEF, its NOTES.md,
  the notebook's notes under it and their issues); open guesses the shape
  and the assistant; close writes the done note first, takes the tab out
  (web or terminal) and moves the folder into the trash.
- the endpoints: GET workspaces and workspace/NAME with any login; POST
  new, open, note and close only with a login that may type, from the
  face's own page.
- face.js: the screen's four boxes, its address, CLOSE's warning, + offers
  it.
"""
import json, os, stat, subprocess, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith("ZELLIJ")]:
    del os.environ[k]                        # never the live deck's session
os.environ["HOME"] = tmp
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_NOTES"] = BOOK = os.path.join(tmp, "notes.md")
os.environ["PHOSPHOR_PROFILE"] = PROF = os.path.join(tmp, "deck.toml")
os.environ["USER"] = "ana"
os.environ["GIT_CONFIG_GLOBAL"] = os.path.join(tmp, "gitconfig")
bindir = os.path.join(tmp, "bin")
os.makedirs(bindir)
fake = os.path.join(bindir, "claude")
open(fake, "w").write("#!/bin/sh\nexit 0\n")
os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
os.environ["PATH"] = bindir + os.pathsep + os.environ["PATH"]
PROJ = os.path.join(tmp, "projects")
open(PROF, "w").write('[deck]\nsession = "nosuch-ws"\nprojects = "%s"\n\n'
                      '[[tabs]]\nname = "SYS"\npanes = [ { cmd = "btop" } ]\n' % PROJ)

import deckconf, notes, webtabs, workspace, webspaces, webface
workspace.installed = lambda: ["claude"]      # whatever else this machine has

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

def prof():
    return deckconf.load()[0]

open(BOOK, "w").write(notes.PREAMBLE
    + "## 2026-03-04 12:00 · done · claude #nimbus · The first panel (#12)\n\nwhat changed\n\n"
      "https://gitlab.example/ops/nimbus/-/issues/12\n\n"
    + "## 2026-03-05 09:30 · idea · bo #relay · not this one (#7)\n\n")

# ── a new one ───────────────────────────────────────────────────
need("only installed assistants are offered", workspace.installed() == ["claude"], workspace.installed())
ok, why = webspaces.new({"name": "../x"}, prof())
need("a name is made a slug, never a path", ok and why["name"] == "x", why)
webspaces.close("x", {}, prof())
for bad, says in (({"name": ""}, "a name"), ({"name": "y", "shape": "square"}, "a shape"),
                  ({"name": "y", "shape": "two", "parts": ["a", "a"]}, "two different"),
                  ({"name": "y", "assistant": "rm"}, "an assistant"),
                  ({"name": "y", "assistant": "gemini"}, "isn't installed"),
                  ({"name": "y", "brief": 3}, "a brief is text"),
                  ({"name": "sys"}, "a tab named SYS")):
    ok, why = webspaces.new(bad, prof())
    need("refused: " + says, not ok and says in why, why)
need("nothing left by a refusal", not os.path.exists(os.path.join(PROJ, "y")))
ok, got = webspaces.new({"name": "Nimbus", "brief": "# A panel for nimbus\n\nthe e-ink one"}, prof())
base = os.path.join(PROJ, "nimbus")
need("made: the CLI's folder", ok and got == {"name": "nimbus", "tab": "NIMBUS"} and
     all(os.path.isfile(os.path.join(base, f)) for f in ("AGENTS.md", "CLAUDE.md", "NOTES.md", "BRIEF.md"))
     and os.path.isdir(os.path.join(base, ".git")), got)
need("made: its git starts clean", workspace.git_status(base) == (False, 0, 0), workspace.git_status(base))
text = open(PROF).read()
need("its tab is web-only, the CLI's block", "[[screens.web.extra]]\nname  = \"NIMBUS\"" in text
     and "claude --continue" in text and text.count("[[tabs]]") == 1, text)
need("the keeper would start it", [t["name"] for t in webtabs.listing(prof())] == ["NIMBUS"])
need("deck.toml.bak first", os.path.exists(PROF + ".bak"))
ok, why = webspaces.new({"name": "nimbus"}, prof())
need("refused: a workspace already", not ok and "open it" in why, why)
os.makedirs(os.path.join(PROJ, "busy"))
open(os.path.join(PROJ, "busy", "x"), "w").write("mine")
ok, why = webspaces.new({"name": "busy"}, prof())
need("refused: a folder with something in it", not ok and "isn't empty" in why and
     os.listdir(os.path.join(PROJ, "busy")) == ["x"], why)
ok, got = webspaces.new({"name": "duo", "shape": "two", "parts": "api web"}, prof())
duo = [t for t in webtabs.listing(prof()) if t["name"] == "DUO"]
need("two parts: a split tab, each part its folder", ok and duo and duo[0].get("split") == "cols" and
     [p["cwd"].rsplit("/", 1)[1] for p in duo[0]["panes"]] == ["api", "web"]
     and os.path.isfile(os.path.join(PROJ, "duo", "api", "AGENTS.md")), (got, duo))

# ── which tab is whose ──────────────────────────────────────────
nim = [t for t in webtabs.listing(prof()) if t["name"] == "NIMBUS"][0]
need("a tab's workspace from its panes' folders", webspaces.of_tab(nim, prof()) == "nimbus"
     and webspaces.of_tab(duo[0], prof()) == "duo")
need("any other tab has none", webspaces.of_tab({"panes": [{"cwd": "~"}, {"cmd": "btop"}]}, prof()) is None
     and webspaces.of_tab({"panes": [{"cwd": os.path.join(PROJ, "busy")}]}, prof()) is None)
L = webspaces.listing(prof())
need("the listing: each one, its git, its tab, its brief", {w["name"]: (w["tab"], w["where"]) for w in L["workspaces"]}
     == {"nimbus": ("NIMBUS", "web"), "duo": ("DUO", "web")} and L["assistants"] == ["claude"]
     and [w["brief"] for w in L["workspaces"] if w["name"] == "nimbus"] == ["A panel for nimbus"], L)

# ── one on its screen ───────────────────────────────────────────
open(os.path.join(base, "draft.txt"), "w").write("x")
webspaces.journal("nimbus", {"text": "the API returns JSON", "kind": "decision"}, by="backend")
s = webspaces.screen("nimbus", prof())
need("screen: what changed", s["git"]["dirty"] and any("draft.txt" in f for f in s["git"]["files"]), s["git"])
need("screen: BRIEF.md", s["brief"][0] == "# A panel for nimbus", s["brief"])
need("screen: its own NOTES.md, not yours", [n["title"] for n in s["notebook"]["notes"]] == ["the API returns JSON"]
     and s["notebook"]["notes"][0]["by"] == "backend", s["notebook"])
need("screen: your notebook's notes under it, and their issues",
     [n["title"] for n in s["journal"]["notes"]] == ["The first panel (#12)"] and
     [(i["n"], i["url"]) for i in s["issues"]] == [(12, "https://gitlab.example/ops/nimbus/-/issues/12")], s)
need("screen: no such workspace", webspaces.screen("busy", prof()) is None)

# ── open one that has no tab ────────────────────────────────────
workspace.write_files(os.path.join(PROJ, "old"), workspace.plan("old", os.path.join(PROJ, "old"), "two", ["a", "b"], "claude"))
need("guessed from its folder: two parts, claude", webspaces.guess(os.path.join(PROJ, "old")) == ("two", ["a", "b"], "claude"))
ok, tab = webspaces.open_("old", prof())
need("open: a web-only tab for it", ok and tab == "OLD" and webspaces.tabs_of(prof()).get("old") == ("OLD", "web"), tab)
ok, tab = webspaces.open_("old", prof())
need("open again: the tab it has", ok and tab == "OLD" and open(PROF).read().count('"OLD"') == 1)

# ── the endpoints ───────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Keeper:                                  # starts no zellij session
    synced = 0
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): Keeper.synced += 1
webtabs.Keeper = Keeper
deck = webface.Deck("nosuch-ws", {})
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch-ws"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
api = "http://127.0.0.1:%d/face/api/" % srv.server_address[1]
def call(path, body=None, cookie="t=yes", face="workspace"):
    h = {"Cookie": cookie}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.update({"Content-Type": "application/json", "X-Phosphor-Face": face})
    try:
        resp = urllib.request.urlopen(urllib.request.Request(api + path, data=data, headers=h), timeout=20)
        return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("workspaces", cookie="t=watch")
need("GET workspaces with any login", code == 200 and {w["name"] for w in body["workspaces"]} == {"nimbus", "duo", "old"}, (code, body))
code, body = call("workspace/nimbus", cookie="t=watch")
need("GET one workspace's screen", code == 200 and body["name"] == "nimbus" and body["tab"] == "NIMBUS", (code, body))
need("GET: no such workspace is a 404", call("workspace/nope")[0] == 404)
need("GET: 401 without the login", call("workspaces", cookie="")[0] == 401)
need("GET new/close isn't the way", call("workspaces/close")[0] == 405)
need("POST: a login that only watches is refused", call("workspaces/new", {"name": "z"}, cookie="t=watch")[0] == 403)
need("POST: only the face's own workspace header", call("workspaces/new", {"name": "z"}, face="tab")[0] == 403)
need("nothing made by a refused POST", not os.path.exists(os.path.join(PROJ, "z")))
code, body = call("workspaces/new", {"name": "zed", "shape": "shell"})
need("POST new: made, its session asked for", code == 200 and body["tab"] == "ZED" and Keeper.synced == 1, (code, body))
code, body = call("workspaces/new", {"name": "zed"})
need("POST new: refused says why", code == 409 and "already" in body["error"], (code, body))
code, body = call("workspaces/note", {"name": "zed", "text": "hand-off: start with the API"})
need("POST note: into its NOTES.md", code == 200 and
     notes.entries(os.path.join(PROJ, "zed", "NOTES.md"))[0]["title"] == "hand-off: start with the API", (code, body))
code, body = call("workspaces/close", {"name": "zed", "text": "zed closed\n\nnot worth it"})
mine = notes.entries(BOOK)[0]
need("POST close: the done note under its project", code == 200 and (mine["kind"], mine["project"], mine["title"], mine["by"])
     == ("done", "zed", "zed closed", "ana"), (code, body, mine))
need("POST close: its web tab out, its session ended first", "ZED" not in open(PROF).read() and Keeper.synced == 2)
trash = os.listdir(workspace.trash_dir())
need("POST close: its folder in the trash, not deleted", not os.path.exists(os.path.join(PROJ, "zed")) and
     any(t.startswith("zed-") for t in trash) and "zed" not in workspace.names(), trash)
need("POST close: no such workspace", call("workspaces/close", {"name": "zed"})[0] == 409)
# its folder opens in the file browser only while a tab of it is shown
deck.state = {"tabs": [{"name": "NIMBUS", "ws": "nimbus", "ws_path": workspace.tilde(base), "panes": []}]}
deck.version = 1
code, body = call("files?root=%s&path=" % urllib.request.quote(workspace.tilde(base)), cookie="t=watch")
need("FILES ›: the workspace's folder is a root", code == 200 and any(e["name"] == "BRIEF.md" for e in body.get("entries", [])),
     (code, body))
need("FILES ›: another folder isn't", call("files?root=%s&path=" % urllib.request.quote(os.path.join(PROJ, "duo")))[0] == 404)
srv.shutdown()

# ── closing one the terminal deck has ──────────────────────────
workspace.write_files(os.path.join(PROJ, "duo2"), workspace.plan("duo2", os.path.join(PROJ, "duo2"), "one", [], "claude"))
with open(PROF, "a") as f:
    f.write('\n[[tabs]]\nname = "DUO2"\npanes = [ { cwd = "%s" } ]\n' % os.path.join(PROJ, "duo2"))
p = prof()
need("a terminal tab's workspace", webspaces.tabs_of(p).get("duo2") == ("DUO2", "deck"), webspaces.tabs_of(p))
ok, got = webspaces.close("duo2", {}, p)
need("close: its terminal tab out of the profile, apply asked for",
     ok and got["deck"] and "DUO2" not in open(PROF).read() and not os.path.exists(os.path.join(PROJ, "duo2"))
     and notes.entries(BOOK)[0]["title"] == "duo2 closed", (ok, got))

workspace.write_files(os.path.join(PROJ, "trio"), workspace.plan("trio", os.path.join(PROJ, "trio"), "one", [], "claude"))
with open(PROF, "a") as f:
    f.write('\n[[tabs]]\nname = "IDEAS"\npanes = [ { cwd = "%s" } ]\n' % os.path.join(PROJ, "trio"))
ok, got = webspaces.close("trio", {}, prof())
need("close: a terminal tab of it by another name leaves too", ok and got["deck"] and "IDEAS" not in open(PROF).read(), (ok, got))

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
css = open(os.path.join(ROOT, "share", "web", "face.css")).read()
need("a workspace's tab opens on its screen", 'else if (wsAt === "") { stopPane(); wsView(v, cur); }' in js)
need("its folder, and its agents' panes, by address", 'filesView(v, cur.ws_path)' in js and '"/live"' in js)
need("four boxes", all('section("%s"' % b in js for b in ("AGENTS", "FOLDER", "NOTEBOOK", "ISSUES")))
need("the boxes scroll, not the page", ".wspace { flex: 1 1 auto; min-height: 0; display: grid" in css
     and ".wlist { flex: 1 1 auto; min-height: 0; overflow: auto; }" in css)
need("CLOSE says what isn't committed", "they go into the trash with it" in js)
need("writing only for a login that may type", "form.hidden = !canType" in js and "shut.hidden = !canType" in js)
need("+ offers a workspace", "wsDialog()" in js and "◆ WORKSPACE" in js)
need("the draft outlives a re-draw", "wsDraft = inp.value" in js and "inp.value = wsDraft" in js)
need("the state marks a workspace's tab", '"ws": ws' in open(os.path.join(ROOT, "lib", "webface.py")).read())

if fails:
    print("webface-workspaces-check: %d failed" % len(fails)); sys.exit(1)
print("webface-workspaces-check: ok")
