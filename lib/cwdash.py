"""The `phosphor cloudwatch` dashboard: boxes on one screen.

    ┌ ALARMS ──┐┌ EC2 web ───────┐┌ RDS main ──────┐
    │          ││ its metrics    ││ its metrics    │
    └──────────┘└────────────────┘└────────────────┘
    ┌ LOGS ────────────────────────────────────────┐
    │ each group, then its newest errors           │
    └──────────────────────────────────────────────┘

One box per resource with data: the AWS kinds in KINDS with their headline
metrics, and every namespace of your own. A narrow screen stacks the boxes.
What it asks of AWS is in lib/cloudwatch.py's docstring.
"""
import os, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import DIM, AMB, PH, RED, RST, FG, RULE, HEAD, topbar, cut, vcut
import proc, tui, zoom
import cloudwatch as cw
from sanitize import clean

# namespace: (what the box calls it, its dimensions, the metrics worth a line)
KINDS = {
    "AWS/EC2": ("EC2", ("InstanceId",), ("CPUUtilization", "NetworkIn", "NetworkOut", "CPUCreditBalance",
                                         "StatusCheckFailed")),
    "AWS/RDS": ("RDS", ("DBInstanceIdentifier",), ("CPUUtilization", "DatabaseConnections", "FreeableMemory",
                                                   "FreeStorageSpace", "ReadLatency", "WriteLatency")),
    "AWS/Lambda": ("LAMBDA", ("FunctionName",), ("Invocations", "Errors", "Duration", "Throttles")),
    "AWS/ApplicationELB": ("ALB", ("LoadBalancer",), ("RequestCount", "TargetResponseTime",
                                                      "HTTPCode_Target_5XX_Count", "HTTPCode_ELB_5XX_Count")),
    "AWS/ECS": ("ECS", ("ClusterName", "ServiceName"), ("CPUUtilization", "MemoryUtilization")),
    "AWS/SQS": ("SQS", ("QueueName",), ("ApproximateNumberOfMessagesVisible", "NumberOfMessagesSent",
                                        "ApproximateAgeOfOldestMessage")),
}
RESOURCES, PER_RESOURCE, GROUPS = 8, 9, 6
METRICS_EVERY = 300      # seconds: their points are 5 minutes apart anyway
WIDE = 100               # columns from which the boxes sit side by side
ALARMS_W, BOX_W = 34, 52


def resources(metrics):
    """[(kind, name, [metric, ...])] worth a box, from list-metrics' answer."""
    found = {}
    for m in metrics:
        ns = m.get("Namespace", "")
        dims = {d.get("Name"): d.get("Value", "") for d in m.get("Dimensions") or []}
        if ns in KINDS:
            kind, keys, wanted = KINDS[ns]
            if set(dims) != set(keys) or m.get("MetricName") not in wanted:
                continue
            name = dims[keys[-1]]
        elif ns.startswith("AWS/"):
            continue
        else:
            kind, name = ns, " ".join(v for _, v in sorted(dims.items()))
        found.setdefault((ns, kind, name), []).append(m)
    out = []
    for (ns, kind, name), ms in found.items():
        order = KINDS[ns][2] if ns in KINDS else ()
        ms.sort(key=lambda m: (order.index(m["MetricName"]) if m["MetricName"] in order else 0, m["MetricName"]))
        out.append((kind, name, ms[:PER_RESOURCE]))
    ranked = [k[0] for k in KINDS.values()]
    # your own first, then AWS's in KINDS' order
    return sorted(out, key=lambda r: (ranked.index(r[0]) + 1 if r[0] in ranked else 0, r[0], r[1]))


def statistic(name):
    if "StatusCheck" in name or name.endswith("Down"):
        return "Maximum"
    if any(w in name for w in ("Invocations", "Errors", "Throttles", "RequestCount", "_Count", "MessagesSent",
                               "NetworkIn", "NetworkOut")):
        return "Sum"
    return "Average"


def human(name, v):
    if "Percent" in name or "Utilization" in name:
        return "%.1f%%" % v
    if "Latency" in name or name == "TargetResponseTime":
        return "%.0fms" % (v * 1000)
    if any(w in name for w in ("Bytes", "Memory", "Space", "NetworkIn", "NetworkOut")):
        for unit in ("B", "K", "M", "G"):
            if abs(v) < 1024:
                return "%.0f%s" % (v, unit) if unit in "BK" else "%.1f%s" % (v, unit)
            v /= 1024.0
        return "%.1fT" % v
    return "%.0f" % v if abs(v) >= 100 else "%.3g" % v


