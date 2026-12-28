#!/usr/bin/env Rscript
# Golden values from sna (Butts 2008) for flow betweenness (Freeman,
# Borgatti, and White 1991), and from keyplayer (An and Liu 2016) for the
# fragmentation centrality of single nodes (Borgatti 2006)
# (manifest/resilience.yaml).
#
#   Rscript oracles/r_resilience.R
#
# Requires the sna and yaml packages; keyplayer is used when installed.
# Run from the repository root. Undefined values (NaN or NA) are written
# nan.

suppressPackageStartupMessages(library(sna))
has_keyplayer <- requireNamespace("keyplayer", quietly = TRUE)

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
source(file.path(root, "oracles", "r_lib", "pair.R"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "resilience.yaml"))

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

# Whether the manifest declares the oracle undefined on this fixture.
undefined <- function(ospec, name, meta) {
  tags <- c(meta$tags, if (meta$directed) "directed" else "undirected")
  name %in% unlist(ospec$undefined_on) || any(tags %in% unlist(ospec$undefined_when))
}

read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  tags <- sub('.*"tags": *\\[([^]]*)\\].*', "\\1", txt)
  tags <- gsub('[" ]', "", strsplit(tags, ",")[[1]])
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true",
       tags = tags[nzchar(tags)])
}

# Total maximum flow over ordered pairs of distinct nodes (unordered pairs in
# a graph), from sna's maxflow.
total_maxflow <- function(m, meta) {
  f <- sna::maxflow(m)
  diag(f) <- 0
  if (meta$directed) sum(f) else sum(f) / 2
}

# Borgatti's fragmentation F = 1 - (reachable ordered pairs) / (n (n - 1))
# as one less the density (sna's gden) of sna's reachability matrix (a graph's matrix is symmetric);
# without directions, one less Krackhardt's connectedness as sna gives it. NA below two nodes.
reach_fragmentation <- function(m) {
  n <- nrow(m)
  if (n < 2) return(NA_real_)
  1 - sna::gden(sna::reachability(m), diag = FALSE)
}

# m is the 0/1 matrix, mc holds the number of parallel ties of each pair and mw their summed weight:
# flows run through parallel ties side by side, and sna reads the cells as capacities.
sna_values <- function(variant, m, mc, mw, meta) {
  gmode <- if (meta$directed) "digraph" else "graph"
  switch(variant,
    flow_betweenness = sna::flowbet(mc, gmode = gmode, cmode = "rawflow", ignore.eval = FALSE),
    flow_betweenness_normalized = sna::flowbet(mc, gmode = gmode, cmode = "normflow",
                                               ignore.eval = FALSE),
    flow_betweenness_fractional = sna::flowbet(mc, gmode = gmode, cmode = "fracflow",
                                               ignore.eval = FALSE),
    flow_betweenness_capacity = sna::flowbet(mw, gmode = gmode, cmode = "rawflow",
                                             ignore.eval = FALSE),
    flow_betweenness_all_pairs = {
      raw <- sna::flowbet(mc, gmode = gmode, cmode = "rawflow", ignore.eval = FALSE)
      total <- total_maxflow(mc, meta)
      raw / total    # NaN (0 / 0) when no pair has a flow
    },
    flow_betweenness_max = {
      raw <- sna::flowbet(mc, gmode = gmode, cmode = "rawflow", ignore.eval = FALSE)
      raw / max(raw)    # NaN (0 / 0) when every value is 0
    },
    kpp_fragmentation_single = vapply(seq_len(meta$n), function(v)
      reach_fragmentation(m[-v, -v, drop = FALSE]), numeric(1)),
    kpp_fragmentation_single_all = vapply(seq_len(meta$n), function(v)
      if (meta$n < 3) NA_real_ else 1 - sna::connectedness(m[-v, -v, drop = FALSE]), numeric(1)),
    kpp_fragmentation_optimum_k2 = {
      b <- best_set(meta$n, 2L, function(s) reach_fragmentation(m[-s, -s, drop = FALSE]))
      if (is.null(b) || !is.finite(b)) NA_real_ else b
    },
    NULL
  )
}

# Borgatti's distance-weighted reach DR(S) = (|S| + sum_{j not in S} 1/d(S, j)) / n
# from keyplayer's M-reach closeness, which divides the sum by n - |S|.
reach_from_keyplayer <- function(score, size, n) (size + (n - size) * score) / n

# On valued ties (binary = FALSE) keyplayer multiplies every reciprocal distance by the smallest tie
# value of the network, which puts its scores in [0, 1] (finding F012: its reach is that multiple of
# the shortest-path value on 595 of 595 random networks). The two measures here undo that factor.
smallest_tie <- function(m) if (any(m > 0)) min(m[m > 0]) else NaN

# The best score over every set of k nodes (the tool's measure of each set). When no
# set has a finite score, the tool's own value of the first set is returned (NaN where
# nothing is left to score, written nan), not the -Inf this search starts from.
best_set <- function(n, k, score) {
  if (n < k) return(decline("fewer nodes than the set asked for"))
  # 82,160 sets of three on the largest corpus graph with a value (80 nodes); on 2,928 nodes their
  # matrix cannot be made. Past the limit the script would never come to the entries after this one.
  if (choose(n, k) > 1e5) return(decline("more than 100000 sets to score"))
  best <- -Inf
  first <- NULL
  sets <- matrix(utils::combn(n, k), nrow = k)
  for (j in seq_len(ncol(sets))) {
    s <- score(sets[, j])
    if (is.null(first)) first <- s
    if (is.finite(s) && s > best) best <- s
  }
  if (is.finite(best) || is.null(first)) best else first
}

