#!/usr/bin/env python3
"""phosphor cloudwatch: follows a log group by polling, never by anything
AWS bills per minute or per GB scanned.

    python3 tests/cloudwatch-check.py
"""
import os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import cloudwatch as cw

fails = []
def check(what, ok):
    if not ok:
        fails.append(what)

check("group and flags, in any order",
      cw.parse(["--profile", "work", "/ecs/api", "--since", "1h"])
      == ("/ecs/api", {"--profile": "work", "--since": "1h"}))
check("an unknown flag is refused", cw.parse(["--nope"]) is None)
check("a flag with no value is refused", cw.parse(["--profile"]) is None)
check("two groups are refused", cw.parse(["a", "b"]) is None)

check("follows with logs tail, 10 minutes back",
      cw.tail_argv("aws", "/ecs/api", {})
      == ["aws", "logs", "tail", "/ecs/api", "--follow", "--format", "short", "--since", "10m"])
full = cw.tail_argv("aws", "g", {"--profile": "work", "--region": "eu-south-2", "--filter": "-DEBUG"})
check("profile and region reach aws", full[full.index("--profile") + 1] == "work"
      and full[full.index("--region") + 1] == "eu-south-2")
check("a filter starting with a dash stays one argument", "--filter-pattern=-DEBUG" in full)

src = open(os.path.join(ROOT, "lib/cloudwatch.py")).read()
for billed in ('"start-live-tail"', '"start-query"', '"get-metric-data"'):
    check("never calls %s" % billed, billed not in src)

check("an expired login says what to type",
      "aws sso login --profile work" in cw.login_hint("Token has expired", {"--profile": "work"}))
check("another failure gets no login hint", cw.login_hint("Could not connect to the endpoint", {}) == "")

real_run = cw.proc.run
cw.proc.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, "/ecs/api\n/a\x1b]52;c;eA==\x07b\n", "")
check("group names lose their escapes", cw.groups("aws", {}) == (["/ecs/api", "/ab"], None))
cw.proc.run = lambda *a, **k: subprocess.CompletedProcess(a, 255, "", "Token has expired")
check("a failed listing says why", cw.groups("aws", {}) == (None, "Token has expired"))
cw.proc.run = real_run

check("metrics takes a search word", cw.parse(["metrics", "lambda"]) == ("metrics", {"search": "lambda"}))
check("alarms takes none", cw.parse(["alarms", "x"]) is None)

ALARMS = {"MetricAlarms": [{"AlarmName": "b-ok", "StateValue": "OK"},
                           {"AlarmName": "z-fire", "StateValue": "ALARM", "StateReason": "over the line",
                            "MetricName": "Errors", "Namespace": "AWS/Lambda", "Threshold": 1.0}],
          "CompositeAlarms": [{"AlarmName": "a-quiet", "StateValue": "INSUFFICIENT_DATA"}]}
rows = cw.alarm_rows(ALARMS)
check("firing alarms first, then no data, then ok",
      [r["AlarmName"] for r in rows] == ["z-fire", "a-quiet", "b-ok"])
check("an alarm's page says why", "over the line" in cw.alarm_detail(rows[0]))

M = {"Namespace": "AWS/Lambda", "MetricName": "Errors", "Dimensions": [{"Name": "FunctionName", "Value": "mail"}]}
page = cw.metric_report(M, [{"Timestamp": "2026-01-01T00:05", "Average": 8}, {"Timestamp": "2026-01-01T00:00", "Average": 1}])
check("points drawn in time order", "▁█" in page and "last 8" in page)
check("no points says so", "no data" in cw.metric_report(M, []))

check("a JSON log line reads as level, msg and err",
      cw.log_line('{"level":"ERROR","msg":"boot failed","err":"timeout"}') == "ERROR boot failed timeout")
check("a journal one reads as who and what",
      cw.log_line('{"_UID":"0","SYSLOG_IDENTIFIER":"sshd","MESSAGE":"session opened"}') == "sshd: session opened")
check("a plain one stays, without escapes", cw.log_line("ERROR \x1b[2Jbad") == "ERROR bad")
import cwdash

def m(ns, name, **dims):
    return {"Namespace": ns, "MetricName": name, "Dimensions": [{"Name": k, "Value": v} for k, v in dims.items()]}
