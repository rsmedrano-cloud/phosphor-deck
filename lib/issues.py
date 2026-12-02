#!/usr/bin/env python3
"""phosphor issues - the repo's open issues, from the deck. Read-only.

Detects GitLab or GitHub from this repo's remote, as review does, and asks
`glab`/`gh`: the queue, `p1` first, then by milestone, then priority.
Enter shows an issue with its comments; nothing here writes to an issue.

    phosphor issues           the panel
    phosphor issues --json    the same list, for scripts

The same module reads one issue for `phosphor note --from-issue N`: its last
**Resolution** comment becomes the notebook's `done` note.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import FG, DIM, PH, AMB, RED, MUTE, RST, pad, vlen, topbar
import tui, ui
import deckconf
from review import provider, repo_slug, run, tool
from sanitize import clean, clean_text, clean_tree

PRIO = {"p1": 0, "p2": 1, "p3": 2}
NONE = "no milestone"


def need():
    """(provider, None) when this repo can be asked, else (None, why)."""
    prov = provider()
    if not prov:
        return None, "this folder's git remote isn't GitLab or GitHub"
    exe = "glab" if prov == "gitlab" else "gh"
    if not deckconf.exe(exe):
        return None, "%s isn't installed: phosphor issues asks %s for this %s repo" % (
            exe, exe, "GitLab" if prov == "gitlab" else "GitHub")
    return prov, None


def _json(r, what):
    if r.returncode != 0:
        said = (r.stderr or "").strip().splitlines()
        return None, clean(said[-1]) if said else "%s failed" % what
    try:
        return json.loads(r.stdout or "null"), None
    except json.JSONDecodeError as e:
        return None, "%s returned bad JSON: %s" % (what, e)


def priority(labels):
    got = [PRIO[l] for l in labels if l in PRIO]
    return min(got) if got else len(PRIO)


def record(n, title, labels, milestone, url, updated):
    labels = [clean(l) for l in labels]
    p = priority(labels)
    return {"id": n, "title": clean(title), "priority": "p%d" % (p + 1) if p < len(PRIO) else None,
            "milestone": clean(milestone) or None, "labels": [l for l in labels if l not in PRIO],
            "url": url, "updated": updated}


def list_gitlab():
    data, err = _json(run([tool("glab"), "issue", "list", "--output", "json", "--per-page", "100"]),
                      "glab issue list")
    if err:
        return [], err
    return [record(i["iid"], i.get("title", ""), i.get("labels") or [],
                   (i.get("milestone") or {}).get("title"), i.get("web_url", ""), i.get("updated_at"))
            for i in data or []], None


def list_github():
    data, err = _json(run([tool("gh"), "issue", "list", "--limit", "100", "--json",
                           "number,title,labels,milestone,url,updatedAt"]), "gh issue list")
    if err:
        return [], err
    return [record(i["number"], i.get("title", ""), [l.get("name", "") for l in i.get("labels") or []],
                   (i.get("milestone") or {}).get("title"), i.get("url", ""), i.get("updatedAt"))
            for i in data or []], None


def ordered(items):
    """p1 first (the live deck is broken: whatever its milestone), then by
    milestone, an issue with none last; each group by priority, then number."""
    return sorted(items, key=lambda i: (i["priority"] != "p1", i["milestone"] is None,
                                        i["milestone"] or "", priority([i["priority"] or ""]), i["id"]))


def group(it):
    return "p1" if it["priority"] == "p1" else (it["milestone"] or NONE)


def list_items(prov):
    items, err = list_gitlab() if prov == "gitlab" else list_github()
    return ordered(items), err


def issue(prov, n):
    """One issue with its comments: {id, title, state, url, comments:
    [{body, when}]}, oldest comment first; (None, why) when it can't."""
    if prov == "gitlab":
        d, err = _json(run([tool("glab"), "issue", "view", str(n), "--comments", "--output", "json"]),
                       "glab issue view")
        if err:
            return None, err
        notes = [c for c in d.get("Notes") or [] if not c.get("system")]
        return {"id": d.get("iid", n), "title": clean(d.get("title", "")), "state": d.get("state"),
                "url": d.get("web_url", ""),
                "comments": sorted(({"body": clean_tree(c.get("body") or "", True), "when": c.get("created_at") or ""}
                                    for c in notes), key=lambda c: c["when"])}, None
    d, err = _json(run([tool("gh"), "issue", "view", str(n), "--json", "number,title,state,url,comments"]),
                   "gh issue view")
    if err:
        return None, err
    return {"id": d.get("number", n), "title": clean(d.get("title", "")), "state": d.get("state"),
            "url": d.get("url", ""),
            "comments": sorted(({"body": clean_tree(c.get("body") or "", True), "when": c.get("createdAt") or ""}
                                for c in d.get("comments") or []), key=lambda c: c["when"])}, None


