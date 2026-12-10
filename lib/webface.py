"""phosphor web serve - the web face: the deck's tabs in a browser (#145).

`phosphor web on` runs it (the user unit phosphor-web.service) on
127.0.0.1:8083 and points `tailscale serve` at it: tailnet only, never
funnel. It draws the deck at web quality; the only thing it changes is
what you type into a pane it shows (#147).

    /                      the face (share/web), a page that holds no data
    /face/*                its script, style, manifest and icon
    /face/api/state        the deck as JSON: tabs, SYS's cards, the notebook
    /face/api/events       the same, pushed again when it changes (SSE)
    /face/api/pane/ID      what one pane shows, line by line (SSE)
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
import hashlib, http.client, json, os, re, select, socket, sqlite3, subprocess, sys, threading, time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import REPO, PALETTES, ALIASES
import deckconf, proc

PORT = 8083                       # the face; tailscale serve points here
UPSTREAM = 8082                   # zellij's web client (lib/web.py's LOCAL)
UNIT = "phosphor-web.service"
WEB = os.path.join(REPO, "share", "web")
FILES = {"/": "index.html", "/face/face.js": "face.js", "/face/face.css": "face.css",
         "/face/manifest.webmanifest": "manifest.webmanifest", "/face/icon.svg": "icon.svg"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".webmanifest": "application/manifest+json",
         ".svg": "image/svg+xml"}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
       "trailer", "transfer-encoding", "upgrade", "content-length"}
GATE_TTL = 30                     # seconds a cookie zellij accepted is believed
TICK = 3                          # seconds between looks at the deck
LAST_EVERY = 10                   # seconds between each tab's last line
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
# deck tools drawn natively: those with a card, and the dashboards built of them
DASH = {"panel", "dash", "home", "glance", "adjutant"}
CARDS = ("fleet", "services", "ci", "screens", "usage", "web")
# viewers the face draws from data of its own instead of streaming their pane
DRAWS = {"btop": "system", "htop": "system", "top": "system", "glances": "system",
         "btm": "system", "bottom": "system",           # btop's place (#159)
         "ctop": "containers", "lazydocker": "containers", "oxker": "containers"}   # ctop's (#160)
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
            return False                         # zellij isn't answering: no way to tell, nothing kept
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
    if isinstance(v, list):
        items = [card.item(x) for x in v]
    elif isinstance(v, dict) and v and all(isinstance(x, dict) for x in v.values()):
        items = [card.item(x, k) for k, x in v.items()]
    else:
        return []
    out = []
    for (what, how), x in zip(items, list(v.values()) if isinstance(v, dict) else v):
        if not what:
            continue
        r = {"name": what, "note": how, "st": state_of(how)}
        if name == "fleet" and isinstance(x, dict):
            if isinstance(x.get("cpu"), (int, float)):
                r["pct"] = int(x["cpu"])
            m = x.get("memory") or {}
            bits = []
            if m.get("total_mb"):
                bits.append("mem %d%%" % (100 * m.get("used_mb", 0) // m["total_mb"]))
            if x.get("uptime"):
                bits.append("up " + str(x["uptime"]))
            r["note"] = " · ".join(bits) if x.get("ok", True) and bits else (how or "down")
            r["st"] = "ok" if x.get("ok", True) else "bad"
        out.append(r)
    return out[:n]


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

def draws(spec, k):
    """(view, host) when the face draws this pane from data of its own:
    btop's place, ctop's on the brain, `phosphor containers HOST` on HOST."""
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
        self.live = None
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

    def kind_of(self, pane):
        """(program, tool, holds) of a pane: its command line asked once."""
        import apply
        # asked again now and then: a deck the watchdog brought back numbers its panes anew
        pid, now = pane["id"], time.time()
        key = (pid, pane.get("tab_id"), pane.get("terminal_command"))
        hit = self.argv.get(key)
        if not hit or now - hit[0] > 60:
            cmd = (pane.get("terminal_command") or "").split()
            argv = cmd or __import__("hotswap").argv_of(self.session, pid) or []
            prog, tool = apply.program(argv)
            hit = self.argv[key] = (now, (prog, tool, apply.holds(argv) if argv else "shell"))
        return hit[1]

    def last_line(self, pane_id):
        now = time.time()
        if now - self.last_t.get(pane_id, 0) >= LAST_EVERY:
            text = proc.screen(self.session, "terminal_%d" % pane_id) or ""
            lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
            lines = [l for l in lines if l]
            self.last[pane_id], self.last_t[pane_id] = (lines[-1][:160] if lines else ""), now
        return self.last.get(pane_id, "")

    def cards(self):
        import card
        if self.live is None:
            self.live = card.Live(list(CARDS), every=15)
        out = {}
        for n in CARDS:
            v, short, why = self.live.got.get(n, (None, None, None))
            out[n] = {"short": short, "why": why, "rows": rows_of(n, v)}
        return out

    def match(self, specs, zpanes):
        """The zellij pane running each profile pane, or None: by what it
        runs, in order; what's left over by position when the counts agree."""
        free = list(zpanes)
        got = [None] * len(specs)
        for i, (_, (prog, tool, _k)) in enumerate(specs):
            for z in free:
                zk = self.kind_of(z)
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
        cards = self.cards()
        want = lk["tabs"]
        out = []
        for t in deckconf.effective_tabs(prof):
            name = t.get("name")
            if not isinstance(name, str) or not name or (want and name not in want) \
                    or any(x["name"] == name for x in out):
                continue
            specs = [(sp, spec_kind(sp, prof)) for sp in leaves(t.get("panes"))]
            kind = tab_kind([k[2] for _, k in specs])
            if kind == "view" and not lk["views"] and not any(draws(sp, k)[0] for sp, k in specs):
                continue
            zt = byname.get(name)
            mine = [p for p in zpanes if zt and p.get("tab_id") == zt.get("tab_id")]
            zs = self.match(specs, mine)
            panes = [{"id": z["id"] if z else None,
                      "prog": (k[1] if k[0] == "phosphor" else k[0]) or "shell",
                      "keeps": k[2] == "live", "draws": draws(sp, k)[0], "on": draws(sp, k)[1], "rows": z.get("pane_content_rows") if z else None,
                      "cols": z.get("pane_content_columns") if z else None,
                      "_area": (z.get("pane_rows", 0) * z.get("pane_columns", 0)) if z else -1}
                     for (sp, k), z in zip(specs, zs)]
            # the one a tab opens on first: what the web draws (#165), then the biggest
            panes.sort(key=lambda p: (not p["draws"], -p["_area"]))
            for p in panes:
                del p["_area"]
            light = "idle"
            if any(z and z.get("exited") and z.get("exit_status") not in (0, None) for z in zs):
                light = "bad"
            elif zt and (zt.get("has_bell_notification") or "●" in (zt.get("name") or "")):
                light = "warn"
            if kind == "deck":
                light = {"red": "bad", "amber": "warn", "green": "ok"}.get(g.get("status"), light)
                w = g.get("worst")
                last = ("%s: %s" % (w["host"], w["detail"])) if w else "all well"
            elif kind == "notes":
                es = notes.entries()
                last = ("%s · %s" % (es[0]["kind"], es[0]["title"] or es[0]["body"][:120])) if es else "an empty notebook"
            elif not up:
                last = "the engine is down"
            elif not zt:
                last = "not in the running deck yet: phosphor apply"
            else:
                main = next((p for p in panes if p["id"] is not None), None)
                last = self.last_line(main["id"]) if main else ""
            out.append({"id": zt.get("tab_id") if zt else None, "name": name, "kind": kind, "light": light,
                        "what": " · ".join(dict.fromkeys(p["prog"] for p in panes)) or "—", "last": last,
                        "panes": panes})
        if want:
            out.sort(key=lambda t: want.index(t["name"]))
        alerts = [{"st": "bad" if p.get("down") else "warn", "who": p["host"], "what": p["detail"]}
                  for p in (g.get("fleet") or {}).get("problems", [])]
        alerts += [{"st": "warn", "who": n, "what": c["why"]} for n, c in cards.items() if c["why"]]
        if g.get("mentions"):
            alerts.append({"st": "warn", "who": "mentions", "what": "%d unread" % g["mentions"]})
        es = notes.entries()[:40]
        new = {"up": up, "session": self.session, "look": lk, "status": g.get("status"),
               "tabs": out, "cards": cards, "alerts": alerts,
               "fleet": {"ok": (g.get("fleet") or {}).get("ok", 0), "total": (g.get("fleet") or {}).get("total", 0)},
               "notes": [{"kind": e["kind"], "when": e["when"], "by": e["by"], "tab": e["tab"],
                          "title": e["title"], "body": e["body"][:2000]} for e in es],
               "todos": g.get("todos", 0), "mentions": g.get("mentions", 0)}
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

    def type_into(self, pane_id, text, keys):
        """Text, then keys, into one pane by its id; zellij's error or None."""
        pane = "terminal_%d" % pane_id
        for args in ((("write-chars", "-p", pane, "--", text),) if text else ()) + \
                    ((("send-keys", "-p", pane) + tuple(keys),) if keys else ()):
            r = proc.action(self.session, args, 8)
            if r.returncode != 0 and "no active session" in (r.stderr or r.stdout or ""):
                time.sleep(0.2)          # under load zellij's CLI now and then misses a live session (#113, #151):
                r = proc.action(self.session, args, 8)   # it never reached the pane, so once more is safe
            if r.returncode != 0:
                return (r.stderr or r.stdout or "zellij said no").strip()[:200]
        self.poke(pane_id)
        return None

    def pane_ok(self, pane_id):
        """Only a pane of a tab the face shows can be streamed."""
        return any(p["id"] == pane_id for t in self.state.get("tabs", []) for p in t["panes"])


