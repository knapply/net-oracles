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

One hosted job per oracle job group (`scripts/oracle_jobs.py`): the four shards of the main Python interpreter, the isolated environments of igraph (Python), NetworKit and rustworkx, and R; each installed as the [oracles workflow](https://github.com/knapply/net-oracles/blob/main/.github/workflows/oracles.yml) installs it. The scripts are the definition and NetworkX scripts of each area (except the stochastic or model-fitting areas: temporal, rem, ergm, latent, sbm, siena, rewiring, models), the igraph, NetworKit and rustworkx tool scripts, and the R scripts but those of the same areas. `NETORACLES_FIXTURES_DIR` and `NETORACLES_GOLDEN_DIR` point each script at the graphs and at a scratch directory; nothing is reimplemented.

A script written for the curated corpus may stop on a generated graph (the null graph, negative weights, a division by zero) or take far longer on one graph than on the rest, so every script runs once per graph, on a directory that holds that graph alone: a failure or a timeout (180 seconds) costs that graph only and is recorded with the script's last lines of output. Graphs run from the smallest; a script stops starting new graphs after 3600 seconds of work (more for the R inference, block-model and community scripts), and the graphs left are recorded as timed out. Every script runs under a 4 GB address-space limit. A job group of more than eight scripts is split into shards, one hosted job each.

## Pairs and outcomes {#pairs}

For a graph and a manifest entry that applies to it, each oracle of the entry is a side: `undefined` where the oracle declares no unique value (`undefined_on`, `undefined_when`, `only_on`), `notrun` where it wrote nothing, else it has values. Two sides with values are compared under the entry's mode with twice the looser of their tolerances (each tolerance bounds a side's distance from the value, so two correct sides may be twice as far apart); a `partial` side only where it has a value.

| Outcome | Meaning |
|---|---|
| agree | equal under the mode and tolerance |
| bound | a side is a one-sided bound (`compare: ge` or `le`, a heuristic tool): not ordered against another |
| documented | they differ on a graph whose tags meet either side's `differs_when` (or listed in `differs_on`, `pending_on`) |
| differs | anything else: a disagreement key |

