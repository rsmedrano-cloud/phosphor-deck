"""The web face's LAB page (#182): the lab's front page, Homer's place.

What it serves beside the fleet (the FLEET card's own rows, already in the
face's state):

- services: a tile per [[hosts.checks]] (up or down, the latest round's
  latency, a click opens its UI) and per [services] extra unit (active or
  failed). Read from what the deck's worker already wrote (checks.json)
  and one systemctl look every UNITS_EVERY seconds: the face probes nothing.
- agents: every tab with a pane running an assistant, its folder, and
  whether it waits on you (the tab's bell), works (its screen changed
  since the last look) or idles.

- found (#191): containers with a published port, on the brain and the
  fleet, that no check of their host covers yet: proposed tiles. Read only
  while a browser has LAB open, at most once every FOUND_EVERY seconds per
  host; ADD writes the check into the profile (add()).
"""
import os, re, socket, threading, time, urllib.parse

import checks, deckconf

UNITS_EVERY = 15      # seconds between looks at [services] extra's units
AGENT_EVERY = 5       # seconds between looks at an agent's screen
WORKING = 12          # its screen changed this recently: it's working

_units = {"t": 0.0, "key": None, "rows": []}


def assistants():
    """The assistant CLIs the + menu offers, by binary name."""
    import newtab
    return [b for b, _ in newtab.ASSISTANTS]


def agent_of(spec):
    """The assistant a profile pane runs (claude, codex...), also inside a
    `bash -lc` line (a workspace's), or None."""
    if not isinstance(spec, dict) or "ssh" in spec or "dash" in spec:
        return None
    words = str(spec.get("cmd") or "").split() + [str(a) for a in spec.get("args") or [] if isinstance(a, (str, int))]
    for w in re.split(r"[\s;|&()]+", " ".join(words)):
        b = os.path.basename(w)
        if b in assistants():
            return b
    return None


def opens(check):
    """Where a tile's click goes: the check's own `open`, else a URL
    check's origin (its UI, not the /health it polls); a port: nowhere."""
    o = check.get("open")
    if isinstance(o, str) and o.startswith(("http://", "https://")):
        return o
    u = check.get("url")
    if isinstance(u, str) and u.startswith(("http://", "https://")):
        p = urllib.parse.urlsplit(u)
        return "%s://%s/" % (p.scheme, p.netloc)
    return None


def services(prof, fake=False):
    """[{host, name, kind, st, why, ms, open}]: every polled host's checks,
    in the profile's order, as of the last round; then [services] extra's
    units. st: ok, bad, or idle when no round has seen it yet."""
    out = []
    polled = {n for n, _ in deckconf.fleet_hosts(prof)}
    for h in deckconf.hosts(prof):
        if h.get("name") not in polled or not isinstance(h.get("checks"), list):
            continue
        got = {str(c.get("name")): c for c in checks.results(h["name"])}
        for c in h["checks"]:
            if not isinstance(c, dict) or not (c.get("url") or c.get("port")):
                continue
            n = checks.label(c)
            r = got.get(n)
            st = "idle" if r is None else "ok" if r.get("ok") else "bad"
            ms = r.get("ms") if r and isinstance(r.get("ms"), (int, float)) and not isinstance(r.get("ms"), bool) else None
            out.append({"host": h["name"], "name": n, "kind": "url" if c.get("url") else "port",
                        "st": st, "why": None if r is None else (r.get("err") if st == "bad" else None),
                        "ms": int(ms) if ms is not None and st == "ok" else None,
                        "open": opens(c), "port": c.get("port") if not c.get("url") else None})
    return out + units(prof, fake)


def units(prof, fake=False):
    """[services] extra's units as tiles, looked at every UNITS_EVERY."""
    import services as sv
    want = sv.extra_units(prof) + (sv.DEMO_EXTRA if fake else [])
    key = tuple(want)
    if not want:
        return []
    if key != _units["key"] or time.time() - _units["t"] >= UNITS_EVERY:
        rows = []
        for scope, name, info in sv.fetch(want, fake=fake):
            a, tag = info.get("ActiveState"), sv.classify(info)[1]
            st = "ok" if a == "active" else "bad" if a == "failed" or info.get("LoadState") == "not-found" else "idle"
            rows.append({"host": "brain", "name": sv.label(name), "kind": "unit", "unit": name,
                         "st": st, "why": None if st == "ok" else tag, "ms": None, "open": None})
        _units.update(t=time.time(), key=key, rows=rows)
    return _units["rows"]


