#!/usr/bin/env Rscript
# Golden values from the R package backbone (`neal2022backbone`), run as a
# black box: backbone_from_weighted() with the disparity, lans and mlf
# models on the weighted adjacency matrix (parallel edges summed, loops
# dropped), its p-values read at each input edge's node pair
# (manifest/backbone.yaml).
#
#   Rscript oracles/r_backbone.R
#
# backbone may be missing from the runner image: it is installed for this
# run into a private library; without it the script exits with status 3. Each
# call has a time limit of 300 seconds.

if (!requireNamespace("backbone", quietly = TRUE)) {
  lib <- file.path(tempdir(), "rlib")
  dir.create(lib, showWarnings = FALSE)
  tryCatch(utils::install.packages("backbone", lib = lib, repos = "https://cloud.r-project.org",
                                   quiet = TRUE),
           error = function(err) message("backbone: install failed: ", conditionMessage(err)),
           warning = function(w) message("backbone: install warning: ", conditionMessage(w)))
  .libPaths(c(lib, .libPaths()))
}
if (!requireNamespace("backbone", quietly = TRUE)) {
  cat("backbone is not installed; no backbone golden files written.\n")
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

# The p-value matrix of backbone_from_weighted(): the detailed result
# (backbone_only = FALSE) carries it; the field names are printed once, so
# a renamed field shows in the run log.
shown_fields <- FALSE
pvalue_matrix <- function(W, model) {
  res <- limited(backbone::backbone_from_weighted(W, model = model, alpha = 0.05,
                                                  backbone_only = FALSE))
  if (!shown_fields) {
    message("backbone_from_weighted(backbone_only = FALSE) fields: ",
            paste(names(res), collapse = ", "))
    shown_fields <<- TRUE
  }
  key <- intersect(c("pvalues", "pvalue", "p_values", "p"), names(res))
  if (length(key) == 0L) stop("no p-value field among: ", paste(names(res), collapse = ", "))
  p <- res[[key[1]]]
  if (is.list(p) && !is.matrix(p)) {
    message("p-value field ", key[1], " holds: ", paste(names(p), collapse = ", "))
    p <- p[[1]]
  }
  as.matrix(p)
}

compute <- function(variant, spec, fx) {
  e <- spec$params
  if (e$fn != "weighted_backbone") return(NULL)
  if (fx$n < 2) return(decline("fewer than two nodes"))
  model <- if (is.null(e$model)) "disparity" else e$model
  if (model == "mlf" && any(fx$weight != round(fx$weight))) {
    return(decline("the marginal likelihood filter counts unit weights: a fractional weight is no count"))
  }
  W <- adjacency(fx, weighted = TRUE, loops = FALSE)
  # backbone takes the direction from the matrix: a symmetric one is read as
  # undirected (a directed network whose arcs are all mutual with equal
  # weights got the undirected MLF p-values, 7/27 = P(Bin(3, 1/3) >= 2)
  # where the directed model gives P(Bin(6, 1/6) >= 2) = 0.2632), so such a
  # network has no directed answer from it.
  if (isTRUE(fx$directed) && isSymmetric(unname(W))) {
    return(decline("a directed network with a symmetric matrix, which backbone reads as undirected"))
  }
  stat <- if (is.null(e$stat)) "pvalues" else e$stat
  if (stat == "kept") {
    B <- as.matrix(limited(backbone::backbone_from_weighted(W, model = model, alpha = e$alpha)))
    return(vapply(seq_along(fx$from), function(k) {
      a <- fx$from[k] + 1L
      b <- fx$to[k] + 1L
      if (a == b) 0 else as.numeric(B[a, b] != 0)
    }, 0))
  }
  P <- pvalue_matrix(W, model)
  # Directed LANS: backbone tests an arc among its source's out-arcs only;
  # run on the transpose it tests the arc among its target's in-arcs, and
  # the arc's p-value is the smaller of the two.
  if (model == "lans" && fx$directed) P <- pmin(P, t(pvalue_matrix(t(W), model)))
  vapply(seq_along(fx$from), function(k) {
    a <- fx$from[k] + 1L
    b <- fx$to[k] + 1L
    if (a == b) NaN else as.numeric(P[a, b])  # a self-loop has no p-value: nan
  }, 0)
}

run_oracle("backbone", paste("backbone", as.character(utils::packageVersion("backbone"))),
           compute)
