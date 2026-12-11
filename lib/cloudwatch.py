"""phosphor cloudwatch - AWS CloudWatch logs, alarms and metrics, right here.

    phosphor cloudwatch                        # the dashboard (lib/cwdash.py): alarms, resources, logs
    phosphor cloudwatch /aws/lambda/checkout   # follow that one
    phosphor cloudwatch /aws/lambda/checkout --profile work --region eu-south-2
    phosphor cloudwatch /ecs/api --since 1h --filter ERROR
    phosphor cloudwatch tail /ecs/api          # the same as naming it alone
    phosphor cloudwatch alarms                 # every alarm, the firing ones first (also: alerts)
    phosphor cloudwatch metrics [TEXT]         # the dashboard's metric boxes alone, those matching TEXT
    phosphor cloudwatch logs [TEXT]            # its errors and warnings alone, of the groups matching TEXT

On a terminal a followed group is a viewer: long lines wrap, / filters, and
what's above can be scrolled back to (lib/cwdash.py, TailBoard). Piped, it's
`aws logs tail --follow` itself.

Each of those is a screen of its own, to put in a pane: a tab with several
makes the layout you want (doc/manual/commands.md has a 2x2 one).

It uses the aws CLI and whatever it's logged in as (`aws sso login`, keys,
AWS_PROFILE): phosphor reads and stores no credential of its own.

It follows with `aws logs tail --follow`, which asks FilterLogEvents for
what's new every 5 seconds. It never starts a Live Tail session (billed per
minute) or a Logs Insights query (billed per GB scanned). Ctrl-C stops.
What it prints goes through lib/sanitize.py: lines and colors, no escapes.

Alarms and metrics use DescribeAlarms (once a minute while open), ListMetrics
and GetMetricStatistics, never GetMetricData, which AWS bills from the first
request. The dashboard asks again every 2 minutes while it's open (metrics every 5).
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui import BAD, DIM, RST, REPO, AMB, PH, RED
import deckconf, edit, proc, tui, zoom
from sanitize import clean, clean_tree

PHOSPHOR = os.path.join(REPO, "phosphor")
SANITIZE = os.path.join(REPO, "lib", "sanitize.py")
USAGE = ("usage: phosphor cloudwatch [[tail] GROUP] [--profile P] [--region R] [--since 10m] [--filter PATTERN]\n"
         "       phosphor cloudwatch alarms | metrics [TEXT] | logs [TEXT]   [--profile P] [--region R]")
VIEWS = ("alarms", "metrics", "logs")
SEARCHES = ("metrics", "logs")      # the views that take a word to narrow them
STATES = {"ALARM": 0, "INSUFFICIENT_DATA": 1, "OK": 2}
HOURS = 3           # of a metric's history, one point every 5 minutes
TICKS = "▁▂▃▄▅▆▇█"
TROUBLE = "?ERROR ?WARN ?error ?Error"                # CloudWatch's filter: any of these words
MOST, BATCHES = 500, 10     # error lines read per group: a batch, and how many at most
FLAGS = ("--profile", "--region", "--since", "--filter")


def parse(a):
    """(group or None, {flag: value}), or None when it doesn't add up.
    `metrics TEXT` comes back as ("metrics", {"search": TEXT, ...}),
    `tail GROUP` as GROUP, `alerts` as "alarms"."""
    group, opts, a = None, {}, list(a)
    tail = a[:1] == ["tail"]
    if tail:
        a = a[1:]
    while a:
        x = a.pop(0)
        if x in FLAGS and a:
            opts[x] = a.pop(0)
        elif group in SEARCHES and not tail and "search" not in opts and not x.startswith("-"):
            opts["search"] = x
        elif x.startswith("-") or group:
            return None
        else:
            group = "alarms" if x == "alerts" and not tail else x
    if tail and not group:
        return None
    return group, opts


def aws_argv(aws, opts, *cmd, service="logs"):
    """An aws command, with the profile and region asked for."""
    argv = [aws, service] + list(cmd)
    for f in ("--profile", "--region"):
        if f in opts:
            argv += [f, opts[f]]
    return argv


def tail_argv(aws, group, opts):
    argv = aws_argv(aws, opts, "tail", group, "--follow", "--format", "short",
                    "--since", opts.get("--since", "10m"))
    if "--filter" in opts:
        argv.append("--filter-pattern=" + opts["--filter"])
    return argv


def login_hint(err, opts):
    """What to type when the failure is the login, else ""."""
    low = err.lower()
    if not any(w in low for w in ("expired", "sso", "credentials", "security token")):
        return ""
    p = (" --profile " + opts["--profile"]) if "--profile" in opts else ""
    return "log in again: aws sso login%s  (or aws configure%s)" % (p, p)


def groups(aws, opts):
    """(log group names, None), or (None, why not)."""
    r = proc.run(aws_argv(aws, opts, "describe-log-groups", "--query", "logGroups[].[logGroupName]",
                          "--output", "text"), timeout=60, start_new_session=True)
    if r.returncode != 0:
        return None, clean((r.stderr or "").strip()) or "aws exited %d" % r.returncode
    return [clean(l.strip()) for l in r.stdout.splitlines() if l.strip() and l.strip() != "None"], None


def ask_json(aws, opts, *cmd):
    """(an `aws cloudwatch` answer, None), or (None, why not in one line)."""
    r = proc.run(aws_argv(aws, opts, *cmd, "--output", "json", service="cloudwatch"), timeout=60, start_new_session=True)
    if r.returncode == 0:
        try:
            return clean_tree(json.loads(r.stdout or "{}")), None
        except ValueError:
            return None, "aws answered something that isn't JSON"
    why = clean((r.stderr or "").strip()) or "aws exited %d" % r.returncode
    return None, login_hint(why, opts) or why


def alarm_rows(answer):
    """Metric and composite alarms together, the firing ones first."""
    rows = (answer.get("MetricAlarms") or []) + (answer.get("CompositeAlarms") or [])
    return sorted(rows, key=lambda a: (STATES.get(a.get("StateValue"), 3), a.get("AlarmName", "")))


def alarm_detail(a):
    out = [a.get("AlarmName", ""), "", "state      %s since %s" % (a.get("StateValue"), a.get("StateUpdatedTimestamp", "?")[:19])]
    if a.get("MetricName"):
        out.append("metric     %s %s" % (a.get("Namespace", ""), a["MetricName"]))
        out += ["  %s = %s" % (d.get("Name"), d.get("Value")) for d in a.get("Dimensions") or []]
        out.append("fires when %s %s %s over %s x %ss" % (
            a.get("Statistic") or a.get("ExtendedStatistic", ""), a.get("ComparisonOperator", ""),
            a.get("Threshold", "(a band)"), a.get("EvaluationPeriods", "?"), a.get("Period", "?")))
    if a.get("AlarmRule"):
        out.append("rule       " + a["AlarmRule"])
    for label, key in (("why", "StateReason"), ("about", "AlarmDescription")):
        if a.get(key):
            out += ["", "%s: %s" % (label, a[key])]
    return "\n".join(out)


class Switches:
    """p, on a panel: pick another aws profile and start over on it."""

    def profiles(self):
        r = proc.run([self.aws, "configure", "list-profiles"], timeout=15)
        return [clean(l.strip()) for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else []

    def choose_profile(self):
        names = self.profiles()
        if not names:
            self.say("no profiles: aws configure list-profiles gave none")
            return
        now = self.opts.get("--profile") or os.environ.get("AWS_PROFILE") or "default"
        got = edit.pick("AWS profile", [(n, "in use" if n == now else "") for n in names])
        tui.on()
        if got and got[0] != now:
            self.use_profile(got[0])

    def use_profile(self, name):
        """Nothing of the other account stays on screen."""
        self.opts = dict(self.opts, **{"--profile": name})
        self.SUB = name
        self.restart()

    def restart(self):
        """Ask again from nothing: what's asked for changed."""
        self.job, self.again = None, False       # an answer under way is for what was
        self.rows, self.sel, self.msg, self.problem = [], 0, "", ""
        self.last = 0.0
        self.forget()

    def forget(self):
        pass

    def key(self, k):
        if k == "p":              # here and not in act(): it must work with a login that fails
            self.choose_profile()
            return True
        return super().key(k)


