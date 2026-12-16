#!/bin/sh
# ─────────────────────────────────────────────────────────────
#  Phosphor Deck · installer
#
#    curl -fsSL https://raw.githubusercontent.com/rsmedrano-cloud/phosphor-deck/main/install.sh | sh
#
#  Fetches the static binaries it needs, leaves the repo in
#  ~/phosphor-deck and points you to `phosphor doctor`. No root:
#  everything goes to ~/.local/bin. If something needs sudo, it
#  tells you and carries on without it.
# ─────────────────────────────────────────────────────────────
# All of it is one function, called on the last line: piped into sh, a
# download cut short is a syntax error that runs nothing, never half of it.
install_phosphor() {
set -eu

REPO="${PHOSPHOR_REPO:-}"
# Only reached with nothing else to work from (no PHOSPHOR_REPO, not run
# from a local copy): the public mirror, so `curl | sh` on a clean machine
# actually finishes instead of downloading binaries with no `phosphor` to
# run them.
DEFAULT_REPO="https://github.com/rsmedrano-cloud/phosphor-deck.git"
# The same code as a tarball, for a machine without git. main, like the clone.
TARBALL="${PHOSPHOR_TARBALL:-https://github.com/rsmedrano-cloud/phosphor-deck/archive/refs/heads/main.tar.gz}"
# New installs go to a hidden folder; an install that already exists keeps
# its place, so updating never moves anything under your feet.
DEST="${PHOSPHOR_DEST:-}"
[ -n "$DEST" ] || { if [ -d "$HOME/phosphor-deck" ]; then DEST="$HOME/phosphor-deck"; else DEST="$HOME/.phosphor"; fi; }
BIN="$HOME/.local/bin"

g()  { printf '\033[38;2;51;255;68m%s\033[0m\n'  "$1"; }
a()  { printf '\033[38;2;255;176;0m%s\033[0m\n'  "$1"; }
r()  { printf '\033[38;2;255;51;68m%s\033[0m\n'  "$1"; }
d()  { printf '\033[38;2;107;154;118m%s\033[0m\n' "$1"; }
say() { printf '  %s\n' "$1"; }

need() { command -v "$1" >/dev/null 2>&1; }

arch_tag() {
  case "$(uname -m)" in
    x86_64|amd64) echo x86_64 ;;
    aarch64|arm64) echo aarch64 ;;
    armv7l|armv6l) echo arm ;;
    *) echo unsupported ;;
  esac
}

# GitHub hiccups (5xx) happen: retry, and prefer the fixed "latest/download"
# links, which don't use the API or its rate limit.
RETRY="--retry 3 --retry-delay 2"
curl --help all 2>/dev/null | grep -q -- --retry-all-errors && RETRY="$RETRY --retry-all-errors"

# fetch <binary> <direct url, or empty> <repo> <asset regex for the API> [release]
# release: the API's path for it, "latest" unless given ("tags/v1.2.3")
fetch() {
  name="$1"; url="$2"; repo="$3"; pat="$4"; rel="${5:-latest}"
  if [ -x "$BIN/$name" ]; then say "· $name already there"; return 0; fi
  if [ -z "$url" ]; then
    url=$(curl -fsSL $RETRY "https://api.github.com/repos/$repo/releases/$rel" 2>/dev/null \
          | grep browser_download_url | grep -E "$pat" | head -1 | cut -d\" -f4) || true
  fi
  if [ -z "${url:-}" ]; then a "  ! $name: no release found for $(arch_tag) (GitHub busy? run it again)"; return 1; fi
  tmp=$(mktemp -d); f="$tmp/$(basename "$url")"
  if ! curl -fsSL $RETRY -o "$f" "$url"; then
    # plan B: the same asset through the API's own link
    alt=""
    [ -n "$repo" ] && alt=$(curl -fsSL $RETRY "https://api.github.com/repos/$repo/releases/$rel" 2>/dev/null \
          | grep browser_download_url | grep -F "$(basename "$url")" | head -1 | cut -d\" -f4) || true
    if [ -z "$alt" ] || ! curl -fsSL $RETRY -o "$f" "$alt"; then
      r "  ! $name: download failed (GitHub busy? run it again)"; rm -rf "$tmp"; return 1
    fi
  fi
  case "$f" in
    *.tar.gz|*.tgz)  tar xzf "$f" -C "$tmp" ;;
    *.tar.xz)        tar xJf "$f" -C "$tmp" ;;
    *.tar.bz2)       tar xjf "$f" -C "$tmp" ;;
    *.zip)           python3 -c "import zipfile,sys;zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$f" "$tmp" ;;
    *)               cp "$f" "$tmp/$name" ;;
  esac
  found=$(find "$tmp" -type f \( -name "$name" -o -name "$name.exe" \) | head -1)
  [ -z "$found" ] && found=$(find "$tmp" -type f -size +100k ! -name "*.tar*" ! -name "*.zip" \
                              ! -name "*.md" ! -name "*.txt" | head -1)
  if [ -z "$found" ]; then r "  ! $name: couldn't find the binary"; rm -rf "$tmp"; return 1; fi
  install -Dm755 "$found" "$BIN/$name"; rm -rf "$tmp"
  g "  + $name"
}

