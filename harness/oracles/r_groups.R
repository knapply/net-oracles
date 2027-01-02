#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006) for bicomponents, edge
# connectivity, Girvan-Newman, leading eigenvector, and greedy modularity
# partitions, compactness, and the small-world inputs
# (manifest/groups.yaml); the continuous core-periphery correlation from R's
# stats package; the MINRES core-periphery fit from psych (Revelle), a black box.
#
#   Rscript oracles/r_groups.R
#
# Requires the igraph, psych and yaml packages. Run from the repository root.
# Undefined values (NaN or NA) are written as nan (reference format 2).

suppressPackageStartupMessages(library(igraph))

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "groups.yaml"))

fmt <- format_cells                  # unit.R: NaN and NA as nan; no in-band markers

write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  lines <- if (is.list(values)) {
    vapply(values, function(v) paste(fmt(v), collapse = " "), character(1))
  } else {
    fmt(values)
  }
  writeLines(c("value", lines), file.path(d, paste0(variant, ".csv")))
}

applies <- function(spec, meta) {
  kind <- if (is.null(spec$applies_to)) "any" else spec$applies_to
  if (kind == "directed" && !meta$directed) return(FALSE)
  if (kind == "undirected" && meta$directed) return(FALSE)
  if (isTRUE(spec$requires_weights) && !meta$weighted) return(FALSE)
  TRUE
}

# meta.json is flat and simple; parse it without a JSON dependency. The
# tags (a JSON array of strings) are read for the manifest's undefined_when.
read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  tags <- regmatches(txt, regexec('"tags": *\\[([^]]*)\\]', txt))[[1]]
  tags <- if (length(tags) == 2L) {
    regmatches(tags[[2]], gregexpr('"[^"]*"', tags[[2]]))[[1]]
  } else {
    character()
  }
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true",
       tags = gsub('"', "", tags))
}

# The undirected simple graph underlying g (directions, loops, and edge
# multiplicity dropped).
simple_undirected <- function(g) igraph::simplify(igraph::as_undirected(g, mode = "collapse"))

# The simple graph with parallel edges counted in a weight attribute, for
# routines that refuse multigraphs. Loops stay (their weights summed): igraph's
# fast greedy method takes them, and counts them as the definition does.
collapse_weights <- function(g, weighted) {
  igraph::E(g)$weight <- if (weighted) igraph::E(g)$weight else 1
  igraph::simplify(g, remove.loops = FALSE, edge.attr.comb = list(weight = "sum"))
}

connectivity <- function(g) {
  n <- igraph::vcount(g)
  m <- matrix(0, n, n)
  if (n < 2) return(m)
  for (a in seq_len(n - 1)) {
    for (b in (a + 1):n) {
      m[a, b] <- m[b, a] <- igraph::edge_connectivity(g, source = a, target = b)
    }
  }
  m
}

