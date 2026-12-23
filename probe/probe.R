suppressPackageStartupMessages(library(RSiena))
leaf <- function(x) if (is.matrix(x)) list(x) else if (is.list(x)) unlist(lapply(x, leaf), recursive = FALSE) else list()
run <- function(first, second = first, label) { data <- sienaDataCreate(net <- sienaDependent(array(c(first, second), c(5, 5, 2)), allowOnly = FALSE)); eff <- getEffects(data)
  rate <- eff$shortName == "Rate" & eff$type == "rate"; dens <- eff$shortName == "density" & eff$type == "eval"; rec <- eff$shortName == "recip" & eff$type == "eval"
  cat("\n==", label, "\n"); print(as.data.frame(unclass(eff)[c("effectName", "shortName", "type", "include", "fix", "initialValue")], stringsAsFactors = FALSE)[eff$include | dens, ])
  eff$initialValue[rate] <- 3; eff$fix[rate] <- TRUE; eff$initialValue[dens] <- -1; eff$fix[dens] <- TRUE; eff$include[rec] <- FALSE
  alg <- sienaAlgorithmCreate(projname = NULL, useStdInits = FALSE, cond = FALSE, nsub = 0, n3 = 4000, simOnly = TRUE, seed = 1)
  ans <- siena07(alg, data = data, effects = eff, returnDeps = TRUE, batch = TRUE, silent = TRUE)
  k <- vapply(leaf(ans$sims), nrow, 0)
  cat("theta", ans$theta, "rate", ans$rate, "targets", ans$targets, "mean ties", mean(k), "sd", sd(k), "\n"); print(colMeans(ans$sf2, dims = 1)); print(table(k)) }
full <- matrix(1, 5, 5); diag(full) <- 0; less <- full; less[1, 2] <- 0; zero <- full * 0; one <- zero; one[1, 2] <- 1
run(full, full, "complete, complete"); run(full, less, "complete, one less"); run(less, full, "one less, complete"); run(zero, zero, "empty, empty"); run(zero, one, "empty, one"); run(one, one, "one, one"); run(one, zero, "one, empty")
