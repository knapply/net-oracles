#!/usr/bin/env Rscript
# Runs an R oracle script for run_sized.py (every sized R run goes through it), with its
# calls timed when SIZES_TIMES is set (run_sized.py --times):
#
#   [SIZES_TIMES=FILE] Rscript sizes/r_timed.R oracles/r_core.R
#
# The first time the script's applies says TRUE this prints
# "netoracles-sized: entry started" to stderr: run_sized.py records a failure before
# that line as a script error (the group fails), one after it as the tool's.
#
# The R counterpart of oracle_driver.py's timing. Every R oracle script
# defines applies(spec, meta), asked just before it computes an entry, and
# write_values(oracle, fixture, variant, values), called just after. This
# evaluates the script's top-level expressions one by one in the global
# environment and wraps each of the two functions as soon as the script
# defines it (matching its arguments by name, since a few scripts take no
# oracle argument and write igraph), so the time between a TRUE from applies and the next
# write_values is the tool's call (with the script's conversion of the
# fixture into the tool's graph; writing the golden file excluded). Rows are
# appended to FILE at exit, one JSON line per value: oracle, entry, fixture,
# seconds. The clock is Sys.time() (microseconds on Linux), since
# proc.time() counts whole milliseconds and fast calls read 0.

args <- commandArgs(trailingOnly = TRUE)
script <- args[[1]]
out <- Sys.getenv("SIZES_TIMES")
rows <- character(0)
started <- NULL
wrapped <- c(applies = FALSE, write_values = FALSE)
# run_sized.STARTED, printed to stderr the first time applies says TRUE.
started_line <- "netoracles-sized: entry started"
said_started <- FALSE

wrap <- function() {
  if (!wrapped[["applies"]] && exists("applies", envir = globalenv(), inherits = FALSE)) {
    inner <- get("applies", envir = globalenv())
    assign("applies", function(...) {
      ok <- inner(...)
      if (isTRUE(ok) && !said_started) {
        said_started <<- TRUE
        message(started_line)
      }
      started <<- if (isTRUE(ok)) as.numeric(Sys.time()) else NULL
      ok
    }, envir = globalenv())
    wrapped[["applies"]] <<- TRUE
  }
  if (!wrapped[["write_values"]] && exists("write_values", envir = globalenv(), inherits = FALSE)) {
    inner <- get("write_values", envir = globalenv())
    # Scripts differ: most take (oracle, fixture, variant, values); a few
    # that write only igraph take (fixture, variant, values). Name the
    # arguments by the function's own formals.
    params <- names(formals(inner))
    assign("write_values", function(...) {
      a <- list(...)
      given <- names(a)
      if (is.null(given)) given <- rep("", length(a))
      free <- setdiff(params, given[nzchar(given)])
      given[!nzchar(given)] <- free[seq_len(sum(!nzchar(given)))]
      names(a) <- given
      one <- function(x) is.character(x) && length(x) == 1 && !is.na(x)
      oracle <- if (is.null(a$oracle)) "igraph" else a$oracle
      if (!is.null(started) && one(oracle) && one(a$fixture) && one(a$variant)) {
        secs <- as.numeric(Sys.time()) - started
        esc <- function(x) gsub('(["\\\\])', "\\\\\\1", x)
        rows <<- c(rows, sprintf('{"oracle": "%s", "entry": "%s", "fixture": "%s", "seconds": %.6f}',
                                 esc(oracle), esc(a$variant), esc(a$fixture), secs))
      }
      started <<- NULL
      do.call(inner, a)
    }, envir = globalenv())
    wrapped[["write_values"]] <<- TRUE
  }
}

flushed <- FALSE
flush <- function(...) {
  if (!flushed && nzchar(out) && length(rows)) cat(paste0(rows, "\n"), file = out, append = TRUE, sep = "")
  flushed <<- TRUE
}
# Also on quit(), which some scripts call to end with a status.
reg.finalizer(environment(), flush, onexit = TRUE)

exprs <- parse(script, keep.source = FALSE)
tryCatch({
  for (e in exprs) {
    eval(e, envir = globalenv())
    wrap()
  }
}, finally = flush())
