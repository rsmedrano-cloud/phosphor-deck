#!/usr/bin/env python3
"""A fleet host's hands from the web face (#184).

    python3 tests/webface-fleetact-check.py

No zellij, no ssh, no docker: the runs and the containers are stand-ins.
- lib/fleetact.py: upgrade, reboot, units and a runbook are `phosphor
  upkeep` (which asks its own question); ssh is `ssh -t`; a container's
  logs its engine's `logs -f`. A host off the fleet, a runbook it doesn't
  have, a name that isn't a container's, ssh to the brain or a target ssh
  would read as an option are refused. menu: the host's runbooks.
- restart/stop/start: only a verb of those, only a container the host
  lists, never on the demo's machines.
- lib/webrun.py: a fleet run's pane runs the command under `hold`, which
  keeps its last screen and says how it ended.
- the endpoints: menu with any login; run and act only with a login that
  may type, from the face's own page.
- face.js: ACT on the card, upkeep in a console, a yes/no before a
  container is touched.
"""
import json, os, subprocess, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
import containers, fleetact, webface, webrun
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

PROF = {"hosts": [{"name": "nimbus", "local": True},
                  {"name": "db-box", "ssh": "db-box", "user": "ops",
                   "actions": [{"name": "restart jellyfin", "run": "cd /srv/jf && docker compose restart"},
                               {"name": "", "run": "nameless"}]},
                  {"name": "relay", "ssh": "-oProxyCommand=evil"},
                  {"name": "phone", "role": "viewer", "ssh": "phone"}]}
UP = [sys.executable, os.path.join(ROOT, "lib", "upkeep.py")]

# ── what each choice runs ───────────────────────────────────────
for what in ("upgrade", "reboot", "units"):
    cmd, label = fleetact.argv(PROF, "db-box", what)
    need("%s is phosphor upkeep's own" % what, cmd == UP + [what, "db-box"], cmd)
cmd, label = fleetact.argv(PROF, "db-box", "run", "restart jellyfin")
need("a runbook is upkeep run HOST ACTION (it asks y itself)", cmd == UP + ["run", "db-box", "restart jellyfin"], cmd)
need("its label says what and where", label == "restart jellyfin on db-box", label)
cmd, why = fleetact.argv(PROF, "db-box", "run", "rm -rf /")
need("a runbook the host doesn't have is refused", cmd is None and "no action" in why, why)
cmd, why = fleetact.argv(PROF, "db-box", "run", None)
need("a runbook needs its name", cmd is None)
cmd, _ = fleetact.argv(PROF, "db-box", "ssh")
need("ssh is ssh -t to the profile's target", cmd == ["ssh", "-t", "ops@db-box"], cmd)
cmd, why = fleetact.argv(PROF, "nimbus", "ssh")
need("no ssh to the brain", cmd is None and "brain" in why, why)
cmd, why = fleetact.argv(PROF, "relay", "upgrade")
need("a target ssh would read as an option is refused", cmd is None, cmd)
cmd, why = fleetact.argv(PROF, "phone", "upgrade")
need("a viewer isn't the fleet's", cmd is None and "fleet" in why, why)
cmd, why = fleetact.argv(PROF, "elsewhere", "reboot")
need("a host off the profile is refused", cmd is None, cmd)
cmd, why = fleetact.argv(PROF, "db-box", "shell")
need("only the known actions", cmd is None and why == "no such action", why)
cmd, label = fleetact.argv(PROF, "db-box", "logs", container="jellyfin")
need("logs: the engine's logs -f over ssh -t", cmd[:3] == ["ssh", "-t", "ops@db-box"] and "logs -f --tail 200 jellyfin" in cmd[3], cmd)
cmd, _ = fleetact.argv(PROF, "", "logs", container="web")
need("logs on the brain run here", cmd[:2] == ["sh", "-c"] and "logs -f --tail 200 web" in cmd[2], cmd)
for bad in ("x;reboot", "-f", "$(id)", "", None):
    cmd, why = fleetact.argv(PROF, "db-box", "logs", container=bad)
    need("logs refuse %r" % (bad,), cmd is None and "container" in why, why)

m = fleetact.menu(PROF, "db-box")
need("menu: the host's runbooks, a nameless one left out",
     m == {"host": "db-box", "brain": False, "actions": [{"name": "restart jellyfin", "run": "cd /srv/jf && docker compose restart"}]}, m)
need("menu: the brain says so", fleetact.menu(PROF, "nimbus")["brain"] is True)
need("menu: none for a host off the fleet", fleetact.menu(PROF, "phone") is None and fleetact.menu(PROF, None) is None)

# ── a container restarted, stopped, started ─────────────────────
did = []
containers.fetch = lambda name, target, demo=False: ("docker", [("jellyfin", "running", "Up", "jf")], "")
containers.act = lambda target, engine, verb, cname: (did.append((target, engine, verb, cname)), (True, verb + "ed " + cname))[1]
ok, said = fleetact.act(PROF, "db-box", "restart", "jellyfin")
need("restart reaches containers.act with the host's target and engine",
     ok and did == [("ops@db-box", "docker", "restart", "jellyfin")], (ok, said, did))
