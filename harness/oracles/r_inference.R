#!/usr/bin/env Rscript
# Golden values from sna (`butts2008sna`) for the inference area: the
# logistic network regression netlogit() (QAP p-values, Krackhardt 1988;
# Dekker, Krackhardt and Snijders 2007) and the network autocorrelation
# function nacf() (covariance, correlation, Moran's I, Geary's C) and the
# network autocorrelation models lnam() (lag or error, one weight matrix), with
# exhaustive relabeling p-values of nacf() on fixtures of at most 8 nodes, run as
# black boxes on the inputs of manifest/inference.yaml.
#
#   Rscript oracles/r_inference.R
#
# Each fit has a time limit of 540 seconds (NETORACLES_FIT_LIMIT), lnam one of 300; glm inside netlogit keeps its
# default of at most 25 iterations (under the cap of 30). Requires sna,
# yaml; exits with status 3 without sna.

if (!requireNamespace("sna", quietly = TRUE)) {
  cat("sna is not installed; no sna golden files written.\n")
  quit(status = 3)   # the tool is not installed: run_oracles.py reports the script as skipped
}

# ---- shared plumbing (the same in every r_<tool>.R; R scripts stay
# self-contained, see README.md) -------------------------------

root <- normalizePath(".")
source(file.path(root, "fixture_edges.R"))    # read_edges: weights read exactly
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR", file.path(root, "fixtures"))
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR", file.path(root, "golden"))
source(file.path(root, "unit.R"))            # run_oracle: the shared loop

# Every manifest entry, and the area (manifest file) each comes from.
manifest <- list()
area_of <- character()
for (f in sort(list.files(file.path(root, "manifest"), "\\.yaml$",
                          full.names = TRUE))) {
  y <- yaml::read_yaml(f)
  for (k in names(y)) {
    manifest[[k]] <- y[[k]]
    area_of[[k]] <- sub("\\.yaml$", "", basename(f))
  }
}

# Cells as runner/cells.py reads them (reference format 2): a number at 17
# significant digits, or nan (R's NaN and NA alike: which of the two a
# computation gives is not fixed in R), inf or -inf. No area writes an in-band
# marker; an empty vector is an empty line (an empty group).
NO_VALUE <- "NA"
format_row <- function(x, area) {
  # NO_VALUE ("NA", a string, never a number) is no value: written NA
  if (is.character(x)) {
    if (!all(x == NO_VALUE)) stop("a character cell other than NO_VALUE: ", x[x != NO_VALUE][1])
    return(paste(x, collapse = " "))
  }
  x <- as.numeric(x)
  out <- formatC(x, digits = 17, format = "g")
  out[is.na(x)] <- "nan"
  out[is.infinite(x) & x > 0] <- "inf"
  out[is.infinite(x) & x < 0] <- "-inf"
  paste(out, collapse = " ")
}


