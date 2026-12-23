library(igraph)
# a square 1-3-6-4 with pendant nodes 2 (at 3) and 5 (at 4)
e <- rbind(c(1,3), c(1,4), c(2,3), c(3,6), c(4,5), c(4,6))
m <- cluster_walktrap(graph_from_edgelist(e, directed = FALSE), weights = NA, steps = 4)$merges
A <- diag(6); A[e] <- 1; A[e[, 2:1]] <- 1; d <- rowSums(A)      # each node with a loop, as Pons and Latapy
P <- A / d; P <- P %*% P; P <- P %*% P                          # four steps
delta <- function(a, b) length(a) * length(b) / (length(a) + length(b)) *
  sum((colMeans(P[a, , drop = FALSE]) - colMeans(P[b, , drop = FALSE]))^2 / d) / 6
first <- m[1, ]; second <- m[2, ]
print(m[1:2, ])
cat(sprintf("%.8f\n", c(delta(first[1], first[2]), delta(second[1], second[2]), delta(6, first))))
# the second merge should be the last of the three: node 6 with the group made first
