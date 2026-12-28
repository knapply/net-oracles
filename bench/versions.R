# Rscript bench/versions.R LOCK PACKAGE...: every package is installed at the version the lock (harness/tools/locks/r.txt)
# says, and R is the lock's. A package the lock does not name (sand, which has a network alone) comes from the same
# dated snapshot, and its version is printed.
args <- commandArgs(trailingOnly = TRUE)
f <- strsplit(trimws(sub("#.*$", "", readLines(args[1]))), "[[:space:]]+")
f <- Filter(function(x) length(x) >= 2, f)
want <- setNames(vapply(f, `[[`, "", 2), vapply(f, `[[`, "", 1))
have <- c(R = as.character(getRversion()),
          vapply(args[-1], function(p) tryCatch(as.character(packageVersion(p)), error = function(e) "none"), ""))
bad <- FALSE
for (p in names(have)) {
  locked <- if (p %in% names(want)) want[[p]] else NA
  cat(p, have[[p]], if (is.na(locked)) "not in the lock" else paste("lock", locked), "\n")
  if (have[[p]] == "none" || (!is.na(locked) && package_version(have[[p]]) != package_version(locked))) {
    message("versions.R: ", p, " is ", have[[p]], ", the lock says ", locked)
    bad <- TRUE
  }
}
if (bad) quit(status = 1)