def metric_item(m, pts, firing, w):
    """One metric in `w` columns: name, graph, value."""
    name = m["MetricName"]
    stat = statistic(name)
    v = [p[stat] for p in pts if stat in p]
    label = min(24, max(10, w - 22))
    graph = max(0, w - label - 10)
    text = "%-*s %-*s %8s" % (label, cut(name, label), graph, cw.spark(v[-graph:]) if v and graph else "",
                             human(name, v[-1]) if v else "-")
    return {"kind": "metric", "text": text, "color": RED if firing else "", "metric": m}


def short_names(names):
    """Alarm names without the prefix they all share (up to a - or _)."""
    pre = os.path.commonprefix(names) if len(names) > 1 else ""
    pre = pre[:max(pre.rfind("-"), pre.rfind("_")) + 1]
    return {n: n[len(pre):] or n for n in names}


def box(title, items, w, h, sel):
    """h lines w wide, and which item each line shows (None: the frame).
    `sel`: the picked item's index in this box, or None; the box scrolls to it."""
    room = max(0, h - 2)
    top = max(0, min((sel or 0) - room + 1, len(items) - room)) if len(items) > room else 0
    edge = FG if sel is not None else RULE
    title = cut(title, w - 5)
    lines = [edge + "┌ " + (FG if sel is not None else DIM) + title + edge + " " + "─" * max(0, w - len(title) - 4) + "┐" + RST]
    shows = [None]
    for i in range(top, top + room):
        if i < len(items):
            it = items[i]
            body = cut(it["text"], w - 4)
            paint = tui.INV if i == sel else it.get("color", "")
            lines.append(edge + "│ " + RST + paint + body + " " * (w - 4 - len(body)) + RST + edge + " │" + RST)
            shows.append(i)
        else:
            lines.append(edge + "│" + " " * (w - 2) + "│" + RST)
            shows.append(None)
    hidden = len(items) - room
    more = " +%d " % hidden if hidden > 0 else ""
    lines.append(edge + "└" + "─" * max(0, w - 2 - len(more)) + more + "┘" + RST)
    shows.append(None)
    return lines, shows


