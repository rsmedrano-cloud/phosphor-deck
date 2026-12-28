#!/usr/bin/env python3
"""What the outside audit of 2.9.43 found and held (#203), each pinned so it
can't come back. No zellij, no network beyond a loopback port of its own,
no real profile: a throwaway folder for everything.

    python3 tests/hardening-check.py

- fileview.preview: a FIFO is described, never opened (open() waits for a
  writer forever, a thread of the face's with it).
- webtabs.free_name: a long name that collides gets a number that fits in
  the slug's 24, so the search ends.
- receive.unique_name: a dangling link counts as taken (open("wb") would
  follow it out of the inbox).
- web.set_flag: `web = true  # a comment` is replaced, not doubled.
- webface.Gate.revoked: true once zellij says no, false while it can't
  answer (an open stream ends on a revoke, not on a busy zellij).
- clipsync.Hub.drop: a status ask doesn't restart the idle clock.
- face.js: out() stops every viewer's timer; wanted() survives a bad hash.
"""
import http.server, os, socket, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp(prefix="hardening-")
os.environ["PHOSPHOR_PROFILE"] = os.path.join(tmp, "deck.toml")
os.environ.setdefault("PHOSPHOR_CACHE", os.path.join(tmp, "cache"))
os.environ.setdefault("PHOSPHOR_DATA", os.path.join(tmp, "data"))

fails = []
def need(what, ok, got=None):
    if not ok:
        fails.append(what + ("   got: %r" % (got,) if got is not None else ""))

# fileview.preview on a FIFO
import fileview
os.mkfifo(os.path.join(tmp, "pipe"))
res = {}
t = threading.Thread(target=lambda: res.update(r=fileview.preview(tmp, "pipe", {})), daemon=True)
t.start(); t.join(2)
need("preview: a FIFO answers at once", not t.is_alive())
need("preview: a FIFO is shown as what it is, not read", (res.get("r") or {}).get("kind") == "binary", res.get("r"))

# webtabs.free_name
import webtabs
long_ = "a" * 30
n = webtabs.free_name(long_, {long_})
need("free_name: a long collision ends, numbered inside the slug", webtabs.slug(n) != webtabs.slug(long_) and n.endswith("2"), n)
need("free_name: a short one keeps its name", webtabs.free_name("HTOP", {"HTOP"}) == "HTOP2")
need("free_name: a slug taken under another spelling moves on", webtabs.free_name("HTOP", {"HTOP", "htop2"}) == "HTOP3")

# receive.unique_name
import receive
inbox = os.path.join(tmp, "inbox"); os.makedirs(inbox)
os.symlink(os.path.join(tmp, "outside.txt"), os.path.join(inbox, "x.txt"))
need("receive: a dangling link is a taken name", receive.unique_name(inbox, "x.txt") == "x-2.txt",
     receive.unique_name(inbox, "x.txt"))

# web.set_flag with a comment on the line
import web, deckconf
open(os.environ["PHOSPHOR_PROFILE"], "w").write('[deck]\nsession = "nimbus"\nweb = true  # browser access\n')
try:
    web.set_flag(False)
    got = deckconf.tomllib.loads(open(os.environ["PHOSPHOR_PROFILE"]).read())
    need("web off: the commented line is the one changed", got["deck"]["web"] is False, got)
except Exception as e:
    need("web off with a comment on the line", False, e)

# webface.Gate.revoked against a fake zellij
import webface
answer = {"code": 200}
class Fake(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(answer["code"]); self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
gate = webface.Gate(srv.server_address[1], ttl=0)
C = "session_token=abc"
need("gate: a good login isn't revoked", gate.ok(C) and not gate.revoked(C))
answer["code"] = 401
need("gate: once zellij says no, it's revoked", gate.revoked(C) and not gate.ok(C))
srv.shutdown(); srv.server_close()
s = socket.socket(); s.bind(("127.0.0.1", 0)); dead = s.getsockname()[1]; s.close()
quiet = webface.Gate(dead, ttl=0)
need("gate: zellij not answering is no login, but no revoke either", not quiet.ok(C) and not quiet.revoked(C))

# clipsync.Hub.drop: a status ask leaves the idle clock alone
import clipsync
hub = clipsync.Hub(1024)
a, b = socket.socketpair()
import selectors                # what Hub.accept does, by hand
a.setblocking(False)
hub.peers[a] = {"buf": b"", "skip": False, "name": "", "from": "", "since": int(time.time())}
hub.sel.register(a, selectors.EVENT_READ)
hub.peers[a]["status"] = True
hub.empty = 1.0
hub.drop(a); b.close()
need("clipsync: a status ask leaving doesn't restart the idle clock", hub.empty == 1.0, hub.empty)

# face.js
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
out_ = js[js.index("function out(why)"):]
out_ = out_[:out_.index("\n  }\n")]
for stop in ("stopPane", "stopSetup", "stopSys", "stopFiles", "stopWs", "stopDisc"):
    need("face.js: out() calls %s()" % stop, stop + "()" in out_)
w = js[js.index("function wanted()"):]
need("face.js: wanted() catches a bad %-escape", "try" in w[:w.index("\n  }\n")])

import shutil
shutil.rmtree(tmp, ignore_errors=True)
print("hardening-check: " + ("ok" if not fails else "FAILED\n  " + "\n  ".join(fails)))
sys.exit(1 if fails else 0)
