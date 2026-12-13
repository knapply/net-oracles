#!/usr/bin/env Rscript
# Golden values from tsna (Bender-deMoll and Morris) for time-respecting
# paths and temporal reachability (manifest/temporal.yaml, variants with a
# `tsna` oracle).
#
#   Rscript oracles/r_temporal.R
#
# Requires the tsna, networkDynamic, network, and yaml packages; exits
# quietly when tsna is not installed. Run from the repository root.
#
# Every fixture is read as a contact sequence with the times of
# derived/temporal.py, with every contact instantaneous: contact
# e (0-based) starts at (37 e + 11) mod p, p = max(3, floor(m / 3) + 2). An
# instantaneous contact is a networkDynamic point spell (onset = terminus),
# and tsna::tPath() with graph.step.time = 0 follows paths whose contact
# times are non-decreasing, the candidate's default rule, from `start` (the
# earliest contact) until `end` (one past the latest contact, since tPath
# ignores contacts starting at or after `end`). Model times are
# `start + tdist`; unreachable nodes have tdist = Inf. Interval contacts are
# left out because tsna lets a path join a contact part-way through its
# spell, which the candidate does not model (see ?temporal_distances).
#
# The point spells also answer the entries whose walks leave every contact at
# its start and arrive a fixed traversal time later (traversal zero, the
# default, or a number, given to tPath as graph.step.time) with no waiting
# rule and the default window: their definition never reads a contact's end
# time. Latest departure and fastest walks come from one tPath per departure
# time of each origin (see tsna_paths); strict and bounded waits, windows,
# traversal = duration, and the fewest-contacts criterion have no tsna
# counterpart and are skipped.
#
# Contacts active at a time (temporal_active) and in windows
# (temporal_windows) are decided by networkDynamic::is.active() on one edge
# per contact with its spell [start, end) (see nd_slices).
#
# Infinities are written as -1000 and NaN as -999, as the candidate adapter
# does.

if (!requireNamespace("tsna", quietly = TRUE) ||
    !requireNamespace("networkDynamic", quietly = TRUE)) {
  cat("tsna is not installed; no tsna golden files written (temporal).\n")
  quit(status = 3)   # the tool is not installed: run_oracles.py reports the script as skipped
}
suppressPackageStartupMessages({
  library(network)
  library(networkDynamic)
  library(tsna)
})

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "temporal.yaml"))

UNREACHABLE <- -1000
UNDEFINED <- -999

