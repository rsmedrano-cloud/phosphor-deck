---
title: Clipboard
sidebar:
  order: 13
---


Select text in the deck (drag with a finger or the mouse) and it lands on the
clipboard of every device looking at the deck, phone and PC at once (OSC 52).
Pasting into the deck works as usual (Termux: long-press → Paste; PC:
Ctrl+Shift+V).

    phosphor clip notes.txt          # a file onto that clipboard
    git log -1 | phosphor clip       # a pipe
    phosphor clip --save out.txt     # paste, then Ctrl-D: into a file

Up to ~70 KB: Termux drops more than ~100 KB (Android's limit). Move bigger
things through `~/fleet`. Some desktop terminals don't support OSC 52.

**Middle-click paste (X11/Wayland primary selection) doesn't come from this:**
`mouse_mode` (zellij's own setting, on by default so drag-select and pane
resizing work) means your terminal hands every mouse event to zellij instead
of handling selection itself -- the same reason vim or tmux with their own
mouse mode on don't feed your desktop's primary selection either. Your
terminal emulator's own bypass still works underneath zellij: hold **Shift**
while you drag (Alacritty, kitty, foot, GNOME Terminal, xterm, Windows
Terminal...; **Option** in iTerm2) to make a plain selection your terminal
handles itself, which does land in the primary selection -- middle-click
pastes it, same as any other program. Nothing to turn on, and nothing
Phosphor could add on top: primary selection lives in your desktop's X11 or
Wayland session, one machine at a time, independent of the clipboard OSC 52
already bridges across every screen looking at the deck.

**From yazi:** `c` already opens a chord that copies the path, the URL, the
filename... two more join it, on the hovered file, no shell tab needed:
`c` `t` for `phosphor clip` (its contents, onto every screen's clipboard)
and `c` `s` for `phosphor send` (the file itself -- see below). `phosphor
gen` writes both into `~/.config/yazi/keymap.toml`; a `keymap.toml` of your
own is left alone, same as `theme.toml`.

The paste side is always the plain Android/desktop clipboard, not a
Phosphor-specific spot: on the phone it's a long-press → Paste in whatever
app you're pointed at, not something you'll find "inside" Phosphor. And it's
live, not stored: the screen you're pasting into has to be attached to the
deck at the moment you copy, same as the drag-select above. (To copy
on one screen and paste on another without the deck in between, see
below.)

## Copy on one screen, paste on another

All of the above starts in the deck. To copy in a browser on the laptop and
paste on the phone, or the other way, turn on sync in the profile:

    [clipboard]
    sync = true

Each screen's `deck` command then runs a small watcher beside its ssh loop
for as long as the deck runs, and the brain hands each copy on to every
other screen linked at the time. It goes over ssh like the deck itself: no
new port, same key. Nothing is installed or left running on a screen, and
the brain keeps no history: only the clips in flight, in memory. The last
copy wins; a screen that comes in gets what's copied from then on, never
what was copied before it was there.

| screen | copies out | pastes in | needs |
|---|---|---|---|
| Linux, X11 | yes | yes | xclip |
| Linux, X11 with only xsel | no | yes | xsel (it can't see a password manager's mark; xclip can) |
| Linux, Wayland | yes | yes | wl-clipboard (`wl-paste`, `wl-copy`) |
| macOS | yes | yes | nothing: pbcopy and pbpaste |
| Android (Termux) | no | yes | the Termux:API app and `pkg install termux-api` |
| the browser (`phosphor web`) | yes, from SETUP | yes, SETUP's COPY | SETUP open (web manual) |

Android lets only the app in front read the clipboard, so a copy on the
phone still reaches the deck the way it always did: paste it into Termux,
or share it to Termux. Text only, up to `max_kb` (256 KB by default); a
bigger copy, an image or a file stays where it was copied. What a password
manager marks as secret (KeePassXC and friends on Linux, the concealed type
on macOS) never leaves its screen.

A screen links once its `deck` command knows about sync: `phosphor gen` on
another computer, the phone or screen kit again on a phone or a screen that
got it that way (`phosphor phone` shows how), even from inside the deck: a
`deck` that's running keeps the copy it started with. After that, turning sync
on or off is just the profile: each `deck` asks the brain when it starts.
`phosphor doctor` counts the linked screens, and `phosphor screens` marks
them `clip`. Nothing happens on a desktop whose clipboard tool is missing. A
phone without Termux:API still links, so it says what it lacks: `phosphor
screens` marks it `clip?` and `phosphor doctor` names the missing piece
(`pkg install termux-api`, or the Termux:API app: both are needed, and
the app comes from wherever Termux came from, F-Droid or GitHub).

## A real file

The clipboard only ever moves text -- a 70 KB cap, and even under that, what
lands on your phone is pasted text, not a file your gallery or a "share to"
sheet can open. For an actual file, of any size or type, saved as itself:

    phosphor send notes.md               # one real file
    phosphor send report.pdf --timeout 60

It opens a one-time link on your tailnet (or your LAN, without one) behind a
random token, listening only on the address the link names, not on every
interface (if that address can't be bound it says so and listens on all of
them), prints it with a QR to scan, and shuts itself down the moment
someone downloads it -- or after the timeout (default 180s) if nobody does.
Nothing is kept running, nothing is stored anywhere: it's the deck-native
version of the throwaway "open a port, send the file, close it" script
you'd otherwise reach for by hand. Scan the QR from your phone's camera
(or `curl` the link) and it saves as a real file, e.g. to Downloads.
The link is also printed as a clickable hyperlink (OSC 8: a tap or click opens it,
if your terminal supports it) and copied to the clipboard of every screen looking
at the deck, so on a phone it's paste into the browser, no scanning or retyping.
From yazi, `c` `s` does the same to the hovered file; `s` in the DECK tab,
or the send card, walks your folders (and `~/fleet`) to pick one. From a
browser, the web face's file browser does the same: ↓ DOWNLOAD saves the
selected file (web manual, "yazi's place").

## The other way: getting a file in

`send` and `clip` both move things out of the deck. For the opposite --
a photo you just took, a screenshot from whatever device you're actually
holding -- there's `phosphor receive`: the same one-time link and QR, but an
upload page instead of a download. Open it on the device that has the file,
send it, and it lands in `~/received` (or `--dir FOLDER`), never overwriting
one that's already there. The link dies the moment a file arrives, or after
the timeout (default 180s) if nobody sends one -- same tailnet-or-LAN reach
as `send`, deliberate every time, nothing automatic. This is the piece
`clip`'s OSC 52 bridge can't cover (a real file, not ~70 KB of text) and
that copying a file onto the brain by hand and typing "I left it in ~/x"
into an assistant's pane used to stand in for: run `phosphor receive` from
the same pane, send the file from wherever it actually is, and it's a real
path on disk an assistant can `Read` directly, no detour through another
device's mount or another copy step.

From the DECK tab it's `R`. On an Android phone with the kit there's a
shorter way still: Share, Termux, Edit (phones manual). From a browser, the
web face's file browser does the same: ↑ UPLOAD sends files into the folder
you're looking at (web manual, "yazi's place").

    phosphor receive                       # into ~/received, 180s to use it
    phosphor receive --dir ~/inbox --timeout 60