# ── the server ─────────────────────────────────────────────────
def handler_for(deck, gate, upstream, session):
    streams = threading.BoundedSemaphore(MAX_PANES)

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "phosphor-face"

        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json", extra=()):
            if isinstance(body, str):
                body = body.encode()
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
                if self.command != ("POST" if typing else "GET"):
                    return self.send(405, '{"error":"not that way"}')
                if not gate.ok(self.headers.get("Cookie")):
                    return self.send(401, '{"error":"log in"}')
                deck.touch()
                if typing:
                    return self.keys(int(typing.group(1)))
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
                if path == "/face/api/containers":
                    import ctrview
                    from urllib.parse import parse_qs, urlsplit
                    host = (parse_qs(urlsplit(self.path).query).get("host") or [None])[0] or None
                    r = ctrview.read(deck.prof if deck.prof is not None else deckconf.load()[0], host)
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
            self.send(200, body, TYPES[os.path.splitext(name)[1]],
                      [("Content-Security-Policy", CSP), ("Referrer-Policy", "no-referrer")])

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

        def keys(self, pid):
            """Typing in a pane. Only from the face's own page: JSON with its
            header (a cross-site form can send neither without asking first,
            and nothing here answers that), and an Origin, if any, that is
            this host."""
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if 0 < n <= 4 * TEXT_MAX + 1024 else b""
            origin = urllib.parse.urlsplit(self.headers.get("Origin", "")).netloc
            hosts = {self.headers.get("Host", ""), self.headers.get("X-Forwarded-Host", "")} - {""}
            if (self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json"
                    or self.headers.get("X-Phosphor-Face") != "type" or (origin and origin not in hosts)):
                return self.send(403, '{"error":"only from the face"}')
            if not gate.types(self.headers.get("Cookie")):
                return self.send(403, '{"error":"this login only watches"}')
            if deck.version == 0:
                deck.wait(0, 8)
            if not deck.pane_ok(pid):
                return self.send(404, '{"error":"no such pane"}')
            try:
                m = json.loads(body or b"null")
            except ValueError:
                m = None
            text = m.get("text", "") if isinstance(m, dict) else None
            keys = m.get("keys", []) if isinstance(m, dict) else None
            if (not isinstance(text, str) or len(text) > TEXT_MAX
                    or any(ord(c) < 32 or 127 <= ord(c) < 160 for c in text)
                    or not isinstance(keys, list) or len(keys) > 32 or any(k not in KEYS for k in keys)
                    or not (text or keys)):
                return self.send(400, json.dumps({"error": "printable text and keys from the list",
                                                  "keys": list(KEYS)}))
            why = deck.type_into(pid, text, keys)
            if why:
                return self.send(502, json.dumps({"error": why}))
            return self.send(200, '{"ok":true}')

        def pane(self, pid):
            """What the pane shows, read once a second and sent when it changed.
            Not `zellij subscribe`: zellij renders, and so reports, only the
            panes a client is looking at, and the face's tab is nearly always
            one no screen has open (#150). dump-screen reads the pane's grid,
            kept current either way."""
            if deck.version == 0:
                deck.wait(0, 8)
            if not deck.pane_ok(pid):
                return self.send(404, '{"error":"no such pane"}')
            if not streams.acquire(blocking=False):
                return self.send(503, '{"error":"too many panes open"}')
            try:
                self.sse_head()
                last, quiet, poked, hot = None, 0.0, deck.nap(pid, None, 0), 0
                while True:
                    deck.touch()
                    text = proc.screen(session, "terminal_%d" % pid, "--ansi", wait=1.0)
                    if text is None:                        # the pane, or the deck, is gone
                        self.wfile.write(b"event: gone\ndata: {}\n\n"); self.wfile.flush()
                        return
                    if text and text != last:
                        last, quiet = text, 0.0
                        msg = {"pane_id": pid, "viewport": text.rstrip("\n").split("\n")}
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

        def proxy(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else None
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
