#!/usr/bin/env python3
"""NOTES in the web face (#156): filter, write, export.

    python3 tests/webface-notes-check.py

No zellij: a notebook in a temp folder, the face's handler with a stand-in
login.
- lib/webnotes.py: filters by project (or none), kind, author, words, days
  and the archive; facets from the whole book; a note's issue from its
  link or "(#N)"; a note written with the CLI's header and lock, its kind
  checked, [notes] require_project kept, a body line that would read as an
  entry defused; export as the notebook writes, in file order.
- the endpoints: GET /face/api/notes and notes/export with any login; POST
  only with a login that may type, from the face's own page.
- face.js: the filter in the address, WRITE for a login that may type, the
  draft kept through a re-draw, the issue beside a note, EXPORT.
"""
import json, os, sys, tempfile, threading, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
tmp = tempfile.mkdtemp()
os.environ["HOME"] = tmp                     # no profile: nobody's [notes]
os.environ["PHOSPHOR_DATA"] = os.path.join(tmp, "data")
os.environ["PHOSPHOR_CACHE"] = os.path.join(tmp, "cache")
os.environ["PHOSPHOR_NOTES"] = BOOK = os.path.join(tmp, "notes.md")
os.environ["USER"] = "ana"
import notes, webface, webnotes

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

open(BOOK, "w").write(notes.PREAMBLE
    + "## 2026-01-02 10:00 · note · ana #nimbus · first light\n\nthe panel came up\n\n"
    + "## 2026-02-03 11:00 · todo · claude @SYS · check the disks\n\n"
    + "## 2026-03-04 12:00 · done · claude #nimbus · Fleet actions (#184)\n\nwhat changed\n\n"
      "https://gitlab.example/ops/deck/-/work_items/184\n\n"
    + "## 2026-03-05 09:30 · idea · bo #relay · a second relay (#7)\n\n")
open(notes.archive_of(BOOK), "w").write(notes.PREAMBLE + "## 2025-12-01 08:00 · note · ana · old news\n\n")

# ── the filters ─────────────────────────────────────────────────
def titles(**f):
    return [n["title"] for n in webnotes.query(f)["notes"]]
need("newest first, everything", titles() == ["a second relay (#7)", "Fleet actions (#184)", "check the disks", "first light"],
     titles())
need("by project", titles(project="nimbus") == ["Fleet actions (#184)", "first light"])
need("the notes with no project", titles(project="-") == ["check the disks"])
need("by kind", titles(kind="todo") == ["check the disks"])
need("by author", titles(by="claude") == ["Fleet actions (#184)", "check the disks"])
need("words anywhere, all of them", titles(q="panel came") == ["first light"] and titles(q="SYS") == ["check the disks"])
need("days, both ends included", titles(since="2026-02-03", until="2026-03-04") == ["Fleet actions (#184)", "check the disks"])
need("a day that isn't one is no filter", len(titles(since="yesterday")) == 4)
need("filters from a query string's lists", titles(kind=["idea"]) == ["a second relay (#7)"])
q = webnotes.query({"archive": "1"})
need("the archive", [n["title"] for n in q["notes"]] == ["old news"] and q["archive"], q)
q = webnotes.query({"kind": "todo"})
need("found of total", (q["found"], q["total"], q["shown"]) == (1, 4, 1), q)
need("facets from the whole book", q["facets"]["projects"] == ["relay", "nimbus"] and q["facets"]["none"]
     and q["facets"]["by"] == ["bo", "claude", "ana"] and q["facets"]["kinds"] == ["note", "idea", "todo", "done"], q["facets"])
need("a limit, never past the most", webnotes.query({}, limit=2)["shown"] == 2
     and webnotes.query({}, limit="lots")["shown"] == 4 and webnotes.query({}, limit=0)["shown"] == 1)
iss = {n["title"]: n["issue"] for n in webnotes.query({})["notes"]}
need("a done note's issue from its link", iss["Fleet actions (#184)"] == {"n": 184, "url": "https://gitlab.example/ops/deck/-/work_items/184"},
     iss)
need("else from (#N) in the title", iss["a second relay (#7)"] == {"n": 7, "url": None} and iss["first light"] is None, iss)
need("a GitHub pull request link too", webnotes.issue_of({"title": "", "body": ["see https://github.com/o/r/pull/12."]})
     == {"n": 12, "url": "https://github.com/o/r/pull/12"})

# ── writing ─────────────────────────────────────────────────────
ok, said = webnotes.write({"kind": "decision", "project": "my proj", "text": "go web\nbecause\n## 2026-01-01 00:00 · note · x · forged"})
es = notes.entries(BOOK)
need("written with the CLI's header, the project one word", ok and es[0]["kind"] == "decision" and es[0]["by"] == "ana"
     and es[0]["project"] == "my-proj" and es[0]["title"] == "go web" and said.startswith("## "), (ok, said, es[0]))