write_values <- function(oracle, fixture, variant, values) {
  if (is.character(values)) return(write_lines(oracle, fixture, variant, values))
  values <- as.numeric(values)
  values[is.nan(values) | is.na(values)] <- UNDEFINED
  values[is.infinite(values)] <- UNREACHABLE
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", formatC(values, digits = 17, format = "g")),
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

# Start times of derived/temporal.py for m contacts.
contact_starts <- function(m) {
  if (m == 0L) return(numeric())
  p <- max(3, m %/% 3 + 2)
  e <- seq_len(m) - 1
  (e * 37 + 11) %% p
}

# The rule of an entry tsna can follow: every contact leaves at its start and
# arrives `step` later (traversal zero or a number; graph.step.time = step),
# any wait of zero or more, the default window. With traversal zero or a
# number the end times play no part in the definition (the walk never uses
# them), so the instantaneous contacts below are the entry's own contacts.
# NULL for an entry whose rule tsna cannot follow.
#
# Strict waits (wait > 0) with traversal zero: contact times are integers, so
# a wait > 0 is a wait of at least 1, which a traversal of half a unit
# enforces exactly (the next contact must start at or after s + 1/2, that is
# after s); the earliest arrival is then tsna's arrival minus 1/2.
tsna_step <- function(params) {
  if (!is.null(params$min_wait) || !is.null(params$max_wait) ||
      !is.null(params$start) || !is.null(params$end)) return(NULL)
  tr <- params$traversal
  zero <- is.null(tr) || identical(tr, "zero")
  if (isTRUE(params$strict)) {
    if (zero && identical(params$criterion, "earliest_arrival")) return(0.5)
    return(NULL)
  }
  if (zero) return(0)
  if (is.numeric(tr)) return(tr)
  NULL
}

# All-pairs matrices (row = origin) by tsna::tPath() with graph.step.time =
# step, over instantaneous contacts at the start times of derived/temporal.py:
#   arrival   earliest arrival from the window start (one tPath per origin);
#   latest    latest departure: for origin v, the largest start time d of a
#             contact leaving v from which tPath(start = d) still reaches the
#             node (a walk found from d leaves at d or later, and the latest
#             walk is found from its own departure time);
#   fastest   the smallest tdist over the same calls: tPath(start = d) measures
#             from d, which is the walk's duration when it leaves at d, and
#             never less than the duration of the walk it finds.
# Diagonals: the window start (arrival), the window end (latest), 0 (fastest),
# as in the manifest's conventions. reach = other nodes reached.
tsna_paths <- function(e, meta, step = 0, profiles = FALSE) {
  n <- meta$n
  m <- nrow(e)
  arrival <- matrix(Inf, n, n)
  latest <- matrix(-Inf, n, n)
  fastest <- matrix(Inf, n, n)
  if (m == 0L) {
    diag(arrival) <- 0
    diag(latest) <- 0
    diag(fastest) <- 0
    return(list(arrival = arrival, reach = rep(0, n), latest = latest, fastest = fastest))
  }
  t0 <- contact_starts(m)
  from <- e$from + 1L
  to <- e$to + 1L
  if (!meta$directed) {
    # One undirected edge per unordered pair, whatever the contact's order.
    source <- pmin(from, to)
    target <- pmax(from, to)
    from <- source
    to <- target
  }
  base <- network::network.initialize(n, directed = meta$directed, loops = TRUE,
                                      multiple = FALSE)
  # tsna traverses an edge only while its spell lasts for the whole step: with
  # graph.step.time = 1 point spells gave no path at all (hosted run
  # 48789087007, every fixture with a contact). A contact that leaves at s and
  # arrives step later is therefore the spell [s, s + step]; contact times
  # are integers, so no walk reaches a node strictly inside a spell and joins
  # it part-way.
  spells <- data.frame(onset = t0, terminus = t0 + step, tail = from, head = to)
  nd <- suppressMessages(networkDynamic::networkDynamic(base.net = base, edge.spells = spells,
                                                        verbose = FALSE))
  start <- min(t0)
  end <- max(t0) + 1
  path <- function(v, s) {
    p <- suppressWarnings(tsna::tPath(nd, v = v, direction = "fwd", type = "earliest.arrive",
                                      start = s, end = end, graph.step.time = step))
    as.numeric(p$tdist)
  }
  reach <- numeric(n)
  for (v in seq_len(n)) {
    d <- path(v, start)
    arrival[v, ] <- ifelse(is.finite(d), start + d, Inf)
    reach[v] <- sum(is.finite(d)) - 1
    if (profiles) {
      # departure times of v: starts of its contacts that leave v (either
      # endpoint when undirected), self-loops excluded
      leaves <- if (meta$directed) from == v else (from == v | to == v)
      for (s in sort(unique(t0[leaves & from != to]))) {
        ds <- path(v, s)
        ok <- is.finite(ds)
        latest[v, ok] <- pmax(latest[v, ok], s)
        fastest[v, ok] <- pmin(fastest[v, ok], ds[ok])
      }
    }
  }
  diag(latest) <- max(t0) + step
  diag(fastest) <- 0
  list(arrival = arrival, reach = reach, latest = latest, fastest = fastest)
}

# Contacts with their start and end times (derived/temporal.py): contact e
# (0-based) lasts DURATIONS[e mod 7] from its start.
contact_ends <- function(m) {
  if (m == 0L) return(numeric())
  contact_starts(m) + c(0, 1, 0, 2, 3, 0, 1)[(seq_len(m) - 1) %% 7 + 1]
}

SLICES <- c("temporal_active", "temporal_windows")

# Which contacts are active at each time of the grid (temporal_active: the
# first start minus 1 to the last end plus 1 in half units) or in each window
# [a, a + width) (temporal_windows: a from the first start by `step` while a
# is at most the last end), decided by networkDynamic::is.active() on a
# network with one edge per contact (multiple = TRUE, edge e + 1 for contact
# e) activated over [start, end): a point spell when start = end. One line
# per time or window, the 0-based indices of the active contacts.
nd_slices <- function(e, meta, params) {
  m <- nrow(e)
  t0 <- contact_starts(m)
  t1 <- contact_ends(m)
  net <- network::network.initialize(meta$n, directed = meta$directed, loops = TRUE,
                                     multiple = TRUE)
  if (m > 0L) {
    net <- network::add.edges(net, tail = as.list(e$from + 1L), head = as.list(e$to + 1L))
    net <- networkDynamic::activate.edges(net, onset = t0, terminus = t1, e = seq_len(m))
  }
  active <- function(...) {
    if (m == 0L) return("")
    a <- networkDynamic::is.active(net, e = seq_len(m), ...)
    paste(which(a) - 1L, collapse = " ")
  }
  if (params$fn == "temporal_active") {
    lo <- if (m) min(t0) - 1 else 0
    hi <- if (m) max(t1) + 1 else 0
    return(vapply(seq(lo, hi, by = 0.5), function(t) active(at = t), ""))
  }
  if (m == 0L) return(character())
  a <- seq(min(t0), max(t1), by = params$step)
  vapply(a, function(x) active(onset = x, terminus = x + params$width, rule = "any"), "")
}

write_lines <- function(oracle, fixture, variant, lines) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", lines), file.path(d, paste0(variant, ".csv")))
}

