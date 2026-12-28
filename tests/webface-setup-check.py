#!/usr/bin/env python3
"""The web face's SETUP page (#189): tunnels, the clipboard, the profile, doctor.

    python3 tests/webface-setup-check.py

No zellij, no systemd, no ssh, no hub of the live deck: tunnels' listing and
on/off are stubbed, the clipboard's hub is a socketpair, apply and doctor
are stand-ins, the runtime dir and HOME are temp folders.
- tunnels: only a host the listing has is turned on or off.
- the clipboard: the face links as `web face`, sends what you paste as one
  clip, shows what another screen copies; nothing when sync is off or too
  big; a watching login never gets the clip's text.
- the profile: one that doesn't parse says TOML's words; profcheck's
  problems; what apply would do comes from apply's own dry run with the
  text standing in; save writes through write_profile (.bak first, refused
  when it changed meanwhile) and applies without --yes.
- doctor: --json's sections, rows, issues and blockers from the same run;
  an issue's FIX only for a few phosphor commands; a reading served again.
- the endpoints: reading tunnels and doctor with any login; the profile and
  the clipboard's text only with one that may type; every change from the
  face's own page; a dropped file into ~/received, its path onto the clip.
- the page: SETUP's address, its four boxes, the profile editor checks
  before it saves and never restarts.
"""
import io, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith("ZELLIJ")]:
    del os.environ[k]                        # never the live deck's session
os.environ["HOME"] = tmp
os.environ["XDG_RUNTIME_DIR"] = os.path.join(tmp, "run")     # never the live deck's clipboard hub
os.makedirs(os.environ["XDG_RUNTIME_DIR"])
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_PROFILE"] = PROF = os.path.join(tmp, "deck.toml")
TEXT = '[deck]\nsession = "nosuch-setup"\n\n[clipboard]\nsync = true\n\n[[tabs]]\nname = "SHELL"\npanes = [ { cmd = "" } ]\n'
open(PROF, "w").write(TEXT)

import websetup, webface, webtabs, tunnels, doctor, deckconf
fails = []
def need(what, ok, got=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or got is None else ": %r" % (got,)))
    if not ok:
        fails.append(what)

# ── tunnels ──────────────────────────────────────────────────────
LIST = [{"host": "db-box", "state": "off", "forwards": [{"local": "33307", "target": "127.0.0.1:3306", "label": None, "listening": None}]}]
did = []
tunnels.listing = lambda: LIST
tunnels.quietly = lambda fn, host: (did.append((fn.__name__, host)), (True, host + ": 1/1 forwards listening"))[1]
need("tunnel: on for a host the listing has", websetup.tunnel("db-box", True) == (True, "db-box: 1/1 forwards listening")
     and did == [("on", "db-box")], did)
need("tunnel: off", websetup.tunnel("db-box", False)[0] and did[-1] == ("off", "db-box"))
need("tunnel: no other host", websetup.tunnel("nimbus; rm -rf ~", True) == (False, "no such tunnel") and len(did) == 2)

# ── the clipboard ────────────────────────────────────────────────
import base64, clipsync
prof = deckconf.tomllib.loads(TEXT)
face_end, hub_end = socket.socketpair()
c = websetup.Clip(connect=lambda: face_end)
st = c.state(prof)
hub_end.settimeout(3)
hello = hub_end.recv(4096)
need("clip: the face links as one more screen", hello == b"F web\nH web face\n", hello)
need("clip: sync on, no clip yet", st["on"] is True and st["clip"] is None and st["max"] == 256 * 1024, st)
need("clip: paste goes as one clip", c.send("héllo\nworld", prof) is None
     and hub_end.recv(4096) == b"C " + base64.b64encode("héllo\nworld".encode()) + b"\n")
hub_end.sendall(b"C " + base64.b64encode(b"from the laptop") + b"\n")
for _ in range(50):
    if c.last == "from the laptop":
        break
    time.sleep(0.05)
need("clip: another screen's copy shows", c.state(prof)["clip"] == "from the laptop")
need("clip: a watching login gets no text", "clip" not in c.state(prof, full=False))
need("clip: too big is refused", "up to" in c.send("x" * (256 * 1024 + 1), prof))
need("clip: sync off says so, sends nothing", "sync = true" in c.send("x", {"clipboard": {"sync": False}}))

# ── the profile ──────────────────────────────────────────────────
r = websetup.check('[deck\nsession = "x"')
need("check: one that doesn't parse says TOML's words", r["ok"] is False and r["error"] and r["plan"] is None, r)
seen = []
PLAN = {"reload": ["SHELL"], "add": [], "remove": [], "order": [], "restart": [], "units": [], "screens": [], "kinds": {}}
def fake_plan_run(argv, **k):
    seen.append(argv)
    toml = open(argv[-1]).read()
    return subprocess.CompletedProcess(argv, 0, "gen chatter\n" + json.dumps({"ok": True, "plan": dict(PLAN, seen=toml)}) + "\n", "")
