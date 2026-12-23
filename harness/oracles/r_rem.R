#!/usr/bin/env Rscript
# Golden values from remstats and remstimate
# (`arena2026remstats`, `arena2026remstimate`) for relational
# event statistics and the ordinal relational event model (manifest/rem.yaml, variants
# with a `remstats` oracle).
#
#   Rscript oracles/r_rem.R
#
# Requires remify, remstats, remstimate, and yaml; exits with status 3 when they
# are not installed. Run from the repository root. The packages are run as
# black boxes through their documented interfaces.
#
# Every fixture is read as the event stream of derived/rem.py,
# whose rules are repeated here: self-loops dropped; edge e (0-based)
# occurs 1 + (7 e + 3) mod 3 times; occurrence j runs from the first to the
# second endpoint unless (5 e + 3 j) mod 4 = 3; occurrences are ordered by
# ((131 e + 71 j + 17) * 2654435761) mod 2^32, then (e, j); the k-th event
# happens at time k + 1. Actors are named "a0001", ... so that their
# sorted order is the node order, and the risk set is every ordered pair of
# distinct actors.
#
# Variants with event types, weights or simultaneous events pass them to remify
# (type and weight columns; equal times), as derived/rem.py defines them.
#
# Statistic variants write, per event, the statistic of the event's dyad
# and its sum and sum of squares over the risk set; fits write the
# coefficients, then NaN in place of the standard errors.

needed <- c("remify", "remstats", "remstimate", "yaml")
if (!all(vapply(needed, requireNamespace, logical(1), quietly = TRUE))) {
  cat("remstats/remstimate are not installed; no remstats golden files written (rem).\n")
  quit(status = 3)   # the tool is not installed: run_oracles.py reports the script as skipped
}

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
source(file.path(root, "oracles", "r_lib", "declared.R"))
source(file.path(root, "oracles", "r_lib", "pair.R"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "rem.yaml"))
ORACLE <- "remstats"
UNDEFINED <- NA_real_   # no value: the estimate does not exist (written NA)

write_rows <- function(fixture, variant, rows, oracle = ORACLE) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  # reference format 2 (runner/cells.py): R's NA (this script's UNDEFINED, and
  # a tool's NA) is no value, NA; NaN is nan
  fmt <- function(v) {
    v <- as.numeric(v)
    out <- format_cells(v)
    out[is.na(v) & !is.nan(v)] <- "NA"
    paste(out, collapse = " ")
  }
  lines <- if (is.list(rows)) vapply(rows, fmt, "") else vapply(rows, fmt, "")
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

# The event stream of derived/rem.py (0-based actors): time, sender,
# receiver, weight (the edge's weight, 1 when unweighted) and type
# ((e + j) mod 2); with `ties` the k-th event (0-based) happens at
# floor(k / 2) + 1, so events come in simultaneous pairs.
event_stream <- function(src, tgt, w = NULL, ties = FALSE) {
  occ <- list()
  for (e in seq_along(src) - 1L) {
    u <- src[e + 1L]; v <- tgt[e + 1L]
    if (u == v) next
    for (j in 0:((7 * e + 3) %% 3)) {
      # (131 e + 71 j + 17) * 2654435761 mod 2^32, exactly: split the
      # multiplier so every product stays below 2^53.
      a <- (131 * e + 71 * j + 17) %% 2^32
      key <- ((a * 40503) %% 2^32 * 65536 + a * 31153) %% 2^32
      rev <- (5 * e + 3 * j) %% 4 == 3
      occ[[length(occ) + 1L]] <- c(key, e, j, if (rev) c(v, u) else c(u, v))
    }
  }
  if (length(occ) == 0L) return(NULL)
  m <- do.call(rbind, occ)
  m <- m[order(m[, 1], m[, 2], m[, 3]), , drop = FALSE]
  k <- seq_len(nrow(m)) - 1
  data.frame(time = if (ties) k %/% 2 + 1 else k + 1, sender = m[, 4], receiver = m[, 5],
             weight = if (is.null(w)) 1 else w[m[, 2] + 1], type = (m[, 2] + m[, 3]) %% 2)
}