class Reads:
    """/ filters a panel by words, Esc shows everything again; z gives its
    pane the whole tab. `query` is the filter, matching() the panel's own."""
    query = ""

    def matches(self, text):
        """Every word of the filter is in it, in any order and case."""
        low = text.lower()
        return all(word in low for word in self.query.lower().split())

    def filter_by(self, text):
        self.query, self.sel = text.strip(), 0
        self.filtered()

    def filtered(self):
        pass

    def expand(self):
        zoom.toggle()

    def key(self, k):
        if k == "/":
            text = self.line("filter:", self.query)
            if text is not None:
                self.filter_by(text)
            return True
        if k == "z":
            self.expand()
            return True
        if k == "\x1b" and self.query:
            self.filter_by("")
            return True
        return super().key(k)


class Alarms(Reads, Switches, tui.ListPanel):
    TITLE, SUB, INTERVAL = "ALARMS", "CloudWatch", 60
    BACKGROUND, WAITING = True, "asking AWS for the alarms…"
    FETCHED = ("all",)
    KEYS = [("enter", "why"), ("/", "filter"), ("z", "expand"), ("p", "profile"), ("r", "refresh"), ("q", "quit")]
    all = ()

    def __init__(self, aws, opts):
        super().__init__()
        self.aws, self.opts = aws, opts
        if "--profile" in opts:
            self.SUB = opts["--profile"]

    def fetch(self):
        got, why = ask_json(self.aws, self.opts, "describe-alarms")
        if why:
            self.problem = why
            return []
        self.all = alarm_rows(got)
        if not self.all:
            self.problem = "no alarms in this account and region (try --profile or --region)"
        return self.shown()

    def shown(self):
        return [a for a in self.all if self.matches("%s %s" % (a.get("StateValue"), a.get("AlarmName")))]

    def filtered(self):
        self.rows = self.shown()
        self.say("filter: %s  (Esc: all)" % self.query if self.query else "", DIM)

    def forget(self):
        self.all = ()

    def lines(self, w, sel):
        out = []
        for i, a in enumerate(self.rows):
            state = a.get("StateValue", "?")
            col = RED if state == "ALARM" else PH if state == "OK" else AMB
            text = " %-8s %s" % (state.replace("INSUFFICIENT_DATA", "NO DATA"), a.get("AlarmName", ""))
            out.append((tui.INV if i == sel else col) + text[:w - 1] + tui.RST)
        return out

    def row_name(self, row):
        return row.get("AlarmName", "")

    def act(self, k, row):
        if k == "enter":
            self.page(alarm_detail(row))
        else:
            self.refresh()


