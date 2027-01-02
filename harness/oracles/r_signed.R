#!/usr/bin/env Rscript
# oracle-entries: signnet
# Golden values from signnet (`schoch2023signnet`): positive-negative
# centrality, pn_index() (Everett and Borgatti 2014), run as a black box.
#
#   Rscript oracles/r_signed.R
#
# signnet is installed from tools/locks/r.txt; without it the script exits with status 3. The graph handed to
# signnet is the signed simple graph of manifest/signed.yaml
# (pair sign = sign of the summed edge signs, loops dropped), with the
# signs in E(g)$sign. Each call has a time limit of 300 seconds.

if (!requireNamespace("signnet", quietly = TRUE)) {
  cat("signnet is not installed; no signnet golden files written.\n")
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

# Node attributes and dyadic covariates from the node index, as the area
# manifests define them: num7 (7 v) % 11; dmat (i + 2 j) % 5, smat
# (i + j) % 4, adiff |num7_i - num7_j|, all with a zero diagonal.
num7 <- function(n) (7 * (seq_len(n) - 1)) %% 11
dyad_rule <- function(rule, n) {
  i <- matrix(seq_len(n) - 1, n, n)
  j <- t(i)
  m <- switch(rule, dmat = (i + 2 * j) %% 5, smat = (i + j) %% 4,
              adiff = abs(outer(num7(n), num7(n), "-")), stop("unknown dyad rule ", rule))
  diag(m) <- 0
  m
}

# A call under the per-fit time limit of 300 seconds.
FIT_LIMIT <- 300
limited <- function(expr) {
  setTimeLimit(elapsed = FIT_LIMIT, transient = TRUE)
  on.exit(setTimeLimit(elapsed = Inf))
  expr
}

# ---- end of shared plumbing ---------------------------------------------

sign_matrix <- function(fx, signs) {
  n <- fx$n
  m <- matrix(0, n, n)
  whole <- if (identical(signs, "rule")) NULL else whole_weights(fx$weight)
  for (k in seq_along(fx$from)) {
    a <- fx$from[k]
    b <- fx$to[k]
    if (a == b) next
    s <- if (identical(signs, "rule")) (if ((a + b) %% 3 == 0) -1 else 1) else whole[k]
    m[a + 1, b + 1] <- m[a + 1, b + 1] + s
    if (!fx$directed) m[b + 1, a + 1] <- m[b + 1, a + 1] + s
  }
  sign(m)
}

# The weights as whole numbers of one 10^-k, so that their sums are exact and those that cancel as the decimals they are
# written as give 0, as signed_definition_oracle.py has it (sign_matrix): 0.1 + 0.2 + 0.3 - 0.1 - 0.2 - 0.3 is 1.1e-16 in
# doubles, a positive tie. The least k at which each weight is such a number within a unit of its last place (R does not
# always read a decimal as the nearest double); where there is none up to 15, or a sum could pass 2^53, the weights
# themselves, added in doubles as before.
whole_weights <- function(w) {
  if (!length(w) || !all(is.finite(w))) return(w)
  for (k in 0:15) {
    whole <- round(w * 10^k)
    if (all(abs(whole / 10^k - w) <= .Machine$double.eps * abs(w))) return(if (sum(abs(whole)) < 2^53) whole else w)
  }
  w
}

compute <- function(variant, spec, fx) {
  e <- spec$params
  # pn_centrality, and the oracle-only entries that hold signnet's own directed system
  # (kind pn_centrality, system coupled): the call is the same
  kind <- if (identical(e$fn, "oracle_only")) e$kind else e$fn
  if (!identical(kind, "pn_centrality")) return(NULL)
  if (fx$n < 2) return(decline("fewer than two nodes"))
  s <- sign_matrix(fx, e$signs)
  g <- igraph::graph_from_adjacency_matrix(s, mode = if (fx$directed) "directed" else "undirected",
                                           weighted = "sign")
  mode <- if (fx$directed) e$mode else "all"
  as.numeric(limited(signnet::pn_index(g, mode = mode)))
}

run_oracle("signnet", sprintf("signnet %s", utils::packageVersion("signnet")), compute)