# values: a numeric vector (one value per line) or a list of numeric
# vectors (one group per line).
write_values <- function(oracle, fixture, variant, values) {
  area <- area_of[[variant]]
  lines <- if (is.list(values)) vapply(values, format_row, "", area = area)
           else if (is.character(values)) vapply(values, format_row, "", area = area)
           else vapply(as.numeric(values), format_row, "", area = area)
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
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

load_fixture <- function(name) {
  d <- file.path(fixtures_dir, name)
  meta <- read_meta(file.path(d, "meta.json"))
  e <- read_edges(file.path(d, "edges.csv"))
  if (!meta$weighted) e$weight <- rep(1, nrow(e))
  list(name = name, n = meta$n, directed = meta$directed, weighted = meta$weighted,
       from = e$from, to = e$to, weight = e$weight)
}


# Dense adjacency: parallel edges summed (weights when weighted), loops on
# the diagonal once, or dropped; simple = 0/1.
adjacency <- function(fx, weighted = FALSE, loops = TRUE, simple = FALSE) {
  m <- matrix(0, fx$n, fx$n)
  for (i in seq_along(fx$from)) {
    a <- fx$from[i] + 1L
    b <- fx$to[i] + 1L
    x <- if (weighted) fx$weight[i] else 1
    if (a == b) {
      if (loops) m[a, a] <- m[a, a] + x
      next
    }
    m[a, b] <- m[a, b] + x
    if (!fx$directed) m[b, a] <- m[b, a] + x
  }
  if (simple) m <- (m != 0) * 1
  m
}

# Which nodes have ties to others whose weights add up to exactly 0, asked of the decimals the weights are written as, as
# inference_definition_oracle.py asks it (weight_matrix), and not of their sum in doubles: 0.1 + 0.2 - 0.3 is 5.6e-17 there,
# and 0.1, 0.2, 0.3, -0.1, -0.2, -0.3 add up to 0 or to 1.1e-16 by the order and by the machine's long doubles. The weights
# are taken as whole numbers of 10^-k, the least k at which each weight is such a number within a unit of its last place
# (R does not always read a decimal as the nearest double: 24 of 200,000 weights of six digits between 1e-6 and 1e6 are
# the next one), and those are added, which is exact below 2^53; where there is no such k up to 15 (a weight of more
# digits), or the sum could pass 2^53, no row is said to add up to 0 and the sums in doubles decide as before.
rows_of_no_sum <- function(fx) {
  none <- rep(FALSE, fx$n)
  keep <- fx$from != fx$to
  from <- c(fx$from[keep], if (!fx$directed) fx$to[keep]) + 1L
  w <- c(fx$weight[keep], if (!fx$directed) fx$weight[keep])
  if (!length(w) || !all(is.finite(w))) return(none)
  for (k in 0:15) {
    whole <- round(w * 10^k)
    if (all(abs(whole / 10^k - w) <= .Machine$double.eps * abs(w))) {
      if (sum(abs(whole)) < 2^53) {
        total <- unname(tapply(whole, factor(from, levels = seq_len(fx$n)), sum))
        none <- !is.na(total) & total == 0
      }
      break
    }
  }
  none
}

# The loop over entries and fixtures is run_oracle of harness/unit.R, which prints why a cell has no
# value: the tool's error (refused) or the script's own reason (decline).

# Node attributes and dyadic covariates from the node index, as the area
# manifests define them: num7 (7 v) % 11; dmat (i + 2 j) % 5, smat
# (i + j) % 4, adiff |num7_i - num7_j|, all with a zero diagonal.
num7 <- function(n) (7 * (seq_len(n) - 1)) %% 11
dyad_rule <- function(rule, n) {
  i <- matrix(seq_len(n) - 1, n, n)
  j <- t(i)
  m <- switch(rule, dmat = (i + 2 * j) %% 5, smat = (i + j) %% 4,
              adiff = abs(outer(num7(n), num7(n), "-")), stop("unknown dyad rule ", rule))
  diag(m) <- 0
  m
}

# The dyads a logistic fit runs over: every ordered pair of a digraph, the lower triangle otherwise.
lrqap_cells <- function(fx) {
  n <- fx$n
  if (fx$directed) row(diag(n)) != col(diag(n)) else lower.tri(diag(n))
}

# Whether the logistic likelihood of y on x (three columns of whole numbers) has no maximum at a finite point: the columns
# are collinear, or some b other than 0 has x b >= 0 wherever y is 1 and x b <= 0 wherever it is 0, so that the likelihood
# never falls along b (the data are separated, wholly or but for ties). glm then stops where its deviance does and
# reports that point. Such b form a cone, and one with any b in it has an edge, which two of the rows are orthogonal to: the
# cross products of the distinct rows are all there is to try, in whole numbers.
no_maximum <- function(x, y) {
  if (qr(x)$rank < ncol(x)) return(TRUE)
  s <- x * (2 * y - 1)
  if (nrow(s) > 64) s <- unique(s)      # the same rows need no second look; on few rows finding them costs more than it saves
  if (nrow(s) < 2) return(TRUE)
  if (6 * max(abs(s))^3 >= 2^53) stop("the cross products of the rows are not whole numbers in double precision")
  ij <- which(upper.tri(diag(nrow(s))), arr.ind = TRUE)      # every two rows once
  a <- s[ij[, 1], , drop = FALSE]
  b <- s[ij[, 2], , drop = FALSE]
  v <- cbind(a[, 2] * b[, 3] - a[, 3] * b[, 2], a[, 3] * b[, 1] - a[, 1] * b[, 3], a[, 1] * b[, 2] - a[, 2] * b[, 1]) %*% t(s)
  any((rowSums(v >= 0) == ncol(v) | rowSums(v <= 0) == ncol(v)) & rowSums(v != 0) > 0)
}

# The residuals of `col` on the two columns `others`, all of whole numbers, times a positive number that makes them whole:
# det(G) col - others adj(G) others' col with G = others' others, divided by their greatest common divisor. Whether the
# likelihood has a maximum does not change when a column is multiplied by a positive number.
whole_residuals <- function(others, col) {
  g <- crossprod(others)
  det <- g[1, 1] * g[2, 2] - g[1, 2] * g[2, 1]
  if (det <= 0) stop("the other two columns are collinear")
  b <- crossprod(others, col)
  coef <- c(g[2, 2] * b[1] - g[1, 2] * b[2], g[1, 1] * b[2] - g[2, 1] * b[1])
  res <- as.vector(det * col - others %*% coef)
  if (max(abs(res)) >= 2^53) stop("the whole residuals do not fit double precision")
  k <- 0
  for (v in abs(res)) while (v != 0) { r <- k %% v; k <- v; v <- r }
  if (k == 0) res else res / k
}
NO_MAXIMUM <- "the logistic likelihood has no maximum: separated or collinear covariates"

# A call under a time limit of its own. The refusal names the function that ran into it, so that
# fuzz/known/stops.tsv can say for each from which size on that is expected. netlogit on
# real_small_go_slim took 188 s on a hosted machine, and those vary more than twofold (r_css.R):
# 540 s in place of the former 300. The limit must stay under wall_s of runner/config.toml (600 s for a
# whole cell): above it the runner stops the cell, and there is no refusal to compare. The fuzz sets
# 300 (fuzz/run.py). lnam keeps 300 everywhere: where it does not end, its likelihood has no maximum
# (four nodes or fewer, a complete network), and more time finds none.
FIT_LIMIT <- as.numeric(Sys.getenv("NETORACLES_FIT_LIMIT", "540"))
LNAM_LIMIT <- 300
limited <- function(what, expr, seconds = FIT_LIMIT) {
  setTimeLimit(elapsed = seconds, transient = TRUE)
  on.exit(setTimeLimit(elapsed = Inf))
  tryCatch(expr, error = function(e) {
    if (!grepl("time limit", conditionMessage(e), fixed = TRUE)) stop(e)
    stop(what, " reached the limit of ", seconds, " s", call. = FALSE)
  })
}

# ---- end of shared plumbing ---------------------------------------------

# The yaml package reads YAML 1.1 booleans, so `method: y` arrives as TRUE;
# read it back as the method name "y".
method_of <- function(e) if (isTRUE(e$method)) "y" else as.character(e$method)

# Whether some draw equals the observed statistic, or its size, up to rounding (d: one column of draws
# per coefficient). netlogit's comparison d <= t0 then falls either way with the last bit.
reported_depends_on_rounding <- function(d, t0) {
  any(vapply(seq_along(t0), function(k) {
    h <- 1e-9 * max(1, abs(t0[k]))
    !is.finite(t0[k]) || any(abs(d[, k] - t0[k]) <= h | abs(abs(d[, k]) - abs(t0[k])) <= h)
  }, NA))
}

compute <- function(variant, spec, fx) {
  e <- spec$params
  n <- fx$n
  # This script reads the whole manifest: an entry of another script gets no value here, and no reason.
  if (!(e$fn %in% c("lr_qap", "network_autocorrelation_model", "network_autocorrelation"))) return(NULL)
  if (isTRUE(e$exhaustive) && !identical(e$fn, "network_autocorrelation")) return(NULL)
  if (n < 2) return(decline("fewer than two nodes"))
  m <- adjacency(fx, weighted = FALSE, loops = FALSE, simple = TRUE)
  mode <- if (fx$directed) "digraph" else "graph"
  switch(e$fn,
    lr_qap = {
      x1 <- dyad_rule(if (fx$directed) "dmat" else "smat", n)
      x2 <- dyad_rule("adiff", n)
      cells <- lrqap_cells(fx)
      if (no_maximum(cbind(1, x1[cells], x2[cells]), m[cells])) return(decline(NO_MAXIMUM))
      nullhyp <- if (method_of(e) == "y") "qapy" else "qapspp"
      set.seed(as.integer(e$seed))
      fit <- limited("netlogit", sna::netlogit(m, list(x1, x2), intercept = TRUE, mode = mode,
                                   diag = FALSE, nullhyp = nullhyp, reps = as.integer(e$reps)))
      if (identical(e$part, "p_reported")) {
        # netlogit's own numbers. It compares its draws with the observed statistic exactly, so where a
        # draw reproduces the statistic up to rounding they depend on the processor: no value there.
        d <- as.matrix(fit$dist)
        t0 <- as.numeric(fit$tstat)
        if (reported_depends_on_rounding(d, t0))
          return(decline("a draw of netlogit equals the observed statistic up to rounding, or the estimate is not finite"))
        list(as.numeric(fit$pleeq), as.numeric(fit$pgreq), as.numeric(fit$pgreqabs))
      } else if (identical(e$part, "p")) {
        # The tails from netlogit's own draws (fit$dist) and observed statistics, counting a draw
        # within 1e-10 max(1, |observed|) of the observed value as tied (in both tails), as the
        # definition oracle does. netlogit compares exactly (its pleeq is mean(dist <= tstat)),
        # and a relabeling that reproduces the observed configuration gives the observed
        # statistic up to rounding: on cycle7_dir 51 of the 1000 Y-permutation draws lie within
        # 1e-9 of it (none between 1e-9 and 1e-6), so which tail each fell in followed the
        # runner's CPU (run 49143269771: pleeq 0.139 against the committed 0.152).
        d <- as.matrix(fit$dist)
        t0 <- as.numeric(fit$tstat)
        # (a non-finite observed statistic, where no estimate exists, keeps netlogit's comparison)
        tol <- ifelse(is.finite(t0), 1e-10 * pmax(1, abs(t0)), 0)
        tail_of <- function(f) vapply(seq_along(t0), function(k) mean(f(d[, k], t0[k], tol[k])), 0)
        list(tail_of(function(x, o, h) x <= o + h), tail_of(function(x, o, h) x >= o - h),
             tail_of(function(x, o, h) abs(x) >= abs(o) - h))
      } else {
        list(fit$coefficients, fit$se, fit$tstat, c(fit$deviance, fit$aic, fit$bic))
      }
    },
    network_autocorrelation_model = {
      w <- if (isTRUE(e$weighted)) adjacency(fx, weighted = TRUE, loops = FALSE) else m
      rs <- rowSums(w)
      shares <- rs != 0 & !(isTRUE(e$weighted) & rows_of_no_sum(fx))
      w[shares, ] <- w[shares, ] / rs[shares]
      y <- num7(n)
      x <- cbind(1, (3 * (seq_len(n) - 1)) %% 5)
      # two coefficients, rho and sigma: four numbers fitted to n
      what <- if (n <= 4) "lnam on four nodes or fewer" else "lnam"
      fit <- if (identical(e$model, "error")) limited(what, sna::lnam(y, x = x, W2 = w, control = list(maxit = 30)), LNAM_LIMIT)
             else limited(what, sna::lnam(y, x = x, W1 = w, control = list(maxit = 30)), LNAM_LIMIT)
      rho <- if (identical(e$model, "error")) fit$rho2 else fit$rho1
      list(as.numeric(fit$beta), c(rho, fit$sigma, fit$lnlik.model))
    },
    network_autocorrelation = {
      y <- num7(n)
      lag_max <- as.integer(e$lag_max)
      nacf <- function(v, type) as.numeric(sna::nacf(m, v, lag.max = lag_max, type = type,
                                                     neighborhood.type = e$neighborhood, mode = mode))
      ac <- function(v) nacf(v, e$kind)
      # nacf's own 'correlation', as it returns it: 1 at lag 0, 0 at a lag without pairs, and var(y),
      # whose divisor is n - 1, below the autocovariance at every other lag.
      if (identical(e$kind, "correlation")) return(limited("nacf", ac(y)))
      if (!isTRUE(e$exhaustive)) {
        return(limited("nacf", ac(y)))      # 0 at a lag without pairs, as nacf gives it
      }
      if (!(fx$name %in% unlist(spec$oracles$sna$only_on))) return(NULL)
      # Exhaustive: nacf of every relabeling of y (Heap's algorithm, from
      # the stats section below); a lag with no pairs at that geodesic
      # distance has no value (nacf reports 0 there), so its tails are NaN.
      gd <- sna::geodist(m, inf.replace = Inf)$gdist
      observed <- ac(y)
      draws <- limited("nacf", vapply(permutations(n), function(p) ac(y[p]), numeric(lag_max + 1L)))
      lapply(seq_len(lag_max + 1L), function(l) {
        if (!any(gd == l - 1L)) return(c(NaN, NaN))
        tails(draws[l, ], observed[l])[1:2]
      })
    },
    NULL)
}


# ---- R's stats package: the logistic fits of LR-QAP by glm.fit ----------
#
# The response and predictors as above (the simple 0/1 adjacency; every
# ordered pair of distinct nodes in a digraph, each pair once from the lower
# triangle in a graph). stats::glm.fit fits each model; the z-values are the
# coefficients over the square roots of the diagonal of the inverse Fisher
# information (dispersion 1). The null deviance is glm.fit's of the
# intercept-only model. Exhaustive p-values enumerate every relabeling of
# the nodes (Heap's algorithm): Y-permutation relabels the response; double
# semi-partialling relabels the residuals of each predictor regressed on the
# others (lm.fit) and refits with them as the last column. A draw counts when
# its likelihood has a maximum, which is decided in whole numbers (no_maximum,
# for the residuals on whole_residuals) and not by where glm.fit ends: on
# cut_node_multi one relabeling of the residuals of the third column has none,
# and glm.fit converges there with every coefficient within 50. glm.fit must
# then converge where there is one; the tails count z <=
# observed, z >= observed and |z| >= |observed| within 1e-10 max(1, |observed|).

z_of <- function(x, y) {
  f <- suppressWarnings(stats::glm.fit(x, y, family = stats::binomial(),
                                       control = stats::glm.control(epsilon = 1e-14, maxit = 100)))
  if (!f$converged || f$rank < ncol(x))
    stop("the likelihood has a maximum that glm.fit did not reach")
  p <- ncol(x)
  r <- f$qr$qr[seq_len(p), seq_len(p), drop = FALSE]
  r[lower.tri(r)] <- 0
  cov <- chol2inv(r)
  cov[f$qr$pivot, f$qr$pivot] <- cov
  f$coefficients / sqrt(diag(cov))
}

permutations <- function(n) {
  out <- vector("list", factorial(n))
  a <- seq_len(n)
  c <- rep(1L, n)
  k <- 1L
  out[[k]] <- a
  i <- 1L
  while (i <= n) {
    if (c[i] < i) {
      if (i %% 2L == 1L) a[c(1L, i)] <- a[c(i, 1L)] else a[c(c[i], i)] <- a[c(i, c[i])]
      k <- k + 1L
      out[[k]] <- a
      c[i] <- c[i] + 1L
      i <- 1L
    } else {
      c[i] <- 1L
      i <- i + 1L
    }
  }
  out
}

tails <- function(draws, observed) {
  tol <- 1e-10 * max(1, abs(observed))
  d <- draws[!is.na(draws)]
  c(mean(d <= observed + tol), mean(d >= observed - tol), mean(abs(d) >= abs(observed) - tol))
}

exact_p <- function(fx, m, cells, x, y, method) {
  if (no_maximum(x, y)) return(decline(NO_MAXIMUM))
  observed <- z_of(x, y)
  perms <- permutations(fx$n)
  k <- ncol(x)
  tl <- matrix(NA_real_, 3, k)
  if (identical(method, "y")) {
    draws <- t(vapply(perms, function(p) {
      yp <- m[p, p][cells]
      if (no_maximum(x, yp)) rep(NA_real_, k) else z_of(x, yp)
    }, numeric(k)))
    for (col in seq_len(k)) tl[, col] <- tails(draws[, col], observed[col])
  } else {
    for (col in seq_len(k)) {
      others <- x[, -col, drop = FALSE]
      res <- matrix(0, fx$n, fx$n)
      res[cells] <- stats::lm.fit(others, x[, col])$residuals
      whole <- matrix(0, fx$n, fx$n)
      whole[cells] <- whole_residuals(others, x[, col])
      if (!fx$directed) {
        res <- res + t(res)
        whole <- whole + t(whole)
      }
      draws <- vapply(perms, function(p) {
        if (no_maximum(cbind(others, whole[p, p][cells]), y)) NA_real_ else z_of(cbind(others, res[p, p][cells]), y)[k]
      }, 0)
      tl[, col] <- tails(draws, observed[col])
    }
  }
  list(tl[1, ], tl[2, ], tl[3, ])
}

compute_stats <- function(variant, spec, fx) {
  e <- spec$params
  n <- fx$n
  if (!identical(e$fn, "lr_qap")) return(NULL)
  if (n < 2) return(decline("fewer than two nodes"))
  m <- adjacency(fx, weighted = FALSE, loops = FALSE, simple = TRUE)
  cells <- lrqap_cells(fx)
  x1 <- dyad_rule(if (fx$directed) "dmat" else "smat", n)
  x2 <- dyad_rule("adiff", n)
  x <- cbind(1, x1[cells], x2[cells])
  y <- m[cells]
  if (isTRUE(e$exhaustive)) {
    if (!(fx$name %in% unlist(spec$oracles$stats$only_on))) return(NULL)
    return(exact_p(fx, m, cells, x, y, method_of(e)))
  }
  if (identical(e$part, "null_deviance")) {
    f <- suppressWarnings(stats::glm.fit(x[, 1, drop = FALSE], y, family = stats::binomial()))
    return(if (f$converged && !no_maximum(x, y)) f$deviance else decline(NO_MAXIMUM))
  }
  NULL
}

run_oracle("sna", sprintf("sna %s", utils::packageVersion("sna")),
           function(variant, spec, fx) suppressWarnings(compute(variant, spec, fx)))
run_oracle("stats", sprintf("R %s stats::cmdscale stats::glm.fit stats::cor", getRversion()),
           function(variant, spec, fx) suppressWarnings(compute_stats(variant, spec, fx)))
