# env: r
# eigen_centrality(directed = TRUE) on small strongly connected networks without loops and parallel arcs whose leading
# eigenvalue no other shares in size: is the answer the positive eigenvector? Every one of three and four nodes,
# and every one of five nodes with six and with seven arcs.
suppressPackageStartupMessages(library(igraph))
set.seed(470)
look <- function(n, arcs) {
  m <- matrix(0, n, n); m[arcs] <- 1
  r <- (diag(n) + m) > 0
  for (k in 1:3) r <- (r %*% r) > 0
  if (!all(r)) return(NULL)
  e <- eigen(t(m))
  k <- which.max(Re(e$values))
  if (max(Mod(e$values[-k])) > Re(e$values[k]) - 1e-9) return(NULL)
  v <- abs(Re(e$vectors[, k]))
  x <- suppressWarnings(eigen_centrality(graph_from_adjacency_matrix(m), directed = TRUE, weights = NA)$vector)
  c(1, max(abs(x - v / max(v))) > 1e-6, all(x == 0))
}
for (what in list(c(3, 0), c(4, 0), c(5, 6), c(5, 7))) {
  n <- what[1]
  places <- which(diag(n) == 0)
  sets <- if (what[2]) combn(places, what[2], simplify = FALSE) else
    lapply(seq_len(2^length(places)) - 1, function(at) places[bitwAnd(at, 2^(seq_along(places) - 1)) > 0])
  total <- Reduce(`+`, Filter(Negate(is.null), lapply(sets, function(s) look(n, s))))
  cat(n, " nodes", if (what[2]) paste(",", what[2], "arcs"), ": ", total[1], " networks, a wrong vector on ", total[2], ", 0 at every node on ", total[3], "\n", sep = "")
}