# igraph's leading-eigenvector division, or the reason (a string) why the method has none on the graph.
# A division is decided by the signs of the leading eigenvector of a community's modularity matrix B. Where the
# largest eigenvalue of B is repeated (unlinked nodes of one degree left in a community: 13 components among the
# 14 nodes at the 18th step on mid_plc_und_real_3000, two eigenvalues of 0.0108997886775665), every vector of a
# whole subspace is a leading one, and ARPACK returns the one its random start leads to. So the division is made
# from two starts and their vectors are compared at every step.
# How far they may differ: ARPACK runs to machine precision (igraph's tol = 0), so each vector has a residual r of
# a few eps ||B|| and lies within about r / gap of the exact one, gap the distance from the largest eigenvalue to
# the next. Two starts then differ by d, at most about 2 r / gap: d measures that error. A sign is decided when its
# entry is well above d. The script divides only while every nonzero entry is more than SIGN_MARGIN times d, which
# is to say while the gap is more than 2 SIGN_MARGIN r / (the smallest entry): a repeated eigenvalue fails it, and
# so does one that is simple but too close for the signs to be certain. d is taken as at least 1e-14, since two
# starts can agree by chance. On the networks of the corpora the smallest entry is 6e6 d or more where the starts
# agree, and below d where they do not. igraph returns a very small entry as exactly 0 (measured on
# a 9-node ring: one of 4.8e-10 is, one of 4.8e-8 is not) and puts it on one side whatever the start: its choice,
# not rounding, so a 0 is not asked for a margin.
# ARPACK may also not converge from a start (an error); twenty are tried, and where none converges igraph has no
# division: its message is the reason. This test alone decides, on every network of the sized tier, whether igraph is
# a source. The manifest names one network, large_messy_und_int_200k, for igraph's refusal, which came before this test
# gave it as a reason.
# The values and vectors of the steps are those the result itself carries (`eigenvalues`, `eigenvectors`), not a
# callback's: igraph 2.3.4 refuses every callback here ("Error in R callback function"). On igraph 1.6.0 the
# two records are equal to the last digit. For the components igraph starts from, the vectors are empty.
SIGN_MARGIN <- 1000
# Where the division starts. Newman's method divides the whole network first; igraph's default starts from the
# connected components (its first step already has them as communities), which is another procedure on a disconnected
# network: other divisions, and a group of its own for every node without ties. The entries are Newman's method, so
# igraph is told to start from one community; what its default gives instead is in the manifest and is shown by
# scripts/tests/test_leading_division.py, which asks for it with start = NULL.
# Without any weight there is no modularity matrix and nothing to divide (asked to, igraph divides by a vector of
# NaN): the default stands, and the modularity is NaN.
one_community <- function(g, w) {
  total <- if (is.null(w)) igraph::ecount(g) else sum(w)
  if (total > 0) rep(1, igraph::vcount(g))
}
divided <- new.env()
leading_division <- function(g, w, start = one_community(g, w)) {
  key <- paste(igraph::vcount(g), paste(igraph::as_edgelist(g, names = FALSE), collapse = " "),
               paste(w, collapse = " "), paste(start, collapse = " "))
  if (identical(divided$key, key)) return(divided$value)      # two entries read one division
  value <- two_divisions(g, w, start)     # an error leaves nothing behind for the next entry to read
  divided$key <- key
  divided$value <- value
  value
}
two_divisions <- function(g, w, start) {
  runs <- list()
  said_last <- ""
  for (attempt in 1:20) {
    set.seed(attempt)
    cl <- tryCatch(suppressWarnings(igraph::cluster_leading_eigen(g, weights = w, start = start)), error = function(err) {
      said_last <<- conditionMessage(err)
      NULL
    })
    if (!is.null(cl)) {
      if (is.null(cl$eigenvectors) || length(cl$eigenvectors) != length(cl$eigenvalues))
        stop("igraph's result does not carry one eigenvector a step, so its starts cannot be compared")
      real <- which(lengths(cl$eigenvectors) > 0L)
      runs[[length(runs) + 1L]] <- list(cl = cl, steps = lapply(real, function(k)
        list(value = cl$eigenvalues[[k]], vector = cl$eigenvectors[[k]])))
    }
    if (length(runs) == 2L) break
  }
  if (length(runs) == 0L) {
    if (!grepl("ARPACK", said_last)) stop("no value from 20 starts: ", said_last)
    return(paste("ARPACK converged from none of 20 random starts; igraph says:", gsub("\\s+", " ", said_last)))
  }
  if (length(runs) == 1L) return("ARPACK converged from one of 20 random starts only, so nothing shows that the division does not follow the start")
  a <- runs[[1L]]$steps
  b <- runs[[2L]]$steps
  for (k in seq_len(min(length(a), length(b)))) {
    x <- a[[k]]
    y <- b[[k]]
    if (x$value <= 1e-8) next      # the eigenvalue 0 belongs to every such matrix and divides nothing
    seen <- "communities of two sizes"
    if (length(x$vector) == length(y$vector)) {
      d <- max(1e-14, min(max(abs(x$vector - y$vector)), max(abs(x$vector + y$vector))))
      entry <- pmax(abs(x$vector), abs(y$vector))
      least <- min(entry[entry > 0])
      if (least > SIGN_MARGIN * d) next
      seen <- sprintf("%d nodes, eigenvalue %.6g: vectors %.2g apart, smallest entry %.2g", length(x$vector), x$value, d, least)
    }
    return(paste0("the largest eigenvalue of a community's modularity matrix is repeated or too close to the next for ",
                  "the signs of its vector, so the division follows ARPACK's random start (two starts, two vectors; ", seen, ")"))
  }
  if (!identical(as.integer(igraph::membership(runs[[1L]]$cl)), as.integer(igraph::membership(runs[[2L]]$cl))))
    return("two random starts of ARPACK give two divisions")
  runs[[1L]]$cl
}