def metric_label(m):
    dims = " ".join(d.get("Value", "") for d in m.get("Dimensions") or [])
    return "%s  %s  %s" % (m.get("Namespace", ""), m.get("MetricName", ""), dims)


def spark(values):
    lo, hi = min(values), max(values)
    return "".join(TICKS[int((v - lo) / (hi - lo) * 7) if hi > lo else 0] for v in values)


def metric_report(metric, data):
    """The page for one metric: a line of bars and its numbers per statistic."""
    out = [metric.get("MetricName", ""), metric.get("Namespace", "")]
    out += ["  %s = %s" % (d.get("Name"), d.get("Value")) for d in metric.get("Dimensions") or []]
    if not data:
        return "\n".join(out + ["", "no data in the last %d hours" % HOURS])
    data = sorted(data, key=lambda p: p.get("Timestamp", ""))
    out += ["", "last %d hours, one bar every 5 minutes with data" % HOURS]
    for stat in ("Average", "Maximum", "Sum"):
        v = [p[stat] for p in data if stat in p]
        if v:
            out += ["", "%-8s %s" % (stat, spark(v)),
                    "         last %.6g   min %.6g   max %.6g" % (v[-1], min(v), max(v))]
    return "\n".join(out)


class Metrics(tui.ListPanel):
    TITLE, SUB, INTERVAL = "METRICS", "CloudWatch", 3600
    BACKGROUND, FETCHED, WAITING = True, ("all",), "asking AWS for the metrics…"
    KEYS = [("enter", "last 3h"), ("/", "search"), ("q", "quit")]

    def __init__(self, aws, opts):
        super().__init__()
        self.aws, self.opts, self.all = aws, opts, None
        self.search = opts.get("search", "")

    def fetch(self):
        if self.all is None or not self.search:
            got, why = ask_json(self.aws, self.opts, "list-metrics")
            if why:
                self.problem = why
                return []
            self.all = sorted(got.get("Metrics") or [], key=metric_label)
        return self.matching()

    def matching(self):
        rows = [m for m in self.all or [] if self.search.lower() in metric_label(m).lower()]
        if not rows:
            self.problem = ("no metric matches %r (q, then try again)" % self.search if self.search
                            else "no metrics in this account and region (try --profile or --region)")
        return rows

    def lines(self, w, sel):
        return [(tui.INV if i == sel else "") + (" " + metric_label(m))[:w - 1] + tui.RST
                for i, m in enumerate(self.rows)]

    def act(self, k, row):
        if k == "enter":
            self.page(metric_history(self.aws, self.opts, row))
        elif k == "/":
            text = self.line("search:", self.search)
            if text is not None:
                found = [m for m in self.all if text.lower() in metric_label(m).lower()]
                if found:
                    self.search, self.rows, self.sel = text, found, 0
                else:
                    self.say("no metric matches %r" % text)


