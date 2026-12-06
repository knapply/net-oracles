#!/usr/bin/env bash
# Downloads Maven Central jars into directory $1, one per remaining argument
# (group/artifact/version/artifact-version, without .jar), and checks each
# against the SHA-1 Maven Central publishes next to it. Oracle scripts run in
# parallel and share the jar directory, so the downloads hold a lock on it and
# a jar only appears under its final name once complete and checked: a second
# script never reads a half-written jar.
set -euo pipefail
D="$1"; shift; mkdir -p "$D"
M=https://repo1.maven.org/maven2
exec 9>"$D/.lock"
flock 9
for j in "$@"; do
  f="$D/$(basename "$j").jar"
  [ -s "$f" ] && unzip -tq "$f" >/dev/null 2>&1 && continue
  ok=
  for try in 1 2 3 4; do
    if curl -fsSL --max-time 300 "$M/$j.jar" -o "$f.part" \
       && want=$(curl -fsSL --max-time 60 "$M/$j.jar.sha1" | cut -c1-40) \
       && [ "$(sha1sum "$f.part" | cut -c1-40)" = "$want" ]; then
      mv "$f.part" "$f"; ok=1; break
    fi
    rm -f "$f.part"; sleep 5
  done
  [ -n "$ok" ] || { echo "could not download $j.jar" >&2; exit 1; }
done
