# N11b second sources: state and resume note

Branch n11b-second-sources (communities, community_nx, models_fit, ergm,
trees_random, epidemics, random_walks, sbm, latent_space). Merged with main
through 11ef8ef0 (N11a). Pin after the merge: 300 uncorroborated entries,
39 without a reference, 8296 uncorroborated rows (main had 327 / 39 / 8659).

## Second sources added

- NetworkX (the existing `*_networkx_oracle.py` units): label propagation
  fixed point and its variants, fluid communities group count, Girvan-Newman
  cut at three groups, Leiden CPM quality, the random spanning tree edge and
  pair frequencies (rst_*), random walk validity (rw_valid, rws_nodes). The
  spanning tree unit draws only on its `only_on` fixtures and returns None
  elsewhere, because unit.main does not filter.
- Infomap: map_equation and map_equation_weighted (the codelength of the
  fixed partition).
- graph-tool: sbm_fit_optimum and sbm_fit_dc_optimum on their `only_on`
  fixtures.
- Definition (harness/oracles/ergm_definition_oracle.py, `catalog_value`):
  the directed and bipartite term catalogs (ergm_terms_stats_*,
  ergm_terms_change_sums_*), change sums by toggling every dyad, and MPLE on
  every fixture with a finite estimate. All are compared with ergm.
- trees_random definition: the Laplacian pseudo-inverse is
  inv(L + J/n) - J/n.
- Known-answer families (answers/families): epidemic_isolated_nodes,
  sbm_single_node, ergm_tiny_networks, lukes_single_node,
  latent_single_node and saom_two_actors. Every plant is caught.

## Disagreements, explained

- F098: ergm's degcrossprod is half the mean over ties of d(i) d(j)
  that its help page states (a defect; measured on 18 fixtures).
- F099: ergm's tripercent is accurate only to about 5e-8 relative (a limitation,
  5 of 19 fixtures).
- ergm_terms_change_sums_directed on multi_loops_dir: ergm gives 332 and
  the definition gives 382 on the Symmetrize term (declared `differs_on`;
  the cause is not established).
- exact5_dir gwesp/ttriple fits: ergm fails from both the MPLE start and a
  zero start. The zero-start refit was tried and reverted (8c4a3f3e).

## Remaining gaps (no second source, with the reason)

- The Infomap and graph-tool bounds are no-reference by design.
- rst_chi_square, nx_naive_greedy, and the ergm operator, tergm and valued
  terms cannot be run by a second tool here.
- The *_check entries are self-checks of the candidate.
- The communities definition goldens depend on the candidate's partition.
  The nx_* seeded entries are defined by NetworkX's random draws.
- The undirected ergm catalog rows stay single-source: F098, F099, and the
  single_node conventions.

## Leads not pursued

- EoN for continuous SIS.
- graph-tool SEIR with exposed=True.
- latent_space pair cases: done (answers/families/latent_pair.toml, 5 rows corroborated;
  sin added to closed_form).

## Runs

- Updates: 48791375902 (networkx, infomap, graph-tool), 48791403451
  (trees_random definition), 48798420569 (ergm/saom definition),
  48803865310 (R, zero-start refit; reverted).
- Verify: 48803252824 (base-3 failed; fixed in 6c40a634), 48812238745
  (base-3 green); 48831414285 (cancelled: the replay on the merged head
  found the NetworkX spanning tree sides without a golden on single_node,
  now declared undefined there); the full verify on the final head is
  named in the report.

## Resume

1. Read the outcome of the last oracles verify on this branch. If a job fails, fix only the
   entries this branch changed.
2. Accept goldens only for the changed entries (`git checkout
   oracles/<run id> -- <paths>`). The CI output branches also carry
   environment drift at the 1e-15 level; leave that out.
3. Next targets come from answers/lanes.md (lane N11b), starting with the
   leads above.
