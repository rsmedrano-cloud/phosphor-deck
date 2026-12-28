# Release notes

What each version brings, newest first. `phosphor version` shows the part
you don't have yet when a newer one is out, and so does `u` in the DECK tab
before it updates.

## Unreleased

## 3.0.1 — The deck on the web

3.0.0's tag failed its checks and never reached stable; 3.0.1 is the one
that does, with everything 3.0.0 lists below.

- After an update, the record of what each running deck program loaded
  can no longer pick up stray bytes when something else rewrites it, so
  the refresh doesn't stop on it.

## 3.0.0 — The deck on the web

On stable, this takes in everything since 2.9.0 (2.9.1 to 2.9.43 below), above all:

- **The deck in a browser.** `phosphor web on` shows your tabs at the deck's address, inside your tailnet only, and a login that only watches can't type (2.9.3, 2.9.5). On a phone it installs as an app, and it can show a notice when a host goes down or an assistant waits on you (2.9.36).
- **Type into a pane from the browser.** On a computer, a pane takes your keys like a terminal; on a phone, tap it and the keyboard comes up (2.9.6, 2.9.14).
- **Talk to an assistant from the browser.** ASK asks about the tab on screen, MIC dictates into a pane, and a box under an assistant's pane sends messages, pictures and files (2.9.28, 2.9.29).
- **Panes drawn from data.** btop, htop, ctop, lazydocker and gping are drawn from the brain's own numbers, not streamed (2.9.11, 2.9.12, 2.9.38). yazi's folders open as a file browser: download, upload, and change files, with a confirm (2.9.18, 2.9.37).
- **LAB, the front page.** A wide screen opens on it: your services, your assistants and each fleet host at a glance. It suggests service tiles for containers it finds (2.9.25, 2.9.36).
- **Workspaces, notes and the fleet in the browser.** Each workspace has its own screen (2.9.35). NOTES filters, writes and exports (2.9.34). FLEET shows the last 24 hours, and a host's menu runs upgrade, reboot, containers and runbooks (2.9.32, 2.9.33).
- **SETUP and new tabs in the browser.** SETUP covers tunnels, the clipboard, doctor and the profile, and checks a profile edit before it saves (2.9.36). Add a tab only the web has, and move it to the terminal deck later (2.9.23, 2.9.24).
- **Restarts remember where you were.** A shell or ssh pane comes back to its folder, and an assistant that was running starts again (2.9.27). `phosphor update` restarts the deck only when it must (2.9.26).
- Smaller: `phosphor cloudwatch` is an AWS dashboard (2.9.15, 2.9.19); a browser stays logged in through restarts (2.9.2); key and theme changes apply without a restart (2.9.1).

### Fixed

- `phosphor restart --dry-run` (and `-n`) restarted the deck for real; now
  it says what it would stop and start and touches nothing. `up` and `down`
  take it too. An outside audit of 2.9.43 found it, with the rest of this
  list (#203).
- Web face: a login revoked with `phosphor web revoke` (or one that expired)
  is cut off from panes and the deck's state that were already open, within
  a minute; before, they kept streaming until the page closed.
- Web face: previewing a named pipe (FIFO) in the file browser no longer
  hangs one of the face's threads; it shows as a file it won't read.
- Web face: a malformed request size no longer errors, a refused upload
  closes its connection, and an upload to a far host times out when the host
  goes quiet. Logging out stops every viewer's polling, and a hand-typed
  address with a bad `%` escape no longer stops the page.
- Web face: + no longer spins forever adding a tab with a long name that's
  already taken.
- Web face: the containers viewer in `phosphor demo` no longer tries to ssh
  to the demo's made-up machines.
- `phosphor receive` never writes through a link left in the inbox, and
  refuses an upload that stops halfway.
- `phosphor web on/off` no longer breaks the profile when the `web = ...`
  line has a comment after it.
- `phosphor web ...` from another computer quotes its arguments for the
  brain's shell.
- `phosphor doctor` checks each host over ssh the way the fleet does (its
  `ip` and `user` count) and no longer tries to reach screens.
- The shared clipboard's relay now goes away when idle even while SETUP is
  open (its status check kept it alive).
- The fleet poller no longer leaves a finished process behind for each alert.
- `phosphor mcp`'s notes tool can filter on `done` notes, and so can
  completion for `phosphor note --kind`.
- Docs: the adjutant speaks at a disk's red mark (90% unless `[alerts]` says
  otherwise), not "92%"; the DECK tab's `f` runs `phosphor apply`, which
  asks before a restart.

## 2.9.43 — each tab's own line in the web face

