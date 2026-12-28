#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006) and sna (Butts 2008)
# for density, components, closeness, harmonic centrality, eigenvector
# centrality, and centralization (manifest/topography.yaml).
#
#   Rscript oracles/r_topography.R
#
# Requires the igraph, sna, and yaml packages. Run from the repository root.
# Undefined values (NaN or NA) are written as -1, as every oracle script of the area does.

suppressPackageStartupMessages({
  library(igraph)
  library(sna)
})

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
source(file.path(root, "oracles", "r_lib", "declared.R"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "topography.yaml"))

write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", format_cells(values)),
             file.path(d, paste0(variant, ".csv")))
}

applies <- function(spec, meta) {
  kind <- if (is.null(spec$applies_to)) "any" else spec$applies_to
  if (kind == "directed" && !meta$directed) return(FALSE)
  if (kind == "undirected" && meta$directed) return(FALSE)
  if (isTRUE(spec$requires_weights) && !meta$weighted) return(FALSE)
  TRUE
}

# meta.json is flat and simple; parse it without a JSON dependency.
read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

# Share of ordered pairs of distinct nodes in different components: weak
# components (no path either way) or strong ones (not mutually reachable).
fragmentation <- function(g, mode) {
  n <- igraph::vcount(g)
  if (n < 2) return(NA_real_)
  size <- igraph::components(g, mode = mode)$csize
  1 - sum(size * (size - 1)) / (n * (n - 1))
}

# The network whose ties are strengths, without those of strength 0: a length 1 / 0 is infinite, so no shortest
# path takes the tie, but igraph counts a path of infinite length as one (betweenness) and its end as reached
# (closeness).
strong_ties <- function(g) igraph::delete_edges(g, which(igraph::E(g)$weight == 0))

igraph_values <- function(variant, g, meta) {
  w <- if (meta$weighted) igraph::E(g)$weight else NULL
  quiet <- function(expr) suppressWarnings(expr)
  switch(variant,
    density = igraph::edge_density(g, loops = FALSE),
    density_loops = igraph::edge_density(g, loops = TRUE),
    components_weak = igraph::components(g, mode = "weak")$membership,
    components_strong = igraph::components(g, mode = "strong")$membership,
    fragmentation = fragmentation(g, "weak"),
    fragmentation_strong = fragmentation(g, "strong"),
    closeness = igraph::closeness(g, mode = "out", weights = NA, normalized = FALSE),
    closeness_normalized = igraph::closeness(g, mode = "out", weights = NA, normalized = TRUE),
    closeness_in = igraph::closeness(g, mode = "in", weights = NA, normalized = TRUE),
    closeness_all = igraph::closeness(g, mode = "all", weights = NA, normalized = TRUE),
    closeness_weighted = igraph::closeness(g, mode = "out", weights = w, normalized = TRUE),
    closeness_weighted_strength = {
      s <- strong_ties(g)
      igraph::closeness(s, mode = "out", weights = 1 / igraph::E(s)$weight, normalized = TRUE)
    },
    harmonic = igraph::harmonic_centrality(g, mode = "out", weights = NA, normalized = FALSE),
    harmonic_normalized = igraph::harmonic_centrality(g, mode = "out", weights = NA,
                                                      normalized = TRUE),
    harmonic_in = igraph::harmonic_centrality(g, mode = "in", weights = NA, normalized = FALSE),
    harmonic_weighted = igraph::harmonic_centrality(g, mode = "out", weights = w,
                                                    normalized = FALSE),
    eigenvector = quiet(igraph::eigen_centrality(g, directed = TRUE, weights = NA)$vector),
    eigenvector_weighted = quiet(igraph::eigen_centrality(g, directed = TRUE,
                                                          weights = w)$vector),
    eigenvector_undirected = quiet(igraph::eigen_centrality(g, directed = FALSE,
                                                            weights = NA)$vector),
    centralization_degree = igraph::centr_degree(g, mode = "all", loops = TRUE,
                                                 normalized = TRUE)$centralization,
    centralization_degree_in = igraph::centr_degree(g, mode = "in", loops = TRUE,
                                                    normalized = TRUE)$centralization,
    centralization_betweenness = igraph::centr_betw(g, directed = TRUE,
                                                    normalized = TRUE)$centralization,
    centralization_closeness = quiet(igraph::centr_clo(g, mode = "out",
                                                       normalized = TRUE)$centralization),
    NULL
  )
}

ucinet_closeness <- function(m, meta, out) {
  n <- meta$n
  if (n < 2) return(decline("fewer than two nodes"))
  if (!out) m <- t(m)
  d <- sna::geodist(m)$gdist
  # sna's own replacement of an unreachable distance, and its closeness on those distances
  d <- sna::geodist(m, inf.replace = max(d[is.finite(d)]) + 1)
  sna::closeness(m, gmode = "digraph", cmode = "directed", geodist.precomp = d)
}

# The number of parallel ties of each pair, a self-tie once.
tie_counts <- function(fx) {
  counts <- matrix(0, fx$n, fx$n)
  for (i in seq_along(fx$from)) {
    a <- fx$from[i] + 1L
    b <- fx$to[i] + 1L
    counts[a, b] <- counts[a, b] + 1
    if (!fx$directed && a != b) counts[b, a] <- counts[b, a] + 1
  }
  counts
}

