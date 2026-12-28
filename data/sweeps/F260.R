# env: r
# lubness of sna on every directed network of three and four nodes, against the help page's rule and the opposite one.
suppressPackageStartupMessages(library(sna))
# violations / the most there can be, over the weak components; `above`: the upper bound reaches every other one
score <- function(m, above) {
  n <- nrow(m)
  r <- m > 0 | diag(n) > 0
  for (k in 1:n) r <- r | (r %*% r > 0)
  weak <- r | t(r)
  for (k in 1:n) weak <- weak | (weak %*% weak > 0)
  bad <- most <- 0
  for (c in unique(lapply(1:n, function(v) which(weak[v, ])))) {
    if (length(c) < 3) next
    most <- most + (length(c) - 1) * (length(c) - 2) / 2
    for (i in c) for (j in c) if (i < j) {
      ub <- which(r[, i] & r[, j])
      ok <- any(vapply(ub, function(l) if (above) all(r[l, ub]) else all(r[ub, l]), NA))
      bad <- bad + !ok
    }
  }
  if (most == 0) 1 else 1 - bad / most
}
networks <- page <- other <- 0
for (n in 3:4) {
  places <- which(diag(n) == 0)
  for (at in seq_len(2^length(places)) - 1) {
    m <- matrix(0, n, n)
    m[places[bitwAnd(at, 2^(seq_along(places) - 1)) > 0]] <- 1
    x <- lubness(m)
    if (is.nan(x)) next                 # no weak component of three nodes
    networks <- networks + 1
    page <- page + (abs(x - score(m, FALSE)) > 1e-9)
    other <- other + (abs(x - score(m, TRUE)) > 1e-9)
  }
}
cat("directed networks of three and four nodes, three of them joined:", networks, "\n")
cat("a score other than the help page's:", page, "\n")
cat("a score other than that of the upper bound that reaches every other one:", other, "\n")
