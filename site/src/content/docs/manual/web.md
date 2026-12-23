---
title: The deck in a browser
sidebar:
  order: 11
---


Optional, off by default, and only inside your tailnet — never the internet.

    phosphor web on [--yes]   # publish, show the address (and a QR) and a login token
    phosphor web off         # unpublish and stop the web server, checking each step
    phosphor web status      # what really runs, not just what the profile says
    phosphor web token       # a new login token (shown once)
    phosphor web token --read-only   # a login that watches the face, but can't type
    phosphor web tokens      # the login tokens there are (names and dates, never the secrets)
    phosphor web revoke NAME # revoke one: every browser it let in is out at once

Or `w` in the DECK tab: when it's on, `t` makes a new login token right there,
`r` revokes one (pick it from the list, then confirm) and `o` turns it off; when
it's off, turning it on needs a `y` (the deck restarts, after you've copied the
token). On a machine that only looks at the deck, `phosphor web ...` runs on the brain over ssh: that's where the face
and its tokens live.

## The face

What you open at `https://<brain>.<tailnet>.ts.net:8443` is the deck's tabs,
drawn for a browser, and you can type into the pane a tab shows. The tabs come
from your profile (the deck's tabs, then tabs.d's, filtered and ordered by
`tabs` in `[screens.web]`), not from the running zellij session: a tab opened
by hand in the terminal deck, but not in the profile, doesn't show here. A
profile tab the running deck doesn't have yet says so; `phosphor apply` brings it.
With a login that may type, `+ ADD A TAB` at the end of the list adds a tab
only the web has: it lives in `[[screens.web.extra]]` in your profile, and
the terminal deck never shows it (see profile, `[screens.web]`). SEND TO
TERMINAL › in its top strip moves it there: it asks first, then the tab goes
into the deck's `[[tabs]]`, as written. What you type
goes only to that pane: no other screen moves, and no tab changes focus, even
in a tab no screen has open.

These web-only tabs go down with the deck. `phosphor down` ends them, and
while the deck stays down the face doesn't start them again. `phosphor up`
brings them back, and the face shows them within about 10 seconds.
`phosphor web off` ends them too; `web on` brings them back. `phosphor restart`
leaves them running.

Two more buttons in that top strip do what Alt-q and Alt-m do in the terminal
deck. Only a login that may type sees them; a read-only login sees neither.

