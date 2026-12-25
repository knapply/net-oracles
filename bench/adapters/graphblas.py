#!/usr/bin/env python3
"""NetworkX with the graphblas-algorithms backend; the graph converted for the backend is kept, as is
NetworkX's default, so the conversion is in the first call only (published beside the timed ones)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# An adapter named like its tool (networkx.py) must not shadow the tool itself.
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
from common import main  # noqa: E402
from nxbase import NetworkXBase  # noqa: E402


class Graphblas(NetworkXBase):
    tool = "graphblas"
    package = "graphblas-algorithms"
    backend = 'graphblas'
    # graphblas-algorithms stores in the converted graph what its calls derive from it and uses it again
    keeps = "matrices derived from the graph (its triangular halves, the matrix without the diagonal, row sums)"
    measures = {"bfs", "pagerank", "triangles"}  # what graphblas-algorithms implements of the measures

    def forget_derived(self, G):
        for owner in (G, self.undirected[1] if self.undirected else None):
            for of_backend in getattr(owner, "__networkx_cache__", {}).get("backends", {}).values():
                for converted in of_backend.values():
                    converted._cache.clear()

    def threads(self, requested):
        """SuiteSparse:GraphBLAS runs OpenMP threads (every CPU offered by default): set and report them."""
        import graphblas as gb
        cfg = gb.ss.config
        if requested:
            cfg["nthreads"] = requested
        n = int(cfg["nthreads"])
        return n if n > 0 else len(os.sched_getaffinity(0))


if __name__ == "__main__":
    main(Graphblas)
