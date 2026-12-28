#!/usr/bin/env Rscript
# oracle-entries: manynet
# Golden values from manynet (Hollway 2024; the measures formerly in
# migraph): Burt's structural-hole measures as manynet computes them.
#
#   Rscript oracles/r_manynet.R
#
# Function names changed across manynet versions (node_effsize ->
# node_by_effsize, ...), so each measure takes the first name the
# installed manynet (or migraph) exports. Requires manynet (or migraph),
# igraph, and yaml; exits with status 3 without either.

pkg <- if (requireNamespace("manynet", quietly = TRUE)) "manynet" else
  if (requireNamespace("migraph", quietly = TRUE)) "migraph" else NULL
if (is.null(pkg)) {
  cat("manynet is not installed; no manynet golden files written.\n")
  quit(status = 3)   # the tool is not installed: run_oracles.py reports the script as skipped
}

# ---- shared plumbing (the same in every r_<tool>.R; R scripts stay
# self-contained, see README.md) -------------------------------

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "oracles", "r_lib", "declared.R"))   # declared_skip: the real small networks
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))

# Every manifest entry, and the area (manifest file) each comes from.
manifest <- list()
area_of <- character()
for (f in sort(list.files(file.path(root, "manifest"), "\\.yaml$",
                          full.names = TRUE))) {
  y <- yaml::read_yaml(f)
  for (k in names(y)) {
    manifest[[k]] <- y[[k]]
    area_of[[k]] <- sub("\\.yaml$", "", basename(f))
  }
}

# Cells as runner/cells.py reads them (reference format 2): a number at 17
# significant digits, or nan (R's NaN and NA alike: which of the two a
# computation gives is not fixed in R), inf or -inf. No area writes an in-band
# marker; an empty vector is an empty line (an empty group).
NO_VALUE <- "NA"
format_row <- function(x, area) {
  # NO_VALUE ("NA", a string, never a number) is no value: written NA
  if (is.character(x)) {
    if (!all(x == NO_VALUE)) stop("a character cell other than NO_VALUE: ", x[x != NO_VALUE][1])
    return(paste(x, collapse = " "))
  }
  x <- as.numeric(x)
  out <- formatC(x, digits = 17, format = "g")
  out[is.na(x)] <- "nan"
  out[is.infinite(x) & x > 0] <- "inf"
  out[is.infinite(x) & x < 0] <- "-inf"
  paste(out, collapse = " ")
}


# values: a numeric vector (one value per line) or a list of numeric
# vectors (one group per line).
write_values <- function(oracle, fixture, variant, values) {
  area <- area_of[[variant]]
  lines <- if (is.list(values)) vapply(values, format_row, "", area = area)
           else if (is.character(values)) vapply(values, format_row, "", area = area)
           else vapply(as.numeric(values), format_row, "", area = area)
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

# meta.json is flat and simple; parse it without a JSON dependency.
read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  if (!meta$weighted) e$weight <- rep(1, nrow(e))
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = e$weight)
}

# The fixture as an igraph graph (1-based vertices, parallel edges and loops
# kept, weights as the `weight` attribute when the fixture has them).
as_igraph <- function(fx, weighted = fx$weighted) {
  g <- igraph::make_empty_graph(n = fx$n, directed = fx$directed)
  if (length(fx$from)) {
    g <- igraph::add_edges(g, as.vector(rbind(fx$from, fx$to)) + 1L)
    if (weighted) igraph::E(g)$weight <- fx$weight
  }
  g
}

# Dense adjacency: parallel edges summed (weights when weighted), loops on
# the diagonal once, or dropped; simple = 0/1.
adjacency <- function(fx, weighted = FALSE, loops = TRUE, simple = FALSE) {
  m <- matrix(0, fx$n, fx$n)
  for (i in seq_along(fx$from)) {
    a <- fx$from[i] + 1L
    b <- fx$to[i] + 1L
    x <- if (weighted) fx$weight[i] else 1
    if (a == b) {
      if (loops) m[a, a] <- m[a, a] + x
      next
    }
    m[a, b] <- m[a, b] + x
    if (!fx$directed) m[b, a] <- m[b, a] + x
  }
  if (simple) m <- (m != 0) * 1
  m
}

