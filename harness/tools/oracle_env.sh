#!/usr/bin/env bash
# Bootstraps the system-tool oracles (JVM, Boost, LEMON, nauty, Octave) in a
# private conda-forge prefix under $ORACLE_ENV (default ~/.cache/oracle-env)
# using micromamba. Nothing is installed system-wide and no root is needed,
# so it works inside the locked-down runner containers. Usage:
#
#     source tools/oracle_env.sh [pkg ...]     # puts the prefix on PATH
#
# Default packages: openjdk, libboost-devel, nauty, octave, cmake, make, gxx
# (the system's C++ compiler package of conda-forge off Linux). The micromamba
# binary is the one of this system (Linux, macOS or Windows under Git Bash), at the version and
# sha256 pinned in locks/micromamba.txt.
set -euo pipefail
ORACLE_ENV="${ORACLE_ENV:-$HOME/.cache/oracle-env}"
MM="${MM:-$HOME/.cache/micromamba}"
PKGS=("$@")
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) MM_ASSET=micromamba-linux-64 ;;
  Linux-aarch64) MM_ASSET=micromamba-linux-aarch64 ;;
  Darwin-arm64) MM_ASSET=micromamba-osx-arm64 ;;
  Darwin-x86_64) MM_ASSET=micromamba-osx-64 ;;
  MINGW*|MSYS*|CYGWIN*) MM_ASSET=micromamba-win-64 ;;
  *) echo "oracle_env.sh: no micromamba for $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac
CXX_PKG=gxx_linux-64
[ "$MM_ASSET" = micromamba-linux-64 ] || CXX_PKG=cxx-compiler
if [ ${#PKGS[@]} -eq 0 ]; then
  # ORACLE_ENV_SKIP: default packages conda-forge has no build of for this platform
  for p in openjdk libboost-devel nauty octave cmake make "$CXX_PKG"; do
    case " ${ORACLE_ENV_SKIP:-} " in *" $p "*) ;; *) PKGS+=("$p") ;; esac
  done
fi
mkdir -p "$HOME/.cache"
# One bootstrap at a time: oracle scripts run in parallel.
(
  # macOS and Git Bash have no flock: there the caller bootstraps once before scripts run in parallel
  if command -v flock >/dev/null; then flock 9; fi
  # the pinned release (locks/micromamba.txt), its sha256 checked on every use, cached or not
  LOCK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/locks/micromamba.txt"
  MM_VERSION=$(awk '$1 == "version" {print $2}' "$LOCK")
  MM_SHA=$(awk -v k="sha256-$MM_ASSET" '$1 == k {print $2}' "$LOCK")
  [ -n "$MM_SHA" ] || { echo "oracle_env.sh: no pinned sha256 for $MM_ASSET in $LOCK" >&2; exit 1; }
  sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -c1-64; }
  if [ ! -x "$MM" ]; then
    mkdir -p "$(dirname "$MM")"
    # curl retries 429 and 5xx, waiting what Retry-After asks
    curl -fsSL --retry 6 --retry-max-time 900 \
      "https://github.com/mamba-org/micromamba-releases/releases/download/$MM_VERSION-0/$MM_ASSET" -o "$MM.part"
    got=$(sha256 "$MM.part")
    if [ "$got" != "$MM_SHA" ]; then
      rm -f "$MM.part"
      echo "oracle_env.sh: $MM_ASSET $MM_VERSION has sha256 $got, the pin is $MM_SHA; refused" >&2; exit 1
    fi
    chmod +x "$MM.part" && mv "$MM.part" "$MM"
  fi
  got=$(sha256 "$MM")
  [ "$got" = "$MM_SHA" ] || { echo "oracle_env.sh: $MM has sha256 $got, the pin is $MM_SHA ($MM_ASSET $MM_VERSION); refused, delete it to fetch the pinned one" >&2; exit 1; }
  if [ ! -d "$ORACLE_ENV/conda-meta" ]; then
    # quiet on Linux; elsewhere what failed to resolve is worth its log lines
    QUIET=-q
    [ "$MM_ASSET" = micromamba-linux-64 ] || QUIET=
    MAMBA_ROOT_PREFIX="$HOME/.cache/mamba-root" "$MM" create -y $QUIET -p "$ORACLE_ENV" -c conda-forge "${PKGS[@]}"
  fi
) 9>"$HOME/.cache/oracle-env.lock"
export PATH="$ORACLE_ENV/bin:$PATH"
# a conda prefix on Windows keeps its programs in Library/bin, Scripts and the prefix itself
[ "$MM_ASSET" != micromamba-win-64 ] || export PATH="$ORACLE_ENV/Library/bin:$ORACLE_ENV/Scripts:$ORACLE_ENV:$PATH"
export ORACLE_ENV