# igraph uses an edge attribute called `weight` unless told otherwise, so
# unweighted variants pass weights = NA explicitly or drop the attribute.
unweighted <- function(g) {
  if ("weight" %in% igraph::edge_attr_names(g)) g <- igraph::delete_edge_attr(g, "weight")
  g
}

igraph_values <- function(spec, g, meta) {
  e <- spec$params
  su <- simple_undirected(g)
  switch(e$fn,
    bicomponents = lapply(igraph::biconnected_components(su)$components,
                          function(c) sort(as.integer(c)) - 1L),
    lambda_connectivity = {
      m <- connectivity(su)
      m[upper.tri(m)][order(row(m)[upper.tri(m)], col(m)[upper.tri(m)])]
    },
    lambda_sets = {
      # The classes of "edge connectivity at least k" for every k >= 1 (an equivalence:
      # lambda(u, w) >= min(lambda(u, v), lambda(v, w))), those of two or more nodes, each
      # once, from igraph's pairwise edge connectivities; sorted as the other oracles write them.
      m <- connectivity(su)
      n <- igraph::vcount(su)
      top <- if (n > 1) max(m[upper.tri(m)]) else 0
      keys <- character()
      for (k in seq_len(top)) {
        seen <- rep(FALSE, n)
        for (v in seq_len(n)) {
          if (seen[v]) next
          cls <- which(seq_len(n) == v | m[v, ] >= k)
          seen[cls] <- TRUE
          if (length(cls) > 1) keys <- union(keys, paste(cls - 1L, collapse = " "))
        }
      }
      sets <- lapply(keys, function(x) as.integer(strsplit(x, " ")[[1]]))
      if (length(sets) > 1) {
        len <- max(lengths(sets))
        pad <- do.call(rbind, lapply(sets, function(x) c(x, rep(-1L, len - length(x)))))
        sets <- sets[do.call(order, as.data.frame(pad))]
      }
      sets
    },
    girvan_newman = {
      if (identical(e$output, "membership")) {
        # igraph's membership of the dendrogram: its level of highest modularity.
        # Without edges there is no level to choose (NetworkX writes NA there).
        if (igraph::ecount(su) == 0) return(decline("no edge: the dendrogram has no level to choose"))
        cl <- igraph::cluster_edge_betweenness(su, weights = NA, directed = FALSE)
        return(as.numeric(igraph::membership(cl)))
      }
      if (igraph::ecount(su) == 0) return(NaN)
      cl <- igraph::cluster_edge_betweenness(su, weights = NA, directed = FALSE)
      max(cl$modularity)
    },
    leading_eigen = {
      # Without weights the weight attribute is removed, so that no igraph
      # routine can pick it up.
      gl <- if (isTRUE(e$weighted)) g else unweighted(g)
      w <- if (isTRUE(e$weighted)) igraph::E(g)$weight else NULL
      cl <- leading_division(gl, w)
      if (is.character(cl)) return(decline(paste("no one answer:", cl)))    # run_sized.py decline()
      if (identical(e$output, "membership")) {
        as.integer(igraph::membership(cl)) - 1L
      } else {
        igraph::modularity(gl, igraph::membership(cl), weights = w)
      }
    },
    fast_greedy = {
      sg <- collapse_weights(g, isTRUE(e$weighted))
      if (igraph::ecount(sg) == 0) return(NaN)
      cl <- igraph::cluster_fast_greedy(sg, weights = igraph::E(sg)$weight)
      igraph::modularity(sg, igraph::membership(cl), weights = igraph::E(sg)$weight)
    },
    compactness = igraph::global_efficiency(g, weights = if (isTRUE(e$weighted)) igraph::E(g)$weight else NA,
                                            directed = TRUE),
    small_world_observed = {
      c <- if (isTRUE(e$local)) {
        igraph::transitivity(su, type = "average", isolates = "zero")
      } else {
        igraph::transitivity(su, type = "global")
      }
      if (igraph::vcount(su) == 0) c <- NaN
      c(c, igraph::mean_distance(su, weights = NA, directed = FALSE, unconnected = TRUE))
    },
    NULL
  )
}

