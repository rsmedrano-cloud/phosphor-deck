#!/usr/bin/env python3
"""phosphor mcp: a read-only MCP server that speaks clean JSON-RPC on stdio.

    python3 tests/mcp-check.py

Drives `phosphor mcp` over a pipe in a throwaway HOME (demo profile, a fleet
cache, a notebook, a deck.log): the handshake, every tool's answer, errors
as results, and stdout carrying nothing but protocol lines. Also checks that
no tool's files change, and that every tool but propose_tab says it's
read-only; propose_tab writes only its proposal (#131).
"""
import hashlib, io, json, os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []
def need(what, ok):
    if not ok: fails.append(what)

home = tempfile.mkdtemp()
for d in (".config/phosphor", ".cache/phosphor", ".local/share/phosphor"):
    os.makedirs(os.path.join(home, d))
prof = os.path.join(home, ".config/phosphor/deck.toml")
open(prof, "w").write('[deck]\nsession = "mcp-check-nosuch"\ndemo = true\n\n'
                      '[[hosts]]\nname = "nebula"\nssh = "nebula"\n\n'
                      '[[hosts]]\nname = "atlas"\nssh = "atlas"\n\n'
                      '[home]\nlayout = "fleet:4x2,nosuch,ci:9x9|term@CHAT"\n\n'
                      '[push]\ntopic = "deck-0123456789abcdef"\ntoken = "tk_SECRETSECRET"\n\n'
                      '[[tabs]]\nname = "SYS"\npanes = [ { dash = ["send", "receive"] }, '
                      '{ cmd = "curl", args = ["-H", "Authorization: Bearer s3cretBEARERvalue"] } ]\n')
json.dump({"t": time.time(), "hosts": {"nebula": {"ok": True, "CPU": 12, "MEMU": 100, "MEMT": 1000, "ms": 40}}},
          open(os.path.join(home, ".cache/phosphor/fleet.json"), "w"))
open(os.path.join(home, ".local/share/phosphor/notes.md"), "w").write(
    "# Phosphor notes\n\n"
    "## 2026-01-01 10:00 · decision · me · keep it read-only\nNo writes from an assistant.\n\n"
    "## 2026-01-02 11:00 · todo · claude @SYS · wire the gadget\n\n"
    "## 2026-01-03 12:00 · note · me · plain one\n")
open(os.path.join(home, ".cache/phosphor/deck.log"), "w").write(
    "2026-01-01 10:00:00  FLEET      start\n2026-01-01 10:00:01  PROM       exit 1\n")
env = dict(os.environ, HOME=home, PHOSPHOR_PROFILE=prof, NO_COLOR="1")
for k in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID", "PHOSPHOR_NOTES", "PHOSPHOR_CACHE"):
    env.pop(k, None)

def snapshot():
    out = {}
    for base, _, files in os.walk(home):
        for f in files:
            p = os.path.join(base, f)
            # stats.json is the dispatcher counting `phosphor mcp` itself
            # (phosphor stats), before the server starts: not a tool writing;
            # answer-*.json is a card's --json remembering its answer (home)
            if "__pycache__" not in p and not f.startswith(("stats.json", "answer-")):
                out[p] = hashlib.sha1(open(p, "rb").read()).hexdigest()
    return out

