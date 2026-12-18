#!/usr/bin/env python3
"""lib/hotswap.py's judgement call (#192): which panes and units still run an
old copy of a changed file, and get a fresh process instead of a restart. No zellij here
(see tests/hotswap-live-check.py for the real-session, real-pane version,
in the "zellij" CI job) -- just the classification, against the real
lib/ directory so "is fleet.py a leaf?" is answered by the actual codebase,
not a fixture that could drift from it.

    python3 tests/hotswap-check.py
"""
import json, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import hotswap, loaded

fails = []
def check(what, ok):
    if not ok:
        fails.append(what)


# 1. snapshot()/changed(): a real temp tree, not the repo's own lib/.
with tempfile.TemporaryDirectory() as td:
    lib = os.path.join(td, "lib")
    os.makedirs(lib)
    open(os.path.join(lib, "fleet.py"), "w").write("x = 1\n")
    open(os.path.join(lib, "usage.py"), "w").write("y = 2\n")
    real_repo, real_lib = hotswap.REPO, hotswap.LIB
    hotswap.REPO, hotswap.LIB = td, lib
    try:
        before = hotswap.snapshot()
        check("snapshot sees both files", set(before) == {"lib/fleet.py", "lib/usage.py"})
        open(os.path.join(lib, "fleet.py"), "w").write("x = 2\n")  # content changes
        after = hotswap.snapshot()
        check("changed() finds exactly the edited file", hotswap.changed(before, after) == ["lib/fleet.py"])
        check("an untouched tree changes nothing", hotswap.changed(before, before) == [])
    finally:
        hotswap.REPO, hotswap.LIB = real_repo, real_lib

# 1b. the baseline is the code the session started with, not the disk at
# update time: on a dev clone the deck runs from, a commit is on disk before
# `phosphor update` runs and the pull brings nothing -- the change must
# still show up (it used to read "nothing to refresh, no restart needed").
with tempfile.TemporaryDirectory() as td:
    lib = os.path.join(td, "lib")
    os.makedirs(lib)
    open(os.path.join(lib, "fleet.py"), "w").write("x = 1\n")
    real = hotswap.REPO, hotswap.LIB, hotswap.STATE
    hotswap.REPO, hotswap.LIB, hotswap.STATE = td, lib, os.path.join(td, "state")
    try:
        check("no record yet: baseline() says so", hotswap.baseline("deck") is None)
        hotswap.record("deck")                                      # the session is made
        open(os.path.join(lib, "fleet.py"), "w").write("x = 2\n")  # a commit, on disk
        at_update = hotswap.snapshot()                              # the pull brings nothing
        check("a change committed before the update is still seen",
              hotswap.changed(hotswap.baseline("deck"), at_update) == ["lib/fleet.py"])
        hotswap.record("deck", at_update)                           # swapped: panes run it now
        check("once refreshed, nothing is left to do",
              hotswap.changed(hotswap.baseline("deck"), hotswap.snapshot()) == [])
        check("each session has its own record", hotswap.baseline("deck-phone") is None)
    finally:
        hotswap.REPO, hotswap.LIB, hotswap.STATE = real

# 2. module_of(): only a bare lib/*.py counts as a module.
check("a lib/ module", hotswap.module_of("lib/fleet.py") == "fleet")
check("share/ is never a module", hotswap.module_of("share/collect.sh") is None)
check("phosphor itself is never a module", hotswap.module_of("phosphor") is None)
check("a nested lib/ file isn't either", hotswap.module_of("lib/sub/x.py") is None)

# 2b. the snapshot leaves __pycache__ out: a .pyc Python rewrote is no change of code
# (it counted as a file that isn't a module, and every update restarted).
check("no .pyc in the snapshot", not any("__pycache__" in k for k in hotswap.snapshot()))

# 3. who reads a changed file: lib/X.py is X; a share/ file, the modules naming it.
check("a module is its own reader", hotswap.users("lib/checks.py") == {"checks"})
check("share/collect.sh: fleet reads it", "fleet" in hotswap.users("share/collect.sh"))
check("share/web/face.js: the web face serves it", "webface" in hotswap.users("share/web/face.js"))
check("share/web/face.js: the fleet doesn't", "fleet" not in hotswap.users("share/web/face.js"))
check("a name inside another isn't it (adjutant-face.json isn't face.js)",
      "adjutant" not in hotswap.users("share/web/face.js"))
