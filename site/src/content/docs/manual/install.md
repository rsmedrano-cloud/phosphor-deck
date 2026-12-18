---
title: Install
sidebar:
  order: 3
---


On the machine that will be the brain:

    sh install.sh            # from a copy of the repo, or:
    curl -fsSL https://raw.githubusercontent.com/rsmedrano-cloud/phosphor-deck/main/install.sh | sh

It downloads zellij, yazi, btop, gping, ctop and rclone into `~/.local/bin`
(static binaries; no root), puts the code in `~/.phosphor` (an install that
already exists keeps its folder), writes the `deck` command, and asks
"set it up now?". Yes runs the wizard, which ends with "build the deck and
start it now?" and "get in now?": you finish inside the deck.

zellij comes in the version Phosphor is tested with (`share/versions.json`),
not the newest: the deck leans on how that version behaves, and a new zellij
can change it. `PHOSPHOR_ZELLIJ=latest sh install.sh` (or a version number)
takes another one; a zellij you already have is kept, and `phosphor doctor`
says when it isn't the tested version.

On x86_64/aarch64 it also fetches `phosphor-fleet-poll` and `phosphor-run`,
the two optional Rust rewrites (see CONTRIBUTING.md) -- best-effort, same as
the rest: missing one, or a 32-bit ARM install, just means the Python
fallback runs, same as before either existed.

No git on the machine: `curl … | sh` downloads the code as a tarball
instead of cloning it. Running the installer again, or `phosphor update`,
downloads the newer one the same way (always the stable channel: switching
to nightly needs a git clone).

The same steps by hand:

    phosphor doctor     # optional: can this machine run it? warnings are fine
    phosphor init       # the wizard: writes the profile
    phosphor gen        # profile -> layouts, units, mounts
    phosphor up         # starts the deck, and at every boot
    deck                # you're in (the same as phosphor attach)

If `phosphor` isn't found, `~/.local/bin` isn't in your PATH yet: the
installer prints the line to add (`~/.bashrc` or `~/.zshrc`).

## What the wizard asks

- **how your machines reach each other**: tailscale, headscale, or none
  (plain ssh). Only matters with more than one machine.
- **is this the brain**: yes on the machine that stays on.
- **disks**: which of this machine's disks to show in `~/fleet`.
- **machines**: it tries ssh on every candidate (tailscale peers,
  `~/.ssh/config`) and only offers those that really run a shell; git servers
  never do. For each: watch it or not, its role, which disk to show. Tailscale
  peers are yours, so Enter means yes; hosts only in `~/.ssh/config` are often
  someone else's servers, so Enter means no. The brain's own machine never
  shows up in this list, however it's spelled elsewhere -- its Tailscale
  peer entry (often a short name like `titan` where the brain's own name is
  the full `titan.example.lan`) and a `~/.ssh/config` alias that happens to
  point back at this machine's own hostname or IP are both recognized as
  itself and left out, not offered as a candidate to ssh into itself.
- **tunnels**: only for the hosts you said yes to — a host you turned down is
  never asked about again.
- **which shape fits how you'll use it**: `homelab` (the default: fleet panel,
  file browser, monitoring), `revived` (one lean machine, no CLOUD tab), or
  `dev` (a two-assistant tab up front). More later with `phosphor recipe`.
- **editor** and **shell**: among the ones installed, yours first; files
  open with that editor and every shell pane runs that shell.
- **color**, **a chat app** for a COMMS tab, **browser access** (tailscale
  only, default no), **a phone or tablet** (prints the phone kit).
- **where the notebook lives**: private by default, or a folder you already
  sync (it offers ones with `.obsidian/`). `phosphor setup` changes it later.

## A run, start to finish

A real one, on a single machine with a few `~/.ssh/config` aliases lying
around (declined here -- they're not this machine's fleet) and `revived`
picked on purpose (see patterns for why): `phosphor init`, then Enter to
accept whatever default fits, typing a number where a different answer is
worth showing.

    ── network ─────────────────────────────────────────────────────────
      ? how do your machines reach each other? (only matters if you have more than one)
           1 tailscale  (tailscale.com)
           2 headscale  (your own control server)
         › 3 none       (plain ssh: ~/.ssh/config, LAN — or just this machine)

`none` was already the default here: no tailscale client installed, so
there was nothing else to detect.

    ── discovering ─────────────────────────────────────────────────────
      ✓ this machine              archlinux                              local
      · db-box                    ~/.ssh/config
      · nimbus                    ~/.ssh/config
      · relay                     ~/.ssh/config
      · voyager                   ~/.ssh/config

Every `Host` alias in `~/.ssh/config` shows up here too, not just tailscale
peers -- these four happened to already answer ssh (they were set up for a
tunnel and a fleet demo, not real machines), so the wizard offers them
next:

    ── this machine ────────────────────────────────────────────────────
      ? is this the brain? (it stays on and keeps the deck running) (Y/n)

    ── the fleet ───────────────────────────────────────────────────────
        trying ssh on 4 candidates at once...
      ? watch db-box as a machine of your fleet? (ssh in to read CPU, RAM, disks) (y/N)
      ? watch nimbus as a machine of your fleet? (ssh in to read CPU, RAM, disks) (y/N)
      ? watch relay as a machine of your fleet? (ssh in to read CPU, RAM, disks) (y/N)
      ? watch voyager as a machine of your fleet? (ssh in to read CPU, RAM, disks) (y/N)

All four declined here (Enter takes the default, `N`, since these came
from `~/.ssh/config` rather than tailscale) -- a real fleet member gets a
role and a disk to mount right after saying yes to it, which none of these
did.

    ── taste ───────────────────────────────────────────────────────────
      ? which shape fits how you'll use it? (phosphor recipe adds more later)
           1 homelab   fleet panel, file browser, monitoring -- the default
         › 2 revived   one lean machine: a shell, monitoring, notes -- no CLOUD tab
           3 dev       a two-assistant tab up front, the rest stays

