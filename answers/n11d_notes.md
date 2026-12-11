# N11d second sources: state and resume note

Branch n11d-second-sources. Lane N11d now has 566 corroborated, 152 partial,
59 uncorroborated and 21 no-reference entries. The pin is 248 uncorroborated
entries, 38 no-reference and 6770 uncorroborated rows over all lanes.

## Second sources added

- python-igraph (pyigraph_oracle.py): rich club and small-world sigma,
  weighted approximate betweenness, composition, hypercube Q0, three
  realizations, subset edge betweenness, automorphism orbits, n-cliques and
  n-clans, flow betweenness, distance-based key-player measures.
- rustworkx: hexagonal lattice and Mehlhorn Steiner trees. Boost: cycle
  ratios. homophily: E-I index and group shares. NetworkX: b-matching (Tutte
  gadget), hierarchy, bridging and two-mode projections with loops.
- sna: valued load centrality, the exhaustive network-autocorrelation
  p-values, UCINET closeness, block_fit.
- R stats: exhaustive LR-QAP p-values, core-periphery and factions optima.
- Definition: VoteRank in rationals, NetworkX's subset edge-betweenness and
  subset current-flow rules, greedy b-matching.

## Findings

- F024: NetworkX edge_betweenness_centrality_subset. Status raised to
  reproduced, with a minimal case.
- F094: sna geodist counts valued shortest paths wrongly.
- F095: NetworkX current_flow_betweenness_centrality_subset subtracts the
  all-pairs endpoint correction and returns negative values.

## Remaining, in the order to work them

1. **No-reference (21).** Every one is a bound (`compare: le/ge`) or
   heuristic entry, and the counts never value-check these. A second source
   would not move the count. See agreement/proposals.md.
2. **approximation (17 uncorroborated).** These are blocked by the
   `[[shared]] entries = "*"` lineage line, which counts every definition
   side as NetworkX. They need the owner's decision in
   agreement/proposals.md, or a non-NetworkX tool: igraph has no treewidth,
   dominating set or densest-subgraph heuristics with NetworkX's tie rules.
3. **groups.**
   - k_plexes_2 and k_plexes_3_min5 need an independent maximal k-plex
     enumerator.
   - core_periphery_minres, core_periphery_minres_coreness,
     core_periphery_correlation and core_periphery_weighted are continuous
     fits. They need a second optimizer, for example R optim from several
     starts.
4. **centrality_extra.**
   - cx_edge_load and cx_edge_load_cutoff are defined only by NetworkX's
     code. A definition would be a port.
   - cx_load_weighted and the two weighted reaching entries depend on which
     shortest path is found first under ties.
   - cx_cfb_approx follows NetworkX's draws.
5. **Other areas.**
   - concor and concor_depth2: there is no CONCOR outside UCINET. A second
     implementation would have to match the definition's rules for fragile
     partitions.
   - regular_equivalence_weighted: sna's CATREGE on valued input puts every
     node in one class and fails on digraphs. Cause not yet known, so not
     used.
   - dichotomize_lt and dichotomize_ne: sna's event2dichot has only strict
     and non-strict tests against zero-filled cells.
   - grpcl_greedy: NetworKit's GroupCloseness breaks ties differently.
     Compare objective values if useful.
   - Also not covered: gen_dgm, gen_triangular_lattice, Havel-Hakimi and
     Kleitman-Wang, io_dimacs, io_tsplib_explicit,
     css_consensus_romney_batchelder (oracle-only), small_world_omega
     (needs a lattice reference), worlds_closeness_summary, and the `_valid`
     and `_invalid` property entries.
6. **Partial (152).** Most are single rows on edge fixtures (single_node,
   empty, disconnected, multigraph) where the other tool is undefined by
   declaration. Check rows.csv from `scripts/corroboration.py count --tables`.

## Runs

48795052951, 48805524598, 48812113195, 48820073344 and 48830494524 are
update runs. Their goldens are merged.
