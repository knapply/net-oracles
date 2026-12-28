# The spectral radius of a matrix, which Katz's and Bonacich's entries take their parameter as a fraction of: the R form
# of harness/spectral_radius.py, which says why the eigenvalues of the whole matrix are not the way. Each strong component
# is taken alone: with weights of 0 and more its radius lies between the least and the largest (B x)_i / x_i of every
# positive x, and steps of x <- (s I - B)^-1 x, s the largest, bring the two together; with weights below 0 it is proved
# that no eigenvalue lies above the one given. scripts/tests/test_spectral_radius.py holds both forms to the same exact
# values. Needs igraph, for the strong components.
spectral_radius <- function(a) {
  a <- unname(as.matrix(a))
  n <- nrow(a)
  if (!n || !any(a != 0)) return(0)
  g <- igraph::graph_from_adjacency_matrix((a != 0) * 1, mode = "directed", diag = TRUE)
  comp <- igraph::components(g, mode = "strong")$membership
  best <- 0
  open <- list()
  for (k in unique(comp)) {
    at <- which(comp == k)
    b <- a[at, at, drop = FALSE]
    if (!any(b != 0)) next
    if (!any(b < 0)) best <- max(best, radius_enclosed(b)$radius)
    else {
      r <- tryCatch(radius_by_solver(b), error = function(err) err)
      if (is.numeric(r)) best <- max(best, r) else open <- c(open, list(list(b, r)))
    }
  }
  # a component that lies below another need not be known
  for (o in open) if (!is.finite(radius_powers(o[[1]], 0, best))) stop(conditionMessage(o[[2]]))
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

RADIUS_U <- 2^-53
largest_row <- function(a) max(rowSums(Mod(a)))

# harness/radius_digits.py, whose text has the proof: the radius of a symmetric block, or of an irreducible one with weights
# below 0 where the solver's own vectors show it. In R no digits beyond the double are tried, so R says "not determined" oftener.
radius_by_solver <- function(b) {
  if (isSymmetric(b, tol = 0)) return(max(abs(eigen(b, symmetric = TRUE, only.values = TRUE)$values)))
  b <- balance(b, twos(radius_enclosed(abs(b))$x))
  n <- nrow(b)
  size <- 2^ceiling(log2(max(abs(b))))
  m <- b / size
  right <- eigen(m, symmetric = FALSE)
  left <- eigen(t(m), symmetric = FALSE)
  o <- order(-Mod(right$values))
  v <- as.complex(right$values)[o]
  x <- right$vectors[, o, drop = FALSE] + 0i
  y <- t(left$vectors[, order(-Mod(left$values)), drop = FALSE]) + 0i
  top <- Mod(v[1])
  if (top > 0) {
    cuts <- Filter(function(k) k == n || Mod(v[k + 1]) < 0.999 * Mod(v[k]), seq_len(n))
    for (k in cuts[seq_len(min(8, length(cuts)))]) {
      at <- seq_len(k)
      if (radius_proved(m, x[, at, drop = FALSE], v[at], y[at, , drop = FALSE], top * (1 - 1e-6), RADIUS_MEET * top / (2 * k)))
        return(top * size)
    }
  }
  stop("the eigenvalue of the largest modulus is not determined in double precision")
}

# A bound of (z - t)^-1 for |z| >= p, t known to `room`; Inf where no power of t shows one.
radius_powers <- function(t, room, p) {
  if (!(p > 0)) return(Inf)
  g <- t / p
  room <- room / p + matrix(0, nrow(t), ncol(t))
  out <- 1 / p
  for (i in 0:26) {
    size <- Mod(g) + room
    s <- max(rowSums(size)) * (1 + 1e-9)
    if (!is.finite(s)) break
    if (s < 1) return(out / (1 - s))
    out <- out * (1 + s)
    room <- room %*% size + Mod(g) %*% room + 4 * (nrow(t) + 4) * RADIUS_U * (Mod(g) %*% Mod(g))
    g <- g %*% g
    if (!is.finite(out) || !all(is.finite(Mod(g))) || !all(is.finite(room))) break
  }
  Inf
}

# m x - x diag(v), each product and each sum with its error beside it, and what the result can be off by.
radius_lacking <- function(m, x, v) {
  n <- nrow(m)
  k <- ncol(x)
  cut <- function(a) {
    c <- (2^27 + 1) * a
    c - (c - a)
  }
  part <- function(one, other, sign) {
    high <- low <- matrix(0, n, k)
    add <- function(a, b) {
      p <- a * b
      a1 <- cut(a)
      a2 <- a - a1
      b1 <- cut(b)
      b2 <- b - b1
      s <- high + p
      t <- s - high
      low <<- low + (((a1 * b1 - p) + a1 * b2 + a2 * b1) + a2 * b2 + ((high - (s - t)) + (p - t)))
      high <<- s
    }
    across <- function(row) matrix(row, n, k, byrow = TRUE)
    for (i in seq_len(n)) add(matrix(m[, i], n, k), across(one[i, ]))
    add(-one, across(Re(v)))
    add(sign * other, across(Im(v)))
    high + low
  }
  out <- part(Re(x), Im(x), 1) + 1i * part(Im(x), Re(x), -1)
  size <- abs(m) %*% Mod(x) + t(t(Mod(x)) * Mod(v))
  list(out, 4 * RADIUS_U * Mod(out) + (4 * (n + 4) * RADIUS_U)^2 * size)
}

# Whether every eigenvalue of m of modulus p or more lies within d of one of v, (1) of harness/radius_digits.py.
radius_proved <- function(m, x, v, y0, p, d) {
  n <- nrow(x)
  k <- ncol(x)
  e <- 4 * (n + 4) * RADIUS_U
  y <- tryCatch(solve(y0 %*% x, y0), error = function(err) NULL)
  if (is.null(y) || !all(is.finite(Mod(y)))) return(FALSE)
  got <- radius_lacking(m, x, v)
  lacking <- got[[1]]
  room <- got[[2]]
  columns <- function(a, by) t(t(a) * by)
  ax <- Mod(x)
  ay <- Mod(y)
  am <- abs(m)
  av <- Mod(v)
  off <- Mod(y %*% x - diag(1, k)) + e * (ay %*% ax)
  f <- largest_row(off)
  if (!is.finite(f) || f >= 0.5) return(FALSE)
  dy <- off %*% ay + 2 * f * f * largest_row(y)
  ay <- ay + dy
  size <- Mod(lacking) + room
  yr <- Mod(y %*% lacking) + e * (ay %*% size) + ay %*% room + dy %*% size
  qr <- size + ax %*% yr
  left <- Mod(y %*% m - v * y) + e * (ay %*% am + av * ay) + dy %*% am + av * dy
  c <- left + yr %*% ay
  t <- m - columns(x, v) %*% y
  room_t <- e * (am + columns(ax, av) %*% ay) + columns(ax, av) %*% dy + ax %*% left + qr %*% ay
  g <- radius_powers(t, room_t, p)
  is.finite(g) && (largest_row(yr) + largest_row(c) * g * largest_row(qr)) * (1 + 1e-9) < d
}
