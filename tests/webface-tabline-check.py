#!/usr/bin/env python3
"""A deck tab's line in the web face's rail comes from what it shows, not
the fleet's for all of them (#201).

    python3 tests/webface-tabline-check.py

webface.deck_line on its own, a throwaway HOME (the panel's steps), no
zellij:
- a tab that draws the fleet (a fleet pane, or cards with fleet): the
  worst host, or "all well", and the fleet's light;
- a tab with the DECK's panel and no fleet: its first undone next step,
  no light of the fleet's; "every first step done" once they all are;
- a tab of cards without the fleet, or of events: None (its pane's line).
"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
home = tempfile.mkdtemp()
os.environ.update(HOME=home, XDG_DATA_HOME=os.path.join(home, ".local/share"),
                  XDG_CACHE_HOME=os.path.join(home, ".cache"), XDG_CONFIG_HOME=os.path.join(home, ".config"),
                  PHOSPHOR_PROFILE=os.path.join(home, ".config/phosphor/deck.toml"))
for v in ("PHOSPHOR_DATA", "PHOSPHOR_CACHE"):
    os.environ.pop(v, None)
sys.path.insert(0, os.path.join(ROOT, "lib"))
import panel, webface   # noqa: E402

fails = []
def need(what, ok, why=None):
    print(("  ok   " if ok else "  FAIL ") + what + ("" if ok or why is None else ": %r" % (why,)))
    if not ok:
        fails.append(what)

need("the panel's steps are under the throwaway HOME", panel.STEPS.startswith(home), panel.STEPS)

bad = {"status": "amber", "worst": {"host": "vault", "detail": "disk 95%"}}
well = {"status": "green", "worst": None}
prof = {"tabs": [{"name": "SYS"}, {"name": "DECK"}], "hosts": [{"name": "nebula"}]}

need("a fleet pane: the worst host, the fleet's light",
     webface.deck_line([{"view": "fleet"}, {"view": "events"}], bad, prof) == ("vault: disk 95%", "warn"))
need("cards with the fleet: the same",
     webface.deck_line([{"view": "cards", "cards": ["ci", "fleet"]}], bad, prof) == ("vault: disk 95%", "warn"))
need("a fleet all well says so, green",
     webface.deck_line([{"view": "fleet"}], well, prof) == ("all well", "ok"))

got = webface.deck_line([{"view": "panel"}], bad, prof)
need("the DECK's panel: its first undone step, not the fleet's line",
     got == ("next: leave with Ctrl-q, come back with deck", None), got)
os.makedirs(panel.STEPS, exist_ok=True)
for s in ("returned", "screens", "phone"):
    open(os.path.join(panel.STEPS, s), "w").close()
got = webface.deck_line([{"view": "panel"}], bad, prof)
need("the next one once the first is done", got == ("next: add another machine (m)", None), got)
done = dict(prof, tabs=[{"name": "MINE"}], hosts=[{"name": "nebula"}, {"name": "forge"}])
need("every first step done",
     webface.deck_line([{"view": "panel"}], bad, done) == ("every first step done", None))

need("cards without the fleet: its pane's own line",
     webface.deck_line([{"view": "cards", "cards": ["ci", "services"]}], bad, prof) is None)
need("events alone: its pane's own line", webface.deck_line([{"view": "events"}], bad, prof) is None)

print("FAIL: %d" % len(fails) if fails else "all good")
sys.exit(1 if fails else 0)