# R's stats package: the discrete core-periphery fit (Borgatti and Everett
# 2000) by exhaustive search. Every subset of the nodes is a core; the
# 0/1 ties (loops dropped; each pair once in a graph, each ordered pair in
# a digraph) are correlated by stats::cor with the ideal pattern: 1 inside
# the core and 0 inside the periphery, core-periphery pairs left out
# (links: missing), ideal 1 (ones) or ideal 0 (zeros). The largest
# correlation over cores with both patterns non-constant; NaN when the ties
# are constant or no core qualifies. Weighted (core_periphery_weighted): the
# tie values are the edge weights, parallel edges summed, loops dropped.
# Whether the values are one number, but for the rounding of the sums they are (the ties of parallel edges, added in the order
# of the file: 0.1 + 0.2 + 0.3 is 0.6000000000000001 and 0.3 + 0.2 + 0.1 is 0.6). Not by their variance, which is above 0
# for two such sums, and a correlation with them is made of rounding. The bound is that of same_throughout in
# groups_definition_oracle.py: a sum of k weights of one sign is within k 1.2e-16 of itself, so 1e-12 of the largest holds
# up to some 4,000 parallel edges, and two ties that differ differ by a digit of a weight.
same_throughout <- function(x) length(x) == 0L || diff(range(x)) <= 1e-12 * max(abs(x))

stats_core_periphery <- function(spec, g, meta) {
  e <- spec$params
  if (!identical(e$fn, "core_periphery")) return(NULL)
  n <- meta$n
  # 2^n cores: about 4 s on 15 nodes, twice that for each node more
  if (n > 16) return(decline("more than 16 nodes"))
  if (isTRUE(e$weighted)) {
    a <- matrix(0, n, n)
    ends <- igraph::ends(g, igraph::E(g), names = FALSE)
    w <- igraph::E(g)$weight
    for (k in seq_len(nrow(ends))) {
      f <- ends[k, 1]
      t <- ends[k, 2]
      if (f == t) next
      a[f, t] <- a[f, t] + w[k]
      if (!meta$directed) a[t, f] <- a[t, f] + w[k]
    }
  } else {
    a <- as.matrix(igraph::as_adjacency_matrix(igraph::simplify(g), sparse = FALSE))
    a[a > 0] <- 1
    if (!meta$directed) a <- pmax(a, t(a))
  }
  keep <- if (meta$directed) row(a) != col(a) else row(a) < col(a)
  I <- row(a)[keep]
  J <- col(a)[keep]
  x <- a[keep]
  if (n < 2 || length(x) < 2 || same_throughout(x)) return(NaN)
  best <- -Inf
  for (k in 0:(2^n - 1)) {
    core <- bitwAnd(k, 2^(0:(n - 1))) > 0
    both <- core[I] & core[J]
    neither <- !core[I] & !core[J]
    if (identical(e$links, "missing")) {
      use <- both | neither
      d <- as.numeric(both[use])
      y <- x[use]
    } else {
      d <- as.numeric(if (identical(e$links, "ones")) !neither else both)
      y <- x
    }
    if (length(y) < 2 || same_throughout(y) || same_throughout(d)) next
    best <- max(best, stats::cor(y, d))
  }
  if (is.infinite(best)) NaN else best
}

