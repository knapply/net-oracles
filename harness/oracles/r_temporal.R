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
# times are non-decreasing, the entry's default rule, from `start` (the
# earliest contact) until `end` (one past the latest contact, since tPath
# ignores contacts starting at or after `end`). Model times are
# `start + tdist`; unreachable nodes have tdist = Inf. Interval contacts are
# left out because tsna lets a path join a contact part-way through its
# spell, which the entry does not model (see ?temporal_distances).
#
# The point spells also answer the entries whose walks leave every contact at
# its start and arrive a fixed traversal time later (traversal zero, the
# default, or a number, given to tPath as graph.step.time) with no waiting
# rule and the default window: their definition never reads a contact's end
# time. Fastest walks come from one tPath per departure time of each origin,
# latest departures from the earliest arrivals with the time read backwards
# (see tsna_paths); strict and bounded waits, windows,
# traversal = duration, and the fewest-contacts criterion have no tsna
# counterpart and are skipped.
#
# Pan and Saramaki's average temporal distance and temporal closeness
# (temporal_average_distance, temporal_closeness) under the default rule are
# integrated from the same departure profiles (see pan_saramaki).
#
# Contacts active at a time (temporal_active) and in windows
# (temporal_windows) are decided by networkDynamic::is.active() on one edge
# per contact with its spell [start, end) (see nd_slices).
#
# Aggregation (temporal_aggregate) reads networkDynamic's spell table, censored to
# the window, with tsna::edgeDuration() as a check (see nd_aggregate). The events of
# a node (temporal_inter_event, temporal_burstiness) are the contacts tsna::tDegree()
# counts for it at each time on the point spells; Goh and Barabasi's B and M of the
# gaps come from R's stats::sd and stats::cor (see nd_node_events, goh_barabasi).
#
# Infinities are written as inf and NaN as nan (reference format 2,
# runner/cells.py).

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


