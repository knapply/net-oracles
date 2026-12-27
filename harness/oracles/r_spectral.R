#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006), sna (Butts 2008), and,
# when it is installed, the R package homophily (Knapp 2019) for PageRank,
# Katz and Bonacich power centrality, hubs and authorities, assortativity,
# mixing matrices, and the E-I index (manifest/spectral.yaml).
#
#   Rscript oracles/r_spectral.R
#
# Requires igraph, sna, and yaml; homophily is optional
# (remotes::install_github("knapply/homophily")). Run from the repository
# root. Undefined values (NaN or NA) are written as nan; a call that
# fails writes no golden file. Node attributes follow the rules in
# the area's definition oracle: group = v %% 3, value = 7 v %% 11,
# value_in = 3 v %% 5 for 0-based v; nodes are named "n1", "n2", ...

suppressPackageStartupMessages({
  library(igraph)
  library(sna)
})
have_homophily <- requireNamespace("homophily", quietly = TRUE)

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
source(file.path(root, "oracles", "r_lib", "radius.R"))     # spectral_radius: the parameter of Katz and Bonacich
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "spectral.yaml"))

fmt <- format_cells                  # unit.R: NaN and NA as nan; no in-band markers

# A vector is written one value per line; a matrix one row per line; NaN as
# nan (unit.R format_cells).
write_values <- function(oracle, fixture, variant, values) {
  if (is.matrix(values)) {
    lines <- apply(values, 1L, function(r) paste(fmt(r), collapse = " "))
    if (!nrow(values)) lines <- character(0)
  } else {
    lines <- fmt(as.numeric(values))
  }
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", lines), file.path(d, paste0(variant, ".csv")))
}

applies <- function(spec, meta) {
  kind <- if (is.null(spec$applies_to)) "any" else spec$applies_to
  if (kind == "directed" && !meta$directed) return(FALSE)
  if (kind == "undirected" && meta$directed) return(FALSE)
  if (isTRUE(spec$requires_weights) && !meta$weighted) return(FALSE)
  TRUE
}

read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

# Adjacency matrix with parallel edges added up and self-loops dropped.
counts_no_loops <- function(e, meta) {
  a <- matrix(0, meta$n, meta$n)
  for (k in seq_len(nrow(e))) {
    i <- e$from[k] + 1L
    j <- e$to[k] + 1L
    if (i == j) next
    a[i, j] <- a[i, j] + 1
    if (!meta$directed) a[j, i] <- a[j, i] + 1
  }
  a
}

# Both HITS vectors of a graph from one call, kept for the entry of the other vector: where the
# leading singular value is repeated, hub_score and authority_score called one after the other, even
# from the same seed, may return vectors of two different solutions (runner/hits_spectrum.py pair_check).
hits_both <- function(fx) {
  if (is.null(fx$hits)) fx$hits <- igraph::hits_scores(fx$g, weights = NA)
  fx$hits
}