# UCINET's factions by exhaustive search: every labelling of the nodes
# with k labels (the first node's label fixed), kept when all k groups are
# non-empty; the 0/1 ties (as above) against the ideal pattern 1 within a
# group, 0 between. errors: the fewest mismatches; correlation: the largest
# stats::cor, over partitions where both patterns vary. NaN when none.
stats_factions <- function(spec, g, meta) {
  e <- spec$params
  k <- as.integer(e$k)
  n <- meta$n
  if (k > n) return(NaN)
  # 2^(n - 1) splits: 17 s on 17 nodes, twice that for each node more; without a limit the script never
  # came to the entries after this one.
  if (n > 18) return(decline("more than 18 nodes"))
  a <- as.matrix(igraph::as_adjacency_matrix(igraph::simplify(g), sparse = FALSE))
  a[a > 0] <- 1
  if (!meta$directed) a <- pmax(a, t(a))
  keep <- if (meta$directed) row(a) != col(a) else row(a) < col(a)
  I <- row(a)[keep]
  J <- col(a)[keep]
  x <- a[keep]
  errors <- identical(e$fn, "factions_errors")
  best <- if (errors) Inf else -Inf
  for (code in 0:(k^(n - 1) - 1)) {
    labels <- c(0L, (code %/% k^(0:(n - 2))) %% k)[seq_len(n)]
    if (length(unique(labels)) < k) next
    y <- as.numeric(labels[I] == labels[J])
    if (errors) {
      best <- min(best, sum(x != y))
    } else if (length(x) > 1L && stats::var(x) > 0 && stats::var(y) > 0) {
      best <- max(best, stats::cor(x, y))
    }
  }
  if (is.infinite(best)) NaN else best
}

