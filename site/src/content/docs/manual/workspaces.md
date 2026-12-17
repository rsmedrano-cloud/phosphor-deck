---
title: Workspaces
sidebar:
  order: 9
---


A workspace is a tab for one idea: its own folder, its own git repository,
and one or two AI assistants that know what they're working on.

## Opening one, start to finish

An idea comes up while you're looking at NOTES: you press `i` (idea), write
it, done -- it's a note, nothing more yet. Later you decide it's worth its
own tab: pick it, press `w`. Phosphor shows you the note (title, kind,
author, date) and asks if that's the one, then:

- creates `[deck] projects` (default `~/projects`) `/NAME`, `NAME` from the
  note's title;
- copies the note into `BRIEF.md`, and adds a line to the note itself
  saying where it went;
- writes an `AGENTS.md` per assistant (see below) and an empty `NOTES.md`;
- asks what shape the tab is (see the table), then adds it to your
  profile and opens it.

A whole project instead of one note: put the cursor on its folder in NOTES
(`phosphor`, say, with its hundreds of notes) and press `w`. If a workspace
of that name exists, it opens; otherwise you tick any other projects that
go with it (one whose name starts the same, like `phosphor-deck`, comes
ticked), and `BRIEF.md` is their latest decisions, summaries and todos, a
line each, newest first (`--project`, below).

The same thing, without a note: the tab bar's `+` → **workspace**, or
`phosphor workspace new NAME` from a shell.

| shape | the tab |
|---|---|
| one | one assistant in the workspace folder |
| two | two assistants side by side, each in its own part (`frontend/`, `backend/` or any two names) |
| shell | an assistant and a shell next to it |

![A two-part workspace, graph and theme: yazi on the folder, BRIEF.md and the graph part's AGENTS.md on the right](../../../assets/img/workspaces/workspace-folder.png)

The tab is kept in your profile like any other, so it comes back after
`phosphor restart`. What "comes back" means depends on the assistant:
**claude** resumes its last conversation there (`claude --continue`, or a
fresh one if there wasn't one yet), and so do **aider**
(`--restore-chat-history`) and **agy** (`--continue`); **gemini**, **codex**
and **opencode** just start over -- there's no equivalent for them yet, so
whatever context they had lives only in that session and in what got
written to the notebook before it ended.

The first time a pane starts, that assistant is asked to read its own
`AGENTS.md` and `BRIEF.md` and say where things stand -- so arriving at a
workspace you didn't just create still tells you something.

## What's in the folder

| file | what |
|---|---|
| AGENTS.md | who this assistant is, which folder it owns, how to hand off |
| CLAUDE.md / GEMINI.md | `@AGENTS.md`, for the assistants that read their own file |
| BRIEF.md | the note the workspace was opened from (if any) |
| NOTES.md | the workspace's own notebook |

Nothing that already exists is overwritten: `phosphor workspace new` on a
folder you have adds only the missing files, and says which ones it left alone.

Just an assistant in a folder you already have, no workspace files at all:
`+` (or Alt-n) → the assistant, then pick the folder -- here, one of your
projects folder, or `/` to type any other. Tick "keep this tab" first and it
comes back there after a restart.

## Two notebooks, not one

Easy to mix up, so worth saying plainly: **Alt-j**, anywhere in the deck
(workspace tab included), writes to *your* notebook -- the one `phosphor
notes` shows, tagged with whatever tab you were in. It's yours, for you.

The workspace's own `NOTES.md` is a different file, and nothing writes to
it automatically. It's how the assistants -- and you, if you want in on it
-- hand work to each other on purpose:

    phosphor note --file ~/projects/NAME/NOTES.md --by backend --kind decision "the API returns JSON"
    phosphor notes --file ~/projects/NAME/NOTES.md

Every workspace `AGENTS.md` tells its assistant this same command, so it
knows to leave a note before it stops rather than let context evaporate
when the pane restarts.

What you should see from outside -- a release, a decision for the whole
deck -- goes to *your* notebook, filed under the workspace as its project.
From the workspace's folder (an assistant there) or its tab (Alt-j) a note
takes that name by itself; `--project NAME` says it anywhere else. NOTES
shows each project as a folder, so one workspace's notes don't bury the rest.

So a name can be three things, and they line up on purpose:

| | where | what |
|---|---|---|
| a **project** | `#NAME` on a note in your notebook | a folder in NOTES; any word, workspace or not |
| a **workspace** | `~/projects/NAME` and its tab | a project too: its folder in NOTES says `workspace` (◆ in `m`'s Tab) |
| its **NOTES.md** | inside that folder | the assistants' own notebook, not yours: `phosphor notes --file` |

A project needs no workspace (`#krpro` can be just a word), and a
workspace's notes in *your* notebook are its project folder, never its
NOTES.md. Nobody types into another assistant's pane --
the notebook is the only channel between them.

You don't have to go polling it to find out: the moment a workspace's
`NOTES.md` changes, its tab gets marked the same way a chat mention marks
COMMS (`<TAB> ●N`, no floating panes -- see mentions), cleared the moment
you actually look at that tab.

"One device, then another" also makes it easy to leave a workspace with
uncommitted changes (or committed, but never pushed) and forget which
machine has them. `phosphor glance` and the DECK tab's own status line
both call out any workspace that's dirty or ahead/behind its upstream --
`git init` runs for you when a workspace is created (with a first commit
of its own scaffold, so a fresh workspace starts clean, not flagged from
day one), but nothing pushes or pulls for you: that stays yours to do by
hand, same as any other git repo.

The same from a browser: on the web face, a login that may type can make,
open and close a workspace (+ ◆ WORKSPACE), and a workspace's own screen
shows its assistants, folder, notebook and issues. See web.md, Workspaces.

## Commands

- `phosphor workspace new [NAME] [--shape one|two|shell] [--parts "a b"] [--assistant claude|gemini|codex|opencode|aider|agy]`
  `[--brief FILE | --note TEXT | --note-file FILE | --project NAME[,NAME]] [--folder-only]` — `--note` takes the note whose title contains TEXT,
  `--note-file` a note's exact text from a file (the NOTES tab uses it), `--project` the latest
  notes of one or more notebook projects (`w` on a project's folder in NOTES; the name defaults
  to the first project's);
  `--folder-only` writes the folder and leaves the profile and tabs alone (an assistant can use it).
- `phosphor workspace open NAME` — go to its tab, or open it (inside the deck).
- `phosphor workspace list [--json]` — the workspaces in your projects folder (`--json`: with
  each one's git state).
- `phosphor workspace rm NAME [--yes]` — done with one: its tab out of your profile (and closed,
  if it's open in the deck), its folder moved into `~/.local/share/phosphor/trash/NAME-DATE`
  instead of deleted -- a dirty one still has work in it, so getting it back is moving that
  folder back. It asks first; without a terminal only `--yes` does it. Empty the trash by hand.
- `phosphor workspace` — the same, as a panel (also `z` in the DECK tab): each one's git state
  (dirty, ↑ ahead, ↓ behind), Enter opens its tab, `d` shows its diff and any commits not pushed,
  `n` makes a new one, `x` asks y/n and removes it the same way as `rm`. Rows and keys
  answer a tap, and the git state refreshes on its own every few seconds.