def view(which, aws, opts):
    """One view alone; off a terminal, its rows once."""
    import cwdash
    live = terminal()
    if which == "alarms":
        panel = Alarms(aws, opts)
    elif which == "logs":
        panel = cwdash.LogsBoard(aws, opts)
    else:                             # off a terminal: every metric's name, to grep
        panel = (cwdash.MetricsBoard if live else Metrics)(aws, opts)
    if live:
        return panel.run()
    rows = panel.fetch()
    if panel.problem:
        print(panel.problem)
        return 0 if panel.problem.startswith("no ") else 1
    for r in rows:
        if which == "logs":
            print(r["text"])
        else:
            print("%s  %s" % (r.get("StateValue"), r.get("AlarmName")) if which == "alarms" else metric_label(r))
    return 0


def log_line(message):
    """One log message in a line: a JSON one as level, msg and err; one
    from the systemd journal as who said it and what."""
    try:
        d = json.loads(message)
        if d.get("MESSAGE"):
            who = d.get("SYSLOG_IDENTIFIER") or d.get("_SYSTEMD_UNIT")
            return clean(("%s: " % who if who else "") + str(d["MESSAGE"]))
        got = " ".join(str(d[k]) for k in ("level", "msg", "message", "route", "status", "err", "error") if d.get(k))
    except (ValueError, TypeError, AttributeError):
        got = ""
    return clean(got or message.strip())


def troubles(aws, opts, group, now=None):
    """(the error and warning events since --since ago (3h), oldest first,
    None) or (None, why)."""
    back = seconds(opts["--since"]) if "--since" in opts else HOURS * 3600
    return events_since(aws, opts, group, int(((now or time.time()) - back) * 1000), TROUBLE)


