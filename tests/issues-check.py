#!/usr/bin/env python3
"""phosphor issues and `phosphor note --from-issue`: GitLab and GitHub
answers parsed (faked, no network), the queue's order (p1 first, then by
milestone), a Resolution comment becoming one done note, written once.

    python3 tests/issues-check.py
"""
import json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
home = tempfile.mkdtemp()
os.environ.update(HOME=home, PHOSPHOR_NOTES=os.path.join(home, "notes.md"),
                  PHOSPHOR_PROFILE=os.path.join(home, "deck.toml"))
open(os.environ["PHOSPHOR_PROFILE"], "w").write("[deck]\n")
sys.path.insert(0, os.path.join(ROOT, "lib"))
import issues, notes

fails, total = [], [0]
def check(what, ok):
    total[0] += 1
    if not ok:
        fails.append(what)

class Res:
    def __init__(self, out, rc=0, err=""): self.returncode, self.stdout, self.stderr = rc, out, err

def ms(t): return {"title": t}

GL_LIST = [
    {"iid": 5, "title": "later", "labels": ["p3"], "milestone": None, "web_url": "https://gitlab.example/x/y/-/issues/5"},
    {"iid": 9, "title": "bar flickers", "labels": ["needs-verify", "p2"], "milestone": ms("Home"), "web_url": "u9"},
    {"iid": 3, "title": "\x1b[31mlive deck down\x1b[0m", "labels": ["p1"], "milestone": ms("Talk"), "web_url": "u3"},
    {"iid": 7, "title": "grid", "labels": ["p3"], "milestone": ms("Home"), "web_url": "u7"},
    {"iid": 8, "title": "button", "labels": ["p2"], "milestone": ms("Home"), "web_url": "u8"},
]
RES = "**Resolution:** 2.9.1 (abc1234). The thing works now.\nVerified: a test step."
GL_VIEW = {"iid": 42, "title": "the thing breaks", "state": "closed",
           "web_url": "https://gitlab.example/nimbus/deck/-/issues/42", "Notes": [
               {"body": "Plan: fix it.", "system": False, "created_at": "2026-01-01T10:00:00Z"},
               {"body": "**Resolution:** an older, wrong one", "system": False, "created_at": "2026-01-01T11:00:00Z"},
               {"body": RES, "system": False, "created_at": "2026-01-02T10:00:00Z"},
               {"body": "Resolution mentioned in commit abc", "system": True, "created_at": "2026-01-03T10:00:00Z"},
               {"body": "Thanks!", "system": False, "created_at": "2026-01-02T12:00:00Z"}]}

def gitlab(cmd, **kw):
    if cmd[1:3] == ["issue", "list"]: return Res(json.dumps(GL_LIST))
    if cmd[1:3] == ["issue", "view"]:
        return Res(json.dumps(GL_VIEW)) if cmd[3] == "42" else Res("", 1, "404 Not Found")
    return Res("", 1, "unexpected " + " ".join(cmd))

GH_LIST = [{"number": 2, "title": "a", "labels": [{"name": "p2"}], "milestone": None, "url": "g2"},
           {"number": 1, "title": "b", "labels": [{"name": "p1"}, {"name": "bug"}], "milestone": {"title": "M"}, "url": "g1"}]
GH_VIEW = {"number": 6, "title": "gh one", "state": "CLOSED", "url": "https://github.com/owner/repo/issues/6",
           "comments": [{"body": "## Resolution\nShipped in 1.2.", "createdAt": "2026-02-01T00:00:00Z"}]}

def github(cmd, **kw):
    if cmd[1:3] == ["issue", "list"]: return Res(json.dumps(GH_LIST))
    if cmd[1:3] == ["issue", "view"]: return Res(json.dumps(GH_VIEW))
    return Res("", 1, "unexpected")

# 1. GitLab: the queue, p1 first, then by milestone (none last), each by priority
issues.run = gitlab
items, err = issues.list_items("gitlab")
check("gitlab list: no error", err is None)
check("gitlab order: p1, then Home by priority, then no milestone",
      [i["id"] for i in items] == [3, 8, 9, 7, 5])
