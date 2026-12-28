"""phosphor web serve - the web face: the deck's tabs in a browser (#145).

`phosphor web on` runs it (the user unit phosphor-web.service) on
127.0.0.1:8083 and points `tailscale serve` at it: tailnet only, never
funnel. It draws the deck at web quality; what it changes is what you type
into a pane it shows (#147), a file you send it (#162), a DECK action or a
fleet host's (#148, #184) you start and confirm.

    /                      the face (share/web), a page that holds no data
    /face/*                its script, style, manifest and icon
    /face/api/state        the deck as JSON: tabs, SYS's cards, the notebook
    /face/api/events       the same, pushed again when it changes (SSE)
    /face/api/pane/ID      what one pane shows, line by line (SSE)
    /face/api/history      the fleet's last 24 hours, for sparklines (#185)
    /face/api/files, preview, file, text, upload, files/change
                           a file manager's folder (#162): read with any
                           login; an upload, a trash, rename, move or a
                           text saved (#170) with one that may type
    /face/api/fleet/menu, fleet/run, containers/act
                           a host's hands (#184): upkeep, ssh or a container's
                           logs in a run; a container restarted, stopped or
                           started, with a login that may type
    /face/api/notes, notes/export
                           the notebook (#156): filtered with any login, as
                           Markdown, a note written with a login that may type
    /face/api/workspaces, workspace/NAME
                           the workspaces (#188): every one and one on a
                           screen with any login; new, open, close, a line
                           in its NOTES.md with a login that may type
    /face/api/agent, say, attach
                           the assistant in a pane (#183): what and where it
                           is, a message for it, a file into its inbox/
    anything else          zellij's web client, proxied unchanged (websockets
                           too): the live terminal at /SESSION, its login

There is no second login: the face's form posts to zellij's /command/login
with Remember me on, and the API answers a browser whose zellij cookie
zellij's /session-list accepts. Same tokens, same four weeks through
restarts, and `phosphor web revoke NAME` locks that device out of both.
Typing takes a full login: a read-only token (`phosphor web token --read-only`)
watches, and so does any login the face can't tell apart (fail closed).

A pane is shown by reading what zellij keeps of it (dump-screen, once a
second): the face never starts a copy of a pane's program. A tab is drawn by
its kind (apply.py's rule): one with a deck card tool natively from the
cards' --json, `phosphor notes` as the notebook, anything else as its
panes' text. Typing goes to the pane by its id (`write-chars`/`send-keys
-p`): no screen's client moves, no tab changes focus.

    phosphor web serve [--port N] [--upstream N] [--session NAME]
"""
import hashlib, http.client, json, os, re, secrets, select, socket, sqlite3, subprocess, sys, tempfile, threading, time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import REPO, PALETTES, ALIASES
import deckconf, fileview, latview, proc, webrun

PORT = 8083                       # the face; tailscale serve points here
UPSTREAM = 8082                   # zellij's web client (lib/web.py's LOCAL)
UNIT = "phosphor-web.service"
WEB = os.path.join(REPO, "share", "web")
try:                                         # the code this face runs, for the boot's line (#186)
    VERSION = open(os.path.join(REPO, "VERSION")).read().strip()
except OSError:
    VERSION = ""
FILES = {"/": "index.html", "/face/face.js": "face.js", "/face/face.css": "face.css",
         "/face/manifest.webmanifest": "manifest.webmanifest", "/face/icon.svg": "icon.svg", "/face/sw.js": "sw.js",
         "/face/vt323-latin.woff2": "vt323-latin.woff2", "/face/vt323-latin-ext.woff2": "vt323-latin-ext.woff2"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".webmanifest": "application/manifest+json",
         ".woff2": "font/woff2",
         ".svg": "image/svg+xml"}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
       "trailer", "transfer-encoding", "upgrade", "content-length"}
PROXY_MAX = 1 << 20               # bytes a request zellij's web gets through the face may carry
GATE_TTL = 30                     # seconds a cookie zellij accepted is believed
TICK = 3                          # seconds between looks at the deck
LAST_EVERY = 10                   # seconds between each tab's last line
PANEL_EVERY = 15                  # seconds between looks at the DECK's own state
IDLE = 60                         # no browser for this long: stop looking
MAX_PANES = 8                     # pane streams at once
PANE_EVERY = 1.0                  # seconds between looks at a streamed pane
PANE_HOT = 0.25                   # ...and right after a key, for a moment
# what the face may type: printable text, and these keys (zellij's names)
# what a keyboard sends a terminal (#151): still a fixed list, never a raw byte
KEYS = (("Enter", "Esc", "Tab", "Shift Tab", "Backspace", "Delete", "Insert", "Up", "Down", "Left", "Right",
         "Home", "End", "PageUp", "PageDown", "Ctrl Left", "Ctrl Right")
        + tuple("F%d" % n for n in range(1, 13))
        + tuple("Ctrl " + c for c in "abcdefghijklmnopqrstuvwxyz")
        + tuple("Alt " + c for c in "abcdefghijklmnopqrstuvwxyz"))
TEXT_MAX = 4096
SAY_MAX = 16000                   # a message for an agent, in characters (#183)
INBOX = "inbox"                   # where a file for an agent lands, in its folder (#183)
ASK_SECS = 300                    # an ASK from the face waits this long for its answer (#148)
VOICE_MAX = 16 * 1024 * 1024      # a MIC recording, at most (the browser's opus: minutes)
CONFIRM = {"r": "restart the deck? every screen comes back by itself",
           "u": "update Phosphor now? the deck restarts and every screen comes back"}   # asked by the face first (#148)
# deck tools drawn natively: those with a card, and the dashboards built of them
DASH = {"panel", "dash", "home", "glance", "adjutant"}
CARDS = ("fleet", "services", "ci", "screens", "usage", "web")
# viewers the face draws from data of its own instead of streaming their pane
DRAWS = {"btop": "system", "htop": "system", "top": "system", "glances": "system",
         "btm": "system", "bottom": "system",           # btop's place (#159)
         "ctop": "containers", "lazydocker": "containers", "oxker": "containers",   # ctop's (#160)
         **{p: "latency" for p in latview.PROGS},                                   # gping's (#161)
         **{f: "files" for f in fileview.PROGS}}                                     # yazi's (#162)
MARKS = re.compile(r"(\s+(✎|●\d*))+\s*$")


def unit(prof=None):
    """The user service that keeps the face up; gen writes it with web = true."""
    import shlex
    return """[Unit]
Description=Phosphor web face - the deck's tabs in a browser (tailnet only, zellij's login)
After=network-online.target

[Service]
Type=simple
ExecStart=%s %s web serve --port %d
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
""" % (shlex.quote(sys.executable), shlex.quote(os.path.join(REPO, "phosphor")), PORT)


def look(prof):
    """[screens.web]: which tabs, the one to land on, the theme, the CRT layer."""
    w = ((prof or {}).get("screens") or {}).get("web") or {}
    w = w if isinstance(w, dict) else {}
    name = w.get("theme") or ((prof or {}).get("deck") or {}).get("theme") or "p31"
    name = ALIASES.get(name, name)
    name = name if name in PALETTES else "p31"
    crt = w.get("crt", True) is not False and name != "paper"
    return {"theme": name, "palette": {k: "#%02x%02x%02x" % v for k, v in PALETTES[name].items()},
            "crt": crt, "tabs": [t for t in (w.get("tabs") or []) if isinstance(t, str)],
            "land": w.get("land") if isinstance(w.get("land"), str) else None,
            "lab": w.get("lab", True) is not False,         # the lab's front page, first in the rail (#182)
            # a viewer with no data of its own: a read-only terminal through zellij, or left out (#158)
            "views": w.get("terminal_views", True) is not False}


# ── the login: zellij's own ────────────────────────────────────
def tokens_db():
    """zellij's login store: its data dir (directories' ProjectDirs)."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    for p in (os.path.join(base, "zellij", "tokens.db"),
              os.path.expanduser("~/Library/Application Support/org.Zellij-Contributors.Zellij/tokens.db")):
        if os.path.isfile(p):
            return p
    return None


def watches_only(tok, db=None):
    """Whether the login behind a session cookie is a read-only token:
    zellij keeps sha256(cookie) -> sha256(token) -> read_only. True when it
    can't be told (no store, no row, a store it can't read): a doubt types
    nothing."""
    db = db or tokens_db()
    if not db:
        return True
    try:
        c = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(db), uri=True, timeout=2)
        try:
            row = c.execute("SELECT t.read_only FROM session_tokens s JOIN tokens t"
                            " ON t.token_hash = s.auth_token_hash WHERE s.session_token_hash = ?",
                            (hashlib.sha256(tok.encode()).hexdigest(),)).fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return True
    return row is None or bool(row[0])


def cookie_token(cookie):
    m = re.search(r"(?:^|;\s*)session_token=([^;\s]+)", cookie or "")
    return m.group(1) if m else None


class Gate:
    def __init__(self, upstream, ttl=GATE_TTL):
        self.upstream, self.ttl, self.seen, self.lock = upstream, ttl, {}, threading.Lock()

    def types(self, cookie):
        """A login that may type: zellij takes it, and it isn't read-only."""
        return self.ok(cookie) and not watches_only(cookie_token(cookie))

    def ok(self, cookie):
        return self.ask(cookie) is True

    def revoked(self, cookie):
        """For a stream already open (#203): True only once zellij says no
        (`phosphor web revoke`, or the login expired), never because it was
        too busy to answer."""
        return self.ask(cookie) is False

    def ask(self, cookie):
        """True or False as zellij says (kept ttl seconds), None if it
        doesn't answer."""
        tok, now = cookie_token(cookie), time.time()
        if not tok:
            return False
        with self.lock:
            hit = self.seen.get(tok)
        if hit and now - hit[1] < self.ttl:
            return hit[0]
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.upstream, timeout=5)
            c.request("GET", "/session-list", headers={"Cookie": "session_token=" + tok})
            r = c.getresponse(); r.read(); c.close()
            ok = r.status == 200
        except OSError:
            return None                          # zellij isn't answering: no way to tell, nothing kept
        with self.lock:
            if len(self.seen) > 256:
                self.seen.clear()
            self.seen[tok] = (ok, now)
        return ok


# ── what the deck shows ────────────────────────────────────────
def bare(name):
    """A tab's name without the marks the deck adds (" ✎", " ●3")."""
    return MARKS.sub("", name or "").strip()

def state_of(x):
    """ok / warn / bad / idle, from the words a command uses."""
    s = str(x or "").lower()
    if re.search(r"\b(down|fail\w*|error\w*|dead|crit\w*|bad|stale|missing|broken)\b", s):
        return "bad"
    if re.search(r"\b(warn\w*|pending|reboot|updates?|degraded|retry\w*|unknown)\b", s):
        return "warn"
    if re.search(r"\b(up|ok|active|success\w*|pass\w*|green|running|online|attached|on)\b", s):
        return "ok"
    return "idle"

