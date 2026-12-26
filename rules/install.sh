#!/usr/bin/env bash
# Install the coding-spellbook rules for Claude Code. A plugin cannot install rules, so run this once,
# and again after a plugin update.
#
#   bash rules/install.sh              copy rules/*.md to <config>/rules/coding-spellbook/
#   bash rules/install.sh --dry-run    show what would change; change nothing
#   bash rules/install.sh --uninstall  remove the installed rules
#   bash rules/install.sh --force      also replace or remove rule files that you edited after install
#
# <config> is $CLAUDE_CONFIG_DIR if it is set, else ~/.claude. Claude Code loads these rules at the start of
# every session. The script writes only inside <config>/rules/coding-spellbook/ (it does follow a rules/
# folder that you made a symlink). It does not replace or remove a file that you edited after install
# (unless --force). A rule that a plugin update removed is removed here too.
set -euo pipefail
shopt -s nullglob

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/rules/coding-spellbook"
STATE="$DEST/.installed"   # one line per file: "<sha256><TAB><name>"
MODE=install FORCE=0 DRY=0
for arg in "$@"; do
  case "$arg" in
    --uninstall) MODE=uninstall ;;
    --dry-run) DRY=1 ;;
    --force) FORCE=1 ;;
    -h|--help) sed -n '2,13p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "install.sh: unknown option $arg" >&2; exit 2 ;;
  esac
done

sha() {
  if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}
safe_name() {  # a plain file name in DEST: no folder part, not hidden, ends in .md
  [[ -n "$1" && "$1" != */* && "$1" != .* && "$1" == *.md ]]
}
# The hash recorded for a name at the last install, or nothing. Works in bash 3.2 (macOS): no arrays.
old_hash() { [[ -f "$STATE" ]] && awk -F'\t' -v n="$1" '$2 == n { print $1; exit }' "$STATE" || true; }
old_names() { [[ -f "$STATE" ]] && cut -f2- "$STATE" | while IFS= read -r n; do safe_name "$n" && echo "$n"; done || true; }
run() { if [[ $DRY -eq 1 ]]; then echo "would: $*"; else "$@"; fi; }
say() { [[ $DRY -eq 1 ]] || echo "$@"; }
# remove_if_ours <name>: remove an installed file unless the user edited it
remove_if_ours() {
  local f="$DEST/$1"
  [[ -f "$f" ]] || return 0
  if [[ "$(sha "$f")" != "$(old_hash "$1")" && $FORCE -eq 0 ]]; then
    echo "kept (you edited it; --force removes it): $f"
  else
    run rm -f "$f"; say "removed: $f"; changed=$((changed + 1))
  fi
}

if [[ -L "$DEST" ]]; then echo "install.sh: $DEST is a symlink; refusing to write through it" >&2; exit 1; fi

changed=0
if [[ $MODE == uninstall ]]; then
  [[ -f "$STATE" ]] || { echo "nothing to remove: $STATE not found"; exit 0; }
  old_names | while IFS= read -r name; do remove_if_ours "$name"; done
  run rm -f "$STATE"
  [[ $DRY -eq 1 ]] || rmdir "$DEST" 2>/dev/null || true
  exit 0
fi

set -- "$SRC"/*.md
if [[ $# -eq 0 ]]; then echo "no rules to install in $SRC"; exit 0; fi

[[ -d "$DEST" ]] || run mkdir -p "$DEST"
NEW="$(mktemp)"   # the next state: "<sha256><TAB><name>" lines
trap 'rm -f "$NEW"' EXIT
for src in "$@"; do
  name="$(basename "$src")"
  safe_name "$name" || { echo "skipped (unusual file name): $name"; continue; }
  dest="$DEST/$name"
  want="$(sha "$src")"
  if [[ -f "$dest" ]]; then
    have="$(sha "$dest")"
    if [[ "$have" == "$want" ]]; then printf '%s\t%s\n' "$want" "$name" >> "$NEW"; continue; fi
    old="$(old_hash "$name")"
    if [[ "$have" != "$old" && $FORCE -eq 0 ]]; then
      echo "skipped (edited after install; --force replaces it): $dest"
      [[ -z "$old" ]] || printf '%s\t%s\n' "$old" "$name" >> "$NEW"
      continue
    fi
  fi
  run cp "$src" "$dest"; say "installed: $dest"; changed=$((changed + 1))
  printf '%s\t%s\n' "$want" "$name" >> "$NEW"
done
while IFS= read -r name; do   # rules that the plugin no longer ships
  [[ -f "$SRC/$name" ]] || remove_if_ours "$name"
done < <(old_names)
if [[ $DRY -eq 0 ]]; then
  tmp="$(mktemp "$DEST/.installed.XXXXXX")"
  cat "$NEW" > "$tmp"
  mv "$tmp" "$STATE"
  echo "$changed file(s) changed in $DEST. Start a new Claude Code session to load them."
else
  echo "$changed file(s) would change in $DEST."
fi
