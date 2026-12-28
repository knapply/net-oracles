#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006) and sna (Butts 2008).
#
#   Rscript oracles/r_core.R
#
# Requires the igraph, sna, and yaml packages. Run from the repository root.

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
manifest <- yaml::read_yaml(file.path(root, "manifest", "core.yaml"))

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

# The fixture, with the igraph graph (g) and the 0/1 adjacency matrix sna reads (m).
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- jsonlite_free_read(file.path(d, "meta.json"))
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
  # The number of parallel edges of each pair, a loop once: sna's degree adds up the cells.
  delayedAssign("counts", {
    counts <- matrix(0, meta$n, meta$n)
    for (k in seq_len(nrow(e))) {
      i <- e$from[k] + 1L
      j <- e$to[k] + 1L
      counts[i, j] <- counts[i, j] + 1
      if (!meta$directed && i != j) counts[j, i] <- counts[j, i] + 1
    }
    counts
  }, eval.env = fx, assign.env = fx)
  fx
}

# meta.json is flat and simple; parse it without a JSON dependency.
jsonlite_free_read <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

# The network whose ties are strengths, without those of strength 0: a length 1 / 0 is infinite, so no shortest
# path takes the tie, but igraph counts a path of infinite length as one (betweenness) and its end as reached
# (closeness).
strong_ties <- function(g) igraph::delete_edges(g, which(igraph::E(g)$weight == 0))

igraph_values <- function(variant, g, meta) {
  directed <- meta$directed
  switch(variant,
    degree_all = igraph::degree(g, mode = "all", loops = TRUE),
    degree_all_noloops = igraph::degree(g, mode = "all", loops = FALSE),
    degree_out = igraph::degree(g, mode = "out", loops = TRUE),
    degree_in = igraph::degree(g, mode = "in", loops = TRUE),
    strength_all = igraph::strength(g, mode = "all", loops = TRUE,
                                    weights = igraph::E(g)$weight),
    betweenness = igraph::betweenness(g, directed = directed, weights = NA,
                                      normalized = FALSE),
    betweenness_normalized = igraph::betweenness(g, directed = directed, weights = NA,
                                                 normalized = TRUE),
    betweenness_weighted = igraph::betweenness(g, directed = directed,
                                               weights = igraph::E(g)$weight,
                                               normalized = FALSE),
    betweenness_weighted_strength = {
      s <- strong_ties(g)
      igraph::betweenness(s, directed = directed, weights = 1 / igraph::E(s)$weight, normalized = FALSE)
    },
    triad_census = suppressWarnings(igraph::triad_census(g)),
    NULL
  )
}

sna_values <- function(variant, m, counts, meta) {
  gmode <- if (meta$directed) "digraph" else "graph"
  switch(variant,
    degree_all = sna::degree(counts, gmode = gmode,
                             cmode = if (meta$directed) "freeman" else "indegree"),
    degree_all_noloops = sna::degree(counts, gmode = gmode, diag = FALSE,
                                     cmode = if (meta$directed) "freeman" else "indegree"),
    degree_out = sna::degree(counts, gmode = gmode, cmode = "outdegree"),
    degree_in = sna::degree(counts, gmode = gmode, cmode = "indegree"),
    betweenness = sna::betweenness(m, gmode = gmode,
                                   cmode = if (meta$directed) "directed" else "undirected"),
    triad_census = if (meta$directed) drop(sna::triad.census(m, mode = "digraph")) else NULL,
    NULL
  )
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")),
           function(variant, spec, fx) {
             set.seed(1)    # igraph's iterative solvers start from R's random numbers
             igraph_values(variant, fx$g, fx$meta)
           })
run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")),
           function(variant, spec, fx) if (fx$n > 0) sna_values(variant, fx$m, fx$counts, fx$meta) else
             decline("no nodes"))
