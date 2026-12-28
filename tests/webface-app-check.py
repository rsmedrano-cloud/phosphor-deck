#!/usr/bin/env python3
"""The web face as an app (#186, #187): how it powers on and changes tab.

    python3 tests/webface-app-check.py

No zellij, no browser: what the page promises, read from its files.
- #186: the boot is the terminal's splash (#47), once a browser session,
  skipped by any key (swallowed) or a tap, never with reduced motion or on
  paper; a tab change sweeps #view only with the CRT effect on; the state
  carries the version the boot shows.
- #187: the service worker is served for the whole face and caches
  nothing; ⤓ APP takes the browser's offer; notices ring only while the
  face isn't looked at, never for what came before this browser first
  looked; find walks only the folders a tab shows, bounded, never into a
  mount, a hidden folder or a link; /face/api/find and /face/api/push
  behind the login; Ctrl+K and the deck's keys only when no pane and no
  field has them.
- #200: four transitions, each in its place: a crossfade when the tab
  changes with the CRT off (on, the sweep), a shared element from a tile
  that leads to a tab into the title, magnification when the same tab
  shows something else (from the tap), blur under every dialog; the View
  Transitions API with a CSS fallback; none move with reduced motion.
"""
import json, os, re, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith("ZELLIJ")]:
    del os.environ[k]                        # never the live deck's session
os.environ["HOME"] = tmp
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_PROFILE"] = PROF = os.path.join(tmp, "deck.toml")
open(PROF, "w").write('[deck]\nsession = "nosuch-app"\n')
WEB = os.path.join(ROOT, "share", "web")
fails = []
def need(what, ok, got=None):
    if not ok:
        fails.append(what); print("FAIL", what, "" if got is None else repr(got)[:300])

js = open(os.path.join(WEB, "face.js")).read()
css = open(os.path.join(WEB, "face.css")).read()
html = open(os.path.join(WEB, "index.html")).read()
py = open(os.path.join(ROOT, "lib", "webface.py")).read()

# ── #186: powering on, changing tab ──────────────────────────────
need("the boot sits over the screen, under the CRT glass", html.index('id="boot"') < html.index('id="crt"'))
need("once a browser session", 'sessionStorage.getItem("phosphor-booted")' in js)
need("never with reduced motion, never on paper",
     'if (seen || still() || document.body.classList.contains("paper")) return;' in js
     and 'matchMedia("(prefers-reduced-motion: reduce)")' in js)
need("any key skips it, and goes nowhere else",
     'window.addEventListener("keydown", skip, true)' in js and "e.stopPropagation(); end();" in js)
need("a tap skips it too", 'b.addEventListener("pointerdown", end' in js)
need("about a second, then it's gone by itself", re.search(r"setTimeout\(end, 1[0-9]{3}\)", js))
need("the terminal's own glyphs", all(g in js for g in ('P: ["█▀█", "█▀▀", "▀  "]', 'R: ["█▀█", "█▀▄", "▀ ▀"]')))
need("the boot's line has the version", '"version": VERSION' in py and 'bits.push("v" + state.version)' in js)
need("a tab change sweeps the view", "if (lastTab !== null && lastTab !== cur.name && !shifting) sweep();" in js
     and "#view.sweep { animation: sweep" in css)
need("the sweep only with the CRT effect on", 'if (still() || document.body.classList.contains("flat")) return;' in js)
rm = css[css.index("@media (prefers-reduced-motion: reduce)"):]
need("reduced motion stops every animation and hides the boot",
     "animation: none !important" in rm.split("\n")[0] and "#boot { display: none; }" in rm.split("\n")[0])

# ── #200: the four transitions ────────────────────────────────────
import shutil, subprocess
if shutil.which("node"):
    r = subprocess.run(["node", "--check", os.path.join(WEB, "face.js")], capture_output=True, text=True)
    need("face.js parses", r.returncode == 0, r.stderr)
need("every hash change goes through shift()", 'addEventListener("hashchange", () => shift(shiftKind(), () => render(true)))' in js
     and js.count('addEventListener("hashchange"') == 1)
