"""phosphor mcp - the deck, read-only, for any assistant that speaks MCP.

    phosphor mcp        a Model Context Protocol server on stdin/stdout

An assistant starts it as a child process and asks over the pipe; nothing
listens on a port, and it ends when the assistant closes the pipe. Register
it once, e.g. `claude mcp add phosphor -- phosphor mcp`.

Its tools only read what's already on this machine: glance, fleet (from the
deck's own cache, no ssh), notes, workspaces, the deck's log, and what it
can do: the manual, the commands and the profile (secrets hidden). None of
them sends, restarts or writes anything, so there's no tool to ask for that.

One writes, and only a proposal (#131): propose_tab keeps a change to a
tab (tabmap's resize, split, close, put) in the cache, and the next Alt-r on
that tab opens with it. The profile and the live tab are the user's s.
"""
import io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Newest first; an older client gets its own version back, anything else ours.
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
KINDS = ("note", "idea", "decision", "todo", "summary", "done")
MAX_NOTES, MAX_LINES = 200, 400

def _int(v, default, top):
    try:
        return max(1, min(int(v), top))
    except (TypeError, ValueError):
        return default

def t_glance(a):
    import glance
    return glance.payload()

def t_fleet(a):
    import deckconf, fleet
    out = fleet.as_json(deckconf.fleet_hosts(deckconf.load()[0]))
    host = a.get("host")
    if host:
        if host not in out["hosts"]:
            raise ValueError("no host %r in the profile: %s" % (host, ", ".join(out["hosts"]) or "none"))
        out["hosts"] = {host: out["hosts"][host]}
    return out

def t_notes(a):
    import notes
    path = notes.archive_of(notes.PATH) if a.get("archive") else notes.PATH
    rows = notes.entries(path, tab=a.get("tab") or None,
                         project=None if a.get("project") is None else notes.clean_project(a["project"]))
    kind = a.get("kind")
    if kind:
        rows = [e for e in rows if e["kind"] == kind]
    q = (a.get("query") or "").lower()
    if q:
        rows = [e for e in rows if q in (e["title"] + "\n" + "\n".join(e["body"])).lower()]
    limit = _int(a.get("limit"), 20, MAX_NOTES)
    return {"total": len(rows), "notes": [
        {"when": e["when"], "kind": e["kind"], "by": e["by"], "tab": e["tab"] or None,
         "project": e["project"] or None,
         "title": e["title"], "body": "\n".join(e["body"])} for e in rows[:limit]]}

def t_workspaces(a):
    import workspace
    return workspace.as_json()

def t_logs(a):
    import dlog
    tool = (a.get("tool") or "").upper() or None
    n = _int(a.get("lines"), 100, MAX_LINES)
    if tool and os.path.exists(dlog.tracefile(tool)):
        lines = dlog.tail(dlog.tracefile(tool), n)
    elif tool:
        lines = dlog.tail_for(tool, n)
    else:
        lines = dlog.tail(dlog.LOG, n)
    return {"tool": tool, "lines": lines}

def t_home(a):
    import home
    return home.snapshot()

def _profile_tab(a, own=False):
    """(the tab's name, its profile entry) for a tool's tab argument."""
    import deckconf
    prof, path = deckconf.load()
    if prof is None:
        raise ValueError("the profile can't be read: %s" % (deckconf.ERR or path))
    name = (a.get("tab") or "").strip()
    tabs = deckconf.effective_tabs(prof)
    t = next((t for t in tabs if t.get("name") == name), None)
    if t is None:
        raise ValueError("no tab %r in the profile: %s" % (name, ", ".join(str(t.get("name")) for t in tabs)))
    if own and not any(x.get("name") == name and deckconf.is_real_tab(x) for x in prof.get("tabs", [])):
        src = deckconf.tabs_d_names().get(name, "tabs.d")
        raise ValueError("%s comes from %s, not the profile: Alt-r can't save it, so there's nothing to "
                         "propose; suggest an edit of that file instead" % (name, src.replace(os.path.expanduser("~"), "~", 1)))
    return name, t

def _mapped(a, own=False):
    import tabmap
    name, t = _profile_tab(a, own)
    specs, split = tabmap.shape(t)
    r = tabmap.apply_ops(tabmap.root(specs, split), a.get("ops") or [])
    return name, t, r

def t_tab_map(a):
    import tabmap
    name, t, r = _mapped(a)
    out = {"tab": name, **scrub(tabmap.outline(r))}
    if a.get("ops"):
        out["changes"] = tabmap.changes(tabmap.shape(t), tabmap.unroot(r, t.get("split")))
        out["note"] = "a preview: nothing was written. propose_tab with the same ops puts it in front of the user."
    return out

