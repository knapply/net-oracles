#!/usr/bin/env Rscript
# R adapter host: serves the adapter protocol for the units of R oracle scripts.
#
#   Rscript runner/adapters/host.R SCRIPT [SCRIPT ...] TOOL
#
# Each SCRIPT is an R oracle script of harness/oracles/ whose loop is
# run_oracle(ORACLE, VERSION, compute): its last lines register with this host
# (unit_register, below) where they would loop on their own. TOOL is the tool
# that is served; every script must register a unit of it, with one version
# line. Each script is sourced into its own environment, and its own functions
# do the work: load_fixture reads the graph, compute gives the rows of one
# cell and write_values formats them, so a golden text answered here is what
# the script writes when it runs on its own. An entry is answered by the
# script whose compute gives a value for it; two values for one cell are an
# error.
#
# Protocol 1, JSON lines on stdin and stdout (stderr is the log):
#   hello  tool, version (the VERSION line), pid, threads, packages
#   load   path = the fixture's edges.csv; the load proof is of the parsed
#          fixture (node and edge counts, the degree digest and the edge
#          digest of the verify lane), computed here from what load_fixture read
#   call   entry = a manifest key that lists TOOL; a NULL value, an entry that
#          does not apply and an error of the tool are `unsupported`
#   fetch  the golden text of the cell, when the request offers `golden`.
#          Flat values in a comparison mode are not served here: the driver
#          reads the golden text with its one parser
#   calib  noop, sleep_200ms, spin
#
# Requests are parsed with the yaml package (a JSON line is YAML), so no
# package beyond the scripts' own is needed. Regular R output is diverted to
# stderr; the protocol goes to a connection on the original stdout. Linux and
# macOS only (/dev/stdout).

args <- commandArgs(TRUE)
if (length(args) < 2L) stop("usage: host.R SCRIPT [SCRIPT ...] TOOL")
scripts <- normalizePath(args[-length(args)])
tool <- args[length(args)]

proto <- file("/dev/stdout", open = "wb", raw = TRUE)
sink(stderr(), type = "output")

json_string <- function(s) {
  s <- gsub("\\", "\\\\", s, fixed = TRUE)
  s <- gsub("\"", "\\\"", s, fixed = TRUE)
  s <- gsub("\n", "\\n", s, fixed = TRUE)
  s <- gsub("\r", "\\r", s, fixed = TRUE)
  s <- gsub("\t", "\\t", s, fixed = TRUE)
  paste0("\"", gsub("[[:cntrl:]]", " ", s), "\"")
}

# A flat named list of strings, numbers, logicals, or (one level) named lists of strings.
json <- function(x) {
  one <- function(v) {
    if (is.list(v)) return(json(v))
    if (is.character(v)) return(json_string(v[1]))
    if (is.logical(v)) return(if (isTRUE(v)) "true" else "false")
    if (inherits(v, "AsIs") || length(v) > 1L) {
      return(paste0("[", paste(formatC(unclass(v), digits = 17, format = "g"), collapse = ", "), "]"))
    }
    if (is.integer(v)) return(format(v))
    formatC(v, digits = 17, format = "g")
  }
  paste0("{", paste(vapply(names(x), function(k) paste0(json_string(k), ": ", one(x[[k]])), ""),
                    collapse = ", "), "}")
}

send <- function(x) {
  writeBin(charToRaw(paste0(json(x), "\n")), proto)
  flush(proto)
}

sha256_raw <- function(bytes) {
  f <- tempfile()
  on.exit(unlink(f))
  writeBin(bytes, f)
  if (exists("sha256sum", envir = asNamespace("tools"), inherits = FALSE)) {
    unname(get("sha256sum", envir = asNamespace("tools"))(f))
  } else {
    sub(" .*", "", system2("sha256sum", shQuote(f), stdout = TRUE))
  }
}

u32 <- function(x) writeBin(as.integer(x), raw(), size = 4L, endian = "little")

# runner.known.digest_degrees: the ascending degree sequence as little-endian u32.
degree_digest <- function(fx) {
  d <- tabulate(c(fx$from, fx$to) + 1L, nbins = max(fx$n, 1L))
  if (fx$n == 0L) d <- integer(0)
  sha256_raw(u32(sort(d)))
}

