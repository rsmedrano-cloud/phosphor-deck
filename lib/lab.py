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

Discovery (docker proposing tiles) is #191.
"""
import os, re, time, urllib.parse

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