def t_propose_tab(a):
    import tabmap
    if not a.get("ops"):
        raise ValueError("ops: at least one change (resize, split, close, put)")
    name, t, r = _mapped(a, own=True)
    base = tabmap.shape(t)
    changes = tabmap.changes(base, tabmap.unroot(r, t.get("split")))
    if not changes:
        raise ValueError("those changes leave %s as it is: nothing to propose" % name)
    tabmap.propose(name, r, base, CLIENT.get("name"))
    return {"tab": name, "changes": changes, **scrub(tabmap.outline(r)),
            "proposed": "kept for the user, nothing else written: tell them to press Alt-r (EDIT on the bar) "
                        "in %s. The map opens with this proposal; s saves it into the profile and reloads "
                        "the tab, Esc twice or d drops it. A new proposal for %s replaces this one." % (name, name)}

MAX_TEXT = 8000          # one manual section, one tab entry: an answer's worth, not the manual

def capped(text, top=MAX_TEXT):
    return text if len(text) <= top else text[:top].rstrip() + "\n[... %d more characters]" % (len(text) - top)

def t_manual(a):
    import docs
    topic, section, q = (a.get("topic") or "").strip(), (a.get("section") or "").strip(), (a.get("query") or "").strip()
    pages = [n for n in docs.ORDER if os.path.exists(os.path.join(docs.MAN, n + ".md"))]
    what = docs.summaries()
    if topic:
        if topic not in pages:
            raise ValueError("no manual page %r: %s" % (topic, ", ".join(pages)))
        secs = docs.sections(topic)
        if not section:
            return {"topic": topic, "about": what.get(topic, ""), "sections": [h for h, _ in secs]}
        hit = next((t for h, t in secs if h == section), None) or \
              next((t for h, t in secs if section.lower() in h.lower()), None)
        if hit is None:
            raise ValueError("no section %r in %s: %s" % (section, topic, "; ".join(h for h, _ in secs)))
        return {"topic": topic, "section": section, "text": capped(hit)}
    if q:
        words, hits = q.lower().split(), []
        for n in pages:
            for h, t in docs.sections(n):
                low = (h + "\n" + t).lower()
                if all(w in low for w in words):
                    line = next((l.strip() for l in t.splitlines()[1:] if words[0] in l.lower()), "")
                    hits.append({"topic": n, "section": h, "line": line[:200]})
        return {"query": q, "total": len(hits), "matches": hits[:20]}
    return {"pages": [{"topic": n, "about": what.get(n, ""), "sections": [h for h, _ in docs.sections(n)]}
                      for n in pages]}

def t_commands(a):
    import cli
    db = json.load(open(os.path.join(cli.REPO, "share", "commands.json")))
    name = (a.get("name") or "").strip()
    if name:
        e = cli.get(name)
        if not e:
            raise ValueError("no command %r: phosphor help lists them" % name)
        return {"name": name, **e}
    return {"commands": [{"name": n, "category": e.get("category"), "summary": e.get("summary"),
                          "usage": e.get("usage"), "card": (e.get("card") or {}).get("kind")}
                         for n, e in db.items() if not n.startswith("_") and e.get("category")]}

# Keys and values that look like a credential never leave: the entry is
# shown, the secret part is "<hidden>".
SECRET_KEY = re.compile(r"(?i)(^|_)(token|secret|password|passwd|pass|apikey|api_key|credentials?|auth)$")
SECRET_VAL = re.compile(r"(?i)(bearer\s+|(?:token|password|secret|api_?key|auth)[=:]\s*)\S+"
                        r"|\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{32,}\b")

def scrub(v, key=""):
    """A profile value with whatever looks like a secret hidden."""
    if key and SECRET_KEY.search(key) and not (isinstance(v, str) and v.startswith("env:")):
        return "<hidden>"
    if isinstance(v, dict):
        return {k: scrub(x, k) for k, x in v.items() if k != "secrets"}
    if isinstance(v, list):
        return [scrub(x) for x in v]
    if isinstance(v, str):
        return SECRET_VAL.sub(lambda m: (m.group(1) or "") + "<hidden>", v)
    return v

def profile_tab(name, prof=None):
    """A tab's entry as the profile (or tabs.d) has it, scrubbed; None if none."""
    import deckconf
    if prof is None:
        prof = deckconf.load()[0] or {}
    t = next((t for t in deckconf.effective_tabs(prof) if t.get("name") == name), None)
    return None if t is None else scrub(t)

