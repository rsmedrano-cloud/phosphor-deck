"""phosphor web - the deck in a browser, only inside your tailnet. Optional
and off by default.

zellij's own web client listens on 127.0.0.1 and asks for a login token;
`tailscale serve` publishes it over HTTPS to your tailnet only, on a port
of its own so it doesn't touch anything you already serve there. Never
funnel (that would be the internet). Two locks: the tailnet and the token.

    phosphor web on [--yes]   publish it, print the address and a login token
    phosphor web off         unpublish it and stop the web server
    phosphor web status      what's running and where
    phosphor web status --json   the same, for scripts and the deck's card
    phosphor web token       a new login token (shown once, revocable)
    phosphor web token --read-only   one that watches: it can't type (#147)
    phosphor web tokens [--json]   the login tokens there are (names, not secrets)
    phosphor web revoke NAME       revoke one: every browser it let in is out
    phosphor web serve       the face itself (phosphor-web.service runs it)

The address opens the face (#145): the deck's tabs drawn for a browser, and
typing into the pane it shows (#147) with a token that isn't read-only;
zellij's web client is behind it at /SESSION.
Both use zellij's login; lib/webface.py has the rest.

In the login box tick "Remember me": that browser then stays in for zellij's
four weeks, through restarts and updates. Without it zellij keeps the login
for 5 minutes only, and the first reconnect after that (any deck restart)
asks for a token again (#144). One token per device, so revoking one locks
out only that device.

`on` restarts the deck so the browser can share its session: with a tty it
pauses for Enter, so you can copy the token first; without one (a script, a
cron, an automation tool) it does NOT restart on its own -- `--yes` is the
explicit opt-in for that.
"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import *
import deckconf, mesh, proc

LOCAL = "http://127.0.0.1:8082"      # zellij web's default, localhost only
FACE = "http://127.0.0.1:8083"       # the face (lib/webface.py): tailscale serve points here

def zj(*a):
    env = {k: v for k, v in os.environ.items() if not k.startswith("ZELLIJ")}
    return subprocess.run([proc.zellij() or "zellij"] + list(a), capture_output=True, text=True, timeout=20, env=env)

def ts(*a):
    return subprocess.run(["tailscale"] + list(a), capture_output=True, text=True, timeout=20)

def port(prof):
    return int(((prof or {}).get("deck") or {}).get("web_port", 8443))

def dns_name():
    try:
        d = json.loads(ts("status", "--json").stdout)
        return (d.get("Self") or {}).get("DNSName", "").rstrip("."), bool(d.get("CertDomains"))
    except Exception as e:
        import dlog
        dlog.event("WEB", "dns-name-failed", str(e)[:60])
        return "", False

def usable(prof):
    """(ok, why): HTTPS inside the tailnet needs tailscale's certificates."""
    kind, _ = mesh.current(prof)
    if kind != "tailscale":
        return False, ("%s has no automatic HTTPS certificates" % kind) if kind == "headscale" \
            else "it needs tailscale (mesh = \"none\")"
    name, certs = dns_name()
    if not name or not certs:
        return False, "your tailnet has HTTPS certificates off (enable HTTPS in the tailscale admin)"
    return True, ""

def url(prof):
    name, _ = dns_name()
    return "https://%s:%d" % (name, port(prof)) if name else ""

def live(prof):
    """The truth, not the profile: is the address published, is the server up."""
    try:
        web = json.loads(ts("serve", "status", "--json").stdout or "{}").get("Web", {})
    except (ValueError, OSError, subprocess.SubprocessError):
        web = {}
    try:
        srv = "online" in (zj("web", "--status").stdout or "")
    except (OSError, subprocess.SubprocessError):
        srv = False
    mine = [v for h, v in web.items() if h.endswith(":%d" % port(prof))]
    to = [(x or {}).get("Proxy", "") for v in mine for x in ((v or {}).get("Handlers") or {}).values()]
    return {"flag": bool(((prof or {}).get("deck") or {}).get("web", False)),
            "published": bool(mine), "face_published": any(t.rstrip("/") == FACE for t in to),
            "server": srv, "face": face_up()}

def face_up():
    """The face answers on its port."""
    import socket
    try:
        socket.create_connection(("127.0.0.1", int(FACE.rsplit(":", 1)[1])), timeout=1).close()
        return True
    except OSError:
        return False

