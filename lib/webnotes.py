"""The notebook for the web face (#156): read it filtered, write a note,
export what a filter shows. The same file and rules as `phosphor note(s)`:
notes.md (or the archive), its lock, [notes] require_project.

    query(filters)   newest first, with the facets a filter row offers
    export(filters)  the matching entries as Markdown, in file order
    write(m)         one note from the face: kind, project, text

Filters (all strings, all optional): project (NONE for the notes with no
project), kind, by, q (words anywhere: title, body, author, tab, project),
since / until (YYYY-MM-DD, both days included), archive ("1": the archive).
"""
import getpass, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notes

NONE = "-"                      # the project filter for notes filed under none
LIMIT, MOST = 200, 1000         # how many a query sends unless told, and at most
TEXT_MOST = 20000               # a note from the face, title and body together
DAY = re.compile(r"^\d{4}-\d\d-\d\d$")
# a forge's issue or merge request link (GitLab, GitHub, Gitea/Forgejo), else "(#N)" in the title
LINK = re.compile(r"https?://[^\s<>)\]]+?/(?:-/)?(?:issues|work_items|pull|merge_requests)/(\d+)\b")
TITLE_ISSUE = re.compile(r"\(#(\d+)\)\s*$")


def book(archive=False):
    return notes.archive_of(notes.PATH) if archive else notes.PATH


def issue_of(e):
    """The issue a note is about: {"n", "url"} from a link in it (a done
    note's Resolution ends with one), else {"n"} from "(#N)" in its title."""
    for line in reversed(e["body"]):
        m = LINK.search(line)
        if m:
            return {"n": int(m.group(1)), "url": m.group(0)}
    m = TITLE_ISSUE.search(e["title"] or "")
    return {"n": int(m.group(1)), "url": None} if m else None


def _one(f, k):
    v = f.get(k)
    if isinstance(v, list):
        v = v[0] if v else None
    return v.strip() if isinstance(v, str) else ""


def picked(f):
    """The filters a query or an export is asked with, cleaned: a day that
    isn't one is no filter, never an error."""
    out = {k: _one(f, k) for k in ("project", "kind", "by", "q", "since", "until")}
    for k in ("since", "until"):
        if not DAY.match(out[k]):
            out[k] = ""
    out["archive"] = _one(f, "archive") == "1"
    return out


def matching(f, path=None):
    """The notes a cleaned filter keeps, newest first, and every note it read."""
    every = notes.entries(path or book(f["archive"]))
    out = every
    if f["project"]:
        want = "" if f["project"] == NONE else f["project"]
        out = [e for e in out if e["project"] == want]
    if f["kind"]:
        out = [e for e in out if e["kind"] == f["kind"]]
    if f["by"]:
        out = [e for e in out if e["by"] == f["by"]]
    if f["since"]:
        out = [e for e in out if e["when"][:10] >= f["since"]]
    if f["until"]:
        out = [e for e in out if e["when"][:10] <= f["until"]]
    for w in f["q"].split():
        out = [e for e in out if notes.matches(e, w)]
    return out, every


def facets(every):
    """What the filter row offers: the projects, kinds and authors in the
    book, most recent first (kinds in the CLI's order, the known ones)."""
    seen = {"projects": [], "kinds": [], "by": []}
    none = False
    for e in every:
        if e["project"]:
            if e["project"] not in seen["projects"]:
                seen["projects"].append(e["project"])
        else:
            none = True
        if e["by"] and e["by"] not in seen["by"]:
            seen["by"].append(e["by"])
        if e["kind"] not in seen["kinds"]:
            seen["kinds"].append(e["kind"])
    order = list(notes.KINDS)
    seen["kinds"].sort(key=lambda k: order.index(k) if k in order else len(order))
    seen["none"] = none
    return seen


def query(f, limit=None, path=None):
    f = picked(f)
    try:
        n = int(limit) if limit not in (None, "") else LIMIT
    except (TypeError, ValueError):
        n = LIMIT
    n = max(1, min(n, MOST))
    out, every = matching(f, path)
    return {"notes": [{"kind": e["kind"], "when": e["when"], "by": e["by"], "tab": e["tab"],
                       "project": e["project"], "title": e["title"], "body": e["body"][:400],
                       "issue": issue_of(e)} for e in out[:n]],
            "total": len(every), "found": len(out), "shown": min(n, len(out)),
            "facets": facets(every), "archive": f["archive"],
            "kinds": list(notes.KINDS), "workspaces": notes.workspaces(),
            "require_project": required()}


def export(f, path=None):
    """(filename, Markdown): the matching entries as the notebook writes
    them, oldest first, under a line that says what was asked."""
    f = picked(f)
    out, _ = matching(f, path)
    said = ["%s %s" % (k, f[k]) for k in ("project", "kind", "by", "q", "since", "until") if f[k]]
    head = "# Phosphor notes%s, exported %s%s\n\n" % (
        " (archive)" if f["archive"] else "", time.strftime("%Y-%m-%d %H:%M"),
        " · " + ", ".join(said) if said else "")
    text = head + "".join(e["raw"].strip("\n") + "\n\n" for e in reversed(out))
    return "phosphor-notes-%s.md" % time.strftime("%Y-%m-%d"), text


def required():
    """[notes] require_project, read now (the face runs for weeks), for the
    deck's own notebook only, as notes.required() has it."""
    return notes.notes_conf().get("require_project") is True and notes.PATH == notes.DEFAULT_PATH


def write(m, by=None, path=None):
    """One note from the face: (True, the note's header) or (False, why).
    The first line of its text is its title; a body line that would read
    as a new entry gets a space in front, so a note stays one note."""
    kind, project, text = m.get("kind") or "note", m.get("project") or "", m.get("text")
    if not isinstance(kind, str) or kind not in notes.KINDS:
        return False, "a kind: " + ", ".join(notes.KINDS)
    if not isinstance(project, str):
        return False, "a project is a name"
    if not isinstance(text, str) or not text.strip():
        return False, "nothing to write"
    if len(text) > TEXT_MOST:
        return False, "too long for one note (%d characters at most)" % TEXT_MOST
    project = notes.clean_project(project)
    if not project and required() and not path:
        return False, "a note needs a project here ([notes] require_project)"
    lines = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    title = lines[0].strip()
    body = "\n".join(" " + l if notes.ENTRY.match(l) else l for l in lines[1:]).strip("\n")
    who = by or os.environ.get("USER") or getpass.getuser() or "me"
    notes.append(path or notes.PATH, kind, who, title, body, "", project)
    return True, notes.header(time.strftime("%Y-%m-%d %H:%M"), kind, who, title, "", project)
