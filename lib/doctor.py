"""phosphor doctor - preflight. Every check here exists because something
broke before."""
import os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import *
import proc

HOME = os.path.expanduser("~")
LOCALBIN = os.path.join(HOME, ".local/bin")

def sh(cmd, t=8):
    r = proc.run(cmd, timeout=t)
    return r.returncode, (r.stdout or r.stderr).strip()

def have(b):
    p = os.path.join(LOCALBIN, b)
    if os.path.isfile(p) and os.access(p, os.X_OK): return p
    return shutil.which(b)

def login_path():
    """The PATH a login shell ends up with, or None. -l, not -i: an
    interactive rc may attach to the deck or print; the markers skip
    whatever a profile prints anyway."""
    import pwd, re, subprocess
    shell = pwd.getpwuid(os.getuid()).pw_shell or "/bin/sh"
    try:
        r = subprocess.run([shell, "-lc", 'printf "\\n@PHOSPHOR_PATH@%s@\\n" "$PATH"'],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"@PHOSPHOR_PATH@([^@\n]*)@", r.stdout or "")
    return m.group(1) if m else None

def panes_path(unit, login):
    """(status, value, note) for the deck unit's PATH against the login
    shell's: what a pane can't find that your terminal can."""
    import gen
    have_ = gen.unit_path(unit)
    if have_ is None:
        return WARN, "systemd's own: no ~/.local/bin", "phosphor apply"
    inside = have_.split(":")
    miss = [d for d in [LOCALBIN] + (login or "").split(":")
            if os.path.isabs(d) and os.path.isdir(d) and d.rstrip("/") not in inside]
    miss = list(dict.fromkeys(d.rstrip("/") for d in miss))
    if miss:
        short = ["~" + d[len(HOME):] if d.startswith(HOME + "/") else d for d in miss]
        return WARN, "lacks " + ", ".join(short), "phosphor gen from a login shell, then phosphor restart"
    return OK, "has your login shell's" if login is not None else "set", ""

def zellij_versions():
    """(installed, tested): the zellij on PATH and share/versions.json's. A
    different one usually works, but the deck leans on that version's
    behavior, so doctor says so instead of failing."""
    import json, re
    p = have("zellij")
    _, out = sh("'%s' --version" % p) if p else (1, "")
    m = re.search(r"(\d+\.\d+\.\d+)", out or "")
    try:
        tested = json.load(open(share("versions.json")))["zellij"].lstrip("v")
    except (OSError, ValueError, KeyError):
        tested = None
    return (m.group(1) if m else None), tested

def deck_start(sess, st=None, log=None, now=None, timer=None):
    """[(sym, label, value, fix)] for how the deck's last start went: a
    start hung for minutes (the 4h lockout of 2.7.4 looked like that), a
    zellij panic since it began, and a watchdog left off (a restart cut
    short, #197). Only what's wrong; nothing when it went fine. st, log,
    timer: lib/rescue.py's state(), log text and the timer's is-active,
    for tests."""
    import rescue, deckconf
    st = rescue.state(sess) if st is None else st
    if not st: return []
    out, now = [], now or time.time()
    if timer is None:
        timer = sh("systemctl --user is-active %s.timer" % sess)[1].strip()
    # only a real answer: no user bus says nothing, and a deck put down on purpose has its timer off
    if timer in ("inactive", "failed") and not deckconf.put_down(sess):
        out.append((WARN, "%s.timer" % sess, "off: nothing brings the deck back if it dies",
                    "the watchdog is off: systemctl --user start %s.timer" % sess))
    if st["state"] == "activating" and st["since"] and now - st["since"] > rescue.STUCK:
        out.append((BAD, "%s.service" % sess, "starting for %s" % rescue.ago(st["since"], now),
                    "the deck's start is hung: `deck` offers r (retry) on its recovery screen"))
    elif st["state"] == "failed":
        out.append((WARN, "%s.service" % sess, rescue.describe(st, now)[1],
                    "the deck's last start failed: journalctl --user -u %s.service" % sess))
    pan = rescue.panics(rescue.log_tail() if log is None else log, st.get("started"))
    if pan:
        t, msg = pan[-1]
        out.append((WARN, "zellij panic", "%d since the deck's last start, the last at %s: %s"
                    % (len(pan), rescue.clock(t), cut(msg, 60)), "zellij panicked: " + rescue.log_path()))
    return out

