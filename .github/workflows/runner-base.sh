#!/usr/bin/env bash
# The protected copy of a candidate's anchored files (pin.toml, entries.toml, overlay.yaml, expect/), extracted
# under OUT, and whether a change of them is accepted.
#
#     bash .github/workflows/runner-base.sh CANDIDATE OUT [ACCEPTED]
#
# The copy is the state before the change under test: on main the first parent of HEAD (the main the merge went
# into), elsewhere the merge base with main. A copy taken at the merge base on main would be HEAD itself and
# could never differ.
#
# When the files differ from the copy, their new state must be named in ACCEPTED (default runner/anchor_accepted.tsv:
# candidate, digest of the anchored files, reason). On main an unnamed change fails here, before anything runs. On a
# branch it is accepted with a warning that gives the line to add, so the branch can be tested and reviewed first.
# Prints `dir=...` and `accept=...` for $GITHUB_OUTPUT: accept is --accept-expect-change for an accepted change (the
# runner then prints the diff into the job summary), else empty. Plants: scripts/tests/test_runner_base.py.
set -euo pipefail
cand="$1"
out="$2"
accepted="${3:-runner/anchor_accepted.tsv}"
files=("$cand/pin.toml" "$cand/entries.toml" "$cand/overlay.yaml" "$cand/expect")
git fetch -q --no-tags origin main 2>/dev/null || true
branch="${GITHUB_REF_NAME:-$(git rev-parse --abbrev-ref HEAD)}"
if [ "$branch" = main ]; then base="$(git rev-parse HEAD^1)"; else base="$(git merge-base HEAD origin/main)"; fi
rm -rf "$out" && mkdir -p "$out"
git archive "$base" "$cand" | tar -x -C "$out"
echo "dir=$out/$cand"
echo "protected copy at $base ($branch)" >&2
if git diff --quiet "$base" HEAD -- "${files[@]}"; then
  echo "accept="
  exit 0
fi
digest="$(git ls-tree -r HEAD -- "${files[@]}" | sha256sum | cut -c1-16)"
if awk -F'\t' -v c="$cand" -v d="$digest" '$1 == c && $2 == d && $3 != "" {ok = 1} END {exit !ok}' "$accepted" 2>/dev/null; then
  echo "the change of the anchored files is accepted: $digest in $accepted" >&2
elif [ "$branch" = main ]; then
  echo "::error title=anchor::the anchored files of $cand changed and $accepted does not name their new state ($digest)" >&2
  exit 1
else
  echo "::warning title=anchor::the anchored files of $cand changed: main refuses them until $accepted has the line $cand<TAB>$digest<TAB>why" >&2
fi
echo "accept=--accept-expect-change"
