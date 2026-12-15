#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006) for bicomponents, edge
# connectivity, Girvan-Newman, leading eigenvector, and greedy modularity
# partitions, compactness, and the small-world inputs
# (manifest/groups.yaml).
#
#   Rscript oracles/r_groups.R
#
# Requires the igraph and yaml packages. Run from the repository root.
# Undefined values (NaN or NA) are written as -1, as the candidate adapter does.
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
# routines that refuse multigraphs. Loops are dropped too; they would count
# toward degree and modularity in the candidate, so fixtures with loops are
# listed as undefined for this oracle in the manifest.
collapse_weights <- function(g, weighted) {
  igraph::E(g)$weight <- if (weighted) igraph::E(g)$weight else 1
  igraph::simplify(g, remove.loops = TRUE, edge.attr.comb = list(weight = "sum"))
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

mean_reciprocal <- function(g, weights) {
  n <- igraph::vcount(g)
  if (n < 2) return(NaN)
  d <- igraph::distances(g, mode = "out", weights = weights)
  mean((1 / d)[row(d) != col(d)])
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
    girvan_newman = {
      if (igraph::ecount(su) == 0) return(NaN)
      cl <- igraph::cluster_edge_betweenness(su, weights = NA, directed = FALSE)
      max(cl$modularity)
    },
    leading_eigen = {
      # Without weights the weight attribute is removed, so that no igraph
      # routine can pick it up.
      gl <- if (isTRUE(e$weighted)) g else unweighted(g)
      w <- if (isTRUE(e$weighted)) igraph::E(g)$weight else NULL
      # ARPACK starts from a random vector and on a large network may not converge
      # from some of them (error: "ARPACK did not converge"). Retry from fixed
      # seeds, so that a failure of one start does not leave the value unwritten.
      cl <- NULL
      for (attempt in 1:20) {
        set.seed(attempt)
        cl <- tryCatch(suppressWarnings(igraph::cluster_leading_eigen(gl, weights = w)),
                       error = function(err) NULL)
        if (!is.null(cl)) break
      }
      if (is.null(cl)) return(NULL)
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
    compactness = mean_reciprocal(g, if (isTRUE(e$weighted)) igraph::E(g)$weight else NA),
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
stats_core_periphery <- function(spec, g, meta) {
  e <- spec$params
  if (!identical(e$fn, "core_periphery")) return(NULL)
  n <- meta$n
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
  if (n < 2 || length(x) < 2 || stats::var(x) == 0) return(NaN)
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
    if (length(y) < 2 || stats::var(y) == 0 || stats::var(d) == 0) next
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
    } else if (stats::var(x) > 0 && stats::var(y) > 0) {
      best <- max(best, stats::cor(x, y))
    }
  }
  if (is.infinite(best)) NaN else best
}

stats_values <- function(spec, g, meta) {
  switch(spec$params$fn,
    core_periphery = stats_core_periphery(spec, g, meta),
    factions_errors = stats_factions(spec, g, meta),
    factions_correlation = stats_factions(spec, g, meta),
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