def run(profile=None):
    w = width()
    issues, blockers = [], []
    print()
    print(BLOOM + "  PHOSPHOR DECK · doctor" + RST)
    print(DIM + "  every check below exists because something broke before" + RST)

    print("\n" + rule("system", w))
    _, osname = sh(". /etc/os-release 2>/dev/null && echo $PRETTY_NAME")
    _, arch = sh("uname -m")
    print(row(OK, "os", "%s (%s)" % (osname or "?", arch)))
    print(row(OK, "python", "%d.%d" % sys.version_info[:2]))

    print("\n" + rule("PATH", w))
    inpath = LOCALBIN in os.environ.get("PATH", "").split(":")
    # a non-interactive shell doesn't read .bashrc: look at the rc files too
    declared = any(
        os.path.exists(os.path.expanduser(f)) and ".local/bin" in open(os.path.expanduser(f)).read()
        for f in ("~/.bashrc", "~/.profile", "~/.zshrc", "~/.bash_profile"))
    if inpath:
        print(row(OK, "~/.local/bin in PATH", "yes"))
    elif declared:
        print(row(OK, "~/.local/bin in PATH", "set in a shell rc",
                  note="missing in non-interactive shells"))
    else:
        print(row(WARN, "~/.local/bin in PATH", "no"))
        issues.append("add ~/.local/bin to your shell's PATH")
    # the panes run with the deck unit's PATH, not your shell's
    import gen
    unit = gen._read(os.path.join(gen.UDIR, "%s.service" % ((profile or {}).get("deck") or {}).get("session", "deck")))
    if unit is not None:
        st, val, note = panes_path(unit, login_path())
        print(row(st, "the deck's panes", val, note=note))
        if st != OK:
            issues.append("the deck's panes miss part of your PATH: " + note)

    print("\n" + rule("user systemd", w))
    rc, out = sh("systemctl --user is-system-running 2>&1")
    state = out.strip().splitlines()[-1] if out.strip() else ""
    # "degraded" still runs units; anything else (e.g. "Failed to connect to
    # bus") means no user manager at all.
    has_user = state in ("running", "degraded", "starting", "initializing")
    print(row(OK if has_user else BAD, "systemd --user session", state if has_user else "NO",
              note="" if has_user else "minimal installs may lack libpam-systemd / dbus-user-session"))
    if not has_user: blockers.append("no user systemd: no watchdog and no mounts")
    _, ling = sh("loginctl show-user $(id -un) -p Linger --value")
    ok_l = ling.strip() == "yes"
    print(row(OK if ok_l else WARN, "linger", ling or "?",
              note="" if ok_l else "without it the deck dies when you log out"))
    if not ok_l: issues.append("sudo loginctl enable-linger $(id -un)")
    if has_user:
        for st, label, val, fix in deck_start((profile or {}).get("deck", {}).get("session", "deck")):
            print(row(st, label, val))
            if fix: (blockers if st == BAD else issues).append(fix)

    print("\n" + rule("FUSE (fleet mounts)", w))
    devf = os.path.exists("/dev/fuse")
    fm = have("fusermount3") or have("fusermount")
    print(row(OK if devf else BAD, "/dev/fuse", "present" if devf else "missing"))
    print(row(OK if fm else BAD, "fusermount", fm or "missing"))
    if devf and fm:
        print(row(OK, "strategy", "rclone (static binary, no sudo)"))
    else:
        blockers.append("no FUSE, no fleet file tree")

    # mosh-server refuses to start without the client's UTF-8 locale, and
    # Termux sends en_US.UTF-8.
    print("\n" + rule("locales", w))
    _, locs = sh("locale -a 2>/dev/null")
    ll = locs.lower()
    for want, why in (("c.utf8", "the bare minimum"), ("en_us.utf8", "what Termux sends")):
        ok = want.replace("-", "") in ll.replace("-", "")
        print(row(OK if ok else WARN, want, "yes" if ok else "MISSING", note=why))
        if not ok and want == "en_us.utf8":
            issues.append("mosh from Termux will fail unless you force LC_ALL=C.UTF-8")

    print("\n" + rule("privileges and packages", w))
    rc, _ = sh("sudo -n true 2>&1")
    lvl = "passwordless" if rc == 0 else ("with password" if have("sudo") else "no sudo")
    print(row(OK if have("sudo") else WARN, "sudo", lvl))
    mgrs = [m for m in ("apt-get","dnf","rpm-ostree","pacman","apk","zypper","brew",
                                 "flatpak","cargo","go","npm","uv","pipx") if have(m)]
    print(row(OK if mgrs else WARN, "package managers", ", ".join(mgrs) or "none",
              note="" if any(m in mgrs for m in ("cargo","go")) else "no toolchain: release binaries only"))

    print("\n" + rule("deck binaries", w))
    remotes = [h for h in (profile or {}).get("hosts", []) if not h.get("local")]
    need = {"zellij": "essential", "ssh": "fleet" if remotes else "optional", "rclone": "mounts",
            "mosh-server": "mosh clients (optional)", "yazi": "files", "btop": "system",
            "gping": "network", "ctop": "containers"}
    for b, why in need.items():
        p = have(b)
        crit = (b == "zellij") or (b == "ssh" and remotes)
        print(row(OK if p else (BAD if crit else WARN), b, p or "missing", note=why))
        if not p and crit:
            blockers.append("%s is missing" % b + (" and the profile declares remote hosts" if b == "ssh" else ""))
    zv, tested = zellij_versions()
    if zv and tested and zv != tested:
        print(row(WARN, "zellij version", zv, note="Phosphor is tested with %s" % tested))

    print("\n" + rule("fleet", w))
    if not profile:
        print(row(OK, "profile", "none yet", note="phosphor init comes next"))
    # Someone else's profile (the example) declares another machine as local:
    # without this warning the checks below make no sense to whoever runs them.
    if profile:
        me = os.uname().nodename
        loc = [h["name"] for h in profile.get("hosts", []) if h.get("local")]
        if loc and me not in loc:
            print(row(AMB, "not your profile",
                      "it declares '%s' as local, but you're on '%s'" % (loc[0], me)))
            print("      " + DIM + "the checks below don't apply. Run: phosphor init" + RST)
            issues.append("the profile isn't this machine's: run phosphor init")
        import deckconf
        if deckconf.profile_changed():
            print(row(WARN, "profile", "changed since the last phosphor gen",
                      note="it doesn't show until then"))
            issues.append("the profile changed since the last gen: phosphor apply")
        import profcheck
        for where, what in profcheck.problems(profile) + profcheck.tabs_d_problems():
            print(row(WARN, where, what, note="ignored"))
            issues.append("the profile%s: %s" % ("" if where == "profile" else "'s " + where, what))
        import migrate
        todo, newer = migrate.pending(), migrate.newer()
        if todo:
            print(row(WARN, "profile", "%d change%s to bring it up to date" % (len(todo), "" if len(todo) == 1 else "s"),
                      note="phosphor migrate shows them first"))
            issues.append("the profile is an older shape: phosphor migrate")
        elif newer:
            print(row(WARN, "profile", "version %d: a newer phosphor wrote it" % newer, note="phosphor update"))
            issues.append("the profile is newer than this phosphor: phosphor update")
        offs = migrate.offered()
        if offs:
            print(row(OK, "profile", "%d new default%s to take or decline" % (len(offs), "" if len(offs) == 1 else "s"),
                      note="phosphor migrate shows them"))
    import mesh
    kind, control = mesh.current(profile)
    if kind == "none":
        print(row(OK, "network", "plain ssh", note='mesh = "none" in the profile'))
    elif have("tailscale"):
        rc, out = sh("tailscale status 2>/dev/null | grep -vc offline")
        print(row(OK, kind, "%s peers online" % (out or "?"), note=control or ""))
    else:
        print(row(WARN, kind, "the tailscale client is missing",
                  note='headscale uses it too; or set mesh = "none"'))
    if profile:
        for h in profile.get("hosts", []):
            if h.get("local"):
                print(row(OK, h["name"], "local (brain)")); continue
            if h.get("role") == "viewer":
                continue                     # a screen, not a machine the deck reaches
            import deckconf                  # where fleet's own polls go: ip and user count (#203)
            rc, out = sh(proc.ssh(deckconf.target(h), "echo ok", 6), t=12)
            good = out.strip().endswith("ok")
            print(row(OK if good else BAD, h["name"], "ssh ok" if good else out[:38],
                      note=h.get("role", "")))
            if not good: issues.append("%s doesn't answer over ssh" % h["name"])
            if h.get("mount"):
                import deckconf, fleet
                mp = os.path.join(deckconf.mount_root(profile), h["name"])
                mounted = os.path.ismount(mp)
                # A dead SFTP transport (the remote slept, or changed IP over
                # Tailscale) leaves the kernel still listing mp as mounted --
                # os.path.ismount() alone can't tell it apart from a healthy
                # one. `phosphor fleet`'s own background sweep self-heals
                # this now (fusermount -uz + restart the unit); this just
                # says so instead of reporting "mounted" on a dead mount.
                zombie = mounted and deckconf.mount_zombie(mp)
                state = "zombie: transport dead, self-heals within %ds" % fleet.MOUNT_CHECK_S \
                        if zombie else ("mounted" if mounted else "not mounted: it will look empty")
                print(row(WARN if zombie else (OK if mounted else BAD),
                          "  " + mp.replace(os.path.expanduser("~"), "~", 1), state,
                          note="" if mounted and not zombie else "journalctl --user -u fleet-%s" % h["name"]))
                if zombie:
                    issues.append("~/fleet/%s's transport died: phosphor fleet self-heals it "
                                  "within %ds (fusermount -uz + restart fleet-%s.service by hand "
                                  "if it doesn't)" % (h["name"], fleet.MOUNT_CHECK_S, h["name"]))
                if not mounted:
                    issues.append("~/fleet/%s isn't mounted: journalctl --user -u fleet-%s" % (h["name"], h["name"]))
                    # The mount runs as a systemd service, not in this terminal: a key
                    # behind a passphrase works here (the desktop's agent) and not there.
                    if good and have("systemd-run"):
                        tgt = deckconf.target(h)
                        rc2, out2 = sh(["systemd-run", "--user", "--pipe", "--wait", "--quiet"]
                                       + proc.ssh(tgt, "echo ok", 6), t=20)
                        if not out2.strip().endswith("ok"):
                            print(row(BAD, "  from a service", "ssh fails there: " + (out2.strip().splitlines() or ["?"])[-1][:36],
                                      note="the mounts run as one"))
                            issues.append("ssh to %s works here but not from a service: a key with a passphrase "
                                          "needs the agent there (systemctl --user import-environment SSH_AUTH_SOCK)" % h["name"])

    folder = (profile or {}).get("notes", {}).get("folder") if profile else None
    if folder:
        print("\n" + rule("notebook", w))
        f = os.path.expanduser(folder)
        exists = os.path.isdir(f)
        writable = exists and os.access(f, os.W_OK)
        print(row(OK if writable else BAD, "notes folder", f.replace(HOME, "~", 1),
                  note="" if writable else ("missing" if not exists else "not writable")))
        if not writable:
            issues.append("the notes folder isn't there or isn't writable: %s" % f.replace(HOME, "~", 1))

    if profile and profile.get("tunnels"):
        import tunnels
        fw = tunnels.ssh_config_forwards()
        for t in profile["tunnels"]:
            h = t.get("host", "?")
            up = tunnels.active(h)
            ports = [p for p, _, _ in fw.get(h, [])]
            live = sum(1 for p in ports if tunnels.listening(p))
            print(row(OK if up and live == len(ports) else WARN, "tunnel " + h,
                      "%s · %d/%d listening" % ("up" if up else "down", live, len(ports))))
            if not up: issues.append("tunnel %s is down: journalctl --user -u %s" % (h, tunnels.unit_name(h)))

    if profile and profile.get("screens"):
        import kinds
        print("\n" + rule("screens", w))
        zj = proc.zellij()
        live = sh([zj, "list-sessions", "-n"])[1].splitlines() if zj else []
        for k in kinds.kinds(profile):
            s_ = kinds.session(profile, k)
            on = any(l.split()[:1] == [s_] and "EXITED" not in l for l in live)
            made = os.path.exists(kinds.layout(profile, k))
            print(row(OK if made else WARN, k, "%s · %s" % (s_, "up" if on else "made when one comes in"),
                      note="" if made else "no layout yet: phosphor gen"))
            if not made: issues.append("screens.%s has no layout yet: phosphor gen" % k)
        for k, what in kinds.problems(profile):
            print(row(WARN, "screens." + k, what))
            issues.append("screens.%s: %s" % (k, what))

    if profile and ((profile.get("clipboard") or {}).get("sync") is True):
        import clipsync
        print("\n" + rule("clipboard", w))
        ls = clipsync.linked() or []
        print(row(OK, "sync", "on · %d screen%s linked" % (len(ls), "" if len(ls) == 1 else "s"),
                  note="phosphor screens marks them clip"))
        for s_ in ls:
            print("  " + DIM + "%s from %s" % (s_["name"] or "?", s_["from"]) + RST)
            if s_.get("nopaste"):
                print(row(WARN, s_["name"] or s_["from"], "linked, but nothing lands there", note="needs " + s_["nopaste"]))
                issues.append("%s (%s) can't paste what other screens copy: it needs %s"
                              % (s_["name"] or "?", s_["from"], s_["nopaste"]))
        # a `deck` written before sync existed never starts its half
        mine = os.path.join(os.path.expanduser("~"), ".local/bin",
                            ((profile.get("deck") or {}).get("command") or "deck"))
        if os.path.exists(mine) and "clipsync" not in open(mine, errors="replace").read():
            print(row(WARN, "this deck command", "older than sync: it doesn't link", note="phosphor gen"))
            issues.append("this machine's deck command doesn't link the clipboard: phosphor gen")
        print("  " + DIM + "another screen links once its deck command is new: phosphor gen there, or its kit again" + RST)

    import voice
    wants = ((profile or {}).get("voice") or {}).get("enabled") is True
    if profile and (wants or voice.on(profile)):
        print("\n" + rule("voice", w))
        lack = voice.missing(profile)
        if lack:
            print(row(WARN, "MIC", "can't write audio down", note="phosphor voice install"))
            for l in lack:
                print("  " + DIM + "missing: " + l + RST)
            issues.append("voice: the brain lacks %s" % ", ".join(lack))
        else:
            ls = voice.linked()
            can = [s_ for s_ in ls if s_.get("mic")]
            print(row(OK, "MIC", "whisper %s · %d screen%s can record" % (voice.model_name(profile), len(can),
                                                                        "" if len(can) == 1 else "s"),
                      note="" if can else "a phone with Termux and termux-api, its deck reconnected"))
            for s_ in ls:
                if not s_.get("mic"):
                    print(row(WARN, s_["name"] or s_["from"], "linked, can't record", note="needs " + s_.get("why", "?")))

    print("\n" + rule("summary", w))
    if blockers:
        for b in blockers: print("  " + BAD + " " + RED + b + RST)
    if issues:
        for i in issues: print("  " + WARN + " " + AMB + i + RST)
    if not blockers and not issues:
        print("  " + OK + " " + PH + "all good — you can run phosphor gen" + RST)
    elif not blockers:
        print("  " + DIM + "nothing blocking: the deck starts, with those warnings" + RST)
    print()
    return 2 if blockers else (1 if issues else 0)


