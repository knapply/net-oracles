# env: r
# The modularity that the result of cluster_spinglass reports, against modularity() of its groups.
suppressPackageStartupMessages(library(igraph))
set.seed(400)
kinds <- list("simple graphs without weights" = c(1, 1, FALSE), "graphs with weights 1 to 3" = c(1, 3, FALSE), "multigraphs" = c(3, 1, TRUE))
for (name in names(kinds)) {
  graphs <- off <- 0
  while (graphs < 200) {
    pairs <- combn(6, 2)
    pairs <- pairs[, runif(15) < 0.5, drop = FALSE]
    if (kinds[[name]][3]) pairs <- pairs[, rep(seq_len(ncol(pairs)), sample(1:3, ncol(pairs), replace = TRUE)), drop = FALSE]
    g <- make_graph(as.vector(pairs), n = 6, directed = FALSE)
    if (!is_connected(g)) next
    w <- if (kinds[[name]][2] > 1) sample(1:3, ecount(g), replace = TRUE) else NULL
    if (!is.null(w) && all(w == 1) || kinds[[name]][3] && !any_multiple(g)) next
    x <- cluster_spinglass(g, weights = if (is.null(w)) NA else w)
    graphs <- graphs + 1
    off <- off + (abs(x$modularity - modularity(g, as.integer(membership(x)), weights = w)) > 1e-6)
  }
  cat("random connected ", name, ", 6 nodes: ", graphs, "; reported value other than modularity() of the groups: ", off, "\n", sep = "")
}
