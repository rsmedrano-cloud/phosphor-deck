"""Tabs only the web face has (#181).

The face's + adds one from the same entries as the terminal deck's + menu
(lib/newtab.py): a shell, a fleet machine, an assistant, your apps.toml and
panels, the deck's tools. It goes into the profile under the face's own
section, never among [[tabs]]:

    [[screens.web.extra]]
    name  = "LAZYGIT"
    panes = [ { cmd = "lazygit" } ]

so nothing that builds the terminal deck (gen, apply, keep, edit) sees it.
"Send to terminal" (#180) moves the block into [[tabs]].

Each one's panes run in a zellij session of its own, SESSION-web-NAME, made
in the background with no screen attached (lib/webrun.py's way: a systemd
--user scope when there's a bus, the ZELLIJ variables out of its way). It
keeps its state like a terminal tab does; it goes when its block does. Only
sessions with that prefix are ever touched.

They go with the deck (#190): `phosphor down` and `phosphor web off` end
them (end_all), and while the deck stays put down the face makes none; up,
or the face coming back, brings them back. `restart` leaves them: each is a
zellij server of its own that the deck's restart doesn't need to stop, and
its shells keep what they had."""
import json, os, re, tempfile, threading, time
import deckconf, proc

EVERY = 10           # seconds between looks at the profile and the sessions


def free_name(base, names):
    """base, or base2, base3...: a name no tab has, whose slug no tab's
    slug is either (a session's last word). The number goes inside slug()'s
    24, or it's cut off and the name never stops colliding (#203)."""
    import newtab
    name, i = newtab.unique(base, names), 2
    taken = {slug(n) for n in names if isinstance(n, str)}
    while slug(name) in taken:
        tail, cut = str(i), base
        while cut and not slug(cut + tail).endswith(tail):
            cut = cut[:-1]
        name = cut + tail; i += 1
    return name


def slug(name):
    """A tab's name as a session's last word: lowercase letters, digits, dashes."""
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:24] or "tab"


def session_of(deck_session, name):
    return deck_session + "-web-" + slug(name)


def listing(prof):
    """[[screens.web.extra]]'s tabs the face shows: named, with panes, not
    a name the deck's own tabs already use, one per name and per session."""
    w = ((prof or {}).get("screens") or {}).get("web") or {}
    extra = w.get("extra") if isinstance(w, dict) else None
    taken = {t.get("name") for t in deckconf.effective_tabs(prof or {})}
    out, slugs = [], set()
    for t in extra if isinstance(extra, list) else []:
        if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"] \
                or not isinstance(t.get("panes"), list) or not t["panes"]:
            continue
        if t["name"] in taken or slug(t["name"]) in slugs:
            continue
        taken.add(t["name"]); slugs.add(slug(t["name"]))
        out.append(t)
    return out


# ── adding one: the + menu's entries ──────────────────────────
def entries(prof):
    """[(label, note, tab name, spec)] the face's + offers: the terminal's
    + menu, less what needs a question first (a layout, a workspace) or a
    picker of its own (cards)."""
    import newtab
    out = []
    for label, note, name, _argv, spec in newtab.entries(prof) + newtab.deck_tools(prof):
        if spec is None or "dash" in spec:
            continue
        out.append((label, note, name, spec))
    return out


def catalog(prof):
    return [{"label": l, "note": n, "name": t} for l, n, t, _ in entries(prof)]


def block(name, spec):
    import keep
    return "[[screens.web.extra]]\nname  = %s\npanes = [ %s ]\n" % (keep.val(name), keep.inline(spec) if spec else "{}")


