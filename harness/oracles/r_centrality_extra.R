#!/usr/bin/env Rscript
# Golden values from sna (Butts 2008) for weighted load centrality (Goh,
# Kahng, and Kim 2001) (manifest/centrality_extra.yaml).
#
#   Rscript oracles/r_centrality_extra.R
#
# Requires the sna and yaml packages. Run from the repository root.
#
# sna::loadcent(ignore.eval = FALSE) reads the edge values as lengths and
# splits each packet equally among the next nodes on shortest paths towards
# its target; it also credits the packet's own source and target. The
# manifest's load splits the packet backwards among predecessors and credits
# interior nodes only, so the script removes the endpoint credit (one per
# node it reaches, one per node reaching it, and one for the node itself)
# and, in a digraph, runs sna on the transpose: the forward split of every
# packet of the transpose is the backward split of the same packet here.

suppressPackageStartupMessages(library(sna))

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "centrality_extra.yaml"))

write_values <- function(oracle, fixture, variant, values) {
  values <- as.numeric(values)
  values[is.na(values)] <- -999
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", formatC(values, digits = 17, format = "g")),
             file.path(d, paste0(variant, ".csv")))
}

applies <- function(spec, meta) {
  kind <- if (is.null(spec$applies_to)) "any" else spec$applies_to
  if (kind == "directed" && !meta$directed) return(FALSE)
  if (kind == "undirected" && meta$directed) return(FALSE)
  if (isTRUE(spec$requires_weights) && !meta$weighted) return(FALSE)
  TRUE
}

# Whether the manifest declares the oracle undefined on this fixture.
undefined <- function(ospec, name, meta) {
  tags <- c(meta$tags, if (meta$directed) "directed" else "undirected")
  name %in% unlist(ospec$undefined_on) || any(tags %in% unlist(ospec$undefined_when))
}

read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  tags <- sub('.*"tags": *\\[([^]]*)\\].*', "\\1", txt)
  tags <- gsub('[" ]', "", strsplit(tags, ",")[[1]])
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true",
       tags = tags[nzchar(tags)])
}

load_values <- function(mw, meta) {
  n <- meta$n
  if (n == 0) return(numeric(0))
  x <- if (meta$directed) t(mw) else mw
  l <- sna::loadcent(x, gmode = if (meta$directed) "digraph" else "graph",
                     cmode = if (meta$directed) "directed" else "undirected",
                     ignore.eval = FALSE)
  r <- sna::reachability(mw != 0)
  diag(r) <- 0
  l - rowSums(r) - colSums(r) - 1
}

# The fixture with its matrix of edge values (loops dropped; zero when unweighted).
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  fx <- list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
             from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
             meta = meta, tags = meta$tags)
  e <- e[e$from != e$to, , drop = FALSE]
  mw <- matrix(0, meta$n, meta$n)
  if (nrow(e) && meta$weighted) {
    mw[cbind(e$from + 1L, e$to + 1L)] <- e$weight
    if (!meta$directed) mw[cbind(e$to + 1L, e$from + 1L)] <- e$weight
  }
  fx$mw <- mw
  fx
}

run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")), function(variant, spec, fx) {
  if (undefined(spec$oracles$sna, fx$name, fx$meta)) return(NULL)
  if (!identical(spec$params$fn, "cx_load") || !isTRUE(spec$params$weighted)) return(NULL)
  load_values(fx$mw, fx$meta)
})
