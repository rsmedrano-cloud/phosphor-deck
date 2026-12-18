---
title: Troubleshooting
sidebar:
  order: 16
---


- **Start with** `phosphor doctor`. Red is blocking, amber isn't.
- **A pane says "ended"**: its program exited. Enter reopens it, x closes the
  tab, l shows what phosphor logged for it (also `phosphor logs TOOL`): for a
  phosphor panel that crashed, its traceback. A tab you closed comes back
  with `phosphor restart`.
- **A tab I closed keeps coming back after a restart**: it's kept in your
  profile. `phosphor tabs` (b in the DECK tab) forgets it, or press f instead
  of x when its last program ends.
- **"isn't installed"**: run the installer again (`sh ~/.phosphor/install.sh`);
  it fetches only what's missing.
- **A program runs in your terminal but not in a pane** ("command not found",
  "couldn't run claude"): the panes run with the deck's own PATH, written by
  `phosphor gen` from the shell you ran it in (`~/.local/bin` first, never
  shorter than before). `phosphor doctor` names what a pane lacks; run
  `phosphor gen` from a login shell that has it, then `phosphor restart`.
- **The warm-up screen when you get in**: any key skips it; `splash = false`
  in `[deck]` turns it off for good.
- **"While you were away" when you get in**: what happened since you last
  left; any key goes in. `away = false` in `[deck]` turns it off. It
  remembers when you left in `~/.local/share/phosphor/seen.json`: delete it
  and the next time in shows nothing (and starts counting again).
- **"the deck is starting..."**: `deck` found the session not up yet (right
  after boot, `phosphor up`, or zellij crashed) and waits for it, up to a
  minute and a half. With the watchdog on it starts `deck.service` itself
  instead of waiting for the watchdog's next tick.
- **"the deck isn't up"** (the recovery screen): `deck` waited and the
  session still isn't there. It says why: what `deck.service` is doing and
  for how long, how its last start ended, zellij's last crash, and what is
  holding the start up (a start that never finished, a screen's reconnect
  loop, another `deck` waiting, the browser-access server), each with since
  when. A key or a tap each: `r` retries the start (closes the one that hung,
  starts `deck.service` again, and its watchdog if it was off), `w` starts it
  once without browser access, `k` closes everything it listed and retries,
  `1`-`9` closes just that one, `l` shows the log, `d` runs doctor, `s` opens
  a shell on the brain, `q` leaves. It goes in by itself as soon as the deck
  is up. `phosphor doctor` says the same two things: a start hung for
  minutes, and a crash of zellij's server since the deck last started.
- **Every screen flickers every few seconds**: something keeps trying to get
  in. `who` on the brain lists the screens; a `deck` left running on a phone
  whose Termux window is gone was the usual one (exit Termux from its
  notification and open it again). A `deck` from this version on stops by
  itself when its terminal is gone; run the kit again on a phone set up
  before. `phosphor logs attach` shows each refused try with its time: a line
  every few seconds there means a loop that outlived its screen.
- **"client lost connection ... didn't process server messages quick enough"**:
  zellij dropped the screen as too slow, which a new deck can do while it draws
  everything at once (a slow phone or a loaded viewer). Right after a
  `phosphor restart`, `deck` goes back in by itself (at most twice), and says
  so. At any other time it leaves you at the shell: type `deck` again.
- **The deck is gone**: the watchdog brings it back within a minute, and
  `deck` starts it at once when you come in; `phosphor up` if you ran
  `phosphor down`.
- **"the old deck isn't fully down"**: a restart (or an update's restart)
  found part of the old deck still alive and started nothing new. It lists
  what: kill those pids, or wait for the service to stop, then `phosphor
  restart`. The watchdog stays off until then, on purpose.
- **`phosphor doctor` says the watchdog is off** (`deck.timer`): the deck may
  be up, but nothing brings it back if it dies. Run `systemctl --user start
  deck.timer`. Doctor doesn't warn when you put the deck down on purpose
  (`phosphor down`). A restart turns the watchdog on before it waits for
  the tabs, so one cut short still leaves it on.
- **A change to the profile doesn't show**: `phosphor apply`
  (or `f` in the DECK tab, which says "profile changed" until you do). A tab
  it leaves pending says so in the DECK tab ("NAMES not reloaded yet"): it
  waits for a screen to attach, or for your y on a tab holding a shell or an editor.
- **A new version doesn't show**: the panes run the code they started with.
  `phosphor update` restarts the deck for you; after updating any other way,
  `phosphor restart`.
- **A data file change doesn't show** (key guide, store): a copy in
  `~/.local/share/phosphor/` overrides the repo's. Remove it.
- **The deck takes a long time to load or refresh**: usually one slow or
  unreachable host in the fleet -- ssh has up to 25s to answer before a poll
  gives up. `phosphor logs fleet` says how long the *first* poll round took
  (always logged once) and flags any later round over 3s, without naming
  which host (deck.log is meant to be safe to paste into an issue). To see
  which one: its FLEET card says "slow poll: Ns" while it's ok, or the
  seconds it took to fail next to "unreachable". A host that's been down for
  a couple of polls in a row only gets a short 2s/5s probe on every round
  after that (the first two still get the full 6s/25s -- a real blip
  deserves the benefit of the doubt), so a chronically unreachable host
  stops dragging every refresh on its own.
- **A card shows no SMART line**: that machine has no `smartctl`, or it
  won't answer without a password. `ssh HOST smartctl -H /dev/sda` (or
  with `sudo -n`) shows which; after fixing it, remove
  `$XDG_RUNTIME_DIR/phosphor-smart` there, or it waits out the day it
  remembers "not allowed". No TEMP or BAT line: the kernel exposes neither
  (a VM, a board without a sensor driver).
