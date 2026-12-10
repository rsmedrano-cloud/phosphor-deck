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

calls = []
real_execv, real_exe, saved = cw.os.execv, cw.deckconf.exe, sys.argv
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

if fails:
    print("cloudwatch-check FAILED:\n  " + "\n  ".join(fails)); sys.exit(1)
print("cloudwatch-check ok")
