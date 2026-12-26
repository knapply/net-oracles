#!/usr/bin/env Rscript
# Golden values from igraph (Csardi and Nepusz 2006), sna (Butts 2008), and
# base R's stats::cmdscale() for reach, edge betweenness, eigenvector
# centralization, information centrality, regular equivalence, blockmodel
# densities, and classical scaling (manifest/roles.yaml).
#
#   Rscript oracles/r_roles.R
#
# Requires the igraph, sna, and yaml packages (the geospatial variants also
# the s2 and sf packages, and are left out without them). Run from the
# repository root.
#
# Golden-file conventions (see the area's definition oracle): an undefined
# value (NaN) is nan, block densities are written one block row per
# line, and partitions are
# written as class numbers (compared up to relabelling). The fixtures carry
# no partitions, so block and seed partitions put node v (0-based) in class
# v %% 3 (`mod3`) or v %% 2 (`mod2`), as every oracle does. Classical
# scaling runs on hop distances of the undirected simple reading of the
# network with unreachable pairs set to the longest finite distance plus 1,
# as in the Python oracles. Its points are never written: a rotation,
# a reflection or another basis of a repeated eigenvalue's space is as right, so
# classical_mds_points holds what every right configuration has.

suppressPackageStartupMessages({
  library(igraph)
  library(sna)
})

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
source(file.path(root, "unit.R"))            # run_oracle: the shared loop
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
manifest <- yaml::read_yaml(file.path(root, "manifest", "roles.yaml"))
source(file.path(root, "oracles", "r_lib", "declared.R"))

fmt <- format_cells                  # unit.R: reference format 2, no in-band markers

# `values` is a numeric vector (one value per line, NaN or NA as nan)
# or a matrix (one row per line).
write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  lines <- if (is.matrix(values)) {
    if (nrow(values)) apply(values, 1, function(r) paste(fmt(r), collapse = " ")) else character(0)
  } else {
    fmt(values)
  }
  writeLines(c("value", lines), file.path(d, paste0(variant, ".csv")))
}

applies <- function(spec, meta) {
  kind <- if (is.null(spec$applies_to)) "any" else spec$applies_to
  if (kind == "directed" && !meta$directed) return(FALSE)
  if (kind == "undirected" && meta$directed) return(FALSE)
  if (isTRUE(spec$requires_weights) && !meta$weighted) return(FALSE)
  TRUE
}

# meta.json is flat and simple; parse it without a JSON dependency.
read_meta <- function(path) {
  txt <- paste(readLines(path), collapse = "")
  get <- function(key) sub(sprintf('.*"%s": *([^,}]+).*', key), "\\1", txt)
  list(n = as.integer(get("n")),
       directed = get("directed") == "true",
       weighted = get("weighted") == "true")
}

partition_for <- function(rule, n) {
  v <- seq_len(n) - 1L
  switch(rule, mod3 = v %% 3L, mod2 = v %% 2L, stop("unknown partition rule ", rule))
}

# Classes (numbered in order of first node) of the nodes at distance 0 in
# a CATREGE distance matrix.
zero_classes <- function(d) {
  d <- as.matrix(d)
  keys <- apply(d == 0, 1, function(r) paste(as.integer(r), collapse = ""))
  match(keys, unique(keys)) - 1L
}

# Hop distances of the undirected simple reading, unreachable pairs filled
# with the longest finite distance plus 1 (1 when no pair is connected).
mds_input <- function(g) {
  u <- igraph::simplify(igraph::as_undirected(g, mode = "collapse"))
  d <- igraph::distances(u, weights = NA)
  finite <- d[is.finite(d)]
  fill <- if (length(finite)) max(finite) + 1 else 1
  d[!is.finite(d)] <- fill
  unname(d)
}

