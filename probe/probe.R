options(digits = 15, width = 150)
sec <- function(name, expr) { cat("\n=====", name, "\n"); tryCatch(suppressMessages(expr), error = function(e) cat("ERROR", conditionMessage(e), "\n")) }
suppressPackageStartupMessages(library(igraph))
sec("F012", {
  set.seed(1); best <- NULL
  for (n in 3:5) for (t in 1:200) {
    W <- matrix(0, n, n)
    for (i in 1:(n-1)) for (j in (i+1):n) if (runif(1) < 0.7) W[i,j] <- W[j,i] <- sample(1:5, 1)
    if (all(W == 0)) next
    D <- distances(graph_from_adjacency_matrix(W, mode = "undirected", weighted = TRUE))
    v <- keyplayer::mreach.closeness(W, 1, M = Inf, binary = FALSE, cmode = "outdegree")
    x <- sum(1 / D[1, -1]) / (n - 1)
    if (length(v) != 1 || is.na(v) || abs(v - x) > 1e-9) { if (is.null(best)) { best <- 1; print(W); print(D); print(v); print(x) ; cat("n", n, "t", t, "\n")
       print(sna::geodist(W, ignore.eval = FALSE)$gdist) } }
  }
  if (is.null(best)) cat("no mismatch\n")
  W <- matrix(0, 3, 3); W[1,2] <- W[2,1] <- 1; W[2,3] <- W[3,2] <- 1; W[1,3] <- W[3,1] <- 3
  print(keyplayer::mreach.closeness(W, 1, M = Inf, binary = FALSE, cmode = "outdegree"))
  W[1,2] <- W[2,1] <- 0.5; W[2,3] <- W[3,2] <- 0.5
  print(keyplayer::mreach.closeness(W, 1, M = Inf, binary = FALSE, cmode = "outdegree"))
  print(keyplayer::fragment(W, 1, binary = FALSE))
})
sec("F091", { print(keyplayer::kpcent(matrix(0, 3, 3), c(1, 2), type = "mreach.closeness", M = Inf, method = "min", binary = TRUE, cmode = "outdegree"))
  print(keyplayer::kpcent(matrix(0, 5, 5), c(1, 2), type = "mreach.closeness", M = Inf, method = "min", binary = TRUE, cmode = "outdegree")) })
sec("F013", { print(requireNamespace("expm", quietly = TRUE)); print(tryCatch(centiserve::communibet(make_ring(4)), error = conditionMessage)) })
sec("F039", { print(triad_census(make_graph(c(1, 2), n = 3))); print(triad_census(make_graph(c(1, 2, 1, 2), n = 3))) })
sec("F041", { m <- matrix(0, 4, 4); m[1,2] <- m[2,1] <- m[3,4] <- m[4,3] <- 1
  print(tryCatch(sna::infocent(m, gmode = "graph"), error = conditionMessage))
  print(tryCatch(sna::infocent(matrix(0, 3, 3), gmode = "graph"), error = conditionMessage))
  m <- matrix(0, 3, 3); m[1,2] <- 2; m[2,3] <- 3; m[3,1] <- 1
  print(sna::infocent(m, gmode = "digraph", cmode = "weak")); print(sna::infocent((m + t(m)), gmode = "graph")); print(sna::infocent(pmax(m, t(m)), gmode = "graph")) })
sec("F078", {
  net <- rbind(c(1,2,2), c(2,1,2), c(2,3,4), c(3,2,4)); colnames(net) <- c("i","j","w")
  print(tnet::distance_w(net, directed = FALSE)); print(tnet::closeness_w(net, directed = FALSE, alpha = 1))
  print(tnet::distance_w(net, directed = FALSE, alpha = 0.5))
  net <- rbind(c(1,2,2), c(2,3,4), c(3,1,1)); colnames(net) <- c("i","j","w")
  print(tnet::distance_w(net, directed = TRUE)); print(tnet::closeness_w(net, directed = TRUE, alpha = 1)); print(tnet::closeness_w(net, directed = TRUE, alpha = 0.5))
})
sec("F082", { es <- function(g) { cat(names(attributes(g))[0]); print(as.numeric(manynet::node_by_effsize(g))); print(as.numeric(manynet::node_by_efficiency(g))) }
  print(grep("effsize|efficiency|hierarchy", c(getNamespaceExports("manynet"), getNamespaceExports("netrics")), value = TRUE))
})
sec("F082b", { f <- NULL; for (p in c("manynet", "netrics")) for (nm in c("node_effsize", "node_by_effsize", "node_effective_size")) if (is.null(f) && nm %in% getNamespaceExports(p)) { f <- getExportedValue(p, nm); cat(p, nm, "\n") }
  for (g in list(make_ring(3, directed = TRUE), make_ring(4, directed = TRUE), make_ring(3), make_ring(4), make_star(4, mode = "undirected"), make_star(4, mode = "out"), make_graph(c(1,2), directed = FALSE), make_graph(c(1,2,1,2,2,3), directed = FALSE))) { cat(as.character(as_edgelist(g)), is_directed(g), ":"); print(tryCatch(as.numeric(f(g)), error = conditionMessage)) } })