# untar <dest>: the tarball's code into dest, over what's there. A marker says
# where it came from, so running the installer again (still no git) refreshes it.
untar() {
  tmp=$(mktemp -d)
  if ! curl -fsSL $RETRY -o "$tmp/src.tar.gz" "$TARBALL" \
     || ! mkdir -p "$tmp/src" || ! tar xzf "$tmp/src.tar.gz" -C "$tmp/src" --strip-components=1 \
     || [ ! -f "$tmp/src/phosphor" ]; then
    rm -rf "$tmp"; return 1
  fi
  mkdir -p "$1"
  if need rsync; then rsync -a --delete --exclude .phosphor-tarball "$tmp/src"/ "$1"/
  else (cd "$tmp/src" && tar -cf - .) | (cd "$1" && tar -xf -); fi
  printf '%s\n' "$TARBALL" > "$1/.phosphor-tarball"
  rm -rf "$tmp"
}

printf '\n'
g "  PHOSPHOR DECK"
d "  installer — none of this needs root"
printf '\n'

A=$(arch_tag)
[ "$A" = unsupported ] && { r "  unsupported architecture: $(uname -m)"; exit 1; }
say "machine: $(uname -s) $(uname -m)  ->  $A"

for t in curl tar python3; do
  need "$t" || { r "  '$t' is missing and it's essential"; exit 1; }
done

mkdir -p "$BIN"

printf '\n'; d "── repo ──"
if [ -d "$DEST/.git" ]; then
  say "already in $DEST"
elif [ -n "$REPO" ]; then
  need git || { r "  git is missing"; exit 1; }
  git clone -q "$REPO" "$DEST" || { r "  couldn't clone $REPO (busy? run it again)"; exit 1; }
  g "  + cloned into $DEST"
else
  # run as a file (sh install.sh): its folder may be a copy to install. Piped
  # (curl | sh), $0 is the shell, and the folder you happen to be in isn't one.
  SRC=""
  case "$0" in
    install.sh|*/install.sh) [ -f "$0" ] && SRC=$(cd "$(dirname "$0")" 2>/dev/null && pwd) ;;
  esac
  if [ -n "$SRC" ] && [ -f "$SRC/phosphor" ] && [ "$SRC" != "$DEST" ]; then
    # run from a copy: install it, or update what's already there
    # never the .git: a copy with someone else's .git is a clone that lies
    if [ -e "$DEST" ]; then
      if need rsync; then rsync -a --delete --exclude .git --exclude .phosphor-source "$SRC"/ "$DEST"/
      else (cd "$SRC" && tar --exclude=.git -cf - .) | (cd "$DEST" && tar -xf -); fi
      g "  + updated $DEST from $SRC"
    else
      mkdir -p "$DEST" && (cd "$SRC" && tar --exclude=.git -cf - .) | (cd "$DEST" && tar -xf -) \
        && g "  + copied $SRC -> $DEST"
    fi
    # from a git clone: remember it, so update and the version check go back there
    if [ -d "$SRC/.git" ]; then
      printf '{"src": "%s", "commit": "%s"}\n' "$SRC" "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" \
        > "$DEST/.phosphor-source"
    fi
  elif [ -f "$DEST/.phosphor-tarball" ]; then
    # installed from the tarball: this run brings the newer one
    if untar "$DEST"; then g "  + updated $DEST (a download, no git)"
    else a "  ! couldn't download a newer copy: $DEST stays as it was"; fi
  elif [ -f "$DEST/phosphor" ]; then
    say "using $DEST"
  elif need git; then
    say "no local copy and no PHOSPHOR_REPO: cloning the public repo"
    git clone -q "$DEFAULT_REPO" "$DEST" \
      || { r "  couldn't clone Phosphor (GitHub busy? run it again)"; exit 1; }
    g "  + cloned into $DEST"
  else
    say "no git here: downloading the public repo instead"
    untar "$DEST" || { r "  couldn't download Phosphor (GitHub busy? run it again)"; exit 1; }
    g "  + downloaded into $DEST"
  fi
