#!/usr/bin/env bash
# Install the benchmark tools named on the command line (adapter names) on a GitHub-hosted Ubuntu runner.
# Used by .github/workflows/bench.yml. The Python tools come from the lock bench/requirements.txt, hashes
# required; graph-tool from the oracles' conda lock (the workflow's micromamba step, then GRAPH_TOOL_PY); gapbs
# is built from bench/gapbs.pin by its adapter; every R package comes from the oracles' dated CRAN snapshot
# (harness/tools/locks/r.txt) after r-lib/actions/setup-r, and one at another version than that lock says fails.
set -euo pipefail
py=(numpy pyyaml)
rpk=()
root=$(cd "$(dirname "$0")/.." && pwd)
for t in "$@"; do
  case "$t" in
    networkx) py+=(networkx scipy) ;;
    pyigraph) py+=(igraph texttable) ;;
    networkit) py+=(networkit scipy tabulate) ;;
    graphblas) py+=(networkx scipy graphblas-algorithms python-graphblas suitesparse-graphblas donfig cffi pycparser numba llvmlite tabulate) ;;
    nx_parallel) py+=(networkx scipy nx-parallel joblib cloudpickle) ;;
    igraph | sna) rpk+=("$t") ;; # not the distribution's (24.04 has igraph 1.6.0, sna 2.7.2)
    network | ergm | latentnet | tergm | rsiena) rpk+=(network ergm latentnet tergm RSiena sand igraph sna) ;;
    graphtool | gapbs) ;;
    *) echo "install.sh: unknown tool $t" >&2; exit 2 ;;
  esac
done
mapfile -t py < <(printf '%s\n' "${py[@]}" | sort -u)
(cd "$root" && python harness/tools/pip_lock.py install bench/requirements.txt "${py[@]}")
if [ ${#rpk[@]} -gt 0 ]; then
  # system libraries the CRAN binaries link against (igraph: GLPK, GMP, libxml2)
  sudo apt-get update -q
  sudo apt-get install -y -q --no-install-recommends libglpk-dev libgmp-dev libxml2-dev
  pk=$(printf '"%s",' $(printf '%s\n' "${rpk[@]}" | sort -u)); pk="c(${pk%,})"
  lock="$root/harness/tools/locks/r.txt"
  day=$(awk '$1 == "snapshot" {print $2}' "$lock")
  repo="https://packagemanager.posit.co/cran/__linux__/$(. /etc/os-release; echo "$VERSION_CODENAME")/$day"
  # binaries of the snapshot are served only to a user agent naming R's version and platform
  Rscript -e "options(repos = c(CRAN = '$repo'), HTTPUserAgent = sprintf('R/%s R (%s)', getRversion(), paste(getRversion(), R.version\$platform, R.version\$arch, R.version\$os))); install.packages($pk, Ncpus = 4); for (p in $pk) cat(p, as.character(packageVersion(p)), '\n')"
  Rscript "$root/bench/versions.R" "$lock" $(printf '%s\n' "${rpk[@]}" | sort -u)
  Rscript -e "bad <- FALSE; for (p in $pk) tryCatch(loadNamespace(p), error = function(e) { message('cannot load ', p, ': ', conditionMessage(e)); bad <<- TRUE }); if (bad) quit(status = 1)"
fi