before = snapshot()
msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "check", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "glance", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "fleet", "arguments": {"host": "nebula"}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "fleet", "arguments": {"host": "nowhere"}}},
    {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "notes", "arguments": {"kind": "todo"}}},
    {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "notes", "arguments": {"query": "READ-ONLY", "limit": 1}}},
    {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "workspaces"}},
    {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "logs", "arguments": {"tool": "prom"}}},
    {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "restart"}},
    {"jsonrpc": "2.0", "id": 13, "method": "tools/call", "params": {"name": "home"}},
    {"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "manual", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "manual", "arguments": {"topic": "profile", "section": "[[tabs]]"}}},
    {"jsonrpc": "2.0", "id": 16, "method": "tools/call", "params": {"name": "manual", "arguments": {"query": "dash gallery"}}},
    {"jsonrpc": "2.0", "id": 17, "method": "tools/call", "params": {"name": "commands", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 18, "method": "tools/call", "params": {"name": "commands", "arguments": {"name": "send"}}},
    {"jsonrpc": "2.0", "id": 19, "method": "tools/call", "params": {"name": "profile", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 20, "method": "tools/call", "params": {"name": "profile", "arguments": {"tab": "SYS"}}},
    {"jsonrpc": "2.0", "id": 21, "method": "tools/call", "params": {"name": "manual", "arguments": {"topic": "nosuch"}}},
    {"jsonrpc": "2.0", "id": 22, "method": "tools/call", "params": {"name": "tab_map", "arguments": {"tab": "SYS"}}},
    {"jsonrpc": "2.0", "id": 23, "method": "tools/call", "params": {"name": "tab_map", "arguments": {"tab": "SYS",
        "ops": [{"op": "split", "pane": "2", "way": "cols", "spec": {"ssh": "nebula"}}, {"op": "close", "pane": "1"}]}}},
    {"jsonrpc": "2.0", "id": 24, "method": "tools/call", "params": {"name": "tab_map", "arguments": {"tab": "NOPE"}}},
    {"jsonrpc": "2.0", "id": 11, "method": "resources/list"},
    {"jsonrpc": "2.0", "id": 12, "method": "ping"},
]
stdin = "\n".join(json.dumps(m) for m in msgs) + "\nnot json\n"
r = subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "mcp"], input=stdin, env=env,
                   capture_output=True, text=True, timeout=60)
need("exits 0 when the pipe closes (rc %d: %s)" % (r.returncode, r.stderr[-300:]), r.returncode == 0)
lines = r.stdout.splitlines()
replies = {}
for l in lines:
    try:
        m = json.loads(l)
    except ValueError:
        fails.append("stdout carries a non-protocol line: %r" % l[:120]); continue
    replies[m.get("id")] = m
need("one reply per request, none for the notification (%d)" % len(lines), len(lines) == 25)
need("no escape codes", "\x1b" not in r.stdout)

def result(i):
    return (replies.get(i) or {}).get("result") or {}
def data(i):
    return result(i).get("structuredContent") or {}

init = result(1)
need("initialize: echoes a known protocol version", init.get("protocolVersion") == "2025-06-18")
need("initialize: tools capability and its name", "tools" in init.get("capabilities", {})
     and init.get("serverInfo", {}).get("name") == "phosphor")
tools = {t["name"]: t for t in result(2).get("tools", [])}
need("tools/list: the eleven tools (%s)" % sorted(tools), set(tools) == {"glance", "fleet", "notes", "workspaces", "logs", "home",
                                                                         "manual", "commands", "profile", "tab_map", "propose_tab"})
need("every tool but propose_tab says it's read-only", all(t.get("annotations", {}).get("readOnlyHint") is (n != "propose_tab")
                                                           and t.get("annotations", {}).get("destructiveHint") is False
                                                           for n, t in tools.items()))
need("every tool has an object input schema", all(t.get("inputSchema", {}).get("type") == "object" for t in tools.values()))
need("glance: a status light", data(3).get("status") in ("green", "amber", "red", "unknown"))
need("glance: text content is the same JSON", json.loads(result(3)["content"][0]["text"]) == data(3)
     if result(3).get("content") else False)
need("fleet: one host, named and typed", list(data(4).get("hosts", {})) == ["nebula"]
     and data(4)["hosts"]["nebula"].get("cpu") == 12)
need("fleet: an unknown host is an error result, not a crash", result(5).get("isError") is True
     and "nowhere" in result(5)["content"][0]["text"])
n = data(6).get("notes") or [{}]
need("notes: kind filter, tab and by read", data(6).get("total") == 1 and n[0].get("by") == "claude"
     and n[0].get("tab") == "SYS" and n[0].get("title") == "wire the gadget")
n = data(7).get("notes") or [{}]
need("notes: query matches the body in any case", data(7).get("total") == 1 and n[0].get("kind") == "decision"
     and n[0].get("body") == "No writes from an assistant.")