**? ASK** opens a box for a question. It shows when an assistant that
`phosphor ask` would pick is installed. If the tab on screen shows a live pane,
the pane's last lines and the tab's profile entry go along, as Alt-q sends them,
and the assistant runs read-only. Otherwise only the question goes. The answer
shows in the box. Enter asks, Shift+Enter starts a new line, and ASK AGAIN asks
another (the last answer doesn't go along). One question runs at a time, and the face waits up to 5 minutes for
the answer. If the answer says Phosphor can't do it yet, SAVE AS REQUEST writes
the question to the notebook as an idea (#phosphor), as the r key does after
Alt-q.

**◉ MIC** shows only while `[voice]` is on and the tab on screen shows a live
pane. Tap it to record; the browser asks for the microphone, which needs the
face's https:// address. Tap again to stop, or it stops by itself after
`max_seconds` in `[voice]`. The sound goes to the brain, where `phosphor voice`'s
whisper writes it down, and the words are typed into that pane without Enter,
as Alt-m does. No phone link is needed.

![The web face on a computer: the tabs and what wants a look on the left, SYS's version, screens and fleet drawn as panes with their title in the frame](../../../assets/img/web/face-desktop.png)

![The web face on a phone: SYS's panes in one column, ‹ TABS back to the list, RAW PANE to the pane itself](../../../assets/img/web/face-phone.png)

- **On a computer** (a mouse and a real keyboard): rest the pointer on the
  pane (no click needed), click it, or Tab to it, and type. Pointing at it
  never takes the keys from another field you're typing in (the login, a
  search), and moving the pointer off it doesn't stop it, so a nudge of the
  mouse drops no keys. Every key goes to the pane as you press it, like a terminal:
  letters (dead keys, compose and IME work), Enter, Backspace, Delete, Insert,
  the arrows, Home, End, PageUp, PageDown, Esc, Tab, Shift+Tab, Ctrl+letter,
  Ctrl+Left and Ctrl+Right, Alt+letter, F1 to F12. Ctrl+V pastes; each line of a
  multi-line paste is sent with Enter. Drag to select text; Ctrl+C with text
  selected copies it instead of sending ^C. Ctrl+Shift+letter stays the
  browser's. Click outside the pane to stop. A line under the pane says whether
  it's taking keys: "point at the pane to type into it", or "typing into the pane ·
  every key goes to it · click outside to stop". Fast typing goes in a few
  requests, in order.
- **On a phone or a touch screen:** tap the pane and the phone's keyboard comes
  up; every key goes straight to the pane as you type, as on a computer. Tap
  anywhere outside the pane (or its key row) to stop; the keyboard goes away.
  Under the pane, a row of keys a phone keyboard lacks (Esc, Tab, arrows,
  Backspace, ^C, ^D) keeps the keyboard up while you tap them. A keyboard that
  composes a word (Gboard) sends it when the word ends, with a space or Enter;
  until then the hint line shows the word ("› hel · goes to the pane when the
  word ends"). The hint says "tap the pane to type into it", then "typing into
  the pane · tap outside it to stop". Pasting from the keyboard's clipboard goes
  in too, each newline as Enter. The screen shrinks to what's above the
  keyboard, so the key row stays in view. Autocorrect and autocapitalize are
  off, and iPhone doesn't zoom in when you tap the pane.

- **A wide screen** (a laptop, a desktop) gets a rail on the left: the deck's
  tabs, each with its name, what runs in it, a light and its last line (a
  tab that draws the fleet: its worst machine; the DECK's panel: its next
  step). Above
  the rail: a clock and readouts (FLEET, CI, SVC, USAGE, SCREENS, WEB). Under
  the tabs, "wants a look": fleet problems, warnings from the cards, unread
  mentions. Each readout and each of those lines opens the tab that shows its
  card, scrolled to it, else the DECK tab's panel (unread mentions: the tab
  with the chat client, if there is one). The selected tab fills the rest. It
  opens on the tab `land` names.
- **A phone** shows the tab list first. Tap a tab to open it full screen; "‹ TABS"
  (or the browser's Back) goes back.
- **How a tab is drawn.** A tab is drawn pane by pane, in the profile's order,
  each pane the way it shows in the terminal deck. A `dash` row (or `phosphor
  dash A B`, or a card's own command such as `phosphor services`) gives those
  cards. `phosphor fleet` (and glance) gives the fleet. `phosphor panel` (and
  home) gives the DECK's panel. `phosphor adjutant` gives the latest events:
  what the adjutant announced in the last week. A pane running gping, ping or
  mtr is drawn as a latency view (see "gping's place" below). A tab running
  `phosphor notes` shows the notebook (see NOTES below). Any other tab shows
  what its pane shows, as text with its colors. A tab with several panes has a
  button for each pane, and opens on one the web draws (btop, ctop, gping) if it
  has one, else on the biggest.
- **NOTES.** The whole notebook, not just the latest notes. A filter row
  narrows it: a search box (every word must match the title, body, author,
  tab or project), project (every project, no project, or each one), author,
  days, and kind chips (only the kinds the notebook has). The filter is in the
  address (`#NOTES/f?kind=done&project=nimbus`), so Back undoes a pick and a
  filtered view can be bookmarked. Typing in the search box doesn't add steps
  to Back. A note's project filters to it, and a note about an issue shows
  `#N ↗`, linking to the issue at its forge. The page draws at most 200 notes
  and says "N of M notes". ARCHIVE shows `notes-archive.md` instead. ↓ EXPORT
  downloads what the filter shows as a Markdown file (`phosphor-notes-YYYY-MM-DD.md`),
  oldest first. Any login can read and export. **+ WRITE** (a login that may
  type) writes a note as the brain's user, with the same header and lock as
  `phosphor note`: kind, project (required when `[notes] require_project` is on),
  and the text. Its first line is the title. The draft stays while a new note arrives.
- **Workspaces.** A tab whose panes work in a workspace folder opens on the
  workspace's own screen, not the agent's pane. Four boxes fill the view, each
  scrolling inside (on a phone, one under another):
  - **AGENTS:** each assistant's pane (with its part folder, for a two-part
    workspace). A tap goes to that pane live, where the agent composer is.
  - **FOLDER:** git branch, upstream, last commit, changed files, and commits
    not pushed. **FILES ›** opens a file browser on the folder.
  - **NOTEBOOK:** BRIEF.md, a one-line box that writes into the workspace's
    NOTES.md for its assistants, and its latest notes.
  - **ISSUES:** the notes filed under #NAME, their issues (`#N ↗` links to the
    forge), and a link to NOTES filtered to the project.
  The header's **AGENTS ›** goes to the panes (`#TAB/live`); **‹ WORKSPACE**
  goes back. `#TAB/files` is the folder.
  **+ ◆ WORKSPACE** (a login that may type) is a form: name, shape (one
  assistant, two, or a shell), the folders, the assistant, and an optional
  brief. It makes the folder `phosphor workspace new --folder-only` makes, plus
  a web-only tab. **SEND TO TERMINAL** moves that tab into the terminal deck.
  Below the form, each workspace shows its git state and its tab; **OPEN**
  gives one with no tab a web-only tab.
  **CLOSE…** (a login that may type) asks for a done note, warns about
  uncommitted changes or unpushed commits, and writes the note into your
  notebook under #NAME. Then it takes the workspace's tab out of the profile
  (a terminal one is closed by the `phosphor apply` it runs) and moves the
  folder into the trash, as `phosphor workspace rm` does.
  A workspace made here doesn't get the CLI's first message ("read AGENTS.md
  and BRIEF.md") on its first start: its assistant resumes or starts fresh.
  BRIEF.md is on the screen, and the composer can point the assistant to it.
- **What the cards show.** SYS's fleet has one card per host, as `phosphor
  fleet` draws it: CPU and memory bars, load, uptime, every disk with its bar
  and size, containers, GPU, and what wants a look (failed units, updates, a
  pending reboot, SMART, battery, temperature, checks that are down). A host
  that's down says why. Each card also has "last 24h" with a sparkline per
  series (CPU, memory, temperature, disk, latency), each with its peak and
  when it was; a line goes amber or red when its peak crossed `[alerts]`, and
  a down stretch is a gap with a red tick. A host with no history yet has none.
  The DECK's panel has the deck's own groups: its lines
  (watchdog, profile migrate), the next steps, and every action with its key,
  live value, what it does and its command. With a login that may type,
  its actions run from the web (see "Running the DECK's actions" below). SCREENS shows the command's own line ("no screens
  attached") instead of a bare 0. USAGE shows each plan's windows (5h, week)
  as bars with when each resets, or the error that keeps it from saying. A
  card is only as tall as what it says.
  A pane running btop, htop, top, glances or btm is drawn from the brain's own
  system instead (see "btop's place" below). A pane running ctop, lazydocker or
  oxker is drawn from the brain's own containers (see "ctop's place" below). A
  pane running gping, ping or mtr is drawn as a latency view (see "gping's
  place" below).
- **ACT ›** (a login that may type; a read-only login doesn't see it) opens a
  host's menu: FAILED UNITS (only when it has failed units), UPGRADE, REBOOT,
  CONTAINERS (when it runs some), SSH (not for the brain), and each of its
  `[[hosts.actions]]` by name. UPGRADE, REBOOT, FAILED UNITS and a runbook
  open `phosphor upkeep` in a console over the page: a terminal on the brain,
  in a session of its own, as the DECK's actions are. upkeep asks its own
  question there (y for a runbook, the host's name for a reboot, Enter for an
  upgrade), and sudo asks its password there: the web never answers for you.
  SSH opens `ssh -t` to the host in the same kind of console. When it ends,
  the console keeps its last screen and says how it ended ("ended" or "ended,
  exit N · Enter closes"). Only the host's fleet entries can be acted on, and
  the page names the action, never a command line.
- **Containers** (CONTAINERS in ACT ›, and a containers pane drawn by the
  web, below) have buttons on each row: ↻ restart, ■ stop or ▶ start, and LOGS.
  Restart, stop and start ask yes or no first, then run as `phosphor
  containers` does (no sudo); the result shows under the table. LOGS follows
  the container's logs (`logs -f --tail 200`) in a console. Only a container
  the host lists can be acted on.
- **A viewer with no data of its own** (any tool the face doesn't draw itself,
  see "btop's place", "ctop's place", "gping's place" and "yazi's place")
  shows as a read-only terminal through the engine, unless
  `terminal_views = false` in `[screens.web]`.
- **btop's place.** The face draws the brain's own system itself: CPU total and
  a bar per core, load, tasks and uptime; memory, cache and swap; the disks that
  are real filesystems (ext4, xfs, btrfs, zfs, vfat, ntfs...); and the 12 busiest
  processes. Network mounts (~/fleet's, too), tmpfs and overlay are left out, so
  a dead mount never hangs it. Bars take the colors of `[alerts]` cpu, ram and
  disk. It fits the window: columns on a computer, stacked on a phone. It
  updates every 2 seconds while it's on screen (every 10 seconds in a hidden
  tab), and nothing is read while no browser looks. It works with the engine
  down, and a btop pane can be drawn even with no terminal pane. In a tab with
  several panes, the pane row's "btop" button draws it; "RAW PANE ›" goes to the
  real btop pane, and "‹ DRAWN" comes back. Picking another pane from the row
  starts on that pane's own view.
- **ctop's place.** A pane running ctop, lazydocker or oxker is drawn from the
  brain's own containers: name, state (unhealthy in red, starting in amber),
  CPU, memory, uptime and image. Running containers come first, busiest first,
  then the stopped ones (an exit other than 0 in red). It fits the window:
  columns on a computer, name, state, CPU and memory on a phone. It refreshes
  every 5 seconds (every 15 seconds while the browser tab is hidden). A pane
  running `phosphor containers HOST` is drawn the same way for that profile
  host, over the same ssh; any other host is refused. The list is what
  `phosphor containers` shows (docker, else podman), read only while a browser
  looks, and CPU and memory come from one `stats` call, at most every 4 seconds
  per machine. A stats call that hangs costs the numbers, not the list. With a
  login that may type, each row has the same ↻ restart, ■ stop or ▶ start and
  LOGS buttons as ACT ›'s CONTAINERS (above). It works with the engine down.
  "RAW PANE ›" goes to the real pane, and "‹ DRAWN" comes back.
- **gping's place.** A pane running gping, ping or mtr is drawn as a latency
  view of its own targets: gping's hosts (options that take a value are
  skipped, and `@hosts` and `@role` expand as they do in the profile), or
  ping's or mtr's one host. A gping that runs commands (`--cmd`) or has no
  target shows as a terminal instead. The face sends the pings itself, one
  system `ping` per target, only while a browser looks at the view. So it works
  where unprivileged ICMP is off, and with the engine down. Each ping has a 60
  second deadline and starts again while someone looks; a ping nobody has asked
  for in 30 seconds is stopped.
  The view has one row per target, on one time axis and one shared scale. The
  scale's top is labelled in each graph, as gping's axis is. Each row shows the
  last reply, avg, min, max, jitter and loss. A lost reply is a gap in the line
  and a red tick on the floor. A row turns amber with loss, and red when nothing
  answers or the name doesn't resolve; it says why, for example "ping: nohost:
  Name or service not known". The window is gping's `-b/--buffer` seconds if the
  pane gives them, else the last minute (at most 5 minutes are kept). It
  refreshes every second, and every 10 seconds in a hidden tab. It fills the
  window on a computer and on a phone. "RAW PANE ›" goes to the real pane, and
  "‹ DRAWN" comes back.
- **yazi's place.** A pane running yazi, ranger, lf or nnn is drawn as a file
  browser: three columns, the parent folder, the folder you're in, and a
  preview. On a phone it's the folder, with the preview below it. It starts
  where the profile starts the pane: its path argument, else the pane's
  folder, else `mount_root` (~/fleet by default). It works with the engine
  down. "RAW PANE ›" goes to the real yazi pane, and "‹ DRAWN" comes back.
  - Keys are yazi's: j and k (or the arrows) move; l, → or Enter opens a
    folder; h, ← or Backspace goes up; g and G go to the top and bottom;
    PageUp and PageDown page; `.` shows hidden files. Enter on a file downloads
    it. A click selects a row, and a second click (or a tap on the selected
    row) opens it. The breadcrumbs at the top lead back up.
  - The preview shows a folder's contents, the first 32 KB of a text file, an
    image (PNG, JPEG, GIF or WebP up to 20 MB), or "binary" with the size.
  - **↓ DOWNLOAD** saves the selected file to the device, like `phosphor send`
    but from the browser. **↑ UPLOAD**, or dropping files onto the browser,
    sends files from the device into the folder you're looking at, after a
    confirm. A name that's taken gets -2, -3 and so on; nothing is
    overwritten, as with `phosphor receive`. Up to 500 MB each.
  - It shows only the tab's folder. The path can't go up (`..`) or leave that
    folder. A link out of it is listed, marked "out" and dimmed, and never
    followed. The exception is the brain's own disks that the profile links
    under `mount_root/<brain>/` (its `[[hosts]] mounts`): those are followed,
    as yazi shows them.
  - Any login can browse, preview and download, a read-only token too. Upload
    and every change below need a full login (not `--read-only`), and only the
    face's own page can send one. A read-only login only watches.
  - **Changing files, as yazi does.** Space picks entries, several at once; with
    none picked, the selected one is used. Each change asks first, and the
    confirm names what changes. Nothing is ever overwritten.
    - `d` or ⌫ **TRASH** moves them to the trash, the freedesktop trash yazi's
      `d` uses: the brain's `~/.local/share/Trash` when the file is on that disk,
      else a `.Trash-$uid` folder at the top of its own disk (for a fleet host's
      files, the top of its mount under `~/fleet`, on that host). A `.trashinfo` is written, so any
      desktop's trash or `trash-restore` brings it back. A disk with no trash it
      can write refuses, and nothing is deleted. There's no permanent delete.
    - `r` or **RENAME** gives one a new name in the same folder. A name that's
      taken is refused.
    - `x` or **✂ CUT**, then `p` or **⇣ PASTE** in another folder, moves them
      there. A name that's taken there gets -2, -3 and so on, as an upload does.
      A folder can't go inside itself. Another disk (one fleet host to another)
      is refused before anything moves: download the file and upload it there.
      Esc or `X` lets go of the cut.
    - `e` or **✎ EDIT** opens a UTF-8 text file of up to 1 MB in an editor on the
      page. **SAVE** or Ctrl+S writes it, keeping its mode and Windows line ends.
      A save is refused if the file changed since it was opened. **CLOSE** or Esc
      goes back, and asks first if there are unsaved changes. An unsaved draft
      survives leaving the tab.
    - A link is changed as the link, never where it points. A disk's mount point
      (a fleet host's top folder) and the tab's own folder never move.
- **The engine is down.** The cards and the notebook still show. A tab with a
  live terminal (a shell, ssh, an editor, an assistant) says "the engine is
  down" and comes back by itself with the deck.
- **The "RAW PANE ›" door.** Every tab the web draws itself (the cards, the
  DECK's panel, the notebook, btop's, ctop's, gping's and yazi's place) has it at the right of the tab's title. It opens that tab's real
  pane as a terminal shows it, and typing works as in a live tab (a login may
  type). It sends nothing to the terminal deck (SEND TO TERMINAL › does, for a tab only the web has). "‹ DRAWN" goes back. The address is
  `#NAME/terminal`, so the browser's Back works on a phone. A tab with a live
  terminal already is its terminal.
- A pane's text follows it about once a second, in a tab no screen has open
  too. The face never runs a pane's program a second time: zellij is only asked
  where each pane's process is, for the live terminal and a viewer's terminal,
  so what you see is what the deck shows.
- Typing needs a full login (see "Typing" below). A pane's text updates right
  after a key you press.

**Looks.** The face uses the deck's theme (`theme` in `[screens.web]`, or the
deck's own) and its type, VT323, which the face serves itself: every device
gets it, and the page loads nothing from outside your tailnet. Each part of a
view is drawn as one of the deck's panes, its title in the frame, and the
logo and the browser tab's icon take the theme's color. Scanlines and a
vignette sit over the screen (on a phone the vignette is only a thin edge);
there's no flicker. The
"CRT" switch in the rail's header turns those off for that browser. `crt = false`
in the profile turns them off for everyone who opens the face.

**Powering on.** The first time you open the face in a browser session it
warms up like the terminal deck's splash: a dot, a line, PHOSPHOR glowing
white-hot and settling into the theme's color, and one line (session, version,
tabs, hosts up). It lasts about a second; any key or a tap skips it, and that
key goes nowhere else. Changing tab sweeps the view open like a tube, only
while the CRT effect is on. Neither runs on the paper theme or when the
system asks for reduced motion.

**Transitions.** Each kind of move has its own: with the CRT effect off (or
on paper), changing tab crossfades the old view into the new one. A tile
that leads to a tab (LAB's agents) carries its name up into the tab's title.
A tab showing something else of its own (another pane, RAW PANE ›, AGENTS ›)
grows the new view from where you tapped. A dialog (ASK, a confirm, Ctrl+K)
blurs and dims what's behind it. They're short and never hold the view up;
reduced motion turns them off (a dialog still blurs, without fading in).

**Install it.** When the browser offers to install the face, **⤓ APP** shows
in the rail's header: a tap installs it, an app with its own icon that opens
full screen. On a phone, the browser's "Add to home screen" (or "Install
app") does the same. The face caches nothing on the device: offline, it says
so instead of showing old state.

**BELL** turns on notices for that browser (it asks the browser's permission
first). While the face is open but you're not looking at it (another tab,
the installed app in the background), a new line in the events feed (a host
down or back, a chat mention, anything `phosphor notify` sends) and a tab
whose bell rings (an assistant waiting on you) show as a system notification;
a tap opens that tab. Closed, the face can't ring: no push goes through the
browser makers' clouds. `[push]` (ntfy, your own server or ntfy.sh) sends the
same notices to the phone, and BELL says whether it's on.

**Keys.** When no pane has the keys (you haven't clicked or tapped into one)
and no box is being typed in, the face takes the deck's: **Ctrl+K** finds a
tab, a DECK action, a fleet host, a note or a file (by name, in the folders
the face's tabs show; it never walks into another disk or a fleet mount) and
goes there; **Alt-1** to **Alt-9** a tab, in the order of your profile;
**Alt-← →** the previous or next tab; **Alt-n** + ; **Alt-q** ? ASK;
**Alt-m** ◉ MIC; **Esc** back to the tabs on a phone; **?** lists them. Some
browsers keep Alt-1…9 for their own tabs; the installed app doesn't.

**Limits in phase one:** no editing tabs. Besides typing into a pane, asking an
assistant, dictating into a pane, running a DECK action, acting on a fleet host
(ACT ›, the container buttons), uploading a file, writing a note (+ WRITE in
NOTES), the workspace box and the workspace form or close (see Workspaces),
and writing to an assistant in a pane (see the live terminal), it changes
nothing
(SAVE AS REQUEST writes a notebook idea when you ask for it; ADD on a LAB
FOUND tile writes a check into the profile; SETUP turns tunnels on and off,
shares the clipboard, runs doctor's fixes and saves the profile).

### LAB

LAB is the face's own front page, not a profile tab: it's first in the tab
list (`#~lab`), and a wide screen opens on it unless `land` in
`[screens.web]` names a tab. Three sections, one screen on a computer:

- **SERVICES**: a tile per `[[hosts.checks]]` of every host, up or down, with
  the latency of the latest round in ms, why when it's down, or "not checked
  yet" before the first round. A click opens the check's UI in a new browser
  tab: its `open` URL, else a URL check's origin (the `/health` path it polls
  isn't opened). A port check opens nothing unless it has `open`. Then a tile
  per `[services] extra` unit, active or not. The face checks nothing itself;
  the deck's worker does, and LAB reads the result.

  Under them, **FOUND** proposes what isn't watched yet: a container with a
  published port (docker, else podman, on the brain and every fleet host)
  that no check of its host covers, as "jellyfin · db-box · :8096". A fleet
  host's port bound to 127.0.0.1 is never proposed; the brain's is (the brain
  runs the checks). LAB asks each host at most every 20 seconds, and only
  while a browser has LAB open. **ADD** (a login that may type) writes the
  `[[hosts.checks]]` under that host's block in your profile, keeping the
  old one as `deck.toml.bak`: a `url` check when `http://` answers on that
  port, else a `port` check. The next round, about 30 seconds later, shows it
  up or down. A brain that isn't a `[[hosts]]` entry gets no proposals;
  `phosphor setup` adds it.
- **AGENTS**: every tab with a pane running an assistant (claude, codex,
  gemini, aider, opencode, aichat, agy), also inside a workspace. Each shows
  the tab, the assistant, its folder, and whether it's waiting on you (the tab
  rang its bell), working (its screen changed in the last few seconds), idle
  for how long, or not running. A click goes into the tab.
- **FLEET**: a compact tile per host (CPU, RAM, the fullest disk, its flags),
  and one CPU sparkline for the last 24h. ALL › opens the fleet's full card.

The rail's LAB entry reads "N services · M agents", and its line says what
wants you first: an agent waiting on you, a service not answering, or else
that every service answers. On a phone the services go two by two.

### SETUP

SETUP is the deck's own plumbing, after the tabs in the rail (`#~setup`):
four boxes, each scrolling inside.

- **TUNNELS**: every host with `LocalForward` lines in `~/.ssh/config`, up,
  down or off, each forward listening or not (the same list as `phosphor
  tunnel`). **ON** keeps a host's tunnels up and **OFF** stops and forgets
  them, as Enter does in the tunnel panel; ON says first what it means (the
  forwards listen on the brain's 127.0.0.1, and the brain keeps a key for
  that host).
- **CLIPBOARD**: with `[clipboard] sync = true`, the page joins the shared
  clipboard while SETUP is open: what another screen copies shows here
  (**COPY** puts it on this device's clipboard), and what you paste or type
  goes to every linked screen with **SEND TO EVERY SCREEN**. A file dropped
  on the box (or + FILE) goes into `~/received` on the brain, as
  `phosphor receive` would put it (never over one that's there), and its
  path goes onto the clipboard. Nothing is kept: the latest clip lives in
  memory until a minute after SETUP closes. With sync off, the box says so.
- **DOCTOR**: `phosphor doctor`, run when you open SETUP (up to a minute: it
  reaches every host) and again with **RUN AGAIN**. What blocks and what
  wants a look come first, each section below it folded. An issue whose fix
  is `phosphor apply`, `gen`, `migrate`, `update` or `voice install` has a
  **FIX** button that runs it in a console of its own, like a DECK action.
- **PROFILE**: **EDIT ›** (`#~setup/profile`) opens `deck.toml` in a box.
  **CHECK** says whether it parses, what's wrong in it (doctor's profile
  checks), and what `phosphor apply` would do with it: which tabs reload,
  open or close, and whether a restart would be needed. Nothing is written.
  **SAVE & APPLY** checks again and asks, showing that; then the profile is
  written (the old one kept as `deck.toml.bak`; if it changed since you
  opened it, nothing is written) and applied. The web never restarts the
  deck: a restart, and a tab that holds something (a shell, an editor, an
  assistant), stay pending, and the page says so; f in the DECK tab, or
  `phosphor apply` in a terminal, asks again.

Reading tunnels, doctor and whether the clipboard is shared takes any login.
The clipboard's text, the profile (it may hold a token) and every button
take a login that may type.

## The live terminal

zellij's own web client is behind the face. It listens on 127.0.0.1:8082 and
asks for a login token. The face passes everything that isn't the face to it,
websockets included, at the same address: `https://<brain>.<tailnet>.ts.net:8443/SESSION`
(for example `/deck`) opens the live terminal for that session. It's the real
deck, with keys, and it's read-write.

`tailscale serve` publishes the face over HTTPS at `https://<brain>.<tailnet>.ts.net:8443`
to your tailscale devices only, on its own port so whatever you serve on 443
is untouched. `serve` is the tailnet; `funnel` would be the internet, and the
deck never uses it (`tailscale funnel status` shows "tailnet only" for each).
Two locks: the tailnet and the token. Give each device its own token: `phosphor web token` makes one, and `phosphor web revoke NAME` (or `r` in the DECK tab) logs out every browser that token let in, at once. zellij can't name a token when it's made, so they're called token_1, token_2... with their creation date; `phosphor web tokens` lists them, names and dates only, never the secrets.

**Logging in:** the face's login box takes the same token, and it always keeps
the browser logged in: "Remember me" is ticked for you. The browser stays in for
zellij's four weeks, through restarts and updates. After those four weeks it
asks for a token again. The live terminal's own login box at `/SESSION` still
has the tick box: tick "Remember me" there too. Without it zellij keeps that
browser's login for 5 minutes only.

Without a valid login the page shows only the login box. The deck's data is never sent to a browser that isn't logged in.

**Running the DECK's actions:** with a login that may type, every action row
in the DECK's panel is a button. A click or tap runs it on the brain, in a
zellij session of its own in the background, never in the terminal deck, so
its tabs and sizes don't move. The action opens in a console over the view,
with its name and command in the frame. Its pickers and questions take keys
there, as in a live tab (click and type on a computer, tap on a phone). When
it ends, the console says "done · Esc or ✕ closes". Closing it while it runs
stops it. The fleet's ACT › consoles work the same way (upkeep's questions and
sudo's password are answered in the console, never by the web). At most two run at once, and one that nobody watches for 2 minutes
is stopped. `restart` and `update` first ask yes or no in the web (NO or
RESTART, or the y and n keys), then run without asking again. A run starts in
a systemd user scope of its own when the brain has a user bus, so restarting
the face doesn't stop what an action started. A restart or update started
from the console runs its restart detached, so it finishes even though it
restarts the face; and a console closes only when its action really ended,
never on one blank read while zellij lays the deck out. A read-only login sees the rows
with their key and command, and runs nothing.

**Typing:** a login made with `phosphor web token --read-only` can watch the
face but not type. The face reads zellij's token store to tell the two apart;
if it can't tell, it refuses to type. Typing is accepted only from the face's
own page: a request from another site is refused.

**Talking to an assistant:** with a login that may type, a pane that runs an
assistant in its foreground (claude, gemini, codex, opencode, aider or agy,
started directly or typed in a shell) gets a box under it. An ssh pane the
deck opened to a fleet host (a tab's `ssh` pane, which keeps a small note
of its folder and foreground program under `~/.cache/phosphor/place` on the
host) gets one too when an assistant
runs there: the deck reads that note over the same ssh, at most every 5
seconds, and the box says which host. An ssh you typed by hand in a shell
isn't noted, so it gets no box. On a computer, Enter sends and
Shift+Enter makes a new line; Ctrl+Enter sends from anywhere. On a phone, the
SEND button sends. The message goes into the pane the way a terminal pastes,
so several lines arrive as one message, up to 16 000 characters, and then
Enter. The draft stays when the screen redraws.

**Pictures and files:** paste a picture into the box, drop a file on it, or
use + FILE. The file goes into the assistant's folder (its working directory)
under `inbox/`, and never over a file that's already there (name-2, name-3...).
`inbox/` is made with a `.gitignore` of `*`, so a repo never takes it in. For
an assistant over ssh, the file goes to its folder on that host, through the
same ssh (nothing installed there). Its
path, relative to the folder, goes into the message at the cursor, so the
assistant reads it. The size limit is the file browser's upload limit. A
pasted picture is named `paste-YYYYMMDD-HHMMSS.png`.

**Permission prompts:** when the pane shows a numbered prompt (a question, then
"❯ 1. Yes" and "2. ..."), buttons over the box type the number, and an ESC
button cancels. This works for any pane the login may type into, ssh included,
because the choices are read from the screen.

**Colors:** `phosphor gen` writes the deck's palette into zellij's config.kdl
(between the PHOSPHOR WEB markers, only where the deck keeps its keys; a
`web_client` of your own is left alone), so the live terminal follows `theme`.
The web server reads it when it starts: after changing the
color, `phosphor web off` and `on`. The login box (SECURITY TOKEN REQUIRED)
keeps zellij's own colors: zellij 0.45 builds them into the page.

The same block also sets `web_sharing "on"`: zellij 0.45 refuses a web
client on any session that hasn't opted in, so without it `phosphor web on`
publishes an address the browser can never actually attach to ("This
session exists and web clients cannot attach to it"). A config.kdl of your
own needs that line by hand if it sets `web_sharing` (or nothing web-related
at all) itself; `phosphor gen` leaves a `web_sharing` you already wrote alone,
same as a `web_client` of your own.

**Keys in a browser:** the browser keeps some for itself (Alt-1..9 and
Alt-arrows switch its tabs and pages, Ctrl-w and Ctrl-t never reach a page).
In the live terminal, tabs, panes, the + menu and Alt-r's screens all work by
click, so there the mouse is the way; `phosphor shortcuts` moves a deck key the
browser takes.

## Turning it on

`on` restarts the deck so the browser can share its session: with a tty (you,
or the DECK tab) it pauses for Enter first, so you can copy the token. Without
one -- a script, a cron, a policy tool driving phosphor -- it publishes and
prints the token but does **not** restart on its own; `--yes` is the explicit
opt-in for an unattended restart. A deck that's already on doesn't restart:
`on` only brings the face up and points the address at it.

`phosphor web on` starts the face's server (the user unit `phosphor-web.service`,
on 127.0.0.1:8083). `off` stops it. `phosphor restart` and `update` restart it
with the deck. A deck that turned web on before the face existed says so in
`phosphor web status`: run `phosphor web on` once to bring the face up.

**From a phone:** the phone's Tailscale app must be connected, and the address
must be the whole thing, `https://` included — the short name (`homelab`) or a
missing `https://` never gets there. Scan the QR that `on` and `status` print
instead of typing it. The token lands on the clipboard of every screen looking
at the deck, so on the phone it's just paste.

**Without tailscale** (headscale, or `mesh = "none"`) it runs for this
machine only: the face is at http://127.0.0.1:8083 here, no tunnel needed. From
another machine it takes an ssh server on the brain:
`ssh -L 8083:127.0.0.1:8083 you@brain`, then http://localhost:8083 there. The
DECK tab shows it as "web local". Across the tailnet it needs tailscale with
HTTPS certificates enabled.