write_values <- function(oracle, fixture, variant, values) {
  if (is.character(values)) return(write_lines(oracle, fixture, variant, values))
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
#   fastest   the smallest tdist over the same calls: tPath(start = d) measures
#             from d, which is the walk's duration when it leaves at d, and
#             never less than the duration of the walk it finds.
# Diagonals: the window start (arrival), 0 (fastest), as in the manifest's
# conventions. reach = other nodes reached.
#
# backwards = TRUE gives tsna the contacts of the time read backwards: a contact
# from a to b at t is one from b to a at first + last - t. The earliest arrival
# there, turned back, is the latest departure here (latest_departures below).
tsna_paths <- function(e, meta, step = 0, profiles = FALSE, backwards = FALSE) {
  n <- meta$n
  m <- nrow(e)
  arrival <- matrix(Inf, n, n)
  fastest <- matrix(Inf, n, n)
  if (m == 0L) {
    diag(arrival) <- 0
    diag(fastest) <- 0
    return(list(arrival = arrival, reach = rep(0, n), fastest = fastest,
                lo = 0, hi = 0))
  }
  t0 <- contact_starts(m)
  from <- e$from + 1L
  to <- e$to + 1L
  if (backwards) {
    t0 <- min(t0) + max(t0) - t0
    head <- to
    to <- from
    from <- head
  }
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
  # profile[[v]]: one row per departure time s of v, the earliest arrival at
  # every node over walks that leave v at s or later (tPath from start = s)
  profile <- vector("list", n)
  for (v in seq_len(n)) {
    d <- path(v, start)
    arrival[v, ] <- ifelse(is.finite(d), start + d, Inf)
    reach[v] <- sum(is.finite(d)) - 1
    if (profiles) {
      # departure times of v: starts of its contacts that leave v (either
      # endpoint when undirected), self-loops excluded
      leaves <- if (meta$directed) from == v else (from == v | to == v)
      deps <- sort(unique(t0[leaves & from != to]))
      arr <- matrix(Inf, length(deps), n)
      for (k in seq_along(deps)) {
        s <- deps[k]
        ds <- path(v, s)
        ok <- is.finite(ds)
        fastest[v, ok] <- pmin(fastest[v, ok], ds[ok])
        arr[k, ok] <- s + ds[ok]
      }
      profile[[v]] <- list(deps = deps, arrival = arr)
    }
  }
  diag(fastest) <- 0
  list(arrival = arrival, reach = reach, fastest = fastest,
       profile = profile, lo = start, hi = max(t0) + step)
}

# Pan and Saramaki's (2011) average temporal distance tau[i, j] from tPath's
# departure profiles, integrated exactly over the starting time t in the
# periodic window [lo, hi]: from t the first walk leaves at the next
# departure time y >= t that still reaches j and arrives at f(y), the
# earliest arrival tPath finds from start = y; past the last such departure
# the first walk of the next period arrives at f(lo) + (hi - lo). f is a step
# function that changes only at the departure times of i, so on each piece
# (x, y] between consecutive cuts (lo, hi and the departure times) the
# latency f(y) - t integrates to (y - x) (f(y) - (x + y) / 2). Inf when no
# walk reaches j; closeness is the mean of 1 / tau over the other nodes,
# unreachable ones adding 0.
pan_saramaki <- function(res, n, distances) {
  lo <- res$lo
  hi <- res$hi
  if (n < 2 || is.null(lo) || hi <= lo) {
    if (distances) {
      tau <- matrix(NaN, n, n)
      diag(tau) <- 0
      return(as.vector(t(tau)))
    }
    return(rep(NaN, n))
  }
  span <- hi - lo
  tau <- matrix(Inf, n, n)
  for (i in seq_len(n)) {
    pr <- res$profile[[i]]
    for (j in seq_len(n)) {
      if (i == j) { tau[i, j] <- 0; next }
      f <- if (length(pr$deps)) pr$arrival[, j] else numeric()
      if (!any(is.finite(f))) next
      first <- min(f)
      cuts <- sort(unique(c(lo, hi, pr$deps)))
      total <- 0
      for (k in seq_len(length(cuts) - 1)) {
        x <- cuts[k]
        y <- cuts[k + 1]
        later <- f[pr$deps >= y]
        arrive <- min(c(later[is.finite(later)], first + span))
        total <- total + (y - x) * (arrive - (x + y) / 2)
      }
      tau[i, j] <- total / span
    }
  }
  if (distances) return(as.vector(t(tau)))
  vapply(seq_len(n), function(i) {
    o <- tau[i, -i]
    sum(1 / o[is.finite(o)]) / (n - 1)
  }, 0)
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

EVENTS <- c("temporal_aggregate", "temporal_burstiness", "temporal_inter_event")

# One edge per contact (multiple = TRUE, edge e + 1 for contact e) with the spell [onset, terminus].
contact_net <- function(e, meta, onset, terminus) {
  m <- nrow(e)
  net <- network::network.initialize(meta$n, directed = meta$directed, loops = TRUE,
                                     multiple = TRUE)
  if (m > 0L) {
    net <- network::add.edges(net, tail = as.list(e$from + 1L), head = as.list(e$to + 1L))
    net <- networkDynamic::activate.edges(net, onset = onset, terminus = terminus, e = seq_len(m))
  }
  net
}

# The node pair of each contact (an undirected pair is one pair whichever way it is written),
# numbered in order of first contact, with the endpoints as that first contact gives them.
contact_pairs <- function(e, meta) {
  a <- e$from
  b <- e$to
  key <- if (meta$directed) paste(a, b) else paste(pmin(a, b), pmax(a, b))
  first <- !duplicated(key)
  list(id = match(key, key[first]), from = a[first], to = b[first])
}

# temporal_aggregate: per node pair, in order of first contact: (from, to, number of contacts,
# total duration, first start, last end), over every contact or over the contacts active in the
# window [a, b) with their durations clipped to it. Which contacts are active in the window and
# how long each lasts inside it are networkDynamic's: as.data.frame(net, start = a, end = b)
# lists the spells that meet the window, censored to it, with their durations (the same
# contacts is.active(onset = a, terminus = b, rule = "any") names: checked). The first start and
# last end are the uncensored spells' (as.data.frame(net)). The sums per pair are base R's. On a
# directed network tsna::edgeDuration(subject = "dyads") gives the counts and the total
# durations per dyad as well, in an order of its own: the two multisets must equal these.
nd_aggregate <- function(e, meta, params) {
  m <- nrow(e)
  if (m == 0L) return(character())
  net <- contact_net(e, meta, contact_starts(m), contact_ends(m))
  full <- as.data.frame(net)
  if (nrow(full) != m || !identical(sort(as.integer(full$edge.id)), seq_len(m)))
    stop("networkDynamic lists other spells than the contacts")
  full <- full[order(full$edge.id), ]
  w <- params$window
  if (is.null(w)) {
    seen <- full
  } else {
    seen <- as.data.frame(net, start = w[[1]], end = w[[2]])
    act <- which(networkDynamic::is.active(net, onset = w[[1]], terminus = w[[2]], rule = "any",
                                           e = seq_len(m)))
    if (!identical(sort(as.integer(seen$edge.id)), act))
      stop("as.data.frame and is.active name other contacts in the window")
  }
  if (nrow(seen) == 0L) return(character())
  seen <- seen[order(seen$edge.id), ]
  pr <- contact_pairs(e[seen$edge.id, ], meta)     # an undirected pair is named as its first contact there is
  g <- pr$id
  count <- tapply(seen$duration, g, length)
  total <- tapply(seen$duration, g, sum)
  first <- tapply(full$onset[seen$edge.id], g, min)
  last <- tapply(full$terminus[seen$edge.id], g, max)
  if (meta$directed) {
    args <- if (is.null(w)) list() else list(start = w[[1]], end = w[[2]])
    for (mode in c("counts", "duration")) {
      theirs <- do.call(tsna::edgeDuration, c(list(net, mode = mode, subject = "dyads"), args))
      ours <- if (mode == "counts") count else total
      if (!isTRUE(all.equal(sort(as.numeric(theirs)), sort(as.numeric(ours)))))
        stop("tsna::edgeDuration by dyad gives other ", mode)
    }
  }
  k <- as.integer(names(count))
  vapply(seq_along(k), function(i) paste(format_cells(c(pr$from[k[i]], pr$to[k[i]], count[[i]],
                                                        total[[i]], first[[i]], last[[i]])),
                                         collapse = " "), "")
}

# The events of every node (the start times of its contacts, sorted, a simultaneous contact
# once each): tsna::tDegree() on the contacts as point spells at their start times counts, per
# node and time, the contacts it takes part in at that time (cmode freeman: every contact of
# the node, a loop once; outdegree: the contacts it sends), so a node's events are the times
# repeated by that count. Contact times are integers: the series is read at every integer from
# the first start to the last.
nd_node_events <- function(e, meta, mode) {
  m <- nrow(e)
  if (m == 0L) return(rep(list(numeric()), meta$n))
  t0 <- contact_starts(m)
  net <- contact_net(e, meta, t0, t0)
  cmode <- if (!meta$directed || mode == "all") "freeman" else if (mode == "out") "outdegree" else "indegree"
  deg <- tsna::tDegree(net, start = min(t0), end = max(t0), time.interval = 1, cmode = cmode)
  deg <- matrix(as.numeric(deg), ncol = meta$n)
  times <- seq(min(t0), max(t0), by = 1)
  if (nrow(deg) != length(times)) stop("tDegree: one row per time expected")
  lapply(seq_len(meta$n), function(v) rep(times, deg[, v]))
}

# Goh and Barabasi (2008): the burstiness B = (sigma - mu) / (sigma + mu) of the inter-event
# times (their Eq. 1, sigma the standard deviation over the sample itself, so stats::sd times
# sqrt((k - 1) / k)) and the memory coefficient M, the Pearson correlation of consecutive
# inter-event times (their Eq. 4: stats::cor). B needs two inter-event times and sigma + mu > 0,
# M three and both variances positive; NaN otherwise.
goh_barabasi <- function(times) {
  gaps <- diff(times)
  k <- length(gaps)
  b <- NaN
  m <- NaN
  if (k >= 2L) {
    mu <- mean(gaps)
    sigma <- stats::sd(gaps) * sqrt((k - 1) / k)
    if (sigma + mu > 0) b <- (sigma - mu) / (sigma + mu)
  }
  if (k >= 3L) {
    x <- gaps[-k]
    y <- gaps[-1L]
    if (stats::var(x) > 0 && stats::var(y) > 0) m <- stats::cor(x, y)
  }
  c(b, m)
}

row_line <- function(v) paste(format_cells(v), collapse = " ")

nd_events <- function(e, meta, params) {
  mode <- if (is.null(params$mode)) "all" else params$mode
  if (params$fn == "temporal_inter_event") {
    ev <- nd_node_events(e, meta, mode)
    return(unlist(lapply(seq_along(ev), function(v) {
      vapply(diff(ev[[v]]), function(g) row_line(c(v - 1L, g)), "")
    })))
  }
  if (identical(params$scope, "node")) {
    ev <- nd_node_events(e, meta, mode)
    return(vapply(ev, function(times) row_line(c(length(times), goh_barabasi(times))), ""))
  }
  # per pair, in order of first contact: the start times of its contacts, read from
  # networkDynamic's spell table
  m <- nrow(e)
  if (m == 0L) return(character())
  net <- contact_net(e, meta, contact_starts(m), contact_ends(m))
  sp <- as.data.frame(net)
  sp <- sp[order(sp$edge.id), ]
  pr <- contact_pairs(e, meta)
  vapply(seq_along(pr$from), function(i) {
    times <- sort(sp$onset[pr$id == i])
    row_line(c(pr$from[i], pr$to[i], length(times), goh_barabasi(times)))
  }, "")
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

# The latest departure from u that still reaches v: the time read backwards, the earliest arrival at u
# from v (tsna_paths, backwards = TRUE), turned back by first + last - t. -Inf where v is not reached.
latest_departures <- function(res) {
  back <- (res$lo + res$hi) - res$arrival
  t(back)
}

tsna_value <- function(res, params, n) {
  fn <- params$fn
  if (fn == "temporal_paths") {
    mat <- switch(params$criterion,
      earliest_arrival = if (isTRUE(params$strict)) strict_arrival(res$arrival) else res$arrival,
      latest_departure = latest_departures(res),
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
  if (fn == "temporal_closeness") return(pan_saramaki(res, n, FALSE))
  if (fn == "temporal_average_distance") return(pan_saramaki(res, n, TRUE))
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
# them (fastest), as one pass over the fixture's entries would.
paths_of <- function(fx, step, backwards = FALSE) {
  key <- paste(format(step, digits = 17), backwards)
  if (is.null(fx$cache[[key]])) {
    here <- Filter(function(v) {
      sp <- manifest[[v]]
      "tsna" %in% names(sp$oracles) && applies(sp, fx) && !(sp$params$fn %in% SLICES) &&
        !is.null(tsna_step(sp$params)) && tsna_step(sp$params) == step
    }, names(manifest))
    profiles <- any(vapply(here, function(v) {
      identical(manifest[[v]]$params$criterion, "fastest") ||
        manifest[[v]]$params$fn %in% c("temporal_closeness", "temporal_average_distance")
    }, TRUE))
    fx$cache[[key]] <- tsna_paths(fx$e, fx$meta, step = step, profiles = profiles && !backwards,
                                  backwards = backwards)
  }
  fx$cache[[key]]
}

run_oracle("tsna", sprintf("tsna %s; networkDynamic %s", utils::packageVersion("tsna"),
                           utils::packageVersion("networkDynamic")),
           function(variant, spec, fx) {
             if (fx$n == 0L) return(decline("no node: a network object needs one"))
             params <- spec$params
             if (params$fn %in% SLICES) return(nd_slices(fx$e, fx$meta, params))
             if (params$fn == "temporal_aggregate") return(nd_aggregate(fx$e, fx$meta, params))
             if (params$fn %in% EVENTS) return(nd_events(fx$e, fx$meta, params))
             step <- tsna_step(params)
             if (is.null(step)) return(NULL)
             backwards <- identical(params$criterion, "latest_departure")
             if (backwards && step != 0) return(NULL)
             tsna_value(paths_of(fx, step, backwards), params, fx$n)
           })
