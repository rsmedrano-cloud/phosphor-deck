#!/usr/bin/env python3
"""What a check.sh run left running (#198).

    python3 tests/leftovers.py SINCE TMPDIR

Lists the processes of this user that started after SINCE (epoch seconds,
when check.sh began) and still run with TMPDIR (check.sh's own temp dir)
or a probe's /tmp/zjprobe-* dir in their command line: a zellij server
left by a test, a pane it ran, an ssh one of those opened. Exit 1 when
there is any. It only reads /proc and kills nothing: what a test leaves is
that test's to fix (a temp HOME doesn't isolate /proc, doc/maintaining.md).
A server from 2026-12-16 lived on for a day, its panes ssh'd into a real
fleet host, and it kept the next runs' faces from making their own.
"""
import os, sys


def started(pid, boot, tick):
    with open("/proc/%d/stat" % pid) as f:
        return boot + int(f.read().rsplit(")", 1)[1].split()[19]) / tick


def main(since, tmp):
    with open("/proc/stat") as f:
        boot = next(int(l.split()[1]) for l in f if l.startswith("btime "))
    tick, me, uid, out = os.sysconf("SC_CLK_TCK"), os.getpid(), os.getuid(), []
    marks = (tmp.rstrip("/") + "/", "/tmp/zjprobe-")
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        pid = int(d)
        try:
            if os.stat("/proc/%d" % pid).st_uid != uid:
                continue
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                args = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            if not args or not any(m in args for m in marks) or "tests/leftovers.py" in args:
                continue
            if started(pid, boot, tick) < since - 1:
                continue
        except (OSError, ValueError, IndexError):
            continue
        out.append((pid, args))
    for pid, args in sorted(out):
        print("%d %s" % (pid, args[:160]))
    return 1 if out else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: tests/leftovers.py SINCE TMPDIR")
    sys.exit(main(float(sys.argv[1]), sys.argv[2]))