def t_profile(a):
    import deckconf
    prof, path = deckconf.load()
    if prof is None:
        raise ValueError("the profile can't be read: %s" % (deckconf.ERR or path))
    tab = (a.get("tab") or "").strip()
    names = [t.get("name") for t in deckconf.effective_tabs(prof)]
    if tab:
        got = profile_tab(tab, prof)
        if got is None:
            raise ValueError("no tab %r in the profile: %s" % (tab, ", ".join(map(str, names))))
        return {"tab": got}
    outline = {}
    for k, v in prof.items():
        if k == "secrets":
            continue
        if isinstance(v, dict):
            outline[k] = sorted(v)
        elif isinstance(v, list) and v and isinstance(v[0], dict):
            outline[k] = "%d entries" % len(v)
        else:
            outline[k] = "set"
    return {"path": "~/.config/phosphor/deck.toml", "tabs": names, "sections": outline,
            "how": "edit the profile, then phosphor apply (reloads only the tabs that changed, asks before a restart); the manual's profile page has every key"}

CLIENT = {}                # the assistant's name, from initialize: who a proposal says it's from

def _obj(props=None):
    return {"type": "object", "properties": props or {}, "additionalProperties": False}

SPEC = {"type": "object", "description": "what runs in the pane",
        "properties": {"cmd": {"type": "string"}, "args": {"type": "array", "items": {"type": "string"}},
                       "ssh": {"type": "string"}, "dash": {"type": "array", "items": {"type": "string"}},
                       "style": {"description": "with dash: buttons draws them as plain buttons in a row",
                                 "enum": ["cards", "buttons"]},
                       "cwd": {"type": "string"},
                       "size": {"description": "split only: \"40%\" or lines", "type": ["string", "integer"]}},
        "additionalProperties": False}
OPS = {"type": "array", "description": "changes in order", "items": {
    "type": "object", "required": ["op", "pane"], "additionalProperties": False,
    "properties": {"op": {"type": "string", "enum": ["resize", "split", "close", "put"]},
                   "pane": {"type": "string", "description": "its number on the map at this point, e.g. \"2\""},
                   "by": {"type": "integer", "description": "resize: steps, 1 bigger, -1 smaller"},
                   "way": {"type": "string", "enum": ["rows", "cols"], "description": "split: rows below, cols beside"},
                   "spec": SPEC}}}

TOOLS = {
    "glance": (t_glance, "The deck at a glance: a status light (green/amber/red/unknown), fleet "
               "problems, unread mentions, open todos and dirty workspaces.", _obj()),
    "fleet": (t_fleet, "Every fleet host's latest reading from the deck's own cache (no ssh): CPU, "
              "memory, disks, containers, failed units, pending reboot and updates, sensors. "
              "stale is true when the deck's fleet panel isn't polling.",
              _obj({"host": {"type": "string", "description": "only this host"}})),
    "notes": (t_notes, "The deck's shared notebook, newest first: what was done, decided and is "
              "left to do. total counts every match before the limit.",
              _obj({"kind": {"type": "string", "enum": list(KINDS)},
                    "tab": {"type": "string", "description": "only notes taken from this tab"},
                    "project": {"type": "string", "description": "only notes filed under this project (\"\" for the ones with none)"},
                    "query": {"type": "string", "description": "text in the title or body (any case)"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_NOTES, "default": 20},
                    "archive": {"type": "boolean", "description": "read the archive instead", "default": False}})),
    "workspaces": (t_workspaces, "The workspaces under the projects folder, each with its git state "
                   "(uncommitted changes, commits ahead/behind).", _obj()),
    "home": (t_home, "phosphor home's grid: the [home] layout line (tiles by comma, pages by |, "
             "name:WxH), the names it skipped, and each tile's place and what it shows: a card's "
             "value, why and line from its --json, or term@TAB's program, last line and activity. "
             "To change it, propose a new layout line for the user to save.", _obj()),
    "logs": (t_logs, "The end of the deck's own log (crashes, hangs, exits, restarts), or one tool's "
             "lines (its trace file when one is on). Holds no note text or host names.",
             _obj({"tool": {"type": "string", "description": "e.g. FLEET, PROM, NOTES"},
                   "lines": {"type": "integer", "minimum": 1, "maximum": MAX_LINES, "default": 100}})),
    "manual": (t_manual, "Phosphor's manual, the authority on what the deck can do and how. No arguments: "
               "its pages and their sections. query: the sections holding every word. topic and "
               "section: that section's text (a heading or part of one, e.g. topic profile, section [[tabs]]).",
               _obj({"topic": {"type": "string", "description": "a page, e.g. profile, commands, keys"},
                     "section": {"type": "string", "description": "a heading on that page"},
                     "query": {"type": "string", "description": "words to find across the manual"}})),
    "commands": (t_commands, "Every public phosphor command: its category, summary, usage and how it "
                 "shows in the deck as a card (sensor, toggle, button, shortcut or plumbing, none). "
                 "name: that command's whole entry (flags, note, card).",
                 _obj({"name": {"type": "string", "description": "a command, e.g. send"}})),
    "profile": (t_profile, "The user's profile (~/.config/phosphor/deck.toml), the deck's only source "
                "of truth. No arguments: its sections and keys (no values) and the tab names. tab: "
                "that tab's entry as written, anything secret-looking hidden. To change the deck, "
                "propose the profile lines for the user to edit.",
                _obj({"tab": {"type": "string", "description": "a tab's name, e.g. SYS"}})),
    "tab_map": (t_tab_map, "A profile tab as Alt-r's map has it: its panes in the order of their numbers "
                "(1-9, then letters), what runs in each, its size, and the map drawn as text. ops: "
                "what those changes would make, nothing written (see propose_tab).",
                _obj({"tab": {"type": "string", "description": "a tab's name, e.g. SYS"}, "ops": OPS})),
    "propose_tab": (t_propose_tab, "Propose a change to a tab, as the user would make it in Alt-r's map. "
                    "Writes only the proposal: the next Alt-r in that tab opens with it, and only the "
                    "user's s saves it into the profile. ops apply in order, each naming a pane by the "
                    "number it has at that point (tab_map shows them); one that can't apply fails the "
                    "lot, nothing kept. A pane spec is cmd (\"\" for a shell) with args, ssh, or dash "
                    "(card names; style \"buttons\" for a row of plain buttons); cwd optional.",
                    _obj({"tab": {"type": "string", "description": "a tab in the profile itself, e.g. SYS"},
                          "ops": OPS}), False),
}