# Freeman's index over the largest value a network with a tie from every node to itself allowed can
# have: diag = TRUE of sna's degree, for the scores and for its maximum. The matrix holds the number
# of ties of each pair, self-ties on the diagonal, which sna adds up.
sna_degree_in_loops <- function(fx) {
  sna::centralization(tie_counts(fx), sna::degree, mode = "digraph", diag = TRUE, cmode = "indegree")
}

sna_values <- function(variant, m, meta) {
  gmode <- if (meta$directed) "digraph" else "graph"
  path_mode <- if (meta$directed) "directed" else "undirected"
  switch(variant,
    density_simple = sna::gden(m, mode = gmode, diag = FALSE),
    # one less the share of the pairs that Krackhardt's connectedness finds joined, directions ignored; one less
    # the density of the pairs that sna finds able to reach each other both ways
    fragmentation = if (meta$n < 2) NA_real_ else 1 - sna::connectedness(m),
    fragmentation_strong = 1 - sna::gden(sna::symmetrize(sna::reachability(m), rule = "strong"), diag = FALSE),
    degree_sna = sna::degree(m, gmode = gmode,
                             cmode = if (meta$directed) "freeman" else "indegree"),
    betweenness_networkx = sna::betweenness(m, gmode = gmode, cmode = path_mode),
    closeness_sna = sna::closeness(m, gmode = gmode, cmode = path_mode),
    harmonic_normalized = sna::closeness(m, gmode = gmode,
                                         cmode = if (meta$directed) "suminvdir" else "suminvundir"),
    eigenvector_sna = {
      if (meta$directed) {
        v <- suppressWarnings(sna::evcent(m, gmode = "digraph", diag = FALSE))
      } else {
        v <- sna::evcent(m, gmode = "graph", diag = FALSE, use.eigen = TRUE)
      }
      v <- Re(v)
      # sna returns NA where the leading eigenvector is undefined.
      if (anyNA(v) || all(v == 0)) return(decline("sna gives NA or zeros: no leading eigenvector"))
      if (sum(v) < 0) v <- -v
      v / sqrt(sum(v^2))
    },
    centralization_degree_sna = sna::centralization(
      m, sna::degree, mode = gmode, cmode = if (meta$directed) "freeman" else "indegree"),
    centralization_betweenness = sna::centralization(m, sna::betweenness, mode = gmode,
                                                     cmode = path_mode),
    centralization_closeness_sna = sna::centralization(m, sna::closeness, mode = gmode,
                                                       cmode = path_mode),
    # UCINET's convention through sna's own function: the out-degree in a digraph.
    centralization_degree_ucinet = sna::centralization(
      m, sna::degree, mode = gmode, cmode = if (meta$directed) "outdegree" else "indegree"),
    # UCINET's closeness: an unreachable distance counts as the longest
    # finite distance of sna's geodist plus 1.
    closeness_ucinet = ucinet_closeness(m, meta, out = TRUE),
    closeness_ucinet_in = ucinet_closeness(m, meta, out = FALSE),
    eigenvector_ucinet = {
      s <- pmax(m, t(m))
      diag(s) <- 0
      v <- Re(sna::evcent(s, gmode = "graph", diag = FALSE, use.eigen = TRUE))
      if (anyNA(v) || all(v == 0)) return(decline("sna gives NA or zeros: no leading eigenvector"))
      if (sum(v) < 0) v <- -v
      v / sqrt(sum(v^2))
    },
    NULL
  )
}

# The fixture, with the igraph graph (g) and the 0/1 adjacency matrix sna reads (m).
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  g <- igraph::make_empty_graph(n = meta$n, directed = meta$directed)
  if (nrow(e)) {
    g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    if (meta$weighted) igraph::E(g)$weight <- e$weight
  }
  fx <- list2env(list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
                       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
                       meta = meta, g = g), parent = environment())
  # The 0/1 matrix (8 n^2 bytes) is built on first use (by sna), never for an igraph entry.
  delayedAssign("m", {
    m <- matrix(0, meta$n, meta$n)
    if (nrow(e)) {
      m[cbind(e$from + 1L, e$to + 1L)] <- 1
      if (!meta$directed) m[cbind(e$to + 1L, e$from + 1L)] <- 1
    }
    m
  }, eval.env = fx, assign.env = fx)
  fx
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")),
           function(variant, spec, fx) {
             set.seed(1)    # igraph's iterative solvers start from R's random numbers
             igraph_values(variant, fx$g, fx$meta)
           })
run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")),
           function(variant, spec, fx) {
             if (fx$n == 0) return(decline("no nodes"))
             if (variant == "centralization_degree_in") return(sna_degree_in_loops(fx))
             if (variant == "density")       # the cells hold the parallel ties, which gden adds up
               return(sna::gden(tie_counts(fx), mode = if (fx$directed) "digraph" else "graph", diag = FALSE))
             sna_values(variant, fx$m, fx$meta)
           })
