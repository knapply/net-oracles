#!/usr/bin/env bash
# The pinned micromamba of this system, written to OUT: the release and the sha256 of each platform's
# asset are in locks/micromamba.txt, and bytes with any other sha256 are refused (exit 1, OUT not
# written). The installer the workflows use in place of a setup action that fetches whatever
# micromamba is newest without checking its bytes.
#
#     bash harness/tools/micromamba.sh OUT
set -euo pipefail
OUT=${1:?usage: micromamba.sh OUT}
LOCK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/locks/micromamba.txt"
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) ASSET=micromamba-linux-64 ;;
  Linux-aarch64) ASSET=micromamba-linux-aarch64 ;;
  Darwin-arm64) ASSET=micromamba-osx-arm64 ;;
  Darwin-x86_64) ASSET=micromamba-osx-64 ;;
  MINGW*|MSYS*|CYGWIN*) ASSET=micromamba-win-64 ;;
  *) echo "micromamba.sh: no micromamba for $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac
VERSION=$(awk '$1 == "version" {print $2}' "$LOCK")
WANT=$(awk -v k="sha256-$ASSET" '$1 == k {print $2}' "$LOCK")
[ -n "$VERSION" ] && [ -n "$WANT" ] || { echo "micromamba.sh: no pinned version or sha256 for $ASSET in $LOCK" >&2; exit 1; }
URL=${MICROMAMBA_URL:-https://github.com/mamba-org/micromamba-releases/releases/download/$VERSION-0/$ASSET}
mkdir -p "$(dirname "$OUT")"
curl -fsSL --retry 6 --retry-max-time 900 "$URL" -o "$OUT.part"
GOT=$( (sha256sum "$OUT.part" 2>/dev/null || shasum -a 256 "$OUT.part") | cut -c1-64)
if [ "$GOT" != "$WANT" ]; then
  rm -f "$OUT.part"
  echo "::error title=micromamba::$ASSET $VERSION has sha256 $GOT, the pin is $WANT (harness/tools/locks/micromamba.txt); refused" >&2
  exit 1
fi
chmod +x "$OUT.part"
mv "$OUT.part" "$OUT"
echo "micromamba $VERSION $ASSET sha256 $GOT (as locked) at $OUT"
