"""A machine's containers for the web face's containers view (ctop's place,
#160): name, state, CPU, memory, uptime and image. The listing is
`phosphor containers`' own (docker, else podman, over the same ssh for a
fleet host), plus one `stats --no-stream` for the running ones. Read only
while a browser asks, at most every FRESH seconds per machine however many
browsers do. Read-only: nothing here starts or stops anything."""

import re
import threading
import time

import containers

FRESH = 4.0          # seconds a reading is served again instead of read anew
STATS_T = 10         # seconds `stats --no-stream` gets before it's left out
MARK = "@@STATS"

def script():
    """`phosphor containers`' listing, then the engine's own one look at CPU
    and memory. A stats that hangs (a wedged daemon) costs its numbers, not
    the list."""
    return containers.LIST + (
        "echo '%s'\n"
        'if command -v timeout >/dev/null 2>&1; then t="timeout %d"; else t=; fi\n'
        "$t $e stats --no-stream --format '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}' 2>/dev/null\n"
        "exit 0\n") % (MARK, STATS_T)

UNITS = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12,
         "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "tib": 1024 ** 4}

_locks, _last = {}, {}
_guard = threading.Lock()


def size(text):
    """"12.3MiB" / "512kB" / "1.2GB" -> bytes, or None."""
    m = re.match(r"\s*([\d.]+)\s*([A-Za-z]*)\s*$", text or "")
    if not m:
        return None
    try:
        return int(float(m.group(1)) * UNITS[(m.group(2) or "b").lower()])
    except (ValueError, KeyError):
        return None


def pct(text):
    try:
        return round(float((text or "").strip().rstrip("%")), 2)
    except ValueError:
        return None


def parse_stats(text):
    """{name: {cpu, mem, mem_limit, mem_pct}} from the stats lines."""
    out = {}
    for line in text.splitlines():
        f = line.split("\t")
        if len(f) != 4:
            continue
        used, _, limit = f[2].partition("/")
        out[containers.clean(f[0]).strip()] = {"cpu": pct(f[1]), "mem": size(used),
                                               "mem_limit": size(limit), "mem_pct": pct(f[3])}
    return out


def build(name, engine, rows, stats, problem):
    """What /face/api/containers serves: the running ones first (busiest
    first), then the rest; each with `phosphor containers --json`'s fields
    and its numbers when it's running."""
    order = {"running": 0, "restarting": 1, "paused": 2}
    items = []
    for n, st, status, image in rows:
        s = stats.get(n, {}) if st.lower() == "running" else {}
        h = re.search(r"\((healthy|unhealthy|health: starting)\)", status)
        items.append({"name": n, "state": st, "tag": containers.classify(st, status)[1],
                      "status": status, "image": image,
                      "since": re.sub(r"^(Restarting|Created|Paused)\s*(\(-?\d+\))?\s*", "",
                                      re.sub(r"\s*\([^)]*\)\s*$", "", containers.since(status))),
                      "health": h.group(1).replace("health: ", "") if h else None,
                      "exit": containers.exit_code(status),
                      "cpu": s.get("cpu"), "mem": s.get("mem"), "mem_limit": s.get("mem_limit"),
                      "mem_pct": s.get("mem_pct")})
    items.sort(key=lambda c: (order.get(c["state"].lower(), 3), -(c["cpu"] or 0), c["name"]))
    run = sum(1 for c in items if c["state"].lower() == "running")
    return {"host": name, "engine": engine or None, "problem": problem or None, "at": int(time.time()),
            "running": run, "total": len(items),
            "cpu": round(sum(c["cpu"] or 0 for c in items), 2) if stats else None,
            "mem": sum(c["mem"] or 0 for c in items) if stats else None,
            "containers": items}


def fetch(name, target, demo=False):
    """One look at a machine (target None: this one)."""
    if demo:
        engine, rows, problem = containers.fetch(name, target, demo=True)
        fake = {n: {"cpu": round(0.3 + 2.1 * i, 2), "mem": (40 + 90 * i) * 1024 ** 2,
                    "mem_limit": 8 * 1024 ** 3, "mem_pct": round((40 + 90 * i) / 81.92, 2)}
                for i, (n, *_r) in enumerate(rows)}
        return build(name, engine, rows, fake, problem)
    rc, out = containers.run(target, script(), timeout=STATS_T + 20)
    if rc in (255, -1):
        return build(name, "", [], {}, "can't reach %s over ssh" % name)
    head, _, tail = out.partition(MARK)
    engine, rows, err = containers.parse(head)
    if not engine:
        return build(name, "", [], {}, "no docker or podman on %s" % name)
    if err and not rows:
        return build(name, engine, [], {}, err)
    return build(name, engine, rows, parse_stats(tail), "")


def read(prof, host=None, demo=False):
    """The reading for `host` (a profile host's name; None: the brain), or
    None when `host` isn't one of the profile's."""
    where = containers.find(prof, host)
    if where is None:
        return None
    name, target = where
    with _guard:
        lock = _locks.setdefault(name, threading.Lock())
    with lock:
        t, r = _last.get(name, (0.0, None))
        if r is not None and time.time() - t < FRESH:
            return r
        r = fetch(name, target, demo)
        _last[name] = (time.time(), r)
        return r