RESOLUTION = re.compile(r"^[\s#*_>]*resolution\b[\s*_:.—-]*", re.I)


def resolution(it):
    """The text of the issue's last Resolution comment, its label taken
    off ('**Resolution:** 2.8.28 (...)' -> '2.8.28 (...)'); None without one."""
    for c in reversed(it["comments"]):
        m = RESOLUTION.match(c["body"])
        if m:
            return c["body"][m.end():].strip() or None
    return None


def view_text(prov, it):
    r = run([tool("glab"), "issue", "view", str(it["id"]), "--comments"] if prov == "gitlab"
            else [tool("gh"), "issue", "view", str(it["id"]), "--comments"], timeout=25)
    return clean_text(r.stdout or r.stderr or "(nothing)")


def cut(s, n):
    return s if vlen(s) <= n else s[:max(0, n - 1)] + "…"


PCOL = {"p1": RED, "p2": AMB, "p3": DIM}


def as_json(prov, items, err):
    p1 = sum(1 for i in items if i["priority"] == "p1")
    return {"provider": prov, "repo": repo_slug() if prov else None, "problem": err,
            "issues": items, "line": "%d open" % len(items) + (", %d p1" % p1 if p1 else ""),
            "why": err or ("%d p1 open" % p1 if p1 else None)}


class Panel(tui.ListPanel):
    KEYS = [("enter", "read"), ("r", "refresh"), ("q", "quit")]
    INTERVAL = 120       # glab/gh over the network; r for now

    def __init__(self, prov, repo):
        super().__init__()
        self.prov, self.repo = prov, repo

    def fetch(self):
        items, err = list_items(self.prov)
        if err:
            self.problem = err
        return items

    def header(self, w):
        return topbar("ISSUES", "GitLab" if self.prov == "gitlab" else "GitHub", self.repo, min(w, 110))

    def lines(self, w, sel):
        if not self.rows:
            return [" " + DIM + "no open issues" + RST]
        w, out, last = min(w, 110), [], None
        for i, it in enumerate(self.rows):
            g = group(it)
            if g != last:
                out.append(tui.Head(" " + (RED + "p1 · first" if g == "p1" else MUTE + g) + RST))
                last = g
            pr = it["priority"] or ""
            labels = " ".join(it["labels"])
            nm = "#%-4d %s" % (it["id"], cut(it["title"], max(10, w - 30)))
            line = pad(pad(" " + FG + nm + RST, w - 24) + DIM + cut(labels, 18) + RST, w - 4) \
                + PCOL.get(pr, DIM) + pr + RST
            out.append(tui.INV + pad(" " + nm, w - 4) + RST if i == sel else line)
        return out

    def act(self, k, it):
        if k == "r":
            self.refresh(); return self.say("refreshed", PH)
        if k == "enter":
            return self.page(view_text(self.prov, it))


def main():
    prov, why = need()
    if "--json" in sys.argv:
        items, err = list_items(prov) if prov else ([], why)
        return ui.emit(as_json(prov, items, err), 1 if err else 0)
    if not prov:
        print(RED + why + RST)
        return 1
    if not sys.stdin.isatty():
        items, err = list_items(prov)
        if err:
            print(err); return 1
        for it in items:
            print("#%-4s %-3s %-20s %s" % (it["id"], it["priority"] or "", cut(it["milestone"] or "", 20),
                                           it["title"]))
        return 0
    return Panel(prov, repo_slug()).run()


if __name__ == "__main__":
    sys.exit(main() or 0)