# runner.graphio.edge_digest: the flags, then the edges sorted, each as two u32 (an undirected
# edge with its smaller endpoint first) and its weight as an f64 when weighted.
edge_digest <- function(fx) {
  a <- fx$from
  b <- fx$to
  if (!fx$directed) {
    lo <- pmin(a, b)
    b <- pmax(a, b)
    a <- lo
  }
  w <- if (fx$weighted) fx$weight + 0 else rep(0, length(a))
  o <- order(a, b, w)
  con <- rawConnection(raw(0), "wb")
  on.exit(close(con))
  writeBin(charToRaw(sprintf("edges 1\n%d %d\n", as.integer(fx$directed), as.integer(fx$weighted))), con)
  for (i in o) {
    writeBin(c(as.integer(a[i]), as.integer(b[i])), con, size = 4L, endian = "little")
    if (fx$weighted) writeBin(as.numeric(w[i]), con, size = 8L, endian = "little")
  }
  sha256_raw(rawConnectionValue(con))
}

# units: one per script that registered TOOL; env is the script's own environment (its
# manifest, load_fixture, applies, write_values and the directories they read)
units <- list()
registering <- NULL
unit_register <- function(oracle, version, compute) {
  if (identical(oracle, tool)) {
    units[[length(units) + 1L]] <<- list(version = version, compute = compute, env = registering,
                                         fx = NULL)
  }
  invisible(NULL)
}

setwd(dirname(dirname(scripts[1])))      # the scripts run from harness/
sys.source(file.path("oracles", "r_lib", "declared.R"), envir = globalenv())   # declared_skip
started <- tryCatch({
  for (script in scripts) {
    before <- length(units)
    registering <- new.env(parent = globalenv())
    sys.source(script, envir = registering)
    if (length(units) == before) stop(sprintf("%s registers no unit of %s", basename(script), tool))
  }
  versions <- unique(vapply(units, function(u) paste(u$version, collapse = "\n"), ""))
  if (length(versions) != 1L) {
    stop(sprintf("the scripts of %s give different version lines: %s", tool, paste(versions, collapse = " | ")))
  }
  NULL
}, error = function(err) conditionMessage(err))

stdin_con <- file("stdin", open = "r")
if (!is.null(started)) {
  message("host.R: ", started)
  while (length(readLines(stdin_con, n = 1L)) > 0L) {
    send(list(ok = FALSE, missing_tool = substr(started, 1L, 250L)))
  }
  quit(status = 0)
}

held <- list()
counter <- 0L
packages <- function() {
  out <- list(R = paste(R.version$major, R.version$minor, sep = "."))
  for (p in setdiff(loadedNamespaces(), c("base", "stats", "utils", "methods", "graphics", "grDevices",
                                          "datasets", "tools", "compiler", "parallel", "grid", "splines",
                                          "stats4", "tcltk"))) {
    out[[p]] <- format(utils::packageVersion(p))
  }
  out[order(names(out))]
}

golden_text <- function(env, variant, values) {
  keep <- get("golden_dir", envir = env)
  d <- tempfile()
  assign("golden_dir", d, envir = env)
  on.exit({
    assign("golden_dir", keep, envir = env)
    unlink(d, recursive = TRUE)
  })
  get("write_values", envir = env)("o", "f", variant, values)
  f <- file.path(d, "o", "f", paste0(variant, ".csv"))
  rawToChar(readBin(f, raw(), file.info(f)$size))
}

