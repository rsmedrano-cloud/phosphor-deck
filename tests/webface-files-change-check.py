#!/usr/bin/env python3
"""The web face's file browser changes files like yazi (#170): trash,
rename, move, edit a text.

    python3 tests/webface-files-change-check.py

No zellij, no real deck: a made-up folder in a temp dir, the face's handler
on a port of its own with its login stubbed (a full login, a read-only one).
- d: into the freedesktop trash (a temp XDG_DATA_HOME here), with a
  .trashinfo saying where it was; a second of the same name gets -2; a link
  out goes as the link, its target untouched; the tab's own folder and a
  disk's mount point never; a trash that can't be written deletes nothing.
- r: a new name in the same folder, never a taken one, never with a /.
- x/p: into another folder; a taken name gets -2; a folder never into
  itself; another disk refuses before anything moves.
- e: a text whole (UTF-8, up to EDIT_MAX), saved over it with its mode;
  refused when it changed since it was opened; Windows line ends kept.
- over HTTP: a full login, the face's header, an Origin that is this host,
  a root a tab shows; a read-only login reads the text but changes nothing.
- the page: the keys, the confirms, the header.
"""
import http.client, json, os, stat, sys, tempfile, threading, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_TABS_D"] = os.path.join(tmp, "tabs.d")
os.environ["XDG_DATA_HOME"] = os.path.join(tmp, "share")
os.makedirs(os.environ["PHOSPHOR_TABS_D"])
import tomllib
import fileview, webface, proc, hotswap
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

def refused(f, *a):
    try:
        f(*a)
    except fileview.Refused as e:
        return e.code
    return None

work, secret = os.path.join(tmp, "work"), os.path.join(tmp, "secret")
for d in (os.path.join(work, "a", "deep"), os.path.join(work, "b"), secret):
    os.makedirs(d, exist_ok=True)
def put(rel, text, mode=0o644):
    p = os.path.join(work, rel)
    with open(p, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())
    os.chmod(p, mode)
    return p
put("a/one.txt", "one\n")
put("b/one.txt", "already here\n")
open(os.path.join(secret, "key"), "w").write("nope")
os.symlink(secret, os.path.join(work, "a", "esc"))
R = work
PROF = tomllib.loads('''
[deck]
session = "nosuch"

[[tabs]]
name  = "WORK"
panes = [ { cmd = "yazi", cwd = "%s" } ]
''' % work)
TRASH = os.path.join(tmp, "share", "Trash")

# ── d: the trash ────────────────────────────────────────────────
put("a/gone.txt", "bye\n")
out = fileview.trash(R, "a/gone.txt", PROF, 0)
info = open(os.path.join(TRASH, "info", "gone.txt.trashinfo")).read()
need("d: into the home trash, a .trashinfo saying where it was",
     out["name"] == "gone.txt" and os.path.isfile(os.path.join(TRASH, "files", "gone.txt"))
     and not os.path.exists(os.path.join(work, "a", "gone.txt"))
     and info.startswith("[Trash Info]\nPath=" + urllib.parse.quote(os.path.join(os.path.realpath(work), "a", "gone.txt")) + "\nDeletionDate="), info)
need("...the trash is the owner's alone", stat.S_IMODE(os.stat(TRASH).st_mode) == 0o700)
put("a/gone.txt", "bye again\n")
fileview.trash(R, "a/gone.txt", PROF)
need("...the same name again: -2, the first kept", open(os.path.join(TRASH, "files", "gone-2.txt")).read() == "bye again\n"
     and os.path.isfile(os.path.join(TRASH, "info", "gone-2.txt.trashinfo"))
     and open(os.path.join(TRASH, "files", "gone.txt")).read() == "bye\n")
os.symlink(secret, os.path.join(work, "a", "esc2"))
fileview.trash(R, "a/esc2", PROF)
need("a link out goes as the link, where it points untouched",
     os.path.islink(os.path.join(TRASH, "files", "esc2")) and os.listdir(secret) == ["key"])
need("never the tab's own folder", refused(fileview.trash, R, "", PROF) == 403 and os.path.isdir(work))
need("never through a link out", refused(fileview.trash, R, "a/esc/key", PROF) == 403 and os.listdir(secret) == ["key"])
need("no way up", refused(fileview.trash, R, "a/../../secret", PROF) == 403)
need("not there: 404", refused(fileview.trash, R, "a/nope", PROF) == 404)
real_ismount = os.path.ismount
os.path.ismount = lambda p: p == os.path.join(os.path.realpath(work), "b")
need("a disk's mount point (a fleet host's top) never moves", refused(fileview.trash, R, "b", PROF) == 409 and os.path.isdir(os.path.join(work, "b")))
os.path.ismount = real_ismount
real_td = fileview.trash_dir
ro = os.path.join(tmp, "ro"); open(ro, "w").close()      # a file: no folder goes under it, root or not
fileview.trash_dir = lambda p: os.path.join(ro, ".Trash-1")
need("a trash it can't write: refused, nothing deleted",
     refused(fileview.trash, R, "a/one.txt", PROF) == 409 and os.path.isfile(os.path.join(work, "a", "one.txt")))
