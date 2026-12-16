"""The profile's known keys, and what's wrong with one: a misspelled key
(`thme`), a key in the wrong table (`[tts] enable`), a value outside its
choices (`theme = "p1"`). TOML parses all of those fine and the deck
just ignores them, so gen and doctor say so instead.

The tables here follow doc/manual/profile.md (tests/profile-schema-check.py
keeps the two in step). Warnings only: an unknown key never stops gen."""
import difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BOOL = "true or false"

def _themes():
    import deck_setup
    return tuple(k for k, _ in deck_setup.THEMES)

# key -> None (anything), BOOL, or a tuple of the values it takes
DECK = {"session": None, "command": None, "theme": "themes", "mount_root": None,
        "projects": None, "mesh": ("auto", "tailscale", "headscale", "none"),
        "bar": ("tabs", "compact", "full"), "editor": None, "shell": None,
        "connect": ("ssh", "mosh"), "web": BOOL, "web_port": None,
        "graphs": ("braille", "blocks"), "face": None, "splash": BOOL, "away": BOOL,
        "demo": BOOL, "tour": BOOL,
        "version": None,                 # migrate.py checks it
        "declined": None}                # the offers said no to (migrate.py)
HOST = {"name": None, "role": ("brain", "work", "desktop", "storage", "node", "viewer"),
        "local": BOOL, "ssh": None, "user": None, "ip": None, "mount": None,
        "mounts": None, "fleet": BOOL, "checks": None, "actions": None}
CHECK = {"name": None, "url": None, "port": None, "host": None, "open": None}
ACTION = {"name": None, "run": None}
TAB = {"name": None, "split": ("rows", "cols"), "panes": None}
PANE = {"cmd": None, "args": None, "ssh": None, "reconnect": BOOL, "size": None,
        "cwd": None, "needs_size": BOOL, "alt": BOOL, "split": ("rows", "cols"),
        "panes": None, "dash": None, "style": ("cards", "buttons")}
TABLES = {
    "deck": DECK,
    "keys": {"edit": None, "new_tab": None, "note": None, "ask": None, "mic": None, "zoom": None, "leave": None,
             "controls": None, "tabs": None, "panes": None},
    "notes": {"folder": None, "require_project": BOOL},
    "mentions": {"prepare": None, "by": None, "prompt": None, "timeout": None},
    "prometheus": {"url": None, "interval": None, "gauges": None},
    "ci": {"interval": None, "pipelines": None},
    "tts": {"enabled": BOOL, "voice": None, "glados_path": None, "volume": None,
            "fleet_alerts": BOOL},
    "voice": {"enabled": BOOL, "model": None, "language": None, "max_seconds": None, "whisper": None},
    "push": {"enabled": BOOL, "url": None, "topic": None, "token": None,
             "priority": ("min", "low", "default", "high", "max"), "title": None,
             "open_web": BOOL, "clip": BOOL},
    "services": {"interval": None, "extra": None},
    "bar": {"enabled": BOOL},
    "home": {"layout": None},
    "glance": {"serve": ("lan", "tailnet", False), "port": None},
    "clipboard": {"sync": BOOL, "max_kb": None},
}
GAUGE = {"name": None, "type": ("gauge", "arc", "sparkline"), "query": None, "min": None,
         "max": None, "warn": None, "crit": None, "unit": None}
PIPELINE = {"name": None, "provider": ("github", "gitlab"), "repo": None, "branch": None,
            "token": None, "url": None}
TUNNEL = {"host": None, "config": None}
SCREEN = {"tabs": None, "land": None, "theme": "themes", "graphs": ("braille", "blocks"),
          "skip": None}
# [screens.web]: the face's own keys, its web-only tabs among them (#181)
WEB = {"tabs": None, "land": None, "theme": "themes", "crt": BOOL, "terminal_views": BOOL, "lab": BOOL, "extra": None}
SECTIONS = sorted(set(TABLES) | {"hosts", "tabs", "tunnels", "screens", "alerts"})


def _guess(key, known):
    m = difflib.get_close_matches(key, list(known), n=1, cutoff=0.6)
    return m[0] if m else None


def _val(v):
    """A value the way the profile writes it: "p1", not 'p1'."""
    return json.dumps(v, ensure_ascii=False, default=str)   # a TOML date too


