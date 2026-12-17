"""The web face's SETUP page (#189): the deck's own plumbing, from a browser.

- tunnels: `phosphor tunnel`'s list (up, down, off; each forward listening
  or not), and its on/off, as the panel's Enter does it.
- the clipboard: while a browser has SETUP open, the face is one more
  clipsync link (Clip): what another screen copies shows there, what you
  paste goes to every linked screen. Nothing kept: the latest clip, in
  memory, until the link goes (IDLE seconds after the last look). A file
  dropped there goes into ~/received, as `phosphor receive` would put it,
  and its path onto the clipboard.
- the profile: deck.toml as text, checked (it parses, profcheck's problems,
  and what `phosphor apply` would do with it: a dry run against the text,
  nothing written), then saved (write_profile: .bak first, refused when the
  profile changed meanwhile) and applied without --yes: tabs reload, a
  restart or a tab that holds something stays pending.
- doctor: `phosphor doctor --json`, run when a browser asks (one at a
  time, a reading served again for FRESH seconds); an issue whose fix is
  one of FIXES gets a button that runs it in a console of its own.
"""
import base64, json, os, re, socket, subprocess, sys, tempfile, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deckconf
from ui import REPO

PHOSPHOR = os.path.join(REPO, "phosphor")
TEXT_MAX = 512 * 1024          # a profile, in bytes
DOCTOR_FRESH = 30              # seconds a doctor reading is served again
# an issue's fix, as doctor says it, and what runs it: never a free command
FIXES = {"phosphor apply": ["apply"], "phosphor gen": ["gen"], "phosphor migrate": ["migrate"],
         "phosphor update": ["update"], "phosphor voice install": ["voice", "install"]}


# ── tunnels ──────────────────────────────────────────────────────
def tunnels():
    import tunnels as t
    return t.listing()


def tunnel(host, on):
    """(ok, what it said): HOST's tunnels kept up, or stopped and forgotten."""
    import tunnels as t
    if not isinstance(host, str) or host not in {x["host"] for x in t.listing()}:
        return False, "no such tunnel"
    return t.quietly(t.on if on else t.off, host)