def add(prof, label, note, p=None):
    """The entry (label, note) as a web-only tab, written into the profile
    (deck.toml.bak first). (its name, None) or (None, why)."""
    hit = next((e for e in entries(prof) if e[0] == label and e[1] == note), None)
    if not hit:
        return None, "no such entry in the + menu"
    p = p or deckconf.path()
    if deckconf.example() or not os.path.exists(p):
        return None, "there's no profile yet: phosphor init"
    text = open(p).read()
    try:
        now = deckconf.tomllib.loads(text)
    except Exception:
        return None, "the profile doesn't parse: fix it first"
    names = {t.get("name") for t in deckconf.effective_tabs(now)}
    w = (now.get("screens") or {}).get("web") or {}
    names |= {t.get("name") for t in (w.get("extra") or []) if isinstance(t, dict)} if isinstance(w, dict) else set()
    name = free_name(hit[2], names)
    new = text.rstrip("\n") + "\n\n" + block(name, hit[3])
    ok = lambda pr: any(t.get("name") == name for t in listing(pr))
    err = deckconf.write_profile(new, ok, expect=text, p=p)
    return (None, err) if err else (name, None)


# ── sending one to the terminal deck (#180) ───────────────────
def send(name, p=None):
    """The web-only tab NAME into the terminal deck: its block moved as
    written (its comments too), [[screens.web.extra]] becoming [[tabs]],
    after the last [[tabs]] block (deck.toml.bak first). Its web session
    goes with the block (the Keeper); the caller applies. None, or why not."""
    given, p = p, p or deckconf.path()
    if (not given and deckconf.example()) or not os.path.exists(p):
        return "there's no profile yet: phosphor init"
    text = open(p).read()
    try:
        now = deckconf.tomllib.loads(text)
    except Exception:
        return "the profile doesn't parse: fix it first"
    if name in {t.get("name") for t in deckconf.effective_tabs(now)}:
        return "the terminal deck already has %s" % name
    hit = [s for s in deckconf.spans(text, "[[screens.web.extra]]") if s[0] == name]
    if not hit:
        return "no web-only tab named %s" % name
    _, i, end = hit[0]
    lines = text.split("\n")
    body = ["[[tabs]]"] + lines[i + 1:end]
    if end < len(lines) and not lines[end].strip():
        end += 1                             # and the blank line after it
    rest = lines[:i] + lines[end:]
    last = deckconf.spans("\n".join(rest), "[[tabs]]")
    if last:
        at = last[-1][2]
        rest = rest[:at] + [""] + body + rest[at:]
    else:
        while rest and not rest[-1].strip():
            rest.pop()
        rest += [""] + body + [""]
    new = "\n".join(rest)

    def ok(pr):
        w = (pr.get("screens") or {}).get("web") or {}
        return any(t.get("name") == name for t in pr.get("tabs", [])) and \
            not any(isinstance(t, dict) and t.get("name") == name for t in (w.get("extra") or []))
    return deckconf.write_profile(new, ok, expect=text, p=p)


def applied(res, name):
    """What `phosphor apply --json` did about the sent tab, in a line."""
    if not res or not res.get("ok"):
        return "in the terminal deck's profile; apply didn't go through: phosphor apply"
    pend = res.get("pending") or {}
    if name in (res.get("opened") or []):
        said = "opened in the terminal deck"
    elif name in (pend.get("tabs") or []):
        said = "in the terminal deck's profile: it opens once a screen is attached (f in the DECK tab)"
    elif pend.get("restart"):            # apply stops before the tabs when a restart is due
        return "in the terminal deck's profile: it opens with the restart the deck is waiting for " \
               "(%s; f in the DECK tab)" % "; ".join(pend["restart"])[:120]
    else:
        said = "in the terminal deck's profile: it opens when the deck starts"
    if pend.get("restart"):
        said += "; a restart is pending for other changes: phosphor apply"
    return said


# ── their sessions ────────────────────────────────────────────
def layout(tab, prof):
    """One tab, nothing around it: no tab bar, no key bar."""
    import gen
    return "layout {\n%s\n}\n" % gen.tab_body(tab, gen.Ctx(prof or {}), 4)


def end_all(deck_session, zj=None):
    """End every web-only tab's session of this deck, and nothing else: the
    names ended. `phosphor down` and `web off` (#190)."""
    k = Keeper(deck_session, zj=zj, loop=False)
    if not k.zj:
        return []
    with k.lock:
        ls = k.sessions()
        for name in sorted(ls):
            k.end(name)
    return sorted(ls)


