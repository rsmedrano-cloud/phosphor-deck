#!/usr/bin/env python3
"""The deck's start points the browser address at the face (#150).

    python3 tests/web-repoint-check.py

A deck that turned web on before the face had `tailscale serve` on
zellij's client; `phosphor update` restarted it with the face running but
the address unchanged. web.repoint() is what the deck's start calls: it
moves an address that isn't on the face, once the face answers, and
leaves alone one that already is, one that isn't published, a deck with
web = false, and a face that never comes up. tailscale is faked: nothing
here touches a real tailnet.
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import web
fails = []

def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

calls = []
class R:
    returncode = 0
web.ts = lambda *a: calls.append(a) or R()
import dlog
dlog.LOG = os.devnull                     # never a line in the deck's own log

def case(flag, published, face_published, face=True):
    calls.clear()
    web.live = lambda prof: {"flag": flag, "published": published, "face_published": face_published,
                             "server": True, "face": face}
    web.face_up = lambda: face
    moved = web.repoint({"deck": {"web": flag, "web_port": 8443}}, wait=0.2)
    return moved, calls[:]

moved, c = case(True, True, False)
need("an address still on zellij's client moves to the face",
     moved and c == [("serve", "--bg", "--https=8443", web.FACE)], c)
moved, c = case(True, True, True)
need("one already on the face is left alone", not moved and not c, c)
moved, c = case(True, False, False)
need("an unpublished one stays unpublished (this machine only)", not moved and not c, c)
moved, c = case(False, True, False)
need("web = false: nothing moves", not moved and not c, c)
moved, c = case(True, True, False, face=False)
need("no face answering: zellij's client stays reachable", not moved and not c, c)

print("web-repoint-check: " + ("ok" if not fails else "%d FAILED" % len(fails)))
sys.exit(1 if fails else 0)
