#!/usr/bin/env bash
# Downloads the pinned JGraphT jars and the extra I/O dependencies.
set -euo pipefail
exec bash "$(dirname -- "$0")/../fetch_jars.sh" --with-io "$@"