def rows_of(name, v, n=8):
    """A card's state as at most n rows: {name, note, st} (card.item's words)."""
    import card
    # fleet: a host not polled yet is null, a row of its own (#178), never
    # the whole fleet gone
    if isinstance(v, list):
        items = [card.item(x) for x in v]
    elif isinstance(v, dict) and v and all(isinstance(x, dict) or (x is None and name == "fleet")
                                           for x in v.values()):
        items = [card.item(x, k) if x is not None else (k, None) for k, x in v.items()]
    else:
        return []
    out = []
    for (what, how), x in zip(items, list(v.values()) if isinstance(v, dict) else v):
        if not what:
            continue
        if how is None:
            out.append({"name": what, "note": "no reading yet", "st": "idle"})
            continue
        r = {"name": what, "note": how, "st": state_of(how)}
        if name == "fleet" and isinstance(x, dict):
            r.update(host_of(x, how))
        elif name == "usage" and isinstance(x, dict):
            r.update(plan_of(x))
        out.append(r)
    return out[:n]

def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def host_of(x, how=""):
    """A fleet row as `phosphor fleet` draws its card: CPU and memory bars,
    load, uptime, every disk, containers, GPU and what wants a look (#153)."""
    r = {"st": "ok" if x.get("ok", True) else "bad"}
    if not x.get("ok", True):
        r["note"] = str(x.get("error") or how or "down")
        return r
    if num(x.get("cpu")) is not None:
        r["pct"] = int(x["cpu"])
    m = x.get("memory") or {}
    if num(m.get("total_mb")) and num(m.get("used_mb")) is not None:
        r["mem"] = 100 * int(m["used_mb"]) // int(m["total_mb"])
    load = [v for v in (x.get("load") or []) if num(v) is not None]
    if load:
        r["load"] = " ".join("%.2f" % v for v in load[:3])
    if x.get("uptime"):
        r["up"] = str(x["uptime"])
    r["disks"] = [{"mount": str(d.get("mount")), "pct": num(d.get("pct")), "size": str(d.get("size") or "")}
                  for d in x.get("disks") or [] if isinstance(d, dict) and d.get("mount")]
    c = x.get("containers") or {}
    if num(c.get("running")) is not None:
        r["ctr"] = "%s · %d up" % (c.get("engine") or "containers", c["running"]) \
            + (" · %d exited" % c["exited"] if num(c.get("exited")) else "")
    gs = [g for g in x.get("gpus") or [] if isinstance(g, dict) and num(g.get("util")) is not None]
    if gs:              # a GPU with no reading is a driver's error message, not a GPU
        r["gpu"] = ", ".join("%s %d%%" % (str(g.get("name") or "gpu")[:24], g["util"]) for g in gs)
    flags, warn = [], any((d["pct"] or 0) >= 90 for d in r["disks"])
    if num(x.get("failed_units")):
        warn = True
        flags.append("%d failed: %s" % (x["failed_units"], ", ".join(map(str, (x.get("failed_names") or [])[:3]))))
    u = x.get("updates") or {}
    if num(u.get("pending")):
        flags.append("%d updates" % u["pending"] + (" (%d security)" % u["security"] if num(u.get("security")) else ""))
    if x.get("reboot"):
        flags.append("reboot pending")
    sm = x.get("smart") or {}
    if num(sm.get("failing")):
        warn = True
        flags.append("SMART: %d failing" % sm["failing"])
    b = x.get("battery") or {}
    if num(b.get("pct")) is not None:
        flags.append("battery %d%%" % b["pct"] + (" " + str(b["status"]).lower() if b.get("status") else ""))
    if num(x.get("temp")) is not None:
        flags.append("%d°C" % x["temp"])
    down = ["%s down" % c.get("name") for c in x.get("checks") or [] if isinstance(c, dict) and c.get("ok") is False]
    r["flags"], warn = flags + down, warn or bool(down)
    r["note"] = " · ".join(b for b in (r.get("mem") is not None and "mem %d%%" % r["mem"],
                                       r.get("up") and "up " + r["up"]) if b)
    if warn:
        r["st"] = "warn"
    return r

def plan_of(x):
    """A usage row: the plan's windows (5h, week) as shares used, when each
    resets, or the error that keeps it from saying (#153)."""
    if x.get("error"):
        return {"note": str(x["error"]), "st": "warn", "windows": []}
    ws = [{"label": str(w.get("label") or ""), "used": int(w["used"]),
           "resets": int(w["resets_at"]) if num(w.get("resets_at")) else None}
          for w in x.get("windows") or [] if isinstance(w, dict) and num(w.get("used")) is not None]
    return {"note": " · ".join("%s %d%%" % (w["label"], w["used"]) for w in ws) or "no window open",
            "st": "warn" if any(w["used"] >= 90 for w in ws) else "ok", "windows": ws}

# what the face draws of a pane that runs one of phosphor's own screens (#153)
def fleet_day(prof, w=96):
    """/face/api/history: history.json's last 24 hours for the profile's
    fleet hosts, `w` columns wide (a host gone from the profile is gone
    here too)."""
    import history
    try:
        w = int(w)
    except (TypeError, ValueError):
        w = 96
    names = {h[0] for h in deckconf.fleet_hosts(prof)} if prof else None
    hosts = {n: r for n, r in history.load().items() if names is None or n in names}
    return history.web(hosts, w, prof=prof)

OWN_VIEW = {"fleet": "fleet", "glance": "fleet", "panel": "panel", "home": "panel", "adjutant": "events"}

def views_of(specs):
    """What the face draws of a tab, pane by pane in the profile's order:
    a row of cards (a dash pane, or one card's own command), the fleet, the
    DECK's panel, the latest events. A pane it can't draw isn't here: its
    door down to the terminal shows it (#153)."""
    import cli
    known = cli.entries()
    out = []
    for sp, (prog, tool, _k) in specs:
        if "dash" in sp:
            cs = sp["dash"]
        elif prog == "phosphor" and tool == "dash":
            argv = str(sp.get("cmd") or "").split() + [str(a) for a in sp.get("args") or []]
            cs = [a for a in argv[argv.index("dash") + 1:] if not a.startswith("-")] if "dash" in argv else []
        elif prog == "phosphor" and tool in OWN_VIEW:
            out.append({"view": OWN_VIEW[tool]})
            continue
        elif prog == "phosphor" and ((known.get(tool) or {}).get("card") or {}).get("state"):
            cs = [tool]
        else:
            continue
        cs = [c for c in ([cs] if isinstance(cs, str) else cs or []) if isinstance(c, str)]
        if cs:
            out.append({"view": "cards", "cards": cs})
    return out


def deck_line(views, g, prof):
    """(line, light) of a deck tab in the rail, from what it shows (#201):
    the fleet's worst host if it draws the fleet, the panel's next step if
    it holds the DECK's panel; None for anything else (its pane's last line)."""
    if any(v.get("view") == "fleet" or "fleet" in (v.get("cards") or ()) for v in views):
        w = g.get("worst")
        return (("%s: %s" % (w["host"], w["detail"])) if w else "all well",
                {"red": "bad", "amber": "warn", "green": "ok"}.get(g.get("status")))
    if any(v.get("view") == "panel" for v in views):
        import panel
        todo = [s for s, done in panel.steps(prof) if not done]
        return ("next: " + todo[0]) if todo else "every first step done", None
    return None


def leaves(panes):
    """A tab's panes in the profile, containers opened up, in order."""
    for p in panes or []:
        if isinstance(p, dict) and "panes" in p:
            yield from leaves(p["panes"])
        elif isinstance(p, dict):
            yield p

def spec_kind(spec, prof):
    """(program, tool, kind) of a profile pane: what it runs, and whether the
    face draws it (deck, notes), shows its live terminal (live) or is a viewer
    (view). From the profile alone: zellij needn't be up (#158)."""
    import apply
    if "dash" in spec:
        return "phosphor", "dash", "deck"
    if "ssh" in spec:
        return "ssh", None, "live"
    cmd = str(spec.get("cmd") or "").split()
    if not cmd:
        return os.path.basename(deckconf.shell(prof)), None, "live"
    prog, tool = apply.program(cmd)
    if prog == "phosphor":
        kind = ("deck" if tool in DASH or tool in CARDS else "notes" if tool == "notes"
                else "live" if tool in apply.KEEPS else "view")
    else:
        kind = "live" if apply.holds(cmd) else "view"
    return prog, tool, kind

def draws(spec, k, prof=None):
    """(view, on) when the face draws this pane from data of its own:
    btop's place, ctop's on the brain, `phosphor containers HOST` on HOST
    (on: the host), yazi's on the folder it starts in (on: that folder),
    gping's on the pane's targets (on: them, a space between)."""
    if k[0] == "phosphor":
        if k[1] != "containers":
            return None, None
        argv = str(spec.get("cmd") or "").split() + [str(a) for a in spec.get("args") or []]
        rest = iter(argv[argv.index("containers") + 1:] if "containers" in argv else [])
        for a in rest:
            if a == "--select":        # its value is a container, not a host
                next(rest, None)
            elif not a.startswith("-"):
                return "containers", a
        return "containers", None
    if DRAWS.get(k[0]) == "files":
        return "files", fileview.root_of(spec, prof)
    if DRAWS.get(k[0]) == "latency":
        t = latview.targets(spec, k[0], prof)
        return ("latency", " ".join(t)) if t else (None, None)
    return DRAWS.get(k[0]), None

def tab_kind(kinds):
    return next((k for k in ("deck", "notes", "live") if k in kinds), "view")


