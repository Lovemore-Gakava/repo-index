#!/usr/bin/env bash
# One-off: add theme-* topics to your own repos from topics.tsv.
# Run from the repo root on a machine where `gh auth status` is logged in:
#   bash scripts/apply_topics.sh
# Safe to re-run: --add-topic only adds, never removes existing topics.
# Archived repos are read-only and are skipped (the README files them under
# the archive theme automatically).
set -u
OWNER="Lovemore-Gakava"
cd "$(dirname "$0")/.."

ok=0; skipped=0; failed=0
while IFS=$'\t' read -r repo topic; do
  [ -z "$repo" ] && continue
  if [ "$(gh repo view "$OWNER/$repo" --json isArchived -q .isArchived 2>/dev/null)" = "true" ]; then
    echo "skip  $repo (archived)"; skipped=$((skipped+1)); continue
  fi
  if gh repo edit "$OWNER/$repo" --add-topic "$topic" >/dev/null; then
    echo "ok    $repo -> $topic"; ok=$((ok+1))
  else
    echo "FAIL  $repo"; failed=$((failed+1))
  fi
done < topics.tsv

echo "done: $ok tagged, $skipped skipped, $failed failed"