fileview.trash_dir = real_td

# ── r: a new name ───────────────────────────────────────────────
put("a/two.txt", "two\n")
need("r: a new name in its folder", fileview.rename(R, "a/two.txt", PROF, "deux.txt") == "deux.txt"
     and open(os.path.join(work, "a", "deux.txt")).read() == "two\n" and not os.path.exists(os.path.join(work, "a", "two.txt")))
need("...never a taken one", refused(fileview.rename, R, "a/deux.txt", PROF, "one.txt") == 409
     and open(os.path.join(work, "a", "one.txt")).read() == "one\n")
need("...never with a / or nothing but spaces", all(refused(fileview.rename, R, "a/deux.txt", PROF, n) == 400 for n in ("../x", "x/y", "  ", "..", "a\nb")))
need("...the same name: nothing to do", fileview.rename(R, "a/deux.txt", PROF, "deux.txt") == "deux.txt")

# ── x/p: move ───────────────────────────────────────────────────
mv = fileview.move(R, ["a/deux.txt", "a/one.txt"], PROF, "b")
need("x/p: into another folder; a taken name gets -2, the one there untouched",
     mv == [{"from": "a/deux.txt", "to": "deux.txt"}, {"from": "a/one.txt", "to": "one-2.txt"}]
     and open(os.path.join(work, "b", "one.txt")).read() == "already here\n"
     and open(os.path.join(work, "b", "one-2.txt")).read() == "one\n", mv)
need("a folder never into itself, nor below it", refused(fileview.move, R, ["a"], PROF, "a") == 409
     and refused(fileview.move, R, ["a"], PROF, "a/deep") == 409 and os.path.isdir(os.path.join(work, "a", "deep")))
need("never into a link out", refused(fileview.move, R, ["b/deux.txt"], PROF, "a/esc") == 403 and os.listdir(secret) == ["key"])
need("nothing to move: 400", refused(fileview.move, R, [], PROF, "b") == 400 and refused(fileview.move, R, "b/deux.txt", PROF, "a") == 400)
real_lstat = os.lstat
class Far:
    def __init__(self, st): self.st = st
    def __getattr__(self, k): return 1 if k == "st_dev" else getattr(self.st, k)
os.lstat = lambda p, *a, **kw: Far(real_lstat(p)) if p.endswith("one-2.txt") else real_lstat(p, *a, **kw)
need("another disk: refused before anything moves",
     refused(fileview.move, R, ["b/deux.txt", "b/one-2.txt"], PROF, "a") == 409
     and os.path.isfile(os.path.join(work, "b", "deux.txt")))
os.lstat = real_lstat

# ── e: edit a text ──────────────────────────────────────────────
p = put("a/conf.ini", "x = 1\n", 0o640)
t = fileview.text_of(R, "a/conf.ini", PROF)
need("e: a text whole, and what it was", t["text"] == "x = 1\n" and len(t["was"]) == 64, t)
s = fileview.save_text(R, "a/conf.ini", PROF, "x = 2\n", t["was"])
need("...saved over it, its mode kept", open(p).read() == "x = 2\n" and stat.S_IMODE(os.stat(p).st_mode) == 0o640
     and not [n for n in os.listdir(os.path.join(work, "a")) if n.endswith(".phosphor")])
need("...refused when it changed since it was opened", refused(fileview.save_text, R, "a/conf.ini", PROF, "x = 3\n", t["was"]) == 409
     and open(p).read() == "x = 2\n")
need("...the new hash saves again", fileview.save_text(R, "a/conf.ini", PROF, "x = 3\n", s["was"]) and open(p).read() == "x = 3\n")
w = put("a/win.txt", b"a\r\nb\r\n")
fileview.save_text(R, "a/win.txt", PROF, "a\nb\nc\n", fileview.text_of(R, "a/win.txt", PROF)["was"])
need("Windows line ends kept", open(w, "rb").read() == b"a\r\nb\r\nc\r\n", open(w, "rb").read())
put("a/bin", b"ab\0cd"); put("a/latin", b"caf\xe9\n"); put("a/big", b"x" * (fileview.EDIT_MAX + 1))
need("not text, not UTF-8, too big: refused", (refused(fileview.text_of, R, "a/bin", PROF), refused(fileview.text_of, R, "a/latin", PROF),
     refused(fileview.text_of, R, "a/big", PROF)) == (415, 415, 413))
