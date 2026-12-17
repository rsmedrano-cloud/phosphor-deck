"""The latency to a pane's own targets for the web face's latency view
(gping's place, #161): the targets out of a gping/ping/mtr pane's args, and
one system `ping` per target while a browser looks. Stdlib only.

The system ping, as gping uses: unprivileged ICMP is off on many brains
(net.ipv4.ping_group_range "1 0"), ping is set up to work anyway. Each reply
lands in the second its icmp_seq was sent in, so a lost one is a gap; a
pinger nobody asked for in IDLE seconds is stopped. Only pids it started."""

import os
import re
import shutil
import subprocess
import threading
import time

import deckconf

RING = 300          # seconds kept per target: what the view can show
WINDOW = 60         # seconds shown when the pane doesn't say (gping's -b does)
GRACE = 2           # a reply later than this is lost
IDLE = 30           # a pinger nobody asked for this long is stopped
RETRY = 10          # a ping that failed (no such host) is started again after this
DEADLINE = 60       # each ping's -w: the longest one outlives the face
MAX = 16            # targets pinged at once, every pane together

# options that take a value, each program's (a positional after one is that value)
VALUES = {
    "gping": {"-b", "--buffer", "-n", "--watch-interval", "-c", "--color", "-i", "--interface",
              "--vertical-margin", "--horizontal-margin"},
    "ping": {"-c", "-i", "-w", "-W", "-s", "-t", "-I", "-l", "-p", "-Q", "-M", "-m", "-F", "-T", "-S", "-e"},
    "mtr": {"-c", "--report-cycles", "-i", "--interval", "-s", "--psize", "-f", "--first-ttl",
            "-m", "--max-ttl", "-a", "--address", "-B", "--bitpattern", "-U", "--max-unknown",
            "-P", "--port", "-L", "--localport", "-Q", "--tos", "-G", "--gracetime",
            "-Z", "--timeout", "-M", "--mark", "-o", "--order", "-F", "--filename", "-I", "--interface"},
}
PROGS = set(VALUES)
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:%-]*$")      # a host name or address, never an option
REPLY = re.compile(r"(?:icmp_seq|\bseq)=(\d+)\b(?:.*?\btime[=<]\s*([\d.]+)\s*ms)?")


def expand(tok, prof):
    """@hosts and @role as gen expands them for a pane's args."""
    hs = deckconf.hosts(prof)
    if tok == "@hosts":
        return [h.get("ip") or h.get("ssh") or h["name"] for h in hs]
    if tok.startswith("@"):
        h = next((h for h in prof.get("hosts", []) if h.get("role") == tok[1:]), None) if prof else None
        return [h.get("ssh") or h["name"]] if h else []
    return [tok]

def targets(spec, prog, prof):
    """What a gping/ping/mtr pane pings, as the profile says, or None: a
    gping running commands (--cmd) pings nothing; ping and mtr, one host."""
    vals = VALUES.get(prog)
    if vals is None:
        return None
    argv = str(spec.get("cmd") or "").split()[1:] + [str(a) for a in spec.get("args") or []]
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a == "--cmd":
            return None
        elif a.startswith("-"):
            skip = a in vals                  # --buffer=30 carries its own
        elif not (prog == "mtr" and a.isdigit()):
            out += expand(a, prof or {})
    out = [t for t in dict.fromkeys(out) if SAFE.match(t)]
    if prog != "gping":
        out = out[-1:]
    return out[:MAX] or None

def window(spec, prog):
    """Seconds the view shows: gping's -b/--buffer, else WINDOW."""
    argv = str(spec.get("cmd") or "").split()[1:] + [str(a) for a in spec.get("args") or []]
    if prog == "gping":
        for i, a in enumerate(argv):
            v = a.split("=", 1)[1] if a.startswith("--buffer=") else \
                argv[i + 1] if a in ("-b", "--buffer") and i + 1 < len(argv) else None
            if v and v.isdigit():
                return max(10, min(RING, int(v)))
    return WINDOW

def labels(prof):
    """{target: host name} for the profile's hosts."""
    out = {}
    for h in deckconf.hosts(prof):
        for k in ("ip", "ssh", "name"):
            if h.get(k):
                out.setdefault(str(h[k]), h["name"])
    return out


