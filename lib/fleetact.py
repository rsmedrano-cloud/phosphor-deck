"""The fleet's hands, from the web face (#184): what a host's card offers and
what each choice runs. Nothing new runs on a host: every one of them is a
command the terminal deck already has.

- upgrade, reboot, units (a failed unit's journal, then its restart) and a
  runbook ([[hosts.actions]]) are `phosphor upkeep`, in a run of its own
  (lib/webrun.py) that the face streams into a console. upkeep asks its own
  question there (y, or the host's name for a reboot) and sudo its
  password: the face never answers for you, the same as the terminal.
- ssh is `ssh -t` to the host, in a run.
- a container's logs, followed, are its engine's `logs -f`, in a run;
  restart, stop and start are containers.act, once the face asked its
  yes/no (no sudo, the same as `phosphor containers`).

A host is a name from the profile's fleet, a runbook one of that host's
own names, a container a name that looks like one: what the page sends is
never a command."""
import os, shlex, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import containers, deckconf, upkeep

RUNS = ("upgrade", "reboot", "units", "run", "ssh", "logs")
VERBS = ("restart", "stop", "start")

# The engine `phosphor containers` would pick, then its logs, followed.
LOGS = ("if command -v docker >/dev/null 2>&1 && docker ps -q >/dev/null 2>&1; then e=docker; "
        "elif command -v podman >/dev/null 2>&1; then e=podman; "
        "else echo 'no docker or podman here'; exit 3; fi; "
        "exec $e logs -f --tail 200 %s")


def host(prof, name):
    """(name, ssh target | None for the brain) for a fleet host, else None."""
    if not isinstance(name, str) or not name:
        return None
    got = upkeep.where(name, prof)
    if got and got[1] is not None and (not got[1] or got[1].startswith("-")):
        return None                       # a target ssh would read as an option
    return got


def menu(prof, name):
    """What the host's ACT offers: None when it isn't a fleet host."""
    got = host(prof, name)
    if not got:
        return None
    return {"host": got[0], "brain": got[1] is None,
            "actions": [{"name": n, "run": r} for n, r in upkeep.actions(got[0], prof)]}


def argv(prof, name, what, action=None, container=None):
    """(argv, label) for a run, or (None, why)."""
    if what not in RUNS:
        return None, "no such action"
    if what == "logs":
        return logs(prof, name, container)
    got = host(prof, name)
    if not got:
        return None, "%s isn't a machine the fleet watches" % name
    name, target = got
    up = [sys.executable, os.path.join(HERE, "upkeep.py")]
    if what in ("upgrade", "reboot", "units"):
        return up + [what, name], "%s %s" % (what, name)
    if what == "run":
        names = [n for n, _ in upkeep.actions(name, prof)]
        if action not in names:
            return None, "%s has no action %s" % (name, action)
        return up + ["run", name, action], "%s on %s" % (action, name)
    if what == "ssh":
        if target is None:
            return None, "%s is the brain: its terminal is the deck's" % name
        return ["ssh", "-t", target], "ssh %s" % name


def where(prof, name):
    """A containers view's host, as `phosphor containers` finds it (none:
    the brain): (name, target), or None."""
    got = containers.find(prof, name or None)
    return None if got is None or (got[1] or "").startswith("-") else got


def logs(prof, name, container):
    if not isinstance(container, str) or not containers.NAME_OK.match(container):
        return None, "that name doesn't look like a container's"
    got = where(prof, name)
    if not got:
        return None, "%s isn't a host in the profile" % name
    script = LOGS % shlex.quote(container)
    cmd = ["ssh", "-t", got[1], "sh -c " + shlex.quote(script)] if got[1] else ["sh", "-c", script]
    return cmd, "logs of %s on %s" % (container, got[0])


def act(prof, name, verb, container):
    """restart, stop or start one container: (ok, message)."""
    if verb not in VERBS:
        return False, "no such action"
    if not isinstance(container, str) or not containers.NAME_OK.match(container):
        return False, "that name doesn't look like a container's"
    got = where(prof, name)
    if got is None:
        return False, "%s isn't a host in the profile" % name
    if bool(((prof or {}).get("deck") or {}).get("demo", False)):
        return False, "the demo's machines aren't real: nothing to touch"
    engine, rows, problem = containers.fetch(got[0], got[1])
    if problem or not engine:
        return False, problem or "no docker or podman there"
    if container not in {r[0] for r in rows}:
        return False, "%s has no container %s" % (got[0], container)
    return containers.act(got[1], engine, verb, container)
