# N12: second sources for the uncorroborated entries

Branch `n12-sources`, cut from main at 58c6d9b20. Goal: lower the corroboration pin
(`agreement/corroboration_pin.toml`) toward zero with independent tools or hand-worked known
answers.

## State

| | uncorroborated entries | no-reference entries | uncorroborated rows |
|---|---|---|---|
| start (58c6d9b20) | 112 | 37 | 4346 |
| batch 1 | 95 | 37 | 4236 |
| batch 2 | 84 | 37 | 4209 |
| batch 3 | 72 | 37 | 4157 |
| batch 4 | 65 | 37 | 4148 |
| batch 5 | 55 | 37 | 4098 |
| batch 6 | 54 | 37 | 4077 |
| batch 7 | 51 | 37 | 4063 |
| batch 8 | 49 | 37 | 4034 |
| batch 9 | 46 | 37 | 4023 |
| batch 10 | 43 | 37 | 4020 |

## Sources added

Batch 1:

- python-igraph (`harness/oracles/communities_pyigraph_oracle.py`, lineage igraph):
  `optimal_modularity_resolution`, igraph's GLPK integer program with `resolution=0.5`. It agrees
  with the definition on all 18 fixtures where the exact search runs (10 larger fixtures are
  skipped by both, as for `optimal_modularity`).
- Known-answer families:
  - `approximation_small_graphs`: NetworkX's approximation heuristics, forced or traced by hand
    (`ap_node_connectivity`, `ap_node_connectivity_any`, `ap_node_connectivity_any_networkx`,
    `ap_local_connectivity`, `ap_dominating_set`, `ap_vertex_cover`, `ap_treewidth`,
    `ap_tw_min_degree`, `ap_densest`).
  - `kplex_and_coreness_small_graphs`: `k_plexes_2`, `k_plexes_3_min5`,
    `core_periphery_correlation`.
  - `dichotomize_small_graphs`: `dichotomize_lt`, `dichotomize_ne`.
  - `edge_load_traces`: `cx_edge_load`, `cx_edge_load_cutoff`.

Batch 2 (known-answer families):

- `approximation_small_graphs` gains `ap_tw_min_degree_valid` (the three checks on the traced
  decompositions).
- `degree_realization_traces`: `gen_havel_hakimi`, `gen_kleitman_wang` (every sequence traced;
  NetworkX's Havel-Hakimi realizes two of the fifteen sequences differently, a tie rule, kept as
  a plant).
- `io_text_readings`: `io_dimacs`, `io_tsplib_explicit`.
- `nx_communities_forced`: `nx_greedy_modularity`, `nx_greedy_modularity_res`,
  `nx_naive_greedy_exact`, `nx_label_propagation`, `nx_louvain_seeded` on graphs where the stopping
  rule forces one partition.
- `current_flow_subset_small_graphs`: `cx_cfb_subset`.

Batch 3:

- python-igraph Voronoi communities at a fixed radius (`voronoi_radius1`, same unit). Two
  conventions found and declared (`differs_on`, with the evidence): igraph leaves out of the
  generator search the nodes within distance <= r, the candidate those within distance < r
  (igraph is given the largest double below 1, which makes the tests agree on double
  distances); igraph assigns equidistant nodes at random (karate: 181 partitions in 200 seeds)
  and computes the edge clustering coefficient of the complete digraph as 1 where the candidate
  uses the undirected K5's 4/3. It agrees on 19 of the 26 simple fixtures.
- Known-answer families: `community_quality_forced` (`label_prop_quality`,
  `label_prop_quality_fast`, `label_prop_quality_retention`, `label_prop_semisync`,
  `leiden_quality`, `leiden_modularity`, `leiden_cpm`, `leiden_connected`,
  `leiden_connected_cpm`), `steiner_kou_small_graphs` (`steiner_kou`),
  `group_closeness_greedy_traces` (`grpcl_greedy`).

Batch 4 (known-answer families):

