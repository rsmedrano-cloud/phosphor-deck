"""The web face's own seat in the deck (#155): a zellij client nobody sees,
attached at the browser's size, sitting on the tab the browser shows.

zellij lays a tab out at the size of the smallest client looking at it, and
a tab nobody looks at keeps the size it last had: after a phone, every pane
the face reads was 18 to 50 columns (btop: "Terminal size too small"). A
seat gives the browser a say. On a tab no other screen is on, the shown
pane gets the browser's size; with another screen on that tab the face
doesn't sit down (it would only shrink that screen) and scales the text
instead, and a seat already there gets up when one arrives.

A seat moves by the deck's own GoToTab keys, read from the config the
deck's zellij reads (a CLI go-to-tab moves another client): with no such
key for the tab (past 9, or a modifier other than Alt), it doesn't sit.
It never types anything else: its keys reach zellij's bindings, never a
pane, and it only goes where a binding was found.

    seat = Seat("deck"); why = seat.open(pane_id, cols, rows)   # None: seated
    seat.check()   # False: get up (another screen came, it was moved)
    seat.close()
"""
import fcntl, os, re, signal, struct, subprocess, termios, threading, time
import proc

LOCK = threading.Lock()           # one seat sits down at a time: its client id is the new one
MINE = set()                      # client ids of this process's seats: not "another screen"
COLS, ROWS = (20, 400), (8, 200)  # what a seat accepts


def clamp(n, lo_hi):
    return max(lo_hi[0], min(lo_hi[1], int(n)))


def tab_keys(text):
    """{tab number: the bytes a terminal sends for its key} from a zellij
    config's locked-mode binds (`bind "Alt 3" { GoToTab 3; }`). Alt + one
    character only: that's ESC then the character in any terminal."""
    out = {}
    for m in re.finditer(r"(?m)^\s*locked\b[^{\n]*\{", text):
        depth, i = 1, m.end()
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        body = re.sub(r"(?m)//.*$", "", text[m.end():i])
        for k, n in re.findall(r'bind\s+"([^"]+)"\s*\{\s*GoToTab\s+(\d+)\s*;\s*\}', body):
            km = re.fullmatch(r"Alt (\S)", k)
            if km:
                out[int(n)] = b"\x1b" + km.group(1).encode()
    return out


