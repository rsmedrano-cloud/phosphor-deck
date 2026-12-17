"""Workspaces in the web face (#188): see every one, open a new idea as a
web tab, look at one on a single screen, close it with its note.

The same folders and rules as `phosphor workspace` (lib/workspace.py):
[deck] projects/NAME with its NOTES.md, files that are never overwritten,
the trash instead of a delete. A workspace made here gets a web-only tab
([[screens.web.extra]], #181) until it's sent down to the terminal deck.

    listing(prof, tabs)  every workspace, its git state and where its tab is
    of_tab(tab, prof)    the workspace a profile tab works in, or None
    screen(name, prof)   one workspace: git, BRIEF.md, its NOTES.md, the
                         notebook's notes filed under it and their issues
    new(m, prof)         folder (as --folder-only writes it) + a web-only tab
    open_(name, prof)    a web-only tab for a workspace that has no tab
    close(name, note)    a done note under its project, then its tab out of
                         the profile and its folder into the trash
"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deckconf, notes, webnotes, workspace

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
PARTS_MOST = 4           # names in "two"'s parts the form may send (two are used)
BRIEF_MOST = webnotes.TEXT_MOST
FILES_MOST = 40          # changed files a screen lists
LINES_MOST = 80          # BRIEF.md lines a screen sends
NOTES_MOST = 30          # entries of a notebook a screen sends


def base_of(name, prof=None):
    return os.path.join(workspace.root(prof), name)


def leaves(panes):
    for p in panes if isinstance(panes, list) else []:
        if isinstance(p, dict) and "panes" in p:
            yield from leaves(p["panes"])
        elif isinstance(p, dict):
            yield p


def of_tab(tab, prof, names=None):
    """The workspace a profile tab works in: one of its panes' folders is
    a workspace's own, or inside it. None for any other tab."""
    r = os.path.realpath(workspace.root(prof))
    names = workspace.names() if names is None else names
    for p in leaves((tab or {}).get("panes")):
        cwd = p.get("cwd")
        if not isinstance(cwd, str) or not cwd:
            continue
        c = os.path.realpath(os.path.expanduser(cwd))
        if c.startswith(r + os.sep):
            first = c[len(r) + 1:].split(os.sep)[0]
            if first in names:
                return first
    return None


def tabs_of(prof, names=None):
    """{workspace: (tab name, "deck" or "web")}: the first tab of each."""
    import webtabs
    names = workspace.names() if names is None else names
    out = {}
    for where, ts in (("deck", deckconf.effective_tabs(prof or {})), ("web", webtabs.listing(prof))):
        for t in ts:
            w = of_tab(t, prof, names)
            if w and w not in out and isinstance(t.get("name"), str):
                out[w] = (t["name"], where)
    return out


def git_of(base):
    st = workspace.git_status(base)
    return None if st is None else dict(zip(("dirty", "ahead", "behind"), st))