repeat {
  line <- readLines(stdin_con, n = 1L)
  if (length(line) == 0L) break
  req <- tryCatch(yaml::yaml.load(line), error = function(err) NULL)
  if (is.null(req) || is.null(req$op)) {
    send(list(ok = FALSE, error = "bad request"))
    next
  }
  answer <- tryCatch({
    if (req$op == "hello") {
      list(ok = TRUE, tool = tool, version = units[[1L]]$version, pid = Sys.getpid(), threads = 1L,
           packages = packages())
    } else if (req$op == "load") {
      t0 <- proc.time()[["elapsed"]]
      d <- dirname(normalizePath(req$path))
      proofs <- character(0)
      for (i in seq_along(units)) {
        assign("fixtures_dir", dirname(d), envir = units[[i]]$env)
        units[[i]]$fx <- get("load_fixture", envir = units[[i]]$env)(basename(d))
        proofs <- c(proofs, paste(units[[i]]$fx$n, length(units[[i]]$fx$from), degree_digest(units[[i]]$fx),
                                  edge_digest(units[[i]]$fx)))
      }
      if (length(unique(proofs)) != 1L) stop("the scripts of ", tool, " read ", basename(d), " differently")
      fx <- units[[1L]]$fx
      list(ok = TRUE, loaded_n = as.integer(fx$n), loaded_m = length(fx$from),
           degree_digest = degree_digest(fx), edge_digest = edge_digest(fx),
           seconds = proc.time()[["elapsed"]] - t0, proof = "parsed")
    } else if (req$op == "call") {
      # the units whose manifest lists TOOL for the entry and whose entry applies to the fixture
      listed <- FALSE
      able <- list()
      for (u in units) {
        spec <- get("manifest", envir = u$env)[[req$entry]]
        if (is.null(spec) || !(tool %in% names(spec$oracles))) next
        listed <- TRUE
        if (get("applies", envir = u$env)(spec, u$fx)) able[[length(able) + 1L]] <- c(u, list(spec = spec))
      }
      name <- units[[1L]]$fx$name
      if (!listed) {
        list(ok = FALSE, unsupported = sprintf("the manifest does not list %s for %s", tool, req$entry))
      } else if (length(able) == 0L) {
        list(ok = FALSE, unsupported = sprintf("%s does not apply to %s", req$entry, name))
      } else if (declared_skip(able[[1L]]$spec, tool, name, get("fixtures_dir", envir = able[[1L]]$env))) {
        # as the scripts' own loop (harness/unit.R): a pair declared undefined on a real small
        # network is not run there, so it is not run here either
        o <- able[[1L]]$spec$oracles[[tool]]
        sized <- size_skip(able[[1L]]$spec, tool, name, get("fixtures_dir", envir = able[[1L]]$env))
        reason <- if (sized) o$size_reason else o$undefined_reason
        list(ok = FALSE, unsupported = substr(paste0(if (sized) "over its size_limit on " else "declared undefined on ",
                                                     name, ": ", if (is.null(reason)) "" else reason), 1L, 240L))
      } else {
        refused <- NULL
        loops <- max(1L, as.integer(if (is.null(req$loops)) 1L else req$loops))
        inner <- numeric(loops)
        v <- NULL
        from <- NULL
        for (u in able) {
          got <- NULL
          for (i in seq_len(loops)) {
            t0 <- proc.time()[["elapsed"]]
            got <- tryCatch(suppressWarnings(u$compute(req$entry, u$spec, u$fx)), error = function(err) {
              refused <<- conditionMessage(err)
              NULL
            })
            if (is.null(from)) inner[i] <- proc.time()[["elapsed"]] - t0
          }
          if (!is.null(got)) {
            if (!is.null(from)) stop("two scripts of ", tool, " give a value for ", req$entry)
            v <- got
            from <- u
            inner_of <- inner
          }
        }
        if (!is.null(v)) {
          counter <- counter + 1L
          token <- sprintf("t%d", counter)
          held <- list()
          held[[token]] <- golden_text(from$env, req$entry, v)
          out <- list(ok = TRUE, token = token, fn = req$entry)
          out$inner_s <- I(inner_of)
          out
        } else if (!is.null(refused)) {
          list(ok = FALSE, unsupported = substr(paste("refused:", refused), 1L, 240L))
        } else {
          list(ok = FALSE, unsupported = "no value")
        }
      }
    } else if (req$op == "fetch") {
      text <- held[[req$token]]
      if (is.null(text)) {
        list(ok = FALSE, error = "unknown token")
      } else if (!isTRUE(req$golden)) {
        list(ok = FALSE, error = "this host answers the golden text only (offer golden)")
      } else {
        list(ok = TRUE, len = max(0L, lengths(regmatches(text, gregexpr("\n", text))) - 1L), golden = text)
      }
    } else if (req$op == "calib") {
      t0 <- proc.time()[["elapsed"]]
      if (req$kind == "sleep_200ms") Sys.sleep(0.2)
      if (req$kind == "spin") { x <- 1; for (i in seq_len(2e6)) x <- x * 1.0000001 + 1e-9 }
      if (!(req$kind %in% c("noop", "sleep_200ms", "spin"))) stop("unknown calib kind ", req$kind)
      counter <- counter + 1L
      out <- list(ok = TRUE, token = sprintf("c%d", counter))
      out$inner_s <- I(proc.time()[["elapsed"]] - t0)
      out
    } else {
      list(ok = FALSE, error = sprintf("unknown op %s", req$op))
    }
  }, error = function(err) list(ok = FALSE, error = substr(conditionMessage(err), 1L, 250L)))
  send(answer)
}