igraph_values <- function(variant, spec, g, meta) {
  e <- spec$params
  w <- if (meta$weighted) igraph::E(g)$weight else NULL
  quiet <- function(expr) suppressWarnings(expr)
  switch(e$fn,
    reach = {
      order <- if (identical(e$k, "inf")) igraph::vcount(g) else as.integer(e$k)
      mode <- if (is.null(e$mode)) "out" else e$mode
      if (isTRUE(e$normalized)) {
        # igraph's own share: the normalized degree in its network of the nodes joined within `order` steps
        near <- igraph::connect(igraph::simplify(g), order, mode = mode)
        igraph::degree(near, mode = mode, normalized = TRUE)
      } else {
        igraph::ego_size(g, order = order, mode = mode) - 1
      }
    },
    edge_betweenness = {
      if (isTRUE(e$weighted) && identical(e$weights_as, "strength")) {
        # a tie of strength 0 has the infinite length 1 / 0 and lies on no shortest path, but igraph counts a
        # path of infinite length as one: the tie is left out, and its value is 0
        out <- numeric(length(w))
        there <- which(w != 0)
        s <- igraph::delete_edges(g, which(w == 0))
        out[there] <- igraph::edge_betweenness(s, directed = TRUE, weights = 1 / w[there])
        return(out)
      }
      igraph::edge_betweenness(g, directed = TRUE, weights = if (isTRUE(e$weighted)) w else NA)
    },
    centralization_eigenvector = quiet(
      igraph::centr_eigen(g, directed = FALSE, scale = TRUE, normalized = TRUE)$centralization),
    NULL
  )
}

# The numbers of ties between each two nodes, read without directions, a self-loop twice on the diagonal.
both_ways <- function(edges, n) {
  m <- matrix(0, n, n)
  for (k in seq_len(nrow(edges))) {
    a <- edges$from[k] + 1L
    b <- edges$to[k] + 1L
    m[a, b] <- m[a, b] + 1
    m[b, a] <- m[b, a] + 1
  }
  m
}

# `binary` is the 0/1 adjacency matrix (parallel edges collapsed, loops on
# the diagonal); `valued` holds total edge weights.
sna_values <- function(variant, spec, binary, valued, meta, edges) {
  e <- spec$params
  gmode <- if (meta$directed) "digraph" else "graph"
  switch(e$fn,
    information_centrality = {
      m <- if (isTRUE(e$weighted)) valued else binary
      # two components with ties make sna's linear system singular: the solve stops, or returns
      # rounding residue, as the BLAS kernel has it (two_triangles_isolate), so there is no value
      comp <- igraph::components(igraph::graph_from_adjacency_matrix(binary, mode = "max", diag = FALSE))
      if (sum(comp$csize > 1) > 1)
        return(decline("more than one component with ties: sna's linear system is singular"))
      sna::infocent(m, gmode = gmode, cmode = "weak", diag = FALSE)
    },
    regular_equivalence = {
      if (isTRUE(e$weighted)) return(NULL)
      seed <- if (is.null(e$seed)) NULL else partition_for(e$seed, meta$n) + 1L
      d <- sna::redist(binary, mode = gmode, method = "catrege", diag = FALSE,
                       seed.partition = seed)
      zero_classes(d)
    },
    block_density = {
      if (isTRUE(e$loops)) return(NULL)
      m <- if (isTRUE(e$weighted)) valued else binary
      classes <- partition_for(e$partition, meta$n) + 1L
      bm <- sna::blockmodel(m, classes, block.content = "density", mode = gmode, diag = FALSE)
      out <- unname(as.matrix(bm$block.model))
      out                               # an empty block's density is NaN (written nan)
    },
    centralization_eigenvector = {
      if (!nrow(edges)) return(decline("no ties: no leading eigenvector"))
      if (meta$n < 3) return(decline("fewer than three nodes: the largest sum n - 2 is not above 0"))
      # sna's centralization of its eigenvector centrality, the scores divided by the largest; asked for the
      # theoretical maximum (tmaxdev), the function gives n - 2, as igraph's
      scaled <- function(dat, g = 1, gmode = "graph", diag = TRUE, tmaxdev = FALSE, ...) {
        if (tmaxdev) return(meta$n - 2)      # sna may hand the function an edge list, not the matrix
        x <- Re(sna::evcent(dat, gmode = "graph", diag = TRUE, use.eigen = TRUE))
        x <- if (sum(x) < 0) -x else x      # an eigenvector's sign is the solver's
        x / max(x)
      }
      sna::centralization(both_ways(edges, meta$n), scaled, mode = "graph", diag = TRUE)
    },
    block_fit = {
      # Overall density from sna::gden; the fit is the squared Pearson
      # correlation (stats::cor) of each off-diagonal tie with its block's
      # density from sna::blockmodel, NaN where either side is constant.
      if (isTRUE(e$loops) || isTRUE(e$weighted)) return(NULL)
      if (meta$n < 2) return(decline("fewer than two nodes"))
      classes <- partition_for(e$partition, meta$n) + 1L
      bm <- sna::blockmodel(binary, classes, block.content = "density", mode = gmode, diag = FALSE)
      dens <- unname(as.matrix(bm$block.model))
      idx <- match(classes, sort(unique(classes)))
      off <- row(binary) != col(binary)
      x <- binary[off]
      y <- dens[cbind(idx[row(binary)[off]], idx[col(binary)[off]])]
      r2 <- if (stats::sd(x) == 0 || stats::sd(y) == 0) NaN else stats::cor(x, y)^2
      c(sna::gden(binary, mode = gmode, diag = FALSE), r2)
    },
    NULL
  )
}