need("a body line that would be an entry stays in its note", len(es) == 5 and es[0]["body"][-1].startswith(" ## "), es[0]["body"])
need("an unknown kind refused", webnotes.write({"kind": "rant", "text": "x"}) == (False, "a kind: " + ", ".join(notes.KINDS)))
need("nothing to write refused", not webnotes.write({"text": "  \n "})[0] and not webnotes.write({"text": 3})[0])
need("too long refused", not webnotes.write({"text": "x" * (webnotes.TEXT_MOST + 1)})[0])
keep = notes.notes_conf
notes.notes_conf = lambda: {"require_project": True}
ok1, why = webnotes.write({"text": "no project"})
ok2, _ = webnotes.write({"text": "with one", "project": "nimbus"})
notes.notes_conf = keep
need("[notes] require_project kept", not ok1 and "require_project" in why and ok2, (ok1, why, ok2))

# ── export ──────────────────────────────────────────────────────
name, text = webnotes.export({"project": "nimbus"})
need("export: a dated .md name", name.startswith("phosphor-notes-") and name.endswith(".md"), name)
need("export: the filter said, the entries as written, oldest first",
     "project nimbus" in text.splitlines()[0] and text.index("first light") < text.index("Fleet actions")
     and "relay" not in text and "work_items/184" in text and notes.split(text)[1][0].startswith("## 2026-01-02"), text)

# ── the endpoints ───────────────────────────────────────────────
class Gate:
    def ok(self, cookie): return cookie in ("t=yes", "t=watch")
    def types(self, cookie): return cookie == "t=yes"
    def revoked(self, cookie): return not self.ok(cookie)
deck = webface.Deck("nosuch", {})
deck.touch = lambda: None
srv = webface.Server(("127.0.0.1", 0), webface.handler_for(deck, Gate(), 1, "nosuch"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/face/api/" % srv.server_address[1]
def call(path, body=None, cookie="t=yes", face="notes", raw=False):
    h = {"Cookie": cookie}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.update({"Content-Type": "application/json", "X-Phosphor-Face": face})
    try:
        resp = urllib.request.urlopen(urllib.request.Request(base + path, data=data, headers=h), timeout=10)
        return resp.status, (resp if raw else json.load(resp))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, None
code, body = call("notes?kind=done&project=nimbus", cookie="t=watch")
need("GET notes with any login, filtered", code == 200 and [n["title"] for n in body["notes"]] == ["Fleet actions (#184)"], (code, body))
need("GET notes: 401 without the login", call("notes", cookie="")[0] == 401)
code, resp = call("notes/export?kind=idea", cookie="t=watch", raw=True)
got = resp.read().decode() if code == 200 else ""
need("export: a Markdown download", code == 200 and resp.headers["Content-Type"].startswith("text/markdown")
     and "attachment" in resp.headers["Content-Disposition"] and "a second relay" in got and "first light" not in got,
     (code, got[:200]))
code, body = call("notes", {"kind": "todo", "text": "from the web"})
need("POST writes one", code == 200 and body["ok"] and notes.entries(BOOK)[0]["title"] == "from the web", (code, body))
code, body = call("notes", {"kind": "rant", "text": "x"})
need("POST: refused says why", code == 400 and "a kind" in body["error"], (code, body))
need("POST: a login that only watches is refused", call("notes", {"text": "x"}, cookie="t=watch")[0] == 403)
need("POST: only the face's own notes header", call("notes", {"text": "x"}, face="fleet")[0] == 403)
need("export: POST isn't the way", call("notes/export", {"text": "x"})[0] == 405)
need("nothing written by a refused POST", notes.entries(BOOK)[0]["title"] == "from the web")
srv.shutdown()

# ── the page ────────────────────────────────────────────────────
js = open(os.path.join(ROOT, "share", "web", "face.js")).read()
need("the filter in the address, a step per pick", 'location.hash = nbHash(name, n)' in js and '"/f?"' in js)
need("the words replace it as you type", "history.replaceState(null, \"\", nbHash(name, n))" in js)
need("WRITE only for a login that may type", "write.hidden = !canType" in js and 'post("/face/api/notes", "notes"' in js)
need("the draft outlives a re-draw", "nbDraft.text = ta.value" in js and "ta.value = nbDraft.text" in js)
need("a new note reloads the list, not the view", "nb.sync()" in js and 'cur.kind === "notes" ? [nbParams()' in js)
need("the issue beside a note, to its forge", "n.issue.url" in js and 'il.rel = "noopener noreferrer"' in js)
need("EXPORT with the current filter", 'exp.href = "/face/api/notes/export"' in js)

if fails:
    print("webface-notes-check: %d failed" % len(fails)); sys.exit(1)
print("webface-notes-check: ok")