- **A card shows no updates line**: nothing pending, the first count is
  still running (it shows on a later poll), or the package manager isn't
  one it knows (apt, dnf, apk, or Arch with `pacman-contrib`'s
  `checkupdates`). Without `arch-audit` an Arch host can't tell security
  updates apart, and neither can apk. A count that looks old: it's redone
  when the package database changes; removing
  `$XDG_RUNTIME_DIR/phosphor-updates` there forces it.
- **A folder in `~/fleet` is empty** (yazi shows nothing, or won't go in):
  its mount isn't up. `phosphor doctor` says which ones are mounted;
  `journalctl --user -u fleet-NAME` says why. Mounts use your own ssh, so
  `ssh NAME` has to work first. The mounts run as a systemd service, not in your
  terminal: if your key has a passphrase, the service has no agent to ask.
  `phosphor doctor` checks that too; `systemctl --user import-environment
  SSH_AUTH_SOCK` (then `phosphor gen`) gives the service your agent, or use a
  key without a passphrase for the deck.
- **A folder in `~/fleet` errors instead** ("Transport endpoint is not
  connected"): the remote slept or changed IP (common over Tailscale) and
  the sftp transport died, but the kernel still lists the mount as up, so
  `os.path.ismount()` alone can't tell the two apart. `phosphor fleet`
  sweeps for exactly this in the background and self-heals it within 20s
  (`fusermount -uz` then a restart of that host's `fleet-NAME.service`);
  `phosphor doctor` calls it "zombie" instead of "mounted" while that's
  still pending. Still broken after that: the remote itself is down, same
  as the empty-folder case above.
- **A frozen pane**: Ctrl-Z in a pane without a shell stops the program; the
  deck resumes it within seconds. A program stuck on its last frame (it
  doesn't redraw when you resize) is closed after 20 seconds and says
  "stopped responding"; Enter opens it again. It's in `phosphor logs TOOL` too.
- **A deck key does nothing** (Alt-r, Alt-n...): `phosphor gen` says what it
  did with config.kdl. "yours, without the deck's keys" means your own
  config has no PHOSPHOR KEYS block: `phosphor shortcuts --kdl` prints it to
  paste inside `keybinds { }`. A terminal or a browser may take the key
  before the deck sees it: move it with `phosphor shortcuts`.
- **A "Release Notes" or tips window over the deck, taking your keys**:
  zellij's own popup, after it updates. Esc closes it. The config.kdl the
  deck installs turns them off (`show_release_notes false`,
  `show_startup_tips false`); one you edited by hand needs those two lines
  added yourself.
- **"This session exists and web clients cannot attach to it"**: your
  config.kdl predates `web_sharing "on"` (see web) or defines its own and
  it's off. `phosphor gen` (a fresh one adds the line; an old one you edited
  by hand needs it added yourself), then `phosphor apply`, which asks before
  the restart a config.kdl change needs.
- **Graphs look like boxes with a hex number**: your font has no Braille.
  Put `graphs = "blocks"` in `[deck]` (then `phosphor apply`),
  or use a font like DejaVu Sans Mono.
- **doctor says "zellij version ... Phosphor is tested with ..."**: your
  zellij isn't the one in `share/versions.json`. It usually works; if
  something misbehaves, put the tested one back: remove
  `~/.local/bin/zellij` and run the installer again (`phosphor restart`
  afterwards, since the running deck keeps the old binary).
- **A setting in the profile does nothing**: `phosphor doctor` (or `phosphor
  gen`) names keys it doesn't know -- "[deck] unknown key thme: theme?" --
  and values outside their choices. Fix the spelling, then `phosphor apply`.
- **Logs**: `phosphor logs` reads `~/.cache/phosphor/deck.log` (crashes with
  their traceback, hangs, exits, restarts; `-f` follows), and `phosphor trace
  TOOL` turns on a verbose one for ~30 minutes. Never note text or hosts, so
  it's safe to paste into an issue. Below that: `journalctl --user -u
  deck.service`, `/tmp/zellij-$(id -u)/zellij-log/zellij.log` (under
  `$TMPDIR` instead of /tmp when it's set),
  `~/.cache/phosphor/restart.log`. A restart or update started from the web
  face's console logs there too, and `phosphor down` from it to `down.log`:
  the console says "from the web face: restart runs detached".
- **A tap on a panel's ⤢ mark or a card doesn't zoom**: `phosphor trace
  zoom`, tap again, then `phosphor logs zoom`: a `tap at` line means the
  panel got it (where, in what size of pane), `card NAME` that a card was
  opened, and `toggle-fullscreen done` or `FAILED` whether zellij took it
  (and how long it took; a busy zellij is asked again for two seconds).
  No `tap at` line: the tap never reached the panel.
- **Never** run `zellij action new-tab` against the deck with nobody attached,
  and don't test against the live session: use a throwaway one.
