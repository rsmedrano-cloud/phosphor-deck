"""Where a shell pane was: its folder and the assistant it ran (#193).

A restart, a crash or a dropped ssh link ends every program in a pane. The
tab comes back from the layout, but a shell would start over in the
profile's folder and an ssh pane in a fresh remote home. `phosphor run
--place KEY` wraps such a pane's shell in a small POSIX sh script that:

- goes back to the folder it last noted;
- in the background while the shell lives, notes every few seconds
  the shell's folder (/proc/PID/cwd) and the terminal's foreground program
  (the tty's process group, its cmdline) in ~/.cache/phosphor/place/KEY,
  only when they change;
- and execs the login shell, first starting in it the assistant that was in
  the foreground, with its resume flag (claude --continue...): the flags it
  was started with kept, a typed prompt left out.

The same script runs on the brain (a local shell) and on the far side of an
ssh pane, so nothing is installed on a host: one file under its ~/.cache.
It reaches the host base64-encoded inside `exec sh -c '...'`, which any
login shell (sh, bash, zsh, fish, csh) passes through untouched; a host
without base64 or /proc gets its plain login shell, as before.
"""
import base64, os, re

DIR = "~/.cache/phosphor/place"

# assistant: (what resumes it, flags dropped, flags dropped with their value)
ASSISTANTS = {
    "claude": ("--continue", "-c --continue -p --print", "-r --resume --session-id"),
    "agy": ("--continue", "-c --continue", "--conversation --resume -i --prompt-interactive"),
    "gemini": ("--resume latest", "", "-r --resume -p --prompt -i --prompt-interactive"),
    "aider": ("--restore-chat-history", "--restore-chat-history", "-m --message -f --message-file"),
}

# rs FILE: the command that resumes the assistant FILE noted, or nothing.
# Words with anything but these characters are left out (a typed prompt);
# so is a bare word that doesn't follow a --long flag (a one-word prompt).
# What's left needs no quoting in any shell.
RESUME_SH = r"""rs() {
  n=0; out=; skip=; long=
  { IFS= read -r _w
    while IFS= read -r w; do
      n=$((n+1))
      if [ $n = 1 ]; then
        a=${w##*/}
        case "$a" in
          node|bun|deno|python|python3) n=0; continue ;;
%(cases)s
          *) return 0 ;;
        esac
        out=$a; continue
      fi
      if [ -n "$skip" ]; then skip=; case "$w" in -*) ;; *) continue ;; esac; fi
      case "$drop" in *" $w "*) continue ;; esac
      case "$val" in *" $w "*) skip=1; continue ;; esac
      case "$w" in *=*) case "$drop$val" in *" ${w%%%%=*} "*) continue ;; esac ;; esac
      case "$w" in ""|*[!A-Za-z0-9_./=:,@%%+-]*) long=; continue ;; esac
      case "$w" in
        --*=*|-?|-[!-]*) long= ;;
        --*) long=1 ;;
        *) [ -n "$long" ] || continue; long= ;;
      esac
      out="$out $w"
    done; } < "$1"
  [ -n "$out" ] && printf '%%s %%s\n' "$out" "$add"
}
"""

SCRIPT = r"""K=%(key)s
D="$HOME/.cache/phosphor/place"; F="$D/$K"
S="${1:-$SHELL}"; [ -n "$S" ] || S=/bin/sh
%(rs)s
X=
if [ -r "$F" ]; then
  { IFS= read -r W; } < "$F"
  # the assistant only where it ran: elsewhere --continue picks another conversation
  R=; [ -n "$W" ] && cd "$W" 2>/dev/null && R=$(rs "$F")
  [ -n "$R" ] && X="$R; exec '$S' -l"
fi
mkdir -p "$D" 2>/dev/null
P=$$
( cd /
  while sleep %(every)s && kill -0 $P 2>/dev/null; do
    IFS= read -r st < /proc/$P/stat || exit
    st=${st##*") "}; set -- $st; tp=$6
    # no terminal any more (hung up): keep what was noted before
    [ "$tp" -gt 0 ] 2>/dev/null || continue
    W=$(readlink /proc/$P/cwd) || continue
    if [ "$tp" = "$P" ]; then A=
    else A=$(tr '\0' '\n' < /proc/$tp/cmdline 2>/dev/null) || continue; [ -n "$A" ] || continue
    fi
    N="$W
$A"
    [ "$N" = "$O" ] && continue
    printf '%%s\n' "$N" > "$F.$P" && mv -f "$F.$P" "$F" && O=$N
  done ) </dev/null >/dev/null 2>&1 &
# One process from here on: the shell that runs the assistant (with job
# control, its rc and PATH) becomes the shell left after it. Run as a child
# instead, it would hand the terminal to a group that's gone.
if [ -n "$X" ]; then
  case "$S" in *csh) exec "$S" -c "$X" ;; *) exec "$S" -lic "$X" ;; esac
fi
exec "$S" -l
"""

def cases():
    out = []
    for name, (add, drop, val) in ASSISTANTS.items():
        out.append("          %s) add=%s; drop=' %s '; val=' %s ' ;;"
                   % (name, "'%s'" % add, drop, val))
    return "\n".join(out)

def clean(key):
    return re.sub(r"[^A-Za-z0-9._-]", "_", key)[:120]

def script(key, every=None):
    every = every or os.environ.get("PHOSPHOR_PLACE_EVERY") or "3"
    return SCRIPT % {"key": clean(key), "every": every, "rs": RESUME_SH % {"cases": cases()}}

def key(place, session=None):
    """KEY for a pane: the session it runs in, its tab, its index there."""
    return clean("%s.%s" % (session or os.environ.get("ZELLIJ_SESSION_NAME") or "deck", place))

def wrap(argv, place, session=None):
    """argv as `phosphor run --place` runs it: a bare `ssh -t HOST` or a
    bare login shell, wrapped; anything else as it was."""
    k = key(place, session)
    if len(argv) == 3 and os.path.basename(argv[0]) == "ssh" and argv[1] == "-t" \
            and not argv[2].startswith("-"):
        b = base64.b64encode(script(k).encode()).decode()
        return argv + ["exec sh -c 'eval \"$(echo %s | base64 -d 2>/dev/null)\"; "
                       "exec \"${SHELL:-/bin/sh}\" -l'" % b]
    if argv[1:] in ([], ["-l"]) and os.path.isabs(argv[0]) and os.access(argv[0], os.X_OK):
        return ["/bin/sh", "-c", script(k), "sh", argv[0]]
    return argv


def remote_of(argv):
    """(ssh target, KEY) of a pane whose foreground is wrap()'s `ssh -t
    HOST`, read back out of the script it carries; None for anything else
    (the web face's composer for an assistant over ssh, #194)."""
    if not argv or len(argv) != 4 or os.path.basename(argv[0]) != "ssh" or argv[1] != "-t":
        return None
    m = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", argv[3])
    if not m:
        return None
    try:
        text = base64.b64decode(m.group(1)).decode()
    except (ValueError, UnicodeDecodeError):
        return None
    k = re.match(r"K=([A-Za-z0-9._-]+)\n", text)
    return (argv[2], k.group(1)) if k else None