fi

printf '\n'; d "── deck binaries ──"
case "$A" in
  x86_64)  M=x86_64;  GO=amd64; BT=x86_64-unknown-linux-musl;     GP=x86_64 ;;
  aarch64) M=aarch64; GO=arm64; BT=aarch64-unknown-linux-musl;    GP=arm64  ;;
  arm)     M=arm;     GO=arm;   BT=armv7-unknown-linux-musleabi;  GP=""     ;;
esac
GH=https://github.com
d64() { [ "$A" = arm ] && echo "" || echo "$1"; }   # 32-bit ARM: ask the API

# zellij: the version Phosphor is tested with (share/versions.json), not the
# newest: the deck leans on that version's behavior, and a new release can
# change it. PHOSPHOR_ZELLIJ=latest (or another version) overrides it.
ZV="${PHOSPHOR_ZELLIJ:-$(sed -n 's/.*"zellij": *"\([^"]*\)".*/\1/p' "$DEST/share/versions.json" 2>/dev/null | head -1)}"
ZV="${ZV#v}"
if [ -z "$ZV" ] || [ "$ZV" = latest ]; then ZREL=latest; ZDL=latest/download
else ZREL="tags/v$ZV"; ZDL="download/v$ZV"; fi
fetch zellij "$(d64 $GH/zellij-org/zellij/releases/$ZDL/zellij-$M-unknown-linux-musl.tar.gz)" \
      zellij-org/zellij "zellij-.*linux-musl.*\.tar\.gz" "$ZREL" || true
fetch rclone "https://downloads.rclone.org/rclone-current-linux-$GO.zip" rclone/rclone "" || true
fetch yazi   "$(d64 $GH/sxyazi/yazi/releases/latest/download/yazi-$M-unknown-linux-musl.zip)" \
      sxyazi/yazi "yazi-.*linux-musl.*\.zip" || true
fetch gping  "$(d64 $GH/orf/gping/releases/latest/download/gping-Linux-musl-$GP.tar.gz)" \
      orf/gping "gping-Linux-.*\.tar\.gz" || true
fetch btop   "$GH/aristocratos/btop/releases/latest/download/btop-$BT.tar.gz" aristocratos/btop "" || true
fetch ctop   "" bcicen/ctop "ctop-.*-linux-$GO\"" || true

# The optional Rust rewrites (rust/fleet-poll, rust/run; see #32): bare
# static binaries, not archives, on our own GitHub mirror's latest release
# -- x86_64 and aarch64 only, and never released to begin with on 32-bit
# ARM (see tests/release.py's sync_github_binaries()). Nothing here fails
# the install: both tools fall back to their own Python/shell versions
# (deckconf.exe() first checks ~/.local/bin, same as everything else) when
# the binary just isn't there.
if [ "$A" != arm ]; then
  fetch phosphor-fleet-poll "$GH/rsmedrano-cloud/phosphor-deck/releases/latest/download/phosphor-fleet-poll-$M-unknown-linux-musl" \
        rsmedrano-cloud/phosphor-deck "phosphor-fleet-poll-$M-unknown-linux-musl\$" || true
  fetch phosphor-run "$GH/rsmedrano-cloud/phosphor-deck/releases/latest/download/phosphor-run-$M-unknown-linux-musl" \
        rsmedrano-cloud/phosphor-deck "phosphor-run-$M-unknown-linux-musl\$" || true
fi

if [ ! -x "$BIN/zellij" ]; then
  r "  ! zellij couldn't be installed and the deck can't run without it."
  say "    Usually GitHub being busy: run install.sh again in a minute."
  exit 1
fi

printf '\n'; d "── commands ──"
if [ -f "$DEST/phosphor" ]; then
  ln -sf "$DEST/phosphor" "$BIN/phosphor"
  g "  + phosphor -> $DEST/phosphor"
else
  a "  ! couldn't find $DEST/phosphor"
fi
# one word to get in, from the first minute (gen keeps it updated later)
if [ -f "$DEST/phosphor" ]; then
  printf '#!/bin/sh\n# written by install.sh; phosphor gen keeps it updated\nexec "%s" attach\n' "$DEST/phosphor" > "$BIN/deck"
  chmod +x "$BIN/deck"
  g "  + deck  (one word to get into the deck)"
fi

# An existing deck: regenerate from its profile. Done here and not only in
# `phosphor update`, so even an update run by an older phosphor (which
# doesn't know it should) ends with files that match the new code.
# PHOSPHOR_NO_GEN=1: `phosphor update` runs gen itself next, through apply,
# to see what it writes differently (#192).
P="${PHOSPHOR_PROFILE:-$HOME/.config/phosphor/deck.toml}"
if [ -f "$DEST/phosphor" ] && [ -f "$P" ] && [ -z "${PHOSPHOR_NO_GEN:-}" ]; then
  if "$DEST/phosphor" gen >/dev/null 2>&1; then g "  + regenerated from your profile (layouts, units, mounts)"
  else a "  ! phosphor gen failed: run it to see why"; fi
fi

printf '\n'; d "── done ──"
# an update only reaches the panes when the deck restarts
# (not when `phosphor update` brings it up to the new code itself, right after)
if [ -z "${PHOSPHOR_NO_GEN:-}" ] && "$BIN/zellij" list-sessions -n 2>/dev/null | grep -q .; then
  a "  ! the deck is running the code it started with"
  say "    phosphor restart   to run this version"
fi
# tab completion, once, for the shell you use
rc=~/.bashrc; line="source <(\"$BIN/phosphor\" completion bash)"
case "${SHELL:-}" in *zsh) rc=~/.zshrc; line="source <(\"$BIN/phosphor\" completion zsh)" ;; esac
if [ -w "$rc" ] || [ ! -e "$rc" ]; then
  grep -qs "phosphor\" completion" "$rc" || { printf '%s\n' "$line" >> "$rc"; g "  + tab completion in $(basename $rc)"; }
fi
say "the binaries are in $BIN"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) a "  ! $BIN isn't in your PATH"
     rc=~/.bashrc; case "${SHELL:-}" in *zsh) rc=~/.zshrc ;; esac
     say "    echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> $rc   (then open a new terminal)" ;;
esac
printf '\n'
# Straight into the wizard when there's a terminal to ask on (not with
# curl | sh in a script, not in the from-zero test).
if [ -f "$DEST/phosphor" ] && [ -z "${PHOSPHOR_NO_WIZARD:-}" ] && (: </dev/tty) 2>/dev/null; then
  printf '  set it up now? the wizard asks a few things, then the deck starts [Y/n] '
  read ans </dev/tty || ans=n
  case "$ans" in [nN]*) ;; *) exec "$BIN/phosphor" init </dev/tty ;; esac
fi
say "next:"
g  "    phosphor doctor"
d  "    checks this machine can run the deck"
g  "    phosphor init"
d  "    builds your profile with a few questions"
g  "    phosphor gen && phosphor up"
d  "    generates the deck and starts it"
g  "    deck"
d  "    and you're in (the same word from any machine)"
printf '\n'
}
install_phosphor
