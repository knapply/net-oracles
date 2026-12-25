# An oracle script (oracles/r_<tool>.R) takes no arguments and writes reference outputs as soon as it runs, so
# one started with an argument stops here, before it writes: harness/unit.py refused_arguments. A program that
# sources a script to serve it (runner/adapters/host.R, sizes/r_timed.R) keeps its own arguments.
local({
  own <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  args <- commandArgs(TRUE)
  if (length(own) == 1L && length(args) > 0L && grepl("^r_[A-Za-z0-9_]+[.]R$", basename(own)) &&
      basename(dirname(normalizePath(own))) == "oracles") {
    message("unknown argument ", paste(args, collapse = " "), ": an oracle script takes none; run without, it ",
            "writes its reference outputs. Nothing was written.")
    quit(status = 2)
  }
})

# Whether the manifest declares entry `spec` undefined for `oracle` on the real small network
# `name`: `undefined_on` names it, or `undefined_when` names one of its tags (`directed` or
# `undirected` included), the meaning of harness/common.py declared_skip. Such a pair is not
# run, because the tool refuses the input or does not end. The older fixtures keep running
# every pair, as before. `dir` is the fixtures directory, whose meta.json gives the tags.
declared_skip <- function(spec, oracle, name,
                          dir = Sys.getenv("NETORACLES_FIXTURES_DIR", "fixtures")) {
  if (!startsWith(name, "real_small_")) return(FALSE)
  o <- spec$oracles[[oracle]]
  if (is.null(o)) return(FALSE)
  if (name %in% unlist(o$undefined_on)) return(TRUE)
  when <- unlist(o$undefined_when)
  if (length(when) > 0L && any(fixture_tags(name, dir) %in% when)) return(TRUE)
  size_skip(spec, oracle, name, dir)
}

# Whether the oracle's `size_limit` keeps it off the real small network `name` (n nodes, m edge
# rows; nodes, edges, nm = n * m, n_plus_m = n + m), harness/common.py size_skip. Its
# `size_reason` gives the measured peak.
size_skip <- function(spec, oracle, name,
                      dir = Sys.getenv("NETORACLES_FIXTURES_DIR", "fixtures")) {
  if (!startsWith(name, "real_small_")) return(FALSE)
  sl <- spec$oracles[[oracle]]$size_limit
  if (is.null(sl)) return(FALSE)
  s <- paste(readLines(file.path(dir, name, "meta.json"), warn = FALSE), collapse = "\n")
  nm <- regmatches(s, regexec('"n"[[:space:]]*:[[:space:]]*([0-9]+)', s))[[1]]
  if (length(nm) < 2L) stop("meta.json of ", name, ": no node count")
  n <- as.numeric(nm[2])
  m <- length(readLines(file.path(dir, name, "edges.csv"), warn = FALSE)) - 1
  lim <- function(k) if (is.null(sl[[k]])) Inf else as.numeric(sl[[k]])
  n > lim("nodes") || m > lim("edges") || n * m > lim("nm") || n + m > lim("n_plus_m")
}

# Whether the side's `only_on` leaves this graph out (`o`: its manifest block, `n`: the graph's nodes), the
# meaning of harness/common.py elsewhere: `random_graphs` beside `only_on` names the tags of the graphs outside
# the committed corpus on which it answers too, `small` being at most 20 nodes.
elsewhere <- function(o, name, n, dir = Sys.getenv("NETORACLES_FIXTURES_DIR", "fixtures")) {
  if (is.null(o$only_on) || name %in% unlist(o$only_on)) return(FALSE)
  want <- unlist(o$random_graphs)
  if (is.null(want) || file.exists(file.path("fixtures", name, "meta.json"))) return(TRUE)
  !all(want %in% c(fixture_tags(name, dir), if (n <= 20) "small"))
}

# The tags of a fixture's meta.json and its direction, read without a JSON dependency (the file
# holds one flat `tags` list and a `directed` flag).
fixture_tags <- function(name, dir) {
  s <- paste(readLines(file.path(dir, name, "meta.json"), warn = FALSE), collapse = "\n")
  t <- regmatches(s, regexec('"tags"[[:space:]]*:[[:space:]]*\\[([^]]*)\\]', s))[[1]]
  d <- regmatches(s, regexec('"directed"[[:space:]]*:[[:space:]]*(true|false)', s))[[1]]
  if (length(t) < 2L || length(d) < 2L) stop("meta.json of ", name, ": no tags or no directed flag")
  tags <- regmatches(t[2], gregexpr('"[^"]*"', t[2]))[[1]]
  c(gsub('"', "", tags), if (d[2] == "true") "directed" else "undirected")
}

# The line of a cell the tool ended in an error on: the tool, the entry, the fixture and the error on one
# line, as harness/unit.py CELL_DECLINED reads it (the fuzz) and harness/sizes/run_sized.py REJECT.
refused_line <- function(oracle, variant, name, err) {
  why <- substr(trimws(gsub("[[:space:]]+", " ", conditionMessage(err))), 1L, 200L)
  message(sprintf("  refused [%s]: %s on %s: %s", oracle, variant, name, why))
}

# decline(why) is the NULL of a cell the script does not ask the tool for, with its reason;
# declined_line prints it for the cell just run, if there is one.
said <- new.env()
decline <- function(why) {
  said$why <- why
  NULL
}
declined_line <- function(oracle, variant, name) {
  if (!is.null(said$why)) message(sprintf("  declined [%s]: %s on %s: %s", oracle, variant, name, said$why))
  said$why <- NULL
}

# The graph without its weights. A weighted network without edges has no weight attribute to delete,
# which igraph refuses with an error.
without_weight <- function(g) {
  if ("weight" %in% igraph::edge_attr_names(g)) igraph::delete_edge_attr(g, "weight") else g
}
