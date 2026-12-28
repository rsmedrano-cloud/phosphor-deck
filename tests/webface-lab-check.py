#!/usr/bin/env python3
"""The web face's LAB page, the lab's front page (#182).

    python3 tests/webface-lab-check.py

No zellij, no systemd: zellij's listings and screens are stubbed, units come
from services' demo states, checks.json is written here.
- an assistant is found in a pane's cmd, its args, or inside a workspace's
  `bash -lc` line; a shell, an editor, ssh and a dash aren't agents.
- a check's tile opens its `open`, else a URL check's origin (not the
  /health it polls); a port check opens nothing.
- services: every polled host's checks in the profile's order, as of the
  last round (up with its latency, down with why, not checked yet); a
  viewer's checks aren't polled; [services] extra's units after them.
- a checks round keeps each check's latency (ms), none for one that's down.
- an agent works while its screen changes, idles once it stops (the page
  counts from `changed`), waits on you when its tab rang, is off with no
  process.
- the face's state carries LAB: the agents of the profile's tabs, each with
  its folder; `[screens.web] lab = false` leaves it out.
- the page: LAB first in the rail at #~lab, landed on when `land` names no
  tab, its three sections. (Driven in a browser on the demo machine.)
- found (#191): an engine's Ports column read (tcp, published only); a
  container's published port no check of its host covers is proposed, a
  fleet host's loopback-bound one never, the brain's is; each host read at
  most once every FOUND_EVERY; ADD writes only a found port, a url check
  when http answers else a port check, after the host's block, a .bak
  first; the endpoints behind the login, ADD only for one that may type.
"""
import http.server, json, os, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_TABS_D"] = os.path.join(tmp, "tabs.d")
import tomllib
import lab, checks, webface, proc, hotswap

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

# ── who's an agent ──────────────────────────────────────────────
need("claude as the cmd", lab.agent_of({"cmd": "claude"}) == "claude")
need("codex by its path, with args", lab.agent_of({"cmd": "/usr/local/bin/codex", "args": ["--full-auto"]}) == "codex")
need("inside a workspace's bash -lc line", lab.agent_of(
    {"cmd": "bash", "args": ["-lc", "claude --continue || exec claude"], "cwd": "~/work/nimbus"}) == "claude")
need("aider through phosphor run", lab.agent_of({"cmd": "phosphor run -- aider"}) == "aider")
for spec in ({"cmd": ""}, {"cmd": "nvim"}, {"ssh": "db-box"}, {"dash": ["fleet"]}, {"cmd": "bash", "args": ["-l"]},
             {"cmd": "less", "args": ["claude-notes.txt"]}):
    need("not an agent: %s" % json.dumps(spec), lab.agent_of(spec) is None, lab.agent_of(spec))

# ── where a tile opens ──────────────────────────────────────────
need("a URL check opens its origin", lab.opens({"url": "http://db-box:8096/health"}) == "http://db-box:8096/")
need("open wins", lab.opens({"url": "https://nimbus/api/ping", "open": "https://nimbus/ui"}) == "https://nimbus/ui")
need("a port opens nothing", lab.opens({"port": 5432}) is None)
need("an open that isn't a URL is ignored", lab.opens({"port": 22, "open": "javascript:alert(1)"}) is None)

