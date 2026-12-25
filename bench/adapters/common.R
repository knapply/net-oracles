# Shared helpers for R adapters (the counterpart of bench/common.py).
#
# An adapter is one .R file that sources this file and ends with
#   bench_main(tool = "...", version = function() ..., load = function(ctx) ..., calls = list(id = function(G, ctx) digest))
# Command line: Rscript bench/adapters/<tool>.R --measure ID --graph PATH --threads T --reps R
# (also --list, --prepare, --budget S as in common.py). One JSON line on standard output.
# --session serves the session protocol (bench/PROTOCOL.md) on standard input and output instead.
# A call may return a function instead of a digest: it is called outside the clock.

.args <- commandArgs(trailingOnly = TRUE)
.opt <- function(name, default = NULL) {
  i <- match(name, .args)
  if (is.na(i) || i == length(.args)) default else .args[i + 1]
}

.status_kb <- function(key) {
  l <- tryCatch(grep(paste0("^", key), readLines("/proc/self/status"), value = TRUE), error = function(e) character())
  if (!length(l)) return(NA_real_)
  as.numeric(strsplit(trimws(sub(key, "", l[1])), " +")[[1]][1])
}
# Wall clock in seconds with microsecond resolution (proc.time() counts milliseconds only).
.now <- function() as.numeric(Sys.time())
rss_mb <- function() .status_kb("VmRSS:") / 1024
peak_mb <- function() .status_kb("VmHWM:") / 1024
# Reset the kernel's high-water mark; FALSE where that is not possible (the peak read afterwards would be
# the process's lifetime peak, which is never reported as the peak of a call: peak_above gives NULL then).
reset_peak <- function() !inherits(suppressWarnings(try(cat("5", file = "/proc/self/clear_refs"), silent = TRUE)), "try-error")
peak_above <- function(base, reset) if (isTRUE(reset)) round(max(peak_mb() - base, 0), 1) else NULL

# Digest helpers: numbers rounded to 6 significant digits.
sig <- function(x) signif(as.numeric(x), 6)
vec <- function(x) { x <- x[is.finite(x)]; list(sum = sig(sum(x)), max = if (length(x)) sig(max(x)) else 0) }
# The digest of a value per node (common.py node_digest): x[i] belongs to node i - 1; nothing is rounded.
node_digest <- function(x, ctx, ...) {
  x <- as.numeric(x)
  c(list(sum = sum(x), id_sum = sum(x * (seq_along(x) - 1)), at_sources = x[ctx$sources + 1L]), list(...))
}
# A partition from any labels: every node gets the smallest node id of its part (common.py part_digest).
part_digest <- function(labels, ctx) {
  first <- match(labels, labels) - 1
  node_digest(first, ctx, components = length(unique(first)))
}
# Closeness (common.py closeness_digest): undefined values count as 0; the nodes whose closeness is 0 (ids
# from 0) prove the direction of the search.
closeness_digest <- function(x, ctx, form) {
  x[is.nan(x) | is.na(x)] <- 0
  dead <- which(x == 0) - 1
  node_digest(x, ctx, form = form, unreached = length(dead), unreached_id_sum = sum(as.numeric(dead)))
}
MAN <- c("003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300")
# Triad census digest (common.py census_digest, without the hash): the 16 counts in MAN order and their total.
census_digest <- function(x) {
  x <- as.numeric(x)
  if (length(x) != 16) stop("a triad census has 16 counts, got ", length(x))
  list(census = x, triads = sum(x))
}

read_edges <- function(path) {
  con <- file(path, "rb"); on.exit(close(con))
  head <- readBin(con, "raw", 24)
  if (!identical(rawToChar(head[1:8]), "NETEDGE1")) stop("not an edge file: ", path)
  u64 <- function(b) sum(as.numeric(b) * 256^(0:7))
  n <- u64(head[9:16]); directed <- u64(head[17:24]) != 0
  m <- (file.info(path)$size - 24) / 8
  e <- readBin(con, "integer", n = 2 * m, size = 4, endian = "little")
  list(n = n, directed = directed, edges = e, m = m)  # edges: flat u,v,u,v,... (0-based)
}