r = websetup.check(TEXT.replace('name = "SHELL"', 'name = "SHELL"\nbogus = 1'), run=fake_plan_run)
need("check: profcheck's problems", r["ok"] and any("bogus" in w for _, w in r["problems"]), r["problems"])
need("check: what apply would do, from apply's dry run with the text standing in",
     r["plan"]["reload"] == ["SHELL"] and "bogus = 1" in r["plan"]["seen"] and "--dry-run" in websetup.PLAN_PY
     and "deckconf.load = lambda: (new, real)" in websetup.PLAN_PY, r["plan"])
need("check: the temp file is gone", not os.path.exists(seen[-1][-1]))
applied = []
def fake_apply(argv, **k):
    applied.append(argv)
    return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": True, "reloaded": ["SHELL"], "pending": {"tabs": [], "restart": [], "order": False}}) + "\n", "")
NEW = TEXT.replace('name = "SHELL"', 'name = "SHELLS"')
got, why = websetup.save(NEW, "not what's there", run=fake_apply)
need("save: a profile that changed meanwhile isn't written over", got is None and "changed meanwhile" in why and open(PROF).read() == TEXT, why)
got, why = websetup.save("[deck", TEXT, run=fake_apply)
need("save: one that doesn't parse isn't written", got is None and open(PROF).read() == TEXT and not applied, why)
got, why = websetup.save(NEW, TEXT, run=fake_apply)
need("save: written, the old one in deck.toml.bak", why is None and open(PROF).read() == NEW and open(PROF + ".bak").read() == TEXT, why)
need("save: then applied, never with --yes", applied and applied[-1][-2:] == ["apply", "--json"] and "--yes" not in applied[-1]
     and got["applied"]["reloaded"] == ["SHELL"], applied)
open(PROF, "w").write(TEXT)

# ── doctor ───────────────────────────────────────────────────────
def fake_run(profile=None):
    print("\n" + doctor.rule("PATH"))
    print(doctor.row(doctor.OK, "~/.local/bin in PATH", "yes"))
    print(doctor.row(doctor.WARN, "profile", "changed since the last gen", note="phosphor apply"))
    print("\n" + doctor.rule("summary"))
    print("  " + doctor.BAD + " no FUSE, no fleet file tree")
    print("  " + doctor.WARN + " the profile changed since the last gen: phosphor apply")
    return 2
real_run, doctor.run = doctor.run, fake_run
rep = doctor.report(None)
doctor.run = real_run
need("doctor --json: sections and rows", rep["sections"] == [{"title": "PATH", "rows": [
    {"st": "ok", "label": "~/.local/bin in PATH", "value": "yes", "note": ""},
    {"st": "warn", "label": "profile", "value": "changed since the last gen", "note": "phosphor apply"}]}], rep["sections"])
need("doctor --json: issues, blockers, its exit", rep["issues"] == ["the profile changed since the last gen: phosphor apply"]
     and rep["blockers"] == ["no FUSE, no fleet file tree"] and rep["exit"] == 2, rep)
need("doctor --json: row and rule are doctor's own again", doctor.row is not None and "─" in doctor.rule("x", 20))
need("fix: only a few phosphor commands", websetup.fix_of("x: phosphor apply") == "phosphor apply"
     and websetup.fix_of("screens.phone has no layout yet: phosphor gen") == "phosphor gen"
     and websetup.fix_of("the profile isn't this machine's: run phosphor init") is None
     and websetup.fix_of("sudo loginctl enable-linger $(id -un)") is None)
need("fix_argv: a FIX runs only what FIXES says", websetup.fix_argv("phosphor voice install")[1:] == ["voice", "install"]
     and websetup.fix_argv("phosphor restart") is None and websetup.fix_argv("rm -rf /") is None)
runs_doc = []
def fake_doc(argv, **k):
    runs_doc.append(argv)
    return subprocess.CompletedProcess(argv, 1, json.dumps(rep) + "\n", "")
d = websetup.doctor(run=fake_doc)
need("doctor: each issue with its fix", d["issues"] == [{"text": "the profile changed since the last gen: phosphor apply", "fix": "phosphor apply"}]
     and d["blockers"] == [{"text": "no FUSE, no fleet file tree", "fix": None}] and runs_doc[-1][-2:] == ["doctor", "--json"], d)
websetup.doctor(run=fake_doc)
need("doctor: a reading served again, not run again", len(runs_doc) == 1)
websetup.doctor(again=True, run=fake_doc)
need("doctor: again runs it again", len(runs_doc) == 2)

# ── the endpoints ───────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
class Keeper:
    def __init__(self, *a, **k): pass
    def sync(self, *a, **k): pass
class Runs:
    started = []
    def start(self, key, confirmed=False, argv=None):
        Runs.started.append((key, argv)); return "abcd1234", None