check("phosphor and install.sh: nobody keeps them running",
      hotswap.users("phosphor") == set() and hotswap.users("install.sh") == set())

# 4. which command line runs phosphor, and as what.
phosphor_run = ["/usr/bin/python3", "/x/phosphor", "run", "--name", "FLEET", "--",
                "/usr/bin/python3", "/x/phosphor", "fleet"]
check("run + the wrapped tool", hotswap.phosphor_cmds(phosphor_run) == ["run", "fleet"])
check("the tool a pane shows", hotswap.tool_of(phosphor_run) == "fleet")
check("the key bar, not wrapped", hotswap.tool_of(["/usr/bin/python3", "/x/phosphor", "bar"]) == "bar")
check("a shell isn't phosphor", hotswap.phosphor_cmds(["/bin/bash", "-l"]) == [])
check("no record: the entry's imports stand in", {"run", "fleet", "checks"} <= hotswap.code_of(phosphor_run))
check("tool_of_argv (edit, the live check) still finds the wrapped tool",
      hotswap.tool_of_argv(phosphor_run) == "fleet")

# 5. plan() (#192): a fake before/after. Each process carries lib/loaded.py's
# record: the signature of each module as it loaded it. OLD is a file
# that isn't on disk any more: the process runs the old copy.
OLD = (0, 0, 0)
def rec(*mods, old=()):
    return dict({m: loaded.sig(m) for m in mods}, **{m: OLD for m in old})
fleet = ["/usr/bin/python3", "/x/phosphor", "run", "--", "/usr/bin/python3", "/x/phosphor", "fleet"]
glance = ["/usr/bin/python3", "/x/phosphor", "run", "--", "/usr/bin/python3", "/x/phosphor", "glance"]
home = ["/usr/bin/python3", "/x/phosphor", "run", "--", "/usr/bin/python3", "/x/phosphor", "home"]
ask = ["/usr/bin/python3", "/x/phosphor", "run", "--", "/usr/bin/python3", "/x/phosphor", "ask"]
web = ["/usr/bin/python3", "/x/phosphor", "web", "serve", "--port", "7681"]
T = 1000.0
panes = [
    (1, fleet, [(fleet[:3], T, rec("run", "ui")), (fleet[4:], T, rec("fleet", "ui", old=["checks"]))]),
    (2, glance, [(glance[:3], T, rec("run")), (glance[4:], T, rec("glance", old=["checks"]))]),
    (3, home, [(home[:3], T, rec("run")), (home[4:], T, rec("home", "ui"))]),
    (4, ["btop"], []),                                                # not phosphor: nothing to say
    (5, ask, [(ask[:3], T, rec("run")), (ask[4:], T, rec("ask", old=["checks"]))]),
]
units = [("phosphor-web.service", [(web, T, rec("webface", "web"))])]

p = hotswap.plan(["lib/checks.py"], panes, units)
check("checks.py: the fleet and glance panes, nothing else",
      sorted(x[0] for x in p["swap"]) == [1, 2] and p["units"] == [])
check("checks.py: what it says changed", p["swap"][0][2] == ["lib/checks.py"])
check("a tool that holds something (ask) is named, not swapped", [x[0] for x in p["keep"]] == [5])

web_old = [("phosphor-web.service", [(web, T, rec("web", old=["webface"]))])]
fresh = [(1, fleet, [(fleet[4:], T, rec("fleet", "checks", "ui"))]), (3, home, [(home[4:], T, rec("home", "ui"))])]
p = hotswap.plan(["share/web/face.js"], fresh, units)
check("share/web/face.js: the web unit only", p["units"] == [("phosphor-web.service", ["share/web/face.js"])]
      and p["swap"] == [] and p["keep"] == [])
p = hotswap.plan(["lib/webface.py"], [], web_old)
check("webface.py: the web unit only", [u for u, _ in p["units"]] == ["phosphor-web.service"])

p = hotswap.plan(["lib/gen.py"], [(9, home, [(home[4:], T, rec("home", "gen"))])])
check("gen.py on disk, a process that loaded the same gen.py: nothing", p["swap"] == [])