- `approximation_small_graphs` gains `ap_nx_ramsey` and `ap_nx_ramsey_valid` (NetworkX's
  `ramsey_R2`, `clique_removal`, `max_clique`, `maximum_independent_set` traced on `complete6`
  and `pair`).
- `sbm_posterior_pair` (`sbm_posterior`, `sbm_posterior_dc`, `sbm_posterior_tempered`),
  `concor_star` (`concor`, `concor_depth2`).

Batch 5:

- Infomap (`harness/oracles/infomap_oracle.py`, lineage infomap, pinned 2.16.0):
  `infomap_codelength`, Infomap's own codelength for its own search with the candidate's flow
  (undirected as `infomap_native`; directed with teleportation 0.15 to nodes, recorded, self-links
  kept). It agrees on 22 of 28 fixtures. Declared: five fixtures where the candidate's search
  ends shorter (a heuristic's value, not unique) and `multi_loops_und` (Infomap counts an
  undirected self-link once, the candidate twice). Running the unit here also rewrote five
  `infomap_partition*` goldens of directed fixtures in the last two digits. Those are not
  committed: they are a platform difference, not part of this change.
- Known-answer families:
  - `approximation_small_graphs` gains `ap_clique_removal_valid`, `ap_nx_anneal` and
    `ap_nx_anneal_valid`. The greedy start is already an optimal tour on `complete6`, `path10`
    and `star8`, and the annealers replace a tour only on a strict improvement, so the result
    is forced.
  - `approximation_small_graphs` also gains `ap_nx_random_valid` (checks that hold whatever the
    draws).
  - `core_periphery_minres_small_graphs`: `core_periphery_minres` with a proved minimum on
    `pair` and `two_triangles_isolate`; `core_periphery_minres_coreness` on the -1 encodings.
  - `cycle_ratio_forced_cycles`: `cr_cycle_valid` and `cr_cycle_valid_karp`.
  - `bmatching_forced`: `bmatching_valid`.

Batch 6:

- python-igraph Leiden (`communities_pyigraph_oracle.py`) for `leiden_modularity`,
  `leiden_modularity_weighted` and `leiden_cpm`. It is run to convergence for each of Python's
  seeds 0..199, and the value written is that of the outcome most seeds reach (the candidate's
  value is one seed's run, so it is unique only where igraph's runs agree).
  - Agreement: 12 of 19 fixtures (modularity), 3 of 5 (weighted), 12 of 19 (CPM).
  - The rest are declared not unique, with the counts as evidence. On all seven CPM fixtures
    that differ, the candidate's value is one of igraph's outcomes.
  - Observation for the owner, quality rather than correctness: with the modularity objective
    the candidate's seed-1 run ends at a value igraph never reaches in 200 seeds on
    `gnp_und_sparse`, `uniform_weights`, `weighted_und` and `multi_loops_und`. It ends below
    igraph's most frequent value on all four but `uniform_weights`.
  - On `multi_loops_und` igraph's runs end at 0.35735 in 185 of 200 seeds, the candidate at
    0.35330, and the same holds with the loops left out or the parallel edges merged. If the
    engine is ever tuned for Leiden quality, this is the case to start from.

Batch 7: python-igraph Voronoi communities with the radius igraph chooses itself
(`voronoi_membership`, `voronoi_membership_all`) and at radius 1 with directions ignored
(`voronoi_all_radius1`).

- `voronoi_membership` agrees on 9 fixtures (`florentine` and `karate` among them). The other
  16 are declared, each explained:
  - Brent's local radius search: the candidate's modularity is the higher on 9 of them.
  - Random tie assignment: on `davis_twomode`, `southern_women` and `uniform_weights` one
    radius and one generator set give 72 partitions in 100 seeds.
  - The directed edge clustering coefficient, as for `voronoi_radius1`. On `real_weights_dir`
    both of igraph's partitions at its radius beat the candidate's modularity, which the lengths
    convention explains. This was checked by a radius sweep, not taken on trust.