# The share of the ties' variance that the blocks take up, of R's linear model of each off-diagonal tie on
# its block as a factor: the least squares fit of a factor is the mean of each block, its density.
block_fit_lm <- function(e, binary, meta) {
  if (meta$n < 2) return(decline("fewer than two nodes"))
  classes <- partition_for(e$partition, meta$n)
  off <- row(binary) != col(binary)
  tie <- binary[off]
  block <- interaction(classes[row(binary)[off]], classes[col(binary)[off]], drop = TRUE)
  density <- unname(stats::coef(stats::lm(tie ~ 1)))
  varies <- length(unique(tie)) > 1 && length(unique(round(tapply(tie, block, mean), 12))) > 1
  c(density, if (varies) summary(stats::lm(tie ~ block))$r.squared else NaN)    # 0 / 0 where either is constant
}

stats_values <- function(variant, spec, g, meta, binary) {
  e <- spec$params
  if (e$fn == "block_fit") return(block_fit_lm(e, binary, meta))
  if (e$fn != "classical_mds") return(NULL)
  k <- as.integer(e$k)
  n <- meta$n
  if (n <= k) return(NULL)    # no k dimensions: undefined
  d <- mds_input(g)
  fit <- suppressWarnings(stats::cmdscale(d, k = k, eig = TRUE))
  switch(e$output,
    stress = {
      pts <- as.matrix(fit$points)
      keep <- which(fit$eig[seq_len(ncol(pts))] > 1e-12 * abs(fit$eig[1]))
      pts <- pts[, keep, drop = FALSE]
      dist_in <- stats::as.dist(d)
      dist_out <- stats::dist(pts)
      den <- sum(dist_out^2)
      if (den > 0) sqrt(sum((dist_out - dist_in)^2) / den) else NA_real_
    },
    points = {
      # the entry's checks of cmdscale's configuration (runner/objects.py classical_scaling): the
      # eigenvalues of Y'Y, and whether B Y = Y (Y'Y); both free of rotations and of the basis taken
      pts <- as.matrix(fit$points)
      pts <- cbind(pts, matrix(0, n, k - ncol(pts)))
      m <- crossprod(pts)
      half <- (m[1, 1] + m[2, 2]) / 2
      gap <- sqrt(((m[1, 1] - m[2, 2]) / 2)^2 + m[1, 2]^2)
      centre <- diag(n) - 1 / n
      b <- -0.5 * centre %*% d^2 %*% centre
      worst <- max(abs(b %*% pts - pts %*% m))
      rbind(c(half + gap, half - gap), c(as.numeric(worst <= 1e-9 * (half + gap) * max(abs(pts))), 0))
    },
    eigenvalues = fit$eig,
    gof = fit$GOF,
    NULL
  )
}