for verb, name, why in (("kill", "jellyfin", "no such action"), ("stop", "x;id", "container"),
                        ("stop", "nginx", "no container"), ("stop", "jellyfin@", "container")):
    ok, said = fleetact.act(PROF, "db-box", verb, name)
    need("%s %s refused" % (verb, name), not ok and why in said, said)
ok, said = fleetact.act(PROF, "elsewhere", "stop", "jellyfin")
need("a host off the profile refused", not ok)
ok, said = fleetact.act(dict(PROF, deck={"demo": True}), "db-box", "stop", "jellyfin")
need("the demo's machines aren't touched", not ok and "demo" in said, said)
need("nothing else reached containers.act", len(did) == 1, did)

# ── a run's pane: the command, held open when it ends ───────────
lay = webrun.layout("fleet", False, ["ssh", "-t", "db-box"])
need("a fleet run's pane runs the command under hold",
     '"hold" "--" "ssh" "-t" "db-box"' in lay and '"-u" "ZELLIJ_SESSION_NAME"' in lay and "--act" not in lay, lay)
need("a DECK run is still panel --act", '"--act" "h"' in webrun.layout("h", False))
r = subprocess.run([sys.executable, os.path.join(ROOT, "lib", "webrun.py"), "hold", "--", "sh", "-c", "echo hi; exit 3"],
                   input="\n", capture_output=True, text=True, timeout=20)
need("hold: the command's lines, how it ended, then Enter closes",
     r.returncode == 3 and "hi" in r.stdout and "ended, exit 3 · Enter closes" in r.stdout, (r.returncode, r.stdout))

# ── the endpoints ───────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Runs:
    def __init__(self): self.started = []
    def start(self, key, confirmed=False, argv=None):
        self.started.append((key, argv)); return "0badc0de", None
runs = Runs()
deck = webface.Deck("nosuch", PROF)
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch", runs=runs))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/face/api/" % srv.server_address[1]
def call(path, body=None, cookie="t=yes", face="fleet"):
    h = {"Cookie": cookie}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.update({"Content-Type": "application/json", "X-Phosphor-Face": face})
    try:
        resp = urllib.request.urlopen(urllib.request.Request(base + path, data=data, headers=h), timeout=10)
        return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("fleet/menu?host=db-box", cookie="t=watch")
need("menu with any login", code == 200 and body["actions"][0]["name"] == "restart jellyfin", (code, body))
need("menu: 404 off the fleet", call("fleet/menu?host=phone")[0] == 404)
need("menu: 401 without the login", call("fleet/menu?host=db-box", cookie="")[0] == 401)
code, body = call("fleet/run", {"host": "db-box", "what": "upgrade"})
need("run: a run of upkeep upgrade", code == 200 and body["id"] == "0badc0de"
     and runs.started == [("upgrade db-box", UP + ["upgrade", "db-box"])], (code, body, runs.started))
code, body = call("fleet/run", {"host": "db-box", "what": "run", "action": "nope"})
need("run: a runbook it doesn't have, 400 and why", code == 400 and "no action" in body["error"], (code, body))
code, _ = call("fleet/run", {"host": "db-box", "what": "upgrade"}, cookie="t=watch")
need("run: a login that only watches is refused", code == 403, code)
code, _ = call("fleet/run", {"host": "db-box", "what": "upgrade"}, face="run")
need("run: only the face's own fleet header", code == 403, code)
need("run: GET isn't the way", call("fleet/run")[0] == 405)
code, body = call("containers/act", {"host": "db-box", "verb": "stop", "name": "jellyfin"})
need("act: the container stopped", code == 200 and body["ok"] and did[-1][2:] == ("stop", "jellyfin"), (code, body))
code, body = call("containers/act", {"host": "db-box", "verb": "stop", "name": "nginx"})
need("act: refused says why", code == 409 and not body["ok"] and "no container" in body["said"], (code, body))
code, _ = call("containers/act", {"host": "db-box", "verb": "stop", "name": "jellyfin"}, cookie="t=watch")
need("act: a login that only watches is refused", code == 403, code)
need("only the one upgrade ever started", len(runs.started) == 1, runs.started)
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the card's ACT only for a login that may type", "if (canType) {                   // its hands (#184)" in js)
need("ACT asks the host's menu", '"/face/api/fleet/menu?host="' in js)
need("its choices start a run in a console", '"/face/api/fleet/run"' in js and "openConsole({name: m.label" in js)
need("a container is touched only after a yes/no", 'if (!await ask(verb + " " + c.name' in js
     and js.index('if (!await ask(verb + " " + c.name') < js.index('"/face/api/containers/act"'))
need("the page never sends a command line", '"run":' not in js and "body: JSON.stringify(body)" in js)

if fails:
    print("webface-fleetact-check: %d failed" % len(fails)); sys.exit(1)
print("webface-fleetact-check: ok")