EFFECTS <- c(inertia = "inertia", reciprocity = "reciprocity",
             sender_out = "outdegreeSender", sender_in = "indegreeSender",
             receiver_out = "outdegreeReceiver", receiver_in = "indegreeReceiver",
             transitive = "otp", cyclic = "itp", shared_out = "osp", shared_in = "isp",
             recency_dyad = "recencyContinue", recency_reciprocal = "recencyContinue",
             recency_sender_out = "recencySendSender",
             recency_sender_in = "recencyReceiveSender",
             recency_receiver_out = "recencySendReceiver",
             recency_receiver_in = "recencyReceiveReceiver")
CLOSURE <- c("transitive", "cyclic", "shared_out", "shared_in")

effect_term <- function(stat, triad, typed = FALSE) {
  f <- EFFECTS[[stat]]
  args <- c(if (stat %in% CLOSURE && identical(triad, "binary")) "unique = TRUE",
            if (typed) "consider_type = TRUE")
  paste0(f, "(", paste(args, collapse = ", "), ")")
}

# remstats statistics for `stats` on a fixture's stream; returns the array
# (events x dyads x statistics, in `stats` order) and the risk set.
compute_stats <- function(ev, n, spec, stats) {
  actors <- sprintf("a%04d", seq_len(n) - 1L)
  edgelist <- data.frame(time = ev$time, actor1 = actors[ev$sender + 1L],
                         actor2 = actors[ev$receiver + 1L])
  # Event types: with consider_type = TRUE remstats states every statistic
  # once per type (columns inertia.0, inertia.1, ...), each counting only past
  # events of that type, over the risk set of (sender, receiver); the entry's
  # statistic is the column of type `event_type`.
  typed <- !is.null(spec$event_type)
  if (typed) edgelist$type <- as.character(ev$type)
  # Weighted events: remstats counts a past event by its weight.
  if (isTRUE(spec$weighted)) edgelist$weight <- ev$weight
  reh <- remify::remify(edgelist = edgelist, model = "tie", actors = actors,
                        directed = TRUE, ordinal = TRUE)
  triad <- if (is.null(spec$triad)) "min" else spec$triad
  form <- as.formula(paste("~", paste(vapply(stats, effect_term, "", triad = triad,
                                             typed = typed), collapse = " + ")))
  memory <- if (is.null(spec$memory)) "full" else spec$memory
  args <- list(reh = reh, tie_effects = form, memory = memory)
  if (memory != "full") args$memory_value <- spec$param
  out <- do.call(remstats::remstats, args)
  rs <- attr(out, "riskset")
  if (is.null(rs)) rs <- reh$riskset
  snd <- as.character(rs[[if ("sender" %in% names(rs)) "sender" else 1]])
  rcv <- as.character(rs[[if ("receiver" %in% names(rs)) "receiver" else 2]])
  keep <- if (typed && "type" %in% names(rs)) as.character(rs[["type"]]) == as.character(spec$event_type)
          else rep(TRUE, length(snd))
  names3 <- dimnames(out)[[3]]
  cols <- vapply(stats, function(s) {
    want <- if (typed) paste0(EFFECTS[[s]], ".", spec$event_type) else EFFECTS[[s]]
    hit <- which(names3 == want)
    if (length(hit) == 0L) hit <- which(startsWith(names3, want))
    if (length(hit) != 1L) stop("no unique column for ", want, " in ", paste(names3, collapse = ","))
    hit
  }, 1L)
  list(arr = unclass(out)[, keep, cols, drop = FALSE], snd = snd[keep], rcv = rcv[keep], reh = reh,
       out = out, actors = actors)
}

# remstats' decayed statistics against the definition's (Brandes et al.
# 2009): remstats leaves out the factor ln 2 / T and evaluates the weights at
# the previous event's time, one time unit earlier. The statistics of the
# definition are therefore remstats' times c = (ln 2 / T) 2^(-1/T), for the
# count and smaller-of-two-counts statistics compared here.
# The binary closure statistics count partners with any past event, which the
# decay weights (all positive) do not change: no scale.
decay_scale <- function(spec) {
  if (!identical(spec$memory, "decay") || identical(spec$triad, "binary")) return(1)
  log(2) / spec$param * 2^(-1 / spec$param)
}