- With directions ignored, igraph accepts only the three directed fixtures without reciprocal
  arcs, and agrees on all three at radius 1. With its own radius it agrees on `empty` and
  `pair`; on `cycle7_dir` it returns a different partition of equal modularity.

Batch 8:

- python-igraph spinglass (`spinglass_energy`, `spinglass_energy_simple`). The value written is
  the Hamiltonian of the outcome most of seeds 0..49 reach.
  - Configuration model: H = -(m Q + sum k^2 / 4m) from igraph's modularity.
  - Simple model: the edges and pairs inside igraph's communities.
  - Agreement: 11 of 15 connected fixtures (configuration) and 12 of 15 (simple).
  - Declared not unique: annealing outcomes where igraph's runs all end lower and never at the
    candidate's value. This is quality, not correctness: the candidate's annealing stops higher
    on `gnp_und_dense`, `real_weights_und`, `uniform_weights` and `weighted_und`
    (configuration), and on `les_miserables`, `real_weights_und` and `weighted_und` (simple).
  - The unit's run takes about 4 minutes, almost all of it spinglass.
- `current_flow_partition_forced` (`nx_edge_current_flow_partition` where the components already
  give the three sets). It does not move the pin: the three fixtures are tagged
  `symmetric_nodes`, where NetworkX is declared as differing. `single_node` cannot carry a case,
  since no partition of one node contradicts it.

Batch 9: `nx_communities_seeded_forced` covers `nx_seeded_labels`, `nx_leiden_seeded` and
`nx_kernighan_lin`. These had been set aside as defined by draws, but on these graphs the
procedures' own rules leave one outcome, read from NetworkX's BSD source:
- label propagation stops only when every node holds a most frequent neighbour label;
- Leiden moves and merges only on strictly positive gains;
- Kernighan-Lin is started from a fixed bisection and returns it unless a balanced swap
  sequence lowers its cut.