# ---- Geospatial variants (s2 for longitude and latitude, sf for planar) -----
#
# Node coordinates follow the area's definition oracle (`coordinates`): a
# multiplicative hash of the node index in exact integer arithmetic, which is
# reproduced here with 16-bit pieces so that doubles stay exact.
EARTH_RADIUS_M <- 6371008.7714

xor32 <- function(a, b) {
  bitwXor(as.integer(a %/% 65536), as.integer(b %/% 65536)) * 65536 +
    bitwXor(as.integer(a %% 65536), as.integer(b %% 65536))
}

mul32 <- function(a, b) {
  (a * (b %% 65536) + ((a * (b %/% 65536)) %% 65536) * 65536) %% 4294967296
}

hash_unit <- function(v, salt) {
  h <- ((v + 1) * 2654435761 + salt * 40503 + 12345) %% 4294967296
  h <- mul32(xor32(h, h %/% 8192), 1274126177)
  h / 4294967296
}

coordinates <- function(crs, n) {
  v <- seq_len(n) - 1
  u <- hash_unit(v, 1)
  w <- hash_unit(v, 2)
  if (crs == "lonlat") {
    list(x = 360 * u - 180, y = asin(2 * w - 1) * 180 / pi)
  } else {
    list(x = 100 * u, y = 100 * w)
  }
}

# Distances between the points of index vectors i and j (parallel), by s2
# on a sphere of the entry's radius or by GEOS through sf.
geo_distance <- function(crs, pts, i, j) {
  if (crs == "lonlat") {
    s2::s2_distance(pts$geog[i], pts$geog[j], radius = EARTH_RADIUS_M)
  } else {
    as.numeric(sf::st_distance(pts$geom[i], pts$geom[j], by_element = TRUE))
  }
}

geo_points <- function(crs, xy) {
  if (crs == "lonlat") {
    list(geog = s2::s2_geog_point(xy$x, xy$y))
  } else {
    list(geom = sf::st_geometry(sf::st_as_sf(data.frame(x = xy$x, y = xy$y),
                                             coords = c("x", "y"), crs = NA)))
  }
}

geo_matrix <- function(crs, pts, n) {
  if (crs == "lonlat") {
    s2::s2_distance_matrix(pts$geog, pts$geog, radius = EARTH_RADIUS_M)
  } else {
    unclass(sf::st_distance(pts$geom, pts$geom))
  }
}

geo_values <- function(variant, spec, e_df, meta) {
  e <- spec$params
  crs <- e$crs
  n <- meta$n
  if (n == 0) return(decline("no nodes"))
  xy <- coordinates(crs, n)
  pts <- geo_points(crs, xy)
  switch(e$fn,
    edge_lengths = {
      if (!nrow(e_df)) return(numeric(0))
      geo_distance(crs, pts, e_df$from + 1L, e_df$to + 1L)
    },
    proximity = {
      d <- geo_matrix(crs, pts, n)
      rows <- list()
      if (!is.null(e$k) && e$k > 0) {
        for (i in seq_len(n)) {
          others <- setdiff(seq_len(n), i)
          nearest <- others[order(d[i, others], others)]
          nearest <- head(nearest, e$k)
          for (j in nearest) rows[[length(rows) + 1L]] <- c(i - 1, j - 1, d[i, j])
        }
      } else {
        within <- if (crs == "lonlat") {
          s2::s2_dwithin_matrix(pts$geog, pts$geog, as.numeric(e$r), radius = EARTH_RADIUS_M)
        } else {
          sf::st_is_within_distance(pts$geom, pts$geom, dist = as.numeric(e$r))
        }
        for (i in seq_len(n)) for (j in sort(within[[i]])) {
          if (j > i) rows[[length(rows) + 1L]] <- c(i - 1, j - 1, d[i, j])
        }
      }
      if (length(rows)) do.call(rbind, rows) else matrix(numeric(0), 0, 3)
    },
    group_geometry = {
      labels <- partition_for(e$partition, n)
      out <- list()
      for (g in unique(labels)) {
        mem <- which(labels == g)
        if (crs == "lonlat") {
          centre <- s2::s2_centroid_agg(pts$geog[mem])
          cx <- s2::s2_x(centre)
          cy <- s2::s2_y(centre)
          ds <- s2::s2_distance(pts$geog[mem], centre, radius = EARTH_RADIUS_M)
        } else {
          centre <- sf::st_centroid(sf::st_union(pts$geom[mem]))
          cx <- sf::st_coordinates(centre)[1, 1]
          cy <- sf::st_coordinates(centre)[1, 2]
          ds <- as.numeric(sf::st_distance(pts$geom[mem], centre))
        }
        out[[length(out) + 1L]] <- c(length(mem), cx, cy, mean(ds), sqrt(mean(ds^2)))
      }
      do.call(rbind, out)
    },
    NULL
  )
}

