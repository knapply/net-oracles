#!/usr/bin/env Rscript
# Installs the R packages of tools/locks/r.txt from its dated CRAN snapshot
# (Linux binaries where the snapshot has them, with their system libraries),
# installs any package the snapshot has at another version from the CRAN
# archive at the locked version, and checks every installed version against
# the lock.
#
#   Rscript tools/r_install.R [LOCK] [--report FILE] [--system tools/locks/r-system.txt]
#
# Exit 1 when R or a package is missing or at another version than the lock
# says; each one is named. The report (tab-separated: package, locked,
# installed) lists every package either way. With --system, on Linux, the
# runner image (/etc/os-release) and the system libraries the packages link
# (GEOS, as sf reports it) are held to that file too, and listed in the report:
# they come from the distribution, not from the snapshot.
#
# With --packages tools/locks/r-packages.txt (every package with its sha256): pak comes from the snapshot at
# the locked version, not from its own site; on Linux, once pak has installed the system libraries and the
# packages, every locked archive is fetched from the snapshot, held to its sha256 and installed over pak's
# copy, so the library is those bytes; and a package installed at another version, missing, or not in the
# lock fails (r_packages.R). macOS and Windows get other binaries: there the versions are checked. A hash the
# lock does not know yet (`-`) is named; --fill writes it into the lock (the oracles workflow's r-lock job).
args <- commandArgs(trailingOnly = TRUE)
option <- function(name) {
  if (!(name %in% args)) return(NULL)
  i <- match(name, args)
  v <- args[[i + 1]]
  args <<- args[-c(i, i + 1)]
  v
}
report <- option("--report")
system_file <- option("--system")
packages_file <- option("--packages")
fill <- "--fill" %in% args
args <- setdiff(args, "--fill")
linux <- Sys.info()[["sysname"]] == "Linux"
wrong <- character()                              # what is not as r-packages.txt says
rows <- NULL
if (!is.null(packages_file)) {
  source("tools/r_packages.R")
  rows <- read_packages(packages_file)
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

archives <- file.path(tempdir(), "r-archives")
if (!requireNamespace("pak", quietly = TRUE)) {
  if (linux && !is.null(rows)) {
    own <- rows[rows$package == "pak", ]
    f <- fetch_packages(own, repo, archives)
    no <- refused_archives(own, f)
    if (length(no)) stop(no)
    install_archives(f)
  } else {
    install.packages("pak")                       # of the dated snapshot (options(repos) above)
  }
}
Sys.setenv(PKG_SYSREQS = "true")
refs <- ifelse(startsWith(src, "github:"), sub("^github:", "", src), pkgs)[pkgs != "pak"]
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

# The bytes of the lock over what pak installed (Linux: the archives the hashes are of).
if (!is.null(rows)) {
  if (linux) {
    ours <- rows[!startsWith(rows$source, "github:") & rows$source != "cdn", ]
    files <- fetch_packages(ours, repo, archives)
    wrong <- refused_archives(ours, files)
    sums <- setNames(rep("", nrow(rows)), rows$package)
    sums[ours$package[file.exists(files)]] <- sha256(files[file.exists(files)])
    # R itself: the .deb that r-lib/actions/setup-r downloaded and installed
    deb <- file.path(Sys.getenv("RUNNER_TEMP"), sprintf("r-%s_1_amd64.deb", r_version))
    own <- rows[rows$package == "R", ]
    if (file.exists(deb)) {
      sums[["R"]] <- sha256(deb)
      if (own$sha256 != "-" && own$sha256 != sums[["R"]])
        wrong <- c(wrong, sprintf("R %s: sha256 %s, the lock has %s", own$version, sums[["R"]], own$sha256))
    } else {
      message("R's own package is not at ", deb, ": its sha256 is not checked")
    }
    if (!length(wrong) && !install_archives(files[ours$package != "pak"])) wrong <- "R CMD INSTALL of the locked archives failed"
    for (k in which(startsWith(rows$source, "github:"))) {
      at <- tryCatch(utils::packageDescription(rows$package[[k]])$RemoteSha, error = function(e) NULL)
      if (!identical(at, sub("^.*@", "", rows$source[[k]])))
        wrong <- c(wrong, sprintf("%s: installed from commit %s, the lock has %s", rows$package[[k]],
                                  if (is.null(at)) "(none recorded)" else at, rows$source[[k]]))
    }
    if (any(rows$sha256 == "-")) message(sum(rows$sha256 == "-"), " of ", nrow(rows), " archives have no sha256 in ",
                                         packages_file, " yet", if (fill) ": written now")
    if (fill && !length(wrong)) fill_packages(packages_file, rows, unname(sums[rows$package]))
  }
  lib_now <- as.data.frame(utils::installed.packages(noCache = TRUE), stringsAsFactors = FALSE)
  wrong <- c(wrong, library_problems(rows[rows$package != "R", ], lib_now, complete = linux))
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

# The system the snapshot's Linux binaries and their apt libraries come from (tools/locks/r-system.txt).
if (!is.null(system_file)) {
  if (Sys.info()[["sysname"]] != "Linux") {
    message("system pin (", system_file, "): Linux only, not checked on ", Sys.info()[["sysname"]])
  } else {
    sl <- trimws(sub("#.*$", "", readLines(system_file)))
    sf_ <- strsplit(sl[nzchar(sl)], "[[:space:]]+")
    sys_want <- setNames(vapply(sf_, `[[`, "", 2), vapply(sf_, `[[`, "", 1))
    osr <- tryCatch(readLines("/etc/os-release"), error = function(e) character())
    osv <- function(k) sub(sprintf('^%s="?([^"]*)"?$', k), "\\1", grep(sprintf("^%s=", k), osr, value = TRUE))
    image_now <- paste(c(osv("ID"), osv("VERSION_ID")), collapse = "-")
    deb_version <- function(p) tryCatch(system2("dpkg-query", c("-W", "-f", shQuote("${Version}"), p), stdout = TRUE,
                                                stderr = FALSE), error = function(e) "", warning = function(w) "")
    # the library R's linear algebra really loads, links followed: the distribution's OpenBLAS, or another
    blas_file <- normalizePath(extSoftVersion()[["BLAS"]], mustWork = FALSE)
    message("BLAS: ", blas_file, "; LAPACK ", La_version(), ": ", La_library())
    sys_have <- vapply(names(sys_want), function(k) {
      v <- if (k == "image") image_now
           else if (k == "GEOS") tryCatch(as.character(sf::sf_extSoftVersion()[["GEOS"]]), error = function(e) "")
           else if (k == "GLPK") deb_version("libglpk40")
           else if (k == "OpenBLAS") if (grepl("openblas", blas_file)) deb_version("libopenblas0-pthread") else blas_file
           else ""
      if (length(v) == 1 && nzchar(v)) v else "(unknown)"
    }, "")
    sys_same <- sys_want == sys_have
    bad <- c(bad, sprintf("%s: pinned %s (%s), found %s", names(sys_want)[!sys_same], sys_want[!sys_same],
                          system_file, sys_have[!sys_same]))
    tab <- rbind(tab, data.frame(package = names(sys_want), locked = unname(sys_want), installed = unname(sys_have)))
  }
}
bad <- c(bad, wrong)
print(tab, row.names = FALSE)
if (!is.null(report)) write.table(tab, report, sep = "\t", quote = FALSE, row.names = FALSE)
if (length(bad)) {
  message("Not as locked (", length(bad), "):")
  for (b in bad) message("  ", b)
  quit(status = 1)
}
message("every R package as locked (snapshot ", snapshot, ")", if (!is.null(rows)) sprintf("; %d packages in all", nrow(rows)))
