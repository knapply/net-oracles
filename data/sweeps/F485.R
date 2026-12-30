# env: r
# lnam's disturbance model on two kinds of random networks: on how many does its rho stay at the 0 it starts from although the
# log-likelihood is lowest there, and where is the log-likelihood highest on those?
invisible(suppressWarnings(requireNamespace("numDeriv", quietly = TRUE)))
at <- function(rho, W, y, x) {
  n <- length(y)
  A <- diag(n) - rho * W
  s2 <- mean(qr.resid(qr(A %*% x), A %*% y)^2)
  -n / 2 * (log(2 * pi * s2) + 1) + as.numeric(determinant(A)$modulus)
}
up <- function(v, side) {                 # does it rise on this side of 0? The steps grow until the change is more than rounding
  h <- 1e-7
  while (h < 1e3 && !isTRUE(abs(v(side * h) - v(0)) > 1e-10 * (abs(v(0)) + 1))) h <- 1.3 * h
  isTRUE(v(side * h) > v(0))
}
far <- 10^seq(0.01, 6, by = 0.01)
count <- function(name, networks, draw) {
  seen <- c(networks = 0, zero = 0, lowest = 0, failed = 0)
  for (k in seq_len(networks)) {
    d <- draw(k)
    if (is.null(d)) next                # a network without a tie
    seen["networks"] <- seen["networks"] + 1
    f <- tryCatch({ setTimeLimit(elapsed = 5, transient = TRUE); suppressWarnings(sna::lnam(d$y, d$x, W2 = d$W)) }, error = function(e) conditionMessage(e))
    setTimeLimit(elapsed = Inf)
    if (is.character(f)) { seen["failed"] <- seen["failed"] + 1; next }
    if (abs(f$rho2) > 1e-6) next
    seen["zero"] <- seen["zero"] + 1
    v <- function(r) at(r, d$W, d$y, d$x)
    if (!up(v, -1) || !up(v, 1)) next
    seen["lowest"] <- seen["lowest"] + 1
    inside <- seq(-0.999, 0.999, by = 0.001)
    e <- eigen(d$W, only.values = TRUE)$values
    poles <- 1 / Re(e[abs(Im(e)) < 1e-9 & Mod(e) > 1e-9])            # no inverse there: towards one the likelihood can rise without an end
    poles <- c(poles[poles < 0][which.max(poles[poles < 0])], poles[poles > 0][which.min(poles[poles > 0])])
    into <- Filter(function(p) isTRUE(v(p * (1 - 1e-9)) > v(p * (1 - 1e-6)) + 1), poles)
    all <- c(-rev(far), inside, far)
    h <- sapply(all, v)
    r <- all[which.max(h)]
    i <- sapply(inside, v)
    ties <- which(d$W > 0, arr.ind = TRUE)
    cat("  ", length(d$y), " nodes, ties ", paste(ties[, 1], ties[, 2], sep = ">", collapse = " "), ": ", sprintf("%.4f", f$lnlik.model), " where it stays; highest in [-1, 1] ",
        if (any(abs(into) <= 1 + 1e-9)) "none" else sprintf("%.4f at %.3f", max(i), inside[which.max(i)]), "; of all rho ",
        if (length(into)) sprintf("none, it rises without an end towards %.3f", into[1]) else if (max(h) - max(h[abs(all) < 1e5]) > -1e-9 && abs(r) > 1e3) "none, it still rises at 1000 and beyond" else
        sprintf("%.4f at %.3f", max(h), r), "\n", sep = "")
  }
  cat(name, ": ", seen["networks"], " networks; rho stays at 0: ", seen["zero"], "; and the log-likelihood is lowest there: ", seen["lowest"], "; no answer, for an error or within 5 s: ", seen["failed"], "; answers: ", seen["networks"] - seen["failed"], "\n", sep = "")
}
set.seed(20261229)
count("sparse networks of 5 to 9 nodes, y and x in whole numbers", 1500, function(k) {
  n <- sample(5:9, 1)
  d <- runif(1, 0.3, 1.5)
  B <- matrix(as.numeric(runif(n * n) < d / (n - 1)), n, n)
  diag(B) <- 0
  if (k %% 2 == 0) B <- pmax(B, t(B))
  if (!any(B > 0)) return(NULL)
  v <- 0:(n - 1)
  list(W = B / pmax(rowSums(B), 1), x = cbind(1, (3 * v) %% 5), y = (7 * v) %% 11)
})
set.seed(482)
for (n in c(10, 20)) count(paste0("networks of ", n, " nodes, four ties a node on average, y and x drawn from normal numbers"), 300, function(k) {
  B <- matrix(0, n, n)
  B[upper.tri(B)] <- runif(n * (n - 1) / 2) < 4 / (n - 1)
  B <- B + t(B)
  W <- B / pmax(rowSums(B), 1)
  x <- cbind(1, rnorm(n))
  e <- solve(diag(n) - 0.5 * W, rnorm(n))
  list(W = W, x = x, y = as.numeric(x %*% c(1, 1) + e))
})