def repoint(prof, wait=10):
    """The deck's start (#150): with web = true and the address still on
    zellij's client (a deck from before the face, or a hand-made serve),
    point it at the face once the face answers. True if it moved it."""
    st = live(prof)
    if not (st["flag"] and st["published"]) or st["face_published"]:
        return False
    end = time.time() + wait
    while not face_up():
        if time.time() >= end:
            return False                     # no face: leave zellij reachable
        time.sleep(0.5)
    r = ts("serve", "--bg", "--https=%d" % port(prof), FACE)
    import dlog
    dlog.event("WEB", "repointed" if r.returncode == 0 else "repoint-failed", FACE)
    return r.returncode == 0

def systemctl(*a):
    try:
        return subprocess.run(["systemctl", "--user"] + list(a), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(a, 1, "", str(e))

def face_on():
    """The face's unit (gen wrote it) enabled and started on this code."""
    import webface
    systemctl("daemon-reload")
    systemctl("enable", "--now", webface.UNIT)
    r = systemctl("restart", webface.UNIT)
    for _ in range(20):
        if face_up():
            break
        time.sleep(0.25)
    ok = face_up()
    print(row(OK if ok else BAD, "the face", "127.0.0.1:8083" if ok else (r.stderr.strip()[:60] or "didn't start"),
              note="the deck's tabs, and typing in them" if ok else "journalctl --user -u " + webface.UNIT))
    return ok

def show_url(prof):
    """The address, and a QR of it: typing it on a phone is where people get lost
    (without https:// or with the short name, the browser never gets there)."""
    u = url(prof)
    print("  " + FG + "Open " + PH + u + RST + FG + " on a device in your tailnet" + RST)
    print("  " + DIM + "(the whole address, https:// and all; 'homelab' alone won't work)" + RST)
    try:
        import qr
        if qr.width(u) and qr.width(u) <= width():
            print("  " + DIM + "or scan it with the phone's camera:" + RST)
            for l in qr.render(qr.encode(u)):
                print("  " + l)
    except ImportError:
        pass

def set_flag(on):
    """`web = true|false` in the profile's [deck], as text (comments survive)."""
    p = os.environ.get("PHOSPHOR_PROFILE", deckconf.CONF)
    text = open(p).read()
    # with_key: the line in [deck] whatever follows it (`web = true  # a
    # comment` used to get a second `web` and a profile that won't parse, #203)
    new = deckconf.with_key(text, "deck", "web", "true" if on else "false")
    err = deckconf.write_profile(new, expect=text, p=p)
    if err: raise RuntimeError(err)

def token(read_only=False):
    # 0.45 refuses --token-name alongside it
    r = zj("web", "--create-read-only-token" if read_only else "--create-token")
    out = (r.stdout + r.stderr).strip()
    print(row(OK if r.returncode == 0 else BAD, "login token", "shown once, keep it somewhere safe",
              note="read-only: it watches, it can't type" if read_only else ""))
    for l in out.splitlines():
        print("    " + PH + l + RST)
    words = re.findall(r"[A-Za-z0-9_-]{16,}", out)
    if r.returncode == 0 and words:
        import clip
        if clip.send(words[-1].encode()) == 0:
            print("  " + DIM + "it's on the clipboard of every screen looking at the deck: paste it" + RST)
    print("  " + FG + "In the login box tick " + PH + "Remember me" + RST + FG +
          ": that browser stays in through restarts (4 weeks)." + RST)
    print("  " + DIM + "one token per device; revoke one: DECK tab, w, then r (or phosphor web revoke NAME)" + RST)
    return r.returncode

def tokens():
    """[{name, created, read_only}] from zellij's list: names, never secrets."""
    r = zj("web", "--list-tokens")
    out = []
    for l in (r.stdout or "").splitlines():
        m = re.match(r"\s*(\S+): created at (.+?)\s*(\[READ-ONLY\])?\s*$", l)
        if m:
            out.append({"name": m.group(1), "created": m.group(2), "read_only": bool(m.group(3))})
    return out

def list_tokens(as_json=False):
    ts_ = tokens()
    if as_json:
        return emit({"tokens": ts_})
    if not ts_:
        print(row(DIM + "·" + RST, "login tokens", "none: phosphor web token makes one"))
        return 0
    for t in ts_:
        print(row(OK, t["name"], "since " + t["created"], note="read-only" if t["read_only"] else ""))
    print("  " + DIM + "revoke one: phosphor web revoke NAME (its browsers are out at once)" + RST)
    return 0

def revoke(name):
    if not name:
        print("usage: phosphor web revoke NAME   (phosphor web tokens lists them)", file=sys.stderr)
        return 2
    if name not in [t["name"] for t in tokens()]:
        print(row(BAD, "revoke", "no login token called " + name, note="phosphor web tokens lists them"))
        return 1
    r = zj("web", "--revoke-token", name)
    ok = r.returncode == 0
    print(row(OK if ok else BAD, "revoke " + name,
              "revoked: every browser it let in has to log in again" if ok else
              ((r.stderr or r.stdout).strip()[:60] or "failed")))
    return 0 if ok else 1

def publish(prof):
    r = ts("serve", "--bg", "--https=%d" % port(prof), FACE)
    ok = r.returncode == 0
    print(row(OK if ok else BAD, "tailscale serve", url(prof) if ok else (r.stderr.strip()[:60] or "failed"),
              note="tailnet only, not the internet" if ok else ""))
    return ok

def local_help(why):
    """Without the tailnet the web client still serves this machine: nothing to
    tunnel here, and other machines need an ssh server on this one."""
    me = "%s@%s" % (os.environ.get("USER") or "you", os.uname().nodename)
    print("  " + FG + "Open " + PH + FACE + RST + FG + " in a browser on this machine." + RST)
    print("  " + DIM + "From another machine: ssh -L 8083:127.0.0.1:8083 " + me +
          " (needs an ssh server here), then http://localhost:8083 there." + RST)
    print("  " + DIM + "Across your tailnet it isn't offered: " + why + RST)

def on(restart=True, yes=False):
    prof, _ = deckconf.load()
    tail, why = usable(prof)
    # already on: the session is shared already; this only brings the face
    # up and points the address at it (an update from before #145)
    if restart:
        was = live(prof)
        restart = not (was["flag"] and was["server"])
    set_flag(True)
    subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "gen"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if tail and not publish(prof):
        return 1
    if not tail:
        print(row(OK, "browser access", "this machine only", note="127.0.0.1, with a login token"))
    zj("web", "--start", "--daemonize")
    face_on()
    token()
    print()
    if tail:
        show_url(prof)
    else:
        local_help(why)
    print("  " + FG + "Paste the token there: that browser stays in (4 weeks, through restarts)." + RST)
    if not restart:
        print("  " + DIM + "The deck's session is shared already: no restart." + RST)
    if restart:
        print("  " + DIM + "The deck restarts so its session can be shared in the browser." + RST)
        if sys.stdin.isatty():
            try: input("  " + FG + "Copy the token first (it's on your clipboard too): Enter restarts " + RST)
            except (EOFError, KeyboardInterrupt):
                print()
                print("  " + DIM + "Not restarting: " + RST + PH + "phosphor restart" + RST +
                      DIM + " when you're ready." + RST)
                return 0
        elif not yes:
            print("  " + WARN + " no tty: not restarting on its own -- " + RST +
                  PH + "phosphor restart" + RST + DIM + " when you're ready (or pass --yes)." + RST)
            return 0
        subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "restart"])
    return 0