igraph_values <- function(variant, spec, g, e, meta, w, fx) {
  n <- meta$n
  v0 <- 0:(n - 1)
  wt <- if (meta$weighted) igraph::E(g)$weight else NULL
  quiet <- function(expr) suppressWarnings(expr)
  # Built only if the entry reads it (a dense n x n matrix).
  delayedAssign("plain", counts_no_loops(e, meta))
  fraction <- function(key) {
    lam <- spectral_radius(plain)
    f <- spec$params[[paste0(key, "_fraction")]]
    if (lam > 0) f / lam else f
  }
  # The exponent as a fraction of the largest eigenvalue of the valued matrix.
  fraction_valued <- function(key) {
    lam <- spectral_radius(w)
    f <- spec$params[[paste0(key, "_fraction")]]
    if (lam > 0) f / lam else f
  }
  noloops <- igraph::simplify(g, remove.multiple = FALSE, remove.loops = TRUE)
  switch(variant,
    pagerank = igraph::page_rank(g, damping = 0.85, weights = NA)$vector,
    pagerank_weighted = igraph::page_rank(g, damping = 0.85, weights = wt)$vector,
    pagerank_personalized = igraph::page_rank(g, damping = 0.85, weights = NA,
                                              personalized = v0 %% 3 + 1)$vector,
    pagerank_undirected = igraph::page_rank(g, damping = 0.85, directed = FALSE,
                                            weights = NA)$vector,
    katz_igraph = igraph::alpha_centrality(noloops, alpha = fraction("alpha"), exo = 1,
                                           weights = NA),
    katz_exogenous = igraph::alpha_centrality(noloops, alpha = fraction("alpha"),
                                              exo = v0 %% 3 + 1, weights = NA),
    bonacich = quiet(igraph::power_centrality(g, exponent = fraction("exponent"))),
    bonacich_negative = quiet(igraph::power_centrality(g, exponent = fraction("exponent"))),
    bonacich_unit = quiet(igraph::power_centrality(g, exponent = 1)),
    bonacich_sna = quiet(igraph::power_centrality(igraph::simplify(g), exponent = 1)),
    bonacich_rescale = quiet(igraph::power_centrality(g, exponent = fraction("exponent"),
                                                      rescale = TRUE)),
    bonacich_weighted = quiet(igraph::power_centrality(g, exponent = fraction_valued("exponent"))),
    bonacich_weighted_negative = quiet(igraph::power_centrality(
      g, exponent = fraction_valued("exponent"))),
    bonacich_weighted_rescale = quiet(igraph::power_centrality(
      g, exponent = fraction_valued("exponent"), rescale = TRUE)),
    hits_authorities = quiet(hits_both(fx)$authority),
    hits_hubs = quiet(hits_both(fx)$hub),
    assortativity_degree = igraph::assortativity_degree(g, directed = TRUE),
    assortativity_degree_undirected = igraph::assortativity_degree(g, directed = FALSE),
    assortativity_nominal = igraph::assortativity_nominal(g, types = v0 %% 3 + 1,
                                                          directed = TRUE),
    assortativity_nominal_undirected = igraph::assortativity_nominal(
      g, types = v0 %% 3 + 1, directed = FALSE),
    assortativity_modularity = igraph::assortativity_nominal(
      g, types = v0 %% 3 + 1, directed = TRUE, normalized = FALSE),
    assortativity_values = igraph::assortativity(g, values = (7 * v0) %% 11, directed = TRUE),
    assortativity_values_in = igraph::assortativity(g, values = (7 * v0) %% 11,
                                                    values.in = (3 * v0) %% 5,
                                                    directed = TRUE),
    assortativity_covariance = igraph::assortativity(g, values = (7 * v0) %% 11,
                                                     directed = TRUE, normalized = FALSE),
    NULL
  )
}

sna_values <- function(variant, m, meta, w, e) {
  gmode <- if (meta$directed) "digraph" else "graph"
  # The exponent as a fraction of the largest eigenvalue of the valued matrix.
  fraction <- function(key) {
    lam <- spectral_radius(w)
    f <- manifest[[variant]]$params[[paste0(key, "_fraction")]]
    if (lam > 0) f / lam else f
  }
  switch(variant,
    bonacich_sna = sna::bonpow(m, gmode = gmode, diag = FALSE, exponent = 1),
    # the ties of the network counted, not marked: the matrix igraph's power_centrality reads
    bonacich_unit = sna::bonpow(counts_no_loops(e, meta), gmode = gmode, diag = FALSE, exponent = 1),
    bonacich_weighted = sna::bonpow(w, gmode = gmode, diag = FALSE,
                                    exponent = fraction("exponent")),
    bonacich_weighted_negative = sna::bonpow(w, gmode = gmode, diag = FALSE,
                                             exponent = fraction("exponent")),
    bonacich_weighted_rescale = sna::bonpow(w, gmode = gmode, diag = FALSE,
                                            exponent = fraction("exponent"), rescale = TRUE),
    NULL
  )
}

# Group E-I indices from homophily's group mixing matrix (an undirected
# network's ties folded into the upper triangle): I_g on the diagonal, E_g
# the rest of row g and, unless only sent arcs count, of column g.
ei_from_mixing <- function(m, out) {
  k <- nrow(m)
  vapply(seq_len(k), function(g) {
    i <- m[g, g]
    e <- sum(m[g, -g]) + if (out) 0 else sum(m[-g, g])
    if (e + i == 0) NaN else (e - i) / (e + i)
  }, 0)
}

# Group shares from the same matrix: member-side internal ties (the diagonal,
# which already counts both ends of an undirected tie; twice it in a
# digraph), external ties (the rest of row and column g, halved in an
# undirected network), the internal share and (size - 1) / (n - 1). A share
# with a zero denominator (a group without ties, or n = 1) is 0 / 0: no
# value, written nan, as the definition oracle writes it.
shares_from_mixing <- function(m, meta) {
  n <- meta$n
  rows <- lapply(seq_len(nrow(m)), function(g) {
    off <- sum(m[g, -g]) + sum(m[-g, g])
    i <- if (meta$directed) 2 * m[g, g] else m[g, g]
    e <- if (meta$directed) off else off / 2
    size <- sum((0:(n - 1)) %% 3 == g - 1)
    c(size, i, e, if (i + e == 0) NaN else i / (i + e), if (n >= 2) (size - 1) / (n - 1) else NaN)
  })
  do.call(rbind, rows)
}