# Strict earliest arrival from the half-unit traversal: every reached node
# other than the origin is reached 1/2 after its last contact's start.
strict_arrival <- function(a) {
  off <- row(a) != col(a) & is.finite(a)
  a[off] <- a[off] - 0.5
  a
}

tsna_value <- function(res, params, n) {
  fn <- params$fn
  if (fn == "temporal_paths") {
    mat <- switch(params$criterion,
      earliest_arrival = if (isTRUE(params$strict)) strict_arrival(res$arrival) else res$arrival,
      latest_departure = res$latest,
      fastest = res$fastest,
      NULL)
    if (is.null(mat)) return(NULL)
    return(as.vector(t(mat)))
  }
  if (fn == "temporal_reach") {
    if (identical(params$direction, "in")) return(colSums(is.finite(res$arrival)) - 1)
    return(res$reach)
  }
  if (fn == "temporal_reachability_ratio") {
    if (n < 2) return(NaN)
    return(sum(res$reach) / (n * (n - 1)))
  }
  NULL
}

# The fixture; the temporal paths of tsna are computed once per fixture, when an entry asks.
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
       meta = meta, e = e, cache = new.env())
}

# The traversal of one step size for a fixture, computed once: with the
# departure profiles when any tsna entry of that step on this fixture reads
# them (latest departure, fastest), as one pass over the fixture's entries would.
paths_of <- function(fx, step) {
  key <- format(step, digits = 17)
  if (is.null(fx$cache[[key]])) {
    here <- Filter(function(v) {
      sp <- manifest[[v]]
      "tsna" %in% names(sp$oracles) && applies(sp, fx) && !(sp$params$fn %in% SLICES) &&
        !is.null(tsna_step(sp$params)) && tsna_step(sp$params) == step
    }, names(manifest))
    profiles <- any(vapply(here, function(v) {
      identical(manifest[[v]]$params$criterion, "latest_departure") ||
        identical(manifest[[v]]$params$criterion, "fastest")
    }, TRUE))
    fx$cache[[key]] <- tsna_paths(fx$e, fx$meta, step = step, profiles = profiles)
  }
  fx$cache[[key]]
}

run_oracle("tsna", sprintf("tsna %s; networkDynamic %s", utils::packageVersion("tsna"),
                           utils::packageVersion("networkDynamic")),
           function(variant, spec, fx) {
             if (fx$n == 0L) return(NULL)
             params <- spec$params
             if (params$fn %in% SLICES) return(nd_slices(fx$e, fx$meta, params))
             step <- tsna_step(params)
             if (is.null(step)) return(NULL)
             tsna_value(paths_of(fx, step), params, fx$n)
           })
