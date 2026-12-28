#!/usr/bin/env python3
"""The web face's file browser (yazi's place, #162): a folder, a preview, a
file out, a file in, and nothing outside the folder a tab shows.

    python3 tests/webface-files-check.py

No zellij, no real deck: a made-up fleet in a temp dir, the face's handler
on a port of its own with its login stubbed (a full login, a read-only one).
- yazi (and its kin) carry draws = "files", on the folder the profile
  starts it in: @mount_root is the profile's, else its cwd.
- a folder lists dirs first; a link the profile made (the brain's own disk
  under mount_root/<brain>/) is followed; one out of the root is listed,
  marked and refused; `..` and a way up through a link are refused.
- a preview is a folder's listing, a text's first bytes (a glyph cut at the
  edge left out), an image, or "binary".
- a file goes out as an attachment; inline only for an image, sandboxed.
- an upload takes a full login, the face's header, an Origin that is this
  host; it never overwrites (name-2), a short body leaves nothing, and a
  name can't climb out of the folder.
- a root no tab shows is refused; the page draws the view and its keys.
"""
import http.client, json, os, socket, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_TABS_D"] = os.path.join(tmp, "tabs.d")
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

# ── a made-up fleet: mount_root with the brain's disk linked in, a secret beside it
fleet, disk, secret = (os.path.join(tmp, n) for n in ("fleet", "disk", "secret"))
for d in (fleet, disk, secret, os.path.join(fleet, "nimbus", "logs"), os.path.join(fleet, "relay")):
    os.makedirs(d, exist_ok=True)
os.makedirs(os.path.join(fleet, "relay-box"))
open(os.path.join(secret, "key"), "w").write("nope")
open(os.path.join(disk, "notes.md"), "w").write("# on the brain's disk\n")
open(os.path.join(fleet, "nimbus", "logs", "a.log"), "w").write("line\n")
open(os.path.join(fleet, "nimbus", ".hidden"), "w").write("h")
os.symlink(disk, os.path.join(fleet, "relay-box", "data"))        # what gen links for a local mount
os.symlink(secret, os.path.join(fleet, "nimbus", "esc"))          # a link out
os.symlink(os.path.join(secret, "key"), os.path.join(fleet, "nimbus", "key"))
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
open(os.path.join(fleet, "nimbus", "pic.png"), "wb").write(PNG)
open(os.path.join(fleet, "nimbus", "blob.bin"), "wb").write(b"ab\0cd")
open(os.path.join(fleet, "nimbus", "long.txt"), "wb").write(b"x" * (fileview.TEXT_MAX - 1) + "é".encode() + b"tail")

PROF = tomllib.loads('''
[deck]
session = "nosuch"
mount_root = "%s"

[[hosts]]
name  = "relay-box"
role  = "brain"
local = true
mounts = ["%s"]

[[tabs]]
name  = "FILES"
panes = [ { cmd = "yazi", args = ["@mount_root"] }, { cmd = "btop" } ]

[[tabs]]
name  = "WORK"
panes = [ { cmd = "lf", cwd = "%s" } ]
''' % (fleet, disk, disk))
R = fleet

# ── where it starts ─────────────────────────────────────────────
need("yazi @mount_root starts at the profile's mount_root", fileview.root_of({"cmd": "yazi", "args": ["@mount_root"]}, PROF) == fleet)
need("no argument: its cwd", fileview.root_of({"cmd": "lf", "cwd": disk}, PROF) == disk)
need("a relative argument is under its cwd", fileview.root_of({"cmd": "yazi sub", "cwd": disk}, PROF) == os.path.join(disk, "sub"))
need("nothing at all: mount_root", fileview.root_of({"cmd": "nnn"}, PROF) == fleet)

proc.listing = lambda sess, *a, **kw: []
hotswap.argv_of = lambda sess, pid: None
d = webface.Deck("nosuch", PROF)
d.cards = lambda *a: {}
d.refresh()
ps = {p["prog"]: p for t in d.state["tabs"] for p in t["panes"]}
need("yazi and lf are drawn as files, each on its own folder",
     (ps["yazi"]["draws"], ps["yazi"]["on"], ps["lf"]["draws"], ps["lf"]["on"]) == ("files", fleet, "files", disk), ps)