# One node at a time: a vector of nodes would score them as one set.
keyplayer_values <- function(variant, spec, m, ml) {
  e <- spec$params
  n <- nrow(m)
  each <- function(f) vapply(seq_len(n), f, numeric(1))
  switch(variant,
    kpp_distance_fragmentation_single =
      each(function(v) keyplayer::fragment(m, v, binary = TRUE)),
    kpp_distance_fragmentation_single_weighted =
      each(function(v) 1 - (1 - keyplayer::fragment(ml, v, binary = FALSE)) / smallest_tie(ml)),
    kpp_distance_reach_single =
      each(function(v) reach_from_keyplayer(
        keyplayer::mreach.closeness(m, v, M = Inf, binary = TRUE, cmode = "outdegree"), 1, n)),
    kpp_distance_reach_single_in =
      each(function(v) reach_from_keyplayer(
        keyplayer::mreach.closeness(m, v, M = Inf, binary = TRUE, cmode = "indegree"), 1, n)),
    kpp_distance_reach_single_weighted =
      each(function(v) reach_from_keyplayer(
        keyplayer::mreach.closeness(ml, v, M = Inf, binary = FALSE, cmode = "outdegree") / smallest_tie(ml), 1, n)),
    kpp_m_reach_single =
      each(function(v) keyplayer::mreach.degree(m, v, M = e$m, binary = TRUE,
                                                cmode = "outdegree")),
    kpp_distance_fragmentation_optimum_k2 =
      best_set(n, e$k, function(s) keyplayer::fragment(m, s, binary = TRUE)),
    kpp_distance_reach_optimum_k2 =
      best_set(n, e$k, function(s) reach_from_keyplayer(
        keyplayer::kpcent(m, s, type = "mreach.closeness", M = Inf, method = "min",
                          binary = TRUE, cmode = "outdegree"), length(s), n)),
    kpp_m_reach_optimum_k3 =
      best_set(n, e$k, function(s) keyplayer::kpcent(
        m, s, type = "mreach.degree", M = e$m, method = "min", binary = TRUE,
        cmode = "outdegree")),
    NULL
  )
}

# The matrix of edge lengths, 0 without an edge: of parallel edges the shortest, as on every shortest path.
length_matrix <- function(n, from, to, len, directed) {
  if (!directed) {
    ends <- from
    from <- c(from, to)
    to <- c(to, ends)
    len <- c(len, len)
  }
  far <- order(len, decreasing = TRUE)      # the shortest is written last
  out <- matrix(0, n, n)
  out[cbind(from, to)[far, , drop = FALSE]] <- len[far]
  out
}

# The matrix of the summed values of each pair's parallel edges.
summed_matrix <- function(n, from, to, value, directed) {
  out <- matrix(0, n, n)
  for (k in seq_along(from)) {
    out[from[k], to[k]] <- out[from[k], to[k]] + value[k]
    if (!directed) out[to[k], from[k]] <- out[to[k], from[k]] + value[k]
  }
  out
}

# The fixture with the 0/1 matrix (m), the matrix of the numbers of parallel edges (mc), of their summed
# weights (mw) and of lengths (ml), all without loops.
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  all_edges <- e
  e <- e[e$from != e$to, , drop = FALSE]    # the measures read the network without loops
  m <- matrix(0, meta$n, meta$n)
  mc <- m
  mw <- m
  ml <- m
  if (nrow(e)) {
    m[cbind(e$from + 1L, e$to + 1L)] <- 1
    if (!meta$directed) m[cbind(e$to + 1L, e$from + 1L)] <- 1
    mc <- summed_matrix(meta$n, e$from + 1L, e$to + 1L, rep(1, nrow(e)), meta$directed)
    if (meta$weighted) {
      mw <- summed_matrix(meta$n, e$from + 1L, e$to + 1L, e$weight, meta$directed)
      ml <- length_matrix(meta$n, e$from + 1L, e$to + 1L, e$weight, meta$directed)
    }
  }
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = all_edges$from, to = all_edges$to,
       weight = if (meta$weighted) all_edges$weight else rep(1, nrow(all_edges)),
       meta = meta, m = m, mc = mc, mw = mw, ml = ml)
}

run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")), function(variant, spec, fx) {
  if (!undefined(spec$oracles$sna, fx$name, fx$meta)) sna_values(variant, fx$m, fx$mc, fx$mw, fx$meta)
})
if (has_keyplayer) {
  run_oracle("keyplayer", sprintf("keyplayer %s", utils::packageVersion("keyplayer")),
             function(variant, spec, fx) {
               if (!undefined(spec$oracles$keyplayer, fx$name, fx$meta)) keyplayer_values(variant, spec, fx$m, fx$ml)
             })
} else {
  cat("keyplayer is not installed; its golden files were not written.\n")
}
