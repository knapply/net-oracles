# One computation (a manifest entry on one fixture) under a wall-clock limit and with its
# time reported. NETORACLES_PAIR_MAX_SECONDS (seconds; unset or 0 = no limit) runs the
# computation in a forked child that is killed when the limit passes, which also stops
# compiled code that never checks for an interrupt. Returns the value of `f()`, or NULL
# when it stopped on the limit (reported as such) or raised an error (the message is
# reported). A call that takes a second or more, stops or fails prints one "timing" line: label, seconds, outcome.
pair_call <- function(label, f) {
  limit <- suppressWarnings(as.numeric(Sys.getenv("NETORACLES_PAIR_MAX_SECONDS", "0")))
  if (is.na(limit)) limit <- 0
  t0 <- proc.time()[["elapsed"]]
  outcome <- "done"
  value <- NULL
  if (limit > 0) {
    job <- parallel::mcparallel(try(f(), silent = TRUE), silent = TRUE)
    got <- parallel::mccollect(job, wait = FALSE, timeout = limit)
    if (is.null(got)) {
      tools::pskill(job$pid, tools::SIGKILL)
      parallel::mccollect(job)
      outcome <- sprintf("stopped: no end after %g s", limit)
    } else {
      value <- got[[1]]
    }
  } else {
    value <- try(f(), silent = TRUE)
  }
  if (inherits(value, "try-error")) {
    outcome <- paste("error:", trimws(conditionMessage(attr(value, "condition"))))
    value <- NULL
  }
  secs <- proc.time()[["elapsed"]] - t0
  if (secs >= 1 || outcome != "done") message(sprintf("timing %s: %.1f s (%s)", label, secs, outcome))
  value
}