def off():
    prof, _ = deckconf.load()
    import dlog
    # every step on its own: one that fails must not leave the others undone
    import webface, webtabs
    sess, ended = ((prof or {}).get("deck") or {}).get("session", "deck"), []
    steps = [("tailscale serve off", lambda: ts("serve", "--https=%d" % port(prof), "off")),
             ("stop the face", lambda: systemctl("disable", "--now", webface.UNIT)),
             ("end the web-only tabs", lambda: ended.extend(webtabs.end_all(sess))),   # #190
             ("zellij web --stop", lambda: zj("web", "--stop")),
             ("clear the profile flag", lambda: set_flag(False)),
             ("phosphor gen", lambda: subprocess.run([sys.executable, os.path.join(REPO, "phosphor"), "gen"],
                                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))]
    for label, step in steps:
        try:
            step()
        except Exception as e:
            dlog.event("WEB", "off-step-failed", "%s: %s" % (label, e))
    st = live(deckconf.load()[0])
    print(row(BAD if st["published"] else OK, "tailnet address", "still published" if st["published"] else "unpublished"))
    print(row(BAD if st["server"] else OK, "web server", "still running" if st["server"] else "stopped"))
    print(row(BAD if st["face"] else OK, "the face", "still running" if st["face"] else "stopped"))
    if ended:
        print(row(OK, "web-only tabs", "%d ended" % len(ended), note="the face brings them back with web on"))
    print(row(BAD if st["flag"] else OK, "profile", "web = %s" % ("true" if st["flag"] else "false"),
              note="the watchdog won't start it again" if not st["flag"] else ""))
    return 1 if (st["published"] or st["server"] or st["face"] or st["flag"]) else 0

