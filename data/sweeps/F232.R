# env: r
# membership() of cluster_fast_greedy against the largest value of the result's own list of modularities,
# on every graph of two to five nodes with an edge.
suppressPackageStartupMessages(library(igraph))
graphs <- lower <- 0
for (n in 2:5) {
  pairs <- combn(n, 2)
  for (at in seq_len(2^ncol(pairs) - 1)) {
    held <- bitwAnd(at, 2^(seq_len(ncol(pairs)) - 1)) > 0
    g <- make_graph(as.vector(pairs[, held]), n = n, directed = FALSE)
    x <- cluster_fast_greedy(g)
    graphs <- graphs + 1
    lower <- lower + (modularity(g, as.integer(membership(x))) < max(x$modularity) - 1e-9)
  }
}
cat("graphs of two to five nodes with an edge:", graphs, "\n")
cat("membership() has a lower modularity than the largest of the list:", lower, "\n")