def _table(where, t, known, out):
    """Unknown keys and bad values in one table: append (where, what)."""
    if not isinstance(t, dict):
        out.append((where, "should be a table")); return
    for k, v in t.items():
        if k not in known:
            g = _guess(k, known)
            out.append((where, "unknown key %s%s" % (k, ": %s?" % g if g else "")))
            continue
        spec = known[k]
        if spec == "themes":
            spec = _themes()
        if spec == BOOL and not isinstance(v, bool):
            out.append((where, "%s is %s, not %s" % (k, BOOL, _val(v))))
        elif isinstance(spec, tuple) and v not in spec:
            out.append((where, "%s = %s isn't one of %s" % (k, _val(v), ", ".join(x if isinstance(x, str) else _val(x) for x in spec))))


def _array(where, items, known, out, name_key="name"):
    if not isinstance(items, list):
        out.append(("[%s]" % where, "should be [[%s]] blocks" % where)); return
    for i, t in enumerate(items):
        label = t.get(name_key) if isinstance(t, dict) else None
        _table("[[%s]] %s" % (where, label or "#%d" % (i + 1)), t, known, out)


def _checks(where, checks, out):
    """[[hosts.checks]]: each a url (http or https) or a port (lib/checks.py)."""
    if not isinstance(checks, list):
        out.append((where, "checks should be [[hosts.checks]] blocks")); return
    for c in checks:
        _table(where, c, CHECK, out)
        if not isinstance(c, dict):
            continue
        what = c.get("name") or c.get("url") or c.get("port")
        url, port = c.get("url"), c.get("port")
        if (url is None) == (port is None):
            out.append((where, "check %s: a url or a port, one of them" % _val(what)))
        elif url is not None and not (isinstance(url, str) and url.startswith(("http://", "https://"))):
            out.append((where, "check %s: url starts with http:// or https://" % _val(what)))
        elif port is not None and (isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536):
            out.append((where, "check %s: port is a number, 1 to 65535" % _val(what)))
        if c.get("open") is not None and not (isinstance(c["open"], str) and c["open"].startswith(("http://", "https://"))):
            out.append((where, "check %s: open is the URL its tile opens, http:// or https://" % _val(what)))

def _actions(where, actions, out):
    """[[hosts.actions]]: each a name and a run, names not repeated (lib/upkeep.py)."""
    if not isinstance(actions, list):
        out.append((where, "actions should be [[hosts.actions]] blocks")); return
    seen = set()
    for a in actions:
        _table(where, a, ACTION, out)
        if not isinstance(a, dict):
            continue
        name, run = a.get("name"), a.get("run")
        if not (isinstance(name, str) and name.strip()):
            out.append((where, "action %s: a name, to pick it by" % _val(run))); continue
        if not (isinstance(run, str) and run.strip()):
            out.append((where, "action %s: run is the command line, as a string" % _val(name)))
        if name in seen:
            out.append((where, "action %s: two actions with that name" % _val(name)))
        seen.add(name)


def _panes(where, panes, out):
    if not isinstance(panes, list):
        out.append((where, "panes is a list of panes")); return
    import cli
    for p in panes:
        if isinstance(p, dict):
            _table(where, p, PANE, out)
            # a pane still running a phosphor command that went
            words = str(p.get("cmd") or "").split() + [str(a) for a in p.get("args") or []]
            if len(words) > 1 and os.path.basename(words[0]) == "phosphor":
                d = cli.removed_cmd(words[1])
                if d:
                    out.append((where, "phosphor " + cli.removed(d)))
            if "dash" in p:
                d = p["dash"]
                if not isinstance(d, list) or not all(isinstance(n, str) for n in d):
                    out.append((where, 'dash is a list of command names, like ["usage", "ci"]'))
                else:
                    import dash
                    for n in dash.unknown(d):
                        out.append((where, "dash: %s has no card (+ in a dashboard shows them all)" % n))
            if "panes" in p:
                _panes(where, p["panes"], out)


def _alerts(val, hosts, out):
    """[alerts] and [alerts.HOST]: a metric's [warn, bad], for a host the profile has."""
    import limits
    if not isinstance(val, dict):
        out.append(("[alerts]", "should be a table")); return
    def metrics(where, t):
        for k, v in t.items():
            if k not in limits.DEFAULTS:
                g = _guess(k, limits.DEFAULTS)
                out.append((where, "unknown key %s%s" % (k, ": %s?" % g if g else "")))
            elif limits.problem(k, v):
                out.append((where, "%s = %s %s" % (k, _val(v), limits.problem(k, v))))
    metrics("[alerts]", {k: v for k, v in val.items() if not isinstance(v, dict)})
    for host, t in val.items():
        if isinstance(t, dict):
            if host not in hosts:
                g = _guess(host, [h for h in hosts if h])
                out.append(("[alerts.%s]" % host, "no such host in [[hosts]]%s" % (": %s?" % g if g else "")))
            metrics("[alerts.%s]" % host, t)


