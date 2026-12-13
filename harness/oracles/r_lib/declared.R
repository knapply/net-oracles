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
  length(when) > 0L && any(fixture_tags(name, dir) %in% when)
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