need("workspaces: root and list", "root" in data(8) and data(8).get("workspaces") == [])
need("logs: only that tool's lines", data(9).get("lines") == ["2026-01-01 10:00:01  PROM       exit 1"])
h = data(13)
need("home: the layout line, unknown names skipped, a size it doesn't take is its first (%r)" % h.get("layout"),
     h.get("layout") == "fleet,ci|term@CHAT" and h.get("skipped") == ["nosuch"])
t = {x["name"]: x for x in h.get("tiles", [])}
need("home: each tile placed, fleet's value read (%r)" % t.get("fleet"),
     set(t) == {"fleet", "ci", "term@CHAT"} and t["fleet"]["x"] == 0 and t["fleet"]["y"] == 0
     and t["ci"]["y"] == 2 and t["term@CHAT"]["page"] == 1 and "value" in (t["fleet"]["shows"] or {}))
need("home: a tab with no deck running shows nothing", t.get("term@CHAT", {}).get("shows") is None)
pages = {p["topic"]: p for p in data(14).get("pages", [])}
need("manual: its pages and their sections", "profile" in pages and "[[tabs]]" in pages["profile"]["sections"])
need("manual: a section's text", data(15).get("text", "").startswith("## [[tabs]]") and "dash" in data(15)["text"])
need("manual: a query finds sections with every word (%r)" % data(16).get("matches", [])[:2],
     any(m["topic"] == "profile" and m["section"] == "[[tabs]]" for m in data(16).get("matches", [])))
need("manual: an unknown page is an error result", result(21).get("isError") is True)
cmds = {c["name"]: c for c in data(17).get("commands", [])}
need("commands: each with its card kind", cmds.get("send", {}).get("card") == "button" and "dash" in cmds)
need("commands: one command's whole entry", data(18).get("name") == "send" and "usage" in data(18) and "card" in data(18))
pr = data(19)
need("profile: tab names and sections' keys, no values (%r)" % pr,
     pr.get("tabs") == ["SYS"] and pr.get("sections", {}).get("push") == ["token", "topic"]
     and "tk_SECRET" not in json.dumps(pr) and "0123456789abcdef" not in json.dumps(pr))
tab = json.dumps(data(20))
need("profile: a tab's entry, a bearer token hidden (%s)" % tab[:200],
     '"send"' in tab and "curl" in tab and "s3cretBEARER" not in tab and "<hidden>" in tab)
need("an unknown tool is a protocol error", (replies.get(10) or {}).get("error", {}).get("code") == -32602)
need("an unknown method is -32601", (replies.get(11) or {}).get("error", {}).get("code") == -32601)
need("ping", result(12) == {} and "error" not in (replies.get(12) or {"error": 1}))
need("a broken line is a parse error", (replies.get(None) or {}).get("error", {}).get("code") == -32700)
m = data(22)
need("tab_map: the panes by number, what runs, the map as text (%r)" % m.get("panes"),
     [(p["pane"], p["label"]) for p in m.get("panes", [])] == [("1", "cards: send, receive"), ("2", "curl -H Authorization: Bearer <hidden>")]
     and any("1 cards: send" in l for l in m.get("map", [])) and "\x1b" not in json.dumps(m))
m = data(23)
need("tab_map with ops: a preview, what changes, nothing written (%r)" % m.get("changes"),
     [p["label"] for p in m.get("panes", [])][1:] == ["ssh nebula"] and "panes: 2 → 2" not in m.get("changes", [])
     and any("ssh nebula" in c for c in m.get("changes", [])) and "nothing was written" in m.get("note", ""))
need("tab_map: a tab that isn't there says which are", result(24).get("isError") is True
     and "SYS" in result(24)["content"][0]["text"])
need("nothing in HOME changed", snapshot() == before)

