#!/usr/bin/env bash
# Downloads the pinned JGraphT jars into $1 (default $ORACLE_ENV/jars)
# and prints the classpath.
set -euo pipefail
exec python3 "$(dirname -- "$0")/fetch_jars.py" "$@"