# ── the clipboard ────────────────────────────────────────────────
class Clip:
    """The face as a clipsync link, only while a browser looks (IDLE)."""
    IDLE = 60

    def __init__(self, connect=None):
        self.lock = threading.Lock()
        self.sock, self.last, self.n, self.asked = None, None, 0, 0.0
        self.connect = connect

    def _link(self):
        import clipsync
        with self.lock:
            if self.sock:
                return self.sock
            s = (self.connect or clipsync.connect)()
            if not s:
                return None
            try:
                s.sendall(b"F web\nH web face\n")
            except OSError:
                s.close()
                return None
            self.sock = s
            threading.Thread(target=self._read, args=(s,), daemon=True).start()
            return s

    def _read(self, s):
        buf = b""
        s.settimeout(2)
        try:
            while time.time() - self.asked < self.IDLE:
                try:
                    d = s.recv(65536)
                except socket.timeout:
                    continue
                if not d:
                    break
                buf += d
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.startswith(b"C "):
                        try:
                            text = base64.b64decode(line[2:], validate=True).decode("utf-8")
                        except ValueError:
                            continue
                        self.last, self.n = text, self.n + 1
        except OSError:
            pass
        finally:
            with self.lock:
                if self.sock is s:
                    self.sock = None
            s.close()

    def state(self, prof, full=True):
        """{on, clip, n, screens, max}: clip only for a login that may type
        (full): what's copied isn't what's on screen."""
        import clipsync
        self.asked = time.time()
        on = clipsync.on(prof)
        if on:
            self._link()
        out = {"on": on, "n": self.n, "max": clipsync.cap(prof),
               "screens": [x.get("name") or x.get("from") for x in (clipsync.linked() or []) if x.get("from") != "web"]}
        if full:
            out["clip"] = self.last
        return out

    def send(self, text, prof):
        """None once every linked screen has it, else why not."""
        import clipsync
        if not clipsync.on(prof):
            return "the clipboard isn't shared: [clipboard] sync = true in the profile"
        data = text.encode("utf-8")
        if not data or len(data) > clipsync.cap(prof):
            return "text, up to %d KB" % (clipsync.cap(prof) // 1024)
        self.asked = time.time()
        s = self._link()
        if not s:
            return "the clipboard's hub doesn't answer"
        try:
            with self.lock:
                s.sendall(b"C " + base64.b64encode(data) + b"\n")
        except OSError:
            return "the clipboard's hub went away: try again"
        self.last, self.n = text, self.n + 1
        return None


def received():
    import receive
    return receive.DEFAULT_DIR


# ── the profile ──────────────────────────────────────────────────
def profile():
    """{text, path} of the profile, or None when there's none yet."""
    if deckconf.example():
        return None
    p = deckconf.path()
    try:
        return {"text": open(p).read(), "path": p.replace(os.path.expanduser("~"), "~", 1)}
    except OSError:
        return None


def parsed(text):
    """(profile, None), or (None, why it doesn't parse: TOML's own words)."""
    if deckconf.tomllib is None:
        return None, "no TOML parser on the brain"
    try:
        return deckconf.tomllib.loads(text), None
    except Exception as e:
        return None, str(e)[:200]


PLAN_PY = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import deckconf
real = deckconf.path()
new = deckconf.tomllib.load(open(sys.argv[2], "rb"))
deckconf.load = lambda: (new, real)       # the text in the box, read as if written there
import apply
sys.exit(apply.run(["--dry-run", "--json"]))
"""


def last_json(out):
    for line in reversed((out or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                pass
    return None


def plan(text, run=None):
    """What `phosphor apply` would do with this text as the profile: apply's
    own --dry-run --json, the text standing in for the file. Nothing is
    written anywhere but a temp file. None when it couldn't say."""
    fd, tmp = tempfile.mkstemp(prefix="phosphor-plan-", suffix=".toml")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        r = (run or subprocess.run)([sys.executable, "-c", PLAN_PY, os.path.join(REPO, "lib"), tmp],
                                    capture_output=True, text=True, timeout=60)
        got = last_json(r.stdout)
        return got.get("plan") if got and got.get("ok") else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def check(text, run=None):
    """{ok, error, problems: [[where, what]], plan}: ok when it parses."""
    if not isinstance(text, str) or len(text.encode("utf-8")) > TEXT_MAX:
        return {"ok": False, "error": "text, up to %d KB" % (TEXT_MAX // 1024), "problems": [], "plan": None}
    prof, why = parsed(text)
    if why:
        return {"ok": False, "error": why, "problems": [], "plan": None}
    import profcheck
    try:
        probs = [list(x) for x in profcheck.problems(prof)]
    except Exception as e:
        probs = [["profile", "the check itself failed: %s" % str(e)[:80]]]
    return {"ok": True, "error": None, "problems": probs, "plan": plan(text, run)}


def save(text, base, run=None):
    """(result, None) once written and applied, else (None, why). base is
    the text the browser started from: a profile that changed meanwhile
    isn't written over. The old one goes to deck.toml.bak first; apply
    runs without --yes, so a restart or a tab that holds something is left
    pending, and said so."""
    if deckconf.example():
        return None, "there's no profile yet: phosphor init"
    if not isinstance(text, str) or len(text.encode("utf-8")) > TEXT_MAX:
        return None, "text, up to %d KB" % (TEXT_MAX // 1024)
    _, why = parsed(text)
    if why:
        return None, why
    why = deckconf.write_profile(text, expect=base if isinstance(base, str) else None)
    if why:
        return None, why
    try:
        r = (run or subprocess.run)([sys.executable, PHOSPHOR, "apply", "--json"], capture_output=True, text=True,
                                    timeout=180, stdin=subprocess.DEVNULL)
        got = last_json(r.stdout) or {"ok": False}
    except (OSError, subprocess.SubprocessError) as e:
        got = {"ok": False, "error": str(e)[:120]}
    return {"saved": True, "applied": got}, None


# ── doctor ───────────────────────────────────────────────────────
_doc = {"t": 0.0, "r": None}
_doc_lock = threading.Lock()


def fix_of(issue):
    """The FIXES key an issue ends with ("...: phosphor apply"), or None."""
    m = re.search(r"(phosphor [a-z]+(?: install)?)\s*$", issue or "")
    return m.group(1) if m and m.group(1) in FIXES else None


def doctor(again=False, run=None):
    """doctor --json's reading, each issue with its fix; one run at a time,
    served again for DOCTOR_FRESH seconds unless again."""
    with _doc_lock:
        if _doc["r"] is not None and not again and time.time() - _doc["t"] < DOCTOR_FRESH:
            return _doc["r"]
        try:
            r = (run or subprocess.run)([sys.executable, PHOSPHOR, "doctor", "--json"], capture_output=True, text=True,
                                        timeout=120, stdin=subprocess.DEVNULL)
            got = last_json(r.stdout)
        except (OSError, subprocess.SubprocessError):
            got = None
        if not got:
            got = {"sections": [], "issues": [], "blockers": ["doctor didn't finish"], "exit": 2}
        got["issues"] = [{"text": i, "fix": fix_of(i)} for i in got.get("issues", [])]
        got["blockers"] = [{"text": b, "fix": fix_of(b)} for b in got.get("blockers", [])]
        got["when"] = int(time.time())
        _doc.update(t=time.time(), r=got)
        return got


def fix_argv(fix):
    """The command line a FIX button runs, or None: only FIXES."""
    return [PHOSPHOR] + FIXES[fix] if fix in FIXES else None