has_geo <- requireNamespace("s2", quietly = TRUE) && requireNamespace("sf", quietly = TRUE)
if (has_geo) suppressPackageStartupMessages({ library(s2); library(sf) })

# The fixture with what the measures read: the igraph graph (g), the edge table (e) and the
# 0/1 and summed-weight matrices.
load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  n <- meta$n
  g <- igraph::make_empty_graph(n = n, directed = meta$directed)
  if (nrow(e)) {
    g <- igraph::add_edges(g, as.vector(t(as.matrix(e[, c("from", "to")]))) + 1L)
    if (meta$weighted) igraph::E(g)$weight <- e$weight
  }
  fx <- list2env(list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
                       from = e$from, to = e$to, weight = if (meta$weighted) e$weight else rep(1, nrow(e)),
                       meta = meta, g = g, e = e), parent = environment())
  # The n x n matrices (8 n^2 bytes each) are built on first use (by sna), never for an igraph
  # entry.
  delayedAssign("binary", {
    binary <- matrix(0, n, n)
    if (nrow(e)) {
      binary[cbind(e$from + 1L, e$to + 1L)] <- 1
      if (!meta$directed) binary[cbind(e$to + 1L, e$from + 1L)] <- 1
    }
    binary
  }, eval.env = fx, assign.env = fx)
  delayedAssign("valued", {
    valued <- matrix(0, n, n)
    if (nrow(e)) {
      i <- e$from + 1L
      j <- e$to + 1L
      w <- if (meta$weighted) e$weight else rep(1, nrow(e))
      for (k in seq_along(i)) {
        valued[i[k], j[k]] <- valued[i[k], j[k]] + w[k]
        if (!meta$directed && i[k] != j[k]) valued[j[k], i[k]] <- valued[j[k], i[k]] + w[k]
      }
    }
    valued
  }, eval.env = fx, assign.env = fx)
  fx
}

run_oracle("igraph", sprintf("igraph %s", utils::packageVersion("igraph")), function(variant, spec, fx) {
  set.seed(1)    # igraph's iterative solvers start from R's random numbers
  igraph_values(variant, spec, fx$g, fx$meta)
})
run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")), function(variant, spec, fx) {
  if (fx$n > 0) sna_values(variant, spec, fx$binary, fx$valued, fx$meta, fx$e) else decline("no nodes")
})
run_oracle("stats", sprintf("R %s stats::cmdscale stats::glm.fit stats::cor", getRversion()),
           function(variant, spec, fx) {
  # no file where the manifest declares no unique value (classical_mds_stress on star8: which part of
  # a repeated eigenspace is kept is LAPACK's choice), as r_groups.R does
  ora <- spec$oracles$stats
  if (fx$name %in% ora$undefined_on || any(fx$meta$tags %in% ora$undefined_when)) return(NULL)
  stats_values(variant, spec, fx$g, fx$meta, fx$binary)
})
if (has_geo) {
  run_oracle("s2", sprintf("s2 %s (sphere of radius %s m)", utils::packageVersion("s2"), EARTH_RADIUS_M),
             function(variant, spec, fx) geo_values(variant, spec, fx$e, fx$meta))
  run_oracle("sf", sprintf("sf %s (GEOS %s)", utils::packageVersion("sf"), sf::sf_extSoftVersion()[["GEOS"]]),
             function(variant, spec, fx) geo_values(variant, spec, fx$e, fx$meta))
}