class Dashboard(tui.ListPanel):
    TITLE, SUB, INTERVAL = "CLOUDWATCH", "AWS", 120
    KEYS = [("enter", "open"), ("tab", "next box"), ("e", "errors"), ("a", "alarms"), ("m", "metrics"),
            ("r", "refresh"), ("q", "quit")]

    def __init__(self, aws, opts):
        super().__init__()
        self.aws, self.opts = aws, opts
        self.alarms, self.found, self.logs = [], [], []
        self.metrics_at, self.hits = 0.0, []     # hits: (x0, x1, screen row, row index)
        self.starts = []                         # each box's first row index
        if "--profile" in opts:
            self.SUB = opts["--profile"]

    # ── asking AWS ────────────────────────────────────────────
    def instance_names(self):
        r = proc.run(cw.aws_argv(self.aws, self.opts, "describe-instances", "--query",
                                 "Reservations[].Instances[].[InstanceId,Tags[?Key=='Name']|[0].Value]",
                                 "--output", "text", service="ec2"), timeout=30)
        pairs = (l.split("\t") for l in (r.stdout or "").splitlines()) if r.returncode == 0 else []
        return {p[0]: clean(p[1]) for p in pairs if len(p) == 2 and p[1] != "None"}

    def fetch_metrics(self, pool):
        got, why = cw.ask_json(self.aws, self.opts, "list-metrics")
        if why:
            return []
        res = resources(got.get("Metrics") or [])
        flat = [m for _, _, ms in res for m in ms]
        drawn = iter(list(pool.map(lambda m: cw.points(self.aws, self.opts, m)[0] or [], flat)))
        names = self.instance_names() if any(k == "EC2" for k, _, _ in res) else {}
        out = []
        for kind, name, ms in res:
            pts = [next(drawn) for _ in ms]
            if any(pts):               # a resource that's gone still lists its metrics
                out.append((kind, names.get(name, name), list(zip(ms, pts))))
        return out[:RESOURCES]

    def fetch(self):
        got, why = cw.ask_json(self.aws, self.opts, "describe-alarms")
        if why:
            self.problem = why
            return []
        self.alarms = cw.alarm_rows(got)
        names, why_logs = cw.groups(self.aws, self.opts)
        shown = (names or [])[:GROUPS]
        with ThreadPoolExecutor(8) as pool:
            if time.time() - self.metrics_at >= METRICS_EVERY or not self.found:
                self.found, self.metrics_at = self.fetch_metrics(pool), time.time()
            self.logs = list(zip(shown, pool.map(lambda g: cw.troubles(self.aws, self.opts, g), shown)))
        if why_logs:
            self.logs = [("log groups", (None, why_logs))]
        return self.build(self.width)

    def update(self):
        if not self.last and sys.stdout.isatty():   # the first answers take a few seconds
            sys.stdout.write("\x1b[H\x1b[J " + DIM + "asking AWS for alarms, metrics and logs…" + RST)
            sys.stdout.flush()
        super().update()

    # ── what each box holds ───────────────────────────────────
    def boxes(self, w):
        """[(title, items)]: the alarms, one per resource, the logs last."""
        wide = w >= WIDE
        short = short_names([a.get("AlarmName", "") for a in self.alarms])
        items = []
        for a in self.alarms:
            state = a.get("StateValue", "?")
            mark, col = {"ALARM": ("ALARM", RED), "OK": ("ok", PH)}.get(state, ("no data", AMB))
            items.append({"kind": "alarm", "alarm": a, "color": col,
                          "text": "● %-7s %s" % (mark, short[a.get("AlarmName", "")])})
        firing = [a for a in self.alarms if a.get("StateValue") == "ALARM"]
        out = [("ALARMS  %s" % ("%d firing" % len(firing) if firing else "%d ok" % len(self.alarms)),
                items or [{"kind": "none", "text": "no alarms", "color": DIM}])]
        inner = self.box_width(w) - 4
        for kind, name, ms in self.found:
            on = lambda m: any(a.get("MetricName") == m["MetricName"] and a.get("Dimensions") == m.get("Dimensions")
                               for a in firing)
            out.append(("%s  %s" % (kind, name), [metric_item(m, p, on(m), inner if wide else w - 4) for m, p in ms]))
        out.append(("LOGS  errors and warnings, last %dh" % cw.HOURS, self.log_items()))
        return out

    def log_items(self):
        """A line per group, then everybody's errors and warnings, newest first."""
        items, recent = [], []
        for group, (events, why) in self.logs:
            if why:
                items.append({"kind": "none", "text": "%s  couldn't read: %s" % (group, why), "color": AMB})
                continue
            n = "%d%s" % (len(events), "+" if len(events) >= cw.MOST * cw.BATCHES else "")
            items.append({"kind": "log", "group": group, "events": events,
                          "text": "▸ %s  %s" % (group, n + " errors/warnings" if events else "clean"),
                          "color": AMB if events else PH})
            recent += [(e.get("timestamp", 0), group, events, e) for e in events[-100:]]
        for _, group, events, e in sorted(recent, key=lambda r: r[0], reverse=True)[:100]:
            line = cw.log_line(e.get("message", ""))
            items.append({"kind": "log", "group": group, "events": events,
                          "text": "%s  %-8s %s" % (cw.when(e)[6:], cut(group.rsplit("/", 1)[-1], 8), line),
                          "color": RED if "ERROR" in line.upper()[:40] else ""})
        return items or [{"kind": "none", "text": "no log groups", "color": DIM}]

    def build(self, w):
        """Every box's items in one list: what j/k walk."""
        rows, self.starts = [], []
        for _, items in self.boxes(w):
            self.starts.append(len(rows))
            rows += items
        return rows

    # ── drawing ───────────────────────────────────────────────
    def columns(self, w):
        return max(1, min(len(self.found) or 1, (w - ALARMS_W) // BOX_W))

    def box_width(self, w):
        return (w - ALARMS_W) // self.columns(w) if w >= WIDE else w

    def compose(self, w, h):
        """The body, h lines: [text] and the taps it answers."""
        boxes = self.boxes(w)
        self.rows = self.build(w)
        self.sel = min(self.sel, max(0, len(self.rows) - 1))
        picked = max([i for i, s in enumerate(self.starts) if s <= self.sel] or [0])
        at = lambda i: self.sel - self.starts[i] if i == picked else None
        screen, hits = [""] * h, []

        def place(i, x, y, bw, bh):
            lines, shows = box(boxes[i][0], boxes[i][1], bw, bh, at(i))
            for n, (line, item) in enumerate(zip(lines, shows)):
                if y + n < h:
                    screen[y + n] += line        # boxes are placed left to right
                    hits.append((x + 1, x + bw, y + n, self.starts[i] + item if item is not None else self.starts[i]))

        res = list(range(1, len(boxes) - 1))
        if w >= WIDE:
            cols, bw = self.columns(w), self.box_width(w)
            grid = [res[i:i + cols] for i in range(0, len(res), cols)] or [[]]
            heights = [max([len(boxes[i][1]) for i in line] or [1]) + 2 for line in grid]
            top = max(sum(heights), min(len(boxes[0][1]) + 2, h // 2))
            top = min(top, max(3, h - 8))        # the logs keep 8 lines
            heights[-1] += max(0, top - sum(heights))
            # alarms down the left, drawn first so each screen line grows rightwards
            place(0, 0, 0, ALARMS_W, top)
            y = 0
            for line, bh in zip(grid, heights):
                bh = min(bh, top - y)
                if bh < 3:
                    break
                for c, i in enumerate(line):
                    place(i, ALARMS_W + c * bw, y, bw, bh)
                for n in range(y, y + bh):       # a short last row of boxes: nothing beside it
                    screen[n] += " " * ((cols - len(line)) * bw)
                y += bh
            place(len(boxes) - 1, 0, top, w, max(3, h - top))
        else:
            # one column: the picked box gets what it needs, the others share the rest
            n = len(boxes)
            share = max(3, h // n)
            heights = [min(len(items) + 2, share) for _, items in boxes]
            heights[picked] = min(len(boxes[picked][1]) + 2, max(3, h - sum(heights) + heights[picked]))
            heights[-1] = max(heights[-1], h - sum(heights[:-1]))
            first, y = 0, 0
            while sum(heights[first:picked + 1]) > h and first < picked:
                first += 1
            for i in range(first, n):
                bh = min(heights[i], h - y)
                if bh < 3:
                    break
                place(i, 0, y, w, bh)
                y += bh
        return screen, hits

    def header(self, w):
        firing = sum(1 for a in self.alarms if a.get("StateValue") == "ALARM")
        return topbar(self.TITLE, self.SUB, "%d firing" % firing if firing else "ok", w)

    def lines(self, w, sel):
        """For a pane too short for boxes: ListPanel's summary reads this."""
        return [r.get("color", "") + cut(" " + r["text"], w - 1) + RST for r in self.rows]

    def frame(self, cols, height):
        if zoom.short(height) or self.problem or not self.alarms and not self.logs:
            return super().frame(cols, height)
        self.width, self.short = cols, False
        body, hits = self.compose(cols, max(6, height - HEAD - 2))
        self.hits = [(x0, x1, y + HEAD + 1, r) for x0, x1, y, r in hits]
        keys = " " + "  ".join(AMB + k + RST + FG + " " + l + RST for k, l in self.KEYS)
        return self.header(cols) + body + [vcut(keys, cols), vcut(" " + self.msg, cols) if self.msg else ""]

    # ── keys and taps ─────────────────────────────────────────
    def jump(self, step):
        here = max([i for i, s in enumerate(self.starts) if s <= self.sel] or [0])
        if self.starts:
            self.sel, self.msg = self.starts[(here + step) % len(self.starts)], ""

    def key(self, k):
        if isinstance(k, tuple) and k[0] == "MOUSE" and k[4] and k[1] == 0:
            x, y = k[2], k[3]
            hit = next((r for x0, x1, row, r in self.hits if row == y and x0 <= x <= x1), None)
            if hit is not None:
                if hit == self.sel and self.rows:    # a second tap opens it
                    self.act("enter", self.rows[hit])
                self.sel, self.msg = hit, ""
                return True
        if k in ("\t", "\x1b[C"):
            self.jump(1); return True
        if k in ("\x1b[Z", "\x1b[D"):
            self.jump(-1); return True
        if isinstance(k, str) and k.isdigit() and 0 < int(k) <= len(self.starts):
            self.sel, self.msg = self.starts[int(k) - 1], ""
            return True
        return super().key(k)

    def into(self, panel):
        """A full panel over this one; q or Esc comes back."""
        panel.OPENED = True
        panel.run()
        tui.on()

    def follow(self, group):
        """The group's log as it arrives, until Ctrl-C, then back here."""
        tui.off()
        print(DIM + "-- %s: new lines every 5s; Ctrl-C goes back --" % group + RST, flush=True)
        prev = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            subprocess.call([sys.executable, cw.SANITIZE, "--"] + cw.tail_argv(self.aws, group, self.opts),
                            env=dict(os.environ, PYTHONUNBUFFERED="1"))
        finally:
            signal.signal(signal.SIGINT, prev)
        tui.on()

    def act(self, k, row):
        kind = row["kind"]
        if k == "r":
            self.metrics_at = 0.0
            self.refresh()
        elif k == "a":
            self.into(cw.Alarms(self.aws, self.opts))
        elif k == "m":
            self.into(cw.Metrics(self.aws, self.opts))
        elif k == "e":
            if kind != "log" or not row["events"]:
                self.say("pick a line in LOGS that has errors", DIM)
            else:
                self.page("\n".join([row["group"] + " · errors and warnings, oldest first", ""] +
                                    ["%s  %s" % (cw.when(e), cw.log_line(e.get("message", "")))
                                     for e in row["events"][-cw.MOST:]]))
        elif k != "enter":
            return
        elif kind == "alarm":
            a = row["alarm"]
            extra = "\n\n" + cw.metric_history(self.aws, self.opts, a) if a.get("MetricName") else ""
            self.page(cw.alarm_detail(a) + extra)
        elif kind == "metric":
            self.page(cw.metric_history(self.aws, self.opts, row["metric"]))
        elif kind == "log":
            self.follow(row["group"])
