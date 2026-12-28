---
title: Commands
sidebar:
  order: 6
---


## Getting started
- `phosphor doctor [--json]` — check this machine: systemd, FUSE, locales, binaries, the PATH the deck's panes
  get, fleet reach, and profile keys it doesn't know (a typo, a key in the wrong table).
- `phosphor security [--local] [--json]` — how exposed the deck is, where doctor says whether it works. Read-only:
  each finding says what to run, nothing is changed. The profile and its backups (writable by
  anyone else, or readable while they hold a token or a public ntfy topic), `~/.ssh` and its
  private keys, the folders that decide what the deck runs; every fleet host's ssh server, the
  brain's included (root or password logins, empty passwords, StrictModes off: `sshd -T` where it
  answers without a password, else its config files, and a host where only root reads them says
  so instead of guessing); a tunnel forward or zellij's web server listening beyond 127.0.0.1, and
  anything `tailscale funnel` puts on the internet; zellij's and FLEET's socket folders. A folder
  others can't enter (a 0700 home) counts, and so does a group that's only you. `--local` skips
  the fleet. Exits 2 with something to fix, 1 with something worth a look.
- `phosphor init` — the wizard; writes the profile.
- `phosphor setup` — add/remove machines, color, editor and shell, phone (sharing this deck or a deck of its own), browser access, tunnels, notebook
  (also: `m` in the DECK tab).
- `phosphor panel` — the DECK tab: the deck's state, the next steps while you set up, and every
  action one key or tap away (add a screen, machines, theme, web, tunnels, tools, keep a tab, triage
  a host, tail logs, services, workspaces, review, send or receive a file, a note, a backup,
  notices & traces, tabs, shortcuts, a shell here, doctor,
  memory, logs, update, restart, manual, and `?` for the keys of every installed tool). Laid out as cards that
  follow the pane's width: one column on a phone (arrows or two fingers scroll it), more on a
  wider screen. Each action is one line: key, label, its live value where it has one (the
  panel's own state, or the command's `--json`, refreshed in the background), the command
  that does the same in a terminal, and a line about it once there's room; a `!` after the
  key marks what wants a look, so it reads without color. A profile of an older shape
  gets **P** in the deck card ("profile migrate, N steps"): it runs `phosphor migrate`. `n` (notices & traces) opens `phosphor push`, `phosphor tts` or
  `phosphor trace` on their own screen: what's on, and on or off one key away. Actions
  run in the same pane and come back the same way from every one: q, Esc or Enter (the ones
  that print and wait say "q · Enter: back", the TUIs take q) -- `tail`'s stream is the one
  exception: it takes over the pane until you Ctrl-C, the same way "a shell here" does.
  After a hand edit of the profile, its status line says "profile changed: f applies it":
  `f` runs `phosphor apply`, which asks before anything that loses a pane's state or restarts
  the deck. If some tabs are still waiting (no screen attached, or you said no), the line says
  "applied, NAMES not reloaded yet: f" until they're done; if only a restart is left, it says
  "applied, the deck hasn't restarted yet: f restarts it", and `f` offers the restart alone.
  `phosphor logs panel` shows what each step answered.
- `phosphor commands` — every phosphor command, browsable by category (also: `e` in the DECK
  tab). Pick a category, then a command: a read-only one runs right there when you pick it, and
  so does one that asks for what it needs (see "Commands that ask" below); anything else shows its usage and copies the invocation to every screen's clipboard instead
  of guessing at missing arguments (a file, a host, a message) for you. `/` searches every
  command at once, by name or by a word from its description (`/logs`, `/tailnet`): the name
  matching comes first.
- **Commands that ask.** Run with nothing at all on a terminal, these open a small screen for
  what they need instead of printing their usage line -- by key or by tap, `q`/Esc or
  "< back" to leave without doing anything; piped, or with their arguments, they behave as always:
  `ask` (a box for the question, whether the notebook goes along, the answer in a pager),
  `broadcast` (the hosts to tick, or a whole role with `g`, then the command, then its usual
  confirmation), `send`, `clip` and `face` (the file, walked to by folders: `~` and `~/fleet` one
  key away; `face` only lists images), `receive` (the QR on its own screen, and `y` opens the
  file that landed in yazi), `triage` (with nothing flagged, any host of the profile), `push`,
  `tts` and `trace` (their status, and on or off one key away), `read` (an address or words to
  search for). A line of text takes a paste whole.
- `phosphor phone [--as KIND] [--qr] [--script]` — how to add a screen (phone, another computer, anything with ssh), with the
  phone's line as a QR; piped (`ssh … phosphor phone | sh`) it is the Termux kit. `--qr` prints only the code, `--script` only the kit, `--as KIND` names the kind of screen its deck command is for.
- `phosphor screen [--as KIND] [--qr] [--script] [--probe]` — the same kit for a computer without Termux: a key and a `deck` in ~/.local/bin.
  `--as eink` (or any kind with a `[screens.KIND]` block) makes that `deck` come into the kind's own
  deck; the phone kit says `phone` by itself (see phones). `--probe` prints one numbered page of
  what the screen running it can draw (lines, Braille, colors, the deck in its theme and in paper),
  for trying a new kind of screen (phones, "Trying a screen nobody has tried").
- `phosphor gen [--dry-run]` — profile → layouts, zellij theme, units, mounts, links, and the color
  of yazi, btop, gping and ctop (see `theme` in profile).
- `phosphor apply [--dry-run] [--yes] [--json]` — apply a changed profile to the running deck. It runs
  `gen` (you see only its warnings, or all its output if it fails), then reloads each tab whose layout
  changed, in place, at the same place. The other tabs keep their panes and programs, and you stay on the
  tab you were on. A changed order of the tabs is moved into the live deck the same way: every pane keeps
  what runs in it. A tab added to the profile opens at its place; a tab taken out of it closes (tabs
  you opened with `+` are never touched). Fleet mounts, tunnels and SolarOS units that changed are
  reloaded and started on their own. New keys (`[keys]`) and zellij's theme need nothing: zellij
  rereads its config.kdl and theme by itself, in every screen. A restart is needed only when the engine
  changed (the rest of config.kdl: zellij's options, the browser's colors; yazi's and btop's colors and
  keys; the bars every tab shares; the deck's own systemd unit; how the session starts). apply names it and asks first, default no. A tab
  with a shell, an editor, an ssh session or an assistant in it is reloaded only after you say `y`;
  apply names those panes ("SH holds SHELL (bash)"). A screen kind's own session (`[screens.KIND]`,
  like `deck-phone`) gets the same: changed tabs reload, new tabs open, removed ones close, and the
  order moves. Its bars, theme and graphs wait for that kind's restart, and apply names it. Without a terminal and
  without `--yes` (an assistant, a script), apply does the safe part and leaves the rest pending, and
  says so. `--yes` does everything, restart included. `--dry-run` writes and touches nothing; `--json`
  prints the plan and what was done (`kinds` in the plan, `screens` in the result). With no screen attached to the deck, tabs stay pending: zellij
  can't open a tab with no client. Run from inside a tab that itself changed (the DECK tab, say), that
  tab is reloaded last. The attach command, the `~/fleet` links and rclone.conf need nothing.
- `phosphor up` — start the deck and enable it at boot (with the fleet mounts).
- `phosphor attach [--screen KIND]` (alias `phosphor deck`, or just `deck`) — get in from the brain.
  `--screen KIND` goes into that kind's own deck when the profile has a `[screens.KIND]` block
  (made the first time one comes in), else into the deck. With no terminal (`ssh brain deck`
  without `-t`) it says so, writes one line to the deck log (`phosphor logs attach`), and exits 0
  without touching the session. When the deck still isn't
  up after its wait, a recovery screen says why and offers the fixes on keys and taps
  (troubleshooting, "the deck isn't up"); its keys restart `deck.service` and close processes
  on one press.