LISTED = [m("AWS/EC2", "CPUUtilization", InstanceId="i-1"), m("AWS/EC2", "NetworkIn", InstanceId="i-1"),
          m("AWS/EC2", "MetadataNoToken", InstanceId="i-1"), m("AWS/RDS", "CPUUtilization", DBInstanceIdentifier="main"),
          m("AWS/Usage", "CallCount", Service="x"), m("Shop/Host", "MemoryUsedPercent", Host="web")]
res = cwdash.resources(LISTED)
check("a box per resource, yours first, AWS's bookkeeping left out",
      [(k, n) for k, n, _ in res] == [("Shop/Host", "web"), ("EC2", "i-1"), ("RDS", "main")])
check("only the headline metrics of an AWS resource",
      [x["MetricName"] for x in res[1][2]] == ["CPUUtilization", "NetworkIn"])
check("bytes and percents read as such",
      cwdash.human("NetworkIn", 2048) == "2K" and cwdash.human("CPUUtilization", 8.58) == "8.6%")
check("alarm names lose their shared prefix",
      cwdash.short_names(["shop-dev-cpu", "shop-dev-disk"]) == {"shop-dev-cpu": "cpu", "shop-dev-disk": "disk"})

def fake(argv, **k):
    out = {"describe-alarms": cw.json.dumps(ALARMS), "describe-log-groups": "/ecs/api\n",
           "list-metrics": cw.json.dumps({"Metrics": LISTED}), "describe-instances": "i-1\tweb-1\n",
           "get-metric-statistics": '{"Datapoints": [{"Timestamp": "a", "Average": 3, "Sum": 3}]}',
           "filter-log-events": '{"events": [{"timestamp": 1000, "message": "ERROR boom"}]}'}[argv[2]]
    return subprocess.CompletedProcess(argv, 0, out, "")
cw.proc.run = fake
d = cwdash.Dashboard("aws", {})
d.rows = d.fetch()
for cols, rows in ((200, 50), (120, 30), (60, 40)):
    d.sel = 0
    screen = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in d.frame(cols, rows)]
    size = "%dx%d" % (cols, rows)
    check(size + ": fits the pane", len(screen) <= rows and all(len(l) <= cols for l in screen))
    text = "\n".join(screen)
    check(size + ": alarms, resources and logs", all(t in text for t in ("ALARMS", "web-1", "LOGS", "ERROR boom")))
d.frame(200, 50)
first = [l for l in d.frame(200, 50) if "ALARMS" in l and "Shop/Host" in l]
check("wide: alarms and resources side by side", bool(first))
d.sel = 0
d.key("\t")
check("tab goes to the next box", d.sel == d.starts[1])
d.key("1")
check("a digit picks its box", d.sel == 0)
x0, x1, row, want = next(h for h in d.hits if h[3] == d.starts[2])
d.key(("MOUSE", 0, x0 + 2, row, True))
check("a tap picks what's under it", d.starts[2] <= d.sel < d.starts[3])
cw.proc.run = real_run

# a refresh runs behind the screen: keys keep working while AWS takes its time
import threading
gate = threading.Event()
def slow(argv, **k):
    gate.wait(10)
    return fake(argv, **k)
cw.proc.run = slow
d = cwdash.Dashboard("aws", {})
d.update()
check("the first fetch doesn't block, and says it's asking", d.job and "asking AWS" in d.problem)
check("q quits while it asks", d.key("q") is False)
gate.set(); d.job[0].join(10); d.update()
check("then the data is on screen", not d.job and not d.problem and d.alarms and d.rows)
gate.clear(); d.refresh(); d.update()
shown = d.rows
d.key("\t")
check("during a refresh the old data stays and keys work", d.job and d.rows == shown and d.sel == d.starts[1])
d.refresh()
gate.set(); d.job[0].join(10); d.update()
check("r during a refresh asks once more after it", not d.job and d.last == 0 and d.metrics_at == 0)

# p picks another aws profile, even when this one's login fails
cw.proc.run = lambda argv, **k: subprocess.CompletedProcess(argv, 0, "default\nwork\n", "")
real_pick, real_on = cw.edit.pick, cwdash.tui.on
cw.edit.pick = lambda title, items: next(i for i in items if i[0] == "work")
cwdash.tui.on = lambda: None
d.problem, d.rows = "log in again", []
d.key("p")
check("p switches profile and drops the other account's data",
      d.opts["--profile"] == "work" and d.SUB == "work" and not d.alarms and not d.logs and d.last == 0)