kind = js[js.index("function shiftKind()"):]
kind = kind[:kind.index("\n  }") + 4]
need("another tab: shared from a tile, else the sweep with CRT on, the crossfade with it off",
     'if (to !== lastTab) return sharedFrom ? "shared" : crtOn() ? null : "fade";' in kind)
need("the same tab showing something else: magnification", 'return sub !== lastSub ? "magnify" : null;' in kind)
need("NOTES' filters in the address aren't another view", '["terminal", "live", "files"].includes(s)' in js)
need("a pane picked in the tab magnifies", 'else shift("magnify", () => render(true));' in js)
need("a tile that leads to a tab is the shared element", "e.target.closest(\"a.tile[href^='#']\")" in js
     and 'from.style.viewTransitionName = "ph-shared"' in js and '$("tab-name").style.viewTransitionName = "ph-shared"' in js)
sh = js[js.index("function shift(kind, update)"):]
sh = sh[:sh.index("\n  }") + 4]
need("reduced motion: no transition, the view still changes", "if (!kind || still()) return update();" in sh)
need("no View Transitions API: the CSS fade, the view still changes",
     'if (!document.startViewTransition) { update(); return restart($("view"), "fade"); }' in sh)
need("the sweep doesn't also run inside a transition", "shifting = true;" in sh and "finally { shifting = false; }" in sh)
need("magnification grows from the tap", "tapAt.x - r.left" in js and '#view.magnify { animation: magnify' in css
     and "@keyframes magnify { from { transform: scale(" in css)
need("the crossfade's fallback", "#view.fade { animation: fade" in css)
need("every dialog blurs what's behind it", re.search(r"dialog::backdrop \{[^}]*backdrop-filter: blur\(", css)
     and "dialog[open]::backdrop { animation: blur-in" in css)
need("reduced motion: no backdrop or view transition moves either",
     "::backdrop, ::view-transition-group(*), ::view-transition-old(*), ::view-transition-new(*) { animation: none !important; }" in rm)
need("render() reads the transition state declared with lastTab, before it",
     'let lastTab = null, lastSub = "", shifting = false;' in js)

# ── #187: an app ─────────────────────────────────────────────────
import fileview, webface, webtabs
sw = open(os.path.join(WEB, "sw.js")).read()
need("the service worker caches nothing and takes no fetches",
     "caches" not in re.sub(r"//.*", "", sw) and '"fetch"' not in sw)
need("a tap on a notice opens its tab", "notificationclick" in sw and "c.postMessage({tab})" in sw
     and 'navigator.serviceWorker.addEventListener("message"' in js)
need("registered for the whole face", 'navigator.serviceWorker.register("/face/sw.js", {scope: "/"})' in js)
need("⤓ APP takes the browser's offer, and goes once installed",
     '"beforeinstallprompt"' in js and "offer.prompt()" in js and '"appinstalled"' in js and 'id="install"' in html)
need("notices only while the face isn't looked at", "(document.hidden || !document.hasFocus())" in js)
need("never what came before this browser first looked", "if (seen !== null && notifying()" in js
     and 'localStorage.setItem("phosphor-news"' in js)
need("a tab's bell rings once, when it starts", "if (!rang.has(b))" in js)
need("BELL asks the browser, then says what [push] does when closed",
     "Notification.requestPermission()" in js and "/face/api/push" in js and 'id="bell"' in html)
need("the state carries the latest notices", 'new["news"] = ' in py)
need("the deck's keys never when a pane or a field has them",
     'if (a && (a.classList.contains("sink") || busy(a, null))) return;' in js)
need("Ctrl+K opens the palette; Alt-1…9 a tab; ? the keys",
     '(k === "k" || k === "K")) openPalette()' in js and "/^Digit[1-9]$/.test(e.code)" in js and "keyList()" in js)
need("Esc closes the palette, whatever its field does with Esc", 'else if (e.key === "Escape") { e.preventDefault(); end(); }' in js)
need("the palette finds files through the face", '"/face/api/find?q="' in js and "openFile(f)" in js)