# ── services, from checks.json ──────────────────────────────────
PROFILE = tomllib.loads('''
[deck]
session = "nosuch"

[[hosts]]
name = "db-box"
ssh  = "db-box"
ip   = "203.0.113.10"

[[hosts.checks]]
name = "jellyfin"
url  = "http://203.0.113.10:8096/health"

[[hosts.checks]]
name = "postgres"
port = 5432

[[hosts.checks]]
url  = "https://203.0.113.10:9443/"

[[hosts]]
name = "relay"
ssh  = "relay"
role = "viewer"

[[hosts.checks]]
name = "never"
port = 22

[[tabs]]
name  = "NIMBUS"
panes = [ { cmd = "bash", args = ["-lc", "claude --continue || exec claude"], cwd = "~/work/nimbus" },
          { cmd = "", cwd = "~/work/nimbus" } ]

[[tabs]]
name  = "SHELL"
panes = [ { cmd = "" } ]

[[tabs]]
name  = "CODEX"
panes = [ { cmd = "codex" } ]
''')
checks.write({"t": time.time(), "hosts": {"db-box": [
    {"name": "jellyfin", "ok": True, "err": None, "ms": 23},
    {"name": "postgres", "ok": False, "err": "refused", "ms": None}]}})
sv = lab.services(PROFILE)
need("every polled host's checks, in order; a viewer's aren't polled",
     [(s["host"], s["name"]) for s in sv] == [("db-box", "jellyfin"), ("db-box", "postgres"), ("db-box", "203.0.113.10:9443")],
     [(s["host"], s["name"]) for s in sv])
by = {s["name"]: s for s in sv}
need("up, with the last round's latency and where it opens",
     by["jellyfin"]["st"] == "ok" and by["jellyfin"]["ms"] == 23 and by["jellyfin"]["open"] == "http://203.0.113.10:8096/",
     by["jellyfin"])
need("down, with why, no latency, its port", by["postgres"]["st"] == "bad" and by["postgres"]["why"] == "refused"
     and by["postgres"]["ms"] is None and by["postgres"]["port"] == 5432 and by["postgres"]["open"] is None, by["postgres"])
need("not checked yet", by["203.0.113.10:9443"]["st"] == "idle", by["203.0.113.10:9443"])
units = lab.services(dict(PROFILE, services={"extra": ["user:syncthing.service"]}), fake=True)[3:]
need("[services] extra's units after the checks, as tiles",
     [u["name"] for u in units][:1] == ["syncthing"] and all(u["kind"] == "unit" and u["st"] == "ok" for u in units), units)

# ── a round keeps the latency ───────────────────────────────────
class Up(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
up = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Up)
threading.Thread(target=up.serve_forever, daemon=True).start()
import socket
s = socket.socket(); s.bind(("127.0.0.1", 0)); closed = s.getsockname()[1]; s.close()
ck = checks.Checker()
sp = {"db-box": [("web", ("url", "http://127.0.0.1:%d/" % up.server_port)), ("pg", ("port", ("127.0.0.1", closed)))]}
ck.round(sp)
got = {c["name"]: c for c in ck.round(sp)["db-box"]}
need("an answer keeps its latency in ms", isinstance(got["web"]["ms"], int) and 0 <= got["web"]["ms"] < 5000, got["web"])
need("a check that's down has none", got["pg"]["ok"] is False and got["pg"]["ms"] is None, got["pg"])
up.shutdown()

# ── an agent's state ────────────────────────────────────────────
screens = {}
ag = lab.Agents(lambda sess, pid: screens.get(pid, ""))
z = {"id": 7}
screens[7] = "✻ Thinking…\n> \n────────\n"
t0 = 1000.0
r = ag.row("NIMBUS", {"cwd": "~/work/nimbus"}, "claude", z, "deck", False, now=t0)
need("first look: idle, never seen change", r["st"] == "idle" and r["changed"] is None and r["folder"] == "~/work/nimbus", r)
need("its last line, rules left out", r["last"] == ">", r["last"])
screens[7] = "✻ Thinking… 3s\n> \n"
r = ag.row("NIMBUS", {}, "claude", z, "deck", False, now=t0 + lab.AGENT_EVERY)
need("its screen changed: working", r["st"] == "working" and r["changed"] == int(t0 + lab.AGENT_EVERY), r)
r = ag.row("NIMBUS", {}, "claude", z, "deck", False, now=t0 + lab.AGENT_EVERY + 1)
need("looked again too soon: still working, the screen not read", r["st"] == "working", r)
r = ag.row("NIMBUS", {}, "claude", z, "deck", False, now=t0 + lab.AGENT_EVERY + lab.WORKING + 1)
need("still for a while: idle, counted from when it changed", r["st"] == "idle" and r["changed"] == int(t0 + lab.AGENT_EVERY), r)
r = ag.row("NIMBUS", {}, "claude", z, "deck", True, now=t0 + 100)
need("the tab rang: waiting on you", r["st"] == "waiting", r)
r = ag.row("NIMBUS", {}, "claude", None, "deck", False, now=t0 + 100)
need("no process: off", r["st"] == "off" and r["last"] == "not running", r)
r = ag.row("NIMBUS", {}, "claude", {"id": 8, "exited": True}, "deck", False, now=t0 + 100)
need("an exited pane: off", r["st"] == "off", r)