# R's stats package: the continuous core-periphery fit (Borgatti and Everett
# 2000, fit: correlation). The largest stats::cor of the 0/1 ties (loops
# dropped; each pair once in a graph, each ordered pair in a digraph) with
# the products c_i c_j over coreness vectors c >= 0, written c = t^2 and
# searched by stats::optim (BFGS, an analytic gradient) from 30 uniform
# random starts of R's own generator, each restarted from where it stopped
# until the value no longer improves, then searched again in log(c). The products are scored as
# (c_i c_j) / mean(c)^2 - 1 = d_i + d_j + d_i d_j with d = c / mean(c) - 1,
# the same correlation without the cancellation of centring products that
# agree in their leading digits when c is nearly constant. Where the
# correlation grows towards a constant c the supremum is the limit there:
# the multiple correlation of the ties with the node indicators (each pair
# has a 1 at both its ends), sqrt of the R^2 of stats::lm. The larger of
# the two; NaN when the ties are constant or no c makes the products vary.
stats_core_periphery_continuous <- function(spec, g, meta) {
  e <- spec$params
  if (!identical(e$fit, "correlation") || !identical(e$output, "fit")) return(NULL)
  n <- meta$n
  if (n < 2) return(NaN)
  a <- as.matrix(igraph::as_adjacency_matrix(igraph::simplify(g), sparse = FALSE))
  a[a > 0] <- 1
  if (!meta$directed) a <- pmax(a, t(a))
  keep <- if (meta$directed) row(a) != col(a) else row(a) < col(a)
  I <- row(a)[keep]
  J <- col(a)[keep]
  x <- a[keep]
  if (length(x) < 2 || stats::var(x) == 0) return(NaN)
  # The search costs the pairs times the iterations of 30 starts (78 s on senate_month's 130
  # nodes, 8385 pairs); above 130 nodes (the manifest's size_limit) no value is written.
  if (n > 130) return(decline("more than 130 nodes"))
  xc <- x - mean(x)
  varies <- FALSE
  score <- function(t) {
    c <- t * t
    m <- mean(c)
    if (!all(is.finite(c)) || m == 0) return(list(r = -1, grad = rep(0, n), dc = rep(0, n)))
    d <- c / m - 1
    y <- if (max(abs(d)) < 0.5) d[I] + d[J] + d[I] * d[J] else (c[I] / m) * (c[J] / m)
    yc <- y - mean(y)
    ss <- sum(yc * yc)
    if (ss == 0) return(list(r = -1, grad = rep(0, n), dc = rep(0, n)))
    varies <<- TRUE
    r <- stats::cor(x, y)
    # dr/dy for y = c_i c_j, then dr/dc_i sums over the pairs at i, dr/dt = 2 t dr/dc
    G <- matrix(0, n, n)
    G[cbind(I, J)] <- (xc / sqrt(sum(xc * xc) * ss) - r * yc / ss) / (m * m)
    dc <- as.vector((G + t(G)) %*% c)
    list(r = r, grad = 2 * t * dc, dc = dc)
  }
  # The correlation does not change with the scale of c; the term (mean(t^2) - 1)^2,
  # zero on the scale where mean(t^2) = 1, removes that flat direction from the search.
  fn <- function(t) -score(t)$r + (mean(t * t) - 1)^2
  gr <- function(t) -score(t)$grad + 4 * (mean(t * t) - 1) * t / n
  set.seed(20261216)
  best <- -Inf
  for (s in 1:30) {
    t0 <- stats::runif(n, 0.05, 1)
    value <- Inf
    for (round in 1:50) {
      res <- stats::optim(t0, fn, gr, method = "BFGS",
                          control = list(reltol = 1e-16, maxit = 2000))
      if (res$value >= value - 1e-13) break
      value <- res$value
      t0 <- res$par
    }
    # Where the supremum is approached as some entries of c become negligible next to
    # others (a dominant node: its pairs carry the products, the rest fade), c = t^2
    # creeps towards it; a last search in u = log(c), entries at 0 started at 1e-30 of
    # the largest, follows the ratios down geometrically.
    if (res$value < value) t0 <- res$par
    c0 <- t0 * t0
    u0 <- log(pmax(c0, max(c0) * 1e-30))
    lscale <- function(u) log(mean(exp(u - max(u)))) + max(u)
    # c = exp(u - max(u)): the correlation does not change with the scale of c
    fu <- function(u) -score(sqrt(exp(u - max(u))))$r + lscale(u)^2
    gu <- function(u) {
      c <- exp(u - max(u))
      -score(sqrt(c))$dc * c + 2 * lscale(u) * c / sum(c)
    }
    pu <- u0
    for (round in 1:50) {
      ru <- stats::optim(pu, fu, gu, method = "BFGS", control = list(reltol = 1e-16, maxit = 5000))
      if (ru$value >= fu(pu) - 1e-13) break
      pu <- ru$par
    }
    if (ru$value < fu(pu)) pu <- ru$par
    best <- max(best, score(t0)$r, score(sqrt(exp(pu - max(pu))))$r)
  }
  if (!varies) return(NaN)
  D <- matrix(0, length(x), n)
  D[cbind(seq_along(x), I)] <- 1
  D[cbind(seq_along(x), J)] <- 1
  limit <- sqrt(summary(stats::lm(x ~ D))$r.squared)
  max(best, limit)
}

stats_values <- function(spec, g, meta) {
  switch(spec$params$fn,
    core_periphery = stats_core_periphery(spec, g, meta),
    core_periphery_continuous = stats_core_periphery_continuous(spec, g, meta),
    factions_errors = stats_factions(spec, g, meta),
    factions_correlation = stats_factions(spec, g, meta),
    NULL)
}