check("a title's escape codes are gone", "\x1b" not in items[0]["title"])
check("priority is its own field, out of the labels",
      items[2]["priority"] == "p2" and items[2]["labels"] == ["needs-verify"])
check("groups: p1, Home, no milestone",
      [issues.group(i) for i in items] == ["p1", "Home", "Home", "Home", issues.NONE])
j = issues.as_json("gitlab", items, None)
check("--json: line and why name the p1", j["line"] == "5 open, 1 p1" and j["why"] == "1 p1 open")

p = issues.Panel("gitlab", "nimbus/deck")
p.rows = items
ls = p.lines(80, 1)
heads = [l for l in ls if isinstance(l, issues.tui.Head)]
check("the panel: a title per group, one line per issue", len(heads) == 3 and len(ls) - len(heads) == len(items))
check("the panel: the picked row is the second issue", "\x1b[7m" in [l for l in ls if l not in heads][1])

# 2. GitHub: labels are objects, the same record comes out
issues.run = github
items, err = issues.list_items("github")
check("github list", err is None and [i["id"] for i in items] == [1, 2]
      and items[0]["labels"] == ["bug"] and items[0]["milestone"] == "M")
it, err = issues.issue("github", 6)
check("github: a '## Resolution' heading is one too", issues.resolution(it) == "Shipped in 1.2.")

# 3. A failing CLI says why, never raises
issues.run = lambda cmd, **kw: Res("not json")
check("bad JSON is a problem, not a crash", issues.list_items("gitlab")[1] is not None)
issues.run = lambda cmd, **kw: Res("", 1, "glab: not logged in\n")
check("a failing glab's last line is the problem", issues.list_items("gitlab")[1] == "glab: not logged in")

# 4. The last Resolution comment wins, system notes left out
issues.run = gitlab
it, err = issues.issue("gitlab", 42)
check("system notes are left out", all("mentioned" not in c["body"] for c in it["comments"]))
check("the last Resolution, its label taken off",
      issues.resolution(it) == "2.9.1 (abc1234). The thing works now.\nVerified: a test step.")
check("no Resolution: None", issues.resolution({"comments": [{"body": "Plan: x"}]}) is None)

# 5. note --from-issue: one done note, written once
issues.need = lambda: ("gitlab", None)
import io, contextlib
def note(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = notes.add(list(argv))
    return rc, out.getvalue()
rc, said = note("--by", "claude", "--project", "deck", "--from-issue", "42")
es = notes.entries(notes.PATH)
check("--from-issue writes (rc 0): %r" % said, rc == 0 and len(es) == 1)
e = es[0] if es else {"kind": "", "title": "", "body": [], "by": "", "project": ""}
check("it's a done note by claude in its project", (e["kind"], e["by"], e["project"]) == ("done", "claude", "deck"))
check("its title: the issue's and its number", e["title"] == "the thing breaks (#42)")
body = "\n".join(e["body"])
check("its body: the Resolution and the link",
      body.startswith("2.9.1 (abc1234)") and body.endswith(GL_VIEW["web_url"]))
rc, said = note("--by", "claude", "--project", "deck", "--from-issue", "#42")
check("twice: still one note, rc 0", rc == 0 and len(notes.entries(notes.PATH)) == 1 and "already" in said)
GL_VIEW["Notes"] = GL_VIEW["Notes"][:1]
rc, said = note("--project", "deck", "--from-issue", "42")
check("no Resolution: rc 1, nothing written", rc == 1 and len(notes.entries(notes.PATH)) == 1)
rc, said = note("--project", "deck", "--from-issue", "41")
check("an issue that isn't there: rc 1, why", rc == 1 and "404" in said)
rc, said = note("--project", "deck", "--from-issue", "soon")
check("not a number: rc 1", rc == 1 and "number" in said)

if fails:
    print("FAIL:")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("ok: %d checks" % total[0])
