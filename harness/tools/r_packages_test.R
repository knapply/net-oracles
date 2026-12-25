#!/usr/bin/env Rscript
# The planted faults of tools/r_packages.R, on a snapshot of two small packages made here (no network):
# other bytes under a locked name, a package the snapshot lacks, another version, a package nobody listed.
#
#   Rscript tools/r_packages_test.R        # from harness/; run by .github/actions/r-lock before it installs
source("tools/r_packages.R")
top <- tempfile("r-packages-")
dir.create(file.path(top, "repo", "src", "contrib", "Archive", "aplant"), recursive = TRUE)
lib <- file.path(top, "lib")
dir.create(lib)
make <- function(name, version, at) {
  d <- file.path(top, name)
  dir.create(file.path(d, "R"), recursive = TRUE, showWarnings = FALSE)
  writeLines(c(paste("Package:", name), paste("Version:", version), "Title: T", "Description: D.",
               "Author: A", "Maintainer: A <a@example.org>", "License: CC0"), file.path(d, "DESCRIPTION"))
  writeLines("export(f)", file.path(d, "NAMESPACE"))
  writeLines("f <- function() 1", file.path(d, "R", "f.R"))
  old <- setwd(top)
  on.exit(setwd(old))
  utils::tar(file.path(at, sprintf("%s_%s.tar.gz", name, version)), name, compression = "gzip", tar = "internal")
}
contrib <- file.path(top, "repo", "src", "contrib")
make("aplant", "1.0-1", file.path(contrib, "Archive", "aplant"))
make("bplant", "2.0", contrib)
lockfile <- file.path(top, "lock.txt")
writeLines(c("# a comment", "snapshot 2026-01-01", "aplant 1.0-1 - archive", "bplant 2.0 - snapshot"), lockfile)
repo <- paste0("file://", file.path(top, "repo"))
fetched <- function(lock, d) fetch_packages(lock, repo, file.path(top, d), tries = 1L)
# library_problems reads what installed.packages gives, less the packages R brings
inst <- function() {
  x <- as.data.frame(utils::installed.packages(lib, noCache = TRUE), stringsAsFactors = FALSE)
  rownames(x) <- NULL
  x
}

lock <- read_packages(lockfile)
file <- fetched(lock, "one")
stopifnot(nrow(lock) == 2, all(file.exists(file)), length(refused_archives(lock, file)) == 0)
fill_packages(lockfile, lock, sha256(file))
lock <- read_packages(lockfile)
stopifnot(all(grepl("^[0-9a-f]{64}$", lock$sha256)), readLines(lockfile)[[1]] == "# a comment",
          length(refused_archives(lock, file)) == 0)
stopifnot(install_archives(file, lib), length(library_problems(lock, inst(), TRUE)) == 0)

cat("x", file = file[[2]], append = TRUE)                      # one byte more
stopifnot(identical(grepl("^bplant 2.0: sha256", refused_archives(lock, file)), TRUE))
gone <- transform(lock, version = c("1.0-1", "9.9"))            # a version the snapshot does not have
stopifnot(identical(refused_archives(gone, fetched(gone, "two")), "bplant 9.9: the snapshot did not serve it"))
stopifnot(identical(library_problems(gone, inst(), FALSE), "bplant: locked 9.9, installed 2.0"))
stopifnot(identical(library_problems(lock[1, ], inst(), TRUE), "bplant 2.0: installed, not in the lock"))
stopifnot(identical(library_problems(rbind(lock, transform(lock[1, ], package = "cplant")), inst(), TRUE),
                    "cplant: locked 1.0-1, not installed"))
unlink(top, recursive = TRUE)
cat("r_packages.R: other bytes, a missing archive, another version and an unlisted package are refused\n")
