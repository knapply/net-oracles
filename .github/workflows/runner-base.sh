#!/usr/bin/env bash
# The protected copy of a candidate's anchored files (pin.toml, entries.toml, overlay.yaml, expect/) at the
# merge base of HEAD with main, extracted under OUT. Prints `dir=...` and `accept=...` for
# $GITHUB_OUTPUT: accept is --accept-expect-change when the files differ from the merge base
# (the runner then prints their diff for review), else empty.
set -euo pipefail
cand="$1"
out="$2"
git fetch -q --no-tags origin main 2>/dev/null || true
mb="$(git merge-base HEAD origin/main)"
rm -rf "$out" && mkdir -p "$out"
git archive "$mb" "$cand" | tar -x -C "$out"
echo "dir=$out/$cand"
if git diff --quiet "$mb" HEAD -- "$cand/pin.toml" "$cand/entries.toml" "$cand/overlay.yaml" "$cand/expect"; then
  echo "accept="
else
  echo "accept=--accept-expect-change"
fi
echo "merge base $mb" >&2
