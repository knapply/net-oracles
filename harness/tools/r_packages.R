# The R packages of tools/locks/r-packages.txt as bytes: fetched from the dated snapshot, held to their
# sha256 and installed (sourced by tools/r_install.R; its planted faults are tools/r_packages_test.R).

read_packages <- function(file) {
  lines <- trimws(sub("#.*$", "", readLines(file)))
  f <- strsplit(lines[nzchar(lines)], "[[:space:]]+")
  f <- f[lengths(f) == 4]
  data.frame(package = vapply(f, `[[`, "", 1), version = vapply(f, `[[`, "", 2),
             sha256 = vapply(f, `[[`, "", 3), source = vapply(f, `[[`, "", 4))
}

sha256 <- function(files) {
  if (exists("sha256sum", asNamespace("tools"))) return(unname(tools::sha256sum(files)))
  sub(" .*$", "", system2("sha256sum", shQuote(files), stdout = TRUE))
}

# The archives of the lock's rows, in `dir`: from the snapshot, else from its CRAN archive.
fetch_packages <- function(lock, repo, dir, tries = 4L) {
  dir.create(dir, recursive = TRUE, showWarnings = FALSE)
  name <- sprintf("%s_%s.tar.gz", lock$package, lock$version)
  file <- file.path(dir, name)
  at <- sprintf("%s/src/contrib/%s%s", repo,
                ifelse(lock$source == "archive", sprintf("Archive/%s/", lock$package), ""), name)
  for (i in seq_len(tries)) {
    for (k in which(!file.exists(file))) {
      part <- paste0(file[[k]], ".part")
      ok <- tryCatch(utils::download.file(at[[k]], part, mode = "wb", quiet = TRUE) == 0,
                     error = function(e) FALSE, warning = function(w) FALSE)
      if (ok) file.rename(part, file[[k]]) else unlink(part)
    }
    if (all(file.exists(file))) break
    if (i < tries) Sys.sleep(5 * i)
  }
  file
}

# What is wrong with the fetched archives: one line per package that is missing or has other bytes.
# A row whose hash is `-` is not known yet and is not wrong.
refused_archives <- function(lock, file) {
  have <- rep("", length(file))
  there <- file.exists(file)
  if (any(there)) have[there] <- sha256(file[there])
  c(sprintf("%s %s: the snapshot did not serve it", lock$package, lock$version)[!there],
    sprintf("%s %s: sha256 %s, the lock has %s", lock$package, lock$version, have,
            lock$sha256)[there & lock$sha256 != "-" & have != lock$sha256])
}

# Every archive in one R CMD INSTALL, over whatever the library holds; TRUE when it succeeded.
install_archives <- function(file, lib = .libPaths()[[1]]) {
  system2(file.path(R.home("bin"), "R"),
          c("CMD", "INSTALL", "--no-docs", paste0("--library=", shQuote(lib)), shQuote(file))) == 0
}

# The installed packages against the lock: `complete` also wants every one of them there, and nothing else.
library_problems <- function(lock, installed, complete) {
  own <- installed[is.na(installed$Priority), , drop = FALSE]
  have <- setNames(own$Version, own$Package)
  want <- setNames(lock$version, lock$package)
  both <- intersect(names(want), names(have))
  other <- both[!vapply(both, function(p) package_version(want[[p]]) == package_version(have[[p]]), NA)]
  out <- if (length(other)) sprintf("%s: locked %s, installed %s", other, want[other], have[other])
  if (complete) {
    gone <- setdiff(names(want), names(have))
    more <- setdiff(names(have), names(want))
    out <- c(out, if (length(gone)) sprintf("%s: locked %s, not installed", gone, want[gone]),
             if (length(more)) sprintf("%s %s: installed, not in the lock", more, have[more]))
  }
  out
}

# Writes the hashes of the rows that have none into the lock file; the other lines stay as they are.
fill_packages <- function(file, lock, sums) {
  lines <- readLines(file)
  for (k in which(lock$sha256 == "-" & nzchar(sums))) {
    old <- sprintf("%s %s - %s", lock$package[[k]], lock$version[[k]], lock$source[[k]])
    lines[lines == old] <- sprintf("%s %s %s %s", lock$package[[k]], lock$version[[k]], sums[[k]], lock$source[[k]])
  }
  writeLines(lines, file)
}
