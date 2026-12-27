# The spectral radius of a matrix, which Katz's and Bonacich's entries take their parameter as a fraction of: the R form
# of harness/spectral_radius.py, which says why the eigenvalues of the whole matrix are not the way. Each strong component
# is taken alone: with weights of 0 and more its radius lies between the least and the largest (B x)_i / x_i of every
# positive x, and steps of x <- (s I - B)^-1 x, s the largest, bring the two together.
# scripts/tests/test_spectral_radius.py holds both forms to
# the same exact values. Needs igraph, for the strong components.
spectral_radius <- function(a) {
  a <- unname(as.matrix(a))
  n <- nrow(a)
  if (!n || !any(a != 0)) return(0)
  g <- igraph::graph_from_adjacency_matrix((a != 0) * 1, mode = "directed", diag = TRUE)
  comp <- igraph::components(g, mode = "strong")$membership
  best <- 0
  for (k in unique(comp)) {
    at <- which(comp == k)
    b <- a[at, at, drop = FALSE]
    if (any(b != 0)) best <- max(best, if (any(b < 0)) radius_by_solver(b) else radius_enclosed(b)$radius)
  }
  best
}

RADIUS_MEET <- 1e-12

# D^-1 B D, D the powers of two nearest the elements of the positive x: the same eigenvalues, formed without rounding.
balance <- function(b, d) t(t(b) * d) / d
twos <- function(x) 2^round(log2(x))

# The radius of an irreducible block without weights below 0, and the positive vector that shows it.
radius_enclosed <- function(b) {
  m <- nrow(b)
  if (isSymmetric(b, tol = 0)) return(list(radius = radius_by_solver(b), x = rep(1, m)))
  x <- rep(1, m)
  low <- 0
  high <- Inf
  still <- 0
  for (turn in 0:199) {
    ratio <- as.vector(b %*% x) / x
    if (all(is.finite(ratio))) {
      before <- high - low
      low <- max(low, min(ratio))
      high <- min(high, max(ratio))
      still <- if (high - low < before) 0 else still + 1
      if (high - low <= 4e-15 * high || (still > 20 && high - low <= RADIUS_MEET * high))
        return(list(radius = (low + high) / 2, x = x))
    }
    if (turn %% 4 == 0) {
      d <- twos(x)
      y <- tryCatch(abs(solve(diag(high, m) - balance(b, d), x / d, tol = 0)) * d, error = function(err) NULL)
      if (!is.null(y) && all(is.finite(y)) && min(y) > 0) x <- y / max(y)
    }
    y <- as.vector(b %*% x) + 0.5 * high * x
    x <- y / max(y)
  }
  if (high - low <= RADIUS_MEET * high) return(list(radius = (low + high) / 2, x = x))
  stop(sprintf("the largest eigenvalue is enclosed only between %.17g and %.17g", low, high))
}

radius_by_solver <- function(b) {
  if (isSymmetric(b, tol = 0)) return(max(abs(eigen(b, symmetric = TRUE, only.values = TRUE)$values)))
  b <- balance(b, twos(radius_enclosed(abs(b))$x))
  right <- eigen(b)
  left <- eigen(t(b))
  size <- max(Mod(right$values))
  for (k in which(Mod(right$values) >= size * (1 - 1e-6))) {
    y <- left$vectors[, which.min(Mod(left$values - right$values[k]))]
    if (nrow(b) * 2^-53 * norm(b, "2") > RADIUS_MEET * size * Mod(sum(y * right$vectors[, k])))
      stop("the eigenvalue of the largest modulus is not determined in double precision")
  }
  size
}
