#!/usr/bin/env python3
"""zellij rereads config.kdl and its theme while the deck runs (#142), so
`phosphor apply` asks for no restart when only [keys] or zellij's theme
changed, and keys.md can say a new key works right away.

    python3 tests/reload-check.py

In a throwaway session (tests/zjprobe.py, its own HOME and socket dir):
- a key bound while the session runs acts; a deck key rebound acts the new way.
- a client that attaches after a change made with nobody attached has the
  new keys.
- themes/phosphor.kdl rewritten alone: zellij draws with the new colors.
Needs zellij; without it, it says so and passes.
"""
import fcntl, os, pty, signal, struct, sys, termios, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests")); sys.path.insert(0, os.path.join(ROOT, "lib"))
import zjprobe, gen

PROFILE = '''
[[hosts]]
name = "box"
role = "brain"
local = true

[[tabs]]
name  = "A"
panes = [ { cmd = "sleep", args = ["641"] } ]

[[tabs]]
name  = "B"
panes = [ { cmd = "sleep", args = ["642"] } ]

[[tabs]]
name  = "C"
panes = [ { cmd = "sleep", args = ["643"] } ]
'''
fails = []

def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)
    return ok

def active(z):
    for t in z.listing("list-tabs", "--json"):
        if t.get("active"):
            return t["name"]

def bind(text, key, n):
    """config.kdl with one more key in the deck's locked block."""
    return text.replace("    locked {\n", '    locked {\n        bind "%s" { GoToTab %d; }\n' % (key, n), 1)

def rewrite(path, change):
    """The file, changed; read whole before it's opened for writing (that
    truncates it), and the change has to change something."""
    old = open(path).read()
    new = change(old)
    assert new != old, path
    with open(path, "w") as f:
        f.write(new)

def press(z, start, key):
    """From tab `start`, the key; the tab it lands on."""
    z.action("go-to-tab", str(start)); z.pump(0.5)
    z.keys(key, 1.5)
    return active(z)

def rgb(name):
    """How zellij writes the palette's phosphor color: 38;2;R;G;B's tail."""
    h = gen.hexc(gen.PALETTES[name]["ph"]).lstrip("#")
    return ("%d;%d;%d" % tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))).encode()

def keys():
    with zjprobe.Probe(PROFILE) as z:
        need("start: the first tab", press(z, 1, b"") == "A")
        need("a free key does nothing yet", press(z, 1, b"\x1by") == "A")
        rewrite(z.config, lambda t: bind(t, "Alt y", 3))
        z.pump(3)
        need("a key bound while it runs acts, no restart", z.wait(lambda: press(z, 1, b"\x1by") == "C", 10))
        rewrite(z.config, lambda t: t.replace('bind "Alt 1" { GoToTab 1; }', 'bind "Alt 1" { GoToTab 2; }'))
        z.pump(3)
        need("a deck key rebound acts the new way", z.wait(lambda: press(z, 3, b"\x1b1") == "B", 10))

        # nobody attached while it changes: the next client has the new keys
        os.kill(z.pid, signal.SIGKILL); os.waitpid(z.pid, 0)
        time.sleep(1)
        rewrite(z.config, lambda t: t.replace('bind "Alt y" { GoToTab 3; }', 'bind "Alt y" { GoToTab 2; }'))
        time.sleep(1)
        z.pid, z.fd = pty.fork()
        if z.pid == 0:                   # as a face attaches: `zellij attach`, the default config
            os.chdir(z.home)
            os.execve(z.zj, [z.zj, "attach", z.session], z.env)
        fcntl.ioctl(z.fd, termios.TIOCSWINSZ, struct.pack("HHHH", z.rows, z.cols, 0, 0))
        z.pump(3)
        need("a client attaching after the change has the new keys", z.wait(lambda: press(z, 1, b"\x1by") == "B", 10))

def theme():
    old, new = rgb("p31"), rgb("p3")
    assert old != new
    z = zjprobe.Probe(PROFILE)
    tdir = lambda: os.path.join(z.home, ".config/zellij/themes")
    def tweak(text):                     # the theme as gen writes it, before zellij starts
        os.makedirs(tdir(), exist_ok=True)
        open(os.path.join(tdir(), "phosphor.kdl"), "w").write(gen.zellij_theme("p31"))
        return 'theme "phosphor"\n' + text
    z.tweak = tweak
    with z:
        z.pump(1)
        need("theme: drawn in p31 first", old in z.out and new not in z.out)
        open(os.path.join(tdir(), "phosphor.kdl"), "w").write(gen.zellij_theme("p3"))
        n = len(z.out)
        def redrawn():
            z.action("go-to-tab", "2"); z.pump(1); z.action("go-to-tab", "1"); z.pump(1)
            return new in z.out[n:]
        need("theme: themes/phosphor.kdl rewritten alone, zellij draws in p3", z.wait(redrawn, 15))

def main():
    if not zjprobe.zellij():
        print("  skip: no zellij"); return 0
    keys()
    theme()
    print("reload-check: %s" % ("FAIL: " + "; ".join(fails) if fails else "ok"))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
