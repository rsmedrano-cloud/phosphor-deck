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
import json, os, re, sys, textwrap, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import DIM, AMB, PH, RED, RST, FG, RULE, HEAD, topbar, cut, vcut
import proc, tui, zoom
import cloudwatch as cw
import edit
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
SPANS = (("15m", "the last 15 minutes"), ("1h", "the last hour"), ("3h", "the last 3 hours"),
         ("12h", "the last 12 hours"), ("24h", "the last day"), ("3d", "the last 3 days"), ("7d", "the last week"))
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


def folded(text, w, wrap):
    """An item's screen lines. Wrapped: all of it, what continues indented.
    Not: its first line, cut."""
    parts = text.split("\n")
    if not wrap:
        return [cut(parts[0] + (" …" if len(parts) > 1 else ""), w)]
    out = []
    for n, part in enumerate(parts):
        indent = "  " if n else ""
        out += textwrap.wrap(part, w, initial_indent=indent, subsequent_indent="  " if w > 8 else "",
                             replace_whitespace=False) or [indent]
    return out


def marked(line, query):
    """The filter's words reversed where they show."""
    words = [re.escape(x) for x in query.split()]
    return re.sub("|".join(words), lambda m: "\x1b[7m" + m.group(0) + "\x1b[27m", line, flags=re.I) if words else line


def box(title, items, w, h, sel, wrap=False, query=""):
    """h lines w wide, and which item each line shows (None: the frame).
    `sel`: the picked item's index in this box, or None; the box scrolls to it."""
    room = max(0, h - 2)
    body = [(i, line) for i, it in enumerate(items) for line in folded(it["text"], max(1, w - 4), wrap)]
    mine = [n for n, (i, _) in enumerate(body) if i == (sel or 0)] or [0]
    # the picked item's end in sight, and its start when it's taller than the box
    top = max(0, min(mine[-1] - room + 1, mine[0], len(body) - room))
    edge = FG if sel is not None else RULE
    title = cut(title, w - 5)
    lines = [edge + "┌ " + (FG if sel is not None else DIM) + title + edge + " " + "─" * max(0, w - len(title) - 4) + "┐" + RST]
    shows = [None]
    for n in range(top, top + room):
        if n < len(body):
            i, text = body[n]
            paint = tui.INV if i == sel else items[i].get("color", "")
            fill = " " * (w - 4 - len(text))
            text = text if i == sel else marked(text, query)
            lines.append(edge + "│ " + RST + paint + text + fill + RST + edge + " │" + RST)
            shows.append(i)
        else:
            lines.append(edge + "│" + " " * (w - 2) + "│" + RST)
            shows.append(None)
    hidden = len(body) - room
    more = " +%d " % hidden if hidden > 0 else ""
    lines.append(edge + "└" + "─" * max(0, w - 2 - len(more)) + more + "┘" + RST)
    shows.append(None)
    return lines, shows