# propose_tab: only the proposal is written, with the real values (saving it
# must not write <hidden>), the client's name, and the profile entry it's from
os.makedirs(os.path.join(home, ".config/phosphor/tabs.d"))
open(os.path.join(home, ".config/phosphor/tabs.d/bubble.toml"), "w").write('[[tabs]]\nname = "BUBBLE"\npanes = [ { cmd = "" } ]\n')
before = snapshot()
call = lambda i, args: {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "propose_tab", "arguments": args}}
msgs = [msgs[0],
        call(2, {"tab": "SYS", "ops": [{"op": "resize", "pane": "1", "by": -1}, {"op": "split", "pane": "2", "way": "rows",
                                       "spec": {"cmd": "btop", "size": "30%"}}]}),
        call(3, {"tab": "SYS", "ops": [{"op": "put", "pane": "1", "spec": {"cmd": "sh", "env": {"X": "1"}}}]}),
        call(4, {"tab": "SYS", "ops": [{"op": "close", "pane": "7"}]}),
        call(5, {"tab": "BUBBLE", "ops": [{"op": "split", "pane": "1"}]}),
        call(6, {"tab": "SYS", "ops": []})]
r = subprocess.run([sys.executable, os.path.join(ROOT, "phosphor"), "mcp"], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                   env=env, capture_output=True, text=True, timeout=60)
replies = {m.get("id"): m for m in map(json.loads, r.stdout.splitlines())}
pfile = os.path.join(home, ".cache/phosphor/proposals/SYS.json")
prop = json.load(open(pfile)) if os.path.exists(pfile) else {}
need("propose_tab: says what changes and how the user sees it (%r)" % data(2).get("changes"),
     "Alt-r" in data(2).get("proposed", "") and data(2).get("changes") and "<hidden>" in json.dumps(data(2)))
need("propose_tab: the proposal keeps the real values, says who and what it was made from",
     prop.get("by") == "check" and "s3cretBEARERvalue" in json.dumps(prop["panes"]) and len(prop["panes"]) == 3
     and prop.get("base") == [[{"dash": ["send", "receive"]}, {"cmd": "curl", "args": ["-H", "Authorization: Bearer s3cretBEARERvalue"]}], None]
     if prop else False)
need("propose_tab: a pane key the map can't show is refused", result(3).get("isError") is True and "env" in result(3)["content"][0]["text"])
need("propose_tab: a pane that isn't there names the change", result(4).get("isError") is True and "change 1" in result(4)["content"][0]["text"])
need("propose_tab: a tabs.d tab is refused, its file named", result(5).get("isError") is True and "bubble.toml" in result(5)["content"][0]["text"])
need("propose_tab: no ops, no proposal", result(6).get("isError") is True)
after = snapshot()
need("propose_tab wrote nothing but its proposal (%r)" % sorted(set(after) ^ set(before)),
     {p for p in set(after) | set(before) if after.get(p) != before.get(p)} == {pfile})

# on a terminal it says what it is instead of waiting on a pipe nobody fills
sys.path.insert(0, os.path.join(ROOT, "lib"))
import mcp
need("an old client gets its own version", mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05"}})["result"]["protocolVersion"] == "2024-11-05")
need("an unknown version gets ours", mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "1999-01-01"}})["result"]["protocolVersion"] == mcp.PROTOCOLS[0])
need("not JSON-RPC 2.0 is an invalid request", mcp.handle({"id": 1, "method": "ping"})["error"]["code"] == -32600)

# a malformed message is an error reply, never the end of the server
out = io.StringIO()
mcp.serve(io.StringIO("\n".join([
    '{"jsonrpc":"2.0","id":1,"method":"initialize","params":[1]}',
    '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":["x"]}}',
    '[]',
    '{"jsonrpc":"2.0","id":3,"method":"ping"}']) + "\n"), out)
got = [json.loads(l) for l in out.getvalue().splitlines()]
need("params that aren't an object are invalid params", got[0].get("error", {}).get("code") == -32602)
need("a tool name that isn't a string is unknown", got[1].get("error", {}).get("code") == -32602)
need("an empty batch is an invalid request", got[2].get("error", {}).get("code") == -32600)
need("the server still answers after them", got[-1] == {"jsonrpc": "2.0", "id": 3, "result": {}})

if fails:
    print("\n".join(fails)); sys.exit(1)
print("mcp-check ok (%d tools)" % len(tools))