class Keeper:
    """Keeps a session up for each web-only tab, and none for a tab that's gone."""

    def __init__(self, session, zj=None, loop=True):
        self.session = session
        self.prefix = session + "-web-"
        self.zj = zj or proc.zellij()
        self.lock = threading.Lock()
        self.known = None          # what the last look found: None before the first
        self.dir = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "phosphor-web-tabs")
        if loop and self.zj:
            threading.Thread(target=self.loop, daemon=True).start()

    def sess(self, name):
        return self.prefix + slug(name)     # session_of

    def sessions(self):
        """Session name -> exited?, for this prefix only."""
        out = proc.run([self.zj, "list-sessions", "-n"], timeout=10).stdout or ""
        got = {}
        for line in out.splitlines():
            name = line.split(" ", 1)[0]
            if name.startswith(self.prefix) and re.fullmatch(r"[a-z0-9-]+", name[len(self.prefix):]):
                got[name] = "EXITED" in line
        return got

    def sync(self, prof=None):
        """Make what's missing, end what's no longer wanted. A profile that
        doesn't parse changes nothing: a half-saved edit ends no tab."""
        if not self.zj:
            return
        if prof is None:
            prof = deckconf.load()[0]
            if prof is None:
                return
        want = {self.sess(t["name"]): t for t in listing(prof)}
        if want and deckconf.put_down(self.session):
            want = {}                               # down with the deck until up (#190)
        with self.lock:
            if not want and self.known == set():
                return                              # nothing to keep, nothing left: zellij isn't asked
            ls = self.sessions()
            for name, dead in ls.items():
                if dead:                            # a dead one stays in zellij's cache
                    proc.run([self.zj, "delete-session", name], timeout=10)
            live = {n for n, dead in ls.items() if not dead}
            for name in sorted(live - set(want)):
                self.end(name)
            for name, tab in want.items():
                # list-sessions leaves out a live one under load (#137): its server is looked for before
                # making it (not dump-screen: about a missing session it can answer with the session list)
                if name not in live and deckconf.session_started(name) is None:
                    self.start(name, tab, prof)
            self.known = set(want)

    def start(self, name, tab, prof):
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        lay = os.path.join(self.dir, name + ".kdl")
        with open(lay, "w") as f:
            f.write(layout(tab, prof))
        cmd = [self.zj, "--layout", lay, "attach", "--create-background", name,
               "options", "--session-serialization", "false"]
        import gen
        env = {k: v for k, v in os.environ.items() if not k.startswith("ZELLIJ") or k == "ZELLIJ_SOCKET_DIR"}
        ed = deckconf.editor(prof)
        env.update(PATH=gen.deck_path(env=env), SHELL=deckconf.shell(prof), EDITOR=ed, VISUAL=ed,
                   TERM=env.get("TERM") or "xterm-256color")
        scope = deckconf.exe("systemd-run")
        if scope and os.environ.get("PHOSPHOR_WEB_NO_SCOPE") != "1":
            r = proc.run([scope, "--user", "--scope", "--quiet", "--collect", "--"] + cmd,
                         timeout=30, env=env, cwd=os.path.expanduser("~"))
            if r.returncode == 0:
                return True
        r = proc.run(cmd, timeout=30, env=env, cwd=os.path.expanduser("~"))
        return r.returncode == 0

    def end(self, name):
        """One web-only tab's session, and only it."""
        if not name.startswith(self.prefix):
            return
        proc.run([self.zj, "kill-session", name], timeout=10)
        proc.run([self.zj, "delete-session", name], timeout=10)
        try:
            os.remove(os.path.join(self.dir, name + ".kdl"))
        except OSError:
            pass

    def loop(self):
        while True:
            try:
                self.sync()
            except Exception as e:                   # one bad look never ends the face
                import dlog
                dlog.event_throttled("WEB", "web-tabs-failed", str(e)[:80])
            time.sleep(EVERY)
