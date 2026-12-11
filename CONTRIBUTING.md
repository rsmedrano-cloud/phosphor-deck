# Contributing

**Everything you need. Nothing you don't.** (borrowed, gratefully, from
SolarOS)

A change belongs upstream when it serves anyone running a deck, measured
against the project's four tests:

- the screen doesn't invade the room;
- quick access to what matters;
- moving between devices without drama;
- what you left on one device is there on the next.

Things that are yours — your machines, your chat server, the assistant and
documents you prepare notes with — go in your profile, not in the code. A
feature existing in your fork is not, by itself, a reason to merge it.

Before a pull request:

- `sh tests/check.sh` passes: the fast checks, about two minutes (one
  step per core; `-j1` for one at a time), no docker;
- `python3 tests/edit-check.py` passes if you touched keys, tabs or the +
  menu: a throwaway zellij in its own HOME, driven by keys and taps (needs
  zellij; `tests/fetch-zellij.py` gets the pinned one, `--latest` the newest);
- `sh tests/from-zero.sh` (also `DISTRO=ubuntu|fedora|arch`, files in
  tests/distros/) and `python3 tests/tester-sim.py` pass (docker: a
  clean install in a systemd container; the pipeline runs the other
  distros only at a tag, on main, or when the install itself changed);
- `python3 tests/update-check.py` passes if you touched updates or channels
  (needs git).

GitLab (`.gitlab-ci.yml`) runs all of them on the brain's own runner, only
for protected refs, and only where stable moves (a minor's tag, main): a
push to dev runs none, so the local checks are dev's gate. Nobody's code
runs on the brain without the maintainer pushing it, so a merge request is
checked locally first. `python3 tests/ci.py REF` waits for a pipeline and prints
only what matters: a line per job, and the end of a failed job's log. A bug
found by hand becomes a failing test before it's fixed. A test that fails
now and then goes into `tests/flaky.json` with why: `tests/flaky.py` gives
it a second run before it fails a job, and counts every save with the
end of the run that failed (`python3 tests/flaky.py` lists them, `--tail
TEST` shows that end; ci.py names them under their job). The rest of
the list:

- `phosphor docs --check` passes: a change in behavior updates doc/manual/,
  and AGENTS.md is rebuilt with `phosphor docs`; a manual page edit also
  needs `python3 doc/site/build.py` (`tests/site-check.py`, in check.sh,
  catches a forgotten one) -- it's the same source rendered a third way,
  as the manual site (`site/`, Astro + Starlight). That script needs only
  the standard library; actually building the site (what CI's `site` job
  and `.github/workflows/pages.yml` do) needs Node 22+ -- `cd site && npm
  install && npm run build` -- nothing else in Phosphor does, so this is
  the one exception to "no dependencies beyond a POSIX shell";
- CHANGELOG.md says what users get, under `## Unreleased` (the pipeline's docs
  job fails code without it; `[no-changelog]` in the commit for a refactor);
- `phosphor privacy` is clean;
- comments only where a choice isn't obvious.

## Python, POSIX sh, and where Rust pays off

Phosphor is Python + POSIX sh because it's glue around zellij/ssh/rclone/
systemd and the design keeps moving; that stays the default. Where a piece
is long-lived or multiplied across panes rather than one-shot, and rewriting
it in Rust pays off in memory or reliability, it can get one -- always
**optional and additive**: a Python fallback stays the only thing a plain
`sh install.sh` ever needs, and nothing breaks for a checkout without a Rust
toolchain. Two so far, each with its own README for how it's wired in
(or isn't yet) and how to build it: `rust/fleet-poll` (feeding `phosphor
fleet`'s `fleet.json`, picked up automatically when it's installed) and
`rust/run` (`lib/run.py`'s watcher, every pane -- not picked up automatically
yet; try it on one tab by pointing that pane's `cmd` at the built binary).
On x86_64/aarch64, `install.sh` now fetches both from the GitHub mirror's
latest release (#32): the `rust-release` CI job cross-compiles them with
plain rustup targets (a musl.cc toolchain for aarch64's linker -- see its
own comment in `.gitlab-ci.yml` for why not the more common `cross`/docker
route), only at a tag, and `tests/release.py --main` attaches them to a
real GitHub Release (never a dev/nightly one -- see its own
`sync_github_binaries()` for why). Missing or the wrong architecture still
just falls back silently: fetching them is best-effort, same as the other
bundled binaries.
Neither's `cargo test` is in `tests/check.sh` (its images, `python:3.12-slim`
and `alpine`, carry no Rust toolchain, and adding one there is its own
topic) -- but both do run in CI, in every pipeline (a minor's tag, main), as their
own `rust-test` job (`rust:1-bookworm`, no cross-compiling, so it's cheap
enough to run every time unlike `rust-release` below). That job exists
because its absence once let a real bug ship: the same fix landed in
`lib/fleet.py` and `lib/run.py` without anyone noticing `rust/fleet-poll`
and `rust/run` still had the old, buggy behavior, since nothing was
checking their tests at all. Run them by hand from each crate's folder too
when you're changing one (`cargo test`).

Running another program from Python goes through `lib/proc.py`:
`proc.zellij()` for zellij's path (`~/.local/bin` first: a systemd unit's
and the zellij server's PATH lack it), `proc.run()`/`proc.sh()` for a
command that comes back as exit code -1 instead of raising when it's
missing or times out, and `proc.ssh(target, command)` for the argv of an
ssh nobody is there to answer (BatchMode; `persist=` rides FLEET's
ControlMaster socket). `tests/proc-check.py` fails a module that builds
its own again.

## Branches

`dev` is where work happens; `main` is what stable users run. A topic is done
when its tests pass on `dev`, with a CHANGELOG.md entry written for the people
who use it, not for the code. Patch releases stay on `dev`, the nightly
channel; `main` only moves at a minor (or major) version, so stable
users never get half a milestone.

What's done but not released goes under `## Unreleased` at the top of
CHANGELOG.md; a release turns that heading into the version. Not every merge
is a release: small things wait until there's something worth announcing,
and the "new version" notice only fires when VERSION changes.

A release is one command from a dev checkout: `python3 tests/release.py
1.0.1 "a short title"`. It checks where it stands, bumps VERSION, turns
`## Unreleased` into the version and pushes the tag; a patch runs no pipeline
and glab publishes its notes. With `--main` (a minor) it waits for the tag's
pipeline, whose release job publishes the notes from CHANGELOG.md once every
test passed, and only then fast-forwards main to it.