def state(prof):
    """status --json: on is what runs (the tailnet address or the server),
    not the profile's word; why says what wants a look, else None."""
    st = live(prof)
    running = st["published"] or st["server"]
    why = None
    if st["flag"] != running:
        why = ("the profile says web = true, but nothing runs" if st["flag"] else
               "it runs, but the profile says web = false") + ": phosphor web on, or off, puts them straight"
    elif running and not (st["face"] and (st["face_published"] or not st["published"])):
        why = "the face isn't up or published: phosphor web on starts it"
    return {"on": running, "published": st["published"], "server": st["server"], "face": st["face"],
            "face_published": st["face_published"], "profile": st["flag"],
            "url": url(prof) if st["published"] else None, "why": why}

def status(as_json=False):
    prof, _ = deckconf.load()
    if as_json:
        return emit(state(prof))
    st = live(prof)
    dot = DIM + "·" + RST
    print(row(OK if st["published"] else dot, "tailnet address",
              url(prof) if st["published"] else "not published", note="tailnet only, not the internet"))
    print(row(OK if st["server"] else dot, "web server", "running on 127.0.0.1" if st["server"] else "stopped",
              note="zellij's: the live terminal"))
    print(row(OK if st["face"] else dot, "the face", "running on 127.0.0.1:8083" if st["face"] else "stopped",
              note="the deck's tabs, and typing in them"))
    if st["published"] and not st["face_published"]:
        print(row(WARN, "address", "opens zellij directly, not the face", note="phosphor web on points it at the face"))
    print(row(OK if st["flag"] else dot, "profile", "web = %s" % ("true" if st["flag"] else "false")))
    running = st["published"] or st["server"]
    if st["flag"] != running:
        print(row(WARN, "half on", "the profile and what runs disagree",
                  note="phosphor web on, or off, puts them straight"))
    tail, why = usable(prof)
    if st["published"]:
        print()
        show_url(prof)
        print("  " + DIM + "no token at hand? DECK tab, w, then t (or phosphor web token)" + RST)
        print("  " + DIM + "tick Remember me when you log in: it then survives restarts" + RST)
    elif st["server"] and st["flag"]:
        print()
        local_help(why if not tail else "phosphor web off, then on, publishes it there")
        print("  " + DIM + "no token at hand? DECK tab, w, then t (or phosphor web token)" + RST)
    else:
        print("  " + FG + "Turn it on with " + PH + "phosphor web on" + RST +
              (DIM + "   (this machine only: " + why + ")" + RST if not tail else ""))
    return 0

def on_brain(args):
    """A viewer has no web server of its own (its zellij may not even have web
    support): the deck, and its tokens, live on the brain."""
    prof, _ = deckconf.load()
    loc = next((h for h in (prof or {}).get("hosts", []) if h.get("local")), None)
    if not loc or loc.get("role") == "brain":
        return None
    b = next((h for h in prof.get("hosts", []) if h.get("role") == "brain"), None)
    if not b:
        print(row(BAD, "browser access", "no brain in the profile")); return 1
    tgt = deckconf.target(b)
    import shlex                    # ssh hands the line to a shell there (#203)
    line = "~/.local/bin/phosphor web " + " ".join(shlex.quote(a) for a in args)
    if "--json" in args:            # no tty, nothing said: the brain's JSON is the answer
        return subprocess.run(["ssh", tgt, line]).returncode
    print("  " + DIM + "the deck's web server lives on %s: asking it there" % b["name"] + RST)
    return subprocess.run(["ssh", "-t", tgt, line]).returncode

def main():
    args = sys.argv[1:] or ["status"]
    r = on_brain(args)
    if r is not None:
        return r
    yes = "--yes" in args or "-y" in args
    as_json = "--json" in args
    read_only = "--read-only" in args
    args = [a for a in args if a not in ("--yes", "-y", "--json", "--read-only")]
    cmd = (args or ["status"])[0]
    if cmd == "on":
        return on(yes=yes)
    if cmd == "status":
        return status(as_json)
    if cmd == "tokens":
        return list_tokens(as_json)
    if cmd == "revoke":
        return revoke(args[1] if len(args) > 1 else "")
    if cmd == "serve":
        import webface
        def opt(name, default):
            return args[args.index(name) + 1] if name in args[:-1] else default
        try:
            port_, up = int(opt("--port", webface.PORT)), int(opt("--upstream", webface.UPSTREAM))
        except ValueError:
            print("usage: phosphor web serve [--port N] [--upstream N] [--session NAME]", file=sys.stderr)
            return 2
        return webface.serve(port_, up, opt("--session", None))
    if cmd not in ("off", "token"):
        print("usage: phosphor web [on|off|status|token [--read-only]|tokens|revoke NAME|serve] [--yes] [--json]", file=sys.stderr)
        return 2
    return off() if cmd == "off" else token(read_only)

if __name__ == "__main__":
    sys.exit(main() or 0)