class Deck:
    """The deck as the face sees it, looked at every TICK seconds while a
    browser is there; `version` goes up when it changed."""

    def __init__(self, session, prof=None):
        self.session, self.prof = session, prof
        self.state, self.version = {"tabs": []}, 0
        self.cond = threading.Condition()
        self.seen = time.time()
        self.argv, self.last, self.last_t = {}, {}, {}
        self.pokes, self.pcond = {}, threading.Condition()
        self.glance = (0, None)
        self.live, self.wanted = None, set()
        self.plive, self.pdata, self.ev = None, (0, None), (0, [])
        import lab
        self.agents = lab.Agents(lambda sess, pid: proc.screen(sess, "terminal_%d" % pid))
        self.thread = None

    def touch(self):
        """A browser asked: keep looking (and start, the first time)."""
        self.seen = time.time()
        if not self.thread:
            self.thread = threading.Thread(target=self.loop, daemon=True)
            self.thread.start()

    def loop(self):
        while True:
            if time.time() - self.seen < IDLE:
                try:
                    self.refresh()
                except Exception as e:          # one bad look never ends the face
                    import dlog
                    dlog.event("WEB", "face-refresh-failed", str(e)[:80])
            time.sleep(TICK)

    def wait(self, version, timeout):
        with self.cond:
            self.cond.wait_for(lambda: self.version != version, timeout)
            return self.version, self.state

    def kind_of(self, pane, sess=None):
        """(program, tool, holds) of a pane: its command line asked once."""
        import apply
        # asked again now and then: a deck the watchdog brought back numbers its panes anew
        pid, now = pane["id"], time.time()
        key = (sess, pid, pane.get("tab_id"), pane.get("terminal_command"))
        hit = self.argv.get(key)
        if not hit or now - hit[0] > 60:
            cmd = (pane.get("terminal_command") or "").split()
            argv = cmd or __import__("hotswap").argv_of(sess or self.session, pid) or []
            prog, tool = apply.program(argv)
            hit = self.argv[key] = (now, (prog, tool, apply.holds(argv) if argv else "shell"))
        return hit[1]

    def last_line(self, pane_id, sess=None):
        now, key = time.time(), (sess, pane_id)
        if now - self.last_t.get(key, 0) >= LAST_EVERY:
            text = proc.screen(sess or self.session, "terminal_%d" % pane_id) or ""
            lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
            lines = [l for l in lines if l]
            self.last[key], self.last_t[key] = (lines[-1][:160] if lines else ""), now
        return self.last.get(key, "")

    def cards(self, extra=()):
        """The rail's cards and every one a tab shows: value, why, the
        command's own line, rows."""
        import card
        names = list(dict.fromkeys(list(CARDS) + list(extra)))
        if self.live is None:
            self.live = card.Live(names, every=15)
        elif set(names) - set(self.live.names) and set(names) != self.wanted:
            self.live.set(names)
        self.wanted = set(names)
        out = {}
        for n in names:
            v, short, why = self.live.got.get(n, (None, None, None))
            out[n] = {"short": short, "why": why, "line": self.live.line(n), "read": n in self.live.got,
                      "rows": rows_of(n, v, 32 if n == "fleet" else 8)}
        return out

    def events(self):
        """The adjutant's latest announcements, newest first: read again
        only when the file changed."""
        import events
        try:
            m = os.stat(events.path()).st_mtime
        except OSError:
            m = None
        if m != self.ev[0]:
            self.ev = (m, [{"when": int(w), "tab": tb, "what": tx}
                           for w, tb, tx in events.since(time.time() - 7 * 86400)[-8:]][::-1])
        return self.ev[1]

    def panel(self, prof):
        """The DECK as `phosphor panel` lays it out: its groups, each action
        with its live value, what it does and its command; looked at every
        PANEL_EVERY seconds, and only while a tab shows it (#153)."""
        import card, panel
        if self.plive is None:
            self.plive = card.Live(panel.live_names(), every=30)
        if time.time() - self.pdata[0] >= PANEL_EVERY or self.pdata[1] is None:
            groups = []
            for title, items in panel.cards(prof, panel.state(prof), live=self.plive):
                rows = []
                for k, text, note, warn, val in items:
                    st = "done" if warn is None else "todo" if warn == "todo" else "warn" if warn else "ok"
                    rows.append({"key": k, "name": text, "note": note, "value": val if val not in (None, card.READING) else None,
                                 "st": st, "cmd": panel.command(k) if k else "",
                                 "confirm": CONFIRM.get(k)})
                groups.append({"title": title, "rows": rows})
            self.pdata = (time.time(), groups)
        return self.pdata[1]

    def match(self, specs, zpanes, sess=None):
        """The zellij pane running each profile pane, or None: by what it
        runs, in order; what's left over by position when the counts agree."""
        free = list(zpanes)
        got = [None] * len(specs)
        for i, (_, (prog, tool, _k)) in enumerate(specs):
            for z in free:
                zk = self.kind_of(z, sess)
                if (zk[0], zk[1] if zk[0] == "phosphor" else None) == (prog, tool if prog == "phosphor" else None):
                    got[i] = z; free.remove(z); break
        if len(specs) == len(zpanes):
            for i in range(len(got)):
                if got[i] is None and free:
                    got[i] = free.pop(0)
        return got

    def refresh(self):
        prof = self.prof if self.prof is not None else deckconf.load()[0]
        lk = look(prof)
        # the tabs are the profile's (#158); zellij is only asked where each pane's process is
        ztabs = proc.listing(self.session, "list-tabs", "-j", wait=2) or []
        import bar
        # the deck's own chrome (the key bar, #100) is never listed, streamed or named (#152)
        zpanes = [p for p in (proc.listing(self.session, "list-panes", "-a", "-j", wait=2) if ztabs else []) or []
                  if not p.get("is_plugin") and not bar.is_bar(p)]
        up = bool(ztabs)
        byname = {}
        for t in sorted(ztabs, key=lambda t: t.get("position", 0)):
            byname.setdefault(bare(t.get("name")), t)
        import glance, notes
        if time.time() - self.glance[0] > 10 or self.glance[1] is None:
            try:
                self.glance = (time.time(), glance.payload())
            except Exception:
                self.glance = (time.time(), {"status": "unknown", "fleet": {"problems": []}, "mentions": 0, "todos": 0})
        g = self.glance[1]
        want = lk["tabs"]
        tabs = [(t, [(sp, spec_kind(sp, prof)) for sp in leaves(t.get("panes"))])
                for t in deckconf.effective_tabs(prof)]
        import webtabs                       # tabs only the web has, each in a session of its own (#181)
        extra = webtabs.listing(prof)
        tabs += [(t, [(sp, spec_kind(sp, prof)) for sp in leaves(t.get("panes"))]) for t in extra]
        web = {id(t): webtabs.session_of(self.session, t["name"]) for t in extra}
        views = {id(t): views_of(specs) for t, specs in tabs}
        shown = [v for vs in views.values() for v in vs]
        cards = self.cards([c for v in shown for c in v.get("cards", [])])
        out, agents = [], []
        import lab, webspaces, workspace
        wsnames, wsroot = workspace.names(), workspace.root(prof)   # a workspace's tab opens on its screen (#188)
        for t, specs in tabs:
            name = t.get("name")
            wsess = web.get(id(t))
            if not isinstance(name, str) or not name or (want and name not in want and not wsess) \
                    or any(x["name"] == name for x in out):
                continue
            kind = tab_kind([k[2] for _, k in specs])
            if kind == "view" and not lk["views"] and not any(draws(sp, k, prof)[0] for sp, k in specs):
                continue
            if wsess:                        # its session's only tab
                mine = [p for p in proc.listing(wsess, "list-panes", "-a", "-j", wait=1) or []
                        if not p.get("is_plugin")]
                zt = {"tab_id": None} if mine else None
            else:
                zt = byname.get(name)
                mine = [p for p in zpanes if zt and p.get("tab_id") == zt.get("tab_id")]
            zs = self.match(specs, mine, wsess)
            panes = [{"id": z["id"] if z else None,
                      "src": "/face/api/web/%s/pane/%d" % (webtabs.slug(name), z["id"]) if wsess and z else None,
                      "prog": (k[1] if k[0] == "phosphor" else k[0]) or "shell",
                      "keeps": k[2] == "live", "draws": draws(sp, k, prof)[0], "on": draws(sp, k, prof)[1], "rows": z.get("pane_content_rows") if z else None,
                      "cols": z.get("pane_content_columns") if z else None,
                      "_area": (z.get("pane_rows", 0) * z.get("pane_columns", 0)) if z else -1,
                      "span": latview.window(sp, k[0]) if draws(sp, k, prof)[0] == "latency" else None,
                      "_cwd": sp.get("cwd") if isinstance(sp.get("cwd"), str) else ""}
                     for (sp, k), z in zip(specs, zs)]
            # the one a tab opens on first: what the web draws (#165), then the biggest
            panes.sort(key=lambda p: (not p["draws"], -p["_area"]))
            for p in panes:
                del p["_area"]
            cwds = [p.pop("_cwd") for p in panes]
            light = "idle"
            if any(z and z.get("exited") and z.get("exit_status") not in (0, None) for z in zs):
                light = "bad"
            elif zt and (zt.get("has_bell_notification") or "●" in (zt.get("name") or "")):
                light = "warn"
            said = deck_line(views[id(t)], g, prof) if kind == "deck" else None
            if said:
                last, light = said[0], said[1] or light
            elif kind == "notes":
                es = notes.entries()
                last = ("%s · %s" % (es[0]["kind"], es[0]["title"] or " ".join(es[0]["body"])[:120])) if es else "an empty notebook"
            elif wsess and not zt:
                last = "starting its session…"
            elif not up and not wsess:
                last = "the engine is down"
            elif not zt:
                last = "not in the running deck yet: phosphor apply"
            else:
                main = next((p for p in panes if p["id"] is not None), None)
                last = self.last_line(main["id"], wsess) if main else ""
            if lk["lab"]:                    # its assistants, for LAB's agents (#182)
                bell = bool(zt and (zt.get("has_bell_notification") or "●" in (zt.get("name") or "")))
                for (sp, _k), z in zip(specs, zs):
                    a = lab.agent_of(sp)
                    if a:
                        agents.append(dict(self.agents.row(name, sp, a, z, wsess or self.session, bell),
                                           web=bool(wsess)))
            ws = webspaces.of_tab(t, prof, wsnames) if wsnames else None
            if ws:                           # each assistant's folder in it, for its screen's AGENTS
                for p, c in zip(panes, cwds):
                    p["part"] = os.path.relpath(os.path.expanduser(c), os.path.join(wsroot, ws)) if c else "."
            out.append({"id": zt.get("tab_id") if zt else None, "name": name, "kind": kind, "light": light,
                        "web": bool(wsess), "ws": ws,
                        "ws_path": workspace.tilde(os.path.join(wsroot, ws)) if ws else None,
                        "what": " · ".join(dict.fromkeys(p["prog"] for p in panes)) or "—", "last": last,
                        "panes": panes, "views": views[id(t)] if kind == "deck" else []})
        if want:
            out.sort(key=lambda t: want.index(t["name"]) if t["name"] in want else len(want))
        alerts = [{"st": "bad" if p.get("down") else "warn", "who": p["host"], "what": p["detail"]}
                  for p in (g.get("fleet") or {}).get("problems", [])]
        alerts += [{"st": "warn", "who": n, "what": c["why"]} for n, c in cards.items() if c["why"]]
        if g.get("mentions"):
            alerts.append({"st": "warn", "who": "mentions", "what": "%d unread" % g["mentions"]})
        es = notes.entries()[:40]
        new = {"up": up, "session": self.session, "version": VERSION, "look": lk, "status": g.get("status"),
               "tabs": out, "cards": cards, "alerts": alerts,
               "fleet": {"ok": (g.get("fleet") or {}).get("ok", 0), "total": (g.get("fleet") or {}).get("total", 0)},
               "notes": [{"kind": e["kind"], "when": e["when"], "by": e["by"], "tab": e["tab"],
                          "title": e["title"], "body": e["body"][:2000]} for e in es],
               "todos": g.get("todos", 0), "mentions": g.get("mentions", 0)}
        try:                                # ASK and MIC in the strip (#148): who'd answer, and how long MIC records
            import ask as ask_, voice as voice_
            new["ask"] = ask_.pick()
            new["mic"] = voice_.max_seconds(prof) if voice_.on(prof) else 0
        except Exception:
            new["ask"], new["mic"] = None, 0
        if lk["lab"]:
            try:
                new["lab"] = {"services": lab.services(prof, fake=bool(((prof or {}).get("deck") or {}).get("demo"))),
                              "agents": agents}
            except Exception as e:          # a LAB that can't be read, never a face that stops
                import dlog
                dlog.event_throttled("WEB", "lab-failed", str(e)[:80])
                new["lab"] = {"services": [], "agents": agents}
        drawn = [v["view"] for x in out for v in x["views"]]
        if "panel" in drawn:
            try:
                new["panel"] = self.panel(prof)
            except Exception as e:          # a DECK that can't be read, never a face that stops
                import dlog
                dlog.event_throttled("WEB", "face-panel-failed", str(e)[:80])
                new["panel"] = []
        if "events" in drawn:
            new["events"] = self.events()
        new["news"] = [e for e in self.events() if e["when"] > time.time() - 86400][:5]   # for notices (#187)
        with self.cond:
            if new != self.state:
                self.state, self.version = new, self.version + 1
                self.cond.notify_all()

    def poke(self, pane_id):
        """Something was typed into it: its streams look again now."""
        with self.pcond:
            self.pokes[pane_id] = self.pokes.get(pane_id, 0) + 1
            self.pcond.notify_all()

    def nap(self, pane_id, seen, secs):
        """Sleep secs, or less if the pane is poked; the poke count after."""
        with self.pcond:
            self.pcond.wait_for(lambda: self.pokes.get(pane_id, 0) != seen, secs)
            return self.pokes.get(pane_id, 0)

    def type_into(self, pane_id, text, keys, session=None):
        """Text, then keys, into one pane by its id (of the deck, or of
        `session`: a web run's, #148); zellij's error or None."""
        pane, sess = "terminal_%d" % pane_id, session or self.session
        for args in ((("write-chars", "-p", pane, "--", text),) if text else ()) + \
                    ((("send-keys", "-p", pane) + tuple(keys),) if keys else ()):
            r = proc.action(sess, args, 8)
            if r.returncode != 0 and "no active session" in (r.stderr or r.stdout or ""):
                time.sleep(0.2)          # under load zellij's CLI now and then misses a live session (#113, #151):
                r = proc.action(sess, args, 8)   # it never reached the pane, so once more is safe
            if r.returncode != 0:
                return (r.stderr or r.stdout or "zellij said no").strip()[:200]
        self.poke(session or pane_id)
        return None

    def pane_ok(self, pane_id):
        """Only a pane of a tab the face shows can be streamed."""
        return any(p["id"] == pane_id for t in self.state.get("tabs", []) if not t.get("web") for p in t["panes"])

    def web_pane(self, sl, pane_id):
        """The session of a web-only tab's pane the face shows (#181), or None."""
        import webtabs
        for t in self.state.get("tabs", []):
            if t.get("web") and webtabs.slug(t["name"]) == sl and any(p["id"] == pane_id for p in t["panes"]):
                return webtabs.session_of(self.session, t["name"])
        return None