node_rule <- function(rule, n) {
  v <- seq_len(n) - 1
  switch(rule, mod3 = v %% 3, mod2 = v %% 2, mod3plus1 = v %% 3 + 1,
         blocks3 = (3 * v) %/% n, num7 = (7 * v) %% 11, num3 = (3 * v) %% 5, id = v,
         stop("unknown node rule ", rule))
}

# Runs compute(variant, spec, fx) for every variant that lists `oracle` on
# every fixture it applies to. An error on one input is reported and writes
# nothing, so the comparison shows it as not run until the manifest records
# it as undefined.
run_oracle <- function(oracle, version, compute) {
  # Served over the adapter protocol (runner/adapters/host.R): register, do not loop.
  if (exists("unit_register", mode = "function")) return(unit_register(oracle, version, compute))
  count <- 0L
  errors <- 0L
  for (name in sort(list.dirs(fixtures_dir, full.names = FALSE, recursive = FALSE))) {
    if (!file.exists(file.path(fixtures_dir, name, "meta.json"))) next
    fx <- load_fixture(name)
    for (variant in names(manifest)) {
      spec <- manifest[[variant]]
      if (!(oracle %in% names(spec$oracles)) || !applies(spec, fx) ||
          declared_skip(spec, oracle, name, fixtures_dir)) next
      said$why <- NULL
      v <- tryCatch(suppressWarnings(compute(variant, spec, fx)), error = function(err) {
        errors <<- errors + 1L
        refused_line(oracle, variant, name, err)
        NULL
      })
      if (is.null(v)) {
        declined_line(oracle, variant, name)
        next
      }
      write_values(oracle, name, variant, v)
      count <- count + 1L
    }
  }
  dir.create(file.path(golden_dir, oracle), recursive = TRUE, showWarnings = FALSE)
  writeLines(version, file.path(golden_dir, oracle, "VERSION"))
  cat(sprintf("%s: wrote %d golden files (%d inputs rejected by the tool)\n",
              version, count, errors))
}

# ---- end of shared plumbing ---------------------------------------------

# manynet 2.0.0 moved these measures to netrics (manynet keeps stubs that
# only raise an error), so netrics must load beside the installed manynet.
load_errors <- character()
for (p in c("netrics", "migraph")) {
  if (nzchar(system.file(package = p)))
    tryCatch(loadNamespace(p), error = function(err)
      load_errors[[p]] <<- conditionMessage(err))
}
provider <- if (requireNamespace("netrics", quietly = TRUE))
  sprintf("netrics %s, ", utils::packageVersion("netrics")) else ""

pick <- function(...) {
  for (p in unique(c("netrics", pkg, "manynet", "migraph"))) {
    if (!requireNamespace(p, quietly = TRUE)) next
    for (f in c(...)) if (f %in% getNamespaceExports(p)) return(getExportedValue(p, f))
  }
  NULL
}

compute <- function(variant, spec, fx) {
  e <- spec$params
  if (fx$n < 1 || isTRUE(e$weighted)) return(NULL)
  g <- as_igraph(fx, weighted = FALSE)
  if (e$fn == "simmelian_ties") {
    s <- igraph::simplify(g)
    f <- pick("tie_is_simmelian")
    if (is.null(f)) stop("no function for simmelian_ties")
    ends <- igraph::ends(s, igraph::E(s), names = FALSE)[as.logical(f(s)), , drop = FALSE] - 1L
    # both arcs of a mutual tie are marked: the pair once, the smaller node first
    pairs <- unique(ends[ends[, 1] < ends[, 2], , drop = FALSE])
    return(lapply(seq_len(nrow(pairs)), function(i) pairs[i, ]))
  }
  f <- switch(e$fn,
    constraint = pick("node_constraint", "node_by_constraint"),
    effective_size = pick("node_effsize", "node_by_effsize", "node_effective_size"),
    efficiency = pick("node_efficiency", "node_by_efficiency"),
    hierarchy = pick("node_hierarchy", "node_by_hierarchy"),
    NULL)
  if (is.null(f)) stop(sprintf("no function for %s in %s%s", e$fn,
                               paste(intersect(c("netrics", pkg, "manynet", "migraph"),
                                               loadedNamespaces()), collapse = ", "),
                               if (length(load_errors)) paste0("; did not load: ",
                                 paste(names(load_errors), load_errors, sep = ": ", collapse = "; "))
                               else ""))
  as.numeric(f(g))
}

run_oracle("manynet", sprintf("%s%s %s", provider, pkg, utils::packageVersion(pkg)), compute)
