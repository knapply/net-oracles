#!/usr/bin/env Rscript
# igraph through its R interface (tool id igraph), one thread.
.dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
source(file.path(.dir, "common.R"))
suppressPackageStartupMessages(library(igraph))

bench_main(
  tool = "igraph",
  version = function() as.character(packageVersion("igraph")),
  load = function(ctx) {
    g <- make_empty_graph(ctx$n, directed = ctx$directed)
    add_edges(g, ctx$edges + 1L)
  },
  calls = list(
    # every call returns a function: the digest is computed outside the clock
    bfs = function(G, ctx) {
      r <- bfs(G, ctx$sources[1] + 1L, mode = "out", unreachable = FALSE, dist = TRUE)
      function() {
        d <- as.numeric(r$dist); d[!is.finite(d) | d < 0] <- -1
        node_digest(d, ctx, reached = sum(d >= 0))
      }
    },
    components = function(G, ctx) { r <- components(G, mode = "weak"); function() part_digest(r$membership, ctx) },
    pagerank = function(G, ctx) { r <- page_rank(G, damping = 0.85); function() node_digest(r$vector, ctx, form = "solved") },
    triangles = function(G, ctx) {
      r <- transitivity(G, type = "local", isolates = "zero")
      function() node_digest(r, ctx, form = "clustering")
    },
    # no betweenness: igraph's betweenness() in R takes no sources (measures.yaml says so)
    # mode = "out": the distances from each node along out-arcs (the direction every tool is pinned to)
    closeness = function(G, ctx) { r <- closeness(G, mode = "out", normalized = TRUE); function() closeness_digest(r, ctx, "reachable") },
    # an unnamed vector in MAN order
    triad_census = function(G, ctx) {
      if (!ctx$directed) unsupported("the census is timed on directed graphs only")
      r <- triad_census(G)
      function() census_digest(r)
    }
  )
)