def tool_list():
    return [{"name": n, "description": t[1], "inputSchema": t[2],
             "annotations": {"readOnlyHint": t[3] if len(t) > 3 else True,
                             "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}
            for n, t in TOOLS.items()]

def call(name, args):
    """A tools/call result. A tool that fails is a result with isError, so
    the assistant reads why; only an unknown name is a protocol error."""
    fn = TOOLS[name][0]
    try:
        data = fn(args if isinstance(args, dict) else {})
    except Exception as e:
        return {"isError": True, "content": [{"type": "text", "text": "%s: %s" % (type(e).__name__, e)}]}
    return {"content": [{"type": "text", "text": json.dumps(data, indent=2, ensure_ascii=False)}],
            "structuredContent": data}

def version():
    try:
        import version as v
        return open(os.path.join(v.REPO, "VERSION")).read().strip()
    except Exception:
        return "?"

def handle(msg):
    """One JSON-RPC message in, its reply out (None for a notification)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                "error": {"code": -32600, "message": "invalid request"}}
    method, mid, p = msg["method"], msg.get("id"), msg.get("params") or {}
    if "id" not in msg:
        return None                                   # notifications/initialized and the like
    def ok(result): return {"jsonrpc": "2.0", "id": mid, "result": result}
    def err(code, text): return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}
    if not isinstance(p, dict):
        return err(-32602, "params must be an object")
    if method == "initialize":
        who = (p.get("clientInfo") or {}).get("name") if isinstance(p.get("clientInfo"), dict) else None
        if isinstance(who, str) and who.strip():
            CLIENT["name"] = re.sub(r"[^\w .@-]", "", who)[:40] or None
        want = p.get("protocolVersion")
        return ok({"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "phosphor", "version": version()},
                   "instructions": "Phosphor Deck, read-only: glance, fleet, notes, workspaces, logs, "
                                   "and the manual, commands and profile for what it can do. "
                                   "Nothing here can send, restart or write; the one exception, "
                                   "propose_tab, only keeps a proposal the user saves or drops in "
                                   "Alt-r's map."})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": tool_list()})
    if method == "tools/call":
        if not isinstance(p.get("name"), str) or p["name"] not in TOOLS:
            return err(-32602, "unknown tool: %s" % p.get("name"))
        return ok(call(p["name"], p.get("arguments")))
    return err(-32601, "method not found: %s" % method)

def safe(msg):
    """handle(), but a message it chokes on is an error reply, never the
    end of the server: the next request still gets its answer."""
    try:
        return handle(msg)
    except Exception as e:
        mid = msg.get("id") if isinstance(msg, dict) else None
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": "%s: %s" % (type(e).__name__, e)}}

def serve(inp, out):
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            if isinstance(msg, list) and msg:         # a batch (2025-03-26 only, but cheap)
                reply = [r for r in map(safe, msg) if r is not None] or None
            else:
                reply = safe(msg if msg != [] else None)
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()

def main():
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__); return 0
    if sys.stdin.isatty():
        print(__doc__)
        print("It talks JSON-RPC over a pipe: an assistant starts it, not a terminal.")
        return 1
    # stdout is the protocol: anything a module prints goes to stderr instead
    out = io.TextIOWrapper(os.fdopen(os.dup(sys.stdout.fileno()), "wb"), encoding="utf-8")
    sys.stdout = sys.stderr
    inp = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    try:
        serve(inp, out)
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    return 0

if __name__ == "__main__":
    sys.exit(main() or 0)
