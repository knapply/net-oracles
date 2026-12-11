#!/usr/bin/env Rscript
# Golden values from R igraph (Csardi and Nepusz 2006) for the directed size-4
# motif census (manifest/motifs_directed4.yaml):
# igraph::motifs(g, 4) on the simple digraph. It returns NA for the 19
# isoclasses that are not weakly connected; they are dropped, leaving the 199
# connected classes in igraph's id order. igraph is run as a black box.
#
#   Rscript oracles/r_motifs_directed4.R
#
# Run from the repository root.

suppressPackageStartupMessages(library(igraph))

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "motifs_directed4.yaml"))

read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")), directed = get("directed") == "true")
}

applies <- function(spec, fx) TRUE

# The fixture; for a directed one, the motif counts of its simple graph (classes igraph does
# not count, NA, dropped), which every entry of the area writes.
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  values <- NULL
  if (meta$directed) {
    g <- igraph::make_empty_graph(n = meta$n, directed = TRUE)
    if (nrow(e)) g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    g <- igraph::simplify(g)
    counts_by_class <- igraph::motifs(g, 4)
    values <- counts_by_class[!is.na(counts_by_class)]
  }
  weighted <- "weight" %in% names(e)
  list(name = name, n = meta$n, directed = meta$directed, weighted = weighted,
       from = e$from, to = e$to, weight = if (weighted) e$weight else rep(1, nrow(e)),
       values = values)
}

write_values <- function(oracle, fixture, variant, values) {
  out <- file.path(golden_dir, oracle, fixture)
  dir.create(out, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", formatC(as.numeric(values), digits = 17, format = "g")),
             file.path(out, paste0(variant, ".csv")))
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")),
           function(variant, spec, fx) fx$values)