need("a files pane opens first, the engine down", d.state["tabs"][0]["panes"][0]["prog"] == "yazi")

# ── what a folder shows, and what it won't ──────────────────────
def refused(f, *a):
    try:
        f(*a)
    except fileview.Refused as e:
        return e.code
    return None

ls = fileview.listing(R, "nimbus", PROF)
names = [e["name"] for e in ls["entries"]]
need("dirs first, then files by name, hidden ones listed (the page hides them)",
     names[:2] == ["logs", "esc"] or names[0] == "logs", names)
es = {e["name"]: e for e in ls["entries"]}
need("a link out is listed and marked, not even stat'ed", es["esc"]["out"] and es["key"]["out"] and es["esc"]["size"] is None, es["esc"])
need("...and refused", refused(fileview.listing, R, "nimbus/esc", PROF) == 403
     and refused(fileview.preview, R, "nimbus/key", PROF) == 403 and refused(fileview.opened, R, "nimbus/esc/key", PROF) == 403)
need("the brain's own disk, linked by the profile, is followed",
     [e["name"] for e in fileview.listing(R, "relay-box/data", PROF)["entries"]] == ["notes.md"]
     and not fileview.listing(R, "relay-box", PROF)["entries"][0]["out"])
need("..: refused", refused(fileview.listing, R, "nimbus/..", PROF) == 403 and refused(fileview.listing, R, "../secret", PROF) == 403)
need("a way up through the disk's link: refused", refused(fileview.listing, R, "relay-box/data/..", PROF) == 403)
need("an absolute path is just a name under the root", refused(fileview.listing, R, "/etc", PROF) == 404)
need("the root itself lists", [e["name"] for e in fileview.listing(R, "", PROF)["entries"]] == ["nimbus", "relay", "relay-box"])
need("another root only reaches its own folder", refused(fileview.listing, disk, "../fleet", PROF) == 403)

# ── previews ────────────────────────────────────────────────────
pv = fileview.preview(R, "nimbus/logs", PROF)
need("a folder previews as its listing", pv["kind"] == "dir" and pv["entries"][0]["name"] == "a.log", pv)
pv = fileview.preview(R, "nimbus/logs/a.log", PROF)
need("a text previews as text", pv["kind"] == "text" and pv["text"] == "line\n" and not pv["more"], pv)
pv = fileview.preview(R, "nimbus/long.txt", PROF)
need("a long text: its first bytes, a glyph cut at the edge left out, more said",
     pv["kind"] == "text" and pv["more"] and not pv["text"].endswith("�") and len(pv["text"]) == fileview.TEXT_MAX - 1)
need("an image previews as one", fileview.preview(R, "nimbus/pic.png", PROF)["kind"] == "image")
need("anything else: binary", fileview.preview(R, "nimbus/blob.bin", PROF)["kind"] == "binary")

# ── uploads, straight ───────────────────────────────────────────
import io
need("an upload keeps its name", fileview.save(R, "nimbus", PROF, "up.txt", io.BytesIO(b"one"), 3) == "up.txt")
need("...never overwrites: name-2", fileview.save(R, "nimbus", PROF, "up.txt", io.BytesIO(b"two"), 3) == "up-2.txt"
     and open(os.path.join(fleet, "nimbus", "up.txt")).read() == "one")
need("a name can't climb out", fileview.save(R, "nimbus", PROF, "../../evil", io.BytesIO(b"x"), 1) == "evil"
     and os.path.isfile(os.path.join(fleet, "nimbus", "evil")) and not os.path.exists(os.path.join(tmp, "evil")))
need("a short body leaves nothing", refused(fileview.save, R, "nimbus", PROF, "short", io.BytesIO(b"ab"), 10) == 400
     and not os.path.exists(os.path.join(fleet, "nimbus", "short")))
need("too big: refused before a byte", refused(fileview.save, R, "nimbus", PROF, "big", io.BytesIO(b""), fileview.UPLOAD_MAX + 1) == 413)
need("not into a link out", refused(fileview.save, R, "nimbus/esc", PROF, "x", io.BytesIO(b"x"), 1) == 403
     and os.listdir(secret) == ["key"])

# ── over HTTP, through the face's handler ───────────────────────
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
    out = (r.status, dict((k.lower(), v) for k, v in r.getheaders()), r.read())
    c.close()
    return out