def ping_exe():
    for p in (shutil.which("ping"), "/usr/bin/ping", "/bin/ping", "/usr/sbin/ping", "/sbin/ping"):
        if p and os.access(p, os.X_OK):
            return p
    return None


class Pinger:
    """One `ping -n -i 1 -w DEADLINE TARGET` at a time, its replies by second
    since the first started: one that ends (its deadline) is started again
    while a browser asks, and the line goes on. A face that dies leaves no
    ping behind for longer than DEADLINE."""

    def __init__(self, target, now=time.time):
        self.target, self.now = target, now
        self.slots, self.error, self.proc = {}, None, None
        self.asked = self.started = self.ended = self.run = 0.0
        self.base = None                     # this run's first seq: 1 (iputils), 0 (busybox)
        self.lock = threading.Lock()

    def start(self):
        exe, t = ping_exe(), self.now()
        with self.lock:
            if not self.started or self.error:
                self.started, self.slots = t, {}
            self.run, self.ended, self.base = t, 0.0, None
        if not exe:
            self.error, self.ended = "no ping on this machine", t
            return
        try:
            self.proc = subprocess.Popen([exe, "-n", "-i", "1", "-w", str(DEADLINE), "--", self.target],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True, env=dict(os.environ, LC_ALL="C"))
        except OSError as e:
            self.error, self.ended = "ping: %s" % e.strerror, t
            return
        self.error = None
        threading.Thread(target=self.read, args=(self.proc,), daemon=True).start()

    def read(self, proc):
        last, got = "", False
        for line in proc.stdout:
            got = self.line(line) or got
            if line.strip():
                last = line.strip()
        proc.wait()
        with self.lock:
            if proc is self.proc:
                self.ended = self.now()
                if not got and self.ended - self.run < DEADLINE / 2:
                    self.error = re.sub(r"^\S*/ping: ", "ping: ", last) or "ping ended"   # no such host: not a deadline

    def line(self, line):
        """One line of ping's: a reply (or an unreachable, no time) in its second."""
        m = REPLY.search(line)
        if not m:
            return False
        seq = int(m.group(1))
        with self.lock:
            if self.base is None:
                self.base = min(seq, 1)
            slot = seq - self.base + int(self.run) - int(self.started)    # a run is too short for seq to wrap
            ms = float(m.group(2)) if m.group(2) else None
            if self.slots.get(slot) is None:
                self.slots[slot] = ms
            for k in [k for k in self.slots if k < slot - RING]:
                del self.slots[k]
        return True

    def samples(self, end):
        """[ms or None] for each second up to `end` (an absolute second, the
        same for every target), oldest first, RING at most."""
        with self.lock:
            first = int(self.started)
            return [self.slots.get(sec - first) for sec in range(max(first, end - RING + 1), end + 1)]

    def stop(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(2)
            except subprocess.TimeoutExpired:
                p.kill()


_lock = threading.Lock()
_pingers = {}
_reaper = None


def _reap():
    global _reaper
    while True:
        time.sleep(IDLE / 3)
        with _lock:
            for t, p in list(_pingers.items()):
                if time.time() - p.asked > IDLE:
                    p.stop()
                    del _pingers[t]
            if not _pingers:
                _reaper = None
                return

def read(targets, names=None, now=time.time):
    """Each target's last RING seconds, starting its pinger if it isn't
    running (or ended RETRY seconds ago); every target ends on one second."""
    global _reaper
    t = now()
    end = int(t) - GRACE
    out = []
    with _lock:
        for tg in targets[:MAX]:
            p = _pingers.get(tg)
            if p is None:
                p = _pingers[tg] = Pinger(tg, now)
                p.start()
            elif p.ended and (not p.error or t - p.ended > RETRY):
                p.start()
            p.asked = t
            out.append({"target": tg, "name": (names or {}).get(tg, ""), "error": p.error,
                        "samples": p.samples(end)})
        if _pingers and _reaper is None:
            _reaper = threading.Thread(target=_reap, daemon=True)
            _reaper.start()
    return {"end": end, "every": 1, "targets": out}

def stop_all():
    with _lock:
        for p in _pingers.values():
            p.stop()
        _pingers.clear()