# ── the face's state ────────────────────────────────────────────
listing = {"tabs": [], "panes": []}
proc.listing = lambda sess, *args, **kw: listing["tabs"] if "list-tabs" in args else listing["panes"]
proc.screen = lambda sess, pane, *a, **kw: "working on it\n"
hotswap.argv_of = lambda sess, pid: None
listing["tabs"] = [{"tab_id": 0, "position": 0, "name": "NIMBUS ●", "has_bell_notification": True},
                   {"tab_id": 1, "position": 1, "name": "SHELL"}]
listing["panes"] = [
    {"id": 1, "tab_id": 0, "terminal_command": "/bin/bash -lc claude --continue || exec claude", "pane_rows": 30, "pane_columns": 100},
    {"id": 2, "tab_id": 0, "terminal_command": "/bin/bash -l", "pane_rows": 30, "pane_columns": 60},
    {"id": 3, "tab_id": 1, "terminal_command": "/bin/bash -l", "pane_rows": 30, "pane_columns": 100}]

def state(prof):
    d = webface.Deck("nosuch", prof)
    d.cards = lambda *a: {}
    d.refresh()
    return d.state

st = state(PROFILE)
need("the state carries LAB", isinstance(st.get("lab"), dict) and st["look"].get("lab") is True, st.get("look"))
ags = {a["tab"]: a for a in st["lab"]["agents"]}
need("the profile's tabs with an assistant, and only those", sorted(ags) == ["CODEX", "NIMBUS"], sorted(ags))
need("NIMBUS: claude, its folder, waiting (its tab rang)",
     ags["NIMBUS"]["agent"] == "claude" and ags["NIMBUS"]["folder"] == "~/work/nimbus" and ags["NIMBUS"]["st"] == "waiting",
     ags.get("NIMBUS"))
need("CODEX isn't in the running deck: off", ags["CODEX"]["st"] == "off", ags.get("CODEX"))
need("its services too", [s["name"] for s in st["lab"]["services"]][:2] == ["jellyfin", "postgres"], st["lab"]["services"])
st = state(dict(PROFILE, screens={"web": {"lab": False}}))
need("lab = false: no LAB", "lab" not in st and st["look"]["lab"] is False, st.get("look"))

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share/web/face.js")).read()
need("LAB has an address no tab can have", 'const LAB = "~lab"' in js)
need("first in the rail", js.index('a.href = "#" + LAB') < js.index("state.tabs.forEach((t, i) =>"))
need("landed on when land names no tab",
     "(state.look || {}).land) || (labOn() ? labTab" in js)
need("its three sections", all('section("%s"' % s in js for s in ("SERVICES", "AGENTS", "FLEET")))
need("a service's tile opens in a new tab, never this one", 't.target = "_blank"; t.rel = "noopener"' in js)

import profcheck
bad = profcheck.problems(dict(PROFILE, hosts=[dict(PROFILE["hosts"][0], checks=[{"port": 22, "open": "ftp://x"}])],
                           screens={"web": {"lab": "yes"}}))
