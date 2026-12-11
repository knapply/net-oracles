# Reads a fixture's edges.csv for the R oracle scripts (sourced by each of
# them): read_edges(path) is utils::read.csv(path) with the weight column
# converted exactly.
#
# R's own reader does not round every decimal correctly: it reads 1.323851 as
# 0x1.52e7e62dc6e2ap+0, one unit in the last place below the nearest double
# (0x1.52e7e62dc6e2bp+0, what Python, C and the other tools read). A weight is
# therefore read as text and converted here: a decimal of at most 15
# significant digits and a power of ten of at most 22 is one integer (exact in
# a double) times or over one power of ten (exact in a double), and one IEEE
# multiplication or division of exact operands is correctly rounded. Any other
# spelling (more digits, a larger exponent, Inf, NaN, hexadecimal) is left to
# as.numeric, and the load proof of the adapter host (runner/adapters/host.R)
# shows it if that differs from the file.

exact_numbers <- function(s) {
  s <- trimws(as.character(s))
  out <- suppressWarnings(as.numeric(s))
  m <- regmatches(s, regexec("^([+-]?)([0-9]*)[.]?([0-9]*)([eE]([+-]?[0-9]+))?$", s))
  pow10 <- cumprod(c(1, rep(10, 22)))          # 10^0 .. 10^22, each product exact
  for (i in seq_along(s)) {
    p <- m[[i]]
    if (length(p) == 0L || (p[3] == "" && p[4] == "")) next
    digits <- sub("^0+", "", paste0(p[3], p[4]))
    k <- (if (p[6] == "") 0L else suppressWarnings(as.integer(p[6]))) - nchar(p[4])
    if (is.na(k) || nchar(digits) > 15L || abs(k) > 22L) next
    v <- if (digits == "") 0 else as.numeric(digits)
    v <- if (k >= 0L) v * pow10[k + 1L] else v / pow10[-k + 1L]
    out[i] <- if (p[2] == "-") -v else v
  }
  out
}

read_edges <- function(path) {
  e <- utils::read.csv(path)
  if ("weight" %in% names(e) && nrow(e)) {
    e$weight <- exact_numbers(utils::read.csv(path, colClasses = "character")$weight)
  }
  e
}
