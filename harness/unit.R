# The loop of an R oracle script (sourced by the scripts that do not carry
# their own copy): run_oracle(oracle, version, compute) writes the golden file
# of every (fixture, entry) the manifest lists for `oracle`, fixtures in
# sorted order and entries in manifest order, then the VERSION line.
#
# The script provides, as globals: fixtures_dir, golden_dir, manifest,
# load_fixture(name) (a list with name, n, directed, weighted, from, to,
# weight, and whatever the script's compute needs), applies(spec, fx) and
# write_values(oracle, fixture, variant, values). compute(variant, spec, fx)
# returns the values of one cell or NULL when the tool has no value there; an
# error of the tool is reported and writes nothing. decline(why) is the NULL of a
# cell the script does not ask the tool for: its reason is reported (the sized tier
# records it, harness/sizes/run_sized.py, and fails on a cell without one).
#
# Served over the adapter protocol (runner/adapters/host.R) the script
# registers its units and does not loop: the host asks for one cell at a
# time through the same functions.

# The real small networks: a cell the manifest declares undefined for the oracle is not run
# (declared_skip), and with NETORACLES_PAIR_MAX_SECONDS set every cell runs under that wall-clock
# limit (pair_call), so a tool that does not end stops and is reported instead of holding the job.
# The scripts run from harness/ (their `root`, which is not global when the adapter host sources
# a script into an environment of its own).
local({
  lib <- file.path(normalizePath("."), "oracles", "r_lib")
  for (f in c("declared.R", "pair.R")) sys.source(file.path(lib, f), envir = globalenv())
})

said <- new.env()
decline <- function(why) {
  said$why <- why
  NULL
}

run_oracle <- function(oracle, version, compute) {
  if (exists("unit_register", mode = "function")) return(unit_register(oracle, version, compute))
  env <- parent.frame()
  # As harness/unit.py: the cells of the file NETORACLES_SKIP_CELLS are left out, and each cell is
  # named in the file NETORACLES_PROGRESS before it runs (fuzz/run.py).
  left_out <- Sys.getenv("NETORACLES_SKIP_CELLS")
  left_out <- if (nzchar(left_out)) readLines(left_out) else character()
  progress <- Sys.getenv("NETORACLES_PROGRESS")
  count <- 0L
  errors <- 0L
  fixtures_dir <- get("fixtures_dir", envir = env)
  manifest <- get("manifest", envir = env)
  for (name in sort(list.dirs(fixtures_dir, full.names = FALSE, recursive = FALSE))) {
    if (!file.exists(file.path(fixtures_dir, name, "meta.json"))) next
    fx <- get("load_fixture", envir = env)(name)
    for (variant in names(manifest)) {
      spec <- manifest[[variant]]
      if (!(oracle %in% names(spec$oracles)) || !get("applies", envir = env)(spec, fx)) next
      if (declared_skip(spec, oracle, name, fixtures_dir)) next
      cell <- paste(oracle, variant, name)
      if (cell %in% left_out) next
      if (nzchar(progress)) cat(cell, "\n", sep = "", file = progress, append = TRUE)
      said$why <- NULL
      v <- pair_call(sprintf("%s %s on %s", oracle, variant, name), function() tryCatch(
        compute(variant, spec, fx), error = function(err) {
          errors <<- errors + 1L
          message(sprintf("  %s on %s: %s", variant, name, conditionMessage(err)))
          NULL
        }))
      if (is.null(v)) {
        if (!is.null(said$why)) message(sprintf("  declined: %s on %s: %s", variant, name, said$why))
        next
      }
      get("write_values", envir = env)(oracle, name, variant, v)
      count <- count + 1L
    }
  }
  if (nzchar(progress)) cat("\n", file = progress, append = TRUE)
  golden_dir <- get("golden_dir", envir = env)
  dir.create(file.path(golden_dir, oracle), recursive = TRUE, showWarnings = FALSE)
  writeLines(version, file.path(golden_dir, oracle, "VERSION"))
  cat(sprintf("%s: wrote %d golden files (%d inputs rejected by the tool)\n", version, count, errors))
}

# The cells of one row as runner/cells.py reads them (reference format 2): a
# number at 17 significant digits, or nan (R's NaN and NA alike: which of the
# two a computation gives is not fixed in R), inf or -inf. No in-band markers.
format_cells <- function(x) {
  x <- as.numeric(x)
  out <- formatC(x, digits = 17, format = "g")
  out[is.na(x)] <- "nan"
  out[is.infinite(x) & x > 0] <- "inf"
  out[is.infinite(x) & x < 0] <- "-inf"
  out
}