class Agents:
    """Which assistant runs in which tab, and whether it's working: each
    agent pane's screen looked at every AGENT_EVERY seconds."""

    def __init__(self, screen):
        self.screen = screen               # (session, pane id) -> its text
        self.seen = {}                     # (session, pane id) -> (text, when it changed, when looked)

    def look(self, sess, pid, now):
        k = (sess, pid)
        text, changed, looked = self.seen.get(k, (None, 0.0, 0.0))
        if now - looked >= AGENT_EVERY:
            new = self.screen(sess, pid) or ""
            if text is not None and new != text:
                changed = now
            text, looked = new, now
            self.seen[k] = (text, changed, looked)
        return text, changed

    def row(self, tab, spec, agent, z, sess, bell, now=None):
        """One agent's tile: {tab, agent, folder, st, changed, last}. st:
        waiting (on you), working, idle, off (no process)."""
        now = now or time.time()
        cwd = spec.get("cwd")
        r = {"tab": tab, "agent": agent, "folder": str(cwd) if isinstance(cwd, str) and cwd else None,
             "st": "off", "changed": None, "last": ""}
        if not z or z.get("exited"):
            r["last"] = "not running"
            return r
        text, changed = self.look(sess, z["id"], now)
        lines = [re.sub(r"\s+", " ", l).strip() for l in (text or "").splitlines()]
        lines = [l for l in lines if l and not re.fullmatch(r"[─━═\-_ ]+", l)]
        r["last"] = lines[-1][:160] if lines else ""
        if bell:
            r["st"] = "waiting"
        elif changed and now - changed < WORKING:
            r["st"] = "working"
        else:
            r["st"] = "idle"
        r["changed"] = int(changed) if changed else None     # an epoch: the page counts the idle time itself
        return r


# ── found: containers no check covers yet (#191) ─────────────────
FOUND_EVERY = 20      # seconds a host's listing is served again instead of read anew
PORTS = r"""
if command -v docker >/dev/null 2>&1 && docker ps -q >/dev/null 2>&1; then e=docker
elif command -v podman >/dev/null 2>&1; then e=podman
else echo ENGINE=; exit 0; fi
echo ENGINE=$e
$e ps --format '{{.Names}}	{{.Ports}}' 2>&1
"""
LOOPBACK = ("127.", "::1", "[::1]", "localhost")
# made-up listings for `phosphor demo`'s made-up machines
DEMO_PORTS = {"nebula": [("jellyfin", "0.0.0.0:8096->8096/tcp, :::8096->8096/tcp"),
                         ("navidrome", "0.0.0.0:4533->4533/tcp"),
                         ("immich-db", "127.0.0.1:5432->5432/tcp")],
              "relay": [("ntfy", "0.0.0.0:8080->80/tcp"), ("adguard", "0.0.0.0:53->53/udp")]}

_found, _found_locks = {}, {}
_found_guard = threading.Lock()


def published(ports):
    """[(bind address, host port)] of an engine's Ports column, tcp only:
    "0.0.0.0:8096->8096/tcp, :::8096->8096/tcp" -> [("0.0.0.0", 8096), ("::", 8096)].
    An exposed port that isn't published (8080/tcp) and a range aren't."""
    out = []
    for part in str(ports or "").split(","):
        m = re.match(r"\s*(.*):(\d+)->\d+(?:/(\w+))?\s*$", part)
        if not m or (m.group(3) or "tcp") != "tcp":
            continue
        port = int(m.group(2))
        if 0 < port < 65536:
            out.append((m.group(1).strip() or "0.0.0.0", port))
    return out


def parse_ports(out):
    """(engine, [(container, ports column)]) of PORTS' output."""
    engine, rows = None, []
    from sanitize import clean
    for line in out.splitlines():
        if engine is None:
            if line.startswith("ENGINE="):
                engine = clean(line[7:].strip())
            continue
        f = line.split("\t")
        if len(f) == 2 and f[0].strip():
            rows.append((clean(f[0]).strip(), clean(f[1]).strip()))
    return engine or "", rows


def listing(name, target, demo=False, run=None):
    """(rows, problem) of one host, read at most once every FOUND_EVERY."""
    with _found_guard:
        lock = _found_locks.setdefault(name, threading.Lock())
    with lock:
        t, got = _found.get(name, (0.0, None))
        if got is not None and time.time() - t < FOUND_EVERY:
            return got
        if demo:
            got = (list(DEMO_PORTS.get(name, [])), "")
        else:
            import containers
            rc, out = (run or containers.run)(target, PORTS, 20)
            engine, rows = parse_ports(out) if rc not in (-1, 255) else ("", [])
            got = (rows, "" if engine else "can't reach it over ssh" if rc in (-1, 255) else "")
        _found[name] = (time.time(), got)
        return got


def covers(h):
    """The ports a host's checks already watch: a port check's, a url's own
    (or 80/443)."""
    out = set()
    for c in h.get("checks") if isinstance(h.get("checks"), list) else []:
        if not isinstance(c, dict):
            continue
        if isinstance(c.get("port"), int) and not isinstance(c["port"], bool):
            out.add(c["port"])
        u = c.get("url")
        if isinstance(u, str) and u.startswith(("http://", "https://")):
            try:
                p = urllib.parse.urlsplit(u)
                out.add(p.port or (443 if p.scheme == "https" else 80))
            except ValueError:
                pass
    return out


