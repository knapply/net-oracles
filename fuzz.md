---
title: Fuzz
layout: default
nav_order: 11
---

{% raw %}

# Fuzz: the tools against each other on random graphs

Every night the oracle scripts of this repository run unchanged on a few dozen seeded random graphs, on GitHub-hosted runners, and every pair of tools that answered for the same graph and measure is compared. The graphs and every tool's values are published as a **fuzz pack**; disagreements are classified by **known keys**: oracle bugs and conventions that have been triaged, with the evidence below. A disagreement no key explains is listed for triage.

Code: [`fuzz/`](https://github.com/knapply/net-oracles/tree/main/fuzz) (generators, runner, triage, known keys, cases), [`scripts/fuzzpack.py`](https://github.com/knapply/net-oracles/blob/main/scripts/fuzzpack.py) (packs and replay), [`.github/workflows/fuzz.yml`](https://github.com/knapply/net-oracles/blob/main/.github/workflows/fuzz.yml) (the nightly).

## Graphs {#graphs}

`fuzz/generators.py` draws a graph from a seed, a size tier and a family; the same seed always gives the same graph. Families: empty, single node (with and without loops), isolates, path, cycle, star (in or out), clique, sparse and dense G(n, p), G(n, m), preferential attachment (power-law degrees), stochastic block model, several components, two-mode (with node types), directed graphs with mutual and one-way ties, trees, and messy graphs with self-loops and parallel edges; any family may also get a few loops and parallel edges. Weights: none, integers, integers with many ties, reals, reals with ties, with zeros, with negatives. Node labels are shuffled. Tiers: small (0 to 12 nodes, where the exact definition oracles run), medium (13 to 200), large (201 to 3000).

A night's graphs are a function of its seed (`YYYYMMDD000` of the date, UTC): every family twice in the small tier, every family that the tier can hold once in the medium tier (empty and single node exist only in the small tier), and four large graphs cycling through the families. Tags are computed from the graph alone, as for the corpus (`harness/common.py`), so a convention declared by tag (`differs_when`, `undefined_when`) applies alike to the corpus and to generated graphs; a declaration by fixture name never matches a generated graph.

The known-key cases of `fuzz/cases/` (below) are added to every night's graphs, so each known key is checked every night.

## What runs {#what-runs}

One hosted job per oracle job group (`scripts/oracle_jobs.py`): the four shards of the main Python interpreter, the isolated environments of igraph (Python), NetworKit, rustworkx and cdlib, and R; each installed as the [oracles workflow](https://github.com/knapply/net-oracles/blob/main/.github/workflows/oracles.yml) installs it. The scripts are the definition and NetworkX scripts of each area (except the stochastic or model-fitting areas: temporal, rem, ergm, latent, sbm, siena, rewiring, models), the igraph, NetworKit, rustworkx and cdlib tool scripts, and the R scripts but those of the same areas. `NETORACLES_FIXTURES_DIR` and `NETORACLES_GOLDEN_DIR` point each script at the graphs and at a scratch directory; nothing is reimplemented.

A script written for the curated corpus may stop on a generated graph (the null graph, negative weights, a division by zero) or take far longer on one graph than on the rest, so every script runs once per graph, on a directory that holds that graph alone: a failure or a timeout (180 seconds; 960 for the R inference script, which gives each of its three model fits up to 300 seconds itself) costs that graph only and is recorded with the script's last lines of output. The known-key cases run first and the budget does not stop them (the R inference script runs only the cases of its own area, since its model fits run to their 300-second limit and fail on graphs of two or three nodes); then the graphs run from the smallest; a script stops starting new graphs after 3600 seconds of work (more for the R inference, block-model and community scripts), and the graphs left are recorded as timed out. Every script runs under a 4 GB address-space limit. A job group of more than eight scripts is split into shards, one hosted job each. Each job writes the sha256 of every file it produced (`FILES.sha256`); the pack job takes a group's files only when they match that list, downloads the groups that do not match again (twice), and fails, naming them, if any is still incomplete, so a pack is never built from part of a group's files.

## Pairs and outcomes {#pairs}

For a graph and a manifest entry that applies to it, each oracle of the entry is a side: `undefined` where the oracle declares no unique value (`undefined_on`, `undefined_when`, `only_on`), `notrun` where it wrote nothing, else it has values. Two sides with values are compared under the entry's mode with twice the looser of their tolerances (each tolerance bounds a side's distance from the value, so two correct sides may be twice as far apart); a `partial` side only where it has a value.

| Outcome | Meaning |
|---|---|
| agree | equal under the mode and tolerance |
| bound | a side is a one-sided bound (`compare: ge` or `le`, a heuristic tool): not ordered against another |
| documented | they differ on a graph whose tags meet either side's `differs_when` (or listed in `differs_on`, `pending_on`) |
| differs | anything else: a disagreement key |

A disagreement key is (entry, side, side). It is **known** when one side is the `tool` of a known key of that entry, or the key names any side (`*`), the key's optional `against` list admits the other side and the graph carries one of the key's optional `when` tags; **contradicted** when every such key blames a tool other than the definition oracle, and on that graph the definition oracle answered and agrees with the blamed tool; otherwise **unknown**. The night fails on a contradicted key, an unknown key or a case that does not reproduce (a case that gives a reason it cannot be compared between tools passes when that reason still holds: `not_runnable`, only the case's tool answers; `unstable`, every side answers); unknown keys are also listed as warnings, for triage. A case checks the entry it names and the entries of its optional `also` list on the same graph.

## Fuzz packs {#packs}

`fuzzpack-DATE-SEED.tar.zst`, with its sha256, in the workflow artifact `fuzzpack-SEED` of each run. A green run of the schedule or of a push to main also publishes it on the release `fuzz-SEED` (one release per seed, never marked latest; the first green run of a seed publishes it and its assets are never replaced), with `fuzz-pack.json` (seed, run, commit, pack name and sha256): that is the routine way to fetch a pack, over plain HTTPS from `https://github.com/knapply/net-oracles/releases/download/fuzz-SEED/<pack>`, checked against a sha256 the reader pins. Any other run's pack is fetched with `python3 scripts/artifact.py fetch RUN_ID fuzzpack-SEED --out DIR --allow-failed` (the run may have failed only in its triage job), which checks the artifact against the digest the uploading job printed. The pack holds:

| File | Content |
|---|---|
| `PACK.json` | schema, name, seed, plan, harness commit, generator salt, tool versions, counts per family and tier, rows per class, pairs per outcome, keys per status |
| `FILES.sha256` | sha256 of every other file |
| `graphs/<graph>/` | `edges.csv` and `meta.json` of each graph, as corpus fixtures |
| `graphs.tsv` | per graph: kind (generated or case), tier, seed, family, parameters, n, m, directed, weighted, tags |
| `manifest/` | the manifest at the commit: the rules of every row |
| `values/<oracle>/<graph>/<entry>.csv` | every tool's values, in the golden layout, with each oracle's `VERSION` |
| `rows.tsv` | one line per (graph, entry, oracle) with values or declared undefined: mode, tolerance, class (value, bound, documented, undefined), flags, value file and sha256 |
| `scripts.json` | per script: status, seconds, the graphs it stopped on, graphs timed out |
| `known/`, `cases/` | the known keys and case descriptions at the commit |
| `triage.json`, `disagreements.tsv` | the triage of this page, and every pair outcome other than agree or bound |

Every pack is built twice and the two builds must give the same bytes (sorted members, fixed owners, modes and timestamps, a fixed compression level). `python3 scripts/fuzzpack.py verify PACK` checks the sha256 files, regenerates every generated graph from its seed byte for byte, and recomputes `rows.tsv` and the triage from the pack's own files.

## Replaying a candidate {#replay}

A candidate implementation consumes a pack without running any tool:

```sh
python3 scripts/fuzzpack.py cells PACK                    # graph <TAB> entry: what to compute
# the candidate writes DIR/<graph>/<entry>.csv (or DIR/<graph>/<entry>.error)
python3 scripts/fuzzpack.py replay PACK --candidate DIR --out replay.json
```

A value file is a header line `value` and one value per line, several values of a group on one line separated by spaces, `NA` or `nan` for an undefined value: the format of the pack's own value files. `replay` compares the candidate with every oracle row of each cell as the reference comparison does (the oracle's mode, `ge` and `le` as bounds the candidate must reach, the oracle's tolerance, `partial`, the classes of `rows.tsv`). Outcomes per row: match, documented, FAIL, candidate_error, missing, undefined. A FAIL against a tool that a known key blames for that entry carries the key's class and group; every other FAIL is the candidate's to explain.

## Known keys {#known-keys}

Groups and keys of `fuzz/known/` (oracle bugs: `oracle_bugs.toml`; conventions: `conventions.toml`; the comparison set-up: `harness.toml`). A key names the entry and the tool the triage finds at fault or out of step, or *any side* for an input outside the measure's domain, where no side is right; a key may be limited to graphs that carry one of its tags (in brackets). Each key has at least one case in `fuzz/cases/`, checked every night. *Reproduced*: a hosted run reproduced the disagreement between tools (runs of 6 December 2026; the keys of groups O5 to O7, C21 to C24 and H1 to H3 were triaged from run 47691966295, and their cases were cut from its graphs; groups O8 to O11 and H4, and the C21 keys of closeness_weighted, edge_betweenness_weighted, paths_count_weighted, information_centrality_weighted and eigenvector_weighted, from run 47743211620 of 7 December, cases cut from its graphs). *Not comparable*: on the key's cases only one side can answer (the other declines the input, for the reason the case gives), so the key describes a difference with a candidate, not between tools. *Unstable*: the value is not unique on the case, so the tools may or may not differ from run to run.

| Group | Class | What | Keys (entry: tool) | State |
|---|---|---|---|---|
| [O1](#o1) | oracle bug | NetworkX returns round-off or -inf where the assortativity coefficient is undefined (a variance that is zero in exact arithmetic) | `assort_numeric`: networkx, `assort_numeric_subset`: networkx, `assortativity_degree_networkx`: networkx, `assortativity_values_networkx`: networkx | reproduced |
| [O2](#o2) | oracle bug | The script reads the weight matrix as the 0/1 adjacency, so an edge of weight 0 (igraph: weight 0 or below) disappears | `dyad_census`: sna, `krackhardt_dimensions`: sna, `krackhardt_lubness`: sna (zero_weights), `symmetrize_max`: igraph, `symmetrize_strong`: igraph, `symmetrize_weak`: igraph | reproduced |
| [O4](#o4) | oracle bug | The definition oracle of nx_girvan_newman disagrees with NetworkX (tie rule of the removed edge) | `nx_girvan_newman`: definition | reproduced |
| [O5](#o5) | oracle bug | r_tnet.R hands tnet only the ties whose summed weight is not 0, so a zero-weight tie disappears | `clustering_barrat`: tnet (zero_weights) | reproduced |
| [O6](#o6) | oracle bug | The script passes the weighted graph; NetworkX builds the matrix from the weights and keeps the nonzero entries, so a zero-weight edge disappears | `cx_cbc`: networkx (zero_weights) | reproduced |
| [O7](#o7) | oracle bug | Shortest paths through a zero-length edge: the oracle counts a node as lying on shortest paths it is not on (the definition oracle by the distance test, the tools by counting paths at tied distances), so even a tree gets wrong values | `betweenness_weighted`: definition (zero_weights), `betweenness_weighted`: networkit (zero_weights), `betweenness_weighted`: networkx (zero_weights), `cx_bc_all_distinct_weighted`: definition (zero_weights), `cx_bc_all_distinct_weighted`: networkx (zero_weights), `cx_bc_sampled_weighted`: definition (zero_weights), `cx_bc_sampled_weighted`: networkx (zero_weights), `cx_bc_subset_nx_weighted`: definition (zero_weights), `cx_percolation_weighted`: definition (zero_weights), `cx_percolation_weighted`: networkx (zero_weights) | reproduced |
| [O8](#o8) | oracle bug | NetworkX does not recognise a cycle of 26 or more nodes as distance-regular (is_distance_regular is False and intersection_array raises), though every cycle is distance-regular | `st_intersection`: networkx | reproduced |
| [O9](#o9) | oracle bug | Communicability betweenness in double precision: on a graph with long shortest paths the walk counts G_pq of distant pairs fall below the rounding error of the matrix exponential, so the ratios (G_pq - G_pq(r)) / G_pq lose their accuracy in every oracle, each in its own way | `cx_cbc`: centiserve, `cx_cbc`: definition, `cx_cbc`: networkx | reproduced |
| [O10](#o10) | oracle bug | NetworKit's adjacency eigensolver gives different results from call to call: when one of the requested eigenvalues is repeated, it sometimes returns it once and the next one in its place: from run to run on the same graph the three largest come out as 1.802, 1.732, 1.732 (right) or 1.802, 1.732, 1.618 | `eig_adjacency_largest`: networkit | unstable |
| [O11](#o11) | oracle bug | NetworkX returns a coefficient where it is 0/0: when every target degree is the same the variance is 0 and the coefficient is undefined, but NetworkX's floating-point sums leave a value near 0 (2.8e-8) | `assort_degree_subset`: networkx | reproduced |
| [C1](#c1) | convention | backbone and zero weights | `bb_disparity`: backbone, `bb_disparity_kept`: backbone, `bb_lans`: backbone, `bb_mlf`: backbone, `bb_mlf_directed`: backbone | reproduced |
| [C2](#c2) | convention | Negative weights: outside the domain of the definition and of backbone | `bb_disparity`: definition, `bb_disparity_directed`: backbone, `bb_disparity_directed`: definition, `bb_disparity_kept`: definition, `bb_lans`: definition, `bb_lans_directed`: definition | reproduced |
| [C3](#c3) | convention | backbone's directed LANS tests only the source side | `bb_lans_directed`: backbone | reproduced |
| [C4](#c4) | convention | blockmodeling reads a negative tie as present | `blockmodel_criterion_generalized`: blockmodeling, `blockmodel_criterion_regular`: blockmodeling, `blockmodel_criterion_structural`: blockmodeling | reproduced |
| [C5](#c5) | convention | igraph's adjusted Rand index is NaN for two trivial partitions | `compare_adjusted_rand`: igraph | reproduced (local cdlib run) |
| [C6](#c6) | convention | A self-loop carries current in NetworkX's current-flow measures | `cx_cfb`: networkx, `cx_cfb_approx`: networkx, `cx_cfb_raw`: networkx, `cx_cfb_weighted`: networkx, `cx_ecfb`: networkx, `cx_ecfb_raw`: networkx | reproduced |
| [C7](#c7) | convention | Parallel edges: collapsed or merged by the tool | `cx_cfb_raw`: netrankr | reproduced |
| [C9](#c9) | convention | Ties broken by the tool's own order | `betweenness_weighted_strength`: networkx, `edge_betweenness_weighted_strength`: networkx, `girvan_newman_membership`: networkx | reproduced |
| [C10](#c10) | convention | sna dichotomizes by a quantile of all matrix cells | `dichotomize_density`: sna | reproduced |
| [C11](#c11) | convention | Eigenvector centrality of a digraph that is not strongly connected | `eigenvector_sna`: sna | reproduced |
| [C12](#c12) | convention | A self-loop in graph edit distance with labels | `ged_labels`: networkx | reproduced |
| [C13](#c13) | convention | The leading eigenvalue is repeated (two components of equal spectral radius), so the eigenvector is not unique | `twomode_eigenvector`: igraph | unstable |
| [C14](#c14) | convention | keyplayer on degenerate inputs (one node, isolates) | `kpp_distance_fragmentation_single_weighted`: keyplayer, `kpp_distance_reach_single`: keyplayer, `kpp_distance_reach_single_in`: keyplayer, `kpp_distance_reach_single_weighted`: keyplayer | reproduced |
| [C16](#c16) | convention | sna on edgeless or one-node networks | `lr_qap`: sna, `motif_census_3`: sna, `motif_census_3_directed`: sna, `network_autocorrelation_correlation`: sna, `network_autocorrelation_covariance`: sna, `network_autocorrelation_geary`: sna, `network_autocorrelation_geary_total`: sna, `network_autocorrelation_moran`: sna, `network_autocorrelation_moran_in`: sna | reproduced; `lr_qap`: not comparable |
| [C17](#c17) | convention | sna's lnam optimizer leaves the parameter space | `network_error_model`: sna, `network_lag_model`: sna, `network_lag_model_weighted`: sna | reproduced |
| [C20](#c20) | convention | Network autocorrelation models are not identified on two nodes or without ties | `network_error_model`: definition, `network_lag_model`: definition, `network_lag_model_weighted`: definition | not comparable |
| [C21](#c21) | convention | Negative weights: outside the measure's domain (lengths, capacities or tie strengths must not be negative) | `betweenness_weighted`: any side (negative_weights), `closeness_weighted`: any side (negative_weights), `closeness_wf_weighted`: any side (negative_weights), `constraint_weighted`: any side (negative_weights), `cx_bc_all_distinct_weighted`: any side (negative_weights), `cx_bc_sampled_weighted`: any side (negative_weights), `cx_bc_subset_nx_weighted`: any side (negative_weights), `cx_percolation_weighted`: any side (negative_weights), `distances_weighted`: any side (negative_weights), `edge_betweenness_weighted`: any side (negative_weights), `effective_size_weighted`: any side (negative_weights), `eigenvector_weighted`: any side (negative_weights), `flow_gomory_hu_values`: any side (negative_weights), `flow_max_value`: any side (negative_weights), `flow_max_value_multi`: any side (negative_weights), `flow_min_cut_largest`: any side (negative_weights), `flow_min_cut_largest_multi`: any side (negative_weights), `flow_min_cut_smallest`: any side (negative_weights), `gb_maxflow`: any side (negative_weights), `group_closeness_weighted`: any side (negative_weights), `gt_voronoi_distance`: any side (negative_weights), `information_centrality_weighted`: any side (negative_weights), `nxo_directed_clustering_weighted`: any side (negative_weights), `paths_count_weighted`: any side (negative_weights), `proximity_prestige_weighted`: any side (negative_weights) | reproduced |
| [C22](#c22) | convention | Zero-strength ties: outside the measure's domain; a tie of weight 0 is a tie for one tool and no tie for another | `constraint_weighted`: any side (zero_weights), `effective_size_weighted`: any side (zero_weights) | reproduced |
| [C23](#c23) | convention | NetworkX's multigraph rule: an edge with a parallel copy is neither a cycle edge nor a chord | `cyc_chordless`: networkx (multi_edges), `cyc_chordless_bound5`: networkx (multi_edges) | reproduced |
| [C24](#c24) | convention | Edges of equal betweenness are removed in NetworkX's order, so the dendrogram and its best level can differ | `girvan_newman`: networkx | reproduced |
| [H1](#h1) | harness | NetworkX sums in floating point: on a coefficient near 0 the cancellation leaves it 1.6e-11 from the exact value, over the comparison's absolute tolerance | `assort_degree`: networkx, `assort_degree_in_in`: networkx, `assort_degree_out_out`: networkx | reproduced |
| [H2](#h2) | harness | On the null graph python-igraph returns 0 like igraph, which the manifest declares undefined there; the python-igraph side lacks that declaration | `average_clustering_zero`: pyigraph (null_graph) | reproduced |
| [H3](#h3) | harness | On the null graph the scripts' second graph of the pair is degenerate (an edge to node -1): NetworkX adds that node, the definition oracle does not | `ged`: any side (null_graph), `ged_node_labels`: any side (null_graph) | reproduced |
| [H4](#h4) | harness | A centralization that is exactly 0 (a regular graph) computed from an eigenvector in floating point: on a 60-node cycle the definition oracle's sum of n differences leaves 3.8e-14, over the absolute tolerance of 1e-14 | `centralization_eigenvector`: definition (symmetric_nodes) | reproduced |

### Evidence {#evidence}

**O1** {#o1} NetworkX returns round-off or -inf where the assortativity coefficient is undefined (a variance that is zero in exact arithmetic). A star or a regular target set gives a zero variance; NetworkX returns 1.9e-8, 1.5e-8 or -inf where the definition oracle declares the coefficient undefined.

**O2** {#o2} The script reads the weight matrix as the 0/1 adjacency, so an edge of weight 0 (igraph: weight 0 or below) disappears. On a zero-weight edge sna counts the pair as a null dyad while NetworkX, igraph and the definition oracle count a tie; igraph's symmetrize drops edges of weight 0 or below that the definition and sna keep. krackhardt_lubness (sna, zero weights only) reads the same matrix: edges 0-1 (weight 2) and 0-2 (weight 0) form one weak component of 3 nodes (LUBness 1 for the definition oracle and NetworkX) but two components for sna, which then has no component of 3 nodes (NaN, -999).

**O4** {#o4} The definition oracle of nx_girvan_newman disagrees with NetworkX (tie rule of the removed edge). On a 9-node, 17-edge graph the definition oracle's nx_girvan_newman gives (0, 0, 3), NetworkX (0, 0, 0). Which tie rule the definition script applies has not been read yet.

**O5** {#o5} r_tnet.R hands tnet only the ties whose summed weight is not 0, so a zero-weight tie disappears. Edges 0-1 (weight 2) and 0-2 (weight 0): node 0 has two neighbours that are not linked, so its Barrat coefficient is 0 for the definition oracle, igraph and python-igraph; the script's tie list drops the zero-weight tie, node 0 is left with one neighbour and tnet's value is NaN (-999). The same reading as O2, in another script.

**O6** {#o6} The script passes the weighted graph to NetworkX's communicability betweenness, which builds the matrix from the `weight` attribute and keeps its nonzero entries, so a zero-weight edge disappears. On a dense 24-node graph with zero weights NetworkX gives 0.3207 for node 0 against centiserve's 0.5198; NetworkX 3.7 run locally on the same graph without weights, and the definition (matrix exponentials with and without each node's edges), give 0.5198.

**O7** {#o7} Shortest paths through a zero-length edge. Edges 0-3 (1), 0-1 (2), 0-2 (0) on 4 nodes form a tree, so every pair of nodes has one simple path and one shortest path: 1-0-3, 1-0-2 and 2-0-3 pass through node 0, no path passes through another node, and the weighted betweenness is 3 at node 0 and 0 elsewhere (on the 3-node tree 0-1 (2), 0-2 (0) it is 1 at node 0). The definition oracle counts v on a shortest s-t path when d(s, v) + d(v, t) = d(s, t), which holds for node 2 on every path through node 0 because d(0, 2) = 0: it gives [5, 0, 2.5, 0]. NetworkX (4 at node 0) and NetworKit (5) count paths at tied distances, which puts both ends of the zero-length edge in each other's predecessor lists. Percolation and the betweenness variants of the centiserve entries go the same way: on the 3-node tree enumeration gives [1, 0, 0], the definition oracle [1, 0, 1], NetworkX's percolation 1.333 at node 0. Recorded against the definition oracle, NetworkX and NetworKit on graphs with zero weights; the oracles are not changed here.

**O8** {#o8} NetworkX does not recognise long cycles as distance-regular. Every cycle is distance-regular: in C_n with n even, a node at distance i from u (0 < i < n/2) has exactly one neighbour at distance i - 1 and one at i + 1, so b = (2, 1, ..., 1) and c = (1, ..., 1, 2), which the definition oracle reports on a 60-node cycle. NetworkX 3.7 run locally: `is_distance_regular(cycle_graph(n))` is True up to n = 24 and False from n = 26 on, and `intersection_array` raises for the same graphs.

**O9** {#o9} Communicability betweenness loses its accuracy in double precision on graphs with long shortest paths. On a 60-node cycle every node has the same value; the closed form (the eigenvalues 2cos(2 pi k / n) of the cycle, and 2cos(k pi / 60) with sine eigenvectors for the path left when a node's edges are removed), evaluated in 60- and 100-digit arithmetic, gives 0.24626499403721950610, and agrees with NetworkX to 1e-15 on an 8-node cycle. The walk count of the most distant pair is 7.8e-33, far below the rounding error of a double-precision matrix exponential, so the ratios lose their digits: on the case (the same cycle, relabelled) the definition oracle and NetworkX (both through scipy's expm) give 0.2463882 to 0.2464019 depending on the node, centiserve 0.2463901 to 0.2464034, each up to 5.6e-4 from the exact value. The relative error of NetworkX on an unweighted cycle grows with its length: 1e-15 at 8 nodes, 4e-12 at 20, 1e-9 at 30, 2.4e-6 at 40, 5.3e-4 at 60. The definition oracle and NetworkX share the error, so the comparison sees it only against centiserve: the keys are the definition oracle against centiserve and centiserve against both (NetworkX is not keyed: where it agrees with the definition oracle a key against it would be contradicted). Since the definition oracle computes at high precision (7 December), it no longer shares NetworkX's error, so NetworkX against the definition oracle is keyed too (fuzz run 47816072907: 0.2463944 against the old definition's 0.2463947 on a long-path graph).

**O10** {#o10} NetworKit's adjacency eigensolver gives different results from call to call when a requested eigenvalue is repeated. The first case has components whose spectral radii are 1.8019 (a 6-node component), sqrt(3) twice (two 4-node stars) and the golden ratio twice (two 4-node paths): the three largest eigenvalues are 1.8019, 1.7321, 1.7321 (numpy's eigvalsh, and the definition oracle). NetworKit 11.3, run locally 240 times on it (6 processes of 40 calls), returned 1.8019, 1.7321, 1.7321 193 times (29 to 35 per process) and 1.8019, 1.7321, 1.6180 otherwise; on the connected 60-node cycle (eigenvalues 2, then 1.98904 twice, then 1.95630 twice) it dropped the repeated 1.98904 in 9 of 240 calls. Run 47743211620 saw the drop on the first graph, run 47758935077 on the cycle and not on the first graph. The cause is a repeated eigenvalue, from symmetry as well as from equal components, which no graph tag captures, so the key has no tag condition, and its case is marked unstable.

**O11** {#o11} NetworkX returns a degree assortativity where it is 0/0. On a 92-node directed tree every node has in-degree 1 except the root, so among the 19 arcs between even nodes the target in-degree is 1 throughout: its variance is 0 (exact rational arithmetic: sum of squares of x 838/19, of y 0, of xy 0), and the coefficient is undefined, as the definition oracle reports. NetworkX 3.7 returns 2.77e-8, the rounding left by its floating-point sums.

**C1** {#c1} backbone and zero weights. On a path with one zero-weight edge backbone gives 1.0 or NaN where the definition oracle gives 0.0 or 1.0.

**C2** {#c2} Negative weights: outside the domain of the definition and of backbone. With negative weights the definition oracle and backbone return no score or a different number of rows; a backbone score of a negative weight is not defined by the sources.

**C3** {#c3} backbone's directed LANS tests only the source side. backbone's directed LANS p-value is the source-side share; the definition takes the smaller of the source-side and target-side values.

**C4** {#c4} blockmodeling reads a negative tie as present. A single edge of weight -1 or -2: blockmodeling reads the tie as present (|w| > 0), the definition oracle reads only positive weights as ties.

**C5** {#c5} igraph's adjusted Rand index is NaN for two trivial partitions. The fixed partitions of the comparison depend only on the number of nodes; on three nodes both are all singletons, so Hubert and Arabie's formula is 0/0: igraph returns NaN, cdlib (through scikit-learn) 1. The fuzz runs had no second side for this entry until cdlib joined them (this change); cdlib run locally on the graphs of run 47691966295 gives 1 on both cases, so they reproduce against igraph.

**C6** {#c6} A self-loop carries current in NetworkX's current-flow measures. On a 6-node weighted graph with one self-loop every node but the loop's end agrees to 1e-15; NetworkX lets the loop carry current (the loop's own edge scores 0.126), the definition oracle does not.

**C7** {#c7} Parallel edges: collapsed or merged by the tool. netrankr ignores the multiplicity of a parallel edge (1.0 against the definition's 1.1429 on a 4-node network).

**C9** {#c9} Ties broken by the tool's own order. Ties broken by the tool's own order: NetworkX's weighted betweenness on half-integer weights (2514.42 against 2514.25 for igraph and tnet), and the Girvan-Newman membership at an equal edge betweenness.

**C10** {#c10} sna dichotomizes by a quantile of all matrix cells. sna takes a quantile of all matrix cells; the definition keeps whole weight levels. Hit on two-node networks with one edge.

**C11** {#c11} Eigenvector centrality of a digraph that is not strongly connected. Arcs 0->1, 0->2, 2->0: sna gives node 0 0.4472, the definition oracle 0.7071; the leading eigenvector of a reducible digraph is not unique outside the strongly connected core.

**C12** {#c12} A self-loop in graph edit distance with labels. ged_labels on a two-node network with a loop.

**C13** {#c13} The leading eigenvalue is repeated (two components of equal spectral radius), so the eigenvector is not unique. The case is a two-mode network whose components are a path of 5 nodes and a star of 4, both with leading eigenvalue sqrt(3) (the measure ignores the weights). In run 47681519277 igraph and the definition oracle picked different components; in run 47691966295 both picked the star (agreeing to 1e-18). The case is marked unstable.

**C14** {#c14} keyplayer on degenerate inputs (one node, isolates). On one node with a loop keyplayer gives -1.0, the definition oracle 1.0; on 3 nodes and one edge the weighted fragmentation is 0.0 against 0.5.

**C16** {#c16} sna on edgeless or one-node networks. On edgeless networks sna's autocorrelation indices are 0.0 where the definition oracle declares them undefined (NaN); motif census of one node fails in sna. `lr_qap` on an edgeless network: sna reports the coefficients of a diverged logistic fit, while the definition oracle has no estimate (every dyad is 0; the manifest declares both sides undefined on its empty fixture, by name, which a generated graph never matches), so the three cases are not comparable between tools.

**C17** {#c17} sna's lnam optimizer leaves the parameter space. sna's lnam BFGS runs outside the parameter space (-1, 1) of a row-normalised W: rho 0.2857 against the definition's 0.3158 on a 4-node network with one edge. All three entries reproduced in run 47691966295 once the R inference script had the time to reach their cases.

**C20** {#c20} Network autocorrelation models are not identified on two nodes or without ties. On the nine cases (two nodes, no ties) the definition oracle returns the boundary of its profile search (rho -0.998) while sna's lnam() raises an error and writes nothing (run 47691966295: the R inference script finished these graphs without a timeout and wrote sna's autocorrelation indices, but no model). The cases are not comparable between tools.

**C21** {#c21} Negative weights: outside the measure's domain. Shortest paths, flows, closeness, constraint, effective size and current flow need lengths, capacities or strengths that are not negative. On the cases with negative weights each tool does its own thing: the definition oracle reports negative flow values (-3) where NetworkX reports 0, negative closeness (-0.125) where NetworkX and NetworKit report 0, distances through negative cycles that differ from rustworkx's, and constraint values that differ between all of the definition oracle, NetworkX and igraph. Run 47743211620 added five entries on small graphs: on a 3-node digraph with arcs 0-2 (-2), 2-0 (2), 1-2 (-2), 2-1 (2), the cycle 0-2-0 has length 0, so there are two shortest walks from 0 to itself (NetworkX counts 2 paths, the definition oracle 1) and edge betweenness differs (6 against 10); the closeness of node 0 is 2 / (-2 + 0) = -1 in the definition oracle and 0 in NetworKit. On a 6-node graph with weights -1 and -2, sna's information centrality is 3.6e16 at one node (a nearly singular matrix) where the definition oracle gives 0.82. On one node with a loop of weight -1 the leading eigenvalue is negative: the definition oracle declares no eigenvector, python-igraph returns 1.

**C22** {#c22} Zero-strength ties: outside the measure's domain. Constraint and effective size weigh each tie by its strength; a tie of weight 0 is a tie for one tool and no tie for another, so the values differ between all of the definition oracle, NetworkX and igraph. (The shortest-path entries with zero-length edges are oracle bugs, [O7](#o7).)

**C23** {#c23} NetworkX's multigraph rule for chordless cycles: an edge with a parallel copy is neither a cycle edge nor a chord. With edge 4-6 doubled, NetworkX reports 0-4-5-6 as chordless (its documented rule 4, reproduced with NetworkX 3.7: cycle 0-4-5-6 with a doubled 4-6 gives [0, 4, 5, 6] and [4, 6]); the definition oracle counts 4-6 as a chord. 41 cycles against 38 on the case.

**C24** {#c24} Edges of equal betweenness are removed in NetworkX's order. On a 9-node, 23-edge G(n, m) graph three edges tie for the highest betweenness at the fifth removal; NetworkX removes the first in its edge order and reaches a level of modularity 0.00567; the definition oracle and igraph, with their own tie rules, find no level above 0. The same tie as igraph's documented `differs_when: [symmetric_nodes]`, on a graph without symmetric nodes.

**H1** {#h1} NetworkX's degree assortativity near 0. On a 127-node directed graph with 16,004 arcs the coefficient is -1.2498437695e-4 exactly (rational arithmetic, run locally) and in the definition oracle; NetworkX's floating-point sums give -1.2498439291e-4, 1.6e-11 away, where the pair's tolerance admits 4.5e-12. The tolerance suits coefficients far from 0; not a tool fault.

**H2** {#h2} average_clustering_zero on the null graph. igraph and python-igraph both return 0 on a graph without nodes; the manifest declares the igraph side undefined there (`undefined_when: [null_graph]`) but not the python-igraph side, so the definition oracle's NaN is compared with python-igraph's 0.

**H3** {#h3} Graph edit distance on the null graph. Both scripts build the second graph of the pair by adding the edges (0, n - 1) and (n, 1 or n - 1); for n = 0 that is an edge to node -1. NetworkX adds node -1 (2 nodes and 1 edge, distance 3); the definition oracle counts n + 1 = 1 node and the edge (distance 2). The pair is degenerate on the null graph.

**H4** {#h4} An eigenvector centralization that is exactly 0. On a regular graph every node has the same eigenvector value, so the centralization is 0; on a 60-node cycle the definition oracle (numpy's eigh, then a sum of n - 1 differences) leaves 3.8e-14 and igraph 2.7e-15, while the absolute tolerance of the entry is 1e-14 (2e-14 for the pair). Rounding, not a tool fault: the tolerance does not allow for a sum of n rounding errors.

{% endraw %}