def first_line(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip().lstrip("#").strip()
                if line:
                    return line[:120]
    except OSError:
        pass
    return ""


def listing(prof):
    """Every workspace, newest change first, and what a new one may be."""
    names = workspace.names()
    where = tabs_of(prof, names)
    out = []
    for n in names:
        b = base_of(n, prof)
        try:
            when = int(os.path.getmtime(os.path.join(b, "NOTES.md")))
        except OSError:
            when = 0
        t = where.get(n)
        out.append({"name": n, "path": workspace.tilde(b), "git": git_of(b),
                    "tab": t[0] if t else None, "where": t[1] if t else None,
                    "brief": first_line(os.path.join(b, "BRIEF.md")), "changed": when})
    out.sort(key=lambda w: -w["changed"])
    return {"root": workspace.tilde(workspace.root(prof)), "workspaces": out,
            "assistants": workspace.installed(), "shapes": [s for s, _ in workspace.SHAPES]}


def git_detail(base):
    """Branch, the changed files (status --short) and the commits not pushed."""
    def sh(*a):
        try:
            return subprocess.run(["git", "-C", base] + list(a), capture_output=True,
                                  text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""
    if not os.path.isdir(os.path.join(base, ".git")):
        return None
    files = [l for l in sh("status", "--short").splitlines() if l.strip()]
    up = sh("rev-parse", "--abbrev-ref", "@{u}").strip()
    st = workspace.git_status(base) or (False, 0, 0)
    return {"branch": sh("rev-parse", "--abbrev-ref", "HEAD").strip(), "upstream": up or None,
            "dirty": st[0], "ahead": st[1], "behind": st[2],
            "files": files[:FILES_MOST], "more": max(0, len(files) - FILES_MOST),
            "unpushed": [l for l in sh("log", "--oneline", "-n", "20", "@{u}..HEAD").splitlines()] if up else [],
            "last": sh("log", "-1", "--format=%h %s · %cr").strip()}


def screen(name, prof):
    """One workspace on one screen, or None if there's no such workspace."""
    if name not in workspace.names():
        return None
    b = base_of(name, prof)
    try:
        with open(os.path.join(b, "BRIEF.md"), encoding="utf-8", errors="replace") as f:
            brief = f.read().splitlines()
    except OSError:
        brief = None
    book = webnotes.query({}, NOTES_MOST, path=os.path.join(b, "NOTES.md"))
    mine = webnotes.query({"project": name}, NOTES_MOST)
    issues, seen = [], set()
    for e in mine["notes"]:
        i = e.get("issue")
        if i and i["n"] not in seen:
            seen.add(i["n"])
            issues.append(dict(i, title=e["title"], kind=e["kind"], when=e["when"]))
    t = tabs_of(prof).get(name)
    return {"name": name, "path": workspace.tilde(b), "git": git_detail(b),
            "brief": brief[:LINES_MOST] if brief is not None else None,
            "brief_more": max(0, len(brief) - LINES_MOST) if brief else 0,
            "notebook": {"notes": book["notes"], "total": book["total"]},
            "journal": {"notes": mine["notes"], "found": mine["found"]},
            "issues": issues, "tab": t[0] if t else None, "where": t[1] if t else None}


# ── making one, opening one, closing one ──────────────────────
def names_taken(prof):
    import webtabs
    names = {t.get("name") for t in deckconf.effective_tabs(prof or {})}
    names |= {t.get("name") for t in webtabs.listing(prof)}
    w = ((prof or {}).get("screens") or {}).get("web") or {}
    if isinstance(w, dict):
        names |= {t.get("name") for t in (w.get("extra") or []) if isinstance(t, dict)}
    return {n for n in names if isinstance(n, str)}


def add_tab(spec, p=None):
    """The workspace's tab as a web-only tab (deck.toml.bak first). None, or why not."""
    import webtabs
    p = p or deckconf.path()
    if deckconf.example() or not os.path.exists(p):
        return "there's no profile yet: phosphor init"
    text = open(p).read()
    name = spec["name"]
    import keep                                # the CLI's block, under the face's header: sent down as it is
    blk = "[[screens.web.extra]]" + keep.block(name, spec["panes"], spec.get("split"))[len("[[tabs]]"):]
    text2 = text.rstrip("\n") + "\n\n" + blk
    return deckconf.write_profile(text2, lambda pr: any(t.get("name") == name for t in webtabs.listing(pr)),
                                  expect=text, p=p)


def _clean_name(raw):
    return workspace.slug(raw or "") if isinstance(raw, str) else ""


def new(m, prof):
    """A new workspace from the face's form: {name, shape, parts, assistant,
    brief}. (True, {"name", "tab"}) or (False, why)."""
    name = _clean_name(m.get("name"))
    if not NAME.match(name or ""):
        return False, "a name: letters, digits and dashes"
    shape = m.get("shape") or "one"
    if shape not in [s for s, _ in workspace.SHAPES]:
        return False, "a shape: " + ", ".join(s for s, _ in workspace.SHAPES)
    parts = []
    if shape == "two":
        raw = m.get("parts") or ["frontend", "backend"]
        if isinstance(raw, str):
            raw = raw.split()
        if not isinstance(raw, list) or len(raw) > PARTS_MOST:
            return False, "two parts' names"
        parts = [workspace.slug(str(x)) for x in raw][:2]
        if len(parts) != 2 or not all(NAME.match(x or "") for x in parts) or parts[0] == parts[1]:
            return False, "two different parts' names: letters, digits and dashes"
    have = workspace.installed()
    a = m.get("assistant") or (have[0] if have else "")
    if a not in workspace.FIRST:
        return False, "an assistant: " + ", ".join(workspace.FIRST)
    if a not in have:
        return False, "%s isn't installed on the brain" % a
    brief = m.get("brief")
    if brief is not None and not isinstance(brief, str):
        return False, "a brief is text"
    brief = brief.replace("\r\n", "\n").strip() if brief else None
    if brief and len(brief) > BRIEF_MOST:
        return False, "the brief is too long (%d characters at most)" % BRIEF_MOST
    if prof is None:
        return False, "the profile doesn't parse: fix it first"
    if name in workspace.names():
        return False, "%s is a workspace already: open it" % name
    b = base_of(name, prof)
    if os.path.exists(b) and (not os.path.isdir(b) or os.listdir(b)):
        return False, "%s exists and isn't empty: make it from a terminal (phosphor workspace new)" % workspace.tilde(b)
    tab = name.upper()
    if tab in names_taken(prof):
        return False, "a tab named %s exists: pick another name" % tab
    workspace.write_files(b, workspace.plan(name, b, shape, parts, a, brief or None))
    why = add_tab(workspace.tab_spec(name, b, shape, parts, a))
    if why:
        return False, "the folder is made (%s); its tab isn't: %s" % (workspace.tilde(b), why)
    return True, {"name": name, "tab": tab}


def guess(base):
    """(shape, parts, assistant) of a workspace from its folder: two parts
    when two folders hold an AGENTS.md; the assistant whose own file is
    there, else the first installed."""
    parts = sorted(d for d in os.listdir(base)
                   if not d.startswith(".") and os.path.isfile(os.path.join(base, d, "AGENTS.md")))
    have = workspace.installed()
    a = next((x for x, f in workspace.CONTEXT.items() if x in have and
              any(os.path.isfile(os.path.join(base, s, f)) for s in [""] + parts)), None)
    a = a or (have[0] if have else None)
    return ("two", parts[:2], a) if len(parts) >= 2 else ("one", [], a)


def open_(name, prof):
    """A web-only tab for a workspace with no tab anywhere. (True, its tab) or (False, why)."""
    if prof is None:
        return False, "the profile doesn't parse: fix it first"
    if name not in workspace.names():
        return False, "%s isn't a workspace" % name
    t = tabs_of(prof).get(name)
    if t:
        return True, t[0]
    b = base_of(name, prof)
    shape, parts, a = guess(b)
    if not a:
        return False, "no assistant installed on the brain"
    tab = name.upper()
    if tab in names_taken(prof):
        return False, "a tab named %s exists that isn't this workspace" % tab
    why = add_tab(workspace.tab_spec(name, b, shape, parts, a))
    return (False, why) if why else (True, tab)


def drop_web(name, p=None):
    """A web-only tab's block out of the profile (deck.toml.bak first). None, or why not."""
    import webtabs
    p = p or deckconf.path()
    text = open(p).read()
    hit = [s for s in deckconf.spans(text, "[[screens.web.extra]]") if s[0] == name]
    if not hit:
        return "no web-only tab named %s" % name
    _, i, end = hit[0]
    lines = text.split("\n")
    while i > 0 and not lines[i - 1].strip():
        i -= 1                                  # and the blank line before it
    text2 = "\n".join(lines[:i] + lines[end:])
    return deckconf.write_profile(text2, lambda pr: not any(t.get("name") == name for t in webtabs.listing(pr)),
                                  expect=text, p=p)


def journal(name, m, by=None):
    """A note from the face into the workspace's own NOTES.md: (ok, said)."""
    if name not in workspace.names():
        return False, "%s isn't a workspace" % name
    return webnotes.write(dict(m, project=""), by=by, path=os.path.join(base_of(name), "NOTES.md"))


def close(name, m, prof, by=None, ended=None):
    """CLOSE in the face: a done note filed under the workspace (the text
    the face sends, its first line the title), then its web-only tab out of
    the profile, then workspace.remove (its terminal tab out of the profile,
    the folder into the trash). (ok, {"said", "deck"}) or (False, why):
    deck is True when the terminal deck's profile changed (apply closes it)."""
    if prof is None:
        return False, "the profile doesn't parse: fix it first"
    if name not in workspace.names():
        return False, "%s isn't a workspace" % name
    text = m.get("text")
    if not isinstance(text, str) or not text.strip():
        text = "%s closed" % name
    ok, said = webnotes.write({"kind": "done", "project": name, "text": text}, by=by)
    if not ok:
        return False, said
    t = tabs_of(prof).get(name)
    if t and t[1] == "web":
        why = drop_web(t[0])
        if why:
            return False, "the note is written; its web tab: " + why
        if ended:
            ended()                             # its session ends before its folder moves
    had = any(x.get("name") == name.upper() for x in (prof or {}).get("tabs", []))
    if t and t[1] == "deck" and t[0] != name.upper() and any(x.get("name") == t[0] for x in (prof or {}).get("tabs", [])):
        import tabs                             # a terminal tab of it by another name: workspace.remove knows only NAME
        why = tabs.forget(t[0])
        if why:
            return False, "the note is written; its tab %s: %s" % (t[0], why)
        had = True
    ok, what = workspace.remove(name)
    if not ok:
        return False, "the note is written; " + what
    return True, {"said": what, "deck": had}