def found(prof, demo=False, run=None):
    """{found: [{host, name, port}], problems: [{host, why}], brain}:
    every polled host's published ports no check of it covers, read in
    parallel. A fleet host's port bound to loopback is nobody else's to
    reach: never proposed. brain: False when the brain isn't a [[hosts]]
    entry, so its containers can't get a check."""
    from concurrent.futures import ThreadPoolExecutor
    polled = dict(deckconf.fleet_hosts(prof))
    hs = [h for h in deckconf.hosts(prof) if h.get("name") in polled]
    with ThreadPoolExecutor(max_workers=max(1, min(8, len(hs)))) as pool:
        got = list(pool.map(lambda h: listing(h["name"], polled[h["name"]], demo, run), hs))
    out, problems = [], []
    for h, (rows, why) in zip(hs, got):
        if why:
            problems.append({"host": h["name"], "why": why})
        have, seen = covers(h), set()
        for cname, ports in rows:
            for bind, port in published(ports):
                if port in have or port in seen or (not h.get("local") and bind.startswith(LOOPBACK)):
                    continue
                seen.add(port)
                out.append({"host": h["name"], "name": cname, "port": port})
    brain = any(h.get("local") for h in hs)
    return {"found": out, "problems": problems, "brain": brain}


def host_end(text, host):
    """The line a new [[hosts.checks]] goes before: after the last content
    line of host's [[hosts]] block and its [[hosts.*]] tables. None when
    the profile has no such host."""
    lines, start = text.split("\n"), None
    for i, l in enumerate(lines):
        if deckconf.header(l) != "[[hosts]]":
            continue
        j = i + 1
        while j < len(lines) and not deckconf.header(lines[j]):
            j += 1
        if re.search(r'^\s*name\s*=\s*"%s"\s*(#.*)?$' % re.escape(host), "\n".join(lines[i:j]), re.M):
            start = i
            break
    if start is None:
        return None
    j = start + 1
    while j < len(lines):
        hd = deckconf.header(lines[j])
        if hd and (hd == "[[hosts]]" or not hd.startswith(("[[hosts.", "[hosts."))):
            break
        j += 1
    while j > start + 1 and (not lines[j - 1].strip() or lines[j - 1].lstrip().startswith("#")):
        j -= 1
    return j


def check_for(h, port, name, probe=None):
    """The [[hosts.checks]] for a found port: a url when http:// answers
    there (its tile opens it), else a port check."""
    addr = checks.address(h)
    url = "http://%s:%d/" % ("[%s]" % addr if ":" in addr else addr, port)
    c = {"name": name}
    if (probe or checks.probe)(("url", url)) is None:
        c["url"] = url
        if h.get("local") and addr.startswith(LOOPBACK):   # a phone can't open the brain's loopback
            c["open"] = "http://%s:%d/" % (socket.gethostname(), port)
    else:
        c["port"] = port
    return c


def block(c):
    q = lambda v: '"%s"' % str(v).replace("\\", "\\\\").replace('"', '\\"')
    lines = ["[[hosts.checks]]", "name = %s" % q(c["name"])]
    if "url" in c:
        lines.append("url  = %s" % q(c["url"]))
    else:
        lines.append("port = %d" % c["port"])
    if "open" in c:
        lines.append("open = %s" % q(c["open"]))
    return "\n".join(lines)


def add(host, port, demo=False, probe=None, run=None, path=None):
    """ADD on a found tile: (check, None) once written, else (None, why).
    Only what found() itself proposes is written, never what a request
    names; the profile as it was goes to .bak first."""
    if not isinstance(port, int) or isinstance(port, bool):
        return None, "no such port"
    p = path or deckconf.path()
    try:
        text = open(p).read()
        prof = deckconf.tomllib.loads(text)        # what's written now, not what the caller read
    except Exception:
        return None, "can't read the profile"
    f = next((x for x in found(prof, demo, run)["found"] if x["host"] == host and x["port"] == port), None)
    if f is None:
        return None, "nothing found there now: a check may cover it already"
    h = next(x for x in deckconf.hosts(prof) if x.get("name") == host)
    names = {checks.label(c) for c in h.get("checks") or [] if isinstance(c, dict)} \
        if isinstance(h.get("checks"), list) else set()
    name = f["name"] if f["name"] not in names else "%s :%d" % (f["name"], port)
    c = check_for(h, port, name, probe)
    at = host_end(text, host)
    if at is None:
        return None, "%s's block isn't one LAB can find in the profile" % host
    lines = text.split("\n")
    new = "\n".join(lines[:at] + ["", block(c)] + lines[at:])

    def ok(pr):
        hh = next((x for x in (pr.get("hosts") or []) if x.get("name") == host), {})
        return any(isinstance(x, dict) and x.get("name") == name for x in hh.get("checks") or [])
    why = deckconf.write_profile(new, check=ok, expect=text, p=p)
    if why:
        if "parse" in why or "look right" in why:
            why = "%s's checks are written another way (inline?): add it by hand" % host
        return None, why
    with _found_guard:
        _found.pop(host, None)
    return c, None