cw.proc.run = slow
gate.clear(); d.update()
old = d.job
d.use_profile("default")
gate.set(); old[0].join(10)
check("an answer still on its way from the old profile is dropped", d.job is None and not d.alarms)
cw.edit.pick, cwdash.tui.on = real_pick, real_on

# each view alone, for a pane of its own
check("logs takes a search word", cw.parse(["logs", "api"]) == ("logs", {"search": "api"}))
check("alerts is alarms", cw.parse(["alerts"]) == ("alarms", {}))
check("tail GROUP is GROUP", cw.parse(["tail", "/ecs/api"]) == ("/ecs/api", {}))
check("tail follows a group even if it's called like a view", cw.parse(["tail", "logs"]) == ("logs", {}))
check("tail with no group is refused", cw.parse(["tail"]) is None)
asked = []
cw.proc.run = lambda argv, **k: asked.append(argv[2]) or fake(argv, **k)
def drawn(panel, cols, rows):
    panel.rows = panel.fetch()
    screen = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in panel.frame(cols, rows)]
    check("%s %dx%d fits the pane" % (panel.TITLE, cols, rows),
          len(screen) <= rows and all(len(l) <= cols for l in screen))
    return "\n".join(screen)
for cols, rows in ((120, 20), (60, 18)):
    asked.clear()
    text = drawn(cwdash.MetricsBoard("aws", {}), cols, rows)
    check("metrics: only the resource boxes", "web-1" in text and "ALARMS" not in text and "ERROR boom" not in text)
    check("metrics: reads no logs", "filter-log-events" not in asked)
    asked.clear()
    text = drawn(cwdash.LogsBoard("aws", {}), cols, rows)
    check("logs: only the logs", "ERROR boom" in text and "web-1" not in text and "ALARMS" not in text)
    check("logs: reads no metrics or alarms", not {"list-metrics", "describe-alarms"} & set(asked))
text = drawn(cwdash.MetricsBoard("aws", {"search": "rds"}), 120, 20)
check("metrics TEXT keeps the resources that match", "main" in text and "web-1" not in text)
text = drawn(cwdash.MetricsBoard("aws", {"search": "web-1"}), 120, 20)
check("an instance is found by its name", "web-1" in text and "RDS" not in text)
none = cwdash.MetricsBoard("aws", {"search": "zzz"})
check("nothing matching says so", none.fetch() == [] and "zzz" in none.problem)
none = cwdash.LogsBoard("aws", {"search": "zzz"})
cw.proc.run = lambda argv, **k: subprocess.CompletedProcess(argv, 0, '{"events": []}', "") if argv[2] == "filter-log-events" else fake(argv, **k)
calm = cwdash.LogsBoard("aws", {})
calm.take(calm.fetch())
check("a group without errors doesn't read as without activity",
      "no errors or warnings" in calm.rows[0]["text"] and calm.state().startswith("no errors or warnings"))
cw.proc.run = lambda argv, **k: asked.append(argv[2]) or fake(argv, **k)
check("logs TEXT keeps the groups that match", [r["kind"] for r in none.fetch()] == ["none"])
cw.proc.run = real_run

import gen
check("side by side, each pane is titled after its view",
      [gen.pane_title(c.split()) for c in ("cloudwatch alerts", "cw metrics rds", "cw logs --profile work",
                                           "cw tail /ecs/api", "cloudwatch", "fleet")]
      == ["ALARMS", "METRICS", "LOGS", "CW-API", "CLOUDWATCH", "FLEET"])

many = [m("AWS/RDS", "CPUUtilization", DBInstanceIdentifier="db%02d" % i) for i in range(40)]
points = []
def big(argv, **k):
    if argv[2] == "list-metrics":
        return subprocess.CompletedProcess(argv, 0, cw.json.dumps({"Metrics": many}), "")
    if argv[2] == "get-metric-statistics":
        points.append(argv)
    return fake(argv, **k)
cw.proc.run = big
cwdash.Dashboard("aws", {}).fetch()
check("points are asked only for the boxes there's room for", len(points) == cwdash.RESOURCES)
cw.proc.run = real_run