.json <- function(x) {
  if (is.null(x)) return("null")
  if (is.list(x)) {
    if (!length(x)) return("{}")
    if (is.null(names(x))) return(paste0("[", paste(vapply(x, .json, ""), collapse = ","), "]"))
    return(paste0("{", paste(sprintf('"%s":%s', names(x), vapply(x, .json, "")), collapse = ","), "}"))
  }
  if (is.character(x)) {
    x <- gsub("\\\\", "\\\\\\\\", x); x <- gsub('"', '\\\\"', x); x <- gsub("[\r\n\t]", " ", x)
    if (length(x) == 1) return(paste0('"', x, '"'))
    return(paste0("[", paste0('"', x, '"', collapse = ","), "]"))
  }
  if (is.logical(x)) x <- ifelse(x, "true", "false") else x <- ifelse(is.finite(x), format(x, digits = 15, scientific = FALSE, trim = TRUE), "null")
  if (length(x) == 1) x else paste0("[", paste(x, collapse = ","), "]")
}

# Flat JSON object -> named list (the requests of the session protocol are flat: strings, numbers, booleans).
.parse_flat <- function(s) {
  m <- regmatches(s, gregexpr('"([^"\\\\]+)"\\s*:\\s*("(\\\\.|[^"\\\\])*"|-?[0-9.eE+-]+|true|false|null)', s, perl = TRUE))[[1]]
  out <- list()
  for (kv in m) {
    k <- sub('^"([^"]+)".*$', "\\1", kv); v <- sub('^"[^"]+"\\s*:\\s*', "", kv)
    out[[k]] <- if (grepl('^"', v)) gsub('\\\\(.)', "\\1", substr(v, 2, nchar(v) - 1)) else if (v %in% c("true", "false")) v == "true" else if (v == "null") NULL else as.numeric(v)
  }
  out
}
.digest_of <- function(r) { if (is.function(r)) r <- r(); if (is.null(r)) list() else r }

