"""The user's own profile and logs, out of a test's reach (#198).

Only under tests/check.sh, which exports PHOSPHOR_TEST_LEAKS (a file in
its temp dir); never set anywhere else, so nothing changes for a deck. A
test that runs code in its own process with the real HOME reached the
maintainer's deck.toml (a face's web-only tabs ssh'd into a real fleet
host and outlived the run) and wrote their deck.log. Under the guard such
a read finds no profile, as in CI; such a write goes nowhere and is noted
in that file: check.sh then fails, naming the test.

"Real" is the user's home from the password database, not $HOME: a test
that gave itself a temp HOME is out of the guard's way.
"""
import os, sys

LEAKS = os.environ.get("PHOSPHOR_TEST_LEAKS")
PARTS = (".config/phosphor", ".cache/phosphor", ".local/share/phosphor")


def _home():
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_dir
    except (ImportError, KeyError):
        return None


def real(path, what="reached", note=True):
    """True when a test under check.sh reaches this path of the user's own
    deck (and, with note, the leak is noted: a write); False otherwise,
    and always outside check.sh. A read isn't noted: nearly every module
    resolves the profile when it loads, and under the guard it finds none,
    as in CI."""
    if not LEAKS or not path:
        return False
    h = _home()
    if not h:
        return False
    p = os.path.realpath(os.path.expanduser(path))
    mine = [os.path.realpath(os.path.join(h, d)) for d in PARTS]
    if not any(p == m or p.startswith(m + os.sep) for m in mine):
        return False
    if not note:
        return True
    try:
        with open(LEAKS, "a") as f:
            f.write("%s %s: %s\n" % (what, p, " ".join(os.path.basename(a) if i == 0 else a
                                                      for i, a in enumerate(sys.argv))[:160]))
    except OSError:
        pass
    return True
