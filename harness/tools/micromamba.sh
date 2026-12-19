#!/usr/bin/env bash
# The pinned micromamba of this system, written to OUT. The one installer of micromamba: the
# workflows, oracle_env.sh and the bench use it in place of a setup action that fetches whatever
# micromamba is newest without checking its bytes.
#
#     bash harness/tools/micromamba.sh OUT
#
# The binary comes from the conda-forge package micromamba-VERSION-BUILD.tar.bz2 of this
# platform's subdir, whose bytes cannot change under its name, never from the release assets of
# mamba-org/micromamba-releases, which can be replaced in place (they were, on 18 December 2026;
# locks/micromamba.txt). Each step is checked against locks/micromamba.txt and refused (exit 1,
# OUT not written) on any other bytes:
#   1. the package's sha256 (sha256-package-SUBDIR);
#   2. the binary, unpacked with tar (nothing of the package is run) and its build prefix rewritten
#      to /opt/micromamba-unrelocated-prefix as conda does on install, NUL-padded (the same rewrite
#      as the releases of micromamba-releases since 18 December 2026); on osx-arm64 the rewritten
#      bytes (sha256-unsigned-micromamba-osx-arm64), then signed ad hoc as conda does;
#   3. the binary as installed (sha256-micromamba-SUBDIR);
#   4. what it reports as its version (`OUT --version` must print the locked version).
# MICROMAMBA_URL serves the package from elsewhere (the plants in scripts/tests/test_workflow_pins.py);
# MICROMAMBA_SUBDIR names the subdir in place of this system's.
set -euo pipefail
OUT=${1:?usage: micromamba.sh OUT}
LOCK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/locks/micromamba.txt"
refuse() { echo "::error title=micromamba::$*; refused (harness/tools/locks/micromamba.txt)" >&2; exit 1; }
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) SUBDIR=linux-64 ;;
  Linux-aarch64) SUBDIR=linux-aarch64 ;;
  Darwin-arm64) SUBDIR=osx-arm64 ;;
  Darwin-x86_64) SUBDIR=osx-64 ;;
  MINGW*|MSYS*|CYGWIN*) SUBDIR=win-64 ;;
  *) SUBDIR=none ;;
esac
SUBDIR=${MICROMAMBA_SUBDIR:-$SUBDIR}
[ "$SUBDIR" != none ] || refuse "no micromamba for $(uname -s)-$(uname -m)"
pin() { awk -v k="$1" '$1 == k {print $2}' "$LOCK"; }
VERSION=$(pin version)
BUILD=$(pin build)
PKG_SHA=$(pin "sha256-package-$SUBDIR")
WANT=$(pin "sha256-micromamba-$SUBDIR")
UNSIGNED=$(pin "sha256-unsigned-micromamba-$SUBDIR")
[ -n "$VERSION" ] && [ -n "$BUILD" ] && [ -n "$PKG_SHA" ] && [ -n "$WANT" ] || refuse "no pinned version, build or sha256 for $SUBDIR"
case "$SUBDIR" in
  win-*) MEMBER=Library/bin/micromamba.exe ;;
  *) MEMBER=bin/micromamba ;;
esac
sha256() { (sha256sum "$1" 2>/dev/null || shasum -a 256 "$1") | cut -c1-64; }
URL=${MICROMAMBA_URL:-https://conda.anaconda.org/conda-forge/$SUBDIR/micromamba-$VERSION-$BUILD.tar.bz2}
mkdir -p "$(dirname "$OUT")"
TMP=$(mktemp -d "$(dirname "$OUT")/micromamba-install.XXXXXX")
trap 'rm -rf "$TMP"' EXIT

# 1. the package
curl -fsSL --retry 6 --retry-max-time 900 "$URL" -o "$TMP/pkg.tar.bz2"
GOT=$(sha256 "$TMP/pkg.tar.bz2")
[ "$GOT" = "$PKG_SHA" ] || refuse "the package micromamba-$VERSION-$BUILD ($SUBDIR) has sha256 $GOT, the pin is $PKG_SHA"

# 2. the binary, its build prefix rewritten
mkdir "$TMP/pkg"
# relative names: GNU tar reads a name with a colon (D:/a/_temp under Git Bash) as host:file
(cd "$TMP" && tar -xjf pkg.tar.bz2 -C pkg)
BIN="$TMP/pkg/$MEMBER"
[ -f "$BIN" ] || refuse "the package micromamba-$VERSION-$BUILD ($SUBDIR) has no $MEMBER"
# info/has_prefix: one line "PLACEHOLDER MODE PATH" per file conda rewrites on install
PLACEHOLDER=""
if [ -f "$TMP/pkg/info/has_prefix" ]; then
  PLACEHOLDER=$(awk -v m="$MEMBER" 'NF == 3 && $2 == "binary" && $3 == m {print $1}' "$TMP/pkg/info/has_prefix")
fi
if [ -n "$PLACEHOLDER" ]; then
  # each NUL-terminated string holding the placeholder: every placeholder in it replaced, and the
  # string padded with NULs to its old length, so no offset in the binary moves (conda's rewrite)
  PLACEHOLDER="$PLACEHOLDER" NEW=/opt/micromamba-unrelocated-prefix perl -e '
    binmode STDIN; binmode STDOUT; local $/; my $d = <STDIN>;
    my ($s, $r) = ($ENV{PLACEHOLDER}, $ENV{NEW});
    my $n0 = length $d;
    $d =~ s{(\Q$s\E[^\0]*\0)}{my $m = $1; my $k = () = $m =~ /\Q$s\E/g; $m =~ s/\Q$s\E/$r/g; $m . ("\0" x ((length($s) - length($r)) * $k))}ge;
    die "the rewrite changed the length\n" if length($d) != $n0;
    die "the placeholder is still there\n" if index($d, $s) >= 0;
    print $d;' < "$BIN" > "$BIN.relocated"
  mv "$BIN.relocated" "$BIN"
fi
if [ -n "$UNSIGNED" ]; then
  GOT=$(sha256 "$BIN")
  [ "$GOT" = "$UNSIGNED" ] || refuse "$MEMBER of micromamba-$VERSION-$BUILD ($SUBDIR) rewritten has sha256 $GOT, the pin is $UNSIGNED"
  # the rewrite voids the ad hoc signature macOS requires on arm64: signed again, as conda does
  codesign -s - -f "$BIN"
fi

# 3. the binary as installed
GOT=$(sha256 "$BIN")
[ "$GOT" = "$WANT" ] || refuse "$MEMBER of micromamba-$VERSION-$BUILD ($SUBDIR) has sha256 $GOT, the pin is $WANT"
chmod +x "$BIN"

# 4. its version
SAYS=$("$BIN" --version 2>&1 | tr -d '\r' | head -n 1) || true
[ "$SAYS" = "$VERSION" ] || refuse "$MEMBER of micromamba-$VERSION-$BUILD ($SUBDIR) reports version '$SAYS', the pin is $VERSION"
mv "$BIN" "$OUT"
echo "micromamba $VERSION from conda-forge micromamba-$VERSION-$BUILD ($SUBDIR), package and binary sha256 as locked ($GOT), at $OUT"