def crowded(argv, **k):
    start = int(argv[argv.index("--start-time") + 1])
    first = (10 ** 6 - cw.HOURS * 3600) * 1000
    old = [{"eventId": str(i), "timestamp": first + i, "message": "old"} for i in range(cw.MOST)]
    new = [{"eventId": "n", "timestamp": first + 10 ** 6, "message": "newest"}]
    return subprocess.CompletedProcess(argv, 0, cw.json.dumps({"events": old if start == first else new}), "")
cw.proc.run = crowded
got, _ = cw.troubles("aws", {}, "g", now=10 ** 6)
check("more errors than a batch: the newest still comes last", got[-1]["message"] == "newest" and len(got) == cw.MOST + 1)
cw.proc.run = real_run

asked = []
cw.proc.run = lambda argv, **k: asked.append(argv) or subprocess.CompletedProcess(argv, 0, '{"Datapoints": []}', "")
cw.metric_history("aws", {"--profile": "work"}, M, now=100000)
check("history asks get-metric-statistics, on the profile",
      asked[0][1:3] == ["cloudwatch", "get-metric-statistics"] and "work" in asked[0])
cw.proc.run = real_run

# reading: long lines wrap, a stack trace keeps its lines
long = "ERROR " + "word " * 40 + "theend"
check("a long line wraps whole", "theend" in cwdash.folded(long, 40, True)[-1]
      and all(len(l) <= 40 for l in cwdash.folded(long, 40, True)))
check("not wrapped: one line, cut", len(cwdash.folded(long, 40, False)) == 1)
trace = cw.log_text("Boom\n\tat a.js:1\n\tat b.js:2\x1b[2J\n")
check("a message of several lines keeps them, without escapes", trace.split("\n") == ["Boom", "    at a.js:1", "    at b.js:2"])
check("what continues is indented", cwdash.folded(trace, 40, True)[1].startswith("  "))
check("spans read as seconds", [cw.seconds(s) for s in ("90s", "10m", "3h", "2d", "soon")] == [90, 600, 10800, 172800, 600])

# a followed log: new lines add up, scroll, filter
batches = [[{"eventId": "1", "timestamp": 1000, "message": "GET /health 200"},
            {"eventId": "2", "timestamp": 2000, "message": "ERROR db timeout\n\tat pool.js:9"}],
           [{"eventId": "2", "timestamp": 2000, "message": "ERROR db timeout\n\tat pool.js:9"},
            {"eventId": "3", "timestamp": 3000, "message": long}]]
asked = []
def logs(argv, **k):
    asked.append(argv)
    return subprocess.CompletedProcess(argv, 0, cw.json.dumps({"events": batches[min(len(asked), 2) - 1]}), "")
cw.proc.run = logs
t = cwdash.TailBoard("aws", {}, "/ecs/api")
t.take(t.fetch())
t.take(t.fetch())
check("following adds the new lines once each", [r["event"]["eventId"] for r in t.rows] == ["1", "2", "3"])
check("without a filter pattern, every line", not any(a.startswith("--filter-pattern") for a in asked[0]))
check("it stays on the newest", t.sel == 2 and t.state().startswith("following"))
check("and says when it last asked", re.search(r"\d\d:\d\d:\d\d$", t.state()))
def text(panel, cols=60, rows=20):
    screen = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in panel.frame(cols, rows)]
    check("tail %dx%d fits the pane" % (cols, rows), len(screen) <= rows and all(len(l) <= cols for l in screen))
    return "\n".join(screen)
seen = text(t)
check("the long line shows whole, the trace too", "theend" in seen and "at pool.js:9" in seen)
t.key("w")
check("w stops wrapping", "theend" not in text(t))
t.key("w")
t.key("k")
check("scrolling up pauses", not t.stick and "paused" in t.state())
t.key("G")
check("G follows again", t.stick)
t.filter_by("TIMEOUT db")
check("the filter takes every word, any order and case", [r["event"]["eventId"] for r in t.rows] == ["2"])
check("and says so on screen", "filter: TIMEOUT db" in text(t, 100))
t.key("\x1b")
check("Esc shows everything again", len(t.rows) == 3 and not t.query)
t.filter_by("nothing-like-this")
check("nothing matching says so", "nothing matches" in text(t))
cw.proc.run = real_run

# t picks how far back, l which group
real_pick, real_on = cw.edit.pick, cwdash.tui.on
cwdash.tui.on = lambda: None
asked = []
cw.proc.run = lambda argv, **k: asked.append(argv) or subprocess.CompletedProcess(argv, 0, '{"events": []}', "")
def ago():
    start = int(asked[-1][asked[-1].index("--start-time") + 1]) / 1000
    return round((cwdash.time.time() - start) / 3600)