A disagreement key is (entry, side, side). It is **known** when one side is the `tool` of a known key of that entry (and the key's optional `against` list admits the other side); **contradicted** when every such key blames a tool other than the definition oracle, and on that graph the definition oracle answered and agrees with the blamed tool; otherwise **unknown**. The night fails on a contradicted key or a case that does not reproduce; unknown keys are listed as warnings for triage.

## Fuzz packs {#packs}

`fuzzpack-DATE-SEED.tar.zst`, with its sha256, in the workflow artifact `fuzzpack-SEED` of each run. Fetch it with `python3 scripts/artifact.py fetch RUN_ID fuzzpack-SEED --out DIR --allow-failed` (the run may have failed only in its triage step), which checks the artifact against the digest the uploading job printed. The pack holds:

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

Groups and keys of `fuzz/known/` (oracle bugs: `oracle_bugs.toml`; conventions: `conventions.toml`). A key names the entry and the tool the triage finds at fault or out of step; each has at least one case in `fuzz/cases/`, checked every night. *Reproduced*: a hosted run reproduced the disagreement between tools on a case (runs of 6 December 2026). *Pending*: on its cases the other side has not yet answered on a hosted runner (the R inference script and a definition script ran out of time), so the key awaits a run where both sides answer.

| Group | Class | What | Keys (entry: tool) | State |
|---|---|---|---|---|
| [O1](#o1) | oracle bug | NetworkX returns round-off or -inf where the assortativity coefficient is undefined (a variance that is zero in exact arithmetic) | `assort_numeric`: networkx, `assort_numeric_subset`: networkx, `assortativity_degree_networkx`: networkx, `assortativity_values_networkx`: networkx | reproduced |
| [O2](#o2) | oracle bug | The script reads the weight matrix as the 0/1 adjacency, so an edge of weight 0 (igraph: weight 0 or below) disappears | `dyad_census`: sna, `krackhardt_dimensions`: sna, `symmetrize_max`: igraph, `symmetrize_strong`: igraph, `symmetrize_weak`: igraph | reproduced |
| [O4](#o4) | oracle bug | The definition oracle of nx_girvan_newman disagrees with NetworkX (tie rule of the removed edge) | `nx_girvan_newman`: definition | reproduced |
| [C1](#c1) | convention | backbone and zero weights | `bb_disparity`: backbone, `bb_disparity_kept`: backbone, `bb_lans`: backbone, `bb_mlf`: backbone, `bb_mlf_directed`: backbone | reproduced |
| [C2](#c2) | convention | Negative weights: outside the domain of the definition and of backbone | `bb_disparity`: definition, `bb_disparity_directed`: backbone, `bb_disparity_directed`: definition, `bb_disparity_kept`: definition, `bb_lans`: definition, `bb_lans_directed`: definition | reproduced |
| [C3](#c3) | convention | backbone's directed LANS tests only the source side | `bb_lans_directed`: backbone | reproduced |
| [C4](#c4) | convention | blockmodeling reads a negative tie as present | `blockmodel_criterion_generalized`: blockmodeling, `blockmodel_criterion_regular`: blockmodeling, `blockmodel_criterion_structural`: blockmodeling | reproduced |
| [C5](#c5) | convention | igraph's adjusted Rand index is NaN for two trivial partitions | `compare_adjusted_rand`: igraph | pending |
| [C6](#c6) | convention | A self-loop carries current in NetworkX's current-flow measures | `cx_cfb`: networkx, `cx_cfb_approx`: networkx, `cx_cfb_raw`: networkx, `cx_cfb_weighted`: networkx, `cx_ecfb`: networkx, `cx_ecfb_raw`: networkx | reproduced |
| [C7](#c7) | convention | Parallel edges: collapsed or merged by the tool | `cx_cfb_raw`: netrankr | reproduced |
| [C9](#c9) | convention | Ties broken by the tool's own order | `betweenness_weighted_strength`: networkx, `edge_betweenness_weighted_strength`: networkx, `girvan_newman_membership`: networkx | reproduced |
| [C10](#c10) | convention | sna dichotomizes by a quantile of all matrix cells | `dichotomize_density`: sna | reproduced |
| [C11](#c11) | convention | Eigenvector centrality of a digraph that is not strongly connected | `eigenvector_sna`: sna | reproduced |
| [C12](#c12) | convention | A self-loop in graph edit distance with labels | `ged_labels`: networkx | reproduced |
| [C13](#c13) | convention | Negative weights: outside the measure's domain | `twomode_eigenvector`: igraph | reproduced |
| [C14](#c14) | convention | keyplayer on degenerate inputs (one node, isolates) | `kpp_distance_fragmentation_single_weighted`: keyplayer, `kpp_distance_reach_single`: keyplayer, `kpp_distance_reach_single_in`: keyplayer, `kpp_distance_reach_single_weighted`: keyplayer | reproduced |
| [C16](#c16) | convention | sna on edgeless or one-node networks | `lr_qap`: sna, `motif_census_3`: sna, `motif_census_3_directed`: sna, `network_autocorrelation_correlation`: sna, `network_autocorrelation_covariance`: sna, `network_autocorrelation_geary`: sna, `network_autocorrelation_geary_total`: sna, `network_autocorrelation_moran`: sna, `network_autocorrelation_moran_in`: sna | pending, reproduced |
| [C17](#c17) | convention | sna's lnam optimizer leaves the parameter space | `network_error_model`: sna, `network_lag_model`: sna, `network_lag_model_weighted`: sna | pending, reproduced |
| [C20](#c20) | convention | Network autocorrelation models are not identified on two nodes or without ties | `network_error_model`: definition, `network_lag_model`: definition, `network_lag_model_weighted`: definition | pending |

### Evidence {#evidence}

**O1** {#o1} NetworkX returns round-off or -inf where the assortativity coefficient is undefined (a variance that is zero in exact arithmetic). A star or a regular target set gives a zero variance; NetworkX returns 1.9e-8, 1.5e-8 or -inf where the definition oracle declares the coefficient undefined.

**O2** {#o2} The script reads the weight matrix as the 0/1 adjacency, so an edge of weight 0 (igraph: weight 0 or below) disappears. On a zero-weight edge sna counts the pair as a null dyad while NetworkX, igraph and the definition oracle count a tie; igraph's symmetrize drops edges of weight 0 or below that the definition and sna keep.

**O4** {#o4} The definition oracle of nx_girvan_newman disagrees with NetworkX (tie rule of the removed edge). On a 9-node, 17-edge graph the definition oracle's nx_girvan_newman gives (0, 0, 3), NetworkX (0, 0, 0). Which tie rule the definition script applies has not been read yet.

**C1** {#c1} backbone and zero weights. On a path with one zero-weight edge backbone gives 1.0 or NaN where the definition oracle gives 0.0 or 1.0.

**C2** {#c2} Negative weights: outside the domain of the definition and of backbone. With negative weights the definition oracle and backbone return no score or a different number of rows; a backbone score of a negative weight is not defined by the sources.

**C3** {#c3} backbone's directed LANS tests only the source side. backbone's directed LANS p-value is the source-side share; the definition takes the smaller of the source-side and target-side values.

**C4** {#c4} blockmodeling reads a negative tie as present. A single edge of weight -1 or -2: blockmodeling reads the tie as present (|w| > 0), the definition oracle reads only positive weights as ties.

**C5** {#c5} igraph's adjusted Rand index is NaN for two trivial partitions. On edgeless networks igraph's adjusted Rand index of two trivial partitions is NaN; the definition oracle gives 1.

**C6** {#c6} A self-loop carries current in NetworkX's current-flow measures. On a 6-node weighted graph with one self-loop every node but the loop's end agrees to 1e-15; NetworkX lets the loop carry current (the loop's own edge scores 0.126), the definition oracle does not.

**C7** {#c7} Parallel edges: collapsed or merged by the tool. netrankr ignores the multiplicity of a parallel edge (1.0 against the definition's 1.1429 on a 4-node network).

**C9** {#c9} Ties broken by the tool's own order. Ties broken by the tool's own order: NetworkX's weighted betweenness on half-integer weights (2514.42 against 2514.25 for igraph and tnet), and the Girvan-Newman membership at an equal edge betweenness.

**C10** {#c10} sna dichotomizes by a quantile of all matrix cells. sna takes a quantile of all matrix cells; the definition keeps whole weight levels. Hit on two-node networks with one edge.

**C11** {#c11} Eigenvector centrality of a digraph that is not strongly connected. Arcs 0->1, 0->2, 2->0: sna gives node 0 0.4472, the definition oracle 0.7071; the leading eigenvector of a reducible digraph is not unique outside the strongly connected core.

**C12** {#c12} A self-loop in graph edit distance with labels. ged_labels on a two-node network with a loop.

**C13** {#c13} Negative weights: outside the measure's domain. igraph's eigenvector of a two-mode network with negative weights (0.523) against the definition's 0 (a matrix with mixed signs has no Perron vector).

**C14** {#c14} keyplayer on degenerate inputs (one node, isolates). On one node with a loop keyplayer gives -1.0, the definition oracle 1.0; on 3 nodes and one edge the weighted fragmentation is 0.0 against 0.5.

**C16** {#c16} sna on edgeless or one-node networks. On edgeless networks sna's autocorrelation indices are 0.0 where the definition oracle declares them undefined (NaN), and lr_qap fits a constant design (round-off); motif census of one node fails in sna.

**C17** {#c17} sna's lnam optimizer leaves the parameter space. sna's lnam BFGS runs outside the parameter space (-1, 1) of a row-normalised W: rho 0.2857 against the definition's 0.3158 on a 4-node network with one edge.

**C20** {#c20} Network autocorrelation models are not identified on two nodes or without ties. On two nodes, or with no ties, the network autocorrelation models are not identified: the fits of the definition oracle and sna differ, as expected of a model with more parameters than observations.

{% endraw %}