# psych (Revelle), a black box: minimum residual factor analysis with one
# factor as the MINRES core-periphery fit (fit: minres). Comrey's (1962)
# minimum residual method chooses loadings c to minimize the squared
# off-diagonal residuals sum over i != j of (s_ij - c_i c_j)^2 of a symmetric
# matrix s, the diagonal left out: with s the 0/1 ties (loops dropped), that
# is Borgatti and Everett's (2000) and Boyd and others' (2010) MINRES
# objective. For a digraph the sum over ordered pairs of (a_ij - c_i c_j)^2
# is twice the sum over unordered pairs of (s_ij - c_i c_j)^2 with
# s = (a + t(a)) / 2, plus a constant, so the minimizer is that of s. A
# minimizer of a nonnegative matrix may be taken nonnegative (|c| fits no
# worse), so psych's unconstrained loadings are read as |c|.
#
# psych::fa is written for correlation matrices, whose loadings do not
# exceed 1, and it stops short of the minimum when a coreness is near or
# above 1 (measured on karate: residual 53.5099 on the ties as they are,
# 53.5052 once halved). Dividing the matrix by k divides the minimizing c by
# sqrt(k) and leaves the problem otherwise the same, so fa() is called on
# s / k for k = 1, 2, 4, ..., 64, each time with a unit diagonal (which
# minres does not fit), and each answer scaled back (c sqrt(k)) is a
# coreness vector of the network. The residual written is the smallest of
# the seven, computed by this script from psych's loadings and the ties as
# sum (a_ij - c_i c_j)^2 over the pairs the entry counts (each pair once in
# a graph, each ordered pair in a digraph); the coreness is that vector at
# unit length.
psych_minres <- function(spec, g, meta) {
  e <- spec$params
  if (!identical(e$fit, "minres") || isTRUE(e$weighted)) return(NULL)
  n <- meta$n
  if (n < 2) return(decline("fewer than two nodes"))
  a <- as.matrix(igraph::as_adjacency_matrix(igraph::simplify(g), sparse = FALSE))
  a[a > 0] <- 1
  if (!meta$directed) a <- pmax(a, t(a))
  keep <- if (meta$directed) row(a) != col(a) else row(a) < col(a)
  s0 <- (a + t(a)) / 2
  best <- Inf
  coreness <- NULL
  for (k in 2^(0:6)) {
    s <- s0 / k
    diag(s) <- 1
    fit <- tryCatch(suppressWarnings(suppressMessages(psych::fa(
      s, nfactors = 1, fm = "minres", rotate = "none", smooth = FALSE, SMC = FALSE,
      warnings = FALSE, max.iter = 10000, n.obs = 1000))), error = function(err)
      stop(sprintf("psych::fa on the ties over %d: %s", k, conditionMessage(err))))
    c <- abs(as.numeric(fit$loadings)) * sqrt(k)
    # the value is the best of the seven: a scaling passed over would leave the best of fewer under its name
    if (length(c) != n || !all(is.finite(c))) stop(sprintf("psych::fa on the ties over %d gave no loadings", k))
    r <- sum((a - outer(c, c))[keep]^2)
    if (r < best) {
      best <- r
      coreness <- c
    }
  }
  if (identical(e$output, "coreness")) coreness / sqrt(sum(coreness^2)) else best
}

psych_values <- function(spec, g, meta) {
  switch(spec$params$fn,
    core_periphery_continuous = psych_minres(spec, g, meta),
    NULL)
}

load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  g <- igraph::make_empty_graph(n = meta$n, directed = meta$directed)
  if (nrow(e)) {
    g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    if (meta$weighted) igraph::E(g)$weight <- e$weight
  }
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
       meta = meta, g = g)
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")), function(variant, spec, fx) {
  ora <- spec$oracles$igraph
  if (fx$name %in% ora$undefined_on || any(fx$meta$tags %in% ora$undefined_when)) return(NULL)
  set.seed(1)    # igraph's iterative solvers start from R's random numbers
  igraph_values(spec, fx$g, fx$meta)
})
run_oracle("stats", sprintf("R %s stats::cmdscale stats::glm.fit stats::cor", getRversion()),
           function(variant, spec, fx) {
  ora <- spec$oracles$stats
  if (fx$name %in% ora$undefined_on || any(fx$meta$tags %in% ora$undefined_when)) return(NULL)
  stats_values(spec, fx$g, fx$meta)
})
# psych is run on the fixtures its manifest block names (only_on): see the block.
run_oracle("psych", sprintf("psych %s", utils::packageVersion("psych")), function(variant, spec, fx) {
  ora <- spec$oracles$psych
  if (fx$name %in% ora$undefined_on || any(fx$meta$tags %in% ora$undefined_when)) return(NULL)
  if (!is.null(ora$only_on) && !(fx$name %in% ora$only_on)) return(NULL)
  psych_values(spec, fx$g, fx$meta)
})