Typed `2` here on purpose: no other machine answered, so this box is
exactly the case `revived` describes. Color, editor, shell, chat app and
where the notebook lives all followed with their defaults (Enter each
time), then:

    ── summary ─────────────────────────────────────────────────────────
      ✓ shape                     revived
      ✓ archlinux                 brain                                  local
      ✓ network                   none
      ✓ color                     p31
      ✓ editor                    nano
      ✓ shell                     bash
      ✓ chat                      none
      ✓ notebook                  private

      write the profile? (Y/n)
      ✓ profile                   ~/.config/phosphor/deck.toml

      next: phosphor gen && phosphor up && deck

That last line is the only thing left to do by hand outside the wizard's
own "build the deck and start it now?" (which runs those same three steps,
and only asks when it's actually attached to a terminal).

## Updating

    phosphor update              # the code is a git clone: pull, install, restart
                                 # (a download without git: download it again)
    phosphor update FOLDER       # you copied a newer version into FOLDER

Your profile is never rewritten by an update. When the new version changes
the profile's format, or ships a default yours doesn't have (a row of cards
on top of SYS), the update says so at the end and `phosphor migrate` (P in
the DECK tab) shows each one as a diff first; a default you say no to is
never offered again.

An install that came from a folder remembers it: the next time, a plain
`phosphor update` goes back there (and pulls it first if it's a git clone),
and `phosphor version` checks that clone for news. `FOLDER` being the
installed copy itself is just a plain update.

The pull shows git's own output, and any prompt git needs (a passphrase, a
credential) reaches you. One that gets no answer in two minutes (a dead
link, a credential helper waiting on a window nobody sees) stops there and
says so, instead of hanging; nothing is installed.

It updates the installed copy in place, fetches only the binaries you're
missing, and gets the deck onto the new code. It restarts the deck only when
it has to. Each change is judged the way `phosphor apply` judges it:

- A tab whose layout changed reloads in place. A tab holding a shell, an
  editor or an assistant asks first.
- A change to zellij's options (`config.kdl`), the bars every tab shares,
  the deck's own service, or how the session starts gets a real
  `phosphor restart`, without asking, as before.
- Code: a tool's pane that still runs an old copy of a changed file gets a
  fresh one, in place (same as Alt-r, r). The web face's service
  (`phosphor-web.service`) and glance's (`phosphor-glance.service`) restart
  with systemctl; a browser reconnects by itself. A file under `share/`
  counts for the tools that read it. A tool that keeps something on screen
  (ask, shell, voice) is not swapped: the update names it, and Alt-r, r gives
  it the new code. Nor is a pane hidden behind another pane's zoom (zellij
  0.45 crashes replacing one): the update says "behind a zoomed pane";
  unzoom, then Alt-r, r.

Each refreshed pane, each restarted service, and the reason the deck was or
wasn't restarted get their own line. `--no-restart` leaves everything running
on the old code, to do later with `phosphor restart`. `--full` skips the
judgement and always restarts.

What counts as changed is measured against the code the deck started with,
not against what was on disk when the update began: code that landed some
other way first (a `--no-restart` update, a `git pull` by hand, a commit in
the clone the deck runs from) still gets refreshed. A deck started before
this was recorded gets a real restart. A process started before this version
has no record of what it loaded, so the first update after this one may
refresh more tool panes than it needs. It still doesn't restart for them.

A real restart only starts the new deck once the old one is proven gone:
zellij no longer lists the session, its service has stopped, and none of its
processes outlived the reaper. If anything is still alive, it stops right
there, says what, and leaves the watchdog off instead of starting new code
next to old panes; once those are gone, `phosphor restart` again. `phosphor
update` exits non-zero when that happens, and when the install itself fails
(then it doesn't restart at all), so an unattended update (cron, a timer)
knows it didn't land. Run from a pane inside the deck, the restart detaches
itself, so there the exit status only covers the install.

Two channels: **stable** follows main, which only moves at a minor or major
version (0.3.0, 0.4.0, 1.0.0...), and the notice shows up only for a new
version; **nightly** follows dev, every patch release and what's done but
not released yet, and the notice shows every new commit with the Unreleased
notes. While the next minor or major is being built, what's new is on
nightly first. Pick one with `phosphor update --channel nightly` or
`--channel stable`.

Which version you run: `phosphor version`. In a git clone it also checks for a
newer one, and the DECK tab shows "new version: u" when there is (u updates).

## If a download fails

GitHub sometimes answers 5xx. The installer retries; if something is still
missing it says so, and running it again fetches only what's missing. Without
zellij it stops: the deck can't run without it.

If the installer itself arrives cut short (`curl ... | sh` over a link that
drops), it runs none of it and sh says `syntax error` or `end of file`: run
the same line again.

## Remove it

    phosphor down
    systemctl --user disable deck.timer deck.service phosphor-glance.service
    rm -rf ~/.phosphor ~/phosphor-deck ~/.config/phosphor ~/.local/share/phosphor ~/.cache/phosphor ~/fleet
    rm -f ~/.config/systemd/user/deck.* ~/.config/systemd/user/fleet-*.service \
          ~/.config/systemd/user/tunnel-*.service ~/.config/systemd/user/phosphor-glance.service \
          ~/.local/bin/phosphor ~/.local/bin/deck \
          ~/.local/bin/phosphor-fleet-poll ~/.local/bin/phosphor-run

`~/.config/zellij` and the binaries in `~/.local/bin` only if you didn't have
them before.