# find: the folders a tab shows, bounded
base = os.path.join(tmp, "proj")
for d in ("src/deep/er", ".hidden", "node_modules/x", "disk/inside"):
    os.makedirs(os.path.join(base, d))
for f in ("src/report.md", "src/deep/er/report-old.md", ".hidden/report.md", "node_modules/x/report.md",
          "disk/inside/report.md", "README"):
    open(os.path.join(base, f), "w").write("x")
os.makedirs(os.path.join(tmp, "elsewhere"))
open(os.path.join(tmp, "elsewhere", "report-secret.md"), "w").write("x")
os.symlink(os.path.join(tmp, "elsewhere"), os.path.join(base, "link"))
mounts = {os.path.join(base, "disk")}
got = fileview.find(["~/proj"], "REPORT", mounts=mounts)
paths = sorted(f["path"] for f in got["found"])
need("find: by name, case ignored, breadth first", paths == ["src/deep/er/report-old.md", "src/report.md"]
     and got["found"][0]["path"] == "src/report.md" and got["found"][0]["root"] == "~/proj", got)
need("find: every word", [f["path"] for f in fileview.find(["~/proj"], "report old", mounts=mounts)["found"]]
     == ["src/deep/er/report-old.md"])
need("find: a folder is found too", any(f["dir"] and f["path"] == "src/deep" for f in fileview.find(["~/proj"], "deep", mounts=mounts)["found"]))
need("find: nothing for nothing", fileview.find(["~/proj"], "  ", mounts=mounts) == {"found": [], "more": False})
need("find: the link is listed by name, never followed", not any("secret" in f["name"] for f in got["found"])
     and any(f["path"] == "link" for f in fileview.find(["~/proj"], "link", mounts=mounts)["found"]))
ticks = iter(range(0, 10 ** 6))
need("find: a walk that runs out of time stops, and says so",
     fileview.find(["~/proj"], "report", mounts=mounts, clock=lambda: next(ticks) * 0.6)["more"] is True)
need("mountpoints: read from the kernel's list, spaces unescaped",
     fileview.mountpoints("a /mnt/my\\040disk ext4 rw 0 0\nb /home/x/fleet/db-box fuse.rclone rw 0 0\n")
     == {"/mnt/my disk", "/home/x/fleet/db-box"})

# the endpoints
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Keeper:                                  # starts no zellij session
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
webtabs.Keeper = Keeper
deck = webface.Deck("nosuch-app", {})
deck.touch = lambda: None
deck.state = {"tabs": [{"name": "FILES", "panes": [{"draws": "files", "on": "~/proj"}]}]}
deck.version = 1
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch-app"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d" % srv.server_address[1]
def get(path, cookie="t=watch"):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url + path, headers={"Cookie": cookie}), timeout=20)
        return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
st, h, body = get("/face/sw.js", cookie="")
need("the service worker, before the login too, for the whole face", st == 200 and h.get("Service-Worker-Allowed") == "/"
     and h.get("Content-Type", "").startswith("text/javascript"), (st, h))
st, h, body = get("/face/api/find?q=report")
need("GET find: any login, the folders a tab shows", st == 200 and
     sorted(f["path"] for f in json.loads(body)["found"]) ==
     ["disk/inside/report.md", "src/deep/er/report-old.md", "src/report.md"], body)   # disk/ is no real mount here
need("GET find: not without the login", get("/face/api/find?q=report", cookie="")[0] == 401)
deck.state = {"tabs": []}
need("GET find: no tab shows a folder, nothing found", json.loads(get("/face/api/find?q=report")[2])["found"] == [])
st, h, body = get("/face/api/push")
need("GET push: off says off", st == 200 and json.loads(body) == {"on": False, "server": ""}, body)
deck.prof = {"push": {"enabled": True, "url": "https://ntfy.example", "topic": "secret-topic"}}
st, h, body = get("/face/api/push")
need("GET push: on names the server, never the topic", json.loads(body) == {"on": True, "server": "ntfy.example"}
     and b"secret" not in body, body)
srv.shutdown()

if fails:
    print("webface-app-check: %d failed" % len(fails)); sys.exit(1)
print("webface-app-check: ok")
