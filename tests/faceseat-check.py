#!/usr/bin/env python3
"""The web face's seat lays a pane out at the browser's size, and moves no
other screen (#155).

    python3 tests/faceseat-check.py

Needs zellij (without it, only the parsing part runs). Against a throwaway deck (tests/zjprobe.py: its own HOME and socket dir),
its one client (the probe's, 140x40) on the first tab:
- the tab keys come from the config's locked-mode GoToTab binds, Alt only.
- a seat on a tab no screen is on makes the pane it was asked for that
  size, a pane that shares its tab too; the probe's client stays where it
  was, its tab at its size.
- it doesn't sit on a tab another screen is on, nor on one no key reaches,
  and leaves nothing attached then.
- when a screen comes to its tab, check() says get up; close() detaches
  only its own client, and the tab is the screen's size again.
"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "lib"))
from zjprobe import Probe, zellij

FAIL = []
def need(what, ok, got=None):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or got is None else ": %r" % (got,)))
    if not ok:
        FAIL.append(what)

import faceseat
keys = faceseat.tab_keys('''
keybinds {
    locked {
        bind "Alt 1" { GoToTab 1; }
        // bind "Alt 2" { GoToTab 2; }
        bind "Ctrl 3" { GoToTab 3; }
    }
    shared_except "locked" {
        bind "Alt 4" { GoToTab 4; }
    }
}''')
need("tab keys: locked-mode Alt binds only, comments aside", keys == {1: b"\x1b1"}, keys)

if not zellij():
    print("faceseat-check: no zellij here, the probe part skipped")
    sys.exit(1 if FAIL else 0)

SESS = "seatcheck"
PROFILE = '''
[deck]
session = "%s"

[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name = "ONE"
panes = [ { cmd = "" } ]

[[tabs]]
name = "TWO"
panes = [ { cmd = "" } ]

[[tabs]]
name = "THREE"
split = "cols"
panes = [ { cmd = "" }, { cmd = "" } ]
''' % SESS

def panes(z):
    return {p["id"]: p for p in json.loads(z.action("list-panes", "-a", "-j")) if not p["is_plugin"]}

def by_tab(z, name):
    return sorted(i for i, p in panes(z).items() if p.get("tab_name") == name)

def size(z, pid):
    p = panes(z)[pid]
    return (p["pane_content_columns"], p["pane_content_rows"])

def near(got, want):
    return abs(got[0] - want[0]) <= 1 and abs(got[1] - want[1]) <= 1

def until(cond, secs=6):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.3)
    return False

try:
    with Probe(PROFILE, session=SESS, cols=140, rows=40) as z:
        os.environ.clear(); os.environ.update(z.env)      # lib's zellij calls reach the probe, never the deck
        one, two, three = by_tab(z, "ONE")[0], by_tab(z, "TWO")[0], by_tab(z, "THREE")
        mine = z.clients()
        big = size(z, one)

        seat = faceseat.Seat(SESS, config=z.config)
        why = seat.open(two, 100, 30)
        need("a seat sits on a tab no screen is on", why is None and seat.cid, why)
        need("the pane is the size it asked for", until(lambda: near(size(z, two), (100, 30))), size(z, two))
        need("the probe's client didn't move", mine[0] in z.clients(), (mine, z.clients()))
        need("its tab kept the screen's size", size(z, one) == big, (big, size(z, one)))
        need("check: still seated, alone", seat.check())
        seat.close()
        need("close detaches only its own client", until(lambda: len(z.clients()) == len(mine)), z.clients())

        seat = faceseat.Seat(SESS, config=z.config)
        why = seat.open(three[0], 60, 20)
        need("a pane sharing its tab is the size asked for too",
             why is None and until(lambda: near(size(z, three[0]), (60, 20))), (why, size(z, three[0])))
        seat.close()

        why = faceseat.Seat(SESS, config=z.config).open(one, 80, 20)
        need("no seat on a tab another screen is on", why == "another screen is on that tab", why)
        cut = os.path.join(z.home, "nokeys.kdl")
        open(cut, "w").write(open(z.config).read().replace('bind "Alt 2" { GoToTab 2; }', ""))
        why = faceseat.Seat(SESS, config=cut).open(two, 80, 20)
        need("no seat on a tab no key reaches", why == "no key goes to that tab", why)
        need("...and nothing left attached", len(z.clients()) == len(mine), z.clients())

        # a screen comes to the seat's tab: get up, and the tab is the screen's again
        seat = faceseat.Seat(SESS, config=z.config)
        need("seated again", seat.open(two, 90, 25) is None and until(lambda: near(size(z, two), (90, 25))),
             size(z, two))
        z.keys(b"\x1b2", 1.0)
        need("a screen on its tab: check says get up", until(lambda: not seat.check()))
        pid = seat.p.pid
        seat.close()
        need("its client is gone", not os.path.exists("/proc/%d" % pid) or
             open("/proc/%d/stat" % pid).read().split()[2] == "Z")
        need("the tab is the screen's size again", until(lambda: size(z, two) == big), (big, size(z, two)))
except RuntimeError as e:
    need("the probe deck starts", False, str(e).splitlines()[0])

print("\n%d failed" % len(FAIL) if FAIL else "\nall ok")
sys.exit(1 if FAIL else 0)