- `phosphor update [FOLDER]` — newer version: git pull or copy from FOLDER, run the installer, then
  get the panes onto the new code. Tabs whose layout changed reload in place; a tool with old code
  gets a fresh pane in place (`Alt-r, r`); the web face's and glance's services restart. A real
  `phosphor restart` only when zellij's config (`config.kdl`), the bars every tab shares, the deck's
  own service or how the session starts changed (`--full` always restarts). Each step prints its own line.
  `--no-restart` installs the new code but leaves the deck running as it is; the default refreshes
  what changed and restarts only when it must, without asking.
  A copy remembers FOLDER, so next time plain `phosphor update` goes back there.
  `--channel nightly` follows dev (what's done, not yet released); `--channel stable` goes back to
  releases. `phosphor version` and the DECK tab say which one you're on.
- `phosphor version [--json]` (or `--version`) — this version and commit, and whether a newer one exists;
  `--check` asks now (a clone does `git fetch`; every few hours the DECK tab asks by itself
  and shows "new version: u").
  `--notes` shows what this version brought, `--new` what a newer one brings (from CHANGELOG.md).

## Session
- `phosphor restart` — down, reap leftover processes, up. Up only runs once down is proven clean
  (session gone from zellij, service stopped, nothing of it left alive); otherwise it names what's
  left, leaves the watchdog off and exits non-zero. From inside the deck it detaches itself.
  Every screen that came in with `deck` (this machine, other computers, phones) waits and goes back in by itself.
  If zellij drops one of them as too slow right after the restart, its `deck` goes back in too (at most twice).
  `--dry-run` (`-n`; `up` and `down` take it too) says what it would stop and start, and touches nothing.
- `phosphor down` — bring it down and stop the watchdog timer (`phosphor up` to return); ends the web-only tabs too (it prints "web-only tabs ended: N"); exits non-zero
  if anything of the old deck is still alive.

## Workspaces
- `phosphor workspace new|open|list|rm` — a tab per idea with its own folder and assistants; see workspaces.
  `rm NAME` takes its tab out and moves its folder into phosphor's trash (asks first).
  Bare, on a terminal (or `z` in the DECK tab): every workspace and its git state, Enter opens its tab,
  `d` its diff, `n` a new one, `x` asks y/n and removes it.
- `phosphor ask [--assistant NAME] [-c] QUESTION | --here` — a one-shot question, no tab: shells out to whichever
  assistant CLI is already installed (claude, gemini, codex, opencode, aider, agy -- the same
  list `phosphor workspace` knows, tried in that order) with a headless, single-answer flag of
  its own (`claude -p`, `gemini -p`, `codex exec`, `opencode run`, `aider --message`, `agy -p`)
  and prints the answer. With no question and nothing piped, on a terminal, it asks for one (see
  "Commands that ask"). Gemini runs from an empty folder the deck keeps (`~/.cache/phosphor/ask/gemini`),
  trusted for that run only, so it doesn't see the folder you ask from; the others run where you are.
  `--assistant` picks one by name instead of the first installed. For "what was that command
  again" -- not a replacement for a workspace or a chat tab. Piped input is context, not a
  replacement for the question: `git diff | phosphor ask "what changed here"` sends both
  together (the pipe first); with no question at all, the piped text alone is the prompt.
  `-c` (`--notes`) sends your notebook's five latest decisions and summaries along, ahead of
  everything else, so "why did we drop X" has something to go on. Only when you ask for it:
  those notes go to the assistant's provider with the question.
  `--here` is what Alt-q runs: a box opens in place of the pane you're in, saying how many of
  that pane's last lines go to which assistant; Enter sends them with your question (the tab and
  the pane's title too), the answer comes in a pager, and q or Esc gives the pane back. The
  box also says that the tab's profile entry goes along (secrets hidden), and for claude, that
  it gets the deck's read-only tools. That screen is text the deck didn't write, so the
  assistant gets no built-in tools for it (as triage does). Claude gets only the deck's MCP,
  none of your other servers. Other assistants keep their read-only mode, with the same
  instructions written into the question. The deck says what it knows first: this is Phosphor, the profile is the
  source of truth, and for a Phosphor panel its command and manual section. When Phosphor
  can't do what you asked, the answer ends with a `MISSING:` line; the deck takes it off,
  says so, and after the pager `r` saves the request as an idea in the notebook (project
  phosphor, "Request: ..."), with the question and the answer. The assistant can't write it.
  Outside the deck it's the plain box.
- `phosphor read URL | WORDS... [--ask QUESTION] [--assistant NAME]` — a web page as plain text,
  for docs in the middle of an incident without a browser. An address (`http`/`https`) is
  fetched and boiled down to its own text: the article or main part of the page when it has
  one, headings as `#`, lists, quotes and code blocks kept, menus, cookie banners, sidebars and
  scripts left out; in the pager on a terminal, printed when piped. Words instead of an address
  search the web (DuckDuckGo's HTML page, no account): on a terminal, pick a result and it's
  read the same way, and q brings you back to the results; piped, the results are printed.
  `--ask` hands the page to whichever assistant `phosphor ask` would pick, fenced as data with
  no tools, and flags a dangerous command in the answer, as triage does. With nothing, on a
  terminal, it asks for an address or words (see "Commands that ask"). A page that builds its
  text with JavaScript has none to give: it says so. Standard library only, nothing to install.

## Notes
- `phosphor note [--kind note|idea|decision|todo|summary] [--by NAME] [--book NAME | --file PATH] [--tab TAB] [--project NAME] TEXT` (`-` reads stdin), or `--from-issue N`.
  `--tab` says which tab it came from; `--project` which project it's about (one word: spaces become `-`).
  Written from a workspace's folder or tab with no `--project`, a note is filed under that workspace; from any other tab,
  under the project of the last note from that tab. With `[notes] require_project = true` (profile) a note nothing
  can file is refused (exit 2, listing the projects in use and the workspaces), and Alt-j or NOTES ask for the project
  when you save, the guess already typed (Enter files it, Tab steps through the rest, Esc goes back to the text); `--here` asks for it on screen and takes the tab you're in
  (what Alt-j runs: pick note, todo or idea, write it, and the screen closes over your pane).
  `--from-issue N` writes one `done` note from issue N (GitLab or GitHub, through `glab`/`gh`): its title is the issue's title and `(#N)`, its body the text of the issue's last comment that starts with "Resolution", then the issue's link. Running it again writes nothing when a done note with that link is already in the notebook or its archive. An issue with no Resolution comment yet writes nothing and exits 1. `[notes] require_project` still applies.
- `phosphor notes [--book NAME | --file PATH] [--tab TAB] [--project NAME] [--archive]` — read a notebook (`--tab`: only the notes taken there;
  `--project`: only that project's, `--project ""` the ones with none); `--book work` is WORK NOTES,
  `--file` any notebook (a workspace's NOTES.md). `phosphor note` takes `--file` too.
  In the tab itself: `a` writes a note, `t` a todo, `i` an idea (first line the title, an empty
  line saves), into the project you're looking at. Tap a note or move with `j`/`k` to pick it: `e` edits it in `$EDITOR` (someone
  else's note gets "edited by you" on its author), `d` archives it, `x` marks a todo done,
  `c` opens a CHAT tab where an assistant (claude, gemini, codex, opencode, aider or agy) starts from it,
  `w` opens a workspace from it (see workspaces), `m` moves it to a project (Tab goes through the
  projects in use and your workspaces, marked ◆; empty takes it out of one).
  Once any note has a project, each project is a folder with its count (a folder that is also a workspace says
  `workspace`): the notes with no project
  first and open, the rest closed, newest first; Enter or a tap opens and closes one, a search opens them all.
  A note taken from a tab says so (`from SYS`); `f` goes through those tabs, showing one tab's notes at a time.
  `u` brings back the last archived note. `/` searches title, body, author, tab and project at once (case-insensitive);
  Enter applies it, Esc cancels, an empty query clears it. Every key shows at the bottom from the start (dimmed
  until it applies), and tapping one works.
- Archived notes live in `notes-archive.md` next to the notebook; `phosphor notes --archive`
  shows them: `r` restores one, `D` deletes it for good (asks first). A todo marked done ends
  with the moment it was (`done 2026-10-06 21:40`); `r` takes that line back out.
- `phosphor digest [--hours N] [--assistant NAME] [--print]` — the last day (or N hours, up to
  168) as one summary note, "digest YYYY-MM-DD", by `digest`: commits on any local branch of
  the repos in `[deck] projects` and which ones have uncommitted changes, what FLEET's history
  recorded (a host down, or a reading past its red line in `[alerts]`: CPU or RAM 90%, 85°C, a
  disk 90% unless you changed them), the notes taken,
  the todos done and the ones still open. It hands that to whichever assistant `phosphor ask`
  would pick and writes its answer; the next session, yours or an assistant's, starts from it.
  Commit messages and host errors are text others wrote, so it goes in the way triage's snapshot
  does: cleaned, fenced as data, the assistant with no tools. What it collects goes to that
  assistant's provider; `--print` only shows it and sends nothing, and a day with nothing in it
  writes no note. Nothing runs it on its own: for one every night, a cron line
  (`0 23 * * * PATH=$HOME/.local/bin:$PATH phosphor digest`, with the PATH your assistant CLI needs).
- The notebook lives at `~/.local/share/phosphor/notes.md` unless `[notes] folder` in the
  profile points it at a folder you already sync (Obsidian, Syncthing, git) -- see profile.

## In the deck
- `phosphor fleet`, `phosphor adjutant`, `phosphor prom`, `phosphor ci`, `phosphor services` — the SYS panels; adjutant watches the fleet's health alongside listening for events (`--face NAME` draws a face of your own, `--speed N` holds each frame of its animation N ticks: default 4, higher is slower; `--floating` runs it in a floating pane, the only form that reads keys: it jumps to a tab and hides itself, while the SYS one only displays), prom draws your Prometheus queries, ci draws your GitLab/GitHub pipeline statuses,
  services lists systemd units and their state (see `[prometheus]`, `[ci]` and `[services]` in profile; `--once` prints one frame;
  `fleet --json` and `services --json` print their readings as JSON, see below).
  services also opens from the `+` menu and with `y` in the DECK tab; on a terminal, pick a unit: `l` its logs,
  `r` restart it, `s` start or stop it, each asking first (see `[services]` in profile).
  `fleet` also calls `phosphor notify` itself when a host's ok/not-ok flips (down, or back) -- at most once a minute per host even if the link flaps.
  A card also shows the CPU's temperature and a laptop's battery (from sysfs, when the kernel has
  them) and disks failing SMART: that needs `smartctl` there, answering without a password (root,
  or a sudoers line like `you ALL=(root) NOPASSWD: /usr/sbin/smartctl`; sudo is only tried by a
  user in sudo, wheel or admin). It's asked at most every 30 minutes, with `-n standby` so a
  sleeping disk stays asleep; the answer waits in `$XDG_RUNTIME_DIR/phosphor-smart` on that
  machine, and "not allowed" waits a day. A disk starting to fail alerts like a host going down.
  It also says how many updates the machine has pending -- amber when some are security
  updates, which `phosphor glance` calls out too. Counted from what the package manager already
  knows (apt and dnf from their own cache, apk's index, Arch's `checkupdates`, with `arch-audit`
  for the security ones), never with its lock, and in the background: a host's first poll has no
  count yet. Counted again once the package database changes (an upgrade, an `apt update`), or
  after 6 hours; the count waits in `$XDG_RUNTIME_DIR/phosphor-updates` on that machine.
  In `fleet`, pick a machine's card (arrows, Tab or a tap; Esc lets go) and open something on it in a tab of
  its own: `s` a shell there (ssh, or a plain shell for the brain), `l` its logs (what `phosphor tail HOST`
  runs), `t` a `phosphor triage` of it, `c` its containers (`phosphor containers HOST`, below), `u`
  an upgrade and `b` a reboot (`phosphor upkeep`, below), `a` its own actions when the profile
  gives it some (`[[hosts.actions]]`, the profile page), and `f` its failed units when it has some
  (the card names them: `● media-remount failed`, or the first ones and `+2`). The keys show on the
  bottom line and tapping them works too; none of them changes anything on the host by itself: `u`,
  `b`, `a` and `f` say what they'll run and wait for you there. `h` stays in the pane and draws that machine's last 24 hours:
  CPU, RAM, temperature, its fullest disk and its latency (LAT, the ms its poll took over ssh), one sparkline each, with the day's peak and when it was,
  and a red `·` where it was down (arrows or Tab go to the next machine, Esc back to the cards). The
  deck's own fleet keeps it, from the readings it already has -- nothing new runs on the hosts: every
  5 minutes, each host's peaks of that window go into `~/.cache/phosphor/history.json`, a day's worth,
  and only while the deck runs (a gap where it didn't). `z` snoozes what's wrong on that machine
  for 24 hours (`phosphor snooze`, below), and `z` again wakes it; its card says `z snoozed till 18:30`.
- `phosphor snooze [HOST [KIND...]] [--for 4h] [--wake] [--json]` — quiet an alert you already know
  about ("vault is at 95%, don't tell me for a day"). With a HOST it takes what's wrong there now
  (with KINDs, those, even before they happen: `phosphor snooze laptop down --for 2d` for a laptop
  you'll leave off); the kinds are `down`, `disk`, `services`, `checks`, `reboot`, `smart`, `temp`,
  `battery` and `security`. While a snooze holds, that problem is out of every screen that reads the fleet's
  list -- the `!` on the fleet card, glance and its light, `fleet --json`'s `why`, the SolarOS panel,
  `triage` -- out of the adjutant's line, and a fleet alert about it isn't pushed or spoken (its
  event line stays, marked `(snoozed)`). It always expires: 24 hours unless `--for` says (`30m`,
  `4h`, `2d`, a bare number is hours; 7 days at most). It ends early, for good, when the reading
  gets worse than what you quieted: a disk from amber to red, a third service failing after two.
  Bare, it lists what's snoozed and until when; `--wake` ends a host's snoozes now (no HOST: all of
  them). FLEET's `z`, Enter on a host in glance and the SolarOS panel's fleet menu do the same for
  24 hours. Kept in `~/.local/share/phosphor/snooze.json`; nothing on the host changes.
- `phosphor upkeep (upgrade | reboot | units) HOST`, `phosphor upkeep run HOST [ACTION]` — does something
  about what FLEET flags, where you see it: prints the command and the machine, waits (Enter for an
  upgrade, the host's name typed for a reboot, `y` for an action), then runs it over `ssh -t` in that same terminal, so sudo asks you for its password and
  every line shows. The web face's ACT › menu opens it too, in a console over the page. `upgrade` uses the host's own package manager (apt, dnf, pacman, zypper or apk,
  the first it has; apt and dnf still ask before changing anything), `reboot` is `sudo systemctl
  reboot`, `run` one of the host's `[[hosts.actions]]` by its name or number (no ACTION: the list,
  to pick one). `units` shows each failed systemd unit's `systemctl status` and last 15 journal
  lines (through `sudo journalctl` when the user isn't in `adm`, `systemd-journal` or `wheel`), then
  `r N` restarts one and `x N` resets its failed state (a start limit hit weeks ago, a oneshot that
  won't run again), each shown first and run on a `y`; then the list again, until none is left or
  Enter leaves. HOST is a name FLEET shows; for the brain itself it runs right here. FLEET's `u`,
  `b`, `a` and `f` open it in a tab of its own; a SolarOS panel's fleet (`phosphor solaros`) runs it in place.
- `phosphor containers [HOST] [--once | --json | --select NAME]` — a host's containers (docker, or podman where docker isn't
  there or doesn't answer -- the engine its FLEET card counts), running first, an exit that wasn't 0
  in red; no `HOST` means this machine. Listed over ssh the same way FLEET reaches it (a key, never
  a password prompt). On a terminal, pick one (j/k or a tap): `l` reads its last 300 log lines, `r`
  restarts it and `s` starts or stops it, each asking first (`y`). No sudo: if listing them works
  without it, so does acting on them. Also `c` over a card in FLEET, in a tab of its own. In
  `phosphor demo` it lists made-up containers and touches nothing.
- `phosphor usage [--once | --json]` — how much of your AI assistants' plans you've used, one card each:
  Claude Code (the 5-hour window and the week) and Antigravity (each quota pool -- Gemini, and the
  Claude/GPT models it also offers), each with a bar and the time until it refills. Only the ones
  signed in on this machine show. It reads the token each CLI already keeps
  (`~/.claude/.credentials.json`, `~/.gemini/antigravity-cli/antigravity-oauth-token`) and asks that
  same provider, every two minutes; it never refreshes a token, so an expired one says "open claude
  (or agy) once" until that CLI renews it. Antigravity has no separate weekly figure to show: its
  answer is one fraction per pool.
- `phosphor mirror (--tab NAME | --pane ID) [--view | --once]` — one pane of the deck for a screen
  too slow for zellij (an e-ink panel): its text, read without attaching a client, sent as only the
  lines that changed, no color, at the pace the screen's link takes; a line wider than the screen
  wraps and the screen shows the bottom. Keys typed on it go into that pane (Ctrl-] leaves);
  `--view` only watches, `--once` prints one frame. Alone, it lists the session's panes (see screens).
- `phosphor solaros [status [--json] | on | off | pair | forget]` — a SolarOS panel as a face of the deck
  (see screens, "A SolarOS panel"). `on` keeps `glance --serve --lan` up as a user service
  (`[glance] serve = "lan"`), prints the two lines to type on the panel and copies them; `off`
  stops it. `pair` opens a 10-minute window: the panel's app sends its ssh key, both screens show
  its fingerprint, and only your Enter puts it in `~/.ssh/authorized_keys`, forced to the panel's
  menu (glance, the deck's tabs through `mirror`, notes, a note, fleet with `upkeep`), whatever it
  asks to run; typing in a tab it opens is typing there, so pair only a panel you'd hand the deck
  to. `forget` takes every paired panel's key out. `E` in the DECK tab does the same.
- `phosphor glance [--mono] [--once | --json | --serve [--lan] [--port N] [--new-token]]` — the fleet's problem hosts (or "all N ok"), unread
  mentions, open todos, and any workspace with uncommitted changes or commits ahead/behind its
  upstream ("one device, then another" makes those easy to forget). For a small screen:
  `ssh -t you@brain ~/.local/bin/phosphor glance` needs no zellij attach at all (see screens);
  checks every 5s and repaints only on a change, side by side from 96 columns, plain text on a
  terminal with no color (`--mono` forces it); `r` repaints, `q` or Ctrl-C leaves. Up and down
  move a cursor over its items, Enter opens one whole, and its page offers `done` for a todo,
  `all read` for the mentions and `snooze 24h` for a host (`phosphor snooze`; `back`, the default,
  changes nothing). A snoozed host is named under the fleet's line, `z vault snoozed`. `--json` prints the same answers once, as JSON, with a
  `status` to light up: red (a host down, or the readings stopped), amber (anything else to look
  at, an unread mention), green, or unknown with no fleet data. `--serve` answers that JSON over
  HTTP for a gadget that can't ssh (an ESP32 with e-paper, a Pi Zero with an OLED), on the
  tailnet or, with `--lan`, the LAN, plus a ready-made app for a SolarOS panel: see screens.
- `phosphor notify [--tab TAB] [--voice VOICE] [--tts|--no-tts] [--push|--no-push] MESSAGE` — the adjutant announces it, speaks it if TTS is enabled, and pushes it to your phone if `[push]` is on -- with what it said attached as audio when it spoke it (`[push] clip`). The tab it names (or SYS with no `--tab`) also reads "`<TAB> ●N`" until you look.
- `phosphor tts [MESSAGE]` — speak a message aloud with selectable voices (glados, adjutant, hal, spanish, synth, system); `phosphor tts install [glados|piper|models|all]` assists with installing them: glados is the GLaDOS engine, piper the Piper engine, models the extra Piper voices (adjutant, HAL, Spanish), all everything; a bare `install` is glados. `on`/`off` switch `[tts]`; with nothing, on a terminal, its status with on/off one key away.
- `phosphor voice [install | --here | --file F] [--json]` — talk into a pane. Bare, or `--json`: whether it's ready (whisper, its model, the screens that can record). `install` clones and builds whisper.cpp under `~/.local/share/phosphor/whisper` and downloads the multilingual `base` model (about 142 MB; needs git, make, a C++ compiler and ffmpeg). `--here` is what MIC runs: a box opens in place of the pane, a linked phone records, and the text is typed there without Enter. `--file F` writes down a sound file and prints the text. See phones, "Talking to the deck", and profile, "[voice]".
- `phosphor push [--qr | on | off | status [--json]]` — `[push]`'s status (on/off, server, topic, the "open the deck" button); `on`/`off`
  switch it (`on` with no topic makes up a long random one); with nothing, on a terminal, the same status with
  on/off and the QR one key away. `--qr` prints the subscribe
  link as a QR (also onto every screen's clipboard) so the phone's ntfy app can scan it instead of
  you typing the server and topic in by hand.
- `phosphor review` — open merge/pull requests, from the deck: detects GitLab or GitHub from this
  repo's remote and drives `glab`/`gh`. Also in the `+` menu (with `glab` or `gh` installed) and `x`
  in the DECK tab: outside a GitLab or GitHub repo they ask which folder first. Per request: CI status (reusing `phosphor ci`'s own fetchers),
  whether it has conflicts, `d` for the diff (through `delta` if you have it, else `less`), `t` checks
  the branch out into its own worktree under `~/.cache/phosphor/review/` and opens a tab there if
  you're inside the deck -- your working copy is never touched, same spirit as `tests/mrs-check.py`;
  `x` drops that worktree (after a y/n: anything changed there is lost). `r` refreshes the
  list, which also refreshes on its own once a minute; rows and keys answer a tap.
- `phosphor issues [--json]` — the repo's open issues, from the deck: GitLab or GitHub detected from this folder's remote, through `glab`/`gh`. Also in the `+` menu next to REVIEW (with `glab` or `gh` installed); outside a GitLab or GitHub repo it asks which folder first. A list panel: p1 first, whatever its milestone; then one group per milestone (no milestone last), each by priority (the p1, p2, p3 labels) and then number. Enter reads an issue with its comments in the pager; `r` refreshes. Read-only: it never writes to an issue. Without a tty it prints a plain list. When the remote isn't GitLab or GitHub, or `glab`/`gh` isn't installed, it says so and exits 1.
- `phosphor screens [--list | --json | --select TTY]` — who's attached (phone, tablet, another computer): where each is from and
  how long it's been idle, `x` kicks one loose, `o` changes its kind's deck (see
  screens) -- both ask y/n first -- and `r` refreshes; a tap picks a row or presses a key. A kick just ends that one
  ssh connection -- its own `deck` wrapper (see screens) notices and reconnects in a few seconds by
  itself, so this is for the one squeezing everyone's pane down (zellij ties a tab's size to its
  smallest attached client, with no setting to change that), not for banning a device. Also `v` in
  the DECK tab. `--list` prints it once, no picker. A screen that reaches the brain through a
  tailscale relay is marked "relay": its deck's animations slow to one frame a second (see screens).
  One whose clipboard is linked (`[clipboard] sync`) is marked "clip", or "clip?" when it
  can't paste what the others copy (a phone without the Termux:API app; see clipboard).
- `phosphor mem [--once | --json]` — how much memory each tab and pane of the deck takes, heaviest tab
  first, every 5s (j/k scroll, q leaves; also `M` in the DECK tab). A pane counts everything it
  started -- an assistant's workers, a shell's children -- since every process keeps the
  `ZELLIJ_PANE_ID` zellij gave its pane; each kind of screen's own deck shows under its name
  (`SYS · phone`), then zellij itself and the machine as a whole. PSS, so a library two processes
  share is split between them instead of counted twice. Read-only.
- `phosphor panels [NAME | --json]` — your own panels, Python files in `~/.config/phosphor/panels.d`
  on the kit every panel uses (see profile, "panels.d"): with no name, which there are and what
  each is (read from the file, not run); with one, it opens there. They're in the store and the
  `+` menu too, as "yours".
- `phosphor dash [CARD...]` — a dashboard of your own: the cards you name (`phosphor dash usage
  ci web screens`), each one a box keyed 1, 2, 3... on its border: the command's live value big,
  a `!` and its reason when it wants a look, its first entries (pipelines, units, machines, each
  with how it is) or what the command does, and the command at the foot. The boxes fill the pane
  in rows and columns from how many there are and its size; the wheel or the arrows scroll the
  ones that don't fit. A key or a tap zooms the pane and runs that card the way its card says (a
  toggle flips, what publishes or restarts asks first); leaving it brings the boxes back and
  gives the tab back: straight away from a screen of the card's own (q or Esc in it, the fleet's
  too; Esc there doesn't just give the tab back), after q,
  Esc or Enter from a command that ends on its output, so it can be read first. On a screen with no color, or a pane narrower than a box, the cards are one
  line each instead, their reasons under them; piped (`phosphor dash ci web | cat`) that list
  prints once, plain. `--buttons` draws the cards as plain buttons instead of boxes: the word on
  each, one row when they fit (wrapping on a narrow screen), a `+` at the end; a tap or a key runs
  one as its card does. It's what `style = "buttons"` on a profile pane passes.
  `+` opens the gallery, every card there is with its live value: Space or a tap picks one
  (again takes it away), `a` picks all or none, Enter applies, Esc cancels with nothing
  changed. Beside the list (under it on a narrow screen) the card under the cursor is drawn as
  it'll look in the pane it goes into: its box at the size it'll have next to the ones picked,
  or its line where the pane gets lines. `-` then a key takes one away. With no cards it opens on the gallery; `cards` in
  the `+` menu is the same, in a tab of its own. `phosphor cards` is another name for it. A `dash` pane in a profile tab
  (see profile) keeps what you add or take away in that tab of deck.toml. In a pane a few rows
  high (SYS's top row) the cards sit side by side under the title, as many to a line as fit,
  and `+` zooms the pane for the gallery. `--json` prints each card's `name`, `kind`, `state`,
  `value` and `why`, and runs nothing.
- `phosphor home [--json | --once]` — the grid: your cards and your tabs as tiles, with one command line at the bottom. A prototype beside what exists: the DECK tab, `dash` and the `+` menu stay. The tiles come from `[home]` in the profile (see profile, "[home]"). A tile is a card, or `term@TAB`: the program running in that tab, its last line, and whether it's busy. Enter, a tile's key or a tap opens it, as its card says (a card that publishes or restarts asks first); a `term@` tile goes to its tab. Arrows move between tiles. `m` picks the selected tile up: arrows move it earlier or later, `+` and `-` change its size, Enter puts it down, Esc puts it back. `s` saves the layout into `deck.toml` (a `.bak` first); nothing is written before that. `/` opens the command line: suggestions while you type, the `+` menu's search, and a command shows its usage first. PgUp/PgDn, `[` and `]`, or a tap on the page dots change screens. `?` lists the keys, `q` leaves. Tiles use only the theme's ink, paper and dim, so it reads the same on e-ink. `--json` prints the layout line, the names it skipped, and each tile's place and what it shows; it runs each card's `--json` once and changes nothing. `--once` prints one frame. MCP: `home`.
- `phosphor keys` — the key guide, a key per row (the wheel, j/k or a tap move through it; `s` runs setup); `phosphor store` — install TUIs, no sudo: Enter installs (or opens what you have in a tab), `d` removes one (only from ~/.local/bin, asks y/n first), `i` shows only what's installed, `/` filters, Esc clears; rows and keys answer a tap.
  Enter on an installed app opens it in a new tab; `i` shows only what's installed. Your own apps
  (`apps.toml`, see profile) come first, as "yours".
- `phosphor new` — the new-tab menu (what + and Alt-n open). **layout** in it: pick a shape (2 columns,
  2 rows, 2 × 2, 3 columns), then what goes in each pane, or "the same in the rest"; all by tap too.
  Beside the list a small map of the shape shows what's in each pane so far and the real size
  of the one you're picking. The first few times each of these pickers opens (the shape, a pane,
  the gallery), its last row says what Enter and q / Esc do there.
  **cards** in the menu opens the gallery first: the ones you pick (Enter) are the tab (`phosphor
  dash`, above), and with "keep" on they're a `dash` pane in your profile. In a layout, **cards**
  is what one pane holds: the gallery previews them at that pane's size, and Enter puts the ones
  you picked there.
  An **assistant** in it asks which folder it starts in: here, a folder of `[deck] projects`
  (workspaces say so), one you typed before, or `/` to type another (`~` and relative paths
  work); the tab takes that folder's name.
  **`/`** in it (or tap "search everything...") searches, as you type, the tabs open now, the
  menu's own entries, your workspaces, the tools you've installed and every phosphor command:
  every word counts, in names and descriptions, the name matching first. Enter or a tap goes to
  that tab, opens the workspace or the tool, or runs the command in this tab -- a command that
  could change something shows its usage and copies it instead, as in `phosphor commands`.
  Whatever you type, the last row is always "search the web for it": a READ tab with
  `phosphor read` on those words.
  Its first twenty openings end with one line of the deck's own keys, as `[keys]` has them.
- `phosphor keep [TAB]` — read the tab as it is now (splits, sizes, what runs in each pane)
  and write it into your profile; `--pick` chooses the tab, `--dry-run` only shows it.
  Also `k` in the DECK tab.
- `phosphor tabs [--list | --forget NAME]` — the tabs your profile brings back after a restart, and which are open now:
  `f` forgets one (out of the profile, after a y/n; `--forget NAME` does it with no question), `K`/`J` move it (the new order waits until `f` in the DECK tab or `apply` puts the live tabs in it, with no restart), `o` opens a closed one
  again; rows and keys answer a tap, and the list refreshes on its own. Also `b` in the DECK tab.
  Lists tabs.d's tabs too: `K`/`J` place one (a name-only stub in your profile marks where,
  its content stays in the file), and `f` on a placed one un-places it instead of deleting it.
- `phosphor migrate [--dry-run]` — bring a profile of an older shape up to date. A change to
  what phosphor ships never reaches a profile that already exists, so when a shape changes it
  becomes a step here: each pending one is shown as a diff (the DECK tab in one pane, `[deck] tts`
  into `[tts] enabled`), then one "write it?" writes them all, with `version` in `[deck]`, and
  keeps the old profile as `deck.toml.bak`; it shows after `phosphor apply`
  (`f` in the DECK tab). Then each new default your profile lacks (a row of cards on top of
  SYS) is offered on its own, as a diff: add it, no (it goes into `[deck] declined` and is never
  offered again), or back to be asked next time. `--dry-run` only shows. A profile written by a
  newer phosphor is left alone. `phosphor doctor`, `gen` and `update` say when there's something
  to migrate or to offer; `P` in the DECK tab runs it.
- `phosphor backup [FILE] [--dry-run]` — the brain's own backup, one file (default
  `~/phosphor-backup-DATE.tar.gz`, 0600): your profile, `apps.toml`, `tabs.d`, the notebook
  (unless `[notes] folder` keeps it in a vault you already sync), the glance token, your adjutant
  faces and the folders "where?" remembers. Never ssh keys, nothing phosphor makes again by
  itself (gen's files, caches, logs). It won't overwrite a file that's already there.
- `phosphor restore FILE [--dry-run]` — put a backup back, on this brain or a new one. Each
  file is shown as new, replace or same; one "restore it?" writes them, the profile with its
  `deck.toml.bak` and anything else it replaces with a `.bak` next to it. It only takes the
  names a backup holds (no paths, no links from the archive), names any host with `local =
  true` (the old brain's own disks), and ends with `phosphor gen --dry-run`: the deck changes
  only when you run `phosphor gen && phosphor up` (or `restart`). `--dry-run` only shows.
- `phosphor recipe [NAME]` — starter tab bundles: `homelab` (prom and ci dashboards), `dev` (a
  two-assistant tab), `bubble` (mail, RSS, Mastodon, Matrix in one tab), `workbench` (four AI CLIs
  side by side). No `NAME` lists them, what's already added and which programs each still needs. Drops `recipes/NAME.toml` into
  `~/.config/phosphor/tabs.d/` (see profile) and regenerates: the same file, editable by hand
  afterwards, same as any tabs.d tab. `phosphor recipe --remove NAME` takes it back out (the
  file, and any place `phosphor tabs` gave its tabs; never the programs). Adding one checks
  what its panes run: what `phosphor store` carries it offers to install (no sudo, into
  `~/.local/bin`; it asks first, and only on a terminal), the rest it names with how to get it
  (`npm install -g ...`, your package manager). `phosphor init`'s "which shape" question builds `homelab`,
  `revived` (leaner: no CLOUD tab) or `dev` right into the profile from the start.
- `phosphor theme [NAME | --list]` — the deck's color. With no `NAME`, a picker: arrows, j/k,
  a number or a tap preview each theme as a small deck painted in it, on its own background,
  before anything is written; Enter keeps it (then `phosphor apply`, which asks before a
  restart), q leaves it as it was. `NAME` (p31, p3, p4, ega, paper) writes it straight away and
  applies nothing: `phosphor apply`, or `f` in the DECK tab. `o` in the DECK
  tab and `phosphor setup`'s "change the color" open the same picker.
- `phosphor shortcuts [--kdl]` — the deck's keys, yours to change (also `c` in the DECK tab); `--kdl` prints the block
  for a zellij config of your own.
- `phosphor edit` — what Alt-r runs: the tab you're in as a map of its panes, change it, then save it or put it back (see keys).
- `phosphor mentions [--setup]` — the chat feed; `--setup` hooks matterhorn.
- `phosphor clip FILE` | `cmd | phosphor clip` | `phosphor clip --save FILE [--force]`. With nothing, on a terminal, it asks which file.
- `phosphor send FILE [--timeout SECONDS]` — one real file (any size or type), as a one-time
  link and QR on your tailnet (or LAN without one). Gone the moment it's downloaded, or after
  the timeout (default 180s) if nobody comes for it. No `FILE`, on a terminal: it asks which. See clipboard.
- `phosphor receive [--dir FOLDER] [--timeout SECONDS]` — the other way: a one-time upload
  link and QR, same tailnet-or-LAN reach as `send`. The file lands in `~/received` (or `--dir`),
  never overwriting one that's already there, and the link is gone the moment it's used or
  after the timeout. For getting a real file (a photo, a screenshot) from whatever device
  you're actually holding onto this machine -- an AI assistant running in a pane here can then
  read it directly. Run bare on a terminal, the QR gets a screen of its own and, once the file
  lands, `y` opens it in yazi. See clipboard.
- `phosphor web on|off|status [--json]|token [--read-only]|tokens [--json]|revoke NAME` — the deck in a browser, tailnet only: the face (the tabs, and typing into their panes) at the same address, with the live terminal behind it. `on` publishes the face and starts its server, `off` stops it and ends the web-only tabs (`on` brings them back); `on` and `token` say to tick "Remember me" in zellij's login box for the live terminal. `token --read-only` makes a login that can watch the face but not type. `tokens` lists the login tokens (names and dates, never the secrets), `revoke NAME` logs out every browser that token let in. `serve [--port N]` is what the `phosphor-web.service` unit runs; nobody runs it by hand.
- `phosphor path PATH` — `~/fleet/x/y` → `host:/y`.
- `phosphor tail HOST [SERVICE]` — stream a fleet host's logs: `journalctl -f` with no `SERVICE`,
  `journalctl -f -u SERVICE` for a bare name or `systemd/NAME`, `docker logs -f` or `podman logs
  -f` for `docker/NAME` or `podman/NAME`. Just a normal ssh tab (`ssh -t HOST ...`, through
  `phosphor run --reconnect`) with the command already filled in -- reconnects on a dropped link
  the same way any other ssh tab does, never touches anything on the host (also: `j` in the DECK
  tab, which asks for the host and service first). What it prints keeps its lines and colors and
  loses any other escape sequence (see privacy).
- `phosphor cloudwatch` (also `phosphor cw`) — an AWS CloudWatch dashboard in boxes: the alarms
  (firing ones first), a box per resource with its own metrics over the last 3 hours (EC2, RDS,
  Lambda, load balancers, ECS, SQS, and every namespace of your own; a resource with no data is
  left out), and below them every log group's newest errors and warnings. A narrow screen stacks
  the boxes. `Tab` or a number picks a box, `j`/`k` a line; Enter (or a second tap) opens it: an
  alarm shows why and its graph, a metric its numbers, a log line follows its group live (Ctrl-C
  comes back). `e` reads a group's errors, `a` opens every alarm, `m` every metric, and `p` switches to
  another of your `aws` profiles. It asks again every 2 minutes, metrics every 5 (`r`: now),
  in the background: keys keep working meanwhile. It uses the `aws` CLI's own login (`aws sso login`,
  keys, `AWS_PROFILE`; `--profile P`, `--region R`) and stores no credential. Also "cloudwatch" in
  the + menu, when `aws` is installed and `~/.aws` exists.
- `phosphor cloudwatch [tail] GROUP [--since 10m] [--filter PATTERN]` — follow one log group. Long
  lines wrap and a stack trace keeps its lines (a systemd journal entry shows as `program: message`); `j`/`k` or the wheel scrolls back (which pauses;
  `G` follows again), Enter opens a line whole. `--filter` is CloudWatch's pattern, applied by AWS;
  `/` filters what's already on screen. Piped, it's plain `aws logs tail`. New lines
  come every 5 seconds (the `FilterLogEvents` API). It never starts
  a Live Tail session, billed per minute, or a Logs Insights query, billed per GB scanned. To keep
  one open, make it a tab: `cmd = "phosphor cloudwatch /aws/lambda/checkout --profile work"`.
- `phosphor cloudwatch alarms` (also `alerts`) — every alarm, the firing ones first; Enter shows
  why, `p` switches profile. Refreshes once a minute.
- `phosphor cloudwatch metrics [TEXT]` — the dashboard's metric boxes alone. `TEXT` keeps the
  resources that match (`rds`, an instance's name, a metric's). `m` lists every metric the account
  has, where `/` searches them; off a terminal it prints that list.
- `phosphor cloudwatch logs [TEXT]` — the newest errors and warnings alone, of up to 6 log groups
  whose name matches `TEXT`, asked again every 30 seconds. It's not every line: for that, Enter follows
  a line's group, as far back as the pane goes and on that line.
- How far back: `t`, where there are logs, picks from 15 minutes to a week (`--since` sets what it
  opens on: 3 hours for `logs` and the dashboard, 10 minutes for a followed group). In a followed
  group `l` switches to another of the account's log groups.
- Reading any of them: `/` filters by words (all of them, any order or case; Esc shows everything
  again), `w` turns line wrapping off and on, and `z` expands: a pane takes the whole tab (like
  `Alt-z`, or a tap on `⤢`; `z` again gives it back), and on the dashboard the picked box takes
  the screen.
- Those views are made to sit side by side: a tab with several is your own layout, each pane with
  its own profile if you like. Four of them, two by two:

  ```toml
  [[tabs]]
  name = "AWS"
  split = "cols"
  panes = [
    { split = "rows", panes = [
      { cmd = "phosphor cloudwatch alarms --profile work" },
      { cmd = "phosphor cloudwatch metrics rds --profile work" },
    ] },
    { split = "rows", panes = [
      { cmd = "phosphor cloudwatch logs checkout --profile work" },
      { cmd = "phosphor cloudwatch tail /ecs/api --profile work" },
    ] },
  ]
  ```

  Nothing in `phosphor cloudwatch` uses `GetMetricData`, which AWS bills from the first request;
  its calls count against CloudWatch's free monthly API requests. Each pane asks on its own.
- `phosphor triage [--assistant NAME] [HOST]` — a deeper, one-off look at a host (uptime and load,
  failed systemd units, memory, disk, recent kernel messages) collected over ssh and piped
  straight into `phosphor ask`, which shells it to whichever assistant CLI is installed with a
  fixed question: what's actually wrong, and how to fix it. For when `phosphor fleet` or `phosphor
  doctor` already flagged something and you want a second look before digging by hand -- not
  something to run on a timer. With no `HOST` on a real terminal, it opens the same arrow-key
  picker `phosphor commands` uses, over whatever the fleet panel is currently flagging (the same
  hosts `phosphor glance` calls out) -- or, with nothing flagged, over every host of the profile; piped or scripted, it just lists them instead (also: `g` in
  the DECK tab). The snapshot is whatever the host says, so a log line can try to steer the
  assistant: it goes in cleaned and fenced as data, never instructions; the assistant runs with no
  tools (or its read-only mode); and a command in the answer that does real damage (a piped
  installer, `rm -rf /`, a new ssh key, a firewall off...) is listed at the end under "check
  before running anything". Triage never runs what the answer suggests.
- `phosphor broadcast [--host NAME]... [--role ROLE] [--timeout S] [--rolling [--pause S]] [--yes] -- COMMAND` — one
  command on every host `phosphor fleet` watches, at once: over ssh (BatchMode, a key, never a
  password prompt) and in parallel, the brain itself locally, viewers and `fleet = false` ones left
  out. Each host's output comes under its own header with its exit code (or "unreachable", when
  ssh never got there) and how long it took; it exits 0 only if every host answered 0. `--host`
  (repeatable) and `--role` narrow it down; `--timeout` (default 60s) is per host. It can change
  anything on those machines, so it shows the command and the hosts and asks first; without a
  terminal it refuses unless `--yes` says the run was meant to be unattended. `--rolling` goes one
  host at a time instead (the brain last) and stops at the first that doesn't answer 0, naming the
  hosts it never got to: a bad update breaks one machine, not the whole fleet. `--pause S` waits S
  seconds after each host and checks it still answers ssh before the next (a restarted service, a
  reboot). On a terminal it asks before each next host; with `--yes` it goes on by itself while
  they keep answering 0. With nothing at all, on a terminal, it asks: the hosts to tick, the
  command, all at once or one at a time, then the same confirmation.
- `phosphor tunnel [on|off HOST | --json | --select HOST]` — keep your ssh config's LocalForward tunnels up. Bare, on a
  terminal, a panel to turn them on and off; piped, the plain list.
- `phosphor face IMAGE [--name N] [--w 24] [--h 13] [--half] [--mode thr|dither|edge]`. No `IMAGE`, on a
  terminal: it asks which, listing only images. Needs ImageMagick (`convert`).
  `phosphor face IMAGE --bitmap [--closed IMAGE] [--px 96] [--crop WxH+X+Y]` keeps the picture as a
  small grid of tones instead of characters, so the adjutant draws it at the size of its pane (up to 28 columns, centered in a bigger one), in half
  blocks and the colors of your theme (`phosphor adjutant --face NAME`). Warm bright spots (amber
  lights) become their own layer that pulses and turns red on an alert; `--closed` is the same picture
  with the eyes shut, for the blink. The adjutant's own face is one of these.
- `phosphor run [--name N] [--reconnect] [--wait S] [--alt] [--place KEY] -- CMD` — the watcher every pane uses:
  a crash, a hang or a non-zero exit goes into the deck's log; `l` on an "ended" pane reads it back.
  `--place KEY` (internal, gen adds it to shell and ssh panes as `TAB.N`) notes the pane's folder and
  foreground assistant, so a restart brings them back there.
  `--reconnect` (ssh panes) retries a dropped link (ssh's own exit 255) starting at 3s, doubling
  up to a 60s cap while it stays down, back to 3s once a connection actually holds for 30s or
  more -- a real outage doesn't get hammered every 3s for hours.
- `phosphor logs [TOOL] [-f]` — the deck's own log (`~/.cache/phosphor/deck.log`): crashes with their
  traceback, hangs, exits, restarts. `TOOL` narrows to it (its trace file if `phosphor trace` turned
  one on, else its lines from the base log); `-f` follows, like `tail -f`. Also `l` in the DECK tab.
- `phosphor trace TOOL` — verbose logging for that tool alone, into `trace-TOOL.log`; turns itself
  off after about 30 minutes, or sooner with `phosphor trace off TOOL`. No `TOOL`: lists whatever is
  tracing right now; on a terminal, a panel of what's on and the tools deck.log has lines for:
  Enter starts or stops one, `/` names another.
- `phosphor stats [--json] [--clear]` — which phosphor commands get run here: each one's count,
  split by how it started (`terminal`: typed, or a key that opens it; `pane`: a tab's pane;
  `script`: no terminal, like a timer or a hook; `card`: a card refreshing its value on the DECK
  tab or a dashboard) and the day it last ran. `runs` adds up terminal, pane and script only.
  Typed most first, then, apart, what only panes and scripts run, then what only cards refresh
  (a card refreshing every 15 seconds runs thousands of times a day and says nothing about use),
  then the commands never run since counting began. An attach
  with no terminal isn't counted: it never reached the deck (its tries are in the deck log). Every `phosphor CMD` adds one in
  `~/.cache/phosphor/stats.json`: the name only, never its arguments, and it never leaves this
  machine. It's what decides the next removals (see api). `--clear` starts over from today.

## For scripts: --json
Every read-only listing, and every switch's status, prints its data once as one JSON object with
`--json`: no color, no screen codes, the same answers the panel shows. Scripts, gadgets and the
assistants in your panes read that instead of scraping colored text, and so do the deck's own
cards (each command's `card` in share/commands.json names the field it shows). Nothing in it writes
or restarts anything, and nothing else is printed with it: not even the "no profile yet" notice
on stderr.

A switch answers what really runs, not only what the profile says, and most answers carry a `why`:
null when all is as it says, else one line on what wants a look (half on, failing, past a
threshold). A card with a `why` shows a `!` after its key; a `line`, where an answer has one,
says its state in words, under the value in a card's box. The ones that ask a service elsewhere
(`ci`, `usage`) answer from a short cache, at the pace their own panel asks, so a dashboard
reading them every few seconds never gets them rate-limited.

- `phosphor fleet --json` — every host's latest readings, from the fleet's own cache (it polls
  nothing): `t`, `age` and `stale` (no reading for 90s: the deck's fleet isn't running), `line`
  (null while fresh; when stale, why and what to run, e.g. "last reading 10 min ago: the deck's
  fleet poller stopped (phosphor doctor)"), and `hosts`, one per profile host (null before its
  first poll) with `ok`, `cpu`, `memory`, `load`, `uptime`, `disks`, `containers`, `gpus`,
  `failed_units` (a count) and `failed_names` (up to 8 of them, `[]` when the host doesn't say),
  `reboot`, `temp`, `battery`, `smart`
  `updates` and `checks` (each `name`, `ok` and `error`, `[]` with none), or `ok: false` and its
  `error`; `why` is what glance would call out, per host
  (`vault: disk 95%; relay: media-remount failed`), leaving out what's snoozed; `snoozed` lists that:
  `host`, `kind`, `detail`, `level`, `until` and `when` (`till 18:30`).
- `phosphor snooze --json` — `snoozed`, the same list, and `line` (`1 snoozed`).
- `phosphor doctor --json` — the same checks: `sections` (each `title` and `rows`: `st` (`ok`, `warn`,
  `bad` or `info`), `label`, `value`, `note`), `issues` and `blockers` (the summary's lines, each a
  string), and `exit` (0 all good, 1 something to look at, 2 something blocks). It exits 0 itself.
- `phosphor glance --json` — the four questions with a `status` light (see above).
- `phosphor issues --json` — one object: `provider` (`gitlab`, `github` or null), `repo`, `problem` (null, or why it couldn't ask; exit 1 then), `issues` (each `id`, `title`, `priority` (`p1`..`p3` or null), `milestone`, `labels` (the others), `url`, `updated`), `line` and `why`.
- `phosphor services --json` — `units`: `unit`, `scope`, `state` (the panel's word), `load`,
  `active`, `sub`, `memory` in bytes.
- `phosphor containers [HOST] --json` — `host`, `engine`, `problem` (null when the list is good;
  exit 1 otherwise) and `containers`: `name`, `state`, `tag`, `status`, `image`, `exit`.
- `phosphor screens --json` — `session`, `attached` (how many screens zellij has on the deck's
  sessions, a terminal on the brain itself too: the number the DECK tab and the screens card show;
  null with the deck down), `line` (that count in words) and `screens`, the ssh logins among
  them: `tty`, `from`, `login`,
  `idle`, `pid`, `session`, `said` (the kind it came in as), `relay`, `clip`, `nopaste` (what a
  linked screen that can't paste needs, else null).
- `phosphor mem --json` — `session`, `running`, `tabs` (each with its `panes`, in bytes),
  `zellij` and `machine` (`total`, `available`).
- `phosphor security [--local] --json` — `sections`, each a `title` and its `findings`: `level`
  (ok, warn, bad, skip), `label`, `value`, `fix`. Exits 2 or 1 like the audit itself.
- `phosphor tunnel --json` — `tunnels`: `host`, `state` (up, down, off) and its `forwards`.
- `phosphor version --json` — `version`, `commit`, `branch`, `channel`, `installed`, `news`,
  `status` (the version when up to date, else how far behind: what its card shows), `line` and
  the last `check` (`--check` asks first).
- `phosphor workspace list --json` — `root` and `workspaces`: `name`, `path`, `git` (`dirty`,
  `ahead`, `behind`).
- `phosphor panels --json` — `folder` and `panels`: `name`, `desc`, `file`.
- `phosphor dash CARD... --json` — one object per card: `name`, `kind`, `state` (the command's
  own value), `value` (as the card shows it) and `why`.
- `phosphor web status --json` — `on` (the address published or the server up), `published`,
  `server`, `face` (the face's server is up), `face_published` (the address points at the face),
  `profile` (its `web =`), `url` while published, and `why` when the profile and what
  runs disagree (an address that still opens zellij directly says so: `phosphor web on` starts the face).
- `phosphor push status --json` — `enabled`, `server`, `topic` and `token` (whether there is one,
  never which: the topic is all a stranger needs on a public server), `clip`, `open_web`, and `why`
  when it's on with no topic.
- `phosphor tts status --json` — `enabled`, `voice`, `fleet_alerts`, `glados` (`ready`, `detail`),
  `piper`, `models`, `system`, `player`, and `why` when it's on but nothing can be heard.
- `phosphor solaros status --json` — `on` (the service serving), `serve` (lan, tailnet or null),
  `paired` (`fingerprint`, `comment`), and `why` when the profile serves it but the service is down.
- `phosphor trace --json` — `traces`: `tool` and `minutes_left`; `minutes`, how long one lasts.
- `phosphor ci --json` — `configured` and `pipelines`: `name`, `provider`, `repo`, `branch`,
  `status`, `sha`, `commit`, `author`, `event`, `when`, `jobs`, `history`, `error`; `why` names the
  failing ones.
- `phosphor prom --json` — `configured`, `url` and `gauges`: `name`, `query`, `value`, `unit`,
  `level` (ok, warn, crit, error) and `error`; `why` names the ones past warn.
- `phosphor usage --json` — `plans`, one per assistant signed in here: `name`, `error` and its
  `windows` (`label`, `used` in %, `resets_at`); `why` names a window past 90% or an error.
- `phosphor stats --json` — `since` and `commands`: `name`, `runs`, `terminal`, `pane`,
  `script`, `card`, `last`, typed (`terminal`) most first; and `never`, the commands not run since then.

Straight to one row: the panels whose rows have names open already on one with `--select NAME`
(the exact name, else the first that starts with it, any case), the way a card's shortcut or a
script takes you there: `phosphor screens --select pts/3`, `phosphor services --select
phosphor-glance`, `phosphor tunnel --select db-box`, `phosphor containers db-box --select web`.
A name that isn't there says so and leaves the pick at the top.

### For assistants: phosphor mcp
`phosphor mcp` is the same data for an assistant that speaks MCP (Model Context Protocol): a
server on stdin/stdout that the assistant starts itself and that ends when it closes the pipe.
Nothing listens on a port. Register it once, in the assistant you use:

    claude mcp add phosphor -- phosphor mcp

(or a `{"command": "phosphor", "args": ["mcp"]}` entry in another assistant's MCP config).
Most of its tools only read what's already on the brain. None sends or restarts anything, and
only one writes, and only a proposal: `propose_tab`.

- `glance` — what `glance --json` says.
- `fleet` — what `fleet --json` says, from the cache (no ssh); `host` narrows it to one.
- `notes` — the notebook, newest first: `when`, `kind`, `by`, `tab`, `title`, `body`, and the
  `total` of matches; `kind`, `tab`, `query` (title or body, any case), `limit` (20, up to 200)
  and `archive` narrow it.
- `workspaces` — what `workspace list --json` says.
- `logs` — the end of deck.log, or one tool's lines (`tool`, `lines`: 100, up to 400).
- `home` — what `home --json` says: the `[home]` layout line, the names it skipped, and each
  tile's place and what it shows (a card's value, why and line; a `term@` tile's program, last line
  and activity).
- `manual` — what Phosphor can do, from the manual. No arguments: its pages and their sections.
  `query` (words): the sections holding every word. `topic` and `section`: that section's text,
  capped at one answer's worth (e.g. `topic` profile, `section` [[tabs]]).
- `commands` — every public command: category, summary, usage and card kind. `name`: one
  command's whole entry.
- `profile` — your profile's sections and their keys, never the values, and the tab names.
  `tab`: that tab's entry as written, with anything secret-looking hidden (tokens, passwords,
  bearer values, long opaque strings).
- `tab_map` — one tab (from the profile or tabs.d) as Alt-r's map has it: `tab` (required), its
  panes in the order of their numbers (1 to 9, then letters), what runs in each (`label`), its
  size, its spec, and the map as plain text. Secret-looking values are hidden, as in `profile`.
  With `ops`, a preview of those changes and `changes` in words. Nothing is written.
- `propose_tab` — `tab` and `ops`: a list of changes, applied in order, each naming a pane by the
  number it has at that point. `{"op":"resize","pane":"2","by":1}` (steps; -1 is smaller),
  `{"op":"split","pane":"1","way":"rows"|"cols","spec":{...}}`, `{"op":"close","pane":"3"}`,
  `{"op":"put","pane":"2","spec":{...}}`. A spec sets `cmd` (`""` for a shell) with `args`, or
  `ssh`, or `dash` (card names), and `cwd`; `size` only on a split. A change the map can't make
  (no such pane, past 90%, closing the only pane, any other key such as `env`) fails the whole
  list and nothing is kept. Only tabs in the profile itself; a tabs.d tab is refused, naming its
  file. The proposal goes to `~/.cache/phosphor/proposals/TAB.json`, with the assistant's name
  (from the client) and the profile entry it was made from. It never changes the profile or the
  live tab. A newer proposal for the same tab replaces the older one. The user reviews it in
  Alt-r (see keys, "Editing a tab").

## Before you push a fork
- `phosphor demo` — a throwaway session over made-up machines and a made-up notebook, for a
  screenshot or a recording: never your real profile, session or ssh. `phosphor demo --stop`
  kills it. `Ctrl-c` or a normal exit from a pane leaves the session running in the background,
  same as any zellij session. It reads and writes nothing of the machine's own: the notebook,
  the chat feed, the adjutant's events, the fleet's readings, the log and its workspaces
  folder live in `~/.cache/phosphor/demo-state` (`--stop` removes it). What it can't hide is where it runs: the
  machine's user and host name still show in paths and prompts, so for a public screenshot run
  it on a machine whose user name you're happy to show. FLEET's `s` and `l` open nothing on a
  made-up machine, unless its name (forge, atlas, vault, relay) is also a `Host` alias in your
  `~/.ssh/config`: a recording can point one somewhere real.
  `phosphor demo --tour` is the same demo with a guide: a small floating pane on every tab that
  has you try each thing (switch tabs, Alt-j a note, Alt-n a tab, Alt-r to keep it) and moves on
  once it has seen you do it. Enter steps it aside so your keys reach the deck; it comes back by
  itself when the step is done. The demo's profile is a copy under `demo-state`: saving a tab
  there never touches the repo or your own profile, and `gen`, `up`, `restart` and `down` refuse
  to run on it (they'd write the demo over this machine's real deck).
- `phosphor privacy [--hook | --install]` — finds your own data (IPs, users, servers) in what git would publish.
  `--install` makes it git's pre-commit hook; `--hook` is what that hook runs (quiet when it's clean).

## Shell
- `phosphor completion bash|zsh` — tab completion (the installer adds it to your rc file).

## Help
- `phosphor help [TOPIC]` — this manual. `phosphor docs [--check]` — rebuild AGENTS.md (the rules, concepts and an index of these pages).
- `phosphor CMD --help` (or `-h`) — what that command does and its usage; it never runs it.
- A flag the command doesn't take is refused before anything runs: `unknown option --x`, its
  usage, exit 2. Nothing after a `--` is checked, and for commands that take text (`note`, `ask`,
  `notify`, `tts`, `path`, `edit`) only the flags before the text are.
- `share/commands.json` — every command's one definition: its category, usage, summary,
  flags (`options`), fixed words and flag values, aliases, the module that runs it, and
  whether it mutates live state (the session, a systemd unit, the profile, or any file phosphor
  generates) and whether it needs the deck already running to do anything -- with a one-line
  note for the ones where a flag or an interactive key changes the plain answer. Not a command
  of its own: for a CI job, a cron/timer, an external policy tool, or another assistant working
  in this repo that wants to know what needs a human before it runs unattended, without parsing
  this page's prose. `phosphor help`, `phosphor CMD --help`, `phosphor commands` and tab
  completion are all built from it (`lib/cli.py`), so a new command or flag is one entry
  there; internal commands (`run`, `mention-hook`, `docs`) are in it too, marked `hidden`.
  `internal` lists flags only phosphor's own panes and keys pass, `takes_value` the flags
  followed by a value, `free_text` the commands whose arguments are text: with `options`, they
  are what an unknown flag is checked against. `tests/commands-manifest-check.py` checks every
  flag it declares is one the code reads; `tests/argv-check.py`, that phosphor never calls
  itself with a flag it would refuse.
- Every public command's entry also has a `card`: how it shows in the deck besides being
  typed. A `sensor` shows live state (the `--json` field named in `state`) and opens the
  command on a tap; a `toggle` shows on/off and names the `on` and `off` arguments; a `button`
  runs it; a `shortcut` goes straight into a screen inside a panel (a host's containers, its
  logs); `plumbing` has no card and says `why` (`attach`, `mcp`, `completion`...). `ask` names
  what a tap asks for first, `confirm` that it asks y/n; a toggle's tap flips it (`off` when
  it's on). `lib/card.py` is the widget that draws a card and acts on its tap (the DECK tab
  is built on it). `tests/doors-check.py` fails a
  command with no card, or one whose card passes an argument the command doesn't take, and
  lists the commands that today are only reachable by typing or searching them.