run_statistic <- function(ev, n, spec) {
  r <- compute_stats(ev, n, spec, spec$stat)
  a <- matrix(r$arr[, , 1], ncol = dim(r$arr)[2])
  # One row per time point (per event without ties; with ties both events of
  # a time point share its history and risk set). remstats leaves out the
  # first time point, whose history is empty: its statistics are zero by
  # definition.
  tp <- match(ev$time, sort(unique(ev$time)))
  if (nrow(a) == max(tp) - 1L) a <- rbind(0, a)
  if (nrow(a) != max(tp)) stop(sprintf("%d rows of statistics for %d time points", nrow(a), max(tp)))
  key <- paste(r$snd, r$rcv)
  obs <- match(paste(r$actors[ev$sender + 1L], r$actors[ev$receiver + 1L]), key)
  # The reciprocal recency of (s, r) is the dyad recency of (r, s): the observed
  # event reads remstats' recencyContinue at the reversed dyad. Sums over the
  # risk set (every ordered pair) are the same either way.
  if (identical(spec$stat, "recency_reciprocal"))
    obs <- match(paste(r$actors[ev$receiver + 1L], r$actors[ev$sender + 1L]), key)
  cs <- decay_scale(spec)
  lapply(seq_len(nrow(ev)), function(k) {
    r <- tp[k]
    c(a[r, obs[k]] * cs, sum(a[r, ]) * cs, sum(a[r, ]^2) * cs^2)
  })
}

run_fit <- function(ev, n, spec) {
  stats <- unlist(spec$stats)
  r <- compute_stats(ev, n, spec, stats)
  fit <- remstimate::remstimate(reh = r$reh, stats = r$out, method = "MLE")
  cf <- coef(fit)
  idx <- vapply(stats, function(s) {
    want <- EFFECTS[[s]]
    hit <- which(names(cf) == want | startsWith(names(cf), want))
    if (length(hit) != 1L) stop("no unique coefficient for ", want)
    hit
  }, 1L)
  # remstimate's standard errors are not compared (written as NaN, skipped
  # by the `partial` comparison): they come from its optimizer's curvature
  # approximation and differ from the inverse information by up to a few
  # percent; the definition oracle checks the candidate's.
  as.list(c(cf[idx] / decay_scale(spec), rep(NaN, length(idx))))
}

# The fixture with its event stream (NULL when the fixture has no usable events).
load_fixture <- function(name) {
  meta <- read_meta(file.path(fixtures_dir, name, "meta.json"))
  e <- read_edges(file.path(fixtures_dir, name, "edges.csv"))
  w <- if ("weight" %in% names(e)) e$weight else NULL
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
       meta = meta,
       streams = list(plain = event_stream(e$from, e$to, w),
                      ties = event_stream(e$from, e$to, w, ties = TRUE)))
}

write_values <- function(oracle, fixture, variant, values) write_rows(fixture, variant, values, oracle)

run_oracle("remstats", sprintf("remstats %s, remstimate %s, remify %s",
                               as.character(packageVersion("remstats")),
                               as.character(packageVersion("remstimate")),
                               as.character(packageVersion("remify"))),
           function(variant, spec, fx) {
             eng <- spec$params
             ev <- fx$streams[[if (isTRUE(eng$ties)) "ties" else "plain"]]
             if (is.null(ev)) {
               if (eng$fn == "rem_fit") as.list(rep(UNDEFINED, 2 * length(eng$stats))) else list()
             } else if (eng$fn == "rem_statistic") {
               run_statistic(ev, fx$n, eng)
             } else if (fx$name %in% unlist(spec$oracles$remstats$undefined_on)) {
               # no estimate exists there (the manifest's reason): remstimate's last iterate is
               # not a value, and none is written
               NULL
             } else {
               run_fit(ev, fx$n, eng)
             }
           })