need("a folder isn't a text", refused(fileview.text_of, R, "a", PROF) == 400)
need("not through a link out", refused(fileview.text_of, R, "a/esc/key", PROF) == 403
     and refused(fileview.save_text, R, "a/esc/key", PROF, "x", "0" * 64) == 403 and open(os.path.join(secret, "key")).read() == "nope")

# ── over HTTP ───────────────────────────────────────────────────
proc.listing = lambda sess, *a, **kw: []
hotswap.argv_of = lambda sess, pid: None
d = webface.Deck("nosuch", PROF)
d.cards = lambda *a: {}
d.refresh()

class Gate:
    def ok(self, c): return "session_token=" in (c or "")
    def types(self, c): return "session_token=full" in (c or "")
    def revoked(self, c): return not self.ok(c)

srv = webface.Server(("127.0.0.1", 0), webface.handler_for(d, Gate(), 1, "nosuch"))
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

def req(method, path, body=None, who="full", **hd):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = {"Cookie": "session_token=" + who} if who else {}
    h.update({k.replace("_", "-"): v for k, v in hd.items()})
    c.request(method, path, body=body, headers=h)
    r = c.getresponse()
    out = (r.status, r.read())
    c.close()
    return out

def ch(body, who="full", **hd):
    base = {"Content_Type": "application/json", "X_Phosphor_Face": "files"}
    base.update(hd)
    s, b = req("POST", "/face/api/files/change", json.dumps(dict({"root": R}, **body)).encode(), who=who, **base)
    return s, json.loads(b or b"{}")

put("a/web.txt", "web\n")
s, b = req("GET", "/face/api/text?root=%s&path=a/web.txt" % urllib.parse.quote(R), who="ro")
need("a read-only login reads a text whole", s == 200 and json.loads(b)["text"] == "web\n", (s, b))
was = json.loads(b)["was"]
need("a change with a read-only login: 403", ch({"op": "rename", "path": "a/web.txt", "name": "x"}, who="ro")[0] == 403)
need("...without the face's header: 403", ch({"op": "rename", "path": "a/web.txt", "name": "x"}, X_Phosphor_Face="type")[0] == 403)
need("...from another site's page: 403", ch({"op": "rename", "path": "a/web.txt", "name": "x"}, Origin="http://evil.example")[0] == 403)
need("...as a form: 403", ch({"op": "rename", "path": "a/web.txt", "name": "x"}, Content_Type="application/x-www-form-urlencoded")[0] == 403)
need("...no login: 401", ch({"op": "rename", "path": "a/web.txt", "name": "x"}, who=None)[0] == 401)
need("...GET: 405", req("GET", "/face/api/files/change")[0] == 405)
need("...a root no tab shows: 404", ch({"op": "trash", "path": "key", "root": secret})[0] == 404 and os.listdir(secret) == ["key"])
need("nothing changed from those", os.path.isfile(os.path.join(work, "a", "web.txt")))
s, b = ch({"op": "save", "path": "a/web.txt", "text": "webbed\n", "was": was}, Origin="http://127.0.0.1:%d" % port)
need("save from the face", s == 200 and open(os.path.join(work, "a", "web.txt")).read() == "webbed\n", (s, b))
need("...again with the old hash: 409", ch({"op": "save", "path": "a/web.txt", "text": "no\n", "was": was})[0] == 409)
s, b = ch({"op": "rename", "path": "a/web.txt", "name": "net.txt"})
need("rename from the face", s == 200 and b["name"] == "net.txt", b)
s, b = ch({"op": "move", "paths": ["a/net.txt"], "dest": "b"})
need("move from the face", s == 200 and b["moved"] == [{"from": "a/net.txt", "to": "net.txt"}], b)
s, b = ch({"op": "trash", "path": "b/net.txt"})
need("trash from the face", s == 200 and os.path.isfile(os.path.join(TRASH, "files", "net.txt")), b)
need("no such change: 400", ch({"op": "chmod", "path": "b/deux.txt"})[0] == 400)
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page: yazi's keys space d r x p e, Esc and X let go", all('k === "%s"' % k in js for k in (" ", "d", "r", "x", "p", "e", "X", "Escape")))
need("...a trash and a move ask first, naming it", 'confirm("Move " + named(es) + " from "' in js and "nothing is overwritten" in js
     and "brings it back" in js)
need("...with the face's header", 'post("/face/api/files/change", "files"' in js)
need("...only with a login that may type", "b.disabled = !canType" in js and "ed.disabled = !canType" in js)
need("...the editor saves with Ctrl+S and keeps a draft", 'ev.key === "s"' in js and "m.draft = dr" in js)

if fails:
    print("webface-files-change-check: %d FAILED" % len(fails))
    sys.exit(1)
print("webface-files-change-check: all good")