def events_since(aws, opts, group, start, pattern=None):
    """(a group's events from `start` (ms) on, oldest first, None) or (None,
    why). AWS hands them oldest first, so a full batch means there are newer
    ones: ask again from its last one, up to BATCHES times."""
    found = {}
    narrow = ["--filter-pattern=" + pattern] if pattern else []
    for _ in range(BATCHES):
        r = proc.run(aws_argv(aws, opts, "filter-log-events", "--log-group-name", group,
                              "--start-time", str(start), *narrow,
                              "--max-items", str(MOST), "--output", "json"), timeout=60, start_new_session=True)
        if r.returncode != 0:
            return None, clean((r.stderr or "").strip()) or "aws exited %d" % r.returncode
        try:
            events = json.loads(r.stdout or "{}").get("events") or []
        except ValueError:
            return None, "aws answered something that isn't JSON"
        found.update((e.get("eventId") or (e.get("timestamp"), e.get("message")), e) for e in events)
        if len(events) < MOST or events[-1].get("timestamp", 0) <= start:
            break
        start = events[-1]["timestamp"]
    return sorted(found.values(), key=lambda e: e.get("timestamp", 0)), None


def log_text(message):
    """A message as it reads: a JSON one in a line, any other with all its
    lines (a stack trace)."""
    if message.lstrip().startswith("{"):
        return log_line(message)
    return clean(message.rstrip().replace("\r\n", "\n").replace("\t", "    "), lines=True)


def seconds(span):
    """"90s", "10m", "3h", "2d" in seconds; 10 minutes when it's none of those."""
    unit = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}.get(span[-1:])
    return int(span[:-1]) * unit if unit and span[:-1].isdigit() else 600


def when(event):
    return time.strftime("%m-%d %H:%M:%S", time.localtime(event.get("timestamp", 0) / 1000))


def points(aws, opts, m, now=None):
    """(a metric's datapoints of the last hours, oldest first, None) or (None, why)."""
    now = now or time.time()
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    got, why = ask_json(aws, opts, "get-metric-statistics",
                        "--namespace=" + m.get("Namespace", ""), "--metric-name=" + m.get("MetricName", ""),
                        "--dimensions", json.dumps(m.get("Dimensions") or []),
                        "--start-time", iso(now - HOURS * 3600), "--end-time", iso(now),
                        "--period", "300", "--statistics", "Average", "Maximum", "Sum")
    if why:
        return None, why
    return sorted(got.get("Datapoints") or [], key=lambda p: p.get("Timestamp", "")), None


def metric_history(aws, opts, m, now=None):
    got, why = points(aws, opts, m, now)
    return why or metric_report(m, got)


def terminal():
    return sys.stdin.isatty() and sys.stdout.isatty()


def main():
    a = sys.argv[1:]
    if a[:1] in (["-h"], ["--help"]):
        print(USAGE); return 0
    parsed = parse(a)
    if not parsed:
        print(USAGE); return 1
    group, opts = parsed
    aws = deckconf.exe("aws")
    if not aws:
        print(BAD + " the aws CLI isn't installed (it's what holds your login)" + RST)
        return 1
    if group in VIEWS and a[:1] != ["tail"]:
        return view(group, aws, opts)
    if terminal():
        import cwdash
        return (cwdash.TailBoard(aws, opts, group) if group else cwdash.Dashboard(aws, opts)).run()
    if not group:
        names, why = groups(aws, opts)
        if names is None:
            print(BAD + " couldn't list log groups: " + why + RST)
            hint = login_hint(why, opts)
            if hint:
                print(" " + hint)
            return 1
        if not names:
            print("no log groups in this account and region (try --profile or --region)")
            return 0
        print("\n".join(names))
        return 0
    print(DIM + "-- %s: new lines every 5s; Ctrl-C to stop --" % clean(group) + RST, flush=True)
    # The aws CLI is Python: without this, a quiet group's lines sit in its pipe.
    os.environ["PYTHONUNBUFFERED"] = "1"
    argv = [sys.executable, SANITIZE, "--"] + tail_argv(aws, group, opts)
    name = ("CW-" + group.rstrip("/").rsplit("/", 1)[-1]).upper()[:24]
    os.execv(sys.executable, [sys.executable, PHOSPHOR, "run", "--name", name, "--"] + argv)


if __name__ == "__main__":
    sys.exit(main() or 0)
