#!/usr/bin/env bash
# Bootstraps the system-tool oracles (JVM, Boost, LEMON, nauty, Octave) in a
# private conda-forge prefix under $ORACLE_ENV (default ~/.cache/oracle-env)
# using micromamba. Nothing is installed system-wide and no root is needed,
# so it works inside the locked-down runner containers. Usage:
#
#     source tools/oracle_env.sh [pkg ...]     # puts the prefix on PATH
#
# Without packages named, the prefix is exactly the explicit lock of this system's conda subdir,
# locks/system-SUBDIR.conda.lock (OpenJDK, Boost, nauty, Octave where conda-forge builds it,
# cmake, make and the C++ compiler, every package pinned by its sha256; conda_lock.py): micromamba
# refuses a package of other bytes, and conda_lock.py installed refuses a prefix that holds anything
# but the lock, after an install and on every reuse (a prefix of another lock is rebuilt once, then
# refused). A subdir without a lock is refused. Packages named on the command line install unpinned,
# for local experiments only. The micromamba binary is the one of this system (Linux, macOS or
# Windows under Git Bash), installed by micromamba.sh at the version and sha256 pinned in
# locks/micromamba.txt.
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
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYSLOCK=""
if [ ${#PKGS[@]} -eq 0 ]; then
  # ORACLE_ENV_LOCK: another lock in its place (the plants of scripts/tests/test_conda_lock.py)
  SYSLOCK="${ORACLE_ENV_LOCK:-$TOOLS/locks/system-${MM_ASSET#micromamba-}.conda.lock}"
  [ -f "$SYSLOCK" ] || { echo "oracle_env.sh: no explicit lock $SYSLOCK for this system; refused" >&2; exit 1; }
fi
PY=python3
"$PY" -c "" 2>/dev/null || PY=python      # Windows: the interpreter is python
mkdir -p "$HOME/.cache"
# One bootstrap at a time: oracle scripts run in parallel.
(
  # macOS and Git Bash have no flock: there the caller bootstraps once before scripts run in parallel
  if command -v flock >/dev/null; then flock 9; fi
  # the pinned micromamba (micromamba.sh, locks/micromamba.txt), its sha256 checked on every use
  LOCK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/locks/micromamba.txt"
  MM_SHA=$(awk -v k="sha256-$MM_ASSET" '$1 == k {print $2}' "$LOCK")
  [ -n "$MM_SHA" ] || { echo "oracle_env.sh: no pinned sha256 for $MM_ASSET in $LOCK" >&2; exit 1; }
  [ -x "$MM" ] || bash "$(dirname "$LOCK")/../micromamba.sh" "$MM"
  got=$( (sha256sum "$MM" 2>/dev/null || shasum -a 256 "$MM") | cut -c1-64)
  [ "$got" = "$MM_SHA" ] || { echo "oracle_env.sh: $MM has sha256 $got, the pin is $MM_SHA ($MM_ASSET); refused, delete it to install the pinned one" >&2; exit 1; }
  # a prefix installed otherwise (unpinned, or from another lock) is rebuilt from the lock
  if [ -n "$SYSLOCK" ] && [ -d "$ORACLE_ENV/conda-meta" ] && ! "$PY" "$TOOLS/conda_lock.py" installed "$SYSLOCK" "$ORACLE_ENV" >/dev/null 2>&1; then
    echo "oracle_env.sh: $ORACLE_ENV does not hold exactly $(basename "$SYSLOCK"): rebuilt" >&2
    rm -rf "$ORACLE_ENV"
  fi
  if [ ! -d "$ORACLE_ENV/conda-meta" ]; then
    # quiet on Linux; elsewhere what failed is worth its log lines
    QUIET=-q
    [ "$MM_ASSET" = micromamba-linux-64 ] || QUIET=
    if [ -n "$SYSLOCK" ]; then
      # each line URL#sha256:HEX: micromamba refuses a package whose bytes are not the pinned ones
      MAMBA_ROOT_PREFIX="$HOME/.cache/mamba-root" "$MM" create -y -p "$ORACLE_ENV" -f "$SYSLOCK" || exit 1   # not quiet: a refused sha256 is named
    else
      MAMBA_ROOT_PREFIX="$HOME/.cache/mamba-root" "$MM" create -y $QUIET -p "$ORACLE_ENV" -c conda-forge "${PKGS[@]}" || exit 1
    fi
  fi
  if [ -n "$SYSLOCK" ]; then
    "$PY" "$TOOLS/conda_lock.py" installed "$SYSLOCK" "$ORACLE_ENV" >&2 || exit 1
  fi
) 9>"$HOME/.cache/oracle-env.lock" || { echo "oracle_env.sh: the native tools' prefix was not installed as pinned; refused" >&2; return 1 2>/dev/null || exit 1; }
export PATH="$ORACLE_ENV/bin:$PATH"
# a conda prefix on Windows keeps its programs in Library/bin, Scripts and the prefix itself
[ "$MM_ASSET" != micromamba-win-64 ] || export PATH="$ORACLE_ENV/Library/bin:$ORACLE_ENV/Scripts:$ORACLE_ENV:$PATH"
export ORACLE_ENV
