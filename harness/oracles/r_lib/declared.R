# Whether the manifest declares entry `spec` undefined for `oracle` on the real small network
# `name` (undefined_on): the pair is not run, because the tool refuses the input or does not
# end. The older fixtures keep running every pair, as before.
declared_skip <- function(spec, oracle, name) {
  if (!startsWith(name, "real_small_")) return(FALSE)
  o <- spec$oracles[[oracle]]
  !is.null(o) && name %in% unlist(o$undefined_on)
}
