#!/usr/bin/env bash
# Install the benchmark tools named on the command line (adapter names) on a GitHub-hosted Ubuntu runner.
# Used by .github/workflows/bench.yml. graph-tool comes from conda-forge (the workflow's micromamba
# step, then GRAPH_TOOL_PY); gapbs is built from bench/gapbs.pin by its adapter; every
# R package comes from CRAN binaries after r-lib/actions/setup-r (the workflow does that when needed).
set -euo pipefail
py=(numpy pyyaml)
rpk=()
for t in "$@"; do
  case "$t" in
    networkx) py+=(networkx scipy) ;;
    pyigraph) py+=(igraph) ;;
    networkit) py+=(networkit scipy) ;;
    graphblas) py+=(networkx scipy graphblas-algorithms) ;;
    nx_parallel) py+=(networkx scipy nx-parallel joblib) ;;
    igraph | sna) rpk+=("$t") ;; # the current CRAN release, not the distribution's (24.04 has igraph 1.6.0, sna 2.7.2)
    network | ergm | latentnet | tergm | rsiena) rpk+=(network ergm latentnet tergm RSiena sand igraph sna) ;;
    graphtool | gapbs) ;;
    *) echo "install.sh: unknown tool $t" >&2; exit 2 ;;
  esac
done
python -m pip install -q "${py[@]}"
if [ ${#rpk[@]} -gt 0 ]; then
  # system libraries the CRAN binaries link against (igraph: GLPK, GMP, libxml2)
  sudo apt-get update -q
  sudo apt-get install -y -q --no-install-recommends libglpk-dev libgmp-dev libxml2-dev
  pk=$(printf '"%s",' $(printf '%s\n' "${rpk[@]}" | sort -u)); pk="c(${pk%,})"
  Rscript -e "install.packages($pk, Ncpus = 4); for (p in $pk) cat(p, as.character(packageVersion(p)), '\n')"
  Rscript -e "bad <- FALSE; for (p in $pk) tryCatch(loadNamespace(p), error = function(e) { message('cannot load ', p, ': ', conditionMessage(e)); bad <<- TRUE }); if (bad) quit(status = 1)"
fi