sec("F083", { f <- NULL; for (p in c("manynet", "netrics")) for (nm in c("node_hierarchy", "node_by_hierarchy")) if (is.null(f) && nm %in% getNamespaceExports(p)) { f <- getExportedValue(p, nm); cat(p, nm, "\n") }
  burt <- function(g) { A <- as.matrix(as_adjacency_matrix(g)); Z <- A + t(A); P <- Z / rowSums(Z); C <- (P + P %*% P)^2
    vapply(seq_len(nrow(A)), function(i) { j <- which(Z[i, ] > 0); if (length(j) < 2) return(NaN); c <- C[i, j]; r <- c / mean(c); sum(r * log(r)) / (length(j) * log(length(j))) }, 0) }
  for (g in list(make_star(4, mode = "undirected"), make_ring(3), make_graph(c(1,2,1,3,2,3,3,4), directed = FALSE), make_graph("Zachary"))) { print(tryCatch(round(as.numeric(f(g)), 6), error = conditionMessage)); print(round(burt(g), 6)); cat("constraint", round(constraint(g), 6), "\n") } })
sec("F099", { suppressPackageStartupMessages({library(network); library(ergm)})
  nw <- network(rbind(c(1,2), c(1,3), c(2,3), c(3,4)), directed = FALSE, matrix.type = "edgelist"); nw %v% "a" <- rep(1, 4)
  cat(sprintf("%.15g", c(summary(nw ~ tripercent), 100/3, summary(nw ~ tripercent("a")))), "\n")
  nw <- network(rbind(c(1,2), c(1,3), c(2,3), c(3,4), c(3,5), c(3,6), c(6,7)), directed = FALSE, matrix.type = "edgelist"); cat(sprintf("%.15g", summary(nw ~ tripercent)), "\n") })
sec("F092", { suppressPackageStartupMessages(library(remstats))
  for (tm in list(c(1,1,2,2,3,3), 1:6)) {
    ev <- data.frame(time = tm, actor1 = c("a","b","c","a","b","c"), actor2 = c("b","c","a","c","a","b"))
    reh <- remify::remify(edgelist = ev, model = "tie", actors = c("a","b","c"), directed = TRUE, ordinal = TRUE)
    s <- remstats::remstats(reh, tie_effects = ~ recencyContinue(), memory = "full"); print(dimnames(s)); print(attr(s, "riskset")); print(unclass(s)[, , "recencyContinue"]) } })
leaf <- function(x) if (is.matrix(x)) list(x) else if (is.list(x)) unlist(lapply(x, leaf), recursive = FALSE) else list()
sec("F085", { suppressPackageStartupMessages(library(RSiena))
  run <- function(first) {
    data <- sienaDataCreate(net <- sienaDependent(array(c(first, first), c(5, 5, 2)), allowOnly = FALSE))
    eff <- getEffects(data)
    rate <- eff$shortName == "Rate" & eff$type == "rate"; dens <- eff$shortName == "density" & eff$type == "eval"; rec <- eff$shortName == "recip" & eff$type == "eval"
    eff$initialValue[rate] <- 3; eff$fix[rate] <- TRUE; eff$initialValue[dens] <- -1; eff$fix[dens] <- TRUE; eff$include[rec] <- FALSE
    alg <- sienaAlgorithmCreate(projname = NULL, useStdInits = FALSE, cond = FALSE, nsub = 0, n3 = 4000, simOnly = TRUE, seed = 1)
    ans <- siena07(alg, data = data, effects = eff, returnDeps = TRUE, batch = TRUE, silent = TRUE)
    m <- leaf(ans$sims); print(length(m)); print(m[[1]])
    mean(vapply(m, function(x) if (ncol(x) == 5) sum(x) else sum(x[, 3] != 0), 0)) }
  full <- matrix(1, 5, 5); diag(full) <- 0; less <- full; less[1, 2] <- 0
  print(run(full)); print(run(less)) })
sec("F110", { g <- make_graph(c(0,3, 0,4, 1,3, 1,4, 2,3, 3,5, 4,6, 5,6) + 1, directed = FALSE)
  m <- cluster_leading_eigen(g, weights = NA); print(membership(m)); print(modularity(m))
  A <- as.matrix(as_adjacency_matrix(g)); k <- rowSums(A); B <- A - outer(k, k) / sum(k)
  for (grp in groups(m)) { S <- B[grp, grp, drop = FALSE]; S <- S - diag(rowSums(S), nrow(S)); print(grp); print(eigen(S)$values) } })
sec("F104", { g <- make_graph(c(5,6, 6,4, 4,0, 0,1, 1,3, 3,2, 2,5) + 1, n = 7, directed = TRUE); w <- c(4.677381, 2.090662, 3.131581, 4.380114, 3.679362, 1.195558, 4.895162)
  print(suppressWarnings(eigen_centrality(g, directed = TRUE, weights = w)$vector)) })
sec("F094", { W <- matrix(0, 4, 4); e <- rbind(c(1,2,2), c(1,3,3), c(1,4,1), c(2,3,5), c(2,4,5), c(3,4,1)); W[e[, 1:2]] <- e[, 3]; W[e[, 2:1]] <- e[, 3]; g <- sna::geodist(W, ignore.eval = FALSE); print(c(g$gdist[2, 3], g$counts[2, 3])) })
sec("F101", { m <- matrix(0, 2, 2); m[1, 2] <- 1; print(sna::loadcent(m, gmode = "digraph", cmode = "directed")); m <- matrix(0, 3, 3); m[1, 2] <- 1; m[1, 3] <- 1; print(sna::loadcent(m, gmode = "digraph", cmode = "directed")) })
sec("F010", source("f10.R"))
print(sessionInfo())