class Dashboard(cw.Reads, cw.Switches, tui.ListPanel):
    TITLE, SUB, INTERVAL = "CLOUDWATCH", "AWS", 120
    SHOWS = ("alarms", "metrics", "logs")
    BACKGROUND, WAITING = True, "asking AWS for alarms, metrics and logs…"
    FETCHED = ("alarms", "found", "logs", "metrics_at", "starts")
    KEYS = [("enter", "open"), ("tab", "next box"), ("/", "filter"), ("z", "expand"), ("w", "wrap"), ("t", "time"), ("e", "errors"),
            ("a", "alarms"), ("m", "metrics"), ("p", "profile"), ("r", "refresh"), ("q", "quit")]
    wrap, expanded = True, False
    SINCE = "%dh" % cw.HOURS          # how far back the logs go, without --since

    def __init__(self, aws, opts):
        super().__init__()
        self.aws, self.opts = aws, opts
        self.alarms, self.found, self.logs = [], [], []
        self.metrics_at, self.hits = 0.0, []     # hits: (x0, x1, screen row, row index)
        self.starts = []                         # each box's first row index
        self.search = opts.get("search", "").lower()
        if "--profile" in opts:
            self.SUB = opts["--profile"]

    def forget(self):
        self.alarms, self.found, self.logs, self.metrics_at = [], [], [], 0.0

    # ── asking AWS ────────────────────────────────────────────
    def instance_names(self):
        r = proc.run(cw.aws_argv(self.aws, self.opts, "describe-instances", "--query",
                                 "Reservations[].Instances[].[InstanceId,Tags[?Key=='Name']|[0].Value]",
                                 "--output", "text", service="ec2"), timeout=30, start_new_session=True)
        pairs = (l.split("\t") for l in (r.stdout or "").splitlines()) if r.returncode == 0 else []
        return {p[0]: clean(p[1]) for p in pairs if len(p) == 2 and p[1] != "None"}

    def fetch_metrics(self, pool):
        got, why = cw.ask_json(self.aws, self.opts, "list-metrics")
        if why:
            return []
        res = resources(got.get("Metrics") or [])
        names = self.instance_names() if any(k == "EC2" for k, _, _ in res) else {}
        if self.search:
            res = [(kind, name, ms) for kind, name, ms in res if self.search in " ".join(
                [kind, names.get(name, name)] + [m.get("Namespace", "") + " " + m["MetricName"] for m in ms]).lower()]
        read = lambda m: [] if self.closing.is_set() else cw.points(self.aws, self.opts, m)[0] or []
        with_data = []
        # only as many resources as there are boxes left to fill, not the whole account
        while res and len(with_data) < RESOURCES and not self.closing.is_set():
            batch, res = res[:RESOURCES - len(with_data)], res[RESOURCES - len(with_data):]
            drawn = iter(list(pool.map(read, [m for _, _, ms in batch for m in ms])))
            for kind, name, ms in batch:
                pts = [next(drawn) for _ in ms]
                if any(pts):           # a resource that's gone still lists its metrics
                    with_data.append((kind, name, list(zip(ms, pts))))
        return [(kind, names.get(name, name), ms) for kind, name, ms in with_data]

    def fetch(self):
        if "alarms" in self.SHOWS or "metrics" in self.SHOWS:   # a firing metric shows red
            got, why = cw.ask_json(self.aws, self.opts, "describe-alarms")
            if why:
                self.problem = why
                return []
            self.alarms = cw.alarm_rows(got)
        shown, why_logs = [], None
        if "logs" in self.SHOWS:
            names, why_logs = cw.groups(self.aws, self.opts)
            shown = [g for g in names or [] if self.search in g.lower()][:GROUPS]
        with ThreadPoolExecutor(8) as pool:
            if "metrics" in self.SHOWS and (time.time() - self.metrics_at >= METRICS_EVERY or not self.found):
                self.found, self.metrics_at = self.fetch_metrics(pool), time.time()
            read = lambda g: ([], None) if self.closing.is_set() else cw.troubles(self.aws, self.opts, g)
            self.logs = list(zip(shown, pool.map(read, shown)))
        if why_logs:
            self.logs = [("log groups", (None, why_logs))]
        rows = self.build(self.width)
        if not rows:
            self.problem = ("no metrics match %r" % self.search if self.search
                            else "no metrics with data in this account and region (p: another profile)")
        return rows

    def refresh(self):
        self.metrics_at = 0.0
        super().refresh()

    def since(self):
        return self.opts.get("--since", self.SINCE)

    def choose_since(self):
        got = edit.pick("how far back", [(s, words + ("  · in use" if s == self.since() else ""))
                                         for s, words in SPANS])
        tui.on()
        if got and got[0] != self.since():
            self.opts = dict(self.opts, **{"--since": got[0]})
            self.restart()

    def expand(self):
        """With several views: the picked box takes the screen. With one, the pane."""
        if len(self.SHOWS) > 1:
            self.expanded = not self.expanded
        else:
            super().expand()

    # ── what each box holds ───────────────────────────────────
    def boxes(self, w):
        """[(title, items)]: the alarms, one per resource, the logs last."""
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
        inner = self.item_width(w)
        for kind, name, ms in self.found:
            on = lambda m: any(a.get("MetricName") == m["MetricName"] and a.get("Dimensions") == m.get("Dimensions")
                               for a in firing)
            out.append(("%s  %s" % (kind, name), [metric_item(m, p, on(m), inner) for m, p in ms]))
        out.append(("LOGS  errors and warnings, last %s" % self.since(), self.log_items()))
        if "alarms" not in self.SHOWS:
            out = out[1:]
        if "logs" not in self.SHOWS:
            out = out[:-1]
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
                          "text": "▸ %s  %s" % (group, n + " errors/warnings" if events
                                               else "no errors or warnings · enter: all its lines"),
                          "color": AMB if events else PH})
            recent += [(e.get("timestamp", 0), group, events, e) for e in events[-100:]]
        for _, group, events, e in sorted(recent, key=lambda r: r[0], reverse=True)[:100]:
            line = cw.log_text(e.get("message", ""))
            items.append({"kind": "log", "group": group, "events": events, "event": e,
                          "text": "%s  %-8s %s" % (cw.when(e)[6:], cut(group.rsplit("/", 1)[-1], 8), line),
                          "color": RED if "ERROR" in line.upper()[:40] else ""})
        return items or [{"kind": "none", "text": "no log groups", "color": DIM}]

    def build(self, w):
        """Every box's items in one list: what j/k walk."""
        rows, self.starts = [], []
        for _, items in self.shown(w):
            self.starts.append(len(rows))
            rows += items
        return rows

    def shown(self, w):
        """The boxes with only what the filter matches."""
        boxes = self.boxes(w)
        if not self.query:
            return boxes
        none = [{"kind": "none", "text": "nothing matches", "color": DIM}]
        return [(title, [it for it in items if self.matches(title + " " + it["text"])] or none)
                for title, items in boxes]

    def filtered(self):
        self.rows = self.build(self.width)

    # ── drawing ───────────────────────────────────────────────
    def columns(self, w):
        return max(1, min(len(self.found) or 1, (w - ALARMS_W) // BOX_W))

    def box_width(self, w):
        return (w - ALARMS_W) // self.columns(w) if w >= WIDE else w

    def item_width(self, w):
        return self.box_width(w) - 4

    def compose(self, w, h):
        """The body, h lines: [text] and the taps it answers."""
        boxes = self.shown(w)
        self.rows = self.build(w)
        self.sel = min(self.sel, max(0, len(self.rows) - 1))
        picked = max([i for i, s in enumerate(self.starts) if s <= self.sel] or [0])
        at = lambda i: self.sel - self.starts[i] if i == picked else None
        screen, hits = [""] * h, []

        def place(i, x, y, bw, bh):
            lines, shows = box(boxes[i][0], boxes[i][1], bw, bh, at(i), self.wrap, self.query)
            for n, (line, item) in enumerate(zip(lines, shows)):
                if y + n < h:
                    screen[y + n] += line        # boxes are placed left to right
                    hits.append((x + 1, x + bw, y + n, self.starts[i] + item if item is not None else self.starts[i]))

        if self.expanded:
            place(picked, 0, 0, w, h)
        elif len(self.SHOWS) == 1 and self.columns(w) > 1:
            self.grid(boxes, picked, place, screen, w, h)
        elif len(self.SHOWS) > 1 and w >= WIDE:
            res = list(range(1, len(boxes) - 1))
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

    def grid(self, boxes, picked, place, screen, w, h):
        """Boxes side by side, scrolled by rows so the picked one shows."""
        cols, bw = self.columns(w), self.box_width(w)
        lines = [list(range(i, min(i + cols, len(boxes)))) for i in range(0, len(boxes), cols)]
        heights = [max(len(boxes[i][1]) for i in line) + 2 for line in lines]
        first, y = 0, 0
        while sum(heights[first:picked // cols + 1]) > h and first < picked // cols:
            first += 1
        for line, bh in zip(lines[first:], heights[first:]):
            bh = min(bh, h - y)
            if bh < 3:
                break
            for c, i in enumerate(line):
                place(i, c * bw, y, bw, bh)
            for n in range(y, y + bh):
                screen[n] += " " * ((cols - len(line)) * bw)
            y += bh

    def state(self):
        """The header's right end."""
        firing = sum(1 for a in self.alarms if a.get("StateValue") == "ALARM")
        return "%d firing" % firing if firing else "ok"

    def header(self, w):
        sub = self.SUB + (" · " + self.search if self.search else "")
        if self.query:
            sub += " · filter: %s (Esc: all)" % self.query
        return topbar(self.TITLE, sub, "refreshing…" if self.job else self.state(), w)

    def lines(self, w, sel):
        """For a pane too short for boxes: ListPanel's summary reads this."""
        return [r.get("color", "") + cut(" " + r["text"], w - 1) + RST for r in self.rows]

    def frame(self, cols, height):
        if zoom.short(height) or self.problem or not self.rows:
            return super().frame(cols, height)
        self.width, self.short = cols, False
        body, hits = self.compose(cols, max(6, height - HEAD - 2))
        self.hits = [(x0, x1, y + HEAD + 1, r) for x0, x1, y, r in hits]
        keys = " " + "  ".join(AMB + k + RST + FG + " " + l + RST for k, l in self.KEYS)
        head = self.header(cols)
        if zoom.here():                      # the ⤢ every panel has: a tap zooms the pane
            head[0] = zoom.mark(self.header(cols - 3)[0], cols)
        return head + body + [vcut(keys, cols), vcut(" " + self.msg, cols) if self.msg else ""]

    # ── keys and taps ─────────────────────────────────────────
    def jump(self, step):
        here = max([i for i, s in enumerate(self.starts) if s <= self.sel] or [0])
        if self.starts:
            self.sel, self.msg = self.starts[(here + step) % len(self.starts)], ""

    def key(self, k):
        if isinstance(k, tuple) and k[0] == "MOUSE" and k[4] and k[1] == 0:
            x, y = k[2], k[3]
            if zoom.on_mark(x, y, self.width):
                zoom.toggle()
                return True
            hit = next((r for x0, x1, row, r in self.hits if row == y and x0 <= x <= x1), None)
            if hit is not None:
                if hit == self.sel and self.rows:    # a second tap opens it
                    self.act("enter", self.rows[hit])
                self.sel, self.msg = hit, ""
                return True
        if k == "t" and ("logs" in self.SHOWS or "tail" in self.SHOWS):
            self.choose_since()
            return True
        if k == "w":
            self.wrap = not self.wrap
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

    def follow(self, group, line=None):
        """The group's log as it arrives; q or Esc comes back here. As far
        back as this screen goes, on the line picked when one was."""
        opts = {f: v for f, v in self.opts.items() if f != "search"}
        panel = TailBoard(self.aws, dict(opts, **{"--since": self.since()}), group)
        panel.at = line
        self.into(panel)

    def act(self, k, row):
        kind = row["kind"]
        if k == "r":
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
            self.follow(row["group"], row.get("event"))


class MetricsBoard(Dashboard):
    """`cw metrics`: only the resources' boxes."""
    TITLE, SHOWS = "METRICS", ("metrics",)
    WAITING = "asking AWS for the metrics…"
    KEYS = [("enter", "last 3h"), ("tab", "next box"), ("/", "filter"), ("z", "expand"), ("m", "all"),
            ("p", "profile"), ("r", "refresh"), ("q", "quit")]

    def columns(self, w):
        return max(1, min(len(self.found) or 1, w // BOX_W))

    def box_width(self, w):
        return w // self.columns(w)

    def state(self):
        return "%d resources" % len(self.found)


class LogsBoard(Dashboard):
    """`cw logs`: only the errors and warnings."""
    TITLE, SHOWS, INTERVAL = "LOGS", ("logs",), 30     # FilterLogEvents isn't billed by the request
    WAITING = "asking AWS for the logs…"
    KEYS = [("enter", "follow"), ("/", "filter"), ("t", "time"), ("z", "expand"), ("w", "wrap"), ("e", "errors"),
            ("p", "profile"), ("r", "refresh"), ("q", "quit")]

    def columns(self, w):
        return 1

    def box_width(self, w):
        return w

    def state(self):
        n = sum(len(events or []) for _, (events, _) in self.logs)
        return ("%d errors/warnings" % n if n else "no errors or warnings") + self.asked()

    def asked(self):
        """When it last heard from AWS: a quiet log and a stuck screen look alike."""
        return time.strftime(" · %H:%M:%S", time.localtime(self.last)) if self.last else ""


KEEP = 2000          # lines of a followed log kept to scroll and filter


class TailBoard(LogsBoard):
    """`cw GROUP`: a log as it arrives, wrapped, to scroll back and filter.
    It asks what `aws logs tail --follow` asks, every 5 seconds too."""
    TITLE, SHOWS, INTERVAL = "TAIL", ("tail",), 5
    WAITING = "asking AWS for the log…"
    FETCHED = ("events", "newest", "failed", "starts")
    KEYS = [("enter", "whole line"), ("l", "log group"), ("t", "time"), ("/", "filter"), ("z", "expand"),
            ("w", "wrap"), ("G", "follow"), ("p", "profile"), ("q", "quit")]
    SINCE = "10m"
    at = None            # the line to open on, once it's there

    def __init__(self, aws, opts, group):
        super().__init__(aws, opts)
        self.group, self.stick = clean(group), True      # stick: stay on the newest line
        self.events, self.newest, self.failed = [], None, ""

    def forget(self):
        self.events, self.newest, self.failed, self.stick = [], None, "", True

    def choose_group(self):
        names, why = cw.groups(self.aws, self.opts)
        if not names:
            self.say(why or "no log groups in this account and region")
            return
        # the picker cuts its first column short: the name's end there, all of it beside
        got = edit.pick("log group", [(n.rstrip("/").rsplit("/", 1)[-1],
                                       n + ("  · in use" if n == self.group else ""), n) for n in names])
        tui.on()
        if got and got[2] != self.group:
            self.group = got[2]
            self.restart()

    def key(self, k):
        if k == "l":              # not in act(): it must work on a group that can't be read
            self.choose_group()
            return True
        return super().key(k)

    def fetch(self):
        since = self.newest
        if since is None:
            since = int((time.time() - cw.seconds(self.since())) * 1000)
        else:
            since -= 30000       # lines can reach AWS late: the last half minute again
        got, why = cw.events_since(self.aws, self.opts, self.group, since, self.opts.get("--filter"))
        self.failed = cw.login_hint(why, self.opts) or why or "" if why else ""
        if why and not self.events:
            self.problem = self.failed
            return []
        if got:
            key = lambda e: e.get("eventId") or (e.get("timestamp"), e.get("message"))
            merged = {key(e): e for e in self.events + got}
            self.events = sorted(merged.values(), key=lambda e: e.get("timestamp", 0))[-KEEP:]
            self.newest = self.events[-1].get("timestamp", 0)
        return self.build(self.width)

    def boxes(self, w):
        items = []
        for e in self.events:
            text = cw.log_text(e.get("message", ""))
            up = text.upper()[:80]
            items.append({"kind": "event", "event": e, "text": "%s  %s" % (cw.when(e)[6:], text),
                          "color": RED if "ERROR" in up else AMB if "WARN" in up else ""})
        quiet = "nothing in the last %s yet (t: further back, l: another group)" % self.since()
        return [(self.group, items or [{"kind": "none", "text": quiet, "color": DIM}])]

    def take(self, rows):
        super().take(rows)
        if self.at and self.events:
            want = self.at.get("eventId")
            found = [i for i, r in enumerate(self.rows) if r.get("event", {}).get("eventId") == want]
            self.at = None
            if want and found:
                self.sel, self.stick = found[0], False
        if self.stick:
            self.sel = max(0, len(self.rows) - 1)

    def filtered(self):
        super().filtered()
        self.sel, self.stick = max(0, len(self.rows) - 1), True

    def move(self, d):
        super().move(d)
        self.stick = self.sel >= len(self.rows) - 1       # scrolled up: stay there

    def state(self):
        if self.failed:
            return "couldn't read, trying again"
        return ("following" if self.stick else "paused · G follows") + self.asked()

    def header(self, w):
        sub = self.group + " · " + self.since() + (" · filter: %s (Esc: all)" % self.query if self.query else "")
        return topbar(self.TITLE, sub, self.state(), w)     # no "refreshing…": it always is

    def act(self, k, row):
        if k == "enter" and row["kind"] == "event":
            message = row["event"].get("message", "")
            try:
                message = json.dumps(json.loads(message), indent=2, ensure_ascii=False)
            except ValueError:
                pass
            self.page(cw.when(row["event"]) + "\n\n" + clean(message, lines=True))