def report(profile=None):
    """doctor --json: the same checks as run(), as data: {sections: [{title,
    rows: [{st, label, value, note}]}], issues, blockers, exit}. st is ok,
    warn, bad, or info. What run() prints goes nowhere."""
    import contextlib, io, re
    g = globals()
    sections, cur = [], None
    mark = {OK: "ok", WARN: "warn", BAD: "bad"}
    strip = lambda t: re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", str(t or "")).strip()
    real_row, real_rule = g["row"], g["rule"]

    def rule_(title, w=None):
        nonlocal cur
        cur = {"title": strip(title), "rows": []}
        sections.append(cur)
        return "@@SUMMARY@@" if cur["title"] == "summary" else ""

    def row_(sym, label, value, w=None, note=""):
        if cur is not None:
            cur["rows"].append({"st": mark.get(sym, "info"), "label": strip(label),
                                "value": strip(value), "note": strip(note)})
        return ""
    buf = io.StringIO()
    g["row"], g["rule"] = row_, rule_
    try:
        with contextlib.redirect_stdout(buf):
            code = run(profile)
    finally:
        g["row"], g["rule"] = real_row, real_rule
    issues, blockers = [], []
    for line in buf.getvalue().split("@@SUMMARY@@", 1)[-1].splitlines():
        t = strip(line)
        if t.startswith("✗ "):
            blockers.append(t[2:])
        elif t.startswith("⚠ "):
            issues.append(t[2:])
    return {"sections": [x for x in sections if x["title"] != "summary"], "issues": issues,
            "blockers": blockers, "exit": code}