import urllib.parse
def q(path, root=R):
    return "root=%s&path=%s" % (urllib.parse.quote(root), urllib.parse.quote(path))

need("no login: 401", req("GET", "/face/api/files?" + q(""), who=None)[0] == 401)
need("a root no tab shows: 404", req("GET", "/face/api/files?" + q("", secret))[0] == 404)
s, h, b = req("GET", "/face/api/files?" + q("nimbus"), who="ro")
need("a read-only login lists", s == 200 and "logs" in [e["name"] for e in json.loads(b)["entries"]], (s, b[:80]))
need("a link out over HTTP: 403", req("GET", "/face/api/files?" + q("nimbus/esc"))[0] == 403)
s, h, b = req("GET", "/face/api/file?" + q("relay-box/data/notes.md"), who="ro")
need("a file goes out as an attachment, octet-stream, whole",
     s == 200 and b == b"# on the brain's disk\n" and h["content-type"] == "application/octet-stream"
     and h["content-disposition"].startswith("attachment;"), (s, h))
s, h, b = req("GET", "/face/api/file?" + q("nimbus/pic.png") + "&inline=1")
need("an image inline, sandboxed", s == 200 and h["content-type"] == "image/png" and b == PNG
     and h["content-disposition"].startswith("inline;") and "sandbox" in h["content-security-policy"], h)
s, h, b = req("GET", "/face/api/file?" + q("nimbus/logs/a.log") + "&inline=1")
need("a text is never inline", h["content-type"] == "application/octet-stream" and h["content-disposition"].startswith("attachment"), h)
need("a folder isn't a file", req("GET", "/face/api/file?" + q("nimbus"))[0] == 400)

UP = "/face/api/upload?" + q("relay-box/data")
def up(body=b"hello", who="full", **hd):
    base = {"Content_Type": "application/octet-stream", "X_Phosphor_Face": "upload", "X_File_Name": "hi%20there.txt"}
    base.update(hd)
    return req("POST", UP, body, who=who, **base)

need("an upload with a read-only login: 403", up(who="ro")[0] == 403)
need("...without the face's header: 403", up(X_Phosphor_Face="type")[0] == 403)
need("...from another site's page: 403", up(Origin="http://evil.example")[0] == 403)
need("...as a form: 403", up(Content_Type="multipart/form-data; boundary=x")[0] == 403)
need("GET on upload, POST on files: 405", req("GET", UP)[0] == 405 and req("POST", "/face/api/files?" + q(""), b"")[0] == 405)
need("nothing landed from those", sorted(os.listdir(disk)) == ["notes.md"], os.listdir(disk))
s, h, b = up(Origin="http://127.0.0.1:%d" % port)
need("a full login from the face: it lands under its own name", s == 200 and json.loads(b)["name"] == "hi there.txt"
     and open(os.path.join(disk, "hi there.txt"), "rb").read() == b"hello", (s, b))
s, h, b = up(b"again")
need("...the same name again: -2, the first untouched", json.loads(b)["name"] == "hi there-2.txt"
     and open(os.path.join(disk, "hi there.txt"), "rb").read() == b"hello", b)
need("into a link out: 403", req("POST", "/face/api/upload?" + q("nimbus/esc"), b"x", Content_Type="application/octet-stream",
                                 X_Phosphor_Face="upload", X_File_Name="x")[0] == 403 and os.listdir(secret) == ["key"])
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the page draws a files pane as files", 'else if (p.draws === "files") filesView(v, p.on);' in js)
need("...yazi's keys: j k h l g G and .", all('k === "%s"' % k in js for k in "jkhlgG."))
need("...an upload asks first and says nothing is overwritten", "confirm(\"Send " in js and "nothing is overwritten" in js)
need("...with the face's header", 'setRequestHeader("X-Phosphor-Face", "upload")' in js)
need("...and only with a login that may type", "ul.disabled = !canType" in js)
need("keys typed into a field aren't the browser's", '["INPUT", "TEXTAREA", "BUTTON", "A"].includes(t.tagName)' in js)

if fails:
    print("webface-files-check: %d FAILED" % len(fails))
    sys.exit(1)
print("webface-files-check: all good")