p = hotswap.plan(["lib/checks.py"], panes, units, since=T - 1)
check("started after the update began (apply reloaded it): left alone", p["swap"] == [] and p["keep"] == [])

p = hotswap.plan(["lib/checks.py"], [(7, fleet, [(fleet[4:], None, None)])])
check("no record (a process from before records): its entry's imports decide", [x[0] for x in p["swap"]] == [7])
p = hotswap.plan([], [(7, fleet, [(fleet[4:], None, None)])])
check("no record and nothing changed: nothing", p["swap"] == [])

# 5b. a pane hidden behind another one's zoom is left alone (#199): zellij
# 0.45 panics replacing it in place
ls = [{"id": 1, "tab_id": 0, "is_fullscreen": True}, {"id": 2, "tab_id": 0},
      {"id": 3, "tab_id": 0, "is_floating": True}, {"id": 0, "tab_id": 0, "is_plugin": True},
      {"id": 5, "tab_id": 1}, {"id": 6, "tab_id": 1}]
check("behind_zoom: the zoomed tab's other tiled panes, not the zoomed one, a floating one, a plugin or another tab",
      hotswap.behind_zoom(ls) == {2})
check("behind_zoom: nothing zoomed, nothing behind", hotswap.behind_zoom([dict(x, is_fullscreen=False) for x in ls]) == set())
check("behind_zoom: a zoomed plugin hides nothing", hotswap.behind_zoom([{"id": 1, "tab_id": 0, "is_plugin": True,
      "is_fullscreen": True}, {"id": 2, "tab_id": 0}]) == set())
p = hotswap.plan(["lib/checks.py"], panes, units, behind={2})
check("behind a zoom: named apart, not swapped; the zoomed tab's others still swap",
      [x[0] for x in p["swap"]] == [1] and [x[0] for x in p["behind"]] == [2] and [x[0] for x in p["keep"]] == [5])

# 6. gen.py writing a different config.kdl still restarts: apply's plan, not hotswap's.
import apply, gen
prof = {"deck": {"session": "deck"}, "tabs": [{"name": "A"}]}
lay = '    tab name="A" {\n    }\n'
pl = apply.plan(lay, lay, [gen.ZCONF], prof, {}, ("options {}\n", "options { x }\n"))
check("a config.kdl gen writes differently: a restart", any("config.kdl" in r for r in pl["restart"]))
pl = apply.plan(lay, lay, [], prof, {}, None)
check("nothing gen writes differently: no restart", pl["restart"] == [])

# 7. lib/loaded.py in a real process: the record, a file replaced under it, gone at exit.
with tempfile.TemporaryDirectory() as td:
    lib = os.path.join(td, "lib")
    os.makedirs(lib)
    shutil.copy(os.path.join(ROOT, "lib", "loaded.py"), lib)
    open(os.path.join(lib, "mod.py"), "w").write("X = 1\n")
    prog = r"""
import os, sys, json
sys.path.insert(0, %r)
import loaded
loaded.start()
import mod, json as j2
rec = loaded.read(os.getpid())
print(json.dumps(sorted(rec)))
open(%r + ".new", "w").write("X = 2\n")
os.replace(%r + ".new", %r)          # how git, rsync and gen write a file
print(json.dumps(loaded.stale(rec)))
""" % (lib, os.path.join(lib, "mod.py"), os.path.join(lib, "mod.py"), os.path.join(lib, "mod.py"))
    r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True,
                       env=dict(os.environ, PHOSPHOR_CACHE=os.path.join(td, "cache")))
    out = r.stdout.splitlines()
    check("the record holds what it loaded, not the stdlib: %r" % r.stderr[-200:],
          len(out) == 2 and json.loads(out[0]) == ["loaded", "mod"])
    check("a file replaced under it is stale", len(out) == 2 and json.loads(out[1]) == ["mod"])
    check("a process that ended took its record with it",
          os.listdir(os.path.join(td, "cache", "loaded")) == [])
check("the dispatcher starts the record before anything of the deck's",
      open(os.path.join(ROOT, "phosphor")).read().index("loaded.start()")
      < open(os.path.join(ROOT, "phosphor")).read().index("import deckconf"))

if fails:
    print("FAILED:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok")