cw.troubles("aws", {}, "g")
check("the logs go 3 hours back unless told", ago() == 3)
cw.troubles("aws", {"--since": "24h"}, "g")
check("--since moves the logs' start", ago() == 24)
cw.edit.pick = lambda title, items: next(i for i in items if i[0] == "12h")
for panel in (cwdash.LogsBoard("aws", {}), cwdash.TailBoard("aws", {}, "/ecs/api")):
    panel.key("t")
    panel.fetch() if panel.SHOWS == ("tail",) else cw.troubles("aws", panel.opts, "g")
    check("t on %s asks that far back" % panel.TITLE, panel.since() == "12h" and ago() == 12 and panel.last == 0)
t = cwdash.TailBoard("aws", {}, "/ecs/api")
t.events, t.newest, t.problem = [{"eventId": "1", "timestamp": 1, "message": "x"}], 1, "can't read it"
cw.proc.run = lambda argv, **k: subprocess.CompletedProcess(argv, 0, "/ecs/api\n/aws/lambda/a-rather-long-name\n", "")
cw.edit.pick = lambda title, items: items[1]
t.key("l")
check("l follows another group, dropping the old lines",
      t.group == "/aws/lambda/a-rather-long-name" and not t.events and t.newest is None and not t.problem)
cw.edit.pick, cwdash.tui.on = real_pick, real_on

# opening a line of the logs: its group, as far back as the logs go, on that line
opened = []
logs_panel = cwdash.LogsBoard("aws", {})
logs_panel.into = opened.append
picked = {"eventId": "2", "timestamp": 2000, "message": "ERROR here"}
logs_panel.act("enter", {"kind": "log", "group": "/ecs/api", "events": [picked], "event": picked})
t = opened[0]
check("a followed group opens as far back as the logs it came from", t.since() == "3h")
t.events = [{"eventId": str(i), "timestamp": i * 1000, "message": "m%d" % i} for i in (1, 2, 3)]
t.take(t.build(80))
check("and on the line picked, not the newest", t.sel == 1 and not t.stick)
t.key("G")
t.take(t.build(80))
check("G goes to the newest and stays", t.sel == 2 and t.stick)

cw.proc.run = fake
d = cwdash.Dashboard("aws", {})
d.rows = d.fetch()
d.sel = d.starts[2]
d.key("z")
seen = text(d, 120, 30)
check("z on the dashboard: only the picked box", "ALARMS  " not in seen and "LOGS  errors" not in seen)
d.key("z")
check("z again: all of them", "ALARMS  " in text(d, 120, 30))
d.filter_by("boom")
check("the dashboard filters its boxes", "ERROR boom" in text(d, 120, 30) and "z-fire" not in text(d, 120, 30))
a = cw.Alarms("aws", {})
a.rows = a.fetch()
a.filter_by("fire")
check("the alarms filter", [r["AlarmName"] for r in a.rows] == ["z-fire"])
a.filter_by("")
check("and come back", len(a.rows) == 3)
cw.proc.run = real_run

calls = []
real_execv, real_exe, saved = cw.os.execv, cw.deckconf.exe, sys.argv
real_terminal, cw.terminal = cw.terminal, lambda: False     # piped: aws logs tail itself
cw.os.execv = lambda path, argv: calls.append(argv)
cw.deckconf.exe = lambda name: "/usr/bin/" + name
try:
    sys.argv = ["phosphor-cloudwatch", "/aws/lambda/checkout"]
    cw.main()
    got = calls[0] if calls else []
    check("runs in a phosphor run pane named after the group", "run" in got and "CW-CHECKOUT" in got)
    check("through sanitize.py", cw.SANITIZE in got and got.index(cw.SANITIZE) < got.index("/usr/bin/aws"))
    calls.clear()
    cw.deckconf.exe = lambda name: None
    check("no aws CLI: exits 1, runs nothing", cw.main() == 1 and calls == [])
finally:
    cw.os.execv, cw.deckconf.exe, sys.argv = real_execv, real_exe, saved
    cw.terminal = real_terminal

if fails:
    print("cloudwatch-check FAILED:\n  " + "\n  ".join(fails)); sys.exit(1)
print("cloudwatch-check ok")