# ── the agent in a pane (#183) ───────────────────────────────
REMOTE_FRESH = 5                    # seconds the far side's place note is served again (#194)
_remote, _remote_lock = {}, threading.Lock()


def agent_in(argv, folder):
    """The assistant's name if argv runs one (past node, bun, python), else None."""
    import ask
    if argv and re.match(r"(node|bun|deno|python[\d.]*)$", os.path.basename(argv[0])) and len(argv) > 1:
        argv = argv[1:]
    name = os.path.basename(argv[0]) if argv else ""
    return name if name in ask.ORDER else None


def remote_agent(target, key, run=None):
    """(name, folder) of the assistant on the far side of an ssh pane, as
    place's script there noted it (~/.cache/phosphor/place/KEY: its folder,
    then its foreground's argv, #193); (None, None) when none runs there or
    the host doesn't answer. Asked over the pane's own ssh target, riding
    FLEET's connection, at most every REMOTE_FRESH seconds per pane."""
    now = time.time()
    with _remote_lock:
        t, got = _remote.get((target, key), (0, None))
        if got is not None and now - t < REMOTE_FRESH:
            return got
    argv = proc.ssh(target, "cat .cache/phosphor/place/%s" % key, 6, persist="60s")
    try:
        out = (run or subprocess.run)(argv, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    lines = out.split("\n")
    folder, fg = lines[0].strip(), [l for l in lines[1:] if l]
    name = agent_in(fg, folder) if folder.startswith("/") else None
    got = (name, folder) if name else (None, None)
    with _remote_lock:
        _remote[(target, key)] = (now, got)
    return got


def agent_at(pane_id, sess):
    """(name, folder, host) of the assistant in a pane: in its foreground
    on the brain (host None), or on the far side of a place-wrapped ssh
    pane (host: its ssh target, #194); (None, None, None) otherwise."""
    import edit, place
    fg = edit.foreground(pane_id, sess)
    if not fg or not fg[0]:
        return None, None, None
    far = place.remote_of(fg[0])
    if far:
        name, folder = remote_agent(*far)
        return (name, folder, far[0]) if name else (None, None, None)
    name = agent_in(fg[0], fg[1])
    return (name, fg[1], None) if name else (None, None, None)


SEND_SH = r"""set -e
d=%(dir)s/inbox
mkdir -p "$d"
[ -e "$d/.gitignore" ] || printf '# files sent from the web face (#183): kept out of git\n*\n' > "$d/.gitignore"
b=%(base)s; x=%(ext)s; n="$b$x"; i=1
# noclobber in a subshell: a name that's taken fails there, never over it
until (set -C; : > "$d/$n") 2>/dev/null; do
  i=$((i+1)); [ $i -lt 1000 ] || { echo "too many of that name" >&2; exit 3; }
  n="$b-$i$x"
done
cat >> "$d/$n"
s=$(wc -c < "$d/$n")
[ "$s" -eq %(size)d ] || { rm -f "$d/$n"; echo "the upload stopped halfway" >&2; exit 4; }
printf '%%s\n' "$n"
"""


def send_remote(target, folder, name, stream, length, popen=None):
    """length bytes of stream into folder/inbox/ on the far side of an ssh
    pane (#194), named as write_into() names them, never over a file
    that's there, a .gitignore of * with a new inbox. Returns the name it
    got, or raises fileview.Refused. One ssh, the body on its stdin; the
    script reaches the host base64-wrapped, as place's does, so any login
    shell passes it untouched."""
    import base64, shlex
    if length < 0 or length > fileview.UPLOAD_MAX:
        raise fileview.Refused(413, "up to %d MB" % (fileview.UPLOAD_MAX // (1024 * 1024)))
    base, ext = os.path.splitext(fileview.clean_name(name))
    sh = SEND_SH % {"dir": shlex.quote(folder), "base": shlex.quote(base), "ext": shlex.quote(ext) if ext else "''",
                    "size": length}
    b = base64.b64encode(sh.encode()).decode()
    argv = proc.ssh(target, "exec sh -c 'eval \"$(echo %s | base64 -d)\"'" % b, 8, persist="60s")
    try:
        p = (popen or subprocess.Popen)(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        raise fileview.Refused(503, "can't run ssh")
    left = length
    try:
        while left:
            chunk = stream.read(min(fileview.CHUNK, left))
            if not chunk:
                break
            p.stdin.write(chunk)
            left -= len(chunk)
        p.stdin.close()
    except (OSError, ValueError):
        pass
    # communicate(), not read() then wait(): the timeout holds while the
    # host says nothing, and a full stderr can't wedge it (#203)
    try: p.stdin.close()
    except (OSError, ValueError): pass
    p.stdin = None
    try:
        out, err = p.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise fileview.Refused(504, "the host took too long")
    if p.returncode != 0:
        why = err.decode("utf-8", "replace").strip().splitlines()
        raise fileview.Refused(502 if p.returncode == 255 else 409, (why[-1] if why else "the host said no")[:160])
    if left:
        raise fileview.Refused(400, "the upload stopped halfway")
    got = out.decode("utf-8", "replace").strip().splitlines()
    return got[-1] if got else fileview.clean_name(name)


# a numbered choice on an agent's screen: "❯ 1. Yes", "  2) No, and tell..."
CHOICE = re.compile(r"^[\s│┃|]*([❯›>●◉]\s*)?([1-9])[.)]\s+(\S.*?)[\s│┃|]*$")
SGR = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def choices_of(lines):
    """The choices of a prompt waiting at the bottom of a pane, [(n, text)]:
    numbered lines 1, 2, 3... (a wrapped line or two between them allowed),
    one of them under the prompt's cursor (❯ › > ●: a plain numbered list
    has none), a line that asks something just above, and little under
    them. [] when there's none."""
    plain = [SGR.sub("", l).rstrip() for l in lines][-24:]
    while plain and not plain[-1].strip():
        plain.pop()
    best = []
    for i, l in enumerate(plain):
        m = CHOICE.match(l)
        if not (m and m.group(2) == "1"):
            continue
        run, cursor, j, gap, end = [(m.group(2), m.group(3)[:80])], bool(m.group(1)), i + 1, 0, i
        while j < len(plain) and gap <= 2:
            m = CHOICE.match(plain[j])
            if m and int(m.group(2)) == len(run) + 1:
                run.append((m.group(2), m.group(3)[:80])); cursor = cursor or bool(m.group(1))
                gap, end = 0, j
            else:
                gap += 1
            j += 1
        under = sum(1 for x in plain[end + 1:] if x.strip())
        if len(run) >= 2 and cursor and under <= 8 and any("?" in plain[k] for k in range(max(0, i - 6), i)):
            best = run
    return best


# ── the server ─────────────────────────────────────────────────
def handler_for(deck, gate, upstream, session, runs=None):
    streams = threading.BoundedSemaphore(MAX_PANES)
    runs = runs or webrun.Runs(session)
    import webtabs
    wtabs = webtabs.Keeper(session)

    asking, hearing = threading.BoundedSemaphore(1), threading.BoundedSemaphore(1)
    import websetup
    clip = websetup.Clip()                # SETUP's clipboard link, only while a browser looks (#189)
    answers = {}                     # an ASK's id: (question, answer, request, tab), for SAVE AS REQUEST

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "phosphor-face"

        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json", extra=()):
            if isinstance(body, str):
                body = body.encode()
            if code >= 400 and self.command == "POST":
                # a refused POST's body may be unread: never parsed as the
                # next request on this connection (#203)
                self.close_connection = True
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in extra:
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def route(self):
            path = self.path.split("?", 1)[0]
            if self.headers.get("Upgrade", "").lower() == "websocket":
                return self.tunnel()
            if path in FILES and self.command in ("GET", "HEAD"):
                return self.static(FILES[path])
            if path == "/face/look.css":            # the theme, before the login too: nothing in it to hide
                lk = look(deckconf.load()[0])
                css = ":root{%s}\n" % "".join("--%s:%s;" % kv for kv in sorted(lk["palette"].items()))
                return self.send(200, css, "text/css; charset=utf-8")
            if path.startswith("/face/api/"):
                typing = re.match(r"^/face/api/pane/(\d+)/keys$", path)
                run = re.match(r"^/face/api/run(?:/([0-9a-f]{8})(?:/(keys|stop))?)?$", path)
                wpane = re.match(r"^/face/api/web/([a-z0-9-]+)/pane/(\d+)(/keys)?$", path)
                posts = typing or path in ("/face/api/upload", "/face/api/tabs", "/face/api/tabs/send",
                                           "/face/api/ask", "/face/api/ask/request", "/face/api/voice",
                                           "/face/api/say", "/face/api/attach", "/face/api/fleet/run",
                                           "/face/api/containers/act", "/face/api/lab/add",
                                           "/face/api/files/change") \
                    or (run and (not run.group(1) or run.group(2))) or (wpane and wpane.group(3))
                if path == "/face/api/notes":        # the notebook (#156): read with GET, a note with POST
                    posts = self.command == "POST"
                setup = re.match(r"^/face/api/setup/(tunnels|tunnel|clip|drop|profile|profile/check|profile/save|doctor|fix)$", path)
                if setup:                            # SETUP (#189): what changes something is a POST
                    posts = setup.group(1) in ("tunnel", "drop", "profile/check", "profile/save", "fix") \
                        or (setup.group(1) == "clip" and self.command == "POST")
                wsp = re.match(r"^/face/api/workspaces(?:/(new|open|close|note))?$", path)
                wone = re.match(r"^/face/api/workspace/([a-z0-9][a-z0-9-]{0,39})$", path)
                if wsp and wsp.group(1):             # the workspaces (#188): changed with POST only
                    posts, wone = True, None
                if self.command != ("POST" if posts else "GET") and not (self.command == "HEAD" and not posts):
                    return self.send(405, '{"error":"not that way"}')
                if not gate.ok(self.headers.get("Cookie")):
                    return self.send(401, '{"error":"log in"}')
                deck.touch()
                if typing:
                    return self.keys(int(typing.group(1)))
                if wpane:                            # a web-only tab's pane (#181)
                    if wpane.group(3):
                        return self.keys(int(wpane.group(2)), web=wpane.group(1))
                    return self.pane(int(wpane.group(2)), wpane.group(1))
                if path == "/face/api/ask":
                    return self.ask()
                if path == "/face/api/ask/request":
                    return self.ask_request()
                if path == "/face/api/voice":
                    return self.voice()
                if path == "/face/api/agent":
                    return self.agent()
                if path == "/face/api/say":
                    return self.say()
                if path == "/face/api/attach":
                    return self.attach()
                if path == "/face/api/fleet/run":
                    return self.fleet_run()
                if path == "/face/api/containers/act":
                    return self.container_act()
                if path == "/face/api/fleet/menu":    # a host's ACT: its runbooks (#184)
                    import fleetact
                    from urllib.parse import parse_qs, urlsplit
                    host = (parse_qs(urlsplit(self.path).query).get("host") or [""])[0]
                    m = fleetact.menu(deck.prof if deck.prof is not None else deckconf.load()[0], host)
                    if m is None:
                        return self.send(404, '{"error":"no such host"}')
                    return self.send(200, json.dumps(m))
                if path in ("/face/api/notes", "/face/api/notes/export"):
                    return self.notebook(path.endswith("/export"))
                if wsp or wone:
                    return self.workspaces(wsp.group(1) if wsp else None, wone.group(1) if wone else None)
                if path == "/face/api/tabs":
                    return self.tab_add()
                if path == "/face/api/tabs/send":
                    return self.tab_send()
                if path == "/face/api/catalog":
                    import webtabs
                    return self.send(200, json.dumps({"entries": webtabs.catalog(deck.prof if deck.prof is not None
                                                                                  else deckconf.load()[0])}))
                if run:
                    rid, what = run.group(1), run.group(2)
                    if not rid:
                        return self.run_start()
                    if what == "keys":
                        return self.keys(0, rid)
                    if what == "stop":
                        return self.run_stop(rid)
                    if not runs.known(rid):
                        return self.send(404, '{"error":"no such action"}')
                    return self.stream(runs.sess(rid), webrun.PANE, runs.sess(rid), rid)
                if path in ("/face/api/files", "/face/api/preview", "/face/api/file", "/face/api/upload", "/face/api/text"):
                    return self.files(path.rsplit("/", 1)[1])
                if path == "/face/api/files/change":
                    return self.files_change()
                if setup:
                    return self.setup_page(setup.group(1))
                if path == "/face/api/lab/found":    # LAB's proposed tiles (#191), only while a LAB asks
                    import lab
                    prof = deck.prof if deck.prof is not None else deckconf.load()[0]
                    return self.send(200, json.dumps(lab.found(prof, demo=bool(((prof or {}).get("deck") or {}).get("demo")))))
                if path == "/face/api/lab/add":
                    return self.lab_add()
                if path == "/face/api/find":         # Ctrl+K's files (#187): the folders a tab shows, by name
                    q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                    if deck.version == 0:
                        deck.wait(0, 8)
                    roots = sorted(self.roots())
                    return self.send(200, json.dumps(fileview.find(roots, (q.get("q") or [""])[0][:80])))
                if path == "/face/api/push":         # NOTIFY's line: whether [push] rings when the face is closed
                    import push
                    c = push.get_config(deck.prof if deck.prof is not None else deckconf.load()[0])
                    on = bool(c["enabled"] and c.get("url") and c.get("topic"))
                    return self.send(200, json.dumps({"on": on, "server": urllib.parse.urlsplit(c.get("url") or "").netloc if on else ""}))
                if path == "/face/api/me":
                    return self.send(200, json.dumps({"types": gate.types(self.headers.get("Cookie"))}))
                if path == "/face/api/state":
                    if deck.version == 0:
                        deck.wait(0, 8)
                    return self.send(200, json.dumps(deck.state))
                if path == "/face/api/events":
                    return self.events()
                if path == "/face/api/system":
                    import limits, sysview
                    r = dict(sysview.read())
                    try:                    # the profile's own lines, as fleet colors them
                        r["limits"] = {m: limits.get(m, prof=deck.prof) for m in ("cpu", "ram", "disk")}
                    except Exception:
                        r["limits"] = {m: limits.DEFAULTS[m] for m in ("cpu", "ram", "disk")}
                    return self.send(200, json.dumps(r))
                if path == "/face/api/latency":     # gping's place (#161): a drawn pane's targets only
                    on = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("on") or [""])[0]
                    if deck.version == 0:
                        deck.wait(0, 8)
                    if on not in {p["on"] for t in deck.state.get("tabs", []) for p in t["panes"] if p["draws"] == "latency"}:
                        return self.send(404, json.dumps({"error": "no pane pings that"}))
                    prof = deck.prof if deck.prof is not None else deckconf.load()[0]
                    return self.send(200, json.dumps(latview.read(on.split(), latview.labels(prof))))
                if path == "/face/api/history":     # the fleet's day, for sparklines (#185)
                    from urllib.parse import parse_qs, urlsplit
                    w = (parse_qs(urlsplit(self.path).query).get("w") or ["96"])[0]
                    prof = deck.prof if deck.prof is not None else deckconf.load()[0]
                    return self.send(200, json.dumps(fleet_day(prof, w)))
                if path == "/face/api/containers":
                    import ctrview
                    from urllib.parse import parse_qs, urlsplit
                    host = (parse_qs(urlsplit(self.path).query).get("host") or [None])[0] or None
                    pr = deck.prof if deck.prof is not None else deckconf.load()[0]
                    r = ctrview.read(pr, host, demo=bool(((pr or {}).get("deck") or {}).get("demo")))
                    if r is None:
                        return self.send(404, '{"error":"no such host"}')
                    return self.send(200, json.dumps(r))
                m = re.match(r"^/face/api/pane/(\d+)$", path)
                if m:
                    return self.pane(int(m.group(1)))
                return self.send(404, '{"error":"no such thing"}')
            if path.startswith("/face/"):
                return self.send(404, "not here", "text/plain")
            return self.proxy()

        do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = do_OPTIONS = lambda self: self.route()

        def static(self, name):
            try:
                body = open(os.path.join(WEB, name), "rb").read()
            except OSError:
                return self.send(404, "missing", "text/plain")
            if name == "index.html":
                body = body.replace(b"{{SESSION}}", re.sub(r"[^\w.-]", "", session).encode())
            extra = [("Content-Security-Policy", CSP), ("Referrer-Policy", "no-referrer")]
            if name == "sw.js":              # served under /face/, it looks after the whole face (#187)
                extra.append(("Service-Worker-Allowed", "/"))
            self.send(200, body, TYPES[os.path.splitext(name)[1]], extra)

        def sse_head(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

        def events(self):
            self.sse_head()
            v = -1
            try:
                while True:
                    if gate.revoked(self.headers.get("Cookie")):
                        return                      # revoked or expired since it opened (#203)
                    deck.touch()
                    nv, st = deck.wait(v, 15)
                    if nv != v:
                        v = nv
                        self.wfile.write(b"event: state\ndata: " + json.dumps(st).encode() + b"\n\n")
                    else:
                        self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
            except OSError:
                return

        def from_face(self, header):
            """A request only the face's own page sends: its header (a
            cross-site form can't send one without asking first, and nothing
            here answers that), and an Origin, if any, that is this host."""
            origin = urllib.parse.urlsplit(self.headers.get("Origin", "")).netloc
            hosts = {self.headers.get("Host", ""), self.headers.get("X-Forwarded-Host", "")} - {""}
            return self.headers.get("X-Phosphor-Face") == header and not (origin and origin not in hosts)

        def roots(self):
            """The folders the face shows: a file manager's pane, a workspace's FILES › (#188)."""
            roots = {p["on"] for t in deck.state.get("tabs", []) for p in t["panes"] if p["draws"] == "files"}
            return roots | {t["ws_path"] for t in deck.state.get("tabs", []) if t.get("ws_path")}

        def files(self, what):
            """yazi's place (#162): a folder, a preview, a file out, a file
            in. The root is one a tab shows; the path stays inside it
            (fileview). Any login reads; an upload takes one that may type."""
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            root, rel = (q.get("root") or [""])[0], (q.get("path") or [""])[0]
            if deck.version == 0:
                deck.wait(0, 8)
            if root not in self.roots():
                return self.send(404, '{"error":"no tab shows that folder"}')
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            try:
                if what == "files":
                    return self.send(200, json.dumps(fileview.listing(root, rel, prof)))
                if what == "preview":
                    return self.send(200, json.dumps(fileview.preview(root, rel, prof)))
                if what == "text":
                    return self.send(200, json.dumps(fileview.text_of(root, rel, prof)))
                if what == "upload":
                    return self.upload(root, rel, prof)
                f, size, name, img = fileview.opened(root, rel, prof)
            except fileview.Refused as e:
                return self.send(e.code, json.dumps({"error": e.why}))
            inline = (q.get("inline") or [""])[0] == "1" and img
            with f:
                self.send_response(200)
                self.send_header("Content-Type", img if inline else "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
                self.send_header("Content-Disposition", "%s; filename*=UTF-8''%s"
                                 % ("inline" if inline else "attachment", urllib.parse.quote(name)))
                self.end_headers()
                if self.command == "HEAD":
                    return
                left = size
                try:
                    while left > 0:
                        b = f.read(min(fileview.CHUNK, left))
                        if not b:
                            break
                        self.wfile.write(b)
                        left -= len(b)
                except OSError:
                    pass
                if left:                    # the file shrank under us: the length lied, end the connection
                    self.close_connection = True

        def upload(self, root, rel, prof):
            if (not self.from_face("upload")
                    or self.headers.get("Content-Type", "").split(";")[0].strip() != "application/octet-stream"):
                return self.send(403, '{"error":"only from the face"}')
            if not gate.types(self.headers.get("Cookie")):
                return self.send(403, '{"error":"this login only watches"}')
            try:
                n = int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                n = -1
            if n < 0 or n > fileview.UPLOAD_MAX:
                self.close_connection = True
                raise fileview.Refused(413, "up to %d MB" % (fileview.UPLOAD_MAX // (1024 * 1024)))
            name = urllib.parse.unquote(self.headers.get("X-File-Name") or "")
            try:
                got = fileview.save(root, rel, prof, name, self.rfile, n)
            except fileview.Refused:
                self.close_connection = True       # whatever's left of the body isn't read
                raise
            return self.send(200, json.dumps({"name": got}))

        def files_change(self):
            """yazi's d, r, x/p and its editor (#170): one change to a folder
            a tab shows, from the face's page, by a login that may type."""
            m = self.asked("files", fileview.EDIT_MAX)
            if m is None:
                return
            root, path = str(m.get("root") or ""), str(m.get("path") or "")
            if deck.version == 0:
                deck.wait(0, 8)
            if root not in self.roots():
                return self.send(404, '{"error":"no tab shows that folder"}')
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            op = m.get("op")
            try:
                if op == "trash":
                    out = fileview.trash(root, path, prof)
                elif op == "rename":
                    out = {"name": fileview.rename(root, path, prof, m.get("name"))}
                elif op == "move":
                    out = {"moved": fileview.move(root, m.get("paths"), prof, str(m.get("dest") or ""))}
                elif op == "save":
                    out = fileview.save_text(root, path, prof, m.get("text"), str(m.get("was") or ""))
                else:
                    return self.send(400, '{"error":"no such change"}')
            except fileview.Refused as e:
                return self.send(e.code, json.dumps({"error": e.why}))
            return self.send(200, json.dumps(out))

        def length(self):
            """Content-Length as a number, -1 when it's missing or isn't one."""
            try:
                return int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                return -1

        def asked(self, header, most=TEXT_MAX):
            """The JSON body of a request only a login that may type sends
            from the face's own page (from_face), or None once refused."""
            n = self.length()
            body = self.rfile.read(n) if 0 < n <= 6 * most + 1024 else b""
            if n > 0 and not body:
                self.close_connection = True         # too big: left unread
            if (self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json"
                    or not self.from_face(header)):
                self.send(403, '{"error":"only from the face"}'); return None
            if not gate.types(self.headers.get("Cookie")):
                self.send(403, '{"error":"this login only watches"}'); return None
            try:
                m = json.loads(body or b"null")
            except ValueError:
                m = None
            return m if isinstance(m, dict) else {}

        def keys(self, pid, run=None, web=None):
            """Typing in a pane, or in a run's (#148). Only from the face's
            own page: JSON with its header (a cross-site form can send neither
            without asking first, and nothing here answers that), and an
            Origin, if any, that is this host."""
            m = self.asked("type")
            if m is None:
                return
            wsess = None
            if web is not None:
                if deck.version == 0:
                    deck.wait(0, 8)
                wsess = deck.web_pane(web, pid)
                if not wsess:
                    return self.send(404, '{"error":"no such pane"}')
            elif run is None:
                if deck.version == 0:
                    deck.wait(0, 8)
                if not deck.pane_ok(pid):
                    return self.send(404, '{"error":"no such pane"}')
            elif not runs.known(run):
                return self.send(404, '{"error":"no such action"}')
            text = m.get("text", "") if isinstance(m, dict) else None
            keys = m.get("keys", []) if isinstance(m, dict) else None
            if (not isinstance(text, str) or len(text) > TEXT_MAX
                    or any(ord(c) < 32 or 127 <= ord(c) < 160 for c in text)
                    or not isinstance(keys, list) or len(keys) > 32 or any(k not in KEYS for k in keys)
                    or not (text or keys)):
                return self.send(400, json.dumps({"error": "printable text and keys from the list",
                                                  "keys": list(KEYS)}))
            why = deck.type_into(pid, text, keys, wsess) if run is None else \
                deck.type_into(0, text, keys, runs.sess(run))
            if why:
                return self.send(502, json.dumps({"error": why}))
            return self.send(200, '{"ok":true}')

        def pane(self, pid, web=None):
            """What the pane shows, read once a second and sent when it changed.
            Not `zellij subscribe`: zellij renders, and so reports, only the
            panes a client is looking at, and the face's tab is nearly always
            one no screen has open (#150). dump-screen reads the pane's grid,
            kept current either way."""
            if deck.version == 0:
                deck.wait(0, 8)
            if web is not None:                     # a web-only tab's, in its own session (#181)
                wsess = deck.web_pane(web, pid)
                if not wsess:
                    return self.send(404, '{"error":"no such pane"}')
                return self.stream(wsess, "terminal_%d" % pid, wsess)
            if not deck.pane_ok(pid):
                return self.send(404, '{"error":"no such pane"}')
            return self.stream(session, "terminal_%d" % pid, pid)

        def stream(self, sess, pname, poke, run=None):
            if not streams.acquire(blocking=False):
                return self.send(503, '{"error":"too many panes open"}')
            pid = poke
            if run:
                runs.watch(run, True)
            try:
                self.sse_head()
                last, quiet, poked, hot = None, 0.0, deck.nap(pid, None, 0), 0
                while True:
                    if gate.revoked(self.headers.get("Cookie")):
                        return                      # revoked or expired since it opened (#203)
                    deck.touch()
                    text = proc.screen(sess, pname, "--ansi", wait=1.0)
                    if run and (text is None or not text.strip()):
                        # a run's pane that's gone reads as blank, but so does a
                        # zellij too busy to answer: over() makes sure (#197)
                        if runs.over(run):
                            runs.gone(run)                  # its action ended
                            self.wfile.write(b"event: gone\ndata: {}\n\n"); self.wfile.flush()
                            return
                        text = text or ""                   # still running: nothing new to draw
                    if text is None:                        # the pane, or the deck, is gone
                        self.wfile.write(b"event: gone\ndata: {}\n\n"); self.wfile.flush()
                        return
                    if text and text != last:
                        last, quiet = text, 0.0
                        msg = {"pane_id": pid, "viewport": text.rstrip("\n").split("\n")}
                        if not run:                         # a prompt's choices, for buttons (#183)
                            msg["choices"] = [{"n": n, "text": t} for n, t in choices_of(msg["viewport"])]
                        self.wfile.write(b"data: " + json.dumps(msg).encode() + b"\n\n")
                        self.wfile.flush()
                    elif quiet >= 15:
                        self.wfile.write(b": still here\n\n"); self.wfile.flush()
                        quiet = 0.0
                    secs = PANE_HOT if hot else PANE_EVERY
                    p_ = deck.nap(pid, poked, secs)
                    hot = 4 if p_ != poked else max(0, hot - 1)   # a key: look again soon, a few times
                    poked = p_
                    quiet += secs
            except OSError:
                return
            finally:
                streams.release()
                if run:
                    runs.watch(run, False)

        def pane_of(self, m):
            """(session, pane id, tab name, its title) of the pane an ASK or a
            MIC names ({"pane": id, "web": slug or null}), None if it names
            none, False if it names one the face doesn't show."""
            pid, web = m.get("pane"), m.get("web")
            if pid is None:
                return None
            if not isinstance(pid, int) or isinstance(pid, bool) or not (web is None or isinstance(web, str)):
                return False
            if deck.version == 0:
                deck.wait(0, 8)
            sess = deck.web_pane(web, pid) if web is not None else (session if deck.pane_ok(pid) else None)
            if not sess:
                return False
            for t in deck.state.get("tabs", []):
                if bool(t.get("web")) == (web is not None) and (web is None or webtabs.slug(t["name"]) == web):
                    for p in t["panes"]:
                        if p["id"] == pid:
                            return sess, pid, t["name"], p.get("prog") or ""
            return False

        def ask(self):
            """ASK (#148): a question for the assistant `phosphor ask` picks,
            about the pane on screen if there is one (its last lines and its
            tab's entry, as Alt-q sends them), answered when it answers."""
            m = self.asked("ask")
            if m is None:
                return
            import ask as ask_
            q = m.get("question")
            if not isinstance(q, str) or not q.strip() or len(q) > TEXT_MAX \
                    or any(ord(c) < 32 and c not in "\n\t" or 127 <= ord(c) < 160 for c in q):
                return self.send(400, '{"error":"a question, in printable text"}')
            where = self.pane_of(m)
            if where is False:
                return self.send(404, '{"error":"no such pane"}')
            chosen = ask_.pick()
            if not chosen:
                return self.send(503, json.dumps({"error": "no assistant to ask: install claude, gemini or codex"}))
            if not asking.acquire(blocking=False):
                return self.send(429, '{"error":"another question is being answered"}')
            try:
                tab = ""
                if where:
                    import edit
                    sess, pid, tab, title = where
                    text = ask_.last_lines(proc.screen(sess, "terminal_%d" % pid, "--full") or "")
                    rc, answer, request = ask_.about_pane(chosen, q.strip(), tab, title, text,
                                                          edit.argv_of(pid, sess), timeout=ASK_SECS)
                else:
                    cwd, env = ask_.runs_in(chosen)
                    r = subprocess.run(ask_.command(chosen, q.strip(), readonly=True), cwd=cwd, env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=ASK_SECS)
                    rc, answer, request = r.returncode, r.stdout.decode("utf-8", "replace"), None
            except subprocess.TimeoutExpired:
                return self.send(504, json.dumps({"error": "%s took longer than %d s" % (chosen, ASK_SECS)}))
            except OSError as e:
                return self.send(502, json.dumps({"error": "couldn't run %s: %s" % (chosen, e)}))
            finally:
                asking.release()
            aid = secrets.token_hex(4)
            if request:
                answers[aid] = (q.strip(), answer, request, tab)
                while len(answers) > 16:
                    answers.pop(next(iter(answers)))
            return self.send(200, json.dumps({"id": aid, "assistant": chosen, "tab": tab, "ok": rc == 0,
                                              "answer": answer, "request": request}))

        def ask_request(self):
            """SAVE AS REQUEST: the deck writes it, from the answer it kept,
            as the deck's r does after Alt-q."""
            m = self.asked("ask")
            if m is None:
                return
            got = answers.pop(m.get("id"), None) if isinstance(m.get("id"), str) else None
            if not got:
                return self.send(404, '{"error":"that answer is gone: ask again"}')
            import ask as ask_
            ask_.save_request(got[0], got[1], got[2], got[3], how="the web face's ASK")
            return self.send(200, '{"ok":true}')

        def voice(self):
            """MIC (#148): what the browser recorded, written down by
            phosphor voice's whisper, typed into the pane without Enter."""
            n = self.length()
            if not 0 < n <= VOICE_MAX:
                self.close_connection = True         # its body stays unread: never parsed as a request
                return self.send(413, '{"error":"no recording, or one too long"}')
            body = self.rfile.read(n)
            ctype = self.headers.get("Content-Type", "").split(";")[0].strip()
            if not self.from_face("voice") or not ctype.startswith("audio/"):
                return self.send(403, '{"error":"only from the face"}')
            if not gate.types(self.headers.get("Cookie")):
                return self.send(403, '{"error":"this login only watches"}')
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                m = {"pane": int(qs["pane"][0]) if "pane" in qs else None, "web": qs.get("web", [None])[0]}
            except ValueError:
                return self.send(400, '{"error":"which pane"}')
            where = self.pane_of(m)
            if not where:
                return self.send(404, '{"error":"no such pane"}')
            import voice as voice_
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            if not voice_.on(prof):
                return self.send(503, '{"error":"[voice] is off: phosphor voice says why"}')
            if not hearing.acquire(blocking=False):
                return self.send(429, '{"error":"still writing down the last one"}')
            try:
                with tempfile.TemporaryDirectory(prefix="phosphor-mic-") as d:
                    f = os.path.join(d, "rec")
                    with open(f, "wb") as fh:
                        fh.write(body)
                    text, why = voice_.transcribe(f, prof)
            except (OSError, subprocess.SubprocessError) as e:
                text, why = None, str(e)[:200]
            finally:
                hearing.release()
            if why:
                return self.send(502, json.dumps({"error": why}))
            text = "".join(c for c in (text or "") if c.isprintable()).strip()[:TEXT_MAX]
            if text:
                sess, pid = where[0], where[1]
                why = deck.type_into(pid, text, [], None if sess == session else sess)
                if why:
                    return self.send(502, json.dumps({"error": why, "text": text}))
            return self.send(200, json.dumps({"text": text}))

        def query_pane(self):
            """The pane ?pane=N[&web=slug] names, as pane_of gives it, or
            None once refused."""
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                m = {"pane": int(qs["pane"][0]) if "pane" in qs else None, "web": qs.get("web", [None])[0]}
            except ValueError:
                self.send(400, '{"error":"which pane"}'); return None
            where = self.pane_of(m)
            if not where:
                self.send(404, '{"error":"no such pane"}'); return None
            return where

        def agent(self):
            """The assistant in a pane, if one runs in its foreground, and
            its folder (#183): the face shows a composer for it. Only to a
            login that may type: the composer is all it's for."""
            if not gate.types(self.headers.get("Cookie")):
                return self.send(403, '{"error":"this login only watches"}')
            where = self.query_pane()
            if not where:
                return
            name, folder, host = agent_at(where[1], where[0])
            return self.send(200, json.dumps({"agent": name, "folder": folder, "host": host}))

        def say(self):
            """A message for the agent in a pane (#183): pasted the way a
            terminal pastes (bracketed: its lines arrive as one message, not
            one Enter each), then Enter."""
            m = self.asked("say", SAY_MAX)
            if m is None:
                return
            where = self.pane_of(m)
            if not where:
                return self.send(404, '{"error":"no such pane"}')
            text = m.get("text")
            if not isinstance(text, str):
                return self.send(400, '{"error":"text to send"}')
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            if (not text.strip() or len(text) > SAY_MAX
                    or any((ord(c) < 32 and c not in "\n\t") or 127 <= ord(c) < 160 for c in text)):
                return self.send(400, json.dumps({"error": "printable text, up to %d characters" % SAY_MAX}))
            sess, pid = where[0], where[1]
            pane = "terminal_%d" % pid
            for args in (("paste", "-p", pane, "--", text), ("send-keys", "-p", pane, "Enter")):
                r = proc.action(sess, args, 8)
                if r.returncode != 0:
                    return self.send(502, json.dumps({"error": (r.stderr or r.stdout or "zellij said no").strip()[:200]}))
                time.sleep(0.15)          # the paste lands before its Enter: an agent reads it whole first
            deck.poke(pid if sess == session else sess)
            return self.send(200, '{"ok":true}')

        def attach(self):
            """A file for the agent in a pane (#183): a pasted picture, a
            dropped or picked file. Into its folder's inbox/ (made with a
            .gitignore of *, so it never lands in a repo), never over one
            that's there; its path from that folder comes back, for the
            message."""
            if (not self.from_face("attach")
                    or self.headers.get("Content-Type", "").split(";")[0].strip() != "application/octet-stream"):
                self.close_connection = True
                return self.send(403, '{"error":"only from the face"}')
            if not gate.types(self.headers.get("Cookie")):
                self.close_connection = True
                return self.send(403, '{"error":"this login only watches"}')
            try:
                n = int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                n = -1
            if not 0 < n <= fileview.UPLOAD_MAX:
                self.close_connection = True
                return self.send(413, json.dumps({"error": "up to %d MB" % (fileview.UPLOAD_MAX // (1024 * 1024))}))
            where = self.query_pane()
            if not where:
                self.close_connection = True
                return
            name, folder, host = agent_at(where[1], where[0])
            if host and name:                # an assistant over ssh (#194): into its folder there
                try:
                    got = send_remote(host, folder, urllib.parse.unquote(self.headers.get("X-File-Name") or ""),
                                      self.rfile, n)
                except fileview.Refused as e:
                    self.close_connection = True
                    return self.send(e.code, json.dumps({"error": e.why}))
                return self.send(200, json.dumps({"path": INBOX + "/" + got, "name": got, "host": host}))
            if not name or not folder or not os.path.isdir(folder):
                self.close_connection = True
                return self.send(409, '{"error":"no assistant runs in that pane now"}')
            box = os.path.join(folder, INBOX)
            try:
                if not os.path.isdir(box):
                    os.mkdir(box, 0o755)
                    with open(os.path.join(box, ".gitignore"), "w") as f:
                        f.write("# files sent from the web face (#183): kept out of git\n*\n")
                got = fileview.write_into(box, urllib.parse.unquote(self.headers.get("X-File-Name") or ""),
                                          self.rfile, n)
            except fileview.Refused as e:
                self.close_connection = True
                return self.send(e.code, json.dumps({"error": e.why}))
            except OSError as e:
                self.close_connection = True
                return self.send(503, json.dumps({"error": e.strerror or "can't write there"}))
            return self.send(200, json.dumps({"path": INBOX + "/" + got, "name": got}))

        def run_start(self):
            """A DECK action, in a session of its own (lib/webrun.py, #148).
            r and u come confirmed: the face asked its yes/no."""
            m = self.asked("run")
            if m is None:
                return
            import panel
            k = m.get("key")
            if not isinstance(k, str) or k not in {a[0] for a in panel.ACTIONS} | {"f", "P"}:
                return self.send(400, '{"error":"no such action"}')
            rid, why = runs.start(k, bool(m.get("confirmed")) and k in CONFIRM)
            if why:
                return self.send(503, json.dumps({"error": why}))
            return self.send(200, json.dumps({"id": rid}))

        def fleet_run(self):
            """A fleet host's action (#184), in a run of its own: upkeep, ssh or
            a container's logs. The page names which; fleetact makes the
            command, and upkeep asks its own question in the console."""
            m = self.asked("fleet")
            if m is None:
                return
            import fleetact
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            cmd, label = fleetact.argv(prof, m.get("host"), m.get("what"), m.get("action"), m.get("container"))
            if cmd is None:
                return self.send(400, json.dumps({"error": label}))
            rid, why = runs.start(label, argv=cmd)
            if why:
                return self.send(503, json.dumps({"error": why}))
            return self.send(200, json.dumps({"id": rid, "label": label}))

        def container_act(self):
            """Restart, stop or start one container, once the face asked (#184)."""
            m = self.asked("fleet")
            if m is None:
                return
            import fleetact
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            ok, said = fleetact.act(prof, m.get("host"), m.get("verb"), m.get("name"))
            return self.send(200 if ok else 409, json.dumps({"ok": ok, "said": said}))

        def setup_page(self, what):
            """SETUP (#189): tunnels, the clipboard, the profile, doctor.
            Reading tunnels, doctor and whether the clipboard is shared:
            any login. The clipboard's text, the profile and every change:
            a login that may type, from the face's own page."""
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            types = gate.types(self.headers.get("Cookie"))
            if what == "tunnels":
                return self.send(200, json.dumps({"tunnels": websetup.tunnels()}))
            if what == "doctor":
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                return self.send(200, json.dumps(websetup.doctor(again=(q.get("again") or [""])[0] == "1")))
            if what == "clip" and self.command != "POST":
                return self.send(200, json.dumps(clip.state(prof, full=types)))
            if what == "profile":
                if not types:
                    return self.send(403, '{"error":"this login only watches: the profile may hold a token"}')
                p = websetup.profile()
                return self.send(200, json.dumps(p)) if p else self.send(404, '{"error":"no profile yet: phosphor init"}')
            if what == "drop":
                return self.setup_drop(prof)
            m = self.asked("setup", websetup.TEXT_MAX)
            if m is None:
                return
            if what == "tunnel":
                ok, said = websetup.tunnel(m.get("host"), bool(m.get("on")))
                return self.send(200 if ok else 409, json.dumps({"ok": ok, "said": said}))
            if what == "clip":
                text = m.get("text")
                why = clip.send(text, prof) if isinstance(text, str) else "text to send"
                return self.send(409 if why else 200, json.dumps({"error": why} if why else {"ok": True}))
            if what == "profile/check":
                return self.send(200, json.dumps(websetup.check(m.get("text"))))
            if what == "profile/save":
                got, why = websetup.save(m.get("text"), m.get("base"))
                return self.send(409 if why else 200, json.dumps({"error": why} if why else got))
            if what == "fix":
                argv = websetup.fix_argv(m.get("fix"))
                if not argv:
                    return self.send(400, '{"error":"no such fix"}')
                rid, why = runs.start(m.get("fix"), argv=argv)
                if why:
                    return self.send(503, json.dumps({"error": why}))
                return self.send(200, json.dumps({"id": rid, "label": m.get("fix")}))
            return self.send(404, '{"error":"no such thing"}')

        def setup_drop(self, prof):
            """A file dropped on SETUP's clipboard (#189): into ~/received,
            as phosphor receive puts it (never over one), its path onto every
            linked screen's clipboard."""
            if (not self.from_face("setup")
                    or self.headers.get("Content-Type", "").split(";")[0].strip() != "application/octet-stream"):
                self.close_connection = True
                return self.send(403, '{"error":"only from the face"}')
            if not gate.types(self.headers.get("Cookie")):
                self.close_connection = True
                return self.send(403, '{"error":"this login only watches"}')
            try:
                n = int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                n = -1
            if not 0 < n <= fileview.UPLOAD_MAX:
                self.close_connection = True
                return self.send(413, json.dumps({"error": "up to %d MB" % (fileview.UPLOAD_MAX // (1024 * 1024))}))
            d = websetup.received()
            try:
                os.makedirs(d, exist_ok=True)
                got = fileview.write_into(d, urllib.parse.unquote(self.headers.get("X-File-Name") or ""), self.rfile, n)
            except fileview.Refused as e:
                self.close_connection = True
                return self.send(e.code, json.dumps({"error": e.why}))
            except OSError as e:
                self.close_connection = True
                return self.send(503, json.dumps({"error": e.strerror or "can't write there"}))
            path = os.path.join(d, got)
            why = clip.send(path, prof)
            return self.send(200, json.dumps({"path": path.replace(os.path.expanduser("~"), "~", 1), "name": got,
                                              "clip": why is None, "why": why}))

        def lab_add(self):
            """ADD on a found tile (#191): a check for that port, into the
            profile under its host (a .bak first). Only a port LAB itself
            found is written."""
            m = self.asked("lab")
            if m is None:
                return
            import lab
            prof = deck.prof if deck.prof is not None else deckconf.load()[0]
            c, why = lab.add(m.get("host"), m.get("port"), demo=bool(((prof or {}).get("deck") or {}).get("demo")))
            if why:
                return self.send(409, json.dumps({"error": why}))
            return self.send(200, json.dumps({"check": c}))

        def notebook(self, export=False):
            """NOTES in the face (#156): the notebook filtered (any login), the
            same as a Markdown file, or a note written (a login that may type,
            from the face's page)."""
            import webnotes
            if self.command == "POST":
                m = self.asked("notes", webnotes.TEXT_MOST)
                if m is None:
                    return
                ok, said = webnotes.write(m)       # notes.append takes the notebook's lock
                return self.send(200 if ok else 400, json.dumps({"ok": ok, "said": said} if ok else {"error": said}))
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if export:
                name, text = webnotes.export(q)
                return self.send(200, text, "text/markdown; charset=utf-8",
                                 [("Content-Disposition", "attachment; filename=\"%s\"" % name)])
            return self.send(200, json.dumps(webnotes.query(q, (q.get("limit") or [""])[0])))

        def workspaces(self, verb, one):
            """WORKSPACES in the face (#188): every workspace, or one on its
            screen (any login); new, open, close or a line in its NOTES.md
            (a login that may type, from the face's page, header `workspace`)."""
            import webspaces
            prof = deckconf.load()[0]
            if one:
                s = webspaces.screen(one, prof)
                return self.send(200, json.dumps(s)) if s else self.send(404, '{"error":"no such workspace"}')
            if not verb:
                return self.send(200, json.dumps(webspaces.listing(prof)))
            m = self.asked("workspace", webspaces.BRIEF_MOST)
            if m is None:
                return
            name = m.get("name") if isinstance(m.get("name"), str) else ""
            if verb == "new":
                ok, got = webspaces.new(m, prof)
                if ok:
                    wtabs.sync()                    # its session starts now, not at the next look
                return self.send(200 if ok else 409, json.dumps(got if ok else {"error": got}))
            if verb == "open":
                ok, got = webspaces.open_(name, prof)
                if ok:
                    wtabs.sync()
                return self.send(200 if ok else 409, json.dumps({"tab": got} if ok else {"error": got}))
            if verb == "note":
                ok, said = webspaces.journal(name, m)
                return self.send(200 if ok else 400, json.dumps({"ok": True, "said": said} if ok else {"error": said}))
            ok, got = webspaces.close(name, m, prof, ended=wtabs.sync)
            if not ok:
                return self.send(409, json.dumps({"error": got}))
            if got["deck"]:                         # its terminal tab: apply closes it, asking nobody
                try:
                    subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "apply", "--json"],
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
                except (subprocess.TimeoutExpired, OSError):
                    got["said"] += "; phosphor apply closes its tab"
            return self.send(200, json.dumps({"ok": True, "said": got["said"]}))

        def tab_add(self):
            """+ in the face (#181): an entry of the + menu as a web-only tab.
            Only its label and note come from the page; what it runs is the
            menu's own."""
            m = self.asked("tab")
            if m is None:
                return
            label, note = m.get("label"), m.get("note")
            if not isinstance(label, str) or not isinstance(note, str):
                return self.send(400, '{"error":"an entry of the + menu"}')
            import webtabs
            prof = deckconf.load()[0]
            if prof is None:
                return self.send(409, json.dumps({"error": "the profile doesn't parse: fix it first"}))
            name, why = webtabs.add(prof, label, note)
            if why:
                return self.send(400 if why.startswith("no such") else 409, json.dumps({"error": why}))
            wtabs.sync()                            # its session now; the next look (TICK) lists it
            return self.send(200, json.dumps({"name": name}))

        def tab_send(self):
            """SEND TO TERMINAL in the face (#180): a web-only tab moved into
            the terminal deck's [[tabs]] (deck.toml.bak first), then
            `phosphor apply`, which opens it there when a screen is attached
            and, asking nobody, restarts nothing and reloads nothing that
            keeps something. Its web session goes with its block."""
            m = self.asked("tab")
            if m is None:
                return
            name = m.get("name")
            if not isinstance(name, str) or not name:
                return self.send(400, '{"error":"a web-only tab\'s name"}')
            import webtabs
            prof = deckconf.load()[0]
            if prof is None:
                return self.send(409, json.dumps({"error": "the profile doesn't parse: fix it first"}))
            if name in {t.get("name") for t in deckconf.effective_tabs(prof)}:
                return self.send(409, json.dumps({"error": "the terminal deck already has %s" % name}))
            if not any(t["name"] == name for t in webtabs.listing(prof)):
                return self.send(404, json.dumps({"error": "no web-only tab named %s" % name}))
            why = webtabs.send(name)
            if why:
                return self.send(409, json.dumps({"error": why}))
            wtabs.sync()                            # its web session goes now
            res = None
            try:
                out = subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "apply", "--json"],
                                     stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120).stdout
                res = json.loads(out.strip().splitlines()[-1])
            except (subprocess.TimeoutExpired, ValueError, IndexError, OSError):
                pass
            return self.send(200, json.dumps({"name": name, "said": webtabs.applied(res, name)}))

        def run_stop(self, rid):
            if self.asked("run") is None:
                return
            if not runs.known(rid):
                return self.send(404, '{"error":"no such action"}')
            runs.stop(rid)
            return self.send(200, '{"ok":true}')

        def proxy(self):
            n = self.length()
            if n > PROXY_MAX:                         # zellij's own pages post a login, no more
                self.close_connection = True
                return self.send(413, '{"error":"too big"}')
            body = self.rfile.read(n) if n > 0 else None
            hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            try:
                c = http.client.HTTPConnection("127.0.0.1", upstream, timeout=30)
                c.request(self.command, self.path, body, hdrs)
                r = c.getresponse()
                data = r.read()
                c.close()
            except OSError:
                return self.send(502, "zellij's web server isn't answering: phosphor web status",
                                 "text/plain; charset=utf-8")
            self.send_response(r.status, r.reason)
            for k, v in r.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def tunnel(self):
            """A websocket: the request as it came, then bytes both ways."""
            try:
                up = socket.create_connection(("127.0.0.1", upstream), timeout=10)
            except OSError:
                return self.send(502, "zellij's web server isn't answering", "text/plain")
            head = "%s %s HTTP/1.1\r\n" % (self.command, self.path)
            head += "".join("%s: %s\r\n" % (k, v) for k, v in self.headers.items()) + "\r\n"
            self.close_connection = True
            me = self.connection
            try:
                # a browser sends nothing more before the 101, so nothing waits in rfile
                up.sendall(head.encode("latin-1"))
                up.settimeout(None); me.settimeout(None)
                while True:
                    r, _, _ = select.select([me, up], [], [], 300)
                    if not r:
                        continue
                    for s in r:
                        data = s.recv(65536)
                        if not data:
                            return
                        (up if s is me else me).sendall(data)
            except OSError:
                return
            finally:
                up.close()

    return H


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve(port=PORT, upstream=UPSTREAM, session=None, prof=None):
    for k in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
        os.environ.pop(k, None)              # its zellij is the deck's, never a pane's own
    if prof is None:
        prof = deckconf.load()[0]
    session = session or ((prof or {}).get("deck") or {}).get("session", "deck")
    deck = Deck(session)
    httpd = Server(("127.0.0.1", port), handler_for(deck, Gate(upstream), upstream, session))
    print("phosphor web face on http://127.0.0.1:%d (session %s, zellij web on %d)" % (port, session, upstream),
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(serve() or 0)
