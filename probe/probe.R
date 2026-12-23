sec <- function(n, e) { cat("\n=====", n, "\n"); tryCatch(force(e), error = function(x) cat("ERROR", conditionMessage(x), "\n")) }
suppressPackageStartupMessages(library(igraph)); options(digits = 10, width = 150)
sec("F012", { set.seed(1); k <- c(n = 0, raw = 0, scaled = 0, scaledmean = 0)
  for (t in 1:600) { n <- sample(3:8, 1); W <- matrix(0, n, n); W[] <- (runif(n * n) < 0.4) * sample(c(0.3, 0.5, 1, 1.5, 2, 3.7), n * n, TRUE); diag(W) <- 0
    if (t %% 2) W <- pmax(W, t(W)); if (all(W == 0)) next
    D <- distances(graph_from_adjacency_matrix(W, mode = "directed", weighted = TRUE), mode = "out"); x <- sum(1 / D[1, -1]) / (n - 1)
    v <- keyplayer::mreach.closeness(W, 1, M = Inf, binary = FALSE, cmode = "outdegree")
    k <- k + c(1, isTRUE(abs(v - x) < 1e-9), isTRUE(abs(v - x * min(W[W > 0])) < 1e-9), isTRUE(abs(v - x * mean(W[W > 0])) < 1e-9))
    if (k[1] <= 3) { print(W); print(c(v, x)) } }
  print(k) })
f <- function(nm, g) tryCatch(as.numeric(getExportedValue("netrics", nm)(g)), error = conditionMessage)
gs <- list(dring3 = make_ring(3, directed = TRUE), dring4 = make_ring(4, directed = TRUE), ring4 = make_ring(4), star4 = make_star(4, mode = "undirected"), out = make_star(4, mode = "out"),
  inn = make_star(4, mode = "in"), dbl = make_graph(c(1,2,1,2,2,3), directed = FALSE), loop = make_graph(c(1,1,1,2,2,3), directed = FALSE), tri = make_ring(3), tp = make_graph(c(1,2,1,3,2,3,3,4), directed = FALSE), trans = make_graph(c(1,2,1,3,2,3)), mut = make_graph(c(1,2,2,1,2,3,3,2)), karate = make_graph("Zachary"))
eff <- function(g) { A <- as.matrix(as_adjacency_matrix(g)); diag(A) <- 0; Z <- A + t(A); sapply(seq_len(nrow(A)), function(i) { P <- Z[i, ] / sum(Z[i, ]); j <- which(Z[i, ] > 0); sum(sapply(j, function(b) 1 - sum(P * Z[b, ] / max(Z[b, ])))) }) }
burt <- function(g) { A <- as.matrix(as_adjacency_matrix(g)); diag(A) <- 0; Z <- A + t(A); P <- Z / rowSums(Z); C <- (P + P %*% P)^2
    vapply(seq_len(nrow(A)), function(i) { j <- which(Z[i, ] > 0); if (length(j) < 2) return(NaN); c <- C[i, j]; r <- c / mean(c); sum(r * log(r)) / (length(j) * log(length(j))) }, 0) }
sec("F082", for (n in names(gs)) { cat(n, "effsize", f("node_by_effsize", gs[[n]]), "\n  by definition", eff(gs[[n]]), "\n  efficiency", f("node_by_efficiency", gs[[n]]), "\n") })
sec("F083", for (n in names(gs)) { cat(n, "hierarchy", f("node_by_hierarchy", gs[[n]]), "\n  by definition", burt(gs[[n]]), "\n") })
leaf <- function(x) if (is.matrix(x)) list(x) else if (is.list(x)) unlist(lapply(x, leaf), recursive = FALSE) else list()
sec("F085", { suppressPackageStartupMessages(library(RSiena))
  run <- function(first, ao = FALSE) { data <- sienaDataCreate(net <- sienaDependent(array(c(first, first), c(5, 5, 2)), allowOnly = ao)); eff <- getEffects(data)
    rate <- eff$shortName == "Rate" & eff$type == "rate"; dens <- eff$shortName == "density" & eff$type == "eval"; rec <- eff$shortName == "recip" & eff$type == "eval"
    eff$initialValue[rate] <- 3; eff$fix[rate] <- TRUE; eff$initialValue[dens] <- -1; eff$fix[dens] <- TRUE; eff$include[rec] <- FALSE
    alg <- sienaAlgorithmCreate(projname = NULL, useStdInits = FALSE, cond = FALSE, nsub = 0, n3 = 4000, simOnly = TRUE, seed = 1)
    ans <- siena07(alg, data = data, effects = eff, returnDeps = TRUE, batch = TRUE, silent = TRUE)
    mean(vapply(leaf(ans$sims), nrow, 0)) }
  full <- matrix(1, 5, 5); diag(full) <- 0; less <- full; less[1, 2] <- 0; one <- full * 0; one[1, 2] <- 1
  cat("complete", run(full), "one less", run(less), "empty", run(full * 0), "one tie", run(one), "\n")
  # exact: each of a Poisson(15) number of ministeps, an actor drawn, picks among no change and flips by exp(density * tie change)
  sim <- function(x0) { x <- x0; for (s in seq_len(rpois(1, 15))) { i <- sample(5, 1); j <- (1:5)[-i]; w <- c(1, exp(ifelse(x[i, j] == 1, 1, -1))); k <- sample(5, 1, prob = w); if (k > 1) x[i, j[k - 1]] <- 1 - x[i, j[k - 1]] }; sum(x) }
  set.seed(1); cat("by simulation of the definition: complete", mean(replicate(4000, sim(full))), "one less", mean(replicate(4000, sim(less))), "empty", mean(replicate(4000, sim(full * 0))), "\n") })