bench_session <- function(tool, version, load, calls, threads = function(t) 1L, note = "") {
  con <- file("stdin"); open(con); on.exit(close(con))
  G <- NULL; ctx <- NULL; results <- list(); k <- 0L; used <- 1L
  emit <- function(x) { cat(.json(x), "\n", sep = ""); flush(stdout()) }
  repeat {
    line <- readLines(con, n = 1)
    if (!length(line)) break
    if (!nzchar(trimws(line))) next
    req <- .parse_flat(line); op <- req$op
    resp <- tryCatch({
      if (identical(op, "hello")) {
        list(op = op, ok = TRUE, name = tool, version = as.character(version()), protocol = 1,
             entries = as.list(sort(c("load", names(calls)))), work = structure(list(), names = character()), outside_clock = "", forget = TRUE, collect = TRUE)
      } else if (identical(op, "collect")) {  # before every timed call: else some calls pay for the garbage of earlier ones
        invisible(gc()); list(op = op, ok = TRUE)
      } else if (identical(op, "forget")) {  # nothing is kept with the graph: free the memory of earlier calls
        invisible(gc()); list(op = op, ok = TRUE)
      } else if (identical(op, "load")) {
        used <- threads(as.integer(if (is.null(req$threads)) 0 else req$threads))
        d <- read_edges(req$path); m <- d$m
        src <- if (file.exists(paste0(req$path, ".sources"))) as.integer(scan(paste0(req$path, ".sources"), quiet = TRUE)) else integer()
        deg <- tabulate(d$edges + 1L, nbins = d$n)
        outdeg <- if (d$m) tabulate(d$edges[seq(1, length(d$edges), by = 2)] + 1L, nbins = d$n) else integer(d$n)
        ctx <- list(n = d$n, directed = d$directed, edges = d$edges, sources = src, threads = used, graph = req$path)
        invisible(gc()); base <- rss_mb()
        t <- .now(); G <- load(ctx); dt <- .now() - t
        ctx$edges <- NULL; rm(d); invisible(gc())
        ans <- list(op = op, ok = TRUE, threads = used, seconds = list(dt), graph_megabytes = round(max(rss_mb() - base, 0), 1),
                    n = ctx$n, m = m, deg_sq = sum(as.numeric(deg)^2), deg_max = if (length(deg)) max(deg) else 0, directed = ctx$directed)
        if (ctx$directed) ans$out_sq <- sum(as.numeric(outdeg)^2)
        ans
      } else if (identical(op, "call")) {
        mid <- req$entry
        if (!(mid %in% names(calls))) list(op = op, status = "unsupported", seconds = list(), note = "not implemented by the adapter")
        else {
          reps <- max(as.integer(if (is.null(req$repeats)) 1 else req$repeats), 1L); r <- NULL
          t <- .now()  # one pair of clock readings around the whole batch
          for (i in seq_len(reps)) r <- calls[[mid]](G, ctx)
          times <- (.now() - t) / reps
          out <- list(op = op, status = "ok", seconds = as.list(signif(times, 9)), threads = used)
          if (isTRUE(req$keep)) { k <- k + 1L; results[[as.character(k)]] <- r; out$handle <- as.character(k) }
          out
        }
      } else if (identical(op, "fetch")) {
        h <- as.character(req$handle); r <- results[[h]]; results[[h]] <- NULL
        list(op = op, ok = TRUE, digest = .digest_of(r))
      } else if (identical(op, "calib")) {
        t <- .now(); list(op = op, ok = TRUE, seconds = list(.now() - t))
      } else if (identical(op, "quit")) {
        emit(list(op = op, ok = TRUE)); return(invisible())
      } else list(op = op, ok = FALSE, error = "unknown op")
    }, error = function(e) {
      msg <- conditionMessage(e)
      list(op = op, ok = FALSE, status = if (grepl("^unsupported", msg)) "unsupported" else "error", seconds = list(), note = substr(msg, 1, 200))
    })
    emit(resp)
  }
  invisible()
}

bench_main <- function(tool, version, load, calls, threads = function(t) 1L, note = "", prepare = function(path) NULL) {
  if ("--session" %in% .args) return(bench_session(tool, version, load, calls, threads, note))
  measure <- .opt("--measure"); graph <- .opt("--graph")
  reps <- as.integer(.opt("--reps", "3")); budget <- as.numeric(.opt("--budget", "0"))
  req <- as.integer(.opt("--threads", "0"))
  if ("--list" %in% .args) { cat(.json(as.list(sort(c("load", names(calls))))), "\n", sep = ""); return(invisible()) }
  if ("--prepare" %in% .args) { prepare(graph); return(invisible()) }
  row <- list(tool = tool, tool_version = "", measure = measure, graph = basename(graph), threads = req,
              seconds = list(), peak_megabytes = NULL, status = "ok", digest = list(), note = "")
  emit <- function(row) cat(.json(row), "\n", sep = "")
  if (measure != "load" && !(measure %in% names(calls))) { row$status <- "unsupported"; return(emit(row)) }
  res <- tryCatch({
    row$tool_version <- as.character(version()); row$threads <- threads(req)
    invisible(gc()); base <- rss_mb(); row$base_megabytes <- round(base, 1)
    d <- read_edges(graph)
    src <- if (file.exists(paste0(graph, ".sources"))) as.integer(scan(paste0(graph, ".sources"), quiet = TRUE)) else integer()
    ctx <- list(n = d$n, directed = d$directed, edges = d$edges, sources = src, threads = row$threads, graph = graph)
    row$nodes <- d$n; row$edges <- d$m
    times <- numeric(); digest <- list()
    if (measure == "load") {
      reset <- reset_peak()
      for (r in seq_len(reps)) {
        t <- .now(); G <- load(ctx); invisible(gc())
        times <- c(times, .now() - t)
        if (r == 1) { row$peak_megabytes <- peak_above(base, reset); row$graph_megabytes <- round(max(rss_mb() - base, 0), 1) }
        if (budget > 0 && sum(times) > budget / 2) break
        if (r < reps) { rm(G); invisible(gc()) }
      }
    } else {
      G <- load(ctx); ctx$edges <- NULL; rm(d); invisible(gc()); reset <- reset_peak()
      for (r in seq_len(reps)) {
        invisible(gc()); t <- .now(); digest <- calls[[measure]](G, ctx)
        times <- c(times, .now() - t)
        if (budget > 0 && sum(times) > budget / 2) break
      }
      digest <- .digest_of(digest)
      row$peak_megabytes <- peak_above(base, reset)
    }
    row$seconds <- as.list(round(times, 6)); row$digest <- digest; row$note <- note
    row
  }, error = function(e) {
    msg <- conditionMessage(e)
    row$status <- if (grepl("^unsupported", msg)) "unsupported" else "error"
    row$note <- substr(msg, 1, 200); row
  })
  emit(res)
}

