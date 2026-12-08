#!/usr/bin/env python3
"""tunnels: `tunnel off HOST` takes its [[tunnels]] block out of the profile
wherever host = sits in it, and a config path with a space still makes one
ExecStart word. Pure: a temp profile, no systemd, no ssh."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import tunnels

fails = []
def need(what, ok):
    if not ok: fails.append(what)

try:
    import tomllib
except ImportError:
    tomllib = None

def removed(text, host):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "deck.toml")
        open(p, "w").write(text)
        os.environ["PHOSPHOR_PROFILE"] = p
        try:
            ok = tunnels.remove_block(host)
        finally:
            del os.environ["PHOSPHOR_PROFILE"]
        return ok, open(p).read()

BASE = '[deck]\nsession = "deck"\n'
ok, out = removed(BASE + '\n[[tunnels]]\nhost = "db-box"\n', "db-box")
need("host first: removed", ok and "[[tunnels]]" not in out and out.startswith(BASE))

ok, out = removed(BASE + '\n[[tunnels]]\nconfig = "~/.ssh/extra"\nhost = "db-box"\n', "db-box")
need("host after config: removed (was left in place)", ok and "[[tunnels]]" not in out and "extra" not in out)

two = (BASE + '\n[[tunnels]]\nhost = "nimbus"\n\n[[tunnels]]\nconfig = "~/.ssh/x"\nhost = "db-box"\n'
       '\n# the work tab\n[[tabs]]\nname = "WORK"\n')
ok, out = removed(two, "db-box")
need("only that host's block goes", ok and 'host = "nimbus"' in out and "db-box" not in out)
need("the next block keeps its comment", "# the work tab\n[[tabs]]" in out)
if tomllib:
    try:
        t = tomllib.loads(out)
        need("the profile still parses", [x["host"] for x in t["tunnels"]] == ["nimbus"] and t["tabs"][0]["name"] == "WORK")
    except Exception as e:
        need("the profile still parses: %s" % e, False)

ok, out = removed(two, "relay")
need("a host with no block: nothing changes", not ok and out == two)

u = tunnels.unit({"host": "db-box", "config": "/home/x/my keys/100%.conf"})
need("-F with a space and a % is one quoted word",
     ' -F "/home/x/my keys/100%%.conf" db-box' in u)
need("no -F without a config", " -F " not in tunnels.unit({"host": "db-box"}))

if fails:
    print("tunnels-check FAILED:\n  " + "\n  ".join(fails)); sys.exit(1)
print("tunnels-check ok")