need("profcheck: open must be a URL, lab a true/false",
     any("open is the URL" in w for _, w in bad) and any("lab" in str(x) for x in bad), bad)

# ── found: containers no check covers yet (#191) ────────────────
need("Ports: published tcp, both families; not exposed-only, udp or a range",
     lab.published("0.0.0.0:8096->8096/tcp, :::8096->8096/tcp, 8080/tcp, 0.0.0.0:53->53/udp, "
                   "0.0.0.0:8000-8002->8000-8002/tcp, 127.0.0.1:5432->5432/tcp")
     == [("0.0.0.0", 8096), ("::", 8096), ("127.0.0.1", 5432)])
need("Ports: an engine's listing parsed, its text cleaned",
     lab.parse_ports("ENGINE=docker\njelly\x1b[31mfin\t0.0.0.0:8096->8096/tcp\nquiet\t\n")
     == ("docker", [("jellyfin", "0.0.0.0:8096->8096/tcp"), ("quiet", "")]), lab.parse_ports("ENGINE=docker\njelly\x1b[31mfin\t0.0.0.0:8096->8096/tcp\n"))
PTEXT = '''[deck]
session = "nosuch"

[[hosts]]
name = "brainy"
local = true
role = "brain"

[[hosts]]
name = "db-box"
ssh  = "db-box"
ip   = "203.0.113.10"

[[hosts.checks]]
name = "postgres"
port = 5432

# the next host
[[hosts]]
name = "relay"
ssh  = "relay"

[[tabs]]
name = "SHELL"
panes = [ { cmd = "" } ]
'''
PPATH = os.path.join(tmp, "deck.toml")
open(PPATH, "w").write(PTEXT)
os.environ["PHOSPHOR_PROFILE"] = PPATH
LIST = {"db-box": "ENGINE=docker\njellyfin\t0.0.0.0:8096->8096/tcp, :::8096->8096/tcp\n"
                  "pg\t0.0.0.0:5432->5432/tcp\nadmin\t127.0.0.1:9000->9000/tcp\nworker\t\n",
        "brainy": "ENGINE=podman\ngrafana\t127.0.0.1:3000->3000/tcp\n",
        "relay": ""}
reads = []
def fake_run(target, script, timeout=30):
    reads.append(target)
    name = {None: "brainy", "db-box": "db-box", "relay": "relay"}[target]
    return (255, "") if name == "relay" else (0, LIST[name])
lab._found.clear()
f = lab.found(tomllib.loads(PTEXT), run=fake_run)
got = sorted((x["host"], x["name"], x["port"]) for x in f["found"])
need("found: a fleet host's published port, once for both families", ("db-box", "jellyfin", 8096) in got, got)
need("found: a port a check covers isn't", not any(p == 5432 for _, _, p in got), got)
need("found: a fleet host's loopback-bound port never is", not any(p == 9000 for _, _, p in got), got)
need("found: the brain's loopback-bound port is (the brain checks it)", ("brainy", "grafana", 3000) in got, got)
need("found: a host that doesn't answer says so", f["problems"] == [{"host": "relay", "why": "can't reach it over ssh"}]
     and f["brain"] is True, f)
n = len(reads)
lab.found(tomllib.loads(PTEXT), run=fake_run)
need("found: each host read at most once every FOUND_EVERY, however many ask", len(reads) == n, reads)
need("found: no brain in [[hosts]], it says so",
     lab.found({"hosts": [{"name": "db-box", "ssh": "db-box"}]}, run=fake_run)["brain"] is False)

need("covers: a url's own port, or 80/443", lab.covers({"checks": [{"url": "http://x:8096/health"}, {"url": "https://x/"},
                                                                   {"url": "http://y/"}, {"port": 22}]}) == {8096, 443, 80, 22})
