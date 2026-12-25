#!/usr/bin/env Rscript
# Golden values for brokerage and positions from igraph (Csardi and Nepusz
# 2006) and sna (Butts 2008), and CONCOR blocks from concorR (Suda, Traxler
# and others), run as a black box.
#
#   Rscript oracles/r_positions.R
#
# Requires the igraph, sna, concorR and yaml packages. Run from the repository root.
#
# Golden-file conventions (see the candidate's adapter): an
# undefined value (NaN) is nan, brokerage writes six counts per
# node, and structural equivalence writes one matrix row per line. The
# fixtures have no group attribute, so brokerage uses node index modulo 3
# (`groups: mod3` in the manifest), 0-based as in the candidate.

suppressPackageStartupMessages({
  library(igraph)
  library(sna)
})

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "positions.yaml"))

fmt <- format_cells                  # unit.R: reference format 2, no in-band markers

# `values` is a numeric vector (one value per line, NaN as nan) or a matrix
# (one row per line).
write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  lines <- if (is.matrix(values)) {
    apply(values, 1, function(r) paste(fmt(r), collapse = " "))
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

# meta.json is flat and simple; parse it without a JSON dependency.
read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

groups_for <- function(rule, n) {
  if (identical(rule, "mod3")) return((seq_len(n) - 1L) %% 3L)
  stop("unknown grouping rule ", rule)
}

igraph_values <- function(spec, g) {
  e <- spec$params
  if (e$fn != "constraint") return(NULL)
  if (isTRUE(e$weighted)) {
    return(igraph::constraint(g, weights = igraph::E(g)$weight))
  }
  if ("weight" %in% igraph::edge_attr_names(g)) g <- igraph::delete_edge_attr(g, "weight")
  igraph::constraint(g)
}

# `binary` is the 0/1 adjacency matrix (parallel edges collapsed, loops on
# the diagonal); `valued` holds total edge weights.
sna_values <- function(spec, binary, valued, meta) {
  e <- spec$params
  switch(e$fn,
    brokerage = {
      br <- sna::brokerage(binary, cl = groups_for(e$groups, meta$n))$raw.nli
      unname(br[, c("w_I", "w_O", "b_IO", "b_OI", "b_O", "t"), drop = FALSE])
    },
    structural_equivalence = {
      # sna::sedist() cannot handle a single node.
      if (meta$n < 2) return(decline("fewer than two nodes"))
      m <- if (isTRUE(e$weighted)) valued else binary
      unname(as.matrix(sna::sedist(m, method = e$method)))
    },
    NULL
  )
}

# R's own correlation of the profiles. The own cells are missing (NA), so that the pairs of values cor()
# keeps for nodes i and j are those of the rows and columns k != i, j. A profile that does not vary has
# no correlation: NaN under `undefined: missing`, and no value at all for the entry that puts 0 there.
stats_values <- function(spec, binary, meta) {
  e <- spec$params
  if (!identical(e$fn, "structural_equivalence") || !identical(e$method, "correlation")) {
    return(NULL)
  }
  if (meta$n < 1) return(decline("no nodes"))
  m <- binary
  diag(m) <- NA
  r <- unname(suppressWarnings(stats::cor(rbind(t(m), m), use = "pairwise.complete.obs")))
  if (!identical(e$undefined, "missing") && anyNA(r)) return(decline("a profile that does not vary: a correlation of 0 / 0"))
  r[is.na(r)] <- NaN
  r
}

# CONCOR blocks from concorR: one block label per node. The 0/1 matrix goes in
# without loops (the entries ignore them) under concorR's documented defaults
# (self_ties = FALSE, cutoff = 0.9999999, max_iter = 50); `nsplit` is the
# entry's depth. The same call serves concor and concor_depth2 (the candidate's
# rule, where concorR is one side on the fixtures) and concor_missing and
# concor_missing_depth2 (concorR's own rule written as a definition). concorR
# warns when a later split repeats an earlier one (no block can be split
# further) and returns that split: the warning is not an error here. A result
# that leaves a node without a block (F160) is an error: nothing is written.
concorr_values <- function(spec, name, binary, meta) {
  e <- spec$params
  kind <- if (identical(e$fn, "oracle_only")) e$kind else e$fn
  if (!identical(kind, "concor") || isTRUE(e$weighted)) return(NULL)
  # declared without an answer (the manifest says why): concorR stops with an
  # error, or returns a split that rounding made
  o <- spec$oracles$concorr
  if (name %in% unlist(o$undefined_on)) return(NULL)
  if (!is.null(o$only_on) && !(name %in% unlist(o$only_on))) return(NULL)
  m <- binary
  diag(m) <- 0
  nm <- paste0("v", seq_len(meta$n) - 1L)
  dimnames(m) <- list(nm, nm)
  r <- suppressWarnings(concorR::concor(list(m), nsplit = e$depth))
  if (nrow(r) != meta$n || anyNA(r$vertex) || !setequal(as.character(r$vertex), nm)) {
    stop("concorR returned no block for some node")
  }
  as.numeric(r$block[match(nm, as.character(r$vertex))])
}

# The fixture with the igraph graph (g) and the 0/1 and summed-weight matrices sna reads.
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  n <- meta$n
  g <- igraph::make_empty_graph(n = n, directed = meta$directed)
  if (nrow(e)) {
    g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    if (meta$weighted) igraph::E(g)$weight <- e$weight
  }
  binary <- matrix(0, n, n)
  valued <- matrix(0, n, n)
  if (nrow(e)) {
    i <- e$from + 1L
    j <- e$to + 1L
    w <- if (meta$weighted) e$weight else rep(1, nrow(e))
    binary[cbind(i, j)] <- 1
    if (!meta$directed) binary[cbind(j, i)] <- 1
    for (k in seq_along(i)) {
      valued[i[k], j[k]] <- valued[i[k], j[k]] + w[k]
      if (!meta$directed && i[k] != j[k]) valued[j[k], i[k]] <- valued[j[k], i[k]] + w[k]
    }
  }
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
       meta = meta, g = g, binary = binary, valued = valued)
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")),
           function(variant, spec, fx) {
             set.seed(1)    # igraph's iterative solvers start from R's random numbers
             igraph_values(spec, fx$g)
           })
run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")),
           function(variant, spec, fx) sna_values(spec, fx$binary, fx$valued, fx$meta))
run_oracle("stats", sprintf("R %s stats::cmdscale stats::glm.fit stats::cor", getRversion()),
           function(variant, spec, fx) stats_values(spec, fx$binary, fx$meta))
if (requireNamespace("concorR", quietly = TRUE)) {
  run_oracle("concorr", sprintf("concorR %s", utils::packageVersion("concorR")),
             function(variant, spec, fx) concorr_values(spec, fx$name, fx$binary, fx$meta))
} else {
  message("concorR is not installed: its golden files are left as they are")
}
