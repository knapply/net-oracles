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
# binary is the one of this system (Linux, macOS or Windows under Git Bash).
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
  if [ ! -x "$MM" ]; then
    mkdir -p "$(dirname "$MM")"
    curl -fsSL "https://github.com/mamba-org/micromamba-releases/releases/latest/download/$MM_ASSET" -o "$MM"
    chmod +x "$MM"
  fi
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
