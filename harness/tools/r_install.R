#!/usr/bin/env Rscript
# Installs the R packages of tools/locks/r.txt from its dated CRAN snapshot
# (Linux binaries where the snapshot has them, with their system libraries),
# installs any package the snapshot has at another version from the CRAN
# archive at the locked version, and checks every installed version against
# the lock.
#
#   Rscript tools/r_install.R [LOCK] [--report FILE]
#
# Exit 1 when R or a package is missing or at another version than the lock
# says; each one is named. The report (tab-separated: package, locked,
# installed) lists every package either way.
args <- commandArgs(trailingOnly = TRUE)
report <- NULL
if ("--report" %in% args) {
  i <- match("--report", args)
  report <- args[[i + 1]]
  args <- args[-c(i, i + 1)]
}
lock_file <- if (length(args)) args[[1]] else "tools/locks/r.txt"
lines <- trimws(sub("#.*$", "", readLines(lock_file)))
lines <- lines[nzchar(lines)]
fields <- strsplit(lines, "[[:space:]]+")
key <- vapply(fields, `[[`, "", 1)
snapshot <- fields[[match("snapshot", key)]][[2]]
r_version <- fields[[match("R", key)]][[2]]
pk <- fields[!key %in% c("snapshot", "R")]
pkgs <- vapply(pk, `[[`, "", 1)
want <- setNames(vapply(pk, `[[`, "", 2), pkgs)
src <- setNames(vapply(pk, function(f) if (length(f) >= 3) f[[3]] else "", ""), pkgs)

distro <- tryCatch({
  os <- readLines("/etc/os-release")
  sub('^VERSION_CODENAME="?([^"]*)"?$', "\\1", grep("^VERSION_CODENAME=", os, value = TRUE))
}, error = function(e) "")
base <- "https://packagemanager.posit.co/cran"
repo <- if (nzchar(distro)) sprintf("%s/__linux__/%s/%s", base, distro, snapshot) else sprintf("%s/%s", base, snapshot)
message("CRAN snapshot: ", repo)
options(repos = c(CRAN = repo), Ncpus = max(1L, parallel::detectCores()))
# The package manager serves Linux binaries only to a user agent naming R's version and platform.
options(HTTPUserAgent = sprintf("R/%s R (%s)", getRversion(),
                                paste(getRversion(), R.version$platform, R.version$arch, R.version$os)))

if (!requireNamespace("pak", quietly = TRUE)) {
  install.packages("pak", repos = sprintf("https://r-lib.github.io/p/pak/stable/%s/%s/%s",
                                          .Platform$pkgType, R.Version()$os, R.Version()$arch))
}
Sys.setenv(PKG_SYSREQS = "true")
refs <- ifelse(startsWith(src, "github:"), sub("^github:", "", src), pkgs)
ok <- tryCatch({ pak::pkg_install(unname(refs), upgrade = FALSE, ask = FALSE); TRUE },
               error = function(e) { message("pak: ", conditionMessage(e)); FALSE })
if (!ok) {
  # one at a time, so that one failure does not stop the rest
  for (r in refs) tryCatch(pak::pkg_install(r, upgrade = FALSE, ask = FALSE),
                           error = function(e) message("NOT INSTALLED ", r, ": ", conditionMessage(e)))
}

installed_version <- function(p) tryCatch(as.character(utils::packageVersion(p)), error = function(e) "")
# A package the snapshot carries at another version than the lock is installed
# at the locked version from the CRAN archive (pak `pkg@version`), so the lock,
# not the snapshot date, decides every version.
for (p in pkgs[want != "-" & !startsWith(src, "github:")]) {
  v <- installed_version(p)
  if (!nzchar(v) || package_version(v) != package_version(want[[p]])) {
    message("pinning ", p, " ", want[[p]], " from the CRAN archive (snapshot has ", if (nzchar(v)) v else "none", ")")
    tryCatch(pak::pkg_install(sprintf("%s@%s", p, want[[p]]), upgrade = FALSE, ask = FALSE),
             error = function(e) message("NOT PINNED ", p, ": ", conditionMessage(e)))
  }
}

have <- vapply(pkgs, function(p) {
  v <- tryCatch(as.character(utils::packageVersion(p)), error = function(e) "")
  if (nzchar(v)) v else "(missing)"
}, "")
# CRAN versions are compared as package_version, so "1.1-3" equals "1.1.3".
same <- mapply(function(w, h) {
  w == "-" && h != "(missing)" || h != "(missing)" && package_version(h) == package_version(w)
}, want, have)
r_now <- paste(R.version$major, R.version$minor, sep = ".")
bad <- c(if (r_now != r_version) sprintf("R: locked %s, running %s", r_version, r_now),
         sprintf("%s: locked %s, installed %s", pkgs[!same], want[!same], have[!same]))
tab <- data.frame(package = c("R", pkgs), locked = c(r_version, want), installed = c(r_now, have))
print(tab, row.names = FALSE)
if (!is.null(report)) write.table(tab, report, sep = "\t", quote = FALSE, row.names = FALSE)
if (length(bad)) {
  message("Not as locked (", length(bad), "):")
  for (b in bad) message("  ", b)
  quit(status = 1)
}
message("every R package as locked (snapshot ", snapshot, ")")