homophily_values <- function(variant, g, meta) {
  if (!have_homophily) return(NULL)
  n <- meta$n
  v0 <- 0:(n - 1)
  mat <- function(m) as.matrix(m)
  quiet <- function(expr) suppressWarnings(expr)
  switch(variant,
    assortativity_degree = homophily::assort_degree(g),
    assortativity_nominal_undirected = homophily::assort_discrete(g, "group"),
    assortativity_values = homophily::assort_scalar(g, (7 * v0) %% 11),
    assortativity_values_in = homophily::assort_scalar(g, (7 * v0) %% 11, (3 * v0) %% 5),
    mixing_matrix = mat(homophily::as_mixing_matrix(g, dim1 = "group")),
    mixing_matrix_in = mat(homophily::as_mixing_matrix(g, dim1 = "group", direction = "in")),
    mixing_matrix_nodes = mat(homophily::as_mixing_matrix(g, dim1 = "name", dim2 = "group")),
    mixing_matrix_nodes_out = mat(homophily::as_mixing_matrix(g, dim1 = "name", dim2 = "group",
                                                              direction = "out")),
    mixing_matrix_nodes_in = mat(homophily::as_mixing_matrix(g, dim1 = "name", dim2 = "group",
                                                             direction = "in")),
    ei_index = quiet(homophily::ei_index(g, "group", scope = "global")),
    ei_index_group_homophily = quiet(homophily::ei_index(g, "group", scope = "group")),
    ei_index_group = ei_from_mixing(mat(homophily::as_mixing_matrix(g, dim1 = "group")), FALSE),
    ei_index_group_out = ei_from_mixing(mat(homophily::as_mixing_matrix(g, dim1 = "group")), TRUE),
    group_shares = shares_from_mixing(mat(homophily::as_mixing_matrix(g, dim1 = "group")), meta),
    ei_index_node_homophily = quiet(homophily::ei_index(g, "group", scope = "node")),
    NULL
  )
}

# The fixture with what the measures read: the igraph graph (g, nodes named and grouped), the
# edge table (e), the 0/1 matrix without its diagonal (m) and the valued matrix (w).
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  g <- igraph::make_empty_graph(n = meta$n, directed = meta$directed)
  if (nrow(e)) {
    g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    if (meta$weighted) igraph::E(g)$weight <- e$weight
  }
  if (meta$n > 0) {
    v0 <- 0:(meta$n - 1)
    igraph::V(g)$name <- paste0("n", seq_len(meta$n))
    igraph::V(g)$group <- v0 %% 3
  }
  fx <- list2env(list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
                       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
                       meta = meta, g = g, e = e), parent = environment())
  # The n x n matrices (8 n^2 bytes each) are built on first use, only by the entries that read
  # them (sna, and the igraph entries scaled by a spectral radius), never by the others.
  delayedAssign("m", {
    m <- matrix(0, meta$n, meta$n)
    if (nrow(e)) {
      m[cbind(e$from + 1L, e$to + 1L)] <- 1
      if (!meta$directed) m[cbind(e$to + 1L, e$from + 1L)] <- 1
    }
    diag(m) <- 0
    m
  }, eval.env = fx, assign.env = fx)
  # The valued matrix: parallel edge weights added, the diagonal dropped; an
  # undirected edge fills both triangles.
  delayedAssign("w", {
    w <- matrix(0, meta$n, meta$n)
    for (k in seq_len(nrow(e))) {
      i <- e$from[k] + 1L
      j <- e$to[k] + 1L
      if (i == j) next
      x <- if (meta$weighted) e$weight[k] else 1
      w[i, j] <- w[i, j] + x
      if (!meta$directed) w[j, i] <- w[j, i] + x
    }
    w
  }, eval.env = fx, assign.env = fx)
  fx
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")), function(variant, spec, fx) {
  if (fx$n == 0) return(decline("no nodes"))
  set.seed(1)    # igraph's iterative solvers start from R's random numbers
  igraph_values(variant, spec, fx$g, fx$e, fx$meta, fx$w, fx)    # an error is reported by run_oracle
})
run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")), function(variant, spec, fx) {
  if (fx$n == 0) return(decline("no nodes"))
  sna_values(variant, fx$m, fx$meta, fx$w, fx$e)
})
if (have_homophily) {
  run_oracle("homophily", sprintf("homophily %s", utils::packageVersion("homophily")),
             function(variant, spec, fx)
               if (fx$n == 0) decline("no nodes") else homophily_values(variant, fx$g, fx$meta))
}