Batch 10 (known answers on `uniform_weights`, the one weighted fixture whose weights are all
equal, so the weighted measures there follow from the graph's connectivity alone):
- `reaching_uniform_weights`: `cx_reaching_local_weighted` and `cx_reaching_global_weighted`;
- `regular_equivalence_uniform_weights`: `regular_equivalence_weighted`.

## Findings

None yet.

## Leads checked and set aside

- (Taken up in batch 7) `voronoi_all_radius1` and `voronoi_membership`, first set aside because
  igraph refuses most directed fixtures in mode `all` and picks its radius by Brent's method.
- `regular_equivalence_weighted` through sna's categorical REGE (`redist(method =
  "catrege")` on total weights): sna needs integer categories (non-integer weights stop it) and
  on `les_miserables` puts every node in one class against the definition's 63. Its valued
  reading is a different model, so it is not a second source.
- `ergm_fit_exact5_dir_gwesp` and `ergm_fit_exact5_dir_ttriple`: ergm's MCMLE fails on these
  subgraphs (manifest). Its exact enumeration (`ergm.allstats`) maximized with `optim` would be
  a second source, but CRAN's current ergm needs a newer R than this machine's 4.3.3. Worth doing
  in the CI R environment (ergm 4.12.0).
- `cx_cfb_approx`: every small graph's value depends on NetworkX's sampled pairs (k = ceil(4 ln n)
  draws), so no case is forced.

## Remaining, in the order to work them

43 uncorroborated entries at batch 10. Each is listed with the reason it has no second source
here; the most promising come first.

1. Needs a tool this machine cannot run, but CI's R environment can (11):
   - `ergm_fit_exact5_dir_gwesp`, `ergm_fit_exact5_dir_ttriple`: ergm's exact enumeration
     (`ergm.allstats` on the 5-node subgraph) maximized with `optim` would be an independent exact
     MLE. ergm 4.12.0 needs a newer R than 4.3.3 here, so write it as an `r_ergm.R` addition and
     let CI produce the goldens.
   - `latent_posterior_d1`, `latent_posterior_d2`: latentnet (needs ergm), with the priors matched.
   - `ergm_terms_change_sums_undirected`, `ergm_terms_stats_undirected`: ergm is the only source;
     the undirected term rows are under F098/F099. (Later: `ergm_fit_mcmle_gwesp`,
     `ergm_mcmle_gwesp` and, on multi_loops_dir, `ergm_fit_mcmle_gwesp_directed` gained a second
     source, the definition oracle's own Monte Carlo MLE, branch corroborate-1.)
   - `saom_sim_reciprocity`: RSiena is the only SAOM implementation.
   - `css_consensus_romney_batchelder`: sna is the only implementation found.
2. `nx_edge_current_flow_partition`: `current_flow_partition_forced` gives hand answers on three
   fixtures. They do not count, because NetworkX is declared to differ on every `symmetric_nodes`
   fixture. Narrowing that declaration to the fixtures where it really differs (from the
   agreement tables of the refpack) would corroborate them.
3. Weighted rows only on the mid-size weighted fixtures, with no second tool and no hand
   derivation (5):
   - `cx_load_weighted`, `steiner_kou_weighted`, `nxo_prominent_group_options` (NetworkX only;
     later the value of the last is corroborated in `nxo_prominent_value_options` and its group
     order named `tool_order`, branch corroborate-1);
   - `core_periphery_weighted` (one 15-node fixture, exhaustive);
   - `voronoi_weighted` (python-igraph differs on all seven: its radius search, random ties,
     directed lengths).
4. Large generated outputs (2): `gen_dgm` (370 lines) and `gen_triangular_lattice`
   (python-igraph's `Triangular_Lattice` numbers nodes differently, and the row is a numbered
   edge list).
5. One lineage only (1): `spinglass_quality` (R igraph; python-igraph is the same lineage). A
   non-igraph spinglass is needed.
6. Defined by random draws, with no forced case (4): `ap_nx_random` (even on one node the
   randomized partition is a draw), `cx_cfb_approx` (sampled pairs), `small_world_omega`,
   `worlds_closeness_summary`.
7. The candidate's API limits, not values (3): `gen_invalid`, `implicit_invalid`, `io_invalid`.
   The rows mix inputs outside the domain with the candidate's own caps (17 DGM generations,
   binomial tree order 40, a node limit), so no tool or hand answer reproduces the whole row.
8. Contract checks of the candidate's own output, all ones by construction, with no second source
   possible by design; each needs a named reason at the lock (16):
   - `bcapprox_threads`, `epi_valid`;
   - `layout_fr_barnes_hut_properties`, `layout_fr_properties`, `layout_fr_properties_weighted`,
     `layout_stress_properties`, `layout_stress_properties_weighted` (repeatability, threads,
     component gaps; the manifest notes that no reference tool promises them);
   - `latent_fit_d1_check`, `latent_fit_d2_check`, `latent_fit_d3_check`, `latent_sample_check`;
   - `sbm_fit_check`, `sbm_fit_dc_check`, `sbm_fit_merge_split_check`, `sbm_sample_check`,
     `sbm_sample_dc_check`.

Rows: most of the 4020 uncorroborated rows sit in partial entries whose second source covers one
or two small fixtures (the temporal, rem, structure_nx and planarity entries hold 26 each). Only
a tool covering every fixture lowers them in bulk; the tie-rule notes (JGraphT on the orderings
and on path-growing matching) show why several have none.

## CI notes

- The verify at c4c36635c (48990635312) failed in two groups, for reasons outside this branch:
  - `system`: HTTP 429 when fetching the Gephi and JGraphT jars.
  - `r`: the protocol step's second emit of `ergm_mcmle_gwesp` on karate differed in bytes from
    the script's run (MCMC). The same kind of failure (`backbone` on a real fixture) hit
    another branch's verify the same morning.
- Every other group passed, the pyigraph and infomap groups among them.
