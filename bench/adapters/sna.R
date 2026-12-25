#!/usr/bin/env Rscript
# sna (statnet) on a sparse edge list; the package computes every node, so only measures over all nodes are offered.
.dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
source(file.path(.dir, "common.R"))
suppressPackageStartupMessages(library(sna))

bench_main(
  tool = "sna",
  version = function() as.character(packageVersion("sna")),
  load = function(ctx) {
    el <- matrix(ctx$edges + 1L, ncol = 2, byrow = TRUE)
    attr(el, "n") <- ctx$n
    el
  },
  calls = list(
    components = function(G, ctx) { r <- component.dist(G, connected = "weak"); function() part_digest(r$membership, ctx) },
    # Freeman closeness, out-arcs on a directed graph (cmode = "directed"); 0 for a node that does not
    # reach every other, so no unreached keys (measures.yaml gives sna its own closeness class)
    closeness = function(G, ctx) {
      r <- closeness(G, gmode = if (ctx$directed) "digraph" else "graph", cmode = if (ctx$directed) "directed" else "undirected")
      function() node_digest(r, ctx, form = "freeman")
    },
    # a 1 x 16 matrix with MAN column names: checked and read by name
    triad_census = function(G, ctx) {
      if (!ctx$directed) unsupported("the census is timed on directed graphs only")
      x <- triad.census(G, mode = "digraph")
      function() {
        if (!identical(colnames(x), MAN)) stop("unexpected triad names: ", paste(colnames(x), collapse = " "))
        census_digest(x[1, MAN])
      }
    }
  )
)