def tabs(where, items, out, label="[[tabs]]"):
    _array(where, items, TAB, out)
    for t in items if isinstance(items, list) else []:
        if isinstance(t, dict) and "panes" in t:
            _panes("%s %s" % (label, t.get("name", "?")), t["panes"], out)


def problems(prof):
    """What gen and doctor warn about: [(where, what's wrong)], where is
    the table ("[deck]", "[[hosts]] nimbus", "[[tabs]] SYS", "[screens.phone]")."""
    out = []
    for sec, val in (prof or {}).items():
        if not isinstance(val, (dict, list)):
            # a key above every [table] header: TOML puts it nowhere useful
            home = [(g, t) for t, known in TABLES.items()
                    for g in [_guess(sec, known)] if g]
            out.append(("profile", "%s is above every [table]%s" % (
                sec, ": %s in [%s]?" % home[0] if home else "")))
        elif sec not in SECTIONS:
            g = _guess(sec, SECTIONS)
            out.append(("[%s]" % sec, "unknown table%s" % (": [%s]?" % g if g else "")))
        elif sec == "hosts":
            _array("hosts", val, HOST, out)
            for h in val if isinstance(val, list) else ():
                # the name goes into unit names, an rclone remote and an
                # unquoted ExecStart (lib/gen.py's UNIT): a space splits it
                if isinstance(h, dict) and isinstance(h.get("name"), str) \
                        and not re.fullmatch(r"[A-Za-z0-9._-]+", h["name"]):
                    out.append(("[[hosts]] %s" % h["name"], "name: letters, digits, '.', '-' and '_' only"))
                if isinstance(h, dict) and "checks" in h:
                    _checks("[[hosts]] %s" % h.get("name", "?"), h["checks"], out)
                if isinstance(h, dict) and "actions" in h:
                    _actions("[[hosts]] %s" % h.get("name", "?"), h["actions"], out)
        elif sec == "tabs":
            tabs("tabs", val, out)
        elif sec == "tunnels":
            _array("tunnels", val, TUNNEL, out, "host")
        elif sec == "alerts":
            _alerts(val, [h.get("name") for h in prof.get("hosts", []) if isinstance(h, dict)]
                    if isinstance(prof.get("hosts"), list) else [], out)
        elif sec == "screens":
            if isinstance(val, dict):        # its shape is kinds.problems()'s
                for k, v in val.items():
                    if isinstance(v, dict) and k == "web":
                        _table("[screens.web]", {x: y for x, y in v.items() if x != "extra"}, WEB, out)
                        if "extra" in v:
                            tabs("screens.web.extra", v["extra"], out, "[[screens.web.extra]]")
                    elif isinstance(v, dict):
                        _table("[screens.%s]" % k, v, SCREEN, out)
        else:
            _table("[%s]" % sec, val, TABLES[sec], out)
            if sec == "prometheus" and isinstance(val, dict) and "gauges" in val:
                _array("prometheus.gauges", val["gauges"], GAUGE, out)
            if sec == "ci" and isinstance(val, dict) and "pipelines" in val:
                _array("ci.pipelines", val["pipelines"], PIPELINE, out)
    import cli                   # still read, but on its way out (doc/manual/api.md)
    for d in cli.deprecations("key"):
        t = (prof or {}).get(d["table"])
        if isinstance(t, dict) and d["name"] in t:
            out.append(("[%s]" % d["table"], cli.warning(d)))
    for d in cli.removals("key"):  # already gone: say what replaced it, not "unknown"
        t = (prof or {}).get(d["table"])
        if isinstance(t, dict) and d["name"] in t:
            where, unknown = "[%s]" % d["table"], "unknown key " + d["name"]
            out = [(w, what) for w, what in out
                   if not (w == where and (what == unknown or what.startswith(unknown + ":")))]
            out.append((where, cli.removed(d)))
    return out


def tabs_d_problems():
    """The same for every tabs.d file: [(file name, what's wrong)]."""
    import deckconf
    out, seen = [], {}
    for t, src in deckconf.tabs_d():
        seen.setdefault(src, []).append(t)
    for src, items in seen.items():
        got = []
        tabs("tabs", items, got)
        out += [("tabs.d/" + os.path.basename(src), "%s: %s" % (w, what)) for w, what in got]
    return out