class Seat:
    def __init__(self, session, config=None, env=None):
        self.session = session
        self.config = config or os.path.expanduser("~/.config/zellij/config.kdl")
        base = env if env is not None else os.environ
        # never the deck's own session variables: a face started in a pane would attach nested
        self.env = {k: v for k, v in base.items() if k not in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID")}
        self.env.setdefault("TERM", "xterm-256color")
        self.p = self.fd = self.cid = self.tab = None
        self.size = (0, 0)
        self.why = None                    # why open() didn't sit, None before it was asked

    # ── what zellij says ──────────────────────────────────────
    def layout(self):
        """({pane key: tab_id}, {tab_id: position}, {pane id: (cols, rows)}),
        None when zellij doesn't answer. A pane key is zellij's own
        `terminal_N` / `plugin_N`, as list-clients names the focused one."""
        panes = proc.listing(self.session, "list-panes", "-a", "-j", wait=2)
        tabs = proc.listing(self.session, "list-tabs", "-j", wait=2)
        if not panes or not tabs:
            return None
        where = {("plugin_%d" if p.get("is_plugin") else "terminal_%d") % p["id"]: p.get("tab_id") for p in panes}
        size = {p["id"]: (p.get("pane_content_columns") or 0, p.get("pane_content_rows") or 0)
                for p in panes if not p.get("is_plugin")}
        return where, {t.get("tab_id"): t.get("position", 0) for t in tabs}, size

    def clients(self):
        """{client id: its focused pane key}, None when zellij doesn't answer."""
        got = proc.clients(self.session, wait=3)
        if got is None:
            return None
        return {f[0]: f[1] for f in (l.split() for l in got) if len(f) >= 2}

    def others(self, cl, where, tab):
        return [c for c, pk in cl.items() if c not in MINE and c != self.cid and where.get(pk) == tab]

    # ── sitting down ──────────────────────────────────────────
    def open(self, pane_id, cols, rows):
        """Sit on pane_id's tab so that pane is cols x rows. None when seated,
        else why not (nothing is left attached then)."""
        cols, rows = clamp(cols, COLS), clamp(rows, ROWS)
        try:
            keys = tab_keys(open(self.config).read())
        except OSError:
            return "no zellij config to read the tab keys from"
        with LOCK:
            lay = self.layout()
            if not lay:
                return "zellij didn't answer"
            where, pos, _ = lay
            tab = where.get("terminal_%d" % pane_id)
            if tab is None:
                return "no such pane"
            key = keys.get(pos.get(tab, -1) + 1)
            if not key:
                return "no key goes to that tab"
            cl = self.clients()
            if cl is None:
                return "zellij didn't answer"
            if self.others(cl, where, tab):
                return "another screen is on that tab"
            if not self.spawn(cols, rows):
                return "zellij wouldn't attach"
            end = time.time() + 8
            while time.time() < end and not self.cid:
                now = self.clients() or {}
                new = [c for c in now if c not in cl and c not in MINE]
                if len(new) == 1:
                    self.cid = new[0]
                elif self.p.poll() is not None:
                    break
                else:
                    time.sleep(0.2)
            if not self.cid:
                self.close()
                return "zellij wouldn't attach"
            MINE.add(self.cid)
            self.tab = tab
            if not self.goto(key, where, tab):
                self.close()
                return "couldn't get to the tab"
        self.fit(pane_id, cols, rows)
        return None

    def spawn(self, cols, rows):
        zj = proc.zellij()
        if not zj:
            return False
        master, slave = os.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        try:
            self.p = subprocess.Popen([zj, "attach", self.session], stdin=slave, stdout=slave, stderr=slave,
                                      env=self.env, start_new_session=True, close_fds=True)
        except OSError:
            os.close(master); os.close(slave)
            return False
        os.close(slave)
        self.fd, self.size = master, (cols, rows)
        threading.Thread(target=self.drain, args=(master,), daemon=True).start()
        return True

    def drain(self, fd):
        """What the client draws goes nowhere: the face reads panes with dump-screen."""
        try:
            while os.read(fd, 65536):
                pass
        except OSError:
            pass

    def on(self, cl, where):
        return where.get((cl or {}).get(self.cid))

    def goto(self, key, where, tab):
        for _ in range(3):
            os.write(self.fd, key)
            end = time.time() + 2
            while time.time() < end:
                if self.on(self.clients(), where) == tab:
                    return True
                time.sleep(0.2)
        return False

    def resize(self, cols, rows):
        cols, rows = clamp(cols, COLS), clamp(rows, ROWS)
        if (cols, rows) == self.size or self.fd is None:
            return
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.size = (cols, rows)
        try:
            os.kill(self.p.pid, signal.SIGWINCH)   # not its controlling tty: say it ourselves
        except OSError:
            pass

    def fit(self, pane_id, cols, rows):
        """The tab is the seat's size; the pane, its share of it (frames, a
        bar, other panes): grow the seat until the pane itself is cols x rows."""
        last = None
        for _ in range(3):
            end = time.time() + 2
            got = None
            while time.time() < end:
                lay = self.layout()
                got = lay and lay[2].get(pane_id)
                if got and got != last and got[0] and got[1]:
                    break
                time.sleep(0.25)
            if not got or not got[0] or not got[1]:
                return
            last = got
            if abs(got[0] - cols) <= 1 and abs(got[1] - rows) <= 1:
                return
            c, r = self.size
            self.resize(round(c * cols / got[0]), r + (rows - got[1]))

    # ── staying, getting up ───────────────────────────────────
    def check(self):
        """Still seated, alone on its tab (other seats aside)? False: close it."""
        if self.p is None or self.p.poll() is not None:
            return False
        lay, cl = self.layout(), self.clients()
        if lay is None or cl is None:
            return True                       # zellij busy: no news isn't bad news
        where = lay[0]
        if self.cid not in cl:
            return False
        return self.on(cl, where) == self.tab and not self.others(cl, where, self.tab)

    def close(self):
        """Detach: only the client this seat started, by its own pid."""
        p, fd, cid = self.p, self.fd, self.cid
        self.p = self.fd = self.cid = self.tab = None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill(); p.wait(3)
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        MINE.discard(cid)
