# env: r
# lnam on random undirected networks (four ties a node on average, rows divided by their sums; an intercept, one normal
# covariate, disturbances with rho 0.5): where does its rho lie, and is there one in [-1, 1] whose log-likelihood is higher?
invisible(suppressWarnings(requireNamespace("numDeriv", quietly = TRUE)))
set.seed(482)
top <- function(model, W, y, x) {
  n <- length(y)
  at <- function(rho) {
    A <- diag(n) - rho * W
    s2 <- mean(qr.resid(qr(if (model == "error") A %*% x else x), A %*% y)^2)
    -n / 2 * (log(2 * pi * s2) + 1) + as.numeric(determinant(A)$modulus)
  }
  g <- seq(-1, 0.995, by = 0.005)
  v <- sapply(g, at)
  k <- which.max(v)
  list(at = at, best = max(v[k], optimize(at, c(max(g[k] - 0.005, -1), min(g[k] + 0.005, 1 - 1e-9)), maximum = TRUE)$objective))
}
for (model in c("error", "lag")) {
 all <- 0
 for (n in c(10, 20)) {
  seen <- c(networks = 0, inside = 0, higher = 0, lower = 0, inside_lower = 0, failed = 0, said = 0, formula = 0)
  for (k in 1:300) {
    B <- matrix(0, n, n)
    B[upper.tri(B)] <- runif(n * (n - 1) / 2) < 4 / (n - 1)
    B <- B + t(B)
    W <- B / pmax(rowSums(B), 1)
    x <- cbind(1, rnorm(n))
    e <- solve(diag(n) - 0.5 * W, rnorm(n))
    y <- as.numeric(x %*% c(1, 1) + e)
    call <- if (model == "error") list(y, x, W2 = W) else list(y, x, W1 = W)
    f <- tryCatch(withCallingHandlers(do.call(sna::lnam, call), warning = function(w) seen["said"] <<- seen["said"] + 1),
                  error = function(e) NULL)
    seen["networks"] <- seen["networks"] + 1
    if (is.null(f)) { seen["failed"] <- seen["failed"] + 1; next }
    rho <- if (model == "error") f$rho2 else f$rho1
    t <- top(model, W, y, x)
    seen["formula"] <- seen["formula"] + (abs(t$at(rho) - f$lnlik.model) > 1e-8)
    worse <- f$lnlik.model < t$best - 1e-4
    what <- if (abs(rho) <= 1) (if (worse) "inside_lower" else "inside") else if (worse) "lower" else "higher"
    seen[what] <- seen[what] + 1
  }
  cat(model, " model, ", n, " nodes: ", seen["networks"], " networks; past an end with a lower log-likelihood than one inside: ", seen["lower"],
      "; past an end with a higher one: ", seen["higher"], "; inside, below the highest there: ", seen["inside_lower"],
      "; the highest inside: ", seen["inside"], "; no fit: ", seen["failed"], "; warnings: ", seen["said"],
      "; another log-likelihood than the formula's: ", seen["formula"], "\n", sep = "")
  all <- all + seen
 }
 cat(model, " model, both sizes: ", all["networks"], " networks; past an end with a lower log-likelihood than one inside: ", all["lower"], "\n", sep = "")
}