need("host_end: after the host's block and its checks, before the next host's comment",
     PTEXT.split("\n")[lab.host_end(PTEXT, "db-box") - 1] == "port = 5432"
     and PTEXT.split("\n")[lab.host_end(PTEXT, "brainy") - 1] == 'role = "brain"', lab.host_end(PTEXT, "db-box"))
need("host_end: no such host", lab.host_end(PTEXT, "nimbus") is None)

c, why = lab.add("db-box", 9000, run=fake_run, probe=lambda c: None)
need("add: only a port found there, never what a request names", c is None and "nothing found" in why
     and open(PPATH).read() == PTEXT, why)
c, why = lab.add("db-box", 8096, run=fake_run, probe=lambda c: None)
text = open(PPATH).read()
pr = tomllib.loads(text)
db = next(h for h in pr["hosts"] if h["name"] == "db-box")
need("add: http answers, a url check on the host's address", why is None and c == {"name": "jellyfin", "url": "http://203.0.113.10:8096/"}
     and db["checks"][-1] == c, (c, why))
need("add: written under its host, before the next host's comment",
     text.index('url  = "http://203.0.113.10:8096/"') < text.index("# the next host"), text)
need("add: the profile as it was in deck.toml.bak", open(PPATH + ".bak").read() == PTEXT)
need("add: what it covers now isn't found again", not any(x["port"] == 8096 for x in lab.found(pr, run=fake_run)["found"]))
c, why = lab.add("brainy", 3000, run=fake_run, probe=lambda c: "refused")
need("add: no http there, a port check", why is None and c == {"name": "grafana", "port": 3000}
     and next(h for h in tomllib.loads(open(PPATH).read())["hosts"] if h["name"] == "brainy")["checks"] == [c], (c, why))

# the endpoints
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
import webtabs, urllib.request, urllib.error
class Keeper:
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
webtabs.Keeper = Keeper
open(PPATH, "w").write(PTEXT)
lab._found.clear()
import containers
containers.run = fake_run
deck = webface.Deck("nosuch", tomllib.loads(PTEXT))
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
api = "http://127.0.0.1:%d/face/api/" % srv.server_address[1]
def call(path, body=None, cookie="t=yes", face="lab"):
    h = {"Cookie": cookie}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.update({"Content-Type": "application/json", "X-Phosphor-Face": face})
    try:
        r = urllib.request.urlopen(urllib.request.Request(api + path, data=data, headers=h), timeout=20)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("lab/found", cookie="t=watch")
need("GET lab/found: any login", code == 200 and ("db-box", 8096) in [(x["host"], x["port"]) for x in body["found"]], (code, body))
need("GET lab/found: not without the login", call("lab/found", cookie="")[0] == 401)
need("GET lab/add isn't the way", call("lab/add")[0] == 405)
need("POST lab/add: a login that only watches is refused", call("lab/add", {"host": "db-box", "port": 8096}, cookie="t=watch")[0] == 403)
need("POST lab/add: only with the face's lab header", call("lab/add", {"host": "db-box", "port": 8096}, face="tab")[0] == 403)
need("nothing written by a refused POST", open(PPATH).read() == PTEXT)
checks.probe = lambda c, timeout=5: "not http"
code, body = call("lab/add", {"host": "db-box", "port": 8096})
need("POST lab/add: written", code == 200 and body["check"] == {"name": "jellyfin", "port": 8096} and "port = 8096" in open(PPATH).read(), (code, body))
code, body = call("lab/add", {"host": "db-box", "port": 8096})
need("POST lab/add: twice is refused, says why", code == 409 and "nothing found" in body["error"], (code, body))
srv.shutdown()
need("the page: FOUND asked only while LAB is drawn, its tiles ADD with a question",
     "discover(fbox)" in js and "stopDisc();" in js and '"/face/api/lab/add", "lab"' in js and 'el("button", "", "ADD")' in js)

print("\n%d failed" % len(fails) if fails else "\nall ok")
sys.exit(1 if fails else 0)