webtabs.Keeper = Keeper
websetup.Clip.state = lambda self, prof, full=True: {"on": True, "n": 0, "max": 1, "screens": [], **({"clip": "secret"} if full else {})}
sent = []
websetup.Clip.send = lambda self, text, prof: sent.append(text)
deck = webface.Deck("nosuch-setup", None)
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch-setup", runs=Runs()))
threading.Thread(target=srv.serve_forever, daemon=True).start()
api = "http://127.0.0.1:%d/face/api/setup/" % srv.server_address[1]
def call(path, body=None, cookie="t=yes", face="setup", raw=None, ctype="application/json", extra=None):
    h = {"Cookie": cookie}
    data = None
    if body is not None or raw is not None:
        data = raw if raw is not None else json.dumps(body).encode()
        h.update({"Content-Type": ctype, "X-Phosphor-Face": face})
    h.update(extra or {})
    try:
        r = urllib.request.urlopen(urllib.request.Request(api + path, data=data, headers=h), timeout=20)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("tunnels", cookie="t=watch")
need("GET tunnels: any login", code == 200 and body["tunnels"][0]["host"] == "db-box", (code, body))
need("GET tunnels: not without the login", call("tunnels", cookie="")[0] == 401)
code, body = call("clip", cookie="t=watch")
need("GET clip: a watching login, no text", code == 200 and "clip" not in body, body)
need("GET clip: a typing login, the text", call("clip")[1].get("clip") == "secret")
need("GET profile: a watching login is refused (a token may be in it)", call("profile", cookie="t=watch")[0] == 403)
code, body = call("profile")
need("GET profile: its text and where", code == 200 and body["text"] == TEXT and body["path"] == "~/deck.toml", body)
need("GET tunnel isn't the way", call("tunnel")[0] == 405)
need("POST tunnel: a watching login is refused", call("tunnel", {"host": "db-box", "on": True}, cookie="t=watch")[0] == 403)
need("POST tunnel: only from the face's page", call("tunnel", {"host": "db-box", "on": True}, face="tab")[0] == 403)
n = len(did)
code, body = call("tunnel", {"host": "db-box", "on": True})
need("POST tunnel: on", code == 200 and body["ok"] and did[-1] == ("on", "db-box") and len(did) == n + 1, (code, body))
code, body = call("clip", {"text": "to every screen"})
need("POST clip: to every linked screen", code == 200 and sent == ["to every screen"], (code, body))
websetup.plan = lambda text, run=None: PLAN
code, body = call("profile/check", {"text": NEW})
need("POST profile/check: the plan", code == 200 and body["ok"] and body["plan"]["reload"] == ["SHELL"], (code, body))
websetup_save = websetup.save
websetup.save = lambda text, base, run=None: websetup_save(text, base, run=fake_apply)
need("POST profile/save: a watching login writes nothing", call("profile/save", {"text": NEW, "base": TEXT}, cookie="t=watch")[0] == 403
     and open(PROF).read() == TEXT)
code, body = call("profile/save", {"text": NEW, "base": TEXT})
need("POST profile/save: saved and applied", code == 200 and body["saved"] and open(PROF).read() == NEW, (code, body))
code, body = call("profile/save", {"text": TEXT, "base": TEXT})
need("POST profile/save: from a text that isn't there any more, refused", code == 409 and "meanwhile" in body["error"], (code, body))
code, body = call("fix", {"fix": "phosphor apply"})
need("POST fix: in a console of its own", code == 200 and body["id"] == "abcd1234" and Runs.started[-1][1][-1] == "apply", (code, body))
need("POST fix: nothing else", call("fix", {"fix": "phosphor restart"})[0] == 400 and len(Runs.started) == 1)
code, body = call("drop", raw=b"a photo", ctype="application/octet-stream", extra={"X-File-Name": "shot.png"})
need("POST drop: into ~/received, its path onto the clipboard",
     code == 200 and body["path"] == "~/received/shot.png" and open(os.path.join(tmp, "received", "shot.png"), "rb").read() == b"a photo"
     and sent[-1] == os.path.join(tmp, "received", "shot.png"), (code, body))
code, body = call("drop", raw=b"again", ctype="application/octet-stream", extra={"X-File-Name": "shot.png"})
need("POST drop: never over one that's there", body["name"] == "shot-2.png", body)
need("POST drop: a watching login drops nothing", call("drop", raw=b"x", ctype="application/octet-stream", cookie="t=watch",
                                                      extra={"X-File-Name": "no.png"})[0] == 403
     and not os.path.exists(os.path.join(tmp, "received", "no.png")))
srv.shutdown()

js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page: SETUP has an address no tab can have, after the tabs", 'const SETUP = "~setup"' in js
     and js.index('a.href = "#" + SETUP') > js.index("state.tabs.forEach((t, i) =>"))
need("the page: four boxes", all('section("%s", "", "wbox")' % b in js for b in ("TUNNELS", "CLIPBOARD", "DOCTOR", "PROFILE")))
need("the page: SAVE & APPLY checks first and asks, showing what changes",
     "const m = await checked();" in js and 'planLines(m.plan).join(" · ")' in js)
need("the page: the editor only for a login that may type", "if (!canType) { ta.hidden = chk.hidden = sv.hidden = true;" in js)

print("\n%d failed" % len(fails) if fails else "\nall ok")
sys.exit(1 if fails else 0)
