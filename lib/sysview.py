"""The brain's own system, read from /proc for the web face's system view
(btop's place, #159): CPU per core, load, memory and swap, disks, the top
processes. Stdlib only; read only while a browser asks, at most once a
second however many browsers do."""

import os
import socket
import threading
import time

# Filesystems that are a disk. Everything else (tmpfs, overlay, the rclone
# sftp mounts under ~/fleet, ...) is left out: a dead network mount would
# hang statvfs, and none of them is a disk of this machine.
DISKS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "zfs", "f2fs", "vfat", "exfat",
         "ntfs", "ntfs3", "jfs", "reiserfs", "bcachefs"}
TOP = 12
FRESH = 1.0          # seconds a sample is served again instead of read anew

TICK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
PAGE = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096

_lock = threading.Lock()
_prev = {"t": 0.0, "cpus": None, "procs": {}}
_last = (0.0, None)


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""

def cpu_times(text=None):
    """[(busy, total)] from /proc/stat: the whole machine first, then each core."""
    out = []
    for line in (text if text is not None else _read("/proc/stat")).splitlines():
        if not line.startswith("cpu"):
            break
        f = [int(x) for x in line.split()[1:]]
        idle = f[3] + (f[4] if len(f) > 4 else 0)            # idle + iowait
        total = sum(f[:8])                                     # guest is already in user
        out.append((total - idle, total))
    return out

def cpu_pcts(prev, now):
    """Percent busy between two cpu_times readings, one per entry."""
    out = []
    for (b0, t0), (b1, t1) in zip(prev or [], now):
        dt = t1 - t0
        out.append(round(100.0 * (b1 - b0) / dt, 1) if dt > 0 else 0.0)
    return out

def memory(text=None):
    m = {}
    for line in (text if text is not None else _read("/proc/meminfo")).splitlines():
        k, _, v = line.partition(":")
        if v.strip():
            m[k] = int(v.split()[0]) * 1024
    total = m.get("MemTotal", 0)
    avail = m.get("MemAvailable", m.get("MemFree", 0))
    return {"total": total, "used": max(total - avail, 0),
            "cached": m.get("Cached", 0) + m.get("Buffers", 0),
            "swap_total": m.get("SwapTotal", 0),
            "swap_used": max(m.get("SwapTotal", 0) - m.get("SwapFree", 0), 0)}

def disks(mounts=None, stat=os.statvfs):
    """[{mount, fs, total, used, pct}] for the real filesystems, one per device."""
    out, seen = [], set()
    for line in (mounts if mounts is not None else _read("/proc/self/mounts")).splitlines():
        f = line.split()
        if len(f) < 3 or f[2] not in DISKS or f[0] in seen:
            continue
        mnt = f[1].replace("\\040", " ")
        try:
            s = stat(mnt)
        except OSError:
            continue
        total = s.f_blocks * s.f_frsize
        if not total:
            continue
        seen.add(f[0])
        used = (s.f_blocks - s.f_bfree) * s.f_frsize
        avail = s.f_bavail * s.f_frsize
        out.append({"mount": mnt, "fs": f[2], "total": total, "used": used,
                    "pct": round(100.0 * used / (used + avail), 1) if used + avail else 0.0})
    return sorted(out, key=lambda d: (d["mount"] != "/", d["mount"]))

def proc_stat(text):
    """(name, state, cpu ticks, rss bytes) from one /proc/PID/stat line."""
    l, r = text.index("("), text.rindex(")")
    f = text[r + 2:].split()                 # f[0] is field 3, state
    return text[l + 1:r], f[0], int(f[11]) + int(f[12]), int(f[21]) * PAGE

def processes():
    """{pid: (name, state, ticks, rss)} for every process we can read."""
    out = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                out[int(d)] = proc_stat(_read("/proc/%s/stat" % d))
            except (ValueError, IndexError):
                pass                      # gone between listdir and open
    return out

def busiest(prev, now, secs, mem_total, n=TOP):
    """The n busiest processes between two processes() readings."""
    rows = []
    for pid, (name, st, ticks, rss) in now.items():
        p = prev.get(pid)
        cpu = 100.0 * (ticks - p[2]) / TICK / secs if p and p[0] == name and secs > 0 else 0.0
        rows.append({"pid": pid, "name": name, "state": st, "cpu": round(max(cpu, 0.0), 1),
                     "rss": rss, "mem": round(100.0 * rss / mem_total, 1) if mem_total else 0.0})
    rows.sort(key=lambda r: (-r["cpu"], -r["rss"]))
    return rows[:n]

def _uptime():
    try:
        return int(float(_read("/proc/uptime").split()[0]))
    except (IndexError, ValueError):
        return None

def read():
    """One reading of the brain: what /face/api/system serves."""
    global _last
    with _lock:
        t, s = _last
        if s and time.time() - t < FRESH:
            return s
        now = time.time()
        cpus, procs = cpu_times(), processes()
        if not _prev["cpus"] or now - _prev["t"] > 30:    # nothing to compare with: look twice
            _prev.update(t=now, cpus=cpus, procs=procs)
            time.sleep(0.25)
            now, cpus, procs = time.time(), cpu_times(), processes()
        pct = cpu_pcts(_prev["cpus"], cpus)
        mem = memory()
        load = _read("/proc/loadavg").split()
        s = {"host": socket.gethostname(), "at": int(now), "uptime": _uptime(),
             "cpu": pct[0] if pct else None, "cores": pct[1:],
             "load": [float(x) for x in load[:3]] if len(load) >= 3 else [],
             "tasks": len(procs), "memory": mem, "disks": disks(),
             "procs": busiest(_prev["procs"], procs, now - _prev["t"], mem["total"])}
        _prev.update(t=now, cpus=cpus, procs=procs)
        _last = (now, s)
        return s