- Web face: each tab's line in the rail is its own. Before, every tab with a
  deck pane showed the fleet's worst machine and the fleet's light, so DECK
  read the same as SYS. Now a tab that draws the fleet keeps that line, the
  DECK's panel shows its next step, and any other tab shows its pane's last
  line (#201).

## 2.9.42 — the web face's transitions

- **The web face moves like one thing (#200).** Four transitions, each where it fits. With the CRT effect off, changing tab crossfades. A tile that opens a tab (LAB's agents) carries its name into the tab's title. A tab showing something else of its own (another pane, RAW PANE ›, AGENTS ›) grows it from where you tapped. Every dialog blurs what's behind it. With the CRT effect on, changing tab still sweeps like a tube, and reduced motion turns them all off.

## 2.9.41 — update leaves a zoomed tab's hidden panes alone

- **`phosphor update` no longer crashes the deck when a tab has a zoomed pane (#199).** Refreshing a pane hidden behind another pane's zoom made zellij 0.45 crash, and every screen dropped. The update now leaves such a pane alone and says "behind a zoomed pane": unzoom, then Alt-r, r gives it the new code.
- **Back in seconds after the deck crashes.** When `deck` finds the session gone while the watchdog is on, it starts the deck right away. Before, it waited for the watchdog's next check, up to a minute.

## 2.9.40 — zellij's log where zellij writes it

- **The recovery screen and `phosphor doctor` read zellij's log where zellij writes it (#196).** With `TMPDIR` set, zellij logs under it, but the recovery screen's `l` and doctor's "zellij panicked" looked in /tmp. Tests' throwaway zellij servers now log into a folder of their own, so a test can no longer show up in your deck's log as the deck's own error or panic.

## 2.9.39 — A restart from the web face finishes; tests stay off your deck

- **A restart or update started from the web face's console no longer kills itself (#197).** The console closed on one blank read while zellij was laying the deck out, and the restart stopped before it turned the watchdog back on. Now a console ends only when its action really ended. A restart or down started there runs detached, like one from inside the deck, and logs to `restart.log` (or `down.log`). A restart turns the watchdog on as soon as the deck's service starts. `phosphor doctor` warns when the watchdog is off and the deck isn't put down on purpose.
- **Tests stay off your own deck (#198).** `tests/check.sh` now fails a test that writes your real profile or the `~/.cache/phosphor` logs, and a test that reads them finds none, as in CI. It also fails when a test leaves a process running (a zellij server, a pane, an ssh it opened).

## 2.9.38 — Web face: gping's place drawn from its own pings (#161)

- **The web face draws gping's place as a latency graph (#161).** A pane running gping, ping or mtr shows in the browser as a graph of its own targets: one row per target on one time axis, with the last reply, avg, min, max, jitter and loss. A lost reply is a gap in the line. A target that doesn't answer, or whose name doesn't resolve, turns red and says why. The face sends the pings itself, only while a browser looks at the view, so it works with the terminal session down. RAW PANE › still shows the real pane.

## 2.9.37 — Web face: change files like yazi

- **The web face's file browser changes files, like yazi (#170).** With a login that may type, space picks entries and `d` or ⌫ moves them to the trash, where any desktop's trash brings them back. `r` renames, `x` then `p` moves them to another folder, and `e` edits a text file (up to 1 MB) in the page, with SAVE or Ctrl+S. Each change asks first. Nothing is overwritten, and a read-only login still only watches. There is no permanent delete.

## 2.9.36 — Web face: an app, SETUP, LAB's finds, the composer over ssh

- **A workspace's screen in the web face shows its boxes' titles whole (#188).** AGENTS, FOLDER, NOTEBOOK and ISSUES were cut off at the top edge.
- **SETUP in the web face: tunnels, the clipboard, doctor and the profile (#189).** A new page after the tabs in the rail. TUNNELS lists every host with `LocalForward` lines, up, down or off, with ON and OFF. CLIPBOARD joins the shared clipboard (`[clipboard] sync`) while it's open: another screen's copy shows there with COPY, and what you paste goes to every linked screen; a dropped file goes into `~/received` and its path onto the clipboard. DOCTOR runs `phosphor doctor` and offers FIX for an issue whose fix is a phosphor command. PROFILE opens `deck.toml` in the browser: CHECK says what's wrong and what `phosphor apply` would change, and SAVE & APPLY writes it (keeping `deck.toml.bak`) and applies it, never restarting the deck. `phosphor doctor --json` gives doctor's checks as data.
- **The web face's composer works for an assistant over ssh (#194).** An ssh pane the deck opened to a fleet host, running claude (or another assistant) there, now gets the box under it, naming the host. SEND pastes the message as before, and a pasted picture or a dropped file lands in the assistant's folder on that host, under `inbox/` with its `.gitignore`, never over a file that's there. The deck reads what runs there from the note the pane's shell keeps on the host, over the same ssh, at most every 5 seconds; nothing is installed on the host.
- **LAB proposes service tiles from your containers (#191).** Under SERVICES, FOUND lists each container with a published port, on the brain and on the fleet, that no `[[hosts.checks]]` of its host covers yet ("jellyfin · db-box · :8096"). A fleet host's port bound to 127.0.0.1 is never proposed. **ADD** writes the check under that host in your profile (the old one kept as `deck.toml.bak`): a `url` check when the port answers HTTP, else a `port` check, and the next round shows it up or down. LAB reads the containers only while a browser has it open, at most every 20 seconds per host.
- **The web face is an app (#187).** It installs from the browser (**⤓ APP** shows when the browser offers it) and opens full screen with its own icon; it caches nothing on the device. **BELL** turns on notices for that browser: while the face is open but not looked at, a host down or back, a chat mention or an assistant waiting on you shows as a system notification, and a tap opens that tab. When the face is closed, `[push]` (ntfy) sends the same notices; nothing goes through a browser maker's push cloud. **Ctrl+K** finds a tab, a DECK action, a fleet host, a note or a file by name and goes there, and the deck's keys work when no pane has them: Alt-1…9, Alt-← →, Alt-n, Alt-q, Alt-m, and ? lists them.
- **The web face powers on like the terminal deck (#186).** The first time you open it in a browser session, it shows the terminal's splash for about a second: PHOSPHOR glowing white-hot and settling into the theme, and one line with the session, version, tabs and hosts up. Any key or a tap skips it. Changing tab sweeps the view open like a CRT, only while the CRT effect is on. Neither runs on the paper theme or when the system asks for reduced motion.

## 2.9.35 — Web face: workspaces

- **The web face has workspaces (#188).** A tab for a workspace opens on the workspace's own screen: its assistants, its folder (git state and files), its notebook and its issues. With a login that may type, **+ ◆ WORKSPACE** makes one from a form, **OPEN** gives a workspace that has no tab a web-only tab, and **CLOSE…** writes its done note, takes its tab out and moves the folder to the trash. A workspace made on the web doesn't get the CLI's first message on its first start.

## 2.9.34 — Web face: NOTES filtered, written, exported

- **The web face's NOTES is the whole notebook, and you can write in it (#156).** It used to show only the latest notes. Now a filter row narrows them: words anywhere in a note, project, author, days and kind. The filter stays in the page's address, so Back undoes a pick and a filtered view can be bookmarked. A project's name filters to it, a note about an issue shows `#N ↗` linking to the issue, and ↓ EXPORT downloads what the filter shows as a Markdown file. A login that may type also gets `+ WRITE`, which writes the same note as `phosphor note`. The page draws at most 200 notes; the export takes them all.

## 2.9.33 — Web face: a fleet host's hands

- **The web face can act on a fleet host (#184).** With a login that may type, each FLEET host card has an `ACT ›` menu: failed units (when there are any), upgrade, reboot, containers (when it runs some), ssh (not for the brain), and the host's runbooks by name. Upgrade, reboot, failed units and runbooks open `phosphor upkeep` in a console over the page, on the brain, in a session of its own. upkeep asks its questions there, and sudo asks its password there; the web never answers for you. Container rows get restart, stop/start and LOGS buttons; restart, stop and start ask yes or no first. Nothing new runs on the hosts, and the page only names the action, never a command.

## 2.9.32 — the fleet's last 24 hours in the web face

- **FLEET keeps each host's latency, and the web face draws the day (#185).** The 24-hour history now has a latency line too: how long a host's poll took over ssh, in ms. `h` over a FLEET card shows it as LAT. On the web face, every host card in FLEET shows "last 24h" with a sparkline per series (CPU, memory, temperature, disk, latency), each with its peak and when it was; a line goes amber or red when its peak crossed the `[alerts]` line, and a down stretch shows as a gap with a red tick. LAB's fleet tiles get a CPU sparkline. Nothing new runs on the hosts: it's the same history, read at most once a minute while FLEET is on screen. A host with nothing recorded yet has no sparklines.

## 2.9.31 — Web-only tabs go down with the deck

- **Web-only tabs go down with the deck (#190).** `phosphor down` ends them, and they stay down until `phosphor up`; `web off` ends them too and `web on` brings them back. `phosphor restart` leaves them running. Only this deck's own sessions are touched.

## 2.9.30 — FLEET says why it has no readings

- **The fleet says why it has no readings (#178).** When the deck's fleet poller isn't running, `phosphor fleet --json` has a `line` that says why and what to run (`phosphor doctor`), and a fleet card box with room shows it under its value. The web face's FLEET no longer says "reading the fleet…" forever: it shows that line, warned. A new host with no reading yet is its own tile, "no reading yet", and no longer empties the whole fleet.

## 2.9.29 — Web face: talk to an agent

- **The web face can talk to an assistant in a pane (#183).** When an assistant (claude, gemini, codex, opencode, aider, agy) runs in the foreground of a local pane the face shows, a login that may type gets a box under the pane. On a computer Enter sends and Shift+Enter makes a new line; on a phone the SEND button sends. Several lines arrive as one message. Pictures and files go to the assistant's folder under `inbox/`, and the message gets their path. A numbered permission prompt gets buttons that type the number, and an ESC button cancels it. Watch-only logins see none of it.

## 2.9.28 — Web face: ASK and MIC

- **The web face can ask an assistant and dictate into a pane (#148).** Two buttons in the tab strip, for a login that may type: `? ASK` asks an assistant a question about the tab on screen, read-only, and the answer shows in the box; SAVE AS REQUEST keeps a "can't do it yet" answer as a notebook idea. `◉ MIC` records your voice, and the words are typed into the pane without Enter. MIC shows only while voice is on. Nothing new to install or configure.

## 2.9.27 — shell and ssh panes come back to their folder and assistant

- **A shell or ssh pane comes back where it was (#193).** After a restart, a crash, a reboot or a dropped ssh link, a tab's shell and ssh panes open in the folder you had `cd`'d into. If an assistant was running in the foreground (claude, agy, gemini, aider), it starts again with its resume flag and the flags it was started with, so the conversation picks up. A typed prompt is left out. The processes themselves still end: the scrollback of a remote shell doesn't come back. Nothing is installed on your hosts, and a host without /proc or base64 (macOS, for one) gets its plain login shell as before. Command panes, like a workspace's assistant, are unchanged. An ssh pane now runs a command on the host, so its motd and "Last login" line no longer show.

## 2.9.26 — update restarts only when it must

- **`phosphor update` restarts the deck only when it has to (#192).** Before, almost every update restarted the whole deck, and every shell, assistant and ssh session started over. Now a tab whose layout changed reloads in place (a tab with a shell, an editor or an assistant asks first), and a tool with old code gets a fresh pane. The web face and glance restart their own service. A real restart happens only when zellij's config, the bars every tab shares, the deck's own service or how the session starts changed, and it still happens without asking. `--full` always restarts.

## 2.9.25 — web face: LAB, the lab's front page (#182)

- **The web face has a LAB front page (#182).** It's the first tab, and a wide screen opens on it unless `[screens.web] land` names a tab. It shows three things: your services (a tile per check, up or down with its latency, and a click opens its UI in a new tab), your assistants (which tab, its folder, and whether it's waiting on you, working, idle or not running; a click goes into the tab), and a compact tile per fleet host. The rail's LAB entry says what wants you first. `[screens.web] lab = false` leaves it out. A check takes an `open` URL for its tile (`[[hosts.checks]]`).

## 2.9.24 — web face: send a web-only tab to the terminal deck

- **A tab only the web has can move to the terminal deck (#180).** With a login that may type, its tab shows "SEND TO TERMINAL ›" next to "RAW PANE ›". After a confirm, the tab moves from `[screens.web]` into your deck's tabs in the profile (a copy is kept as `deck.toml.bak`). It opens in the terminal deck once the deck takes the change, in the same folder. What ran in it starts again there; a shell's or an assistant's session doesn't move. A name the terminal deck already has is refused.

## 2.9.23 — the web face's + adds a tab only the web has

- **The web face can add a tab only the web has (#181).** With a login that may type, the tab list ends in "+ ADD A TAB". It offers the same programs as the terminal deck's + menu (shells, assistants, your apps, the deck's tools). The tab goes into your profile under `[screens.web]`, not among the deck's tabs, and the terminal deck never shows it. Its programs keep their state between visits, like a terminal tab. A read-only login doesn't see the +.
- **`phosphor doctor` stops warning about `crt` and `terminal_views` in `[screens.web]`.** Both are documented keys; the check now knows them, and it checks the panes of `[[screens.web.extra]]` like `[[tabs]]`.

## 2.9.22 — the web face's DECK runs its actions

- **The web face's DECK tab runs its actions (#148).** With a login that may type, every action in the DECK's panel is a button: a click or tap runs it on the brain, in the background, and the console over the view takes its questions and pickers as a live tab does. `restart` and `update` ask yes or no first. A read-only login still sees the rows and runs nothing.
- **"TERMINAL ›" is now "RAW PANE ›" on the web face (#180).** It shows the tab's pane as a terminal does, and sends nothing to the terminal deck. The address is still `#NAME/terminal`.

## 2.9.21 — The web face's notebook reads as prose; every theme looked over

- **The web face's notebook reads as prose.** A note's text showed a comma wherever the notebook wrapped a line ("after every,restart"); it now flows as paragraphs at any width, list items and blank lines kept.

- **The tab you're on reads sharp in every theme.** Its glow is on the name only: on the small lines under it, it smeared them (white on grey in p4). The face looked over in p4, EGA and paper too, on a computer and a phone.

## 2.9.20 — The web face looks the part; the site and its pictures, today's deck

- **The web face looks the part.** It draws in the deck's own type, VT323, on every device (the face serves it itself, so the page still loads nothing from outside your tailnet), each part of a view is a pane with its title in the frame like the terminal deck's, and the logo in the header and the browser tab's icon take the theme's color.

- **The site's first page says what the deck is today, and looks the part.** A title in the deck's own type with `$ deck` at a prompt, cards for the terminal, the browser face (inside your tailnet only), the fleet, its files, the notebook and privacy, the pictures with captions, the one-line install and `phosphor demo`, and the manual as cards. The README's first screen counts the browser among the faces. Its pictures are new, taken with `phosphor demo` from today's deck, and the browser face is in them: on the site, in the README and on the manual's web page.

- **The online manual's code is readable on every screen color.** On a computer set to light mode, its code blocks were dark grey on the dark screen; the site's light or dark now follows the screen color picked (paper is light), and the picker shows the one in use. The logo, in the page and the tab's icon, takes the screen color too. Its fonts come from the site itself, never from a font service.

## 2.9.19 — CloudWatch panes, no freeze; no echoed clicks

- **The CloudWatch logs pane says what it means.** A group with no errors reads `no errors or warnings` instead of `clean` (it may well have activity: Enter shows all its lines), it asks every 30 seconds instead of every 2 minutes, and the header shows when it last asked. Opening a line now shows its group as far back as the pane goes, on that line, instead of only the last 10 minutes (which often looked empty).

- **No more leftovers or stray characters on screen.** Anything opened in the pager (a log line, the `?` key list, an answer) starts on a clean screen instead of over the previous one, and a click or a wheel step while a screen is busy (the panels, DECK, fleet, the notes, home, the dashboards) no longer prints things like `^[[<65;41;5M` on it.

- **Pick how far back, and which log.** `t` in the CloudWatch logs goes from the last 15 minutes to the last week (`--since` now applies to `logs` too), and `l` in a followed group switches to another one.

- **Reading CloudWatch is easier.** Long log lines wrap and stack traces keep their lines (`w` toggles); `/` filters any of the panels by words; `z` expands a pane, or the picked box of the dashboard. Following a group is now a viewer you can scroll back and filter; piped, it's `aws logs tail` as before.

- **CloudWatch panes you can lay out yourself.** `phosphor cloudwatch alarms`, `metrics [TEXT]`, `logs [TEXT]` and `tail GROUP` each fill a pane, so a tab can be a 2x2 grid or whatever you like (the commands manual has one to copy). `metrics` now draws the resources' graphs; `m` there still lists every metric.

- **Switch AWS profile from the CloudWatch dashboard: `p`.** It lists the profiles `aws` knows and reloads on the one you pick; `--profile P` still sets which one it opens on.

- **`phosphor cloudwatch` no longer freezes while it asks AWS.** It asks in the background: the last data stays on screen, keys and taps keep working, and the header says `refreshing…`. It also asks metric points only for the boxes it shows, so a large account loads sooner and makes fewer API calls.

## 2.9.18 — Web face: yazi's place, files out and in

- **The web face has a file browser for yazi panes (#162).** A tab's yazi (also ranger, lf, nnn) opens as three columns: parent folder, folder, preview. Keys are yazi's, and Enter on a file downloads it. ↓ DOWNLOAD saves the selected file to the device; ↑ UPLOAD, or dropping files on the page, sends files into the folder you're looking at, after a confirm. A taken name gets -2, -3..., so nothing is overwritten. Only the tab's folder is reachable: a link out of it is listed, never followed. Any login can browse and download; upload needs a full login (not `--read-only`). It works with the deck down, and TERMINAL › still opens the real pane.

## 2.9.17 — Web face: SYS and DECK draw what their panes show

- **The web face draws each pane the way the terminal deck does (#153).** A tab's panes come in the profile's order: a dash row or a card's command gives its cards, `fleet` gives the fleet, `panel` gives the DECK's panel, `adjutant` the latest events. SYS's fleet is one card per host (bars, load, every disk, containers, what wants a look); DECK lists every action with its key, live value and command. Cards are as tall as what they say: SCREENS says why it's empty, USAGE shows each plan's 5h and week windows with their resets. The rail's readouts and warnings open the tab that shows their card.

## 2.9.16 — web face: the rail's readouts open their card

- **The web face's readouts and "wants a look" lines open what they count (#154).** Tap or click FLEET, CI, SVC, USAGE, SCREENS, WEB or a warning in the rail and the deck's card tab opens on that card; one with nowhere to go stays plain text.

## 2.9.15 — an AWS CloudWatch dashboard


- **An AWS CloudWatch dashboard: `phosphor cloudwatch` (or `cw`).** Alarms, a box of metrics for each resource (EC2, RDS, Lambda, your own namespaces) and each log group's recent errors on one screen; Enter goes into any of them, down to following a log live. It uses your `aws` CLI login and polls instead of using Live Tail, so no per-minute charge. Also "cloudwatch" in the + menu when `aws` is set up.

## 2.9.14 — a phone types straight into the pane

- **Typing on a phone works like on a computer (#166).** Tap the pane and the keyboard comes up; every key goes to the pane as you type, and tapping outside it stops. The line with the ⏎ button is gone. The keys a phone keyboard lacks (Esc, Tab, arrows, ^C, ^D) stay under the pane.


## 2.9.13 — web face on a phone: a thin vignette, tabs open on the drawn pane

- **The web face on a phone is no longer dark at the edges (#164).** The CRT vignette was sized for a computer's window and covered almost half a phone; there it's now a thin edge. The scanlines and the desktop look are unchanged.
- **A tab opens on the pane the web draws (#165).** CLOUD (yazi, btop, ctop) used to open on yazi, the biggest pane, as a small read-only terminal; a tab with a drawn pane now opens on it, and its button comes first in the pane row.

## 2.9.12 — web face: ctop's place drawn from data

- **ctop's place: the web face draws ctop, lazydocker and oxker itself (#160).** Instead of streaming the pane, it shows the brain's containers: name, state (unhealthy in red, starting in amber), CPU, memory, uptime and image. Running containers come first, busiest first, then the stopped ones (an exit other than 0 in red). It fits the browser (every column on a computer; name, state, CPU and memory on a phone) and refreshes every 5 seconds (15 while the browser tab is hidden). A pane running `phosphor containers HOST` is drawn the same way for that profile host; other hosts are refused. It is read only, with no start or stop from the web, and works with the engine down. "TERMINAL ›" goes to the real pane.

## 2.9.11 — web face: btop's place drawn from the brain

- **btop's place: the web face draws btop, htop, top, glances and btm itself (#159).** Instead of streaming the pane, it shows the brain's own system: CPU per core, load, memory and swap, the real disks (network mounts like ~/fleet's, tmpfs and overlay are left out, so a dead mount never hangs it), and the 12 busiest processes. Its bars take the profile's `[alerts]` cpu, ram and disk lines. It fits the browser (every column on a computer; name, state, CPU and memory on a phone), updates every 2 seconds while on screen, and works with the engine down. In a tab with several panes, a "btop" button in the pane row draws it; "TERMINAL ›" goes to the real pane.

## 2.9.10 — Web face tabs from the profile

- **The web face's tabs come from the profile, and it shows them with the engine down (#158).** The tabs are the deck's tabs, then tabs.d's, filtered and ordered by `[screens.web] tabs`. When the deck's zellij session is down, the cards and the notebook still show; a tab with a live terminal says "the engine is down" and comes back with the deck. A profile tab the running deck doesn't have yet says so (`phosphor apply` brings it). Tabs you open by hand in the terminal deck, but not in the profile, no longer show in the web.
- **A "TERMINAL ›" door on the cards and the notebook (#158).** It opens that tab's real pane, the same live terminal the terminal deck shows; "‹ DRAWN" goes back. Its address is `#NAME/terminal`, so Back works on a phone.
- **`[screens.web] terminal_views` (#158, default true).** A viewer with no data of its own (btop, ctop, yazi...) shows as a read-only terminal through the engine. `false` leaves those tabs out of the web.

## 2.9.9 — the web face: the hidden seat reverted

- **The web face no longer sits a hidden screen on the deck's tabs (#155, reverted).** 2.9.8 made the browser a zellij client of its own so a pane was laid out at its size; that ties the web to the terminal deck, the opposite of where it's going (#143): viewers like btop get drawn from data, and only a pane that keeps something (a shell, an assistant) is a terminal. Panes are drawn as in 2.9.7 again.

## 2.9.8 — the web face: panes at the browser's size

- **A pane in the browser is drawn at the browser's size (#155).** Before, a pane was drawn at the size of the smallest screen on its tab: after a phone, yazi sat in two narrow columns and btop said "Terminal size too small". Now the face keeps a hidden screen of its own on that tab, sized to the browser, so the pane fills it, and resizing the window resizes the pane. It only sits on a tab no other screen is on; if a phone or a computer is already there, the pane is scaled to fit and nothing else moves. Tabs 1 to 9 only (the deck's Alt keys); it leaves when you close the pane or the browser. While it sits on a tab, that hidden screen counts as one more attached screen in the DECK tab and the screens card.

## 2.9.7 — the web face: hover to type, no key bar as a pane

- **On a computer, pointing at the pane is enough to type (#157).** Rest the mouse on a tab's pane and it takes your keys, no click needed. It never takes them from another field you're typing in (the login, a search), and moving the mouse off the pane doesn't stop it: click elsewhere to stop. Phones and touch screens are unchanged.
- **The web face no longer shows the deck's key bar as a pane (#152).** A tab with the bar listed it as a second pane (`bash` · `bar`) and its text showed up in the tab's summary; the face now leaves the bar out everywhere.

## 2.9.6 — the web face types like a terminal on a computer

- **Typing on a computer goes straight into the pane (#151).** Click a pane (or Tab to it) and type: every key goes to it as you press it, like a terminal, so Enter, arrows, Tab, Ctrl+letter, F1–F12 and paste all work. Drag selects text, and Ctrl+C copies a selection. Click outside the pane to stop. Phones and touch screens keep the line and key row from 2.9.5.

## 2.9.5 — the web face takes typing

- **The web face takes typing (#147).** Under a tab's text there's a line to type into (Enter sends it) and a row of keys: Esc, Tab, arrows, Backspace, ^C, ^D. What you type goes only to that pane: no other screen moves, no tab changes focus, and it works in a tab no screen has open. The text follows right after a key.
- **A login that only watches:** `phosphor web token --read-only` makes one that sees the face but can't type. Typing needs a full login.

## 2.9.4 — the web face on a real phone

- **The web face on a real phone (#150).** A tab's text no longer freezes: it follows the pane about once a second, even in a tab no screen has open (zellij only reported the tabs someone was looking at). The page redraws only what changed, so a scroll stays where you left it and a tap isn't lost to a redraw. "⌨ TYPE IN IT" is gone: it left the face for zellij's terminal and zoomed the page; typing inside the face comes later. And after `phosphor update` the browser address opens the face by itself; before, it stayed on zellij's terminal until `phosphor web on`.

## 2.9.3 — the web face: the deck's tabs in a browser

- **The web face: the deck's tabs in a browser, read-only (#145).** `phosphor web on` now publishes the face at the same address (https://NAME:8443, tailnet only). On a wide screen: a rail of your tabs with a light and each one's last line, a "wants a look" list (fleet problems, warnings, unread mentions), and the chosen tab filling the rest. On a phone the tab list comes first; a tab opens full screen, and "‹ TABS" or Back returns.
- **Each tab is drawn for the browser.** Fleet, services, CI, screens and usage come as live panels; a notebook shows its notes; any other tab shows what its pane shows, in its colors. A pane that keeps something (a shell, an assistant) also gets "⌨ TYPE IN IT", which opens zellij's own live terminal for the whole deck.
- **One login for the face and the live terminal.** The face takes the same token and keeps the browser logged in for four weeks, through restarts and updates. `phosphor web revoke NAME` locks that device out at once. Without a login the page shows only the login box.
- **Installable on a phone.** "Add to home screen" (or "Install app") opens the face full screen.
- **Looks:** the deck's theme, VT323 when the device has it, scanlines and a vignette (a "CRT" switch turns them off in that browser).
- **New `[screens.web]` in the profile** sets the face's tabs, the tab a wide screen opens on, its theme and `crt`. Changes show within a few seconds, with no restart.
- **`phosphor web status` shows the face** on its own line, and `--json` gains `face` and `face_published`. A deck that turned web on before this version is told to run `phosphor web on` again. `web on` on a deck that's already on doesn't restart it.
- Limits for now: read-only. No mic, no ask, no buttons that run something, and no editing tabs. The live terminal opens the whole deck, not the tab you were on.

## 2.9.2 — a browser stays logged in through restarts

- **A browser stays logged in through deck restarts and updates.** The login box has a "Remember me" tick, and `phosphor web on` and `token` now say to tick it. Without it zellij forgets the browser's login after 5 minutes, so the first reconnect after a restart or update asked for a token again. With it, the browser stays in for zellij's four weeks; after that it logs in again (#144).
- **One token per device.** zellij calls them token_1, token_2... with their creation date (it can't name one when it's made). Revoking one logs out only the browsers it let in.
- **New: `phosphor web tokens [--json]` lists the login tokens** (names and dates, never the secrets), and **`phosphor web revoke NAME`** revokes one at once.
- **In the DECK tab, `w` (with web on) offers `t` a new login token, `r` to revoke one** (pick it from the list, then confirm), or `o` to turn it off.
- **Every in-deck menu answers a tap or a click**, not only its key: the web, voice and tts menus, push, and ask's offers. A tap on "q · Enter: back" goes back (#144).

## 2.9.1 — New keys and zellij's theme without a restart

- `phosphor apply` no longer asks for a restart when only your keys
  (`[keys]`) or zellij's theme changed: zellij rereads them by itself, on
  every screen, including one that attaches later. A test now checks that
  zellij still does (#142).

## 2.9.0 — Stable catches up: the key bar, live apply, Alt-r's map

On stable, this takes in everything since 2.8.0 (2.8.1 to 2.8.36 below), above all:

- **A key bar in every tab** (HOME, MIC, ASK, NOTE, EDIT, ZOOM and the status light), and a screen opened in place says how to get back (2.8.1, 2.8.3).
- **`phosphor apply` reloads only the tabs that changed**, in place, keeping your focus; tabs reorder live, and a phone's own deck gets the change too (2.8.15-2.8.20). A restart is asked for only when the engine changed.
- **Alt-r shows the tab as a map** with its controls on screen, by key or by tap (2.8.17); an assistant can propose a tab change for you to accept (2.8.30).
- **Talk to the deck**: MIC dictates into the focused pane, ASK knows it's looking at the deck (2.8.4, 2.8.5).
- **`phosphor home`**, the grid prototype, beside what exists (2.8.2).
- **A row of buttons** (`style = "buttons"`, or `t` in Alt-r) in place of a row of cards (2.8.32-2.8.36).
- A busy deck no longer paints an empty pane, swallows a zoom or skips a reload; screens, glance and mirror keep the keys you type; the store installs on aarch64.

### Fixed

Fixes from the 2.8.36 audit (#141):

- **`phosphor receive` and `send` can't be held open.** A phone that connects and goes quiet is let go after 5 seconds, so the link still closes at its `--timeout`; an upload whose size is missing, garbage or negative is refused instead of read without limit.
- **`phosphor tunnel off HOST` finds the block wherever `host =` is in it**, not only on its first line; a `config` path with a space or a `%` no longer breaks the tunnel's unit.
- **Saving a tab (Alt-r, `s`) replaces it even when its `name =` is indented**, instead of adding a second tab with the same name.
- **`phosphor web` with an unknown word** prints its usage and exits 2, instead of showing the status and exiting 0.
- **`phosphor up` (and `restart`) says when no tab came up** after a minute and exits non-zero, instead of "session up: 0 tabs" as a success.
- **The store only extracts a download inside its own folder**: an archive with an absolute path, a `..` or a link pointing out is refused.
- **Removing Phosphor** (install manual) also removes `phosphor-fleet-poll` and `phosphor-run`.

## 2.8.36 — dash: no DASH title over a row of buttons

### Changed

- **No DASH title over a row of buttons (#116).** A `style = "buttons"` pane has no frame of its own (like the key bar): the buttons bring theirs, and the pane gets the two rows back. `phosphor apply` reloads that tab.

## 2.8.35 — dash: buttons in the deck's own look

### Changed

- **Buttons in the deck's own look (#116).** A row of buttons no longer draws filled blocks, which stood out from everything else: each button has the cards' thin frame, with no title on its border and its word inside.

## 2.8.34 — EDIT: t, a row of cards as buttons

### Added

- **Buttons or cards from the deck itself (#116).** In EDIT (Alt-r), a pane of cards has **t**: as buttons, or as cards again. **s** saves it into the profile, so you never have to write `style = "buttons"` by hand.

## 2.8.33 — dash: buttons look like buttons

### Fixed

- **A dashboard's buttons look like buttons (#116).** With `style = "buttons"` each card is now a filled rectangle with its word in the middle, not a card's frame with the word inside, so the row no longer reads as a dashboard of cards.

## 2.8.32 — dash: a row of plain buttons

### Added

- **A dashboard pane can show plain buttons (#116).** `style = "buttons"` on a `dash` pane (or `phosphor dash --buttons CARD...`) draws its cards as one row of buttons, each with its word and key, instead of boxes. A tap or a key runs a button as its card does. Four short cards fit one row; a narrow screen wraps them. `+` and `-` still change the cards, and keep the style.

## 2.8.31 — a busy deck no longer swallows a zoom

### Fixed

- **A busy deck no longer swallows a zoom (#138).** A card's key or tap, a tap on a panel's zoom mark, and Esc giving the tab back are sent again when zellij is too busy to take them the first time, as taps on the bar already were. `phosphor trace zoom` says whether each one took.

## 2.8.30 — an assistant proposes a tab change

### Added

- **An assistant can propose a tab change (#131).** `phosphor mcp` has two new tools: `tab_map` shows a tab as Alt-r's map has it, and `propose_tab` saves a proposed change (resize, split, close or put a pane) without changing your profile or the live tab. The next Alt-r in that tab opens with the proposal and says who proposed it; you keep editing, then s saves it, d puts the tab back, or Esc twice leaves it. A new proposal for the same tab replaces the old one.

## 2.8.29 — issues in the deck, done notes from the issue

### Added

- **`phosphor issues` (#103).** Lists the repo's open issues in the deck, with GitLab or GitHub detected from the folder's remote: p1 first, then each milestone, by priority. Enter reads an issue with its comments; it never writes to an issue. It's in the `+` menu next to REVIEW.
- **`phosphor note --from-issue N` (#103).** Writes an issue's last Resolution comment into the notebook as one done note, with the issue's title and link. Running it again for the same issue writes nothing.

## 2.8.28 — a note from the minute you left shows

### Fixed

- **WHILE YOU WERE AWAY no longer misses a note written in the minute you left (#140).** The notebook stamps its entries to the minute, and a note written later in the same minute you left was dated before you left, so it never showed. The notebook section now compares minutes; a note from just before you left can show again.

## 2.8.27 — a busy deck still reloads the tab you changed

### Fixed

- **`phosphor apply` no longer leaves a tab un-reloaded, or calls the deck stopped, because zellij was busy (#137).** Under load, zellij sometimes answered "Session 'deck' not found" about a session it listed as active in the same breath, and the new tab was never made: apply said "not done: zellij didn't answer in time" and left the tab for later. It also sometimes left a running session out of its list, and apply said "the deck isn't running". Phosphor now sends an action again when zellij contradicts itself like that (as it already did for the session it runs in, #113), and asks again about a session whose server is still running before believing it's gone.

## 2.8.26 — a busy deck still says how to get back

### Fixed

- **A busy deck no longer makes a pane's screen think its session is gone (#113).** Under load, zellij sometimes answered "There is no active session!" about the session the command ran in. The bar's light, ASK, NOTE and EDIT (and their Alt keys) took that for a dead deck: the screen opened without "Esc: back to …", ASK could miss the pane, and a tap on the bar could do nothing. Inside the deck the answer is now asked again, the bar's actions are sent again when they never reached zellij, and a tap waits a moment for the focus to return to the pane before it acts. A failure about a session with another name is still believed at once.

## 2.8.25 — a busy deck never paints an empty pane

### Fixed

- **A mirrored pane no longer flashes empty on a busy deck (#135).** When zellij was busy it now and then answered a request for a pane's screen with nothing, or with another request's answer, and `phosphor mirror`, a SolarOS panel, HOME's tab cards and the ask key took that for what the pane showed. An answer like that is now asked again; a pane that really is blank still shows blank at once.

## 2.8.24 — a hangup ends a screen cleanly

### Fixed

- **A screen comes back in after `phosphor restart` even when the new deck is a moment late (#136).** `deck` saw the new session listed and went in, but zellij answered "No session with the name 'deck' found" and `deck` gave up, leaving you at the shell. It now waits for the deck and goes back in, twice at most.
- **A screen that hangs up no longer kills `phosphor mirror` or a SolarOS panel's session on its way out (#128).** When the other end of a terminal closes, Linux wakes the program reading it before it sends the hangup signal, so the signal could land after mirror had already finished, while Python was exiting, and end it with a death by SIGHUP instead of a clean exit (now and then, on a loaded machine). The hangup now only lets the dead terminal end the loop at its next read, and once the screen is over both the hangup and SIGTERM are ignored. deck.log says `hangup` for a screen that went away, `terminated` for a SIGTERM.

## 2.8.23 — gemini asks from its own folder

### Fixed

- **`phosphor ask` works with gemini from any folder again (#118).** Gemini 0.42 refuses to answer from a folder it doesn't trust, so ask, the ask key, triage, digest and `phosphor read` failed. Gemini now runs from an empty folder the deck keeps for it, trusted for that one run, so it can't see the folder you ask from.

## 2.8.22 — every listing checked

### Fixed

- **Everything that reads the deck's tabs and panes asks again when zellij is busy (#134).** 2.8.21 taught `phosphor apply` to check zellij's answers; the rest of the deck still took an empty answer, or another question's answer, at face value. The bar, zoom, the edit screen, the + menu, the chat tab's mark, notes' "this tab", workspaces, mirror, the memory panel, hotswap, `phosphor keep` and the tour now all read through one reader that checks each answer's shape and asks again for a few seconds, so a loaded deck no longer looks like one with no panes or tabs.

## 2.8.21 — a busy deck isn't an empty one

### Fixed

- **A busy deck is no longer taken for an empty one (#122).** Under load zellij sometimes answers "who's attached?" with nothing at all. `phosphor apply` read that as "no screen attached" and left a phone's reload pending, and `phosphor new --here` refused to open a tab. Both now ask again; "nobody attached" is believed only when zellij actually says so. zellij can also hand one question another's answer when two arrive at once (the tab list in reply to "which panes?"); `phosphor apply` checks every answer has the right shape before it acts on it.

## 2.8.20 — apply keeps your focus

### Fixed

- **apply no longer moves your focus (#130).** `phosphor apply` used to switch to each tab it reloaded and then back, and under load you could be left on the reloaded tab. Every screen now stays on its tab; if you were on a tab being reloaded, you land on its new copy.

## 2.8.19 — apply reaches a phone's own deck

### Changed

- **apply reaches a phone's own deck (#126).** `phosphor apply` now updates
  each screen kind's session (`[screens.KIND]`, like `deck-phone`) too, not
  only the deck's. A changed tab reloads in place, a new tab opens, a removed
  tab closes, and a new order moves into place. A tab with a shell or an
  editor in it asks first, as in the deck. With the phone away, its tabs wait
  for the next `phosphor apply` or `f` on its DECK tab. Bars, theme and graphs
  changes still need that kind's restart.

## 2.8.18 — tabs reorder live

### Changed

- **Reordering tabs no longer needs a restart (#127).** When the tabs' order in
  the profile changes, `phosphor apply` moves the running tabs into it. Every pane keeps its programs, and you stay on your tab. A tab you
  opened with `+` stays after the tab it followed. Tabs you moved by hand stay
  where you put them. With no screen attached, the order waits: `f` in the
  DECK tab, or `phosphor apply`, applies it. `K` and `J` in `phosphor tabs`
  wait the same way.

## 2.8.17 — Alt-r: the tab as a map

### Changed

- **Alt-r shows the tab as a map of its panes (#125).** One press opens the
  whole tab as a box per pane, with its number, what runs in it and its size.
  Pick a pane, then resize it, split it, swap what runs in it, change its
  cards or close it. The tab stays as it is until you save: `s` writes it into
  your profile (a `deck.toml.bak` first) and reloads it as drawn. `d` reloads
  the tab the way the profile has it, and `Esc` leaves it untouched. The tab
  no longer unlocks, so no `SYS ✎ Alt-r` label, and you no longer need Ctrl-n or Ctrl-p.

## 2.8.16 — zellij 0.46: pending applies found again

### Fixed

- **What an apply left for later shows on zellij 0.46 too (#129).** zellij
  0.46 names a session's socket by a hash, so the deck couldn't tell when
  its session started: the DECK tab and `apply --json` said nothing
  was pending after an apply that left tabs or a restart for later.
  The deck now finds its zellij server by the session it runs, on 0.45 and
  0.46 alike.

## 2.8.15 — apply: reload only the tabs that changed

### Added

- **`phosphor apply` (#124).** Applies a changed profile to the running deck
  without a full restart. It runs `gen`, then reloads only the tabs whose
  layout changed, in place. The other tabs keep their panes and programs.
  Tabs you add to the profile open, tabs you take out close. Fleet mounts and
  tunnels that changed reload on their own. It restarts the deck only when
  the change needs one (keys, theme, the bars, the tab order), and asks
  first. A tab with a shell, an editor, an ssh session or an assistant asks
  before it reloads, and names those panes. `--dry-run` shows the plan,
  `--yes` does it all without asking.

### Changed

- **The DECK tab's `f` runs `phosphor apply`.** It used to run `gen` and then
  a full restart. If some tabs are still waiting (no screen attached, or you
  said no), the line says which ones: "applied, NAMES not reloaded yet: f".
- **`phosphor setup`'s "apply" runs `phosphor apply`**, and `gen` says
  "next: phosphor apply" when the deck is running. Every hint that said
  `phosphor gen && phosphor restart` now says `phosphor apply`.

## 2.8.14 — a trace for a tap that doesn't zoom

### Added

- **`phosphor trace zoom` (#121).** When a tap on a panel's ⤢ mark doesn't
  make the pane take the whole tab, turn it on, tap again, and
  `phosphor logs zoom` says whether the tap reached the panel, where it
  landed and how long zellij took to zoom.

## 2.8.13 — two quick copies stay put

### Fixed

- **Two quick copies no longer bounce back to the other screens (#105).**
  With `[clipboard] sync` on, copying twice within about a second on one
  screen could make another screen send the first copy back, so every
  screen's clipboard went back to the older one. Each copy that arrives is
  now remembered, so a screen never sends back what it just received.

## 2.8.12 — mirror keeps keys typed during a slow read

### Fixed

- **Keys typed on a mirror screen are no longer dropped (#119).** When the
  deck's pane could not be read in time (a busy brain), `phosphor mirror`
  lost the keys typed meanwhile. They now go to the pane mirror last found,
  and a key typed before the pane is found waits for it. A key zellij refuses
  is logged as `MIRROR key lost` in deck.log.

## 2.8.11 — screens keep the keys you type

### Fixed

- **Screens that refresh on their own keep a key typed while they refresh
  (#120).** What glance got in 2.8.10, now in fleet, mem, dash and its
  gallery, home, mentions, notes, the DECK tab, every list panel (services,
  containers, tunnels...) and the rescue screen: a key that came while the
  screen gathered or repainted used to be thrown away. The rescue screen still
  ignores keys typed before it showed, since its keys close processes.
- **PgUp and PgDn page the DECK tab**, and no longer leave a stray `~`
  behind: a key like PgUp was read as half of itself.

## 2.8.10 — glance keeps the keys you type

### Fixed

- **glance no longer loses a key typed while it refreshes (#104).** Every wait
  for a key started by throwing away what was already typed, so a key that
  came while glance gathered or repainted (more often on a busy brain) went
  unanswered. It now keeps it. Two tests that timed keys the same way
  (glance-check, asks-check) wait until the screen reads them.

## 2.8.9 — back in after a restart, even if dropped once

### Fixed

- **A screen that zellij drops right after a restart goes back in (#107).** A new
  deck draws a lot at once, and a slow phone could be dropped as "too slow" before
  it settled. `deck` now notices and goes back in by itself, at most twice. A detach
  (Alt-x, Ctrl-q) still leaves.

## 2.8.8 — the store installs on aarch64

### Fixed

- **`phosphor store` and the Piper voices install on aarch64 too (#108).** Every entry
  used to download the x86_64 build only, so on a Raspberry Pi or other ARM brain an
  install failed (no release asset matched). Each entry now installs the build for the
  machine's architecture. `jless` and `dog` ship no aarch64 build upstream: installing
  them says so.
- **broot from the store is the right build (#108).** Its release holds every platform
  in one zip, and the store could copy another platform's `broot`. It now takes the
  x86_64 or aarch64 Linux build.

## 2.8.7 — stats counts cards apart

### Changed

- `phosphor stats` counts a card's refresh apart from a run (#97). `runs` no longer
  includes the DECK tab's and dashboards' refreshes: they show in a new `card` column, and
  in a group of their own. Counts from before this release are still in `script`, so run
  `phosphor stats --clear` to start clean.

## 2.8.6 — restart counts panels right

### Fixed

- **`restart` no longer calls a panels tab a duplicate (#112).** Its summary counted
  `phosphor panels ...` as a second `phosphor panel` and printed `panel 2 <- duplicate`;
  it now matches each program's name whole.

## 2.8.5 — ASK knows the deck

### Added (#115)

- **ASK knows the deck.** Alt-q sends the pane's tab, its command and the tab's profile
  entry along with the screen. Secrets in that entry are hidden. For a Phosphor panel it
  also sends that panel's manual section, so the answer says what the panel can do.
- **Claude answers ASK with the deck's read-only tools only.** No built-in tools and none
  of your other MCP servers. The box says so.
- **`phosphor mcp` can say what Phosphor can do.** Three new read-only tools: `manual`
  (the manual's pages, sections and search), `commands` (every command and its card) and
  `profile` (your profile's keys and tab names, no values; a tab's entry with secrets
  hidden). Nine tools in all.
- **What Phosphor can't do yet becomes a request.** When ASK's answer says Phosphor can't do
  what you asked, press `r` after you close it. It goes to the notebook as an idea under
  project phosphor, titled "Request: ...", with the question and the answer.

## 2.8.4 — talk to the deck: MIC

### Added (#85)

- **Talk into a pane: `phosphor voice`.** MIC on the key bar (or Alt-m) opens over the pane
  you're in. A phone with Termux records what you say. The brain writes it down with
  whisper.cpp, on the brain, with no cloud. The words are typed at the pane's prompt without
  Enter: read them, then press Enter yourself. Esc throws the recording away.
- **Set it up with `phosphor voice install`.** It builds whisper.cpp and downloads the
  `base` model (about 142 MB), all under your data folder. It needs git, make, a C++ compiler
  and ffmpeg. Settings are under `[voice]` in the profile. Run `phosphor gen && phosphor restart`
  to put MIC on the bar and Alt-m in your keys.
- **Phones talk without a new kit.** A phone that already has the deck leaves and comes back
  with `deck`, and it gets the microphone. Its Termux needs the termux-api package and the
  Termux:API app.

## 2.8.3 — the key bar: two rows, and the way back

### Fixed (#110, #111)

- **The key bar is two rows tall.** Each key shows its glyph over its word, and where there's
  room the glyph row has the shortcut too. Narrow screens show the glyph over the word, with less
  space between keys. The light shows its problem count under the dot. With one row, the last line
  of the pane above could be hidden under the bar in zellij 0.45 and 0.46. A tap on either row of a
  key works. Run `phosphor gen && phosphor restart` to get the two-row bar.
- **Esc says how to get back.** A screen the bar opens over a pane (the light's glance, ASK, NOTE,
  EDIT) starts with `Esc: back to <pane> (still running)`. The pane keeps running underneath. Glance
  over a pane now leaves with Esc too, not only with q. ASK's answer says `q: back to <pane>`.

## 2.8.2 — phosphor home, the grid prototype

### Added (#101)

- **A grid of tiles: `phosphor home`.** Your cards and your tabs as tiles on one screen, with one
  command line at the bottom. A tile shows a card's value, or a tab's program, its last line and
  whether it's busy. Tap a tile or press its key to open it. Arrows move between tiles, and `m`
  moves or resizes one. `s` saves the layout to your profile (a `deck.toml.bak` first). Set the
  tiles under `[home]` in the profile. The DECK tab, `dash` and the `+` menu stay as they are.
  It's a prototype: it doesn't take the key bar's HOME yet. `phosphor home --json` and the MCP
  tool `home` print the same layout as data.

## 2.8.1 — the key bar

### Added (#100)

- **A row of keys under every tab: the key bar.** Each tab's bottom line has HOME, ASK, NOTE,
  EDIT and ZOOM, each with its shortcut, and on the right a light for the fleet (green, amber or
  red) with the number of problems. Tap a key or the light to use it. New decks get it; an
  existing profile is offered it by `phosphor migrate` (say no and it's never offered again).
  Turn it off with `enabled = false` under `[bar]`. Run `phosphor gen && phosphor restart` after
  a change. On a phone, the extra keys drop EDIT, which is on the bar now. ZOOM stays a key:
  a zoomed pane hides the bar, so ZOOM is the way back.

## 2.8.0 — Stable catches up

- On stable, this takes in everything since 2.7.0 (2.7.1 to 2.7.11 below), above all the fix
  for the lockout with browser access on (2.7.4) and the screen that says why the deck won't
  start (2.7.5).
- `phosphor CMD --help` only explains, wherever the `--help` goes: `phosphor push on --help`
  turned push on and `phosphor theme p3 --help` saved the theme.
- `phosphor send --timeout 5` with no file prints its usage instead of a traceback.
- `phosphor gen` says "next: phosphor restart" whenever the deck is running, not only when it's
  the first session zellij lists, and not for a dead one.
- `phosphor store` installs on a machine with no `~/.local/bin` yet.
- `phosphor tts status` no longer says nothing is heard with the system voice and no audio
  player: espeak, say and spd-say play by themselves.
- The store's editor hint names helix only (micro isn't in it), and the docs list the
  `spanish` voice.

## 2.7.11 — Privacy also catches your handle

### Changed (#98)

- **`phosphor privacy` also flags your git handle and your glab login.** The part of your git email before the @ and the user glab is logged in as now count as findings, like your email does. Phosphor's examples and fixtures no longer carry a real handle or private addresses.

## 2.7.10 — Refused attaches leave a trace, not a count

### Changed (#96)

- **An attach with no terminal isn't counted in `phosphor stats`.** A lost screen retrying every few seconds made the counts look like daily use. Each refused try now writes one line to the deck log instead: `phosphor logs attach` shows the tries with their times.

## 2.7.9 — A key always skips the warm-up

### Fixed (#95)

- **A key pressed during the warm-up screen always skips it.** One pressed just as a frame was drawn could be dropped, and the warm-up ran to its end.

## 2.7.8 — send and receive listen only where their link points

### Fixed (#93)

- **`send` and `receive` listen only on the address their link names.** They used to listen on every interface, a public one included; if that address can't be bound they say so and fall back to all of them.

## 2.7.7 — Fixes from the 2.7.6 audit

### Fixed (#92)

- **A short, wide dash no longer crashes with more cards than keys.** The cards past the last key show without one.
- **Ctrl-C or Ctrl-D at "Enter restarts" in `web on` no longer restarts the deck.** It says to run `phosphor restart` when you're ready.
- **`recipe` works on Python 3.8-3.10 again.** It falls back to tomli there.
- **`tts` completes `spanish` for `--voice`, also in `notify`.** `tts install --help` and `tts status --help` print their usage instead of failing or printing the status.
- **The docs match the commands.** The commands manual lists `update --no-restart`, every `tts` voice and install target, and `adjutant --face/--speed/--floating`. The install manual's "Remove it" removes `phosphor-glance.service`. The phones manual's `glance --serve` JSON shows `snoozed`.

## 2.7.6 — A lighter AGENTS.md, the maintainer's workflow in its own page

- **A lighter AGENTS.md, and the maintainer's workflow in its own page.**
  AGENTS.md now holds only how an assistant uses the deck (rules, concepts,
  the manual's index), about half its old size. How to work on Phosphor
  itself moved to doc/maintaining.md: a session protocol, GitLab issues as
  the work queue (priority labels `p1`-`p3`, `decision`, `needs-verify`),
  which model does what, and the hard-won rules that used to live only in
  one assistant's memory. Releases and the GitHub mirror: doc/releasing.md.

## 2.7.5 — When the deck won't start, deck says why and offers the fix

- **When the deck won't start, `deck` says why and offers the fix.**
  Instead of zellij's "No session found" (or waiting for ever), a recovery
  screen shows what the deck's service is doing and for how long, zellij's
  last crash, and what is holding the start up, each with since when. One
  key or tap each: retry the start, start it once without browser access,
  close what holds it up (all, or one), the log, doctor, a shell on the
  brain. It goes in by itself once the deck is up: locked out on a phone,
  nothing needs an ssh from somewhere else. `phosphor doctor` now also flags
  a start hung for minutes and a zellij crash since the deck last started.
  Starting without browser access comes in with `phosphor gen`.

## 2.7.4 — The deck comes back up with browser access on

- **The deck comes back up with browser access on.** Its start asked
  zellij for a second web server on the port the first one holds; zellij
  0.45 crashed on that and the start hung for good, so the watchdog never
  tried again and the deck stayed down. The session now only shares (the
  web server is the one already running), and a start that hangs anyway
  ends after a minute so the next one goes ahead. It comes in with
  `phosphor gen`.

## 2.7.3 — Ask about the pane you're in

- **Alt-q asks about the pane you're in.** A box opens over the pane,
  says how many of its last lines go to which assistant, and sends them
  with your question: "what does this error mean" needs no copying. The
  answer comes in a pager; q or Esc gives the pane back. The assistant
  gets no tools for it, since that screen isn't the deck's own text.
  `phosphor ask --here` is what it runs; change the key with
  `phosphor shortcuts` or `ask` under `[keys]`. It comes in at your next
  `phosphor gen`, like the other keys.
- A config.kdl the deck installed and nobody edited is recognized again
  after a new default key: it gets the new one (backup: config.kdl.bak).
- A text box keeps what you type while it redraws: fast typing, or a
  slow link to a phone, no longer loses letters.

## 2.7.2 — zellij 0.46 ready

- zellij 0.46 opens a "Release Notes" window on its first start, over the
  deck and with the keys. The config.kdl the deck installs now turns
  zellij's popups off (release notes and startup tips); a copy of it you
  never edited gets the new one at the next `phosphor gen` (backup:
  config.kdl.bak). Two older copies weren't recognized as Phosphor's and
  were left alone: now they are.

## 2.7.1 — The tour keeps your keys

- The demo's guide (`phosphor demo --tour`) could miss an Enter or a key pressed while it was
  checking what you'd done or redrawing, most often on a busy machine: you pressed again. It now
  keeps every key that comes in between its looks.

## 2.7.0 — One clipboard

- Clipboard sync on an X11 screen with only xsel (no xclip) sent everything it copied, passwords
  too: xsel can't see the mark a password manager puts on a secret. Such a screen now only pastes
  in; install xclip and it copies out as well, with passwords staying put.

## 2.6.6 — A download cut short runs nothing

- A phone or screen kit, or install.sh, that arrived cut short over a link that dropped
  (`ssh brain 'phosphor phone' | sh`, `curl ... | sh`) used to run whatever half had arrived -- a
  phone once got 429 bytes of its kit. Now none of it runs: sh says `syntax error` or `end of file`,
  and you run the same line again.

## 2.6.5 — A lost phone deck no longer flickers every screen

- Every screen on the deck flickered every few seconds when a phone's `deck` had lost its window (the
  link dropped as the phone switched networks, and the reconnect loop outlived its terminal): it kept
  knocking on the brain forever, and each try reached the live session. A screen's `deck` now
  reconnects only while it still has a terminal, and `deck` on the brain with no terminal (`ssh brain
  deck` without `-t`) says so and stops before touching the session -- which also ends the loop of a
  phone set up before this version. Run the kit again (or `phosphor gen` on another computer) to get
  the new `deck` there.

## 2.6.4 — A phone says why it can't paste

- A phone that can't paste what the other screens copy says so: without the Termux:API app (or
  `pkg install termux-api`), its deck still links but nothing ever landed, silently. Now
  `phosphor screens` marks it `clip?`, `phosphor doctor` names what's missing, and
  `phosphor screens --json` carries it as `nopaste`. A clipboard tool that hangs no longer holds
  up every copy after it.

## 2.6.3 — Kits run again

- Running the phone or screen kit again works again: on a screen whose key already reached the
  brain, the kit's own "does the key work" check read the rest of the kit as its input and the
  kit ended right there, silently, leaving the old `deck` command (so `[clipboard] sync` never
  linked). It now reaches the end and rewrites `deck`.

## 2.6.2 — A running deck keeps its own copy

- Rewriting a `deck` command that's running no longer trips it up: `phosphor gen` (and every
  file it writes) and the phone and screen kits now write a new file and move it over the old
  one. Before, a `deck` running under bash (Fedora's `sh`, among others) could read on into the
  new text after you detached, and even ssh back into the deck. Rewrite away while you're in it.

## 2.6.1 — One clipboard across screens

- One clipboard across screens, the other way too: with `[clipboard] sync = true` in your
  profile, copy on one screen and paste on another, without going through the deck. Each
  screen's `deck` command runs a small watcher beside its ssh loop, for as long as it runs, and
  the brain relays each copy to every other linked screen: over ssh (no new port), text only, up
  to `max_kb` (256 by default), last copy wins, nothing stored and nothing installed on a screen.
  Linux (X11: xclip or xsel; Wayland: wl-clipboard) and macOS both ways; Android receives
  (Termux:API's `termux-clipboard-set`). What a password manager marks secret stays where it was
  copied. Off by default; a screen links once its `deck` command is rewritten (`phosphor gen`
  there, or the phone or screen kit again). `phosphor doctor` counts the linked screens and
  `phosphor screens` marks them `clip`.

## 2.6.0 — Checks and runbooks

- `phosphor snooze --for 30d --json` prints JSON only: the "7 days at most" warning goes to
  stderr, as `--json` promises.
- `phosphor trace` refuses a tool name with a `/` (or anything but letters, digits, `-` and `_`)
  with a usage line instead of a traceback.
- A `[[hosts]]` name with a space, a `;` or another character a systemd unit can't carry is
  named by `phosphor gen` and `doctor`, instead of a mount unit that quietly fails.

## 2.5.3 — Which units failed

- Failed units by name: a FLEET card says which units failed (`● media-remount failed`, or the
  first ones and `+2` when they don't fit), and so do glance, the push and spoken alerts and
  `fleet --json` (`failed_names`, next to the `failed_units` count). `f` over a card with failed
  units opens `phosphor upkeep units HOST` in a tab: each one's `systemctl status` and last journal
  lines (sudo asks for the journal when your user can't read it), then `r N` restarts one or `x N`
  forgets that it failed, each shown first and run only on `y`. The SolarOS panel's fleet menu
  offers it too. A host polled by an older deck still shows the count, as before.

## 2.5.2 — Named actions

- Runbooks: `[[hosts.actions]]` under a host in your profile, a name and a command line
  (`name = "restart jellyfin"`, `run = "cd /srv/jellyfin && docker compose restart"`). In FLEET,
  a card that has some shows `a actions`: `a` lists them in a tab of their own, you pick one, it
  shows the exact command and the machine, and only `y` runs it, over `ssh -t` where you see every
  line and sudo asks for its password. Also `phosphor upkeep run HOST [ACTION]`. Never from a
  script, `glance --serve` or the MCP server; `phosphor doctor` warns about an action without a
  name or a run, or two with the same name.

## 2.5.1 — Does it answer?

- Service checks: `[[hosts.checks]]` under a host in your profile, a URL or a TCP port, and the
  deck tries it from the brain every 30 seconds. One that stops answering (twice in a row, or an
  HTTP 5xx) shows on that machine's FLEET card (`✗ jellyfin: refused`), in glance and its light,
  in `fleet --json` and the adjutant's line, and is pushed and spoken when it stops or comes back.
  `phosphor snooze HOST checks` quiets it. It answers or it doesn't: no response times, no
  certificates. `phosphor doctor` warns about a check that's neither a URL nor a port.

## 2.5.0 — The deck you have, up to date

- Writing a tab into your profile (the migrate offer that rebuilds the fleet tab, and Alt-r's
  save) keeps a command's backslashes as they were: `printf 'up\\n'` no longer turns into a real
  line break, and `grep 'a\\d'` no longer makes a profile that doesn't parse. It also keeps the
  comment just above the next tab, and replaces a tab named in single quotes (`name = 'SYS'`)
  instead of adding a second one.
- Two screens leaving the deck at the same moment no longer race over what "while you were
  away" remembers.
- `phosphor screen --probe` uses no 24-bit color before row 8, its title line included.

## 2.4.9 — stats reads what you type first

- `phosphor stats` reads what you type first: commands are ordered by their `terminal` runs,
  and the ones only panes and scripts run (a card refreshing all day counts thousands) come
  after, apart. `--json` keeps its fields, in the same order.

## 2.4.8 — Trying a new screen

- `phosphor screen --probe`: one numbered page of what a screen can draw (lines, blocks,
  Braille, the deck's marks, bold and reverse, 16/256/24-bit color, the deck in its theme and in
  paper), run over ssh from the screen itself. The screens manual has a new "Trying a screen
  nobody has tried": a checklist from the probe up to a deck of its own, and what to report at
  each step, for an e-ink reader or a Pi Zero before any code is written for it.

## 2.4.7 — While you were away

- While you were away: coming into the deck, one screen says what happened since you last
  left it: fleet alerts that came and went, what's wrong on a machine now that wasn't, pipelines
  that finished a run, chat and other notifications, notes someone else took, a newer phosphor.
  Nothing is asked of the network or an assistant, so it never slows getting in; with nothing to
  say it doesn't show at all. Any key goes in; `away = false` in `[deck]` turns it off.
- Each line of the events file (`~/.cache/phosphor/events`) now ends with the time it was
  written. A SYS adjutant still running the code from before shows that number at the end of
  its line until the deck restarts.

## 2.4.6 — Snooze an alert from any screen

- Snooze an alert you already know about. `z` over a machine in FLEET, Enter on it in glance
  (its page's `snooze 24h`), the SolarOS panel's fleet menu or `phosphor snooze HOST` quiet what's
  wrong there for 24 hours: it leaves the fleet card's `!`, glance and its light, the adjutant,
  `fleet --json` and the panel, and a fleet alert about it isn't pushed or spoken. It always
  expires (`--for 4h`, `2d`, a week at most), and wakes early if it gets worse: a disk from amber
  to red, one more failed service. `phosphor snooze laptop down --for 2d` quiets one ahead, for a
  machine you'll leave off. FLEET's card says `z snoozed till 18:30`; bare `phosphor snooze`
  lists them.

## 2.4.5 — New defaults reach the deck you have

- New defaults reach the deck you already have. A change to what `phosphor init` writes never
  touched an existing profile; now each one is an offer in `phosphor migrate` (P in the DECK tab,
  "1 new"), shown as a diff: add it, say no (it goes into `[deck] declined` and is never offered
  again), or leave it for next time. The first: a row of cards on top of SYS. `phosphor update`,
  `doctor` and `gen` name the ones waiting.
- For contributors: `tests/shapes-check.py` keeps each shape's structure in `tests/shapes.json`; a
  new tab, pane or card fails it until existing profiles get it as an offer (or a step).

## 2.4.4 — Tests that catch the class

- For contributors: the tests catch the class, not just the case. `tests/names-check.py` fails on
  a name used but never defined (it follows `from ui import *` into lib/), the bug that kept a
  "preparing notes" state broken for five weeks. `tests/card-taps-check.py` taps the cards
  card-exits-check leaves out (toggles, the ones that ask, the ones that change things) against a
  stand-in phosphor: Esc backs out with nothing run, and answering runs exactly the right command.
  Tests that fail now and then live in `tests/flaky.json`: a second run before they fail a job,
  counted by `tests/ci.py`, listed by `python3 tests/flaky.py`.

## 2.4.3 — The deck's panes see your PATH

- The deck's panes see your PATH. They used to run with systemd's bare one, so a program in
  `~/.local/bin`, `~/.cargo/bin` or nvm's node worked in your terminal and not in a pane.
  `phosphor gen` now writes the PATH it runs with into the deck's unit, `~/.local/bin` first,
  added to what was there (a gen from cron or a bare ssh never takes anything away), and says
  what the panes gain. `phosphor doctor` says what a pane lacks that your login shell has. A
  running deck takes it with `phosphor gen && phosphor restart`.

## 2.4.2 — Cards from the pencil

- Cards where you want them, from the pencil. The second Alt-r (the tab being edited) has **c**:
  a row of cards under the pane you're on, picked in the gallery (send and receive in SYS, say),
  or, over a row of cards, the cards in it to add or take away; with s it's in your profile. A
  tab being edited says how to finish in the tab bar (`SYS ✎ Alt-r`), and a pane too short for
  the edit screen's buttons shows them two to a row instead of cutting the last ones off. A row
  of cards says `+ adds a card` on its title, where a row a few lines high had no room to.
- `w` on a project's folder in NOTES makes a workspace from that project: its latest decisions,
  summaries and todos as BRIEF.md (not all of its hundreds of notes), with other projects ticked
  in if you want (`phosphor-deck` comes ticked beside `phosphor`); one that exists opens.
  `phosphor workspace new --project NAME[,NAME]` does the same from a shell.
- In the DECK tab, `s` sends a file (it was `S`, right beside `s`, a shell: one missed Shift
  opened a shell). The shell is `!` now; `S` still sends.
- Long text in the pager (read, help, a command's output) says its keys at the bottom: q closes,
  space next page, b back a page, / searches.
- Fixed: the ask, digest, read and triage cards said "couldn't run claude" in the deck: its panes
  run with the PATH systemd gives zellij, without ~/.local/bin, where the assistant was found and
  then not run from. MENTIONS crashed on a notification whose notes were being prepared.

## 2.4.1 — Every card comes back

- Every card comes back. In a tab of cards, several screens a tap opened kept you there: CI,
  Prometheus and the AI plans took no key at all, glance only q, the setup menu only Ctrl-C,
  and Ctrl-C closed the cards too, so the tab had to be opened again. Now those panels close on
  q, and on Esc when a card or a shell opened them (a pane of a tab still only on q); glance
  and the setup menu take Esc (the menu picks its "quit" or "back"); a y/n answers no to Esc
  or q and takes one key (an Enter typed after it out of habit is swallowed, never the next
  question's answer); what a card asks for before it runs (a host, a question) is a line Esc
  backs out of; and Ctrl-C ends only the screen a card opened, back on the cards.
  tests/card-exits-check.py taps every card that's safe to run and fails on one that traps.

## 2.4.0 — One deck, easy to remember

- One rule for Esc and q on every screen of the deck's own (keys.md, "Esc and q"). Esc goes
  back one step: it drops a pick, a filter or a search, gives a zoomed pane its tab back, and
  with nothing left closes a screen you opened from somewhere (a card, a DECK key, the + menu,
  a shell); it never closes a pane of your tab, which says "q closes this pane" instead. q
  closes what you're looking at. What changed: NOTES leaves on Esc (it only dropped the pick),
  FLEET closes on q (it ignored it), the DECK tab takes q and Esc, the tour hides on Esc, and
  the panels of a tab (SERVICES, TABS, MENTIONS...) no longer close on a stray Esc.
- `?` on every screen of the deck's own lists its keys (the panels, FLEET, NOTES, the cards,
  MENTIONS, memory), the ones its bar doesn't show too, and the Esc and q rule.
- Did you know? The DECK tab's second line, when nothing more urgent wants it, says one thing
  the deck does and where it is (a DECK key, Alt-j, or the command), built from each command's
  summary: the ones you've never run here first (`phosphor stats`), a new one every ten minutes.
  A tap on it does it when it names a DECK key.
- A short README: what the deck is, how to try it, three pictures (retaken from `phosphor
  demo`: SYS with its row of cards, a phone, the DECK tab) and where to read more. The long
  tour moved, whole, into the manual as its own page, "What you get" (`phosphor help tour`,
  and on the site). The paper-theme picture is gone: it showed the adjutant, which an e-ink
  screen no longer gets. tests/images-check.py keeps the docs' pictures honest: each one there,
  described, shown somewhere, and listed in doc/img/shots.json with the code it shows.
- Sending and receiving files, easier to find. The DECK tab has a "files & notes" group: `S`
  send a file, `R` receive one, `N` a note (what Alt-j does), `B` a backup. The send card (and
  `S`) walks your folders to pick the file instead of asking you to type its path; so does the
  restore card. The key guide (`?`) lists yazi's `c s` (send the hovered file) and `c t` (its
  text to every clipboard). On Android, the phone kit makes Termux a share target: Share,
  Termux, Edit, and the file lands in the brain's `~/received`.
- Fixes from the 2.3.3 audit: `phosphor backup --dry-run` lists what it would write instead
  of writing a file called `--dry-run`; `phosphor screens --json` no longer fails when zellij
  doesn't answer but ssh screens are there; a GPU whose memory reads "N/A" no longer breaks its
  fleet card; the did-you-know line knows every key of the DECK tab (screen is `p`, traces `n`);
  the docs name `phosphor phone`'s and `screen`'s `--as`, `--qr`, `--script` and `privacy --hook`.
- On a narrow fleet card a GPU's memory and temperature move left to fit instead of being cut
  ("4.1/12.0 GiB 5"); narrower still, the memory alone. An adjutant message longer than its
  three lines ends in "…" after a whole word ("long…"), not in half of one ("long messa").
- Every command with a card has a door in the deck besides typing it and the gallery (a DECK
  key, the + menu, a pane, a key), or its `no_door` in share/commands.json says why not;
  tests/doors-check.py holds it. The DECK tab packs its groups closer, so a tablet still sees
  them all without scrolling.

## 2.3.3 — Fixes from the whats-new recording

- Fixes from the whats-new recording. Tapping the fleet card in a tab of cards and pressing Esc
  goes back to the boxes (the fleet only gave the tab back and stayed open); every screen a card
  opens now ends on its first Esc, instead of the first one only giving the tab back. The
  adjutant wraps a message wider than its pane between words ("vault disk" over "95%") instead
  of cutting it ("vault dis"). In `phosphor demo` the services panel and card show made-up units
  instead of the deck's own as "not found". The version card shows the version you run (or "3
  behind") instead of a bare 0, and a card's box says its state in words under the value
  (`line` in the `--json` of version and screens) instead of staying empty. A card just placed
  shows "…" until its first answer, and a row of them fills in at once.

## 2.3.2 — Fixes for the whats-new recording

- The fleet card shows its `!` when a machine wants a look (a disk past its red line, a failed
  unit, a host that doesn't answer: what glance calls out), and `phosphor fleet --json` says it
  as `why`. The screens panel counts a terminal on the brain itself too, as the card does: "1
  attached here on the brain, none over ssh" instead of "no screens attached" next to a card
  that says 1. A row of cards that was just laid out reads its values again a few seconds later,
  so SYS's screens card no longer starts at 0 for its first 15 seconds.

## 2.3.1 — Fixes from the 2.3 demo recording

- Fixes from the 2.3 demo recording: the screens card and the DECK tab's `v` count the same
  screens now, a terminal on the brain itself too (the card counted only ssh logins and said 0
  where DECK said 1); `phosphor screens --json` says it as `attached`. Leaving a card that opens
  a screen of its own (screens, ci, services...) goes straight back to the dashboard, with no
  extra "q · Enter: back" (a card that ends on its output still waits, so you can read it).
  `--json` prints nothing but its answer: the "no profile yet" notice no longer comes along on
  stderr.

## 2.3.0 — cards you can place

- Fixes from the 2.2.5 audit: swapping a tool's panes (and Alt-r on a pane) no longer picks up
  the processes of a stray zellij session with the same name on another socket; the gallery's
  preview, on a screen narrower than a box, shows the card's line instead of a box wider than
  the screen; `phosphor help` says `phosphor cards` is another name for `phosphor dash`.

## 2.2.5 — the building flow, tested, and a first-time hint

- The first few times you build a tab, the pickers say what their keys do
  on their last row ("new here?"): the gallery that Space marks cards and
  what Enter does with them, "what goes in this pane?" and the layout's
  shape and panes that Enter puts it there and q goes back. After three
  opens of each it's learned and the line goes away.
- The whole way a tab of cards gets built is now a test that runs on every
  push in a real zellij: + → cards → pick → Enter and the new tab full of
  cards, kept; then Alt-r → r → cards → the preview → Enter → s on a tab
  you already had.

## 2.2.4 — a preview before you place it

- A preview before you place it. The gallery draws the card under the
  cursor beside the list (under it on a narrow screen) the way it'll look
  in the pane it goes into: the box at the size it'll have next to the
  cards picked so far, or its one line where the pane is too short or has
  no color. The layout's "what goes here?" shows a small map of the shape
  with what's in each pane so far and the real size of the one you're
  picking; Alt-r's r shows the pane's own size. Picking cards for a layout
  pane previews them at that pane's size, not the whole screen's.

## 2.2.3 — cards in any pane

- Cards go in any pane, not only a tab of their own: in a layout ("pane 2
  of 4: what goes here?") and in Alt-r's r, **cards** opens the gallery;
  Enter puts the cards you picked in that pane, Esc goes back to the list.
  Saved with s, the pane is kept as `{ dash = [...] }` like any dashboard.
- Saving a tab of cards opened from the + menu kept it as a python
  command instead of `{ dash = [...] }`; it reads back as cards now.

## 2.2.2 — cards fill the tab

- A dashboard is a tab full of cards now, not a list of keys: each card is
  a box with its value big, a `!` and the reason when it wants a look, its
  first entries (the pipelines, the units, the machines and how each is)
  or what the command does, and the command at the foot. The boxes lay
  themselves out in rows and columns from how many there are and the
  pane's size; when there are more than fit, the wheel or the arrows
  scroll them. A key or a tap zooms the pane and opens that card there;
  leaving it (Esc or q) brings the boxes back and gives the tab back.
- The one-line list stays where boxes don't fit: a screen with no color
  (e-ink), a pane narrower than a box, SYS's short row. `phosphor dash
  CARD...` piped (`phosphor dash ci web | cat`) prints that list once,
  plain, instead of saying it needs a terminal.
- The fleet card counts your machines; it showed no value before.

## 2.2.1 — the card gallery reads the way it works

- The card gallery reads the way it works: Space or a tap picks a card,
  `a` picks all (or none), Enter makes the tab (or updates the
  dashboard), Esc cancels with nothing changed. The top bar says how many
  are picked and what Enter does. In the + menu it's **cards** now (it
  was "dashboard"), and `phosphor cards` is another name for
  `phosphor dash`.

## 2.2.0 — the deck as a dashboard

- `phosphor tabs`, `screens`, `store` and `dash` piped into something
  (`phosphor tabs | head`) print their plain listing instead of waiting
  for keys that never come, like `keys` and `tunnels` already did.
- `phosphor review`'s plain listing numbers GitLab merge requests `!N`,
  the way GitLab does, not `#N`.
- Help and completion now offer `phosphor ask --assistant NAME`,
  `phosphor shortcuts --kdl` and `phosphor tabs --forget NAME`, which the
  manual already described.

## 2.1.6 — a row of cards in SYS, zoom you can tap

- A row of cards in SYS. A new deck (`phosphor init`) starts its SYS tab
  with a small dashboard: the version and the attached screens, then only
  what you set up -- the AI plans when claude or agy is signed in, browser
  access, tunnels, CI once there's a `[ci]`. Its cards sit side by side.
  Your profile doesn't change: to get the row, add
  `{ dash = ["version", "screens"], size = 5 },` as the first of SYS's panes.
- Zoom with a tap. A panel's title ends in ⤢: a tap zooms its pane, the same
  as Alt-z, and Esc gives the tab back (FLEET too, with no card picked). A
  panel in a pane only a few rows high shows a one-to-three-line summary
  under its title instead of a cut-off list, and a tap on it zooms to the
  whole panel. `+` on a dashboard in a short pane zooms it for the gallery.

## 2.1.5 — dashboards of your own

- Dashboards of your own. `dashboard` in the + menu opens a gallery of
  every command as a card, each with its live value: pick the ones you want
  and they're a tab, each card with the command beside it, a key or a tap
  to run it, and a `!` with its reason when one wants a look. `+` on a
  dashboard adds more from the gallery, `-` takes one away. Kept, it's one
  pane in your profile, `{ dash = ["usage", "ci", "web", "screens"] }`, and
  what you add or take away later is written back there (a `.bak` first).
  In a terminal: `phosphor dash usage ci web screens`, or `--json` for
  scripts. Every card now has a door in the deck: the ones only `/` found
  before (note, ask, backup, stats...) are in the gallery.

## 2.1.4 — every switch's state in JSON, and --select

- Every switch says its state in JSON: `phosphor web status --json`,
  `push status --json`, `tts status --json`, `solaros status --json`, and
  `phosphor ci`, `prom`, `usage` and `trace` take `--json` too. A switch
  answers what really runs, not only what the profile says, and the answer
  carries a `why` when something wants a look (web half on, push with no
  topic, tts with nothing to play it, a failing pipeline, a gauge past warn,
  a plan past 90%). The DECK's cards read these, and a `why` puts the `!`
  after the key. `ci` and `usage` answer from a short cache, at their
  panel's own pace, so a dashboard never gets them rate-limited.
- `--select NAME` opens a panel straight on one row: `phosphor screens
  --select pts/3`, `services --select phosphor-glance`, `tunnel --select
  db-box`, `containers db-box --select web` -- the exact name, else the
  first that starts with it. The way in for a card's shortcut, or a script.
- `phosphor push status` is a word of its own now (it was only the bare
  run).

## 2.1.3 — the DECK tab as a dashboard

- The DECK tab is a dashboard now. Every action is a card of one line: its
  key, what it is, its live value where it has one (screens in, browser
  access, the e-ink panel and notices on or off, tunnels up, services,
  memory free, workspaces and the dirty ones), and the command that does
  the same in a terminal, so the deck teaches the terminal
  (`v  screens  2  phosphor screens`). The line about each action stays
  where there's room, cut at a clause when it doesn't fit whole. A `!`
  after a key marks what wants a look, so it reads on e-ink and other
  screens with no color (the panel drops color there). The keys and taps
  are the ones you know.
- `lib/card.py`: the card widget, built from each command's `card` in
  share/commands.json -- the value from the command's own `--json`
  (fetched in the background, so drawing never waits), one line that fits
  any width, and a tap that does what the card says (a toggle flips, a
  shortcut asks what it needs, `confirm` asks y/n first). Dashboards of
  your own build on it next.

## 2.1.2 — the SolarOS panel, a deck of its own

- A SolarOS panel gets a deck of its own: a tab picked on its menu opens
  with the tab bar on top, and Ctrl-Left/Right (tabs), Ctrl-Up/Down
  (panes) and, with a left Alt key, Alt-1...9 move around without
  leaving, and Ctrl-q leaves, as in the deck -- before, the panel's EXIT was the
  only way out of a tab, and it dropped you at the SolarOS prompt.
  NOTES, DECK, FLEET and the rest of phosphor's screens, and yazi, btop,
  ctop and gping, now run at the panel's size instead of being copied at
  the size of the last screen on the deck (NOTES and DECK showed blank or
  broken lines, CLOUD only its borders). The panel gets only the lines
  that changed, however often the screen behind them redraws. The menu
  lists NOTES once (it showed it twice).
- The SolarOS app no longer puts a second Phosphor in the launcher next
  to one you made yourself, and takes out the copy an older install
  added. Its cell shows the square `terminal` icon instead of the round
  `dashboard`, or `/icons/phosphor.pbm` on a launcher patched to take
  files as icons.
- The line typed on a SolarOS panel is short now: `curl -o /phosphor.py
  http://<brain>:8484/p/k7q2m`, a code good once for 10 minutes instead
  of the token, nothing to quote (twenty wrong guesses close it).
- `phosphor mirror` no longer ends in a traceback when the screen hangs
  up under it (a SolarOS panel's EXIT closes its whole ssh session).

## 2.1.1 — every command declares its card

- Every public command now says how it shows in the deck, not only how
  it's typed: a `card` in `share/commands.json` (sensor, toggle, button,
  shortcut, or plumbing for the ones that stay terminal-only, with the
  reason). The cards themselves come next in this milestone; for now a
  new check lists the commands you can only reach by typing or searching
  them -- `ask`, `digest`, `glance`, `security`, `stats`, `usage` and a
  few more.
- `phosphor theme` with no arguments is marked as not changing anything
  in `share/commands.json`, which is what it does: its picker only saves
  on Enter.

## 2.1.0 — slow screens, less baggage

- `phosphor keys | head` and `phosphor tunnel | cat` print the plain
  listing again: with a terminal in and a pipe out they opened their
  panel, which then sat waiting for a key.
- The SolarOS manual named the wrong key in the DECK tab: it's `E`, not `p`.

## 2.0.10 — phosphor stats: what you actually run

- `phosphor stats` says which phosphor commands you actually run: how
  many times each, whether typed, opened as a tab or started by a script,
  and the day it last ran, then the ones never run since counting began.
  Every `phosphor CMD` adds one to a small file on this machine
  (`~/.cache/phosphor/stats.json`): the command's name, never its
  arguments, and nothing sends it anywhere. It's what the next round of
  removals gets decided on. `--json` for scripts, `--clear` to start over.

## 2.0.9 — the SolarOS app looks after itself

- The SolarOS panel's app looks after itself. At every start it asks the
  brain which copy it hands out and, when it's a newer one, fetches it,
  writes it over `/phosphor.py` and starts it: a `phosphor update` on the
  brain reaches the panel without retyping anything (the brain now reads
  the app on each request, no service restart). The first run adds
  `phosphor` to the SolarOS shell (`/.shell/alias`, never twice, your own
  line for that name kept) and asks once about a cell in the launcher.
  A panel running an older copy needs the two lines from `phosphor
  solaros on` one last time.

## 2.0.8 — tunnels, trace and keys on the shared list panel

- `phosphor tunnel` on a terminal (and `t` in the DECK tab, the tunnels
  entry in setup) is now a list panel like services: a host per row with
  its forwards under it, refreshing on its own; Enter keeps one up or turns
  it off after a y/n that shows what keeping it up costs. Rows and keys
  answer a tap.
- `phosphor trace` with no tool, on a terminal (and from `n` in the DECK
  tab), is that same panel: what's tracing first, with its minutes left,
  then every tool deck.log has lines for; Enter starts or stops one, `/`
  names one deck.log hasn't seen.
- `phosphor keys` (`?` in the DECK tab) is on that panel too: each key is a
  row, so the wheel, j/k and a tap move through them and the picked one
  shows where you are; `s` (setup) is on a tappable key bar. Space and `r`
  are gone: it pages with the pick and rereads keys.json every 5 seconds.

## 2.0.7 — a SolarOS panel as a face of the deck

- A SolarOS e-ink panel gets an app that's a menu of the deck, and one
  switch on the brain: `phosphor solaros on` (or `E` in the DECK tab)
  keeps the glance served on the LAN as a user service, prints the two
  lines to type on the panel and puts them on your clipboard. The app
  shows the light and counts, then the glance, every tab of the deck (an
  assistant's conversation through `mirror`: you type to it from the
  panel), notes, a new note (kind, project, a line) and fleet, where
  upgrade and reboot run right there and sudo asks on the panel. It can
  put itself in SolarOS's launcher.
- Pairing the panel: `phosphor solaros pair` waits for the app's key and
  shows its fingerprint, the same one the panel shows; only your Enter
  puts it in `~/.ssh/authorized_keys`, forced to that menu whatever it
  asks to run, no forwarding (the tabs it opens are the deck's own, so
  typing there is typing in the deck). Reading goes over HTTP behind the token; anything
  that types or changes something goes over that ssh key only.
  `phosphor solaros forget` takes it out again. The app is now
  `/phosphor.py` on the panel (it was `/glance.py`).
- FLEET can do something about what it flags: over a picked card, `u`
  upgrades that machine and `b` reboots it, each in a tab of its own
  (`phosphor upkeep upgrade|reboot HOST`). It shows the command and the
  machine and waits for you (Enter for an upgrade, the host's name typed
  for a reboot), then runs it over `ssh -t` in that tab: sudo asks you
  for its password and you see every line. The upgrade uses whatever the
  host has: apt, dnf, pacman, zypper or apk.

## 2.0.6 — one pane for a slow screen

- `phosphor mirror --tab AI` shows one pane of the deck on a screen too
  slow for zellij, like an e-ink panel: it reads the pane's text without
  attaching (a tab nobody looks at works too), sends only the lines that
  changed, with no color, and waits for each paint to go through before
  the next, so a slow link never falls behind. What you type goes into
  that pane, so a keyboard on the panel holds a conversation with the
  assistant there; Ctrl-] leaves, `--view` only watches.
- `phosphor notes` on a terminal with no color (`TERM=xterm-mono`,
  `NO_COLOR`) drops its colors and keeps bold and reverse, so the notebook
  reads cleanly over ssh from an e-ink panel.

## 2.0.5 — the SolarOS glance, tried on a real panel

- The SolarOS glance app, tried on a real CrowPanel 5.79": it no longer
  draws a clock of its own (SolarOS's status bar already has the time, and
  without a time set it showed `--:--`), so it repaints only when the
  answer changes. The screens manual says how to start it from a serial
  console, and to keep that panel's display refresh on `auto`.

## 2.0.4 — a SolarOS panel runs the glance itself

- `phosphor glance --serve --lan` listens on the LAN instead of the
  tailnet, for a gadget on the home Wi-Fi that has no tailnet (the token
  crosses the LAN in the clear, as it says).
- A SolarOS e-ink panel can run the glance itself instead of an ssh
  session: `--serve` hands out a small app with its address and token in
  it, and prints the `curl` and `python` lines to type on the panel. It
  repaints only when something changed; Enter asks now.

## 2.0.3 — the fast checks are fast again

- For contributors: `sh tests/check.sh` runs its steps side by side, one
  per core, and still reports them in order: about 35 seconds instead of
  three and a half minutes on an 8-core machine. `-j1` runs them one at a
  time.

## 2.0.2 — the installer stops on a failed clone

- The installer stops when it can't clone Phosphor (GitHub busy, no
  network) and says to run it again, instead of going on and finishing
  without the code.

## 2.0.1 — pulse and the floating notifier go

- Gone, as 2.0 warned (they stay until 2.1.0 on the stable channel):
  `phosphor pulse` (use `phosphor fleet`), and the `[deck]` keys
  `notifier`, `notify_seconds` and `tts` (use `[tts] enabled`). Run
  `phosphor migrate` if `phosphor doctor` names one in your profile: it
  moves `tts` and drops the other two lines. A notice still marks its tab
  ("SYS ●1") and goes to `[push]`; it just never opens a floating pane.
- What went is still known: `phosphor pulse`, a pane that still runs it,
  or one of those keys gets "removed in 2.1.0: use ..." instead of
  "unknown". The list is `removed` in `share/deprecations.json`, and
  `phosphor help api` shows it.

## 2.0.0 — the contract

Phosphor 2.0 is a promise more than new features: `phosphor help api` says
what stays the same between versions, and nothing public goes away without a
warning for one full stable minor. Coming from 1.9.0, look at:

- A flag a command doesn't take is an error now (exit 2 with the usage), not
  text or a silent no-op: check scripts that pass a misspelled flag.
- Going away in 2.1.0, warning until then: `phosphor pulse` (use `phosphor
  fleet`), `[deck] notifier` and `notify_seconds`, and `[deck] tts` (use
  `[tts] enabled`). `phosphor migrate` updates the profile.
- Notes can belong to a project (`--project`, folders in NOTES), and
  `[notes] require_project = true` refuses one it can't file.
- `phosphor glance` suits an e-ink panel: it repaints only on change, goes
  mono by itself, and acts with up, down and Enter.
- Tab completion knows every flag: run `phosphor completion bash` (or `zsh`)
  again to get it.

The details are in 1.9.1 to 1.9.7 below. New in this one:

- `d` in `phosphor edit` (put the tab back) could leave the old tab's
  programs running unseen when the tab closed before the pane under the
  edit screen showed again; they are stopped now, as a swap already did.
- `phosphor note --help` shows `--file PATH`, and the workspaces manual
  `--note-file FILE`; the commands manifest says `mutates` speaks for the
  bare command only, and its note names the arguments that change things.
- Tests that start a throwaway zellij no longer inherit the deck's
  `PHOSPHOR_*` variables, so they can't write to your notebook or cache.

## 1.9.7 — glance acts from an e-ink wheel

- `phosphor glance` can act, with nothing but up, down and Enter (all an
  e-ink panel's wheel sends): the first arrow puts a cursor on a host, a
  mention, a todo or a workspace, Enter opens it whole, and its page offers
  `done` for a todo and `all read` for the mentions. `back` is where the
  cursor starts, so a stray Enter changes nothing; two minutes without a
  key bring the summary back. Only the lines that change are sent, so a
  cursor step redraws one line on a slow screen, not all of it.
- `phosphor glance` shows the newest unread mentions; it showed the oldest
  two in the feed, read or not.
- `phosphor glance` writes when it starts and why it ended (a key, Ctrl-C, a
  crash with its traceback) to deck.log: behind a forced ssh command, like
  an e-ink panel's key, the session closes on exit and shows nothing.

## 1.9.6 — glance for e-ink

- `phosphor glance` suits an e-ink panel. It repaints only when what it
  says changes (or every 10 minutes), instead of every 5 seconds: the time
  on top is now when it last changed. `r` clears and repaints, for ghosting;
  `q` leaves. From 96 columns the four sections sit two by two, so a
  130x17 panel shows all of them. On a terminal with no color (`TERM`
  `xterm-mono`, `vt100`..., `NO_COLOR`, or `--mono`) it sends plain text,
  with problems in bold and a red light reversed: a SolarOS panel read the
  colors as random bold and reverse video, and they were three quarters of
  the bytes.

## 1.9.5 — notes need a project

- Every note in a project, if you want it so: `[notes] require_project =
  true` in the profile and the deck's notebook takes no note it can't file.
  `phosphor note` with no `--project` and nothing to guess from (a shell on
  another machine, say) stops with exit 2 and lists the projects in use and
  your workspaces; Alt-j and `a`/`t`/`i` in NOTES ask for it when you save,
  the guess already typed (Enter files it, Tab steps through the others, Esc
  goes back to the text). `--file` and `--book` notebooks keep their own
  rules. Off by default.
- A better guess: a note from a tab that isn't a workspace goes where the
  last note from that tab went. In NOTES, `a`/`t`/`i` start in the project
  you're looking at.
- Workspace or project, at a glance: in NOTES a folder that is also a
  workspace says `workspace`, and `m`'s Tab marks workspaces with ◆.
- `phosphor digest` files its summary under the `digest` project.

## 1.9.4 — notes by project

- Notes by project: a note can belong to a project (`phosphor note --project
  NAME`, `#NAME` in its header, a tag for Obsidian too). Written from a
  workspace's folder or tab -- an assistant there, or Alt-j -- it takes that
  workspace's name by itself. Still one notebook: the NOTES tab folds each
  project into a closed folder with its count (Enter or a tap opens it), the
  notes with no project on top and open; `m` moves a note to a project (Tab
  offers the ones in use and your workspaces; empty takes it out).
  `phosphor notes --project NAME` shows only that one, and the MCP server's
  notes tool takes `project` too. A workspace's AGENTS.md now says to file
  what the maintainer should see in the deck's notebook under its project.

## 1.9.3 — pulse and the floating notice, on their way out

- Deprecated, going in 2.1.0: `phosphor pulse` (`phosphor fleet` shows the
  same load, per host, with its history) and `[deck] notifier` with
  `notify_seconds`, the floating notice that was off by default since it
  froze zellij -- a notice already marks its tab (`<TAB> ●N`) and goes to
  your phone with `[push]`. Using any of them prints a warning saying so,
  and `phosphor migrate` (profile version 3) drops the two lines.

## 1.9.2 — what's promised

- A new manual page, `phosphor help api`, says what Phosphor promises to
  keep between versions -- the profile, the commands and their flags,
  `share/commands.json`, every `--json` output and `glance --serve`,
  `phosphor mcp`, tabs.d, apps.toml, panels.d and the notebook's files --
  and what's internal and can change in any release.
- Nothing public goes away without a warning: it's listed in
  `share/deprecations.json` and keeps working for one full stable minor,
  warning each time. A deprecated command or flag says so on stderr (so
  `--json` stays clean), in `--help` and `phosphor help`, and drops out of
  tab completion; a deprecated profile key shows up in `phosphor doctor`
  and `gen`'s warnings.
- Deprecated: `[deck] tts`. It still works until 2.1.0; use `[tts] enabled`
  (`phosphor migrate` moves it).

## 1.9.1 — an unknown flag is an error

- Every command is described once, in `share/commands.json`: its category,
  usage, summary, flags, aliases and what runs it. `phosphor help`,
  `phosphor CMD --help`, the `phosphor commands` menu and tab completion are
  all built from it, so they can no longer disagree. `phosphor help` now
  lists the commands in the same categories as the menu and the manual, and
  `CMD --help` shows the command's flags.
- Tab completion knows every command's flags and subcommands (and the
  values of `--kind`, `--voice`, `--shape`, `--channel`), wherever they are
  on the line. Run `phosphor completion bash` (or `zsh`) again to get it.
- `share/commands.json` gains `category`, `usage`, `summary`, `options`,
  `words`, `values`, `aliases`, `module`, `own_help` and `hidden`, and lists
  the internal `run`, `mention-hook` and `docs` (marked `hidden`). The
  existing fields are unchanged.
- A flag a command doesn't take is now an error: `phosphor note --kidn idea
  hi` says `unknown option --kidn`, prints the usage and exits 2, instead of
  writing a note titled "--kidn idea hi" (or a typo like `fleet --jsn`
  quietly doing something else). After a `--`, and once a note's or a
  question's text has started, words like `-la` are left alone.
  `share/commands.json` gains `internal` (flags only phosphor's own panes
  and keys pass), `takes_value` and `free_text` to say so.

## 1.9.0 — the deck for scripts, assistants and your own panels

- `phosphor mcp` no longer stops on a malformed request (params that aren't
  an object, a tool name that isn't text): it answers with an error and keeps
  serving, so the assistant's next question still gets an answer.

## 1.8.3 — panels of your own

- `phosphor panels`: panels of your own, without forking. A Python file in
  `~/.config/phosphor/panels.d/` with a class built on phosphor's `ListPanel` gets the deck's
  keys, taps, y/n questions and pager for free: "my restic backups" fits in about 20 lines.
  `phosphor panels NAME` opens one, `phosphor panels` lists them (`--json` too), and they show
  as "yours" in the store and the + menu. A file that breaks says why instead of closing the
  pane. See `phosphor help profile`, "panels.d".

## 1.8.2 — a read-only MCP server for assistants

- `phosphor mcp`: the deck, read-only, for any assistant that speaks MCP. Register it once
  (`claude mcp add phosphor -- phosphor mcp`) and the assistant can ask for glance, the
  fleet's readings, your notes (by kind, tab or text), your workspaces and the deck's log.
  It runs on stdin/stdout only while the assistant uses it, listens on no port, and none of
  its tools sends, restarts or writes anything. See `phosphor help commands`.

## 1.8.1 — --json on every read-only listing

- `--json` on every read-only listing: `phosphor fleet`, `services`, `containers`,
  `screens`, `mem`, `security`, `tunnel`, `version` and `workspace list` print the same
  data as one JSON object, like `glance --json` already did. Scripts, gadgets and the
  assistants in your panes read that instead of colored text. `fleet --json` reads the
  fleet's last readings and polls nothing; `security --json` exits 2 or 1 like the audit.
  The keys of each one are in `phosphor help commands` ("For scripts: --json").

## 1.8.0 — profiles that grow, one set of limits, the brain's own backup

- A table header written with spaces or a trailing comment (`[deck]   # mine`,
  `[[tabs]]  # the panel`) is the same table to every command that edits the
  profile: `phosphor migrate` no longer adds a second `[deck]` that wouldn't
  parse, and keeping a tab replaces it instead of adding it twice.

## 1.7.3 — the brain's own backup

- `phosphor backup [FILE]` and `phosphor restore FILE`: the brain's own backup. One file
  (0600) with your profile, `apps.toml`, `tabs.d`, the notebook (unless `[notes] folder` already
  keeps it in a synced vault), the glance token, your adjutant faces and the folders "where?"
  remembers; never ssh keys, nothing phosphor makes again by itself. On the new brain, restore
  shows each file as new, replaced or the same, writes on one "restore it?" (whatever it
  replaces keeps a `.bak`), points out hosts with `local = true` and ends with a
  `phosphor gen --dry-run`. Moving to a new brain is now `backup`, `install.sh`, `restore`.

## 1.7.2 — one set of limits

- One set of limits for every panel. FLEET's cards, their 24h history, glance, digest, the
  adjutant and pulse each had their own idea of "too full" or "too hot", so a disk at 88% was
  red on its card and missing from glance. Now amber and red are the same everywhere (disk
  80/90%, CPU, RAM and GPU 60/90%, 85°C, battery 30/10%), and a new `[alerts]` table changes
  them for every host or for one (`[alerts.nimbus] disk = [90, 97]` for a backup disk that
  lives full). Read again when the profile changes, no restart; doctor and gen name a bad one.

## 1.7.1 — profiles that come up to date

- `phosphor migrate`: a profile of an older shape comes up to date. A change to what phosphor
  ships never reaches a profile that already exists; now such a change is a step migrate shows
  as a diff, then writes with one "write it?" (a backup kept, `--dry-run` only shows). The first
  steps: the DECK tab in one pane (what `1` in the DECK tab did) and `[deck] tts` into
  `[tts] enabled`. The profile carries `version = 2` in `[deck]` (`phosphor init` writes it);
  `phosphor doctor`, `gen` and `update` say when there's something to migrate, and the DECK
  tab's `1` is now `P` ("profile: N to migrate").

## 1.7.0 — one panel, one key reader, one way to run things

- `phosphor restart` and `down` no longer stop halfway when zellij hangs (a wedged deck,
  the very reason to restart it): the step that timed out is skipped, the old session's
  processes are still reaped and the new deck still comes up. Before, it left the watchdog
  off and every screen waiting for a deck that never came back.
- A notification toast (`notifier = true`) no longer stays on screen when zellij is slow
  to show it: the timer that hides it always starts.
- `phosphor services` in a narrow pane cuts a unit's line by what you see, not by its color
  codes: at small widths the unit's name used to vanish, leaving only its dot.

## 1.6.3 — a dispatcher that only dispatches

- A crash in `phosphor notify` now leaves its traceback in deck.log, like every other
  command's. Behind that: `notify` and the session commands (`restart`, `up`, `down`,
  `attach`) moved out of the `phosphor` dispatcher into `lib/notify.py` and
  `lib/session.py`; the dispatcher is now just a table of commands.

## 1.6.2 — one way to run things

- `phosphor setup` and `phosphor doctor` hand a host's ssh alias to ssh as one argument,
  never through a shell, and `phosphor update` says a missing git or rsync failed instead of
  stopping with a Python traceback. Behind that: every part of Phosphor now finds zellij,
  runs a command and opens a non-interactive ssh the same way (`lib/proc.py`).

## 1.6.1 — one list panel

- `phosphor screens` asks y/n before kicking a screen (`x`) or changing a kind's deck (`o`),
  like the services and containers panels, instead of wanting the key pressed twice. Rows
  and keys answer a tap, and the list refreshes on its own every few seconds.
- `phosphor review` asks y/n before dropping a branch's worktree (`x`), which loses anything
  changed there. Its rows and keys answer a tap, the diff opens in the same pager as the
  other panels, and the list refreshes on its own once a minute.
- `phosphor store` works like the other panels: its rows and keys answer a tap (category
  titles aren't picked), `d` asks y/n on the panel's own line, `/` types the filter on that
  line too (Enter keeps it, Esc leaves it as it was), and Esc quits once nothing is
  narrowed.
- The workspaces panel (`phosphor workspace`, `z` in the DECK tab) asks y/n before removing
  one (`x`), saying when uncommitted or unpushed work goes with it, instead of wanting `x`
  pressed twice. Its keys answer a tap too, and the git state refreshes on its own.
- `phosphor tabs` (`b` in the DECK tab) is one panel instead of a menu per tab: `f` forgets
  the picked tab after a y/n, `K`/`J` move it (the pick follows it), `o` reopens a closed
  one. Rows and keys answer a tap, and open/closed refreshes on its own. Moving the
  profile's last tab right now really goes past a tabs.d tab next to it, instead of saying
  "moved" and leaving it where it was.

## 1.6.0 — solid ground

- The profile's backups (`deck.toml.bak`, `.bak.2`, `.bak.3`) now keep the profile's own
  permissions: a profile you keep `chmod 600` because it holds a token no longer leaves a
  copy anyone on the machine can read. `phosphor security` also finds the backups of a
  symlinked profile, next to the file the link points to.
- A date where the profile expects one of a few words (`graphs = 2026-01-01`) is a warning
  in `phosphor gen` and `phosphor doctor` again, not a crash.

## 1.5.5 — profile keys checked

- A misspelled or misplaced key in the profile is no longer silently ignored: `phosphor gen`
  and `phosphor doctor` name it and guess what you meant ("[deck] unknown key thme: theme?",
  "[tts] unknown key enable: enabled?"), and say when a value isn't one of its choices
  (`theme = "p1"`) or a true/false is written as a string (`web = "true"`). Files in
  `tabs.d` are checked too. Warnings only: gen still writes everything else.
- The manual now documents `url` in `[[ci.pipelines]]`, for a GitLab of your own.

## 1.5.4 — zellij pinned to the tested version

- The installer now fetches zellij in the version Phosphor is tested with (0.45.1, set in
  `share/versions.json`) instead of the newest release, so a new zellij can't break a fresh
  install before anyone has tried it. `PHOSPHOR_ZELLIJ=latest` (or a version) overrides it;
  `phosphor doctor` says when the zellij you have isn't the tested one. CI still runs the
  deck's checks against zellij's newest release, as an early warning that never blocks.

## 1.5.3 — one door for profile writes

- Every command that edits your profile (`setup`, `init`, `keep`, `tabs`, new tabs, `screens`,
  shortcuts, `tunnels`, `web`, `push`, `tts`) now writes it the same way: only a result that
  parses, never over a change another phosphor command made since it read the file (it
  says so and writes nothing), and whole, through a temp file swapped in, so a kill or a
  full disk mid-write can no longer leave a truncated profile. A symlinked `deck.toml`
  stays a symlink, and its permissions are kept.

## 1.5.2 — a lighter AGENTS.md

- AGENTS.md is now the rules for assistants, the concepts and an index of the manual (each
  page with its sections) instead of the whole manual: about 200 lines instead of 2000. An
  assistant that loads it on every turn (Claude Code's CLAUDE.md does) costs far less, and
  reads the manual page a task needs from `doc/manual/`.

## 1.5.1 — demo machines with a real ssh alias

- In `phosphor demo`, FLEET's `s` (a shell) and `l` (its logs) open on a made-up machine whose
  name is also a `Host` alias in your `~/.ssh/config`, so a recording can point it somewhere
  real; every other demo machine still says it isn't real.

## 1.5.0 — security, digest, read, and the fleet up close

- `phosphor triage`, `read --ask` and `digest` flag a piped installer however it's spelled:
  `| /bin/bash`, `| sudo -E bash`, `| env sh`, or a script piped into `python3`, `perl`,
  `ruby` or `node` used to go through without a word (`| python3 -m json.tool` still doesn't
  count).
- `[push]` with the voice clip: when the clip fails to upload (the server out of space, a slow
  link), the notice still goes as text. It used to be lost unless the server said no outright.
- `o` in `phosphor screens` on a screen that says a kind that can't be one (`my-tablet`: a kind
  is lowercase letters and digits) says so, instead of writing a `[screens.KIND]` block the deck
  ignores.
- `phosphor glance --serve` answers each request on its own, so a gadget that connects and
  stalls doesn't hold the others up.
- `phosphor read` cleans what a server says in an error before printing it, like the rest of
  the page.

## 1.4.18 — read the web from the deck

- `phosphor read`: a web page as plain text, in the terminal. Give it an address and it keeps
  the page's own text -- headings, paragraphs, lists, code blocks -- without the menus, cookie
  banners and scripts around it, in the pager (or printed, piped). Give it words instead and it
  searches the web (DuckDuckGo) and lets you pick a result to read. `--ask "how do I..."` hands
  the page to whichever assistant `phosphor ask` would pick, fenced as data and with no tools,
  the same guard as triage. Nothing to install, no browser. Also from the `+` menu: whatever you
  type after `/` ends with "search the web for it", which opens a READ tab.

## 1.4.17 — the glance for a gadget

- `phosphor glance --serve`: the glance as JSON over HTTP, for a gadget on a shelf that can't
  ssh -- an ESP32 with an e-paper, a Pi Zero with a small OLED. One GET with a token gets a
  red/amber/green `status`, the host that needs you most, and the counts of mentions, todos and
  dirty workspaces. Read-only, tailnet only (the LAN without one), the token kept so a flashed
  gadget survives restarts (`--new-token` replaces it). `phosphor glance --json` prints the same
  thing in a terminal. To keep it up, a tab of its own (see screens in the manual).

## 1.4.16 — the day in one note

- `phosphor digest`: the last day in one note. Commits in your projects folder, a host that went
  down or ran hot (FLEET's 24-hour history), the notes you took, the todos you finished and the
  ones still open are spread over places nobody reads together; digest gathers them, hands them
  to whichever assistant `phosphor ask` would pick, and writes its answer at the top of the
  notebook as "digest YYYY-MM-DD", so the next session starts from it. Only when you run it (a
  cron line makes it nightly); it goes in fenced as data to an assistant with no tools, the same
  way triage does, and `--print` shows what it collected without sending anything.
- A todo marked done now says when (`done 2026-10-06 21:40`, its last line in the archive), so
  "done today" means today; restoring it takes that line back out.

## 1.4.15 — triage with guardrails

- `phosphor triage` treats what a host says as data, not orders. The snapshot is log lines and
  unit names anyone on that machine can write, and one of them could try to talk the assistant
  into a "fix" like `curl … | sh`. Now the snapshot goes in cleaned and fenced between markers made
  fresh each run, with the assistant told it's data, never instructions; the assistant runs with
  no tools (claude `--tools ""`, gemini and agy in plan mode, codex's read-only sandbox, aider
  `--dry-run`), so it has nothing to act with; and its answer is cleaned too, then read for
  commands that do real damage (a piped installer, `rm -rf /`, a new ssh key, a firewall turned
  off, a new user...), listed at the end under "check before running anything". Nothing in triage
  ever runs what the answer suggests.

## 1.4.14 — a security audit

- `phosphor security`: doctor says whether the deck works, this says how exposed it is. The brain
  holds keys into every machine, so it looks at what would hand them to someone else: a profile or
  backup others can read while it holds a token (or a public ntfy topic), private keys or `~/.ssh`
  open to others, the fleet's ssh servers (root or password logins, empty passwords, StrictModes
  off -- the brain's own included), a tunnel or the web client listening beyond 127.0.0.1, anything
  on `tailscale funnel`, and the session's sockets. Each finding says what to run; it changes
  nothing. Also in the commands menu.
- FLEET's ssh connection sockets now go in a folder only you can open, when it's first made.

## 1.4.13 — containers from the fleet

- A container that fell over no longer needs a shell to bring it back: pick a machine's card in FLEET
  and press `c` (or tap it on the bottom line) for its containers -- docker, or podman -- running ones
  first, one that exited with an error in red. Pick one: `l` reads its last 300 log lines, `r`
  restarts it, `s` starts or stops it, each asking first. Also `phosphor containers HOST` on its own,
  and in the commands menu. Over the same ssh FLEET already uses; nothing is installed on the host.

## 1.4.12 — the fleet remembers the day

- FLEET remembers the day: pick a machine's card and press `h` (or tap it on the bottom line) for its
  last 24 hours -- CPU, RAM, temperature and its fullest disk, a sparkline each, with the day's peak
  and when it was, and a red `·` where it was down. So a box that ran out of memory or ran hot at
  4 AM still says so in the morning, no Prometheus needed. The deck's fleet keeps it from the readings
  it already takes (each host's peaks every 5 minutes, in `~/.cache/phosphor/history.json`); nothing
  new runs on your machines. `phosphor demo` comes with a day already recorded.

## 1.4.11 — one host at a time

- `phosphor broadcast --rolling`: one host at a time instead of all at once, the brain last,
  stopping at the first one that doesn't answer 0 and naming the hosts it never got to -- so an
  update that goes wrong breaks one machine, not the whole fleet. `--pause S` waits after each
  host and checks it still answers ssh before going on (a restarted service, a reboot). On a
  terminal it asks before each next host; with `--yes` it goes on by itself while they keep
  answering 0. Its ask screen offers the same choice after the command.

## 1.4.10 — the tools the + menu missed

- `phosphor demo`'s notebook now lives with the rest of its state, so `phosphor demo --stop`
  (and every new demo) wipes it, as the manual says: it used to sit in `~/.cache/phosphor/demo`
  and keep every note any demo ever took.
- `phosphor demo` builds its tabs from its own `profiles/demo-tabs.d`, never from your
  `~/.config/phosphor/tabs.d`: a recipe you had added used to show up in the demo, and the
  demo's own extra tabs never did.
- `/` in the + menu finds btop, gping, ctop and yazi too, the tools phosphor installs itself:
  it only searched the store's catalog, which doesn't list them.
- Alt-r, then **d**, puts back a tab that comes from `tabs.d` (a recipe's, or one you dropped
  in): it used to leave your changes in place without a word.
- gping, picked with Alt-r's **r** or in a + → layout pane, pings your fleet's hosts, as the SYS
  tab's does: it started with none and ended at once.

## 1.4.9 — update knows what the deck runs

- `phosphor update` no longer says "nothing to refresh, no restart needed" when the code had
  already changed on disk before it ran (a `--no-restart` update, a `git pull` by hand, a commit
  in the clone the deck runs from): it compares against the code the deck started with, so those
  changes get their pane refresh or their real restart. The first update after this one restarts
  the deck, since it has no record of what the deck started with yet.

## 1.4.8 — pending updates on the fleet

- A FLEET card says how many updates its machine has pending, in amber when some are security
  updates; `phosphor glance` calls those out too. Counted from what apt, dnf, apk or Arch's
  `checkupdates` (with `arch-audit` for the security ones) already know, in the background and
  never with the package lock, so a poll stays as fast as before; counted again after an
  upgrade or an `apt update`, or every 6 hours. Nothing to install on the hosts.
- An installed `phosphor-fleet-poll` (the optional Rust poller) built from an older collector no
  longer hides what the newer one reads: it was never replaced by an update, so a deck that got
  it early kept polling without the CPU temperature, battery, SMART or these updates. FLEET now
  notices and polls with its Python poller instead (`phosphor logs fleet` says so).

## 1.4.7 — text from outside is text

- Text that comes from outside the brain no longer reaches a screen as terminal commands: a
  fleet host's readings, its logs in `phosphor tail`, chat notifications, the adjutant's
  events, `phosphor broadcast`'s output, CI and review data. Escape sequences in them (one that
  writes the clipboard of every screen on the deck, clears or retitles a pane, or reverses a
  line's text) are dropped; plain colors in logs stay. A compromised machine in the fleet, or
  anyone who can get a line into a container's log, can't reach your terminals through the deck
  anymore. An ssh shell on that machine is still a real terminal, as any ssh is.

## 1.4.6 — recipes bring their programs

- `phosphor recipe NAME` brings what the bundle's panes run, not just its tabs: it says which
  programs aren't installed yet and how to get each one (`npm install -g ...` for the assistant
  CLIs, your package manager for neomutt and newsboat), and offers to install the ones
  `phosphor store` carries (gomuks, for `bubble`) -- no sudo, and only after you say yes.
  `phosphor recipe` alone shows what each one still needs. `--remove` never uninstalls anything.

## 1.4.5 — change a screen's deck from phosphor screens

- `phosphor screens` (`v` in the DECK tab) changes how a screen sees the deck, right from its
  row: `o` twice on a tablet in a deck of its own makes every tablet share this deck again (its
  `[screens.tablet]` block comes out of the profile, its session and panes close); on a screen
  that says a kind but shares the deck, it gives that kind a deck of its own, with every tab.
  Before the second press it says what that costs (its panes start a second time); the screens
  of that kind reconnect where they now belong by themselves, and the profile keeps a backup.
  The list also shows which kind a screen says it is: `deck (phone)`.

## 1.4.4 — a screen shares this deck or gets its own

- `phosphor setup` → "connect a phone or tablet" now asks how that screen sees the deck: sharing
  this one (nothing changes), or a deck of its own for its kind (`[screens.KIND]`: the kind and
  which tabs), and prints what to run on the screen. Before you pick, it says plainly what a deck
  of its own costs: every pane it keeps runs a second time, assistants included. The same step
  drops a kind's block again. `phosphor phone` says it too.

## 1.4.3 — memory per tab and pane

- `phosphor mem`: how much memory each tab and pane of the deck takes, heaviest tab first --
  everything a pane started counts toward it (an assistant's workers, a shell's children), each
  kind of screen's deck shows under its own name, then zellij itself and the machine. For a
  brain short on RAM: which tab to close, or which screen kind's second deck costs too much.
  Also `M` in the DECK tab and in `phosphor commands`. Read-only.

## 1.4.2 — a pushed notice carries its voice

- A pushed notice carries its voice: with `[tts]` and `[push]` both on, the words the brain
  speaks go along to the phone as an audio attachment in the ntfy app -- the brain is often in a
  rack where nobody hears it. Rendered once, played on both ends. `[push] clip = false` keeps it
  text only; a self-hosted ntfy needs an attachment cache for it (see profile), else it gets the
  text as before.
- GLaDOS voice failing (a missing PortAudio, a broken venv) no longer means silence: the notice
  is spoken in the synth voice instead, as when GLaDOS isn't installed.

## 1.4.1 — an EGA theme

- New theme: `ega`, the 16 colors of an old PC's EGA card -- light grey text, bright green
  and cyan, blue rules. The only theme in more than one hue: `phosphor theme` previews it
  next to the others, and gen carries it to zellij, yazi, btop and gping like the rest. In
  the browser (`phosphor web`) programs get the real 16-color EGA set instead of shades of
  one phosphor. The site's color picker has it too.

## 1.4.0 — a deck for each screen

- Stable channel: everything from 1.2.1 to 1.2.22 lands at once -- the 1.3 and 1.4 roadmaps
  together. The highlights: a deck for each kind of screen (`[screens.KIND]` in the profile,
  `phosphor screen --as KIND`), so a phone, a tablet or an e-ink reader gets its own tabs and
  stops squeezing the desktop; tested on a phone, a Pi with a 7" touch screen and no keyboard,
  and a Pi with a 3.5" LCD. Everything from inside the deck: `phosphor services` and `phosphor
  review` panels, commands that ask for what they need instead of quitting, panels you can act
  from (ssh, tail or triage a fleet card), `/` in the `+` menu searches everything, a DECK tab
  that follows the screen's width, `phosphor workspace rm`, `phosphor usage` for your AI plans,
  `phosphor screens` to see and kick attached screens, slower animations for a screen behind a
  tailscale relay, and every tap a touch screen needs. `phosphor CMD --help` only ever explains.
  Plus the fixes from an outside audit, below. The per-patch notes further down have the details.
- `--help` after another option (`phosphor note --kind idea --help`) explains the command
  instead of running it: that one wrote a note titled "--help". `phosphor tail`, `broadcast`,
  `send`, `run` and `help` answer `--help` with a zero exit, like the rest.

## 1.2.22 — the adjutant keeps its size

- The adjutant's face no longer grows into a poster on a wide screen. It stops at the size a
  Pi's 7" screen shows in SYS (28 columns) and sits in the middle of a bigger pane, its box
  wrapped around it; a phone or a narrow pane still gets it as large as fits.

## 1.2.21 — a touch screen is never stuck

- A touch screen with no keyboard is never stuck. The `+` menu's "close this tab" is a row
  you can tap (before, only q or Esc closed it, so a stray tap on `+` left a "Tab #5"
  behind), and a pane that ended takes a tap on "open it again", "close this tab" or "see
  the log" -- before, only a kept tab's prompt did. The manual's screens page has a section
  on setting up a touch screen.

## 1.2.20 — --help explains, never runs

- `phosphor CMD --help` (or `-h`) now explains the command and does nothing else, for every
  command. Before, most of them just ran: `phosphor note --help` wrote a note titled
  "--help", and `phosphor restart --help` would have restarted the deck.

## 1.2.19 — the adjutant fits a phone

- The adjutant in SYS takes a quarter of the row (`size = "25%"`) instead of a fixed 34
  columns, so on a phone fleet's cards get most of the width. It also draws inside a pane of
  any width now: below 20 columns it used to overflow. New profiles get this; an existing one
  keeps its `size = 34` until you change it in your SYS tab (then `phosphor gen && phosphor
  restart`, or `f` in the DECK tab).

## 1.2.18 — fleet fits a phone

- FLEET no longer breaks its cards into wrapped lines on a narrow pane: on a phone, the adjutant
  beside it in SYS leaves fleet ~20 columns, and a card used to keep 24 at least. Cards now
  narrow to the pane, and a line too long for one is cut instead of spilling onto the next.
- The README's screenshots show today's SYS tab (fleet and the adjutant), on a desktop, a phone
  and the paper theme.

## 1.2.17 — screens kick over ssh

- `phosphor screens`: `x` really kicks a screen that came in over ssh (a phone, another
  computer). It used to answer "not allowed to signal": the pid `who` gives is sshd's own,
  which runs as root; the kick now ends that login's part that runs as you.

## 1.2.16 — screens through a relay

- A screen that reaches the brain through a tailscale relay (DERP) no longer freezes: while one
  is attached, that deck's pulse and adjutant draw one frame a second instead of ten.
  `phosphor screens` marks such a screen "relay".

## 1.2.15 — taps and search in NOTES

- NOTES no longer closes when you tap a note: a tap on the list ended the tab with a TypeError
  (the tap's row was compared with the wrong thing). The "errors when clicking in NOTES".
- Searching NOTES (`/`) no longer closes the tab when a note with a body doesn't match by title;
  the search now really looks inside the body, as it always said.

## 1.2.14 — crashed panels keep their traceback

- A phosphor panel that crashes (NOTES, fleet, the DECK tab...) now leaves its traceback in
  `phosphor logs`, and `l` on its "ended" pane shows it. Until now the log only said "exit 1"
  and the reason scrolled off with the pane.
- NOTES no longer crashes reading a notebook with a broken character in it -- one being written
  at that very moment by `phosphor note` or an assistant, or a hand edit -- or on a machine whose
  locale isn't UTF-8: the notebook is always read and written as UTF-8, and a bad byte shows as
  one odd character.

## 1.2.13 — panels stop echoing the mouse

- Moving the mouse or the wheel over the CI, Prometheus, usage, glance or pulse panels no longer
  scribbles over them: they echoed whatever reached their pane (zellij sends the wheel as arrow
  keys) until the next redraw. They draw now without echoing anything typed into them.

## 1.2.12 — usage panel, SYS layout, DECK tab f

- `phosphor triage` of the brain no longer times out when a machine of the fleet is down: its disk
  section skipped nothing, so `df` waited on that machine's `~/fleet` mount. Network mounts are left
  out now, and `df` gets five seconds at most.
- The DECK tab's `f`: when gen went through but the deck didn't restart, the status line used to go
  quiet with the change still not showing, and `f` did nothing any more. Now it says "applied, the
  deck hasn't restarted yet: f restarts it" until the deck really restarts, and each step's answer
  goes into the deck's log (`phosphor logs panel`).
- `phosphor usage`: how much of your Claude Code plan (the 5-hour window and the week) and your
  Antigravity quota (Gemini, and its Claude/GPT pool) you've used, as bars with the time until each
  refills. It reads the token each CLI already keeps and asks that provider; it never refreshes one.
  Put it in a tab like any panel: `{ cmd = "phosphor usage" }`.
- The adjutant reports the fleet's health: when idle, its status line reads `· listening · nominal ·`
  (a disk filling up in amber, a host down or a full disk in red) instead of plain `listening`, with its helmet lights
  matching the warning level. Default profiles now place the adjutant in the SYS tab beside `fleet`,
  replacing the separate synthetic `pulse` wave (which stays available as a standalone command).
- The adjutant has a new face: a woman in profile, half machine, with the helmet's cables and amber
  lights. It's drawn at whatever size its pane has (it used to be a fixed 40-column grid of
  characters), in half blocks and the colors of your theme; the lights pulse, turn red on an alert,
  the eye blinks, and a new message breaks the picture up into static. It follows `theme` (paper
  inverts it). `phosphor face IMAGE --bitmap [--closed IMAGE] [--px 96] [--crop WxH+X+Y]` makes one
  of your own the same way; the character faces still work (`phosphor adjutant --face NAME`).
- `phosphor face` takes a whole frame out of an animated GIF that was optimized (only the changed
  rectangle is stored per frame): the faces it made from those were partial pictures. It also
  writes to the data folder the adjutant reads (`PHOSPHOR_DATA` was ignored).
- A screen can leave panes out: `skip = ["phosphor pulse"]` in its `[screens.KIND]` block drops
  those panes from its tabs (a tab left with none goes too; a split left with one becomes that
  pane). For a small or slow screen, like a Pi's touch display, that doesn't need the animated
  panes: `pulse` and `adjutant` redraw all the time, and zellij handles them even on a tab you
  aren't looking at.
- `phosphor update` now says when your DECK tab still has the key guide beside the panel (a
  profile from before the panel took the whole tab; `gen` never rewrites a profile): one line
  after the install, pointing at **1** in the DECK tab, which makes it one pane.

## 1.2.11 — a deck for each kind of screen

- A deck for each kind of screen. A phone and a desktop looking at the same tabs squeeze each
  other, since a tab fits the smallest screen on it. Now a `[screens.phone]` block in the profile
  (which tabs, the one you land on, its theme and graphs) gives phones a deck of their own, next
  to the main one: the same notebook, fleet, files and workspaces, laid out for that screen. The
  phone kit's `deck` already says it's a phone (run the kit again on a phone set up before);
  `phosphor screen --as eink` does the same for an e-ink reader or a Pi on a shelf, and `deck
  --screen KIND` works from anything with ssh. `phosphor restart` takes every screen's deck along,
  `phosphor screens` says which deck each screen is in, and `phosphor doctor` checks the blocks.
  Without a block, everything stays as it was.

## 1.2.10 — a warm-up on the way in

- Coming into the deck now starts with a second of warm-up, like an old monitor powering on:
  a dot, a line, the name glowing and settling into your color, and which deck and version
  you're walking into. Any key skips it (and isn't typed into the deck). It stays away when the
  same screen reconnects within a minute (a phone's dropped link), on the `paper` theme, and
  with `splash = false` in `[deck]`.

## 1.2.9 — one header for every panel

- Every panel now opens the same way: its name, what it is and a count on one line, a rule under
  it, and no box around the whole screen (notes, store, keys, review, screens, services,
  mentions, prom, ci, the + menu). Cards look the same everywhere too: the name bright on the top
  border, its state on the right, including the fleet's machine cards.

## 1.2.8 — remove a workspace

- A workspace you're done with can go now: `x` twice in the workspaces panel (`z` in the DECK
  tab), or `phosphor workspace rm NAME`. Its tab leaves your profile and closes, and its folder
  moves into `~/.local/share/phosphor/trash` rather than being deleted, so a dirty one's
  uncommitted work can still be brought back.

## 1.2.7 — the DECK tab uses a wide screen

- The DECK tab on a wide screen spreads its cards over as many columns as still show every
  action's note (two at 200 columns, three at 240), instead of one long column stretched across
  the whole width with the right half empty.
- `phosphor demo` no longer shows this machine's own workspaces (it has a projects folder of its
  own under `demo-state`), and its DECK tab no longer warns "watchdog OFF": the demo never has one.

## 1.2.6 — one pane is 1

- The DECK tab's "this tab in one pane" is `1` now, not `D`: `D` and `d` (doctor) told apart only
  by Shift, which on a phone keyboard is one slip away.

## 1.2.5 — the DECK tab follows your screen

- The DECK tab is one screen of cards that follows the width you look at it from: one column on
  a phone (arrows or two fingers scroll it), two or more on a tablet or a computer, each action
  with a line about it once there's room. The actions come in groups (screens, machines, work,
  tabs & keys, upkeep), and the deck's state is a card of its own: a tap on "web off" or
  "tunnels 1/2 up" opens it.
- The key guide that sat beside the panel is `?` now, so the panel gets the whole tab. A profile
  from before keeps its two panes until you say so: the deck card offers **D**, which writes the
  tab as one pane (a backup is kept) and `f` applies it.

## 1.2.4 — one place to find anything

- `/` in the `+` menu (also a row to tap, "search everything...") finds anything in one place:
  the tabs you have open, the menu's own entries, your workspaces, the tools you've installed and
  every phosphor command. Type a few letters -- every word counts, in names and descriptions --
  then Enter (or a tap) goes to that tab, opens it, or runs it; a command that could change
  something shows its usage instead, as in `phosphor commands`.
- The `+` menu's first twenty openings end with one line of the deck's own keys (edit tab, note,
  zoom, tabs, leave), as your `[keys]` has them, for someone who's never seen the deck; then it
  stops. The DECK tab keeps the whole list.

## 1.2.3 — panels you can act from

- `phosphor services` is something you act from now, not only look at: pick a unit (j/k or a
  tap), `l` reads its logs, `r` restarts it and `s` starts or stops it -- both ask first. A system
  unit goes through sudo, whose password prompt shows as usual; the deck's own service and timer
  are left to `phosphor restart`. `--once` and a pipe still print a plain frame.
- `phosphor workspace`, on a terminal with nothing after it, is a panel: every workspace with its
  git state (dirty, ahead, behind), Enter opens its tab, `d` shows its diff (and what isn't
  pushed), `n` makes a new one. Also `z` in the DECK tab. `phosphor workspace list` still prints.

## 1.2.2 — commands that ask instead of quitting

- Commands that ask instead of quitting: run with nothing on a terminal -- or with Enter in
  `phosphor commands` -- `ask`, `broadcast`, `send`, `clip`, `receive`, `triage`, `face`, `push`,
  `tts` and `trace` open a small screen for what they need, by key or by tap. `ask`: a box for the
  question, the notebook or not, the answer in a pager. `broadcast`: the hosts to tick (or a
  whole role), the command, then the usual confirmation. `send`, `clip`, `face`: the file, walked
  to by folders with `~` and `~/fleet` one key away. `receive`: once the file lands, `y` opens it
  in yazi. `triage` with nothing flagged: any host. Piped or with arguments, nothing changes.
- `push`, `tts` and `trace`: their status, and on or off one key away -- also from the DECK tab's
  new `n` (notices & traces). New: `phosphor push on|off` (on with no topic makes up a long random
  one) and `phosphor trace off TOOL`.
- A line you type into the deck's screens (the search in `phosphor commands`, the new ones) takes
  a paste whole; before, only its first character got through.

## 1.2.1 — the blind spots: services, review, theme one tap away; install without git

- `services` and `review` open from the `+` menu (review when `glab` or `gh` is installed) and
  from the DECK tab (`y` and `x`). Outside a GitLab or GitHub repo, review asks which folder,
  the same way an assistant does.
- `theme` has its own key in the DECK tab, `o`; `m` is now "machines & setup".
- Installer: `curl … | sh` run from a folder that happens to hold a file called `phosphor` no
  longer installs that folder instead of Phosphor.
- Installer: a machine without git downloads the release tarball instead of stopping. Running
  the installer again, or `phosphor update`, brings the newer one the same way.

## 1.2.0 — the fleet up close: broadcast, health, theme, a guided tour

- Stable channel: everything from 1.1.1 to 1.1.14 lands at once. The highlights:
  `phosphor broadcast` (one command on the whole fleet, asking first); the FLEET panel shows CPU
  temperature, battery and disks failing SMART, and `s`/`l`/`t` ssh, tail or triage a picked
  card; `phosphor theme` picks the deck's color with a preview; `phosphor demo --tour` guides a
  first look; `phosphor commands` searches every command with `/`; `phosphor ask -c` sends the
  notebook's latest decisions along; an assistant from `+` asks which folder it starts in; a
  pushed notice opens the deck in the browser when tapped; unconfigured panels explain
  themselves; `phosphor update` never hangs on a silent pull. Plus the fixes from an outside
  audit (1.1.14). The per-patch notes below have the details.

## 1.1.14 — fixes from the 1.2 audit

- Fixed: `c` in NOTES (a CHAT tab from a note) opened the tab and then crashed the notes
  screen.
- Fixed: `phosphor triage HOST --assistant NAME` ignored the assistant when it came after the
  host; it now works on either side.
- Fixed: with `[notes] folder` set, "prepare notes" in mentions wrote WORK NOTES outside that
  folder, where `phosphor notes --book work` never looked.
- Fixed: a `phosphor update` whose pull timed out left git's ssh or credential helper running.
- `phosphor demo` keeps its temporary layouts and chat briefs in its own state too, and its
  WORK NOTES there instead of the machine's.
- `phosphor version` recognizes a source folder that is a git worktree.

## 1.1.13 — a pushed notice opens the deck

- A pushed notice now opens the deck: with browser access on (`phosphor web on`, over
  tailscale), tapping the notification in the phone's ntfy app -- or its "open the deck"
  button -- opens the deck's address in the browser. Nothing changes with browser access off.
  `open_web = false` in `[push]` leaves the button out; `phosphor push` says whether it's there.

## 1.1.12 — phosphor theme: the color, previewed

- New: `phosphor theme` picks the deck's color with a preview. Moving through p31, p3, p4 and
  paper (arrows, j/k, a number or a tap) paints a small deck -- tab bar, fleet cards, a note --
  in that phosphor, on its own background, before anything is written. Enter keeps it, runs
  `phosphor gen` and asks before restarting; q leaves the profile as it was. `phosphor theme
  NAME` sets it straight away, `--list` shows them. `phosphor setup`'s "change the color" (m in
  the DECK tab) opens the same picker.

## 1.1.11 — FLEET: temperature, battery, SMART

- New: FLEET cards show the CPU's temperature, a laptop's battery, and whether a disk says it's
  failing SMART. Temperature and battery come straight from the kernel, nothing to install. SMART
  needs `smartctl` on that machine, answering without a password (you ssh in as root, or a
  sudoers `NOPASSWD` rule for it); it's asked every 30 minutes at most, never wakes a sleeping
  disk, and a machine where it isn't allowed is left alone for a day. A disk that starts failing
  pushes and speaks up like a host going down; `phosphor glance` also calls out a CPU at 90°C or
  more and a battery at 10% or less that's running down.

## 1.1.10 — FLEET: s ssh, l logs, t triage

- New: keys in the FLEET panel. Pick a machine's card with the arrows, Tab or a tap, then `s` opens a
  shell on it, `l` its logs (the same as `phosphor tail`) and `t` a `phosphor triage`, each in a tab of
  its own. The keys show on the panel's bottom line, and tapping them works on a phone. Nothing on the
  host changes; Esc lets go of the card.

## 1.1.9 — phosphor ask -c

- New: `phosphor ask -c` sends your notebook's five latest decisions and summaries along with
  the question, so "why did we drop X" or "what's left on the sync work" has something to go
  on. Only when you ask for it: those notes go to the assistant's provider too.

## 1.1.8 — phosphor commands: / searches

- New: `/` in `phosphor commands` (`e` in the DECK tab) searches every command at once, by
  name or by a word from its description -- `/logs`, `/tailnet` -- instead of guessing which
  category it's in. A command whose name matches comes first.

## 1.1.7 — phosphor demo --tour

- New: `phosphor demo --tour`, the demo with a guide. A small floating pane on every tab walks
  you through the deck by doing: go to a tab, write a note with Alt-j, open a tab with Alt-n,
  keep it with Alt-r. Each step moves on once it has actually seen you do it; Enter steps the
  guide aside so your keys reach the deck, and it comes back by itself.
- Fixed: inside `phosphor demo`, saving a tab with Alt-r wrote into the repo's demo profile and
  ran a real `phosphor gen` with it, rewriting this machine's own layouts and keys with the
  demo's. The demo now runs from a copy of its profile, and `gen`, `up`, `restart`, `down`,
  `setup` and `update` refuse to run on a demo profile.

## 1.1.6 — An assistant asks which folder it starts in

- New: an assistant from the `+` menu (or Alt-n) asks which folder it starts in: here, any
  folder of your projects folder (workspaces marked as such), or another one you type (`~` and
  relative paths work). Folders typed by hand come back in that list next time. The tab takes
  the folder's name, and "keep this tab" keeps that folder. Before, an assistant only ever
  started where the menu was opened, and a project of your own meant typing the whole command.

## 1.1.5 — Unconfigured panels explain themselves

- A panel with nothing set up yet explains itself instead of looking broken. `phosphor prom`
  without `[prometheus]` used to draw four "Connection refused" cards against a Prometheus you
  never said you had, and `phosphor ci` without pipelines showed two strangers' example
  pipelines, one of them failing. Both now say what they are, the profile lines that turn them
  on, and where their tab came from and how to take it out. They also reread the profile on
  their own: save it and the panel picks it up, no restart.
- `phosphor recipe --remove NAME` takes a recipe back out (its tabs.d file, plus any place
  `phosphor tabs` gave its tabs). Before, nothing did: `f` in `phosphor tabs` only un-places a
  tabs.d tab, and it kept coming back.
- An empty `phosphor mentions` says where notifications come from (your chat client's hook,
  `phosphor mentions --setup` for matterhorn, `phosphor mention-hook` for anything else),
  instead of only "nothing yet".

## 1.1.4 — GitHub's dev and main stop diverging

- The GitHub mirror's `dev` no longer shows as "ahead of and behind" `main`: a stable
  release now fast-forwards GitHub's `main` to `dev` instead of squashing onto each branch
  separately, and the next release folds the old, diverged `main` into `dev` once.

## 1.1.3 — DECK tab: q goes back everywhere; a hand-edited profile says so

- Fixed: `phosphor gen` wrote everything and then crashed with a traceback when zellij wasn't
  installed yet; it now says "next: phosphor up" like any other first run.
- New: a hand edit of `deck.toml` (or a `tabs.d` file) no longer goes unnoticed. `phosphor gen`
  remembers the profile it read; when it no longer matches, the DECK tab's status line says
  "profile changed: f applies it" (`f`, or a tap on that line, asks first, then runs `phosphor
  gen` and `phosphor restart`) and `phosphor doctor` warns. Never applied on its own: a restart
  closes every pane. It starts after your next `phosphor gen`.

- Fixed: in the DECK tab, `q` went back from some actions (commands, screens, store, tabs...) but
  typed a q into others (phone, keep, triage, doctor, logs, update, restart, manual, web), which
  only took Enter. Now every action goes back with `q`, Esc or Enter, and says so the same way
  ("q · Enter: back"). Same after a command run from `phosphor commands`.

## 1.1.2 — phosphor broadcast: one command, the whole fleet

- New: `phosphor broadcast -- COMMAND` -- one command on every machine of the fleet at once, over
  ssh, in parallel: each host's output under its own header, with its exit code and how long it
  took, and a line saying how many answered 0. `--host NAME` (repeatable) and `--role ROLE`
  narrow it down; the brain runs it locally, viewers and `fleet = false` hosts are left out. It
  can change anything on those machines, so it shows the command and the hosts and asks first;
  without a terminal it refuses unless `--yes` is given.

## 1.1.1 — update never hangs on a silent pull; the wizard stops offering itself

- Fixed: `phosphor update` could hang forever and silently on its `git pull` (a dead link, a
  credential helper waiting on a window nobody sees): the pull ran with its output hidden and no
  time limit. Now git's own output and prompts reach you, and a pull with no answer in two minutes
  stops and says so, installing nothing. `phosphor update FOLDER` on the installed copy itself is
  a plain update instead of an error, and a clone whose `.git` is a file (a worktree) counts as one.
- Fixed: `phosphor init` (and `phosphor setup`'s "add a machine") could offer the machine running
  the wizard back to itself as a separate fleet candidate -- its own Tailscale peer entry shows
  up under a short Tailscale name (`titan`) that can differ from the brain's own name (the system
  hostname, `titan.example.lan`), and a `~/.ssh/config` alias pointing back at this machine's own
  hostname or IP wasn't checked at all. Accepting it produced a self-ssh host whose mount unit
  crash-looped forever and, when it was the only `work` host, made the default WORK tab hang on
  every `deck` attach. Machine discovery now reads `tailscale status --json`, which separates this
  machine (`Self`) from the rest (`Peer`) explicitly instead of parsing plain text and matching by
  IP, and checks `~/.ssh/config` aliases against this machine's own hostname, FQDN and IPs the
  same way it already drops a code forge.

## 1.1.0 — tail and triage: the fleet talks back

- New: `phosphor tail HOST [SERVICE]` and `phosphor triage [HOST]` -- stream a fleet host's logs
  (`journalctl`/`docker`/`podman`) or get a deeper diagnostic snapshot piped to whichever AI
  assistant CLI is installed, without hand-typing the ssh alias or the exact command. `triage`
  with no `HOST`, on a real terminal, opens an arrow-key picker over whatever the fleet panel is
  flagging; both also got a key in the DECK tab (`j` tail, `g` triage).
- New: the fleet panel now catches a failed systemd unit or a pending reboot on an otherwise-ok
  host, not just one that's fully down or low on disk -- alerted the same way a host going down or
  coming back already is. `agy` (Antigravity CLI) joins the assistants phosphor already knows
  everywhere (`ask`, `workspace`, the + menu, chat from a note).
- Fixed: `phosphor run --reconnect` hammered a dropped ssh link every 3 seconds forever with no
  backoff (a real outage did it 2055 times over 6 hours) -- now doubles the wait up to a 60s cap,
  dropping back to 3s once a connection actually holds. The two Rust rewrites (`fleet-poll`, `run`)
  had quietly fallen out of parity with their Python originals on this and on which tab a fleet
  alert marks; both fixed, and `cargo test` now runs in CI so it can't happen silently again.
- Fixed: `rust/fleet-poll` opened a fresh SSH handshake on every poll instead of reusing one
  (every fleet host's `auth.log` got a login roughly every 15 seconds, forever); `phosphor
  adjutant` re-parsed `fleet.json` fifty times a second instead of once per actual change.
- Fixed: `phosphor receive` read an upload straight into memory with no size cap -- a large file
  sent to a low-memory brain (the `revived` shape's whole reason to exist) risked an OOM kill.
  Now rejected with 413 before the body is read, at 500MB.

## 1.0.7 — triage picks a host for you; receive stops trusting a stranger's Content-Length

- New: `phosphor triage` with no `HOST`, on a real terminal, opens the same arrow-key picker
  `phosphor commands` uses over whatever the fleet panel is flagging, instead of just printing the
  list and stopping (piped or scripted, it still just prints).
- New: `g` (triage a flagged host) and `j` (pick a host and service, tail its logs) in the DECK
  tab's action list.
- Fixed: `phosphor receive` read the whole upload into memory with no cap -- a large file (a
  video, a big backup) sent to a low-memory brain (the `revived` shape's whole reason to exist)
  risked an OOM kill. Now rejected with 413 before the body is read, at 500MB.

## 1.0.6 — phosphor triage: a second opinion, piped from the fleet

- New: `phosphor tail HOST [SERVICE]` -- stream a fleet host's logs without having to remember
  its ssh alias or the exact `journalctl`/`docker logs`/`podman logs` syntax. `SERVICE` can be a
  bare unit name, `systemd/NAME`, `docker/NAME` or `podman/NAME`; with none, plain `journalctl
  -f`. It's exactly a normal ssh tab (through `phosphor run --reconnect`) with the command
  already filled in -- reconnects on a dropped link the same way, never touches the host.
- New: `phosphor triage [--assistant NAME] HOST` -- a deeper, one-off diagnostic snapshot of a
  host (uptime and load, failed systemd units, memory, disk, recent kernel messages), piped
  straight into `phosphor ask` for a second opinion from whichever assistant CLI is installed.
  With no `HOST`, it lists whatever the fleet panel is already flagging instead of guessing.
  Also extended `phosphor glance`'s fleet summary to call out a failed service or a pending
  reboot on an otherwise-ok host, not just one that's fully down or low on disk.

## 1.0.5 — rust fleet-poll reuses SSH, adjutant stops hammering fleet.json

- Fixed: `rust/fleet-poll` did a full SSH handshake every poll (~every 15s, forever) instead of
  reusing one, filling every fleet host's own auth.log with a login per poll -- `lib/fleet.py`
  already had this (ControlMaster/ControlPersist), the Rust rewrite never did. Ported over 1:1.
- Fixed: `phosphor adjutant` re-read and re-parsed `fleet.json` on every redraw tick (every 20ms
  while the pane's alive) instead of only when the file actually changed -- fifty re-parses a
  second, real micro-stutter risk on a slow SD card (the `revived` shape's whole reason to
  exist). Now checked with a stat() first, only actually re-read once a poll round.

## 1.0.4 — agy, and the fleet catches failed services and pending reboots

- New: `agy` (Antigravity CLI) joins claude, gemini, codex, opencode and aider as a full
  assistant everywhere phosphor already knows the others -- `phosphor ask`, `phosphor workspace`,
  the + menu, and `c` (chat from a note). Resumes like claude (`agy --continue`), starts with a
  first message like gemini (`-i`); verified its flags for real (`agy -p "..."` answers
  headlessly, matching claude/gemini's own shape).
- New: the fleet panel now collects failed systemd units and a pending reboot (near-free checks
  in `collect.sh`), shown on the card (`● N failed`, `⟳ reboot pending`) and alerted on a real
  transition, the same way a host going down or coming back already is -- a machine rarely dies
  outright; a service crashing or a security update leaving a reboot pending is the more common
  self-hosting failure. Confirmed live on two real machines while building this.

## 1.0.3 — rust/python parity restored, cargo test now in CI

- Fixed: the two Rust rewrites (`rust/fleet-poll`, `rust/run`) had quietly fallen out of parity
  with their Python originals -- caught by an independent audit, not by CI: `rust/fleet-poll`
  still sent fleet alerts with `--tab FLEET` (the bug 1.0.1 fixed in `lib/fleet.py`), and
  `rust/run` still retried `--reconnect` on a flat 3s timer with no backoff (the bug 1.0.2 fixed
  in `lib/run.py`). Both now match their Python side exactly.
- New: `cargo test` for both Rust crates now runs in CI, on every push, as its own `rust-test`
  job -- it never ran there before, which is exactly how the divergence above went unnoticed.
- Fixed: `tests/hang-check.py` didn't isolate `PHOSPHOR_CACHE`, so every local `sh
  tests/check.sh` run wrote a real "PROBE hung" line into the actual `~/.cache/phosphor/deck.log`
  -- 265 of them, found while tracking down the fleet/reconnect bugs above. Existing entries are
  harmless leftovers (deck.log carries no personal data), but the test is isolated now, same
  pattern `tests/run-rust-check.py` already used correctly.

## 1.0.2 — reconnect backs off instead of hammering a dead link

- Fixed: `phosphor run --reconnect` (every ssh pane) retried a dropped link every 3 seconds,
  forever, with no backoff -- fine for a blip, but a real outage hammered the remote host the
  whole time it was down (one incident in the wild: 6 hours, 2055 attempts, found going through
  deck.log). Now doubles the wait each consecutive failure, capped at 60s, and drops straight
  back to a plain 3s the moment a connection actually holds for 30 seconds or more.

## 1.0.1 — fleet alerts mark the real tab, docs catch up to 1.0

- Fixed: a fleet host going down or coming back marked a tab named "FLEET" -- which never
  existed (the fleet card lives inside the SYS tab, alongside pulse and the adjutant), so the
  "SYS ●N" mark it should have set never got there for a new alert, and worse, once one was
  already showing there was nothing left tracking it to ever clear it, however many times you
  looked at the tab. Fleet alerts now correctly mark SYS, the same tab the doc always said they
  did. If yours is stuck: `phosphor restart` -- `phosphor gen` won't touch it, this is live
  session state, and a restart reloads the tab names fresh from your profile.
- Docs: README's "## Status" line still said 0.3.0 (this project's first public version) three
  releases after it stopped being true. Fixed, along with a few version examples elsewhere
  (CONTRIBUTING.md, doc/manual/install.md, `phosphor docs`'s own release-policy rules) that were
  still anchored to the 0.2.x/0.3.0 era.

## 1.0.0 — phosphor commands, and the other direction: phosphor receive

- New: `phosphor commands` (also `e` in the DECK tab) -- a categorized, drill-down index of
  every phosphor subcommand: pick a category, then a command, the same categories the manual
  and README already use. A read-only one (`share/commands.json` says `mutates: false`) runs
  right there when you pick it; anything else shows its usage and copies the invocation to
  every screen's clipboard instead of guessing at missing arguments (a file, a host, a message)
  for you.
- New: `phosphor receive [--dir FOLDER] [--timeout SECONDS]` -- the upload-direction mirror of
  `phosphor send`: a one-time link and QR, same tailnet-or-LAN reach, but a form to send a file
  in instead of a link to download one. It lands in `~/received` (or `--dir`), never overwriting
  one that's already there. For getting a real file (a photo, a screenshot) from whatever
  device you're actually holding onto this machine -- an AI assistant running in a pane here
  can then read it directly, no detour through copying it by hand and typing "I left it in ~/x".

## 0.4.4 — ask reads a pipe, README finds its categories

- Docs: README's command table was one long undifferentiated list of ~45 rows -- split into
  the same categories the manual already uses (Getting started, Session, Workspaces, Notes, In
  the deck...), so skimming it for the first time doesn't read as a wall.
- New: `phosphor ask` reads a pipe. `git diff | phosphor ask "what changed here"` sends the
  diff and the question together (the pipe first, as context); with no question at all, the
  piped text alone is the prompt.

## 0.4.3 — middle-click paste, documented not built

- Docs: why middle-click paste (X11/Wayland primary selection) doesn't come from a plain
  drag-select in the deck, and the fix that needs no code -- hold Shift (Option in iTerm2)
  while selecting to bypass zellij's `mouse_mode` and use your terminal's own selection, which
  does feed the primary selection. No behavior changed; see doc/manual/clipboard.md. (#24)

## 0.4.2 — don't act unattended without a real client

- Fixed: `phosphor web on` used to restart the live deck unconditionally once its own
  confirmation pause was skipped -- which happens automatically without a tty (a script, a
  cron, a policy tool), not just when a human presses Enter. It now only restarts on its own
  with a tty, or with the new explicit `--yes` flag; without either, it still publishes and
  prints the token, but leaves the restart to you. (#38)
- Fixed: `phosphor new --here` (what Alt-n and the tab bar's + actually run) called `zellij
  action new-tab` with no check that a client was attached to the session -- exactly the
  pattern AGENTS.md warns assistants never to do by hand. A real keypress always has a client
  attached by construction, so this only ever mattered for something driving the deck out of
  band; it now refuses instead of adding a tab when `zellij action list-clients` names none.
  It also now requires an actual pane context (`$ZELLIJ`) before even asking that: with none at
  all, zellij falls back to "the only session running" on its own, which on a real box is
  someone's live deck -- caught this the hard way while testing the fix itself. (#39)

## 0.4.1 — phosphor ask, and a manifest of what's safe to automate

- New: `share/commands.json` -- a machine-readable manifest of every `phosphor` subcommand,
  saying whether it mutates live state (the session, a systemd unit, the profile, or a
  generated file) and whether it needs the deck already running, with a note where a flag or
  an interactive key changes the plain answer. For a CI job, a cron, an external policy/guard
  tool, or another assistant working in this repo -- the classification AGENTS.md's own rules
  already implied, now written down instead of left to prose and judgment calls. (#37)
- New: `phosphor ask "question"` -- a one-shot question, no tab. Shells out to whichever
  assistant CLI is already installed (claude, gemini, codex, opencode, aider -- the same list
  `phosphor workspace` knows) in its own headless, single-answer mode and prints the reply.
  `--assistant NAME` picks one instead of the first installed. (#35)

## 0.4.0 — the deck that tells you: tab marks, dirty workspaces, self-healing mounts

- `phosphor glance` and the DECK tab's status line now call out a workspace with uncommitted
  changes, or commits ahead/behind its upstream -- "one device, then another" makes those easy to
  forget which machine has. A fresh workspace's own scaffold (`AGENTS.md`, `NOTES.md`...) gets
  committed when it's created, so a brand new workspace starts clean instead of showing up dirty
  from day one.

## 0.3.5 — self-healing fleet mounts, real Rust binaries, and aider

- Fixed: a `~/fleet/<host>` mount (rclone sftp) whose transport died -- a remote sleeping or
  changing IP over Tailscale, most often -- used to stay broken forever: the kernel still lists
  it as mounted, so nothing noticed, and a fresh rclone can't mount over a mountpoint it still
  considers busy from the dead one. `phosphor fleet` now sweeps for it in the background (every
  20s) and self-heals it (`fusermount -uz` then a unit restart); `phosphor doctor` calls out a
  zombie mount by name instead of reporting it as healthy.

- `install.sh` now fetches the optional Rust rewrites (`rust/fleet-poll`, `rust/run`) on
  x86_64/aarch64, same as zellij/yazi/btop: a new `rust-release` CI job cross-compiles both for
  both architectures at every tag, and a minor release (`tests/release.py --main`) attaches them
  to a real GitHub Release for `install.sh`'s fetch to find. Still entirely optional -- missing,
  or on 32-bit ARM, both tools fall back to Python exactly as before.

- `phosphor workspace` (and the notebook's `c`) can now start a workspace with **aider**, alongside
  claude, gemini, codex and opencode. It resumes across restarts like claude does
  (`--restore-chat-history`), and gets its own onboarding message on first launch too, even though
  aider's `--message` normally answers once and exits: it answers that one message non-interactively,
  then hands off to a normal interactive aider that reloads the exchange from its chat history.

- A workspace's tab now marks itself (`<TAB> ●N`, same mechanism as a chat mention) the moment its
  `NOTES.md` changes -- the only channel a workspace's assistants have to hand off work, and until
  now nothing signalled a new entry landed there short of polling it by hand.

## 0.3.4 — ssh multiplexing, and a real undo depth for the profile

- A profile write (`phosphor setup`, `keep`, `tabs`, `shortcuts`, a new tab from `+`, a tunnel,
  `web on/off`, `init` over an existing one) now keeps up to three backups (`deck.toml.bak`,
  `.bak.2`, `.bak.3`), rotating the oldest out, instead of one slot every write overwrote --
  `phosphor setup` then a recipe, back to back, used to lose the setup-time backup.

- Fleet: ssh multiplexing (`ControlMaster=auto`, `ControlPersist=60s`) -- a full handshake on the
  first poll of each host, every poll after that rides the same connection instead of opening a
  fresh one every 15s. Cuts both the CPU cost of repeated key exchange and the login-every-15s
  noise a polled host's own auth log used to get.

- Fixed: `phosphor restart`/`down`'s new duplicate-process check (0.3.3) counted matterhorn,
  yazi, btop, ctop and gping by name alone, machine-wide -- on the same machine the tests were
  run from (the brain itself, running a real deck) it always found the live deck's own panes
  too and called them duplicates. Scoped to the session just restarted, the same
  `ZELLIJ_SESSION_NAME` mark `reap.targets()` already uses.

## 0.3.3 — notes search, and a restart that waits for proof

- `phosphor notes`: `/` searches title, body, author and tab at once (case-insensitive) over
  what's already loaded -- no new file reads. Enter applies it, Esc cancels, an empty query
  clears it; the header shows the active search and the entry count updates as you'd expect.

- `phosphor restart` (and so `phosphor update`) no longer starts the new deck until the old one
  is proven gone: zellij no longer lists the session, `deck.service` isn't still active, and no
  process of it survived the reaper. If any of that fails it stops there, names what's still
  alive, leaves the watchdog off and exits non-zero -- before, it only printed how many processes
  were left over and started the new deck anyway, so new code on disk could run next to old
  panes. `phosphor down` checks the same and exits non-zero too. Reads `/proc` directly for
  this, not `ps` -- not every minimal install has `procps`, CI's own slim image included.
- `phosphor update` now exits non-zero when the install fails (and then doesn't restart the
  deck at all) or when the restart doesn't finish cleanly, instead of always reporting success:
  an unattended update (cron, a timer) can tell. Run from a pane inside the deck, the restart
  still detaches, so there the exit status only covers the install.

## 0.3.2 — phosphor notify marks the tab it came from

- `phosphor notify` now marks the tab it came from (`--tab`, or SYS with none) with "`<TAB> ●N`"
  even with `[deck] notifier = false` (the default, no floating panes) -- the same mechanism
  mentions.py already used for "COMMS ●2", generalized so a notification never leaves you with
  nothing on screen. Cleared the moment you actually look at that tab.

## 0.3.1 — install.sh finishes the job on a clean machine

- Fixed: `install.sh` on a genuinely clean machine (`curl -fsSL .../install.sh | sh`,
  nothing cloned yet, no `PHOSPHOR_REPO` set) used to download every deck binary and then quietly
  give up on getting the actual code, leaving `~/.local/bin` full of zellij/yazi/btop and no
  `phosphor` command. It now falls back to cloning the public repo in that case. The README and
  manual show the real, working curl command instead of a `…/install.sh` placeholder.

- README: links to the manual's own GitHub Pages site (next to the logo, and again in "The
  manual"), a "Built on" section crediting zellij/yazi/btop/gping/ctop/rclone by name, and a
  "Status" section that actually says 0.3.0 and public instead of the stale "not published yet".

- A mark: `doc/img/logo/logo.svg` (and rasters at a few sizes) -- the deck's own tab layout, one
  pane lit, in p31 green. In the README header, and as the manual site's own favicon and nav logo.

- The manual is now also a website, rebuilt: `site/` (Astro + Starlight) replaces the earlier
  Jekyll `docs/` -- full-text search, a real sidebar and next/previous links, and code blocks
  framed like a terminal, all from the exact same doc/manual/*.md `phosphor help` and
  `phosphor docs` (AGENTS.md) already read. `doc/site/build.py` turns each manual page into
  `site/src/content/docs/manual/*.md` (never edited by hand: `tests/site-check.py` fails the
  same way `phosphor docs --check` does when someone edits the manual and forgets to rebuild
  it) and copies doc/img into `site/src/assets/img`. `.github/workflows/pages.yml` builds and
  publishes it on every push to main that touches the manual, the images or the site itself;
  CI's own `site` job (`.gitlab-ci.yml`) runs that same build on every push, so a broken one
  is caught before it ever reaches that workflow. Needs Node 22+ to build (`cd site && npm
  install && npm run build`) -- nothing else in Phosphor does, and the deck itself still
  doesn't. The site itself picks up Phosphor's own screen colors: a select in the nav (gear
  icon) switches between p31 green, p3 amber, p4 white and paper, the same four the profile's
  `theme` key offers, remembered per visitor. Content also stretches to a real monitor's width
  instead of a phone-width column, and the page leans into the CRT it's named after -- faint
  scanlines, a soft vignette, and a phosphor glow on the site title, the hero and the current
  page in the sidebar (paper skips all of it: paper doesn't glow).

## 0.3.0 — screens, faster updates, and Rust underneath

- Fleet: a host that's missed a couple of polls in a row (still gets the full 6s connect / 25s
  poll window the first two times -- a real blip deserves the benefit of the doubt) now gets a
  short 2s/5s probe on every round after that, instead of dragging the whole fleet's refresh time
  by the full window forever. Same change in both the Python poller and the optional Rust one.

- `phosphor restart`/`down`/`up`, and a screen's own `deck` waiting for either: several fixed
  waits (`sleep(2)`, `sleep(1)`...) between kill-session and delete-session, between a SIGTERM and
  a SIGKILL round, and while polling for the session to come back are now `poll_until()` --
  checking every 150ms instead of blindly waiting the full amount, same worst-case timeout as
  before. The common case (already dead, already back up well before the deadline) resolves in a
  fraction of the time instead of always paying the full fixed cost.

- `phosphor update` no longer always restarts the whole deck. Every pane is already its own
  process, so a pull that only touched one tool's own module (`lib/fleet.py`, say) now refreshes
  just the panes running that tool, in place, live -- other tabs, other panes, the session itself,
  none of it touched (`lib/hotswap.py`, reusing the exact `zellij new-pane --in-place` primitive
  `phosphor edit`'s own "swap the program" already uses). Anything shared -- the layout generator,
  a zellij config change, anything outside `lib/` -- still gets a real `phosphor restart`, same as
  always; that judgement call stays conservative on purpose. `--full` skips it and always restarts.

- `rust/fleet-poll`: `phosphor fleet` now supervises the optional Rust poller instead of just
  launching it once. A crash relaunches it; a rebuild (its mtime changes on disk) hot-reloads it
  within a second, live, no restart of the pane or the deck; a real crash loop gives up on Rust
  for that pane and falls back to the Python poller, so the panel keeps updating either way.

- `phosphor tabs --forget NAME` and `--closing`: the same forget (out of your profile, comments
  and `deck.toml.bak` kept) and the same "is this pane a kept tab's last program?" check, without
  the picker -- for scripting, and now also for `rust/run` (next entry) to call into instead of
  reimplementing profile edits itself.

- `lib/run.py` (every pane's watcher: spawn, close it if it froze, banner and Enter/x/l when it
  ends, ssh reconnect) has an optional Rust rewrite, `rust/run`, its own README. Not wired into
  any pane by default -- point one tab's `cmd` at the built binary to try it. The one thing it
  doesn't reimplement on purpose: a kept tab's `f` (forget it) still shells out to `phosphor tabs
  --forget`, the previous entry, rather than editing deck.toml itself. Verified in a real pty,
  the same frozen/healthy/busy shapes `tests/hang-check.py` already uses against the Python one.

- Fleet: an optional Rust poller (`rust/fleet-poll`, its own README). Not built or fetched by
  `install.sh` -- put a hand-built `phosphor-fleet-poll` in `~/.local/bin` and `phosphor fleet`
  uses it instead of its own Python thread; remove it to go back, nothing else to undo. Same
  ssh, same `fleet.json`, same host-name-free logging. Second step of the "use Rust where it
  pays off" effort from the previous entry; `phosphor run` is the bigger one, still ahead.

- Fleet: the FLEET card now draws from `fleet.json` (the same file `glance` and the adjutant
  already read) instead of the poller's own in-memory state -- no visible change, but whatever
  writes that file next doesn't have to be this same Python process anymore. First step of a
  standing "use Rust where it pays off" effort; the poller itself is next.

- Fleet: every poll is now tagged with how long it took. `phosphor logs fleet` always logs the
  first poll round's total time (what "polling..." actually waits on) and flags any later round
  over 3s -- without naming which host, since deck.log is meant to be safe to paste into an
  issue. A slow or unreachable host's own FLEET card says so directly instead ("slow poll: Ns",
  or the seconds it took to fail).

- `phosphor screens` (also `v` in the DECK tab): who's attached to the deck right now --
  where each screen is from, how idle it's been -- and `x` (twice) to kick one loose. zellij
  ties a tab's whole size to its smallest attached client with no setting to change that, so
  this is for the phone squeezing your pane down without having to walk over and detach it
  yourself. A kick just ends that one ssh connection; its own `deck` wrapper reconnects on its
  own in a few seconds.

- README: a "Footprint" table under Requirements — RSS and CPU at rest, measured
  (`tests/bench.py`, a new throwaway-session benchmark, never the live deck) on
  homelab's own hardware, one shape at a time; plus a first phone battery number
  (Android's own battery screen, a real phone, mixed use over 3h).

## 0.2.28 — notifications that reach you, not just the deck

- Fleet health and chat notifications now reach your phone too. A host going down or coming back,
  and a chat mention or DM, call `phosphor notify` themselves -- push if `[push]` is on, spoken if
  `[tts]` is on (a fleet blip only speaks with the new `[tts] fleet_alerts` also on, so a machine
  nobody's looking at doesn't talk over you), the floating toast if `notifier` is on. A flapping
  link alerts at most once a minute per host, never for a host that was already down before this
  session started watching it. `phosphor notify`'s own events file now honors `PHOSPHOR_CACHE`
  like everything else `phosphor demo` isolates -- it used to hardcode `~/.cache/phosphor`.

- `phosphor push [--qr]`: `[push]`'s status (on/off, server, topic), or a QR (and clipboard link)
  that subscribes in the phone's ntfy app without typing the server and topic in by hand. The
  manual's `[push]` section also has a recipe for a self-hosted ntfy server (one binary, no
  Firebase, plain HTTP over a tailnet) instead of the public ntfy.sh.

## 0.2.27 — CI history, an isolated demo, a mitigation for #14

- `phosphor update` no longer breaks half way when the new version changes a helper the old one had
  already loaded (it reloads them after the pull).
- The manual's `phosphor glance` example over ssh was missing the full path (`~/.local/bin/phosphor`):
  a plain ssh command gets no login shell, so a bare `phosphor` isn't found, same as `deck`.
- `phosphor notify`'s floating toast (`notifier = true`) only touches the tab it actually showed on
  now, both to show it and to hide it again, instead of looping `hide-floating-panes -t` across every
  tab whether it needed it or not -- that loop was the only clue behind a real zellij 0.45 freeze (issue
  #14), so doing less of it is lower-risk even without an isolated repro. Along the way: showing the
  toast with no tab named could itself fail ("Tab not found") when called from outside the client; it
  now names the tab explicitly, the same fix.

- `phosphor demo` no longer touches the machine's own data. It read the real chat feed (mentions), the
  adjutant's events and the fleet cache of whatever machine it ran on, so a demo could show a real
  sender's name and message, and it overwrote the real fleet cache. Everything it reads or writes now
  lives in `~/.cache/phosphor/demo-state` (PHOSPHOR_DATA and PHOSPHOR_CACHE point the tools there).
  What it can't hide is the machine's user and host name: run it, for a public screenshot, on a
  machine whose user name you'd show.

- `phosphor ci` (the CI card in SYS): shows a history of the last five pipelines under the latest one, so
  an idle repo still says what happened; lists every job of a pipeline (it dropped some before, and
  showed a retried job twice); a failed refresh keeps the last card marked "stale" instead of turning it
  red; a 404, 401 or 403 says what it means (private project: `glab auth login` or `GITLAB_TOKEN`); and
  one broken pipeline no longer takes the whole panel down.
- The CI card showed "Not Found" for a private GitLab project: a pane runs with systemd's PATH, which
  lacks `~/.local/bin`, so it never found `glab` and had no token. It (and `phosphor review`) now look
  there too.

## 0.2.26 — Distro tests, release policy, templates

- The install from zero is now tested on Ubuntu 24.04, Fedora and Arch as the brain, in a systemd
  container on every push (Debian 12 already was). `DISTRO=ubuntu sh tests/from-zero.sh` runs one.

- Release policy: while a minor version is being built (0.2.x) every patch release stays on dev, the
  nightly channel; main, the stable one, only moves when a minor is done (0.3.0). Stable users no
  longer get half a milestone.

- The repository has issue and merge request templates (GitLab and GitHub) and ignores `.env`, logs and editor folders.

## 0.2.25 — README that shows the deck

- README: a Quick start at the top (try `phosphor demo` first) and a requirements table, and a screenshot of the paper (e-ink) theme, and the other screenshots redone without missing-glyph boxes.

## 0.2.24 — Push notifications to your phone

- Push notifications: `phosphor notify` can now reach your phone even when nothing is attached to the
  deck -- the ntfy app rings, vibrates and shows it, Termux open or not. The brain often lives in a
  rack where a spoken notice (`[tts]`) has nobody to hear it. Off by default: add a `[push]` section
  (see the profile page) with a topic; `phosphor notify --push "hi"` tests it, `--no-push` skips it.

## 0.2.23 — phosphor send: the link on every clipboard, and clickable

- `phosphor send`: the link is now also a clickable hyperlink (OSC 8) and lands on the clipboard
  of every screen looking at the deck, so on a phone it's one paste into the browser -- no QR
  scan, no copying it out of the next column. The QR stays for when there's no second device.

## 0.2.22 — yazi c s / c t pass the file

- Fix: yazi's `c` `t` / `c` `s` got no file at all ("exited with status code 1"): yazi's `shell`
  action passes no `$1`/`$@`, only its own `%s` placeholder, which it escapes for you (spaces and
  quotes in names included). `phosphor gen` writes that now; run it again to pick it up.

## 0.2.21 — yazi's c s / c t work inside the deck

- Fix: yazi's `c` `t` / `c` `s` failed with "exited with status code 127" inside the deck (the zellij
  server has no `~/.local/bin` in its PATH, so a bare `phosphor` isn't found). `phosphor gen` now
  writes the absolute path into `keymap.toml`; run `phosphor gen` again to pick it up.

## 0.2.20 — a real file to your phone: phosphor send, and yazi's c t / c s

- `phosphor send FILE`: a real file (any size or type), not just text -- a
  one-time link and QR on your tailnet (or LAN without one), gone the
  moment it's downloaded or after a timeout (default 180s) if nobody comes
  for it. The deck-native version of the "open a port, send the file,
  close it" script.
- yazi, on the hovered file, no shell tab needed: `c` then `t` copies its
  contents onto every screen's clipboard (`phosphor clip`), `c` then `s`
  sends the file itself (`phosphor send`) -- next to yazi's own
  `c`-path/`c`-url copies. `phosphor gen` writes both into yazi's
  `keymap.toml`; a `keymap.toml` of your own is left alone.

## 0.2.19 — the update cache never lies about being behind

- Fix: `phosphor version` (and the DECK tab's "new version: u") could
  announce an *older* version than the one you're already running --
  `git merge --ff-only` a clone straight to a newer commit (as `main`
  needs after a dev release) left the update cache pointing at whatever
  was newest at the last check, and it was never compared against your
  current version, only checked for a difference. It's now compared
  properly, and a commit that moves under the cache marks it stale so the
  next check refreshes it well before its normal 6-hour interval.

## 0.2.18 — glance and review: a small-screen panel, and MRs/PRs from the deck

- `phosphor glance`: a read-only summary for a small screen -- the fleet's
  problem hosts (or "all N ok"), unread mentions, open todos -- that
  refreshes on its own without a zellij attach. Meant for `ssh -t
  you@brain phosphor glance` from a Pi with a small display, or anything
  too narrow for the full deck. Supersedes the earlier plan (2026-09-12
  notes) to build this as a separate Rust panel on a Pi: no such project
  ever got started, and reusing the fleet/mentions/notes caches this way
  needed no second codebase. Closes #12.
- `phosphor review`: open merge/pull requests from the deck. Detects GitLab
  or GitHub from this repo's remote and drives `glab`/`gh` -- CI status
  (reusing `phosphor ci`'s own fetchers), conflicts, the diff (through
  `delta` if you have it), and `t` to check the branch out into its own
  worktree and try it, never touching your working copy (same spirit as
  `tests/mrs-check.py`). Closes #11.

## 0.2.17 — services in SYS: phosphor's own systemd units, and any you add

- Services in SYS (`phosphor services`): a new SYS panel listing systemd
  units and their state -- Phosphor's own (the deck's service and watchdog
  timer, one `fleet-*.service` per mounted host, one per tunnel) always
  show up, straight from what `phosphor gen` writes; `[services] extra`
  adds your own homelab units (system scope by default, `"user:"` prefix
  for one of yours). `failed` and a unit that doesn't exist are the only
  loud colors -- `inactive` isn't treated as a problem. New installs get it
  in the default SYS layout; existing profiles add it by hand (`phosphor
  keep` after adding the pane, or edit the profile directly). Closes #13.

## 0.2.16 — pane titles, and real screenshots

- README screenshots now come from `phosphor demo`: real captures of the
  SYS and DECK tabs, plus a new one showing the SYS tab narrowed to a
  phone. Fix: every pane's zellij title used to be its full command line --
  `/home/you/.phosphor/phosphor run --name PULSE -- ...`, your install path
  and username, framed at the top of every pane and in every screenshot
  (the two README images this replaces had been showing it since they were
  first added). `phosphor gen` now gives each pane the same short name
  `phosphor run --name` already uses (PULSE, FLEET, SHELL...) as its zellij
  title too, on the real deck as well as `phosphor demo`.

## 0.2.15 — every tool follows theme

- Every tool follows `theme`, not just zellij and the web client. `phosphor
  gen` now recolors yazi (`theme.toml`), btop (its own `phosphor` theme,
  wired up as `color_theme` in `btop.conf`), and passes gping and ctop
  their color on the command line -- ctop only tells light from dark, so
  paper is the one theme that inverts it. A theme you set yourself on any
  of them, gen leaves alone. Closes #21.

## 0.2.14 — phosphor demo: session isolation, actually

- Fix: `phosphor demo`, run from a pane inside your real deck, could land
  its made-up tabs in that live session instead of a throwaway one --
  ZELLIJ_SESSION_NAME (and friends) leaked in from the shell and zellij read
  it as "the session you're already in". Stripped before building the
  background session.

## 0.2.13 — demo mode: made-up machines, for a screenshot

- `phosphor demo`: a throwaway session over made-up machines and a made-up
  notebook, so a screenshot or a recording never shows a real IP, hostname
  or note. Fleet fakes plausible, drifting readings instead of polling ssh;
  its own profile and notebook, never your real ones. `phosphor demo --stop`
  tears it down. Closes #9.

## 0.2.12 — phosphor premium: TTS notifications, courtesy of GLaDOS

- Text-to-Speech (TTS) notifications module (`phosphor tts`). Notifications
  sent with `phosphor notify` can now be announced aloud with selectable voice
  profiles (`glados`, `adjutant`, `hal`, `synth`, `system`). Supports GLaDOS
  neural TTS via the `nimaid/GLaDOS-TTS` project with an automated installation
  assistant (`phosphor tts install glados`).

## 0.2.11 — the manual gets its images organized, and prometheus its screenshot

- `doc/img/` split into one subfolder per manual page (`mentions/`,
  `workspaces/`, `profile/`, `readme/`) now that screenshots are piling
  up -- a flat folder stopped being navigable.
- profile.md's `[prometheus]` section gets a screenshot: `phosphor prom`
  with no gauges configured, "Prometheus watching itself" against a fake
  server standing in for a real install.

## 0.2.10 — the manual, hyper-loaded: mentions, workspaces, install

- `phosphor help TOPIC` shows a manual page's screenshot as a dimmed
  caption instead of the raw `![]()` markdown -- there's no way to draw
  the image itself in a terminal, but the raw syntax was worse than
  nothing. AGENTS.md keeps the real markdown (an AI assistant can read
  that fine).
- mentions.md, expanded: the full path a notification takes from your
  chat client to the COMMS tab's unread count, with two screenshots.
- workspaces.md, expanded: opening one from a note start to finish, that
  only claude resumes its last conversation across a restart (gemini,
  codex and opencode start over), and the two notebooks that are easy to
  mix up -- Alt-j's is yours, the workspace's own NOTES.md is only written
  on purpose, by an assistant or by you.
- install.md: a real `phosphor init` run, start to finish, including the
  part the summary table leaves out -- every `~/.ssh/config` alias is
  offered too, not just tailscale peers.

## 0.2.9 — screenshots, a privacy fix, and patterns

- The manual's new patterns page: which shape to pick and why, the three
  ways to add a tab (recipe, tabs.d, `phosphor keep`) from least to most
  committed, moving a whole deck to a new brain, sharing one tab, and
  backing out of a change. `phosphor help patterns`.

## 0.2.8 — phosphor web, actually reachable

- Fix: `phosphor web on` published an address the browser could never
  attach to. zellij 0.45 refuses a web client on a session that hasn't
  opted in (`web_sharing`, off by default); `phosphor gen` now sets
  `web_sharing "on"` in the same block it already writes the browser's
  colors into, so a fresh config gets it for free and an existing one
  picks it up on the next `gen`. A `web_sharing` of your own is left
  alone, same as a `web_client` of your own.

## 0.2.7 — tabs.d tabs can be placed

- tabs.d tabs can be placed. `phosphor tabs`' `K`/`J` now work on a shared
  or recipe tab too: the first time, it writes a name-only stub into your
  profile marking where it goes -- its content still comes from tabs.d,
  never copied in. `f` on a placed one un-places it (back to the end, in
  file-name order) instead of deleting it; the file it came from is never
  touched either way.

## 0.2.6 — recipes, and a shape for the wizard

- Recipes: starter tab bundles, built on tabs.d. `phosphor recipe` adds
  `homelab` (prom and ci dashboards), `dev` (a two-assistant tab), `bubble`
  (mail, RSS, Mastodon and Matrix in one tab) or `workbench` (four AI CLIs
  side by side) -- picked interactively, or by name; no argument lists
  what's there and what's already added. Also in the DECK tab (`a`).
  `phosphor init` now asks which shape fits how you'll use it: today's
  default (`homelab`), a leaner `revived` for one machine with no fleet
  (skips the CLOUD tab), or `dev` (a two-assistant tab up front). Closes #7.

## 0.2.5 — tabs you can share

- tabs.d: tabs you can share. Drop a `[[tabs]]` file into
  `~/.config/phosphor/tabs.d/*.toml` and it shows up in the deck,
  `phosphor gen` away, without touching your own profile -- pass someone
  a file, they drop it in. They come after your own tabs; a name your
  profile already uses wins. Read-only from the tools that edit your
  profile: Alt-r's save, `phosphor keep` and `phosphor tabs` (forget,
  reorder) name the file instead of touching it. Closes #8.

## 0.2.4 — an invitation, and your own vault

- The first-attach message no longer lists five keys to remember. It says
  the one thing that matters and lets you feel it yourself: type something,
  leave with Ctrl-q, come back with your deck's own command -- even from
  another screen -- and it's still there. Tabs, the + menu and every key
  are in the DECK tab, which already keeps itself current. Closes #6.
- Notes in your own vault: `[notes] folder` in the profile puts the
  notebook inside a folder you already sync (Obsidian, Syncthing, git) --
  `phosphor init` asks (offering folders with `.obsidian/`), `phosphor
  setup` changes it later, and either way an existing notebook moves into
  the new folder, never overwriting one that's already there. `phosphor
  doctor` checks the folder exists and is writable. Still one file
  (`notes.md`): it shows in Obsidian as a single long note, not one per
  entry -- the manual says what happens when it's edited from both sides
  at once. Closes #22.

## 0.2.3 — more of the deck's log, and a privacy fix

- Deck logs, third slice: about 20 more of lib/'s silent `except Exception`
  blocks now leave a line in `~/.cache/phosphor/deck.log` instead of
  throwing the reason away — the adjutant's face and fleet-alert reads, zellij
  calls from the adjutant, mentions and the + menu, `phosphor ci`'s job/commit
  detail fetches, `phosphor privacy`'s own scan, mesh detection, the manual's
  key table, the shell/editor probes in the profile, and a couple of
  redraw-loop failures (fleet's stuck-pane unfreezer, the DECK panel, an
  update check). Left alone on purpose: places that already show the user why
  (doctor, prom, ci's own pipeline fetch, a bad profile write) and one-off
  cleanup on exit. Some of these run in a redraw loop, so they're throttled
  like fleet's cache write already was. One privacy fix along the way: a
  broken profile check or matterhorn config could have put its own error text
  -- which can quote the very host/login it was reading -- into the log;
  those now log the bare fact instead. Also: `phosphor privacy` no longer
  crashes outright on a machine with no `git` on PATH; it just finds less.
  Rest of #23 for a later session.

## 0.2.2 — deck logs, and phosphor ci

- `phosphor ci`: status cards for GitLab and GitHub pipelines (`[ci]` in the
  profile, `[[ci.pipelines]]` per one; "ci" in the + menu once it's there).
  Colored by state, with the failing job and the commit that broke it.
  Contributed by the tester (leandrofus); the token auto-detected from
  `glab`/`gh` now goes through those tools themselves instead of parsing
  their config files by hand, so a token kept in the OS keyring (common on
  a desktop) is found too.
- Deck logs: `phosphor run` now writes a crash (with its traceback), a hang
  or a non-zero exit to `~/.cache/phosphor/deck.log`, size-capped and never
  holding note text or host names. `phosphor logs [TOOL] [-f]` reads it back
  (also `l` on an "ended" pane, and `l` in the DECK tab); `phosphor trace
  TOOL` turns on a verbose one for about 30 minutes, then off by itself.
  `phosphor restart`/`up`/`down` log their outcome too. Also logged now: a
  mention-hook that fails (it has to print nothing, so this was the only
  way to ever find out), a `phosphor web off` step that didn't, a
  `phosphor store` install that failed, and fleet's cache write (throttled,
  so a stuck failure doesn't fill the log). First slice of #23; the rest of
  lib/'s silent `except Exception` blocks adds up over time.

## 0.2.1 — prometheus gauges

- Prometheus gauges: `phosphor prom` draws your PromQL queries as bars, arcs
  and sparklines that turn amber and red past their thresholds, from
  `[prometheus]` in your profile. A query that fails says why under its
  card. It shows in the + menu once the profile has `[prometheus]`.

## 0.2.0 — your deck, your way

**Your deck, your way.** Everything 0.1.7 to 0.1.10 brought, in one place:

- Tabs you shape: Alt-r unlocks a tab to resize, split, close or swap what a
  pane runs, then saves it or puts it back; + → layout builds a tab of
  several panes by tap; `phosphor keep` saves a tab as it is.
- Tabs you keep or let go: `f` forgets a kept tab when it closes, and
  `phosphor tabs` forgets, moves and reopens them.
- Your keys: every deck key is yours to change (`phosphor shortcuts`).
- Your tools: your own apps in `apps.toml`, the store showing what's
  installed, and workspaces, a tab per idea with its own assistants.
- Your notes, from anywhere: Alt-j in any tab, tagged with where it came
  from, and an editor that works on a phone.
- Your channel: stable follows releases, nightly follows dev.
- The deck in a browser in the deck's color, and a start that waits for a
  slow machine.

## 0.1.10 — notes you can write on a phone

- Writing a note on a phone works: words the keyboard sends at once keep
  every letter, a line wider than the screen is saved whole, backspace goes
  back across the wrap and to the line above, and a paste keeps its lines.
  The hint shows once at the top instead of on every line.

## 0.1.9 — notes from anywhere

- Jot a note from wherever you are. Alt-j, in any tab, asks note, todo or
  idea (a key or a tap), you write it, and it's saved in NOTES saying which
  tab it came from: SYS shows a disk filling up, Alt-j, t, "clean the
  backups", and NOTES reads `TODO · from SYS`. In NOTES, `f` shows one tab's
  notes at a time; `phosphor note --tab SYS` and `phosphor notes --tab SYS`
  do the same from a shell. Change the key with `phosphor shortcuts`.
- The deck in a browser takes the deck's color: the page and its terminal
  follow `theme` (amber, white, paper) instead of zellij's black. The login
  box keeps zellij's colors, which zellij doesn't let us change yet.
- Writing a note right after a tap no longer picks up stray characters
  (`[<0;5;6m`) at the start of the note.
- `phosphor notes | head` no longer ends in a Python error.

## 0.1.8 — a patient start

- A slow machine no longer trips the start. `phosphor up` waits until the
  deck has its tabs (up to a minute) instead of giving up after 24 seconds,
  and `deck` typed while the deck is still starting (right after boot or
  `phosphor up`) says "the deck is starting..." and waits for it, instead of
  zellij's "No session 'deck' found".

## 0.1.7 — tabs your way

**Tabs your way**

- Edit a tab on purpose. Tabs stay locked; Alt-r (EDIT on a phone) unlocks
  the one you're in, marked with a ✎. Resize, split, close panes, or swap
  what runs in one (ctop for lazydocker) without rebuilding the tab. Alt-r
  again shows what changed and asks: save it into your profile, or put it
  back as it was. Every step is a row you can tap, so it all works by touch.
  One thing zellij won't lock: dragging a border still resizes.
- Quick layouts. `+` → layout: pick a shape (2 columns, 2 rows, 2 × 2,
  3 columns), then what goes in each pane, or "the same in the rest": four
  assistants side by side in a few taps. "keep" saves it into your profile.
- Alt-n opens a new tab (the + menu) in the folder of the pane you're in, and
  Alt-← / Alt-→ past the last pane move to the tab next to it.
- The deck's keys are yours. `phosphor shortcuts` (c in the DECK tab): pick
  one, press the new key, and it works at once; it warns when another key or
  a tool (matterhorn, the shell) already uses it. They live in `[keys]` in
  your profile, so updates never reset them, and `phosphor gen` rewrites only
  a marked block of zellij's config.kdl: binds of your own elsewhere in that
  file stay untouched. A config.kdl Phosphor installed gets the block by
  itself; one of your own gets it from `phosphor shortcuts --kdl`.
- Tabs you kept but don't want back. Closing the last program of a tab kept in
  your profile offers a third choice, f: close it and forget it, so it won't
  come back after a restart. `phosphor tabs` (b in the DECK tab) lists every
  kept tab and which are open now, to forget, reorder or reopen them.
- Pick your editor and your shell. The wizard asks (yours come first) and
  `phosphor setup` → "editor and shell" changes them. Shell panes, + → shell
  and the panes zellij opens all run that shell, not bash.

**Apps**

- Your own apps. List the programs you use in `~/.config/phosphor/apps.toml`
  (a name, the command, its arguments) and they show first in the store as
  "yours" and in the `+` menu.
- The store opens what you have: Enter on an installed app opens it in a new
  tab, and `i` shows only what's installed.
- A program that froze no longer passes for alive. When the pane changes size
  and the program neither answers nor does anything for 20 seconds (btop once
  sat an hour on "Terminal size too small" in a pane that was plenty big),
  the deck closes it and says "stopped responding": Enter opens it again.

**Everything else**

- Mentions from anything. `phosphor mention-hook` takes a notification as
  JSON on stdin from a bot, a script or any chat client, not only matterhorn;
  a tab named COMMS, or running iamb or gomuks, is the chat tab too.
- In Konsole and other terminals that name the tab after the program, the
  deck's tab reads `deck` (your command) instead of `python3`.
- `phosphor privacy` stops repeating the examples you meant: list a host name
  in `.privacy-allow` with the files it may appear in. IPs, users, emails and
  servers can't be allowed.
- Tab completion knows `keep`, `workspace`, `edit`, `shortcuts`, every manual
  topic and the notebook's `--file` and `--archive`.
- Without a profile, commands say they're using the example's made-up
  machines, and nothing is ever saved into the example.
- The example profile no longer assumes a chat app, and the removal steps
  also clear `~/.cache/phosphor`.
- `phosphor gen --dry-run` says what it would do to zellij's config.kdl
  instead of claiming it updated it.
- After updating: run the phone kit again for the EDIT key.

## 0.1.6 — a tab per idea

- Notes you can act on. In the NOTES tab, tap a note (or move with j/k) and
  its actions show at the bottom: `e` edit it (in your editor; a note an
  assistant wrote is marked "edited by you"), `d` archive it, `x` mark a todo
  done, `c` talk it over with an assistant in a new tab. `u` brings back the
  last archived note. `phosphor notes --archive` shows the archive, where `r`
  restores a note and `D` deletes it for good.
- Workspaces: a tab per idea, with its own folder, git repository and one or
  two assistants. `+` → workspace, `phosphor workspace new`, or `w` on a note
  (it shows the note first, so you never open the wrong one; the note becomes
  BRIEF.md). Two assistants can share a tab, each in its own part (frontend,
  backend); every one gets an AGENTS.md saying what it owns, and they hand
  work to each other in the workspace's own NOTES.md. The tab comes back after
  a restart, with claude picking up its conversation.
- A login token for browser access without leaving the deck: `w` in the DECK
  tab, then `t`. Turning it on waits for you to copy the token before the
  deck restarts (it used to vanish with the restart).
- `phosphor web` on a machine that only looks at the deck asks the brain over
  ssh, where the web server lives (it used to fail with "compiled without web
  server support").

## 0.1.5 — the tab you arranged, kept

- Keep a tab the way you arranged it: split the panes by hand, open what you
  want in each, and `phosphor keep` (or `k` in the DECK tab) writes that tab
  into your profile — splits, sizes and all — so it comes back after a
  restart. No TOML by hand.
- `phosphor restart` stops the deck's panes and nothing else. It used to match
  any process with "phosphor" in its command line, so an editor or a test
  running at that moment could be killed too.
- Browser access without tailscale works on the brain itself: `phosphor web
  on` starts the web client for this machine only (127.0.0.1 and a token)
  instead of refusing, and says how other machines can reach it. It used to
  suggest an ssh tunnel to a server that was never started (thanks to the
  first tester).
- An update regenerates your deck's files even when the phosphor doing the
  update is older than the one it installs: 0.1.3 updating to 0.1.4 left
  the old mount settings in place, so a fleet folder could stay empty.
  If that happened to you: `phosphor gen`.
- `phosphor doctor` tests ssh from where the mounts run (a service): a key
  with a passphrase works in your terminal and not there, and now it says so.

## 0.1.4 — fleet folders that mount, and a nightly channel

- Fleet folders mount through your own ssh, so a machine that answers
  `ssh NAME` also mounts: ~/.ssh/config, keys and known_hosts all count. A
  machine added in the wizard used to show an empty folder (thanks to the
  first tester).
- `phosphor doctor` says which fleet folders are really mounted, and where to
  look when one isn't; `phosphor update` regenerates before it restarts.
- The "new version" notice only shows up when there is a new version, not
  for every commit on its way to one.
- Two channels: `phosphor update --channel nightly` follows what's done but
  not released yet, `--channel stable` goes back to releases. `phosphor
  version` and the DECK tab say which one you're on; on nightly the notice
  counts every new commit and shows the Unreleased notes.
- Checks run by themselves on GitLab for every push and merge request
  (`tests/check.sh`).
- The slow tests (a clean install, a first-time user) run by themselves
  too, on the maintainer's own runner, for main, dev and releases.

## 0.1.3 — the wizard takes no for an answer

- A machine you turn down in the wizard is never asked about again: no
  follow-up question about its tunnels (thanks to the first tester).
- Machines found only in your `~/.ssh/config` are often someone else's
  servers, so the wizard offers them with No as the default; your tailscale
  peers keep Yes.

## 0.1.2 — release notes

- Release notes: this file. `phosphor version` shows what a newer version
  brings before you update, and `u` in the DECK tab does too.

## 0.1.1 — browser access tells the truth

- Browser access is tailnet only, never the internet, and the screens now
  say it in those words.
- `w` in the DECK tab asks by what really runs: when it's on, Enter turns it
  off (it used to answer "no" and leave it on).
- The DECK tab says "web half on" in amber when the profile and what runs
  disagree; `phosphor web off` checks each step.
- The address comes as a QR to scan from a phone, and the login token lands
  on the clipboard of every screen looking at the deck.

## 0.1.0 — the first versioned release

- The DECK tab (it was HELP): the deck's state, the next steps while you set
  it up, and every action one key or tap away — add a screen, machines and
  color, browser access, tunnels, tools, a shell on the brain, doctor,
  update, restart, the manual.
- `phosphor restart` brings every screen back in by itself.
- Add a screen: the phone kit as a QR, `phosphor screen` for any computer,
  and one ssh line for anything else.
- NOTES: write from the tab itself — `a` a note, `t` a todo, `i` an idea, or
  tap the bottom line.
- `phosphor version`, and a "new version: u" notice in the DECK tab. A copy
  install remembers the clone it came from, so a plain `phosphor update`
  goes back there.
- `deck` is the one word to get in, from any machine; `phosphor update` is
  the one way to update.