# The model of a statistical task: PATH.model, one "key<TAB>value" line per setting (written by the
# runner from measures.yaml); lists are joined by ";". Returns a named character vector.
read_model <- function(graph) {
  l <- readLines(paste0(graph, ".model"), warn = FALSE)
  l <- l[nzchar(l)]
  kv <- strsplit(l, "\t", fixed = TRUE)
  structure(vapply(kv, function(x) x[2], ""), names = vapply(kv, function(x) x[1], ""))
}
mnum <- function(m, key, default = NA_real_) if (key %in% names(m)) as.numeric(m[[key]]) else default
mterms <- function(m) strsplit(m[["terms"]], ";", fixed = TRUE)[[1]]
# Formula terms of the model: the shared names ("gwesp(0.5)") become the package's ("gwesp(0.5, fixed = TRUE)").
mformula <- function(m, lhs = "nw") {
  t <- sub("^gwesp\\(([^)]*)\\)$", "gwesp(\\1, fixed = TRUE)", mterms(m))
  t <- sub("^nodematch\\((\\w+)\\)$", "nodematch('\\1')", t)
  as.formula(paste(lhs, "~", paste(t, collapse = " + ")), env = parent.frame())
}
# Standard-error digest of a fit, as the runner compares it: coef and se in the order of the terms.
fit_digest <- function(coef, se, ...) c(list(coef = as.numeric(coef), se = as.numeric(se)), list(...))
# Tables of a model graph: from PATH.raw (data/export_statnet.R) when the graph is a dataset, else the
# edge file (one wave, no attributes). Returns list(n, directed, waves, edges = data.frame(wave, from, to), nodes).
load_tables <- function(ctx) {
  raw <- paste0(ctx$graph, ".raw")
  if (dir.exists(raw)) {
    meta <- read.delim(file.path(raw, "meta.tsv"))
    list(n = meta$n, directed = meta$directed != 0, waves = meta$waves,
         edges = read.delim(file.path(raw, "edges.tsv")), nodes = read.delim(file.path(raw, "nodes.tsv"), check.names = FALSE))
  } else {
    e <- matrix(ctx$edges + 1L, ncol = 2, byrow = TRUE)
    list(n = ctx$n, directed = ctx$directed, waves = 1L, edges = data.frame(wave = 1L, from = e[, 1], to = e[, 2]), nodes = data.frame())
  }
}
# One wave as a `network` object (vertex attributes from the node table).
make_network <- function(tb, wave = 1L) {
  e <- tb$edges[tb$edges$wave == wave, c("from", "to")]
  nw <- network::network.initialize(tb$n, directed = tb$directed, loops = FALSE)
  nw <- network::add.edges(nw, as.integer(e$from), as.integer(e$to))
  for (a in names(tb$nodes)) network::set.vertex.attribute(nw, a, tb$nodes[[a]])
  nw
}
# Raise from a call to mark the measure as not available in the tool.
unsupported <- function(why = "") stop("unsupported: ", why, call. = FALSE)
