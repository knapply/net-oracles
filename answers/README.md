# Known answers and corroboration

A value with one source is not yet an established answer. This directory holds the exact answers
that give a reference value a source independent of every tool, and `lanes.md`, the list of
values that still have only one source.

## The count

`python3 scripts/corroboration.py count` reads the committed harness (manifest, fixtures and
goldens of this commit) and these families, and writes `data/corroboration/`:

- `entries.csv`: one line per manifest entry: its value-checked rows, how many are corroborated
  and by what (below), the lineages with a value and the lineages that agree, and its status:
  `corroborated` (every value-checked row), `partial` (some rows), `uncorroborated` (none),
  `no-reference` (no value-checked row at all).
- `lanes.csv` and `lanes.md` here: every entry that is not corroborated, in its second-source lane
  (N11a: temporal and relational events; N11b: communities, model fits, ERGMs, random processes;
  N11c: shims, graph theory, trees, algorithms; N11d: the rest), with a suggested second source.
- `summary.json`: the counts, per area and per oracle, what corroborates the corroborated rows
  (`corroborated_by`), the pin, every case check and every plant.

The full row table (one line per fixture and entry) is written with `--tables DIR`; its sha256 is
in `summary.json`.

`python3 scripts/corroboration.py check` regenerates all of it and fails when a file is stale,
when a count is above or below `agreement/corroboration_pin.toml` (the counts may not rise, and a
change that lowers one lowers the pin with it), when a case contradicts a reference, when two
reference values of a row disagree, when a plant comes out at the wrong outcome, or when a
definition script imports a tool's package unreviewed.

## What a corroborated row rests on

Corroborated says that two lineages agree, not which two. Each corroborated row names the strongest
basis that holds on it (`basis` in the row table; counted per entry in `entries.csv` and in total in
`summary.json`, `corroborated_by`; the figures are at the top of `lanes.md`):

- `two_tools`: two or more sources outside this repository agree (tools of different lineages, or a
  tool and values printed in the literature);
- `definition_tool`: the definition oracle and exactly one such source. The definition oracle is
  this repository's own code, so the row rests on one outside source and on the reading of the
  definition written here;
- `tool_answer`: one such source and a known-answer case;
- `definition_answer`: the definition oracle and a known-answer case, no tool.

Seven areas hold one tool's functions (NetworkX's: nx_shims, structure_nx, bipartite_nx,
community_nx, nx_power, nx_order, approximation; `[[tool_area]]` in `agreement/lineage.toml`).
There the definition oracle evaluates the procedure that tool documents, and a `definition_tool`
row whose one source is that tool (`tool_area_rows`, `definition_tool_in_tool_area`) shows that the
tool does what its documentation says, not that two independent readings of a published definition
meet. They are counted apart so that nobody has to take the larger figure for the smaller claim.

## Reference values that disagree

Two sides of class `value` and of different lineages on one row are two reference values for one
answer. When they differ beyond the pair tolerance, `check` fails and names the row: a candidate
could not match both, so one of them is not a reference. The repair is one of three: the side's
tolerance is derived from what its method leaves (a power iteration's stopping rule:
`harness/check_manifest.py`, power_tolerance_problems), the side declares its convention
(`differs_on` or `differs_when`, the reason naming the value), or the tool is wrong (a finding).
Widening a tolerance until the pair passes is none of them. A side declared `undefined` may not
hold a finite value where another lineage has one (`harness/check_manifest.py`, undefined_valued):
that declaration would take the side out of this comparison. On one agreeing pair per area a value
is moved by twice the pair tolerance and must come out as a disagreement, and by half of it as
agreement (`pair_plants` in `summary.json`); the corroboration workflow also plants a disagreeing
value in a real row and requires the failure.

## No second source by design

Some entries can never have a second source: a check of the candidate's own output (all ones by
construction), the candidate's refusals of inputs outside its domain, a bound, a page of terms that
runs on no fixture, a heuristic's arbitrary choice. Each names why in
`agreement/no_second_source.toml` (`entry`, `kind`, `reason`; the kinds are in
`scripts/corroboration.py`, REASON_KINDS). `check` fails on a reason left on an entry that has
gained a source, on a `bound` with a side compared by value, and on `undefined` or `heuristic` for
an entry with a value-checked row. The uncorroborated and no-reference entries without a reason
are pinned as `unexplained_entries`, which the lock needs at zero; `lanes.md` lists the named
reasons, and the corroboration workflow plants a dropped reason that must be caught.

## Independence

Corroborated means two or more independent sources agree. A source is a lineage, one body of code
(rules and every exception, with reasons: `agreement/lineage.toml`):

1. a tool is its `library` in `data/tools.json` (python-igraph and R igraph are one lineage,
   bctpy and BCT one, nx-parallel is NetworkX);
2. an oracle that is not a tool there is named under `[[source]]` (published tables are their own
   lineage);
3. a wrapper is the library it calls (`[[wrapper]]`; counted conservatively);
4. the definition oracle is this repository's own code, lineage `definition`, unless its script
   calls a tool of the same area for the value (`[[shared]]`: it is then that tool's lineage). A
   definition script that imports the package of a tool of its area must be reviewed there, or
   `check` fails;
5. a known-answer case here is its own lineage, `answers:FAMILY`. A second script written in this
   repository is not independent: it would be `definition` again.

Two sides of different lineages agree when they match at the agreement lane's pair tolerance
(the sum of the two sides' tolerances: two references that a correct candidate matches lie within
it of each other, `scripts/agreement.py`), or when both are empty (the same answer, such as no cut
point or an empty center); a known-answer case is exact, so a side agrees with it within the side's own
tolerance. A row's `agreeing` count is the largest number of lineages that agree with one of
its sides.

## Known-answer families

A family is a file `families/ID.toml` (copy `TEMPLATE.toml`). It is written for measures that no
second published tool offers, and is welcome beside a tool. Each family has:

- `[family]`: `id`, `title`, `area`, `measure`, `covers` (the conventions the cases exercise:
  direction, weights, self-loops, parallel edges, undefined values), `source` (the published
  definition and, where one exists, the published worked example the values come from; when none
  exists it says so), `method` (what the cases share, in a form a reader can apply by hand),
  `verified_by` (who worked or checked the values) and `signed_by` (the owner's signature on a
  sample);
- one `[[case]]` per (fixture, entry): the graph (a fixture of `harness/fixtures`, pinned by the
  sha256 of its `edges.csv`), the entry, the exact value (integers, fractions, or closed forms the
  checker evaluates: `"2/3 + log2(3)"`), the `derivation` in prose a reader can check by hand, and
  at least one `[[case.plant]]`: a plausible wrong value (another convention's answer, a common
  mistake) with why. A case may speak for part of a long vector (`first`, `positions`); it is then
  checked and planted but does not corroborate the row, which it covers only in part. A case whose value the
  formula does not give, only a convention of this harness's own manifest, says so under `convention`: it is
  checked and planted too, and is no source, for it repeats what the definition's script chose.

Every check compares the case with every side of its row. A case that contradicts a side of class
`value` fails `check`: the case, the golden or the definition is wrong, and the disagreement is to
be explained (`differs` names a side that differs by a documented convention). Plants run on every
`check`: each case moved by twice its side's tolerance must be contradicted and by half of it must
agree (tolerance 0: one ulp, contradicted), and every named plant must be contradicted.

| family | measure | graphs | cases | plants |
|---|---|---|---|---|
| `temporal_contacts` | earliest arrival, latest departure, fastest and shortest time-respecting paths under the default, strict, bounded-wait, windowed and one-unit or duration traversal rules; reach in and out; reachability ratio; Pan and Saramaki average temporal distance and closeness; active contacts, sliding and tumbling windows, aggregation; burstiness and inter-event times | `cycle7_dir` as a contact sequence | 40 | traversal = duration under the default; the origin as unreachable; time order ignored; the departure from the last hop; arrival given for duration; static shortest path; the origin in its own reach; ratio over n^2; static reachability; wait bounds applied strictly or ignored; the window start ignored; a contact active at its end; durations not clipped; the in-reach transposed |
| `temporal_star` | earliest arrival, latest departure, fastest and shortest paths under strict, bounded-wait, windowed and duration traversal rules; reach; Pan and Saramaki average temporal distance and closeness; aggregation; burstiness and inter-event times | `star8` as a contact sequence | 24 | waits of zero chained at the hub; walks that revisit the hub left out; wait bounds ignored or strict; the window start ignored; B with the sample deviation; simultaneous events merged; pairs ordered by start; an undirected pair written twice |
| `temporal_triangles` | earliest arrival, latest departure, fastest and shortest paths under strict, bounded-wait, windowed and duration traversal rules; reach; aggregation; burstiness and inter-event times | `two_triangles_isolate` as a contact sequence | 19 | walks round a triangle missed; wait bounds ignored or misread; traversal zero for duration; the window ignored; the diagonal at the wrong window bound; earliest for latest departure; arrival time for travel time; a pair or gaps reordered; durations unclipped; an isolated node miscounted |
| `temporal_path` | earliest arrival, latest departure, fastest and shortest paths under strict, bounded-wait, windowed and duration traversal rules; reach; aggregation; burstiness and inter-event times | `path10` as a contact sequence | 19 | wait bounds ignored or misread; waits of zero allowed under the strict rule; traversal zero for duration; the window ignored; the diagonal at the wrong window bound; static distance; durations counted inclusively; a contact at the window's end counted; gaps in edge order |
| `temporal_trivial` | the temporal paths under the duration, strict, bounded-wait and windowed rules, reach, Pan and Saramaki average temporal distance and closeness, aggregation, burstiness and inter-event times where nothing or one contact happens | `single_node`, `empty`, `pair` as contact sequences | 71 | the diagonal left unreachable; the window start ignored; the node in its own reach; 0 or inf for an undefined closeness or distance; B = -1 for fewer than two events; the arc read as undirected; in- and out-reach swapped |
| `temporal_hand_networks` | latest departure and fastest paths under the strict duration rule and bounded waits; Pan and Saramaki average temporal distance and closeness; aggregation; burstiness and inter-event times | the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) as contact sequences | 52 | a contact that starts at the end of the one before allowed; the diagonal at the wrong window bound; the bound on the wait ignored; the fastest duration for the average distance; the sum not divided by n - 1; durations not clipped; the sample standard deviation; simultaneous contacts counted once; pairs in node order |
| `rem_no_events` | relational event closure statistics (product rule) and recency of the reciprocal dyad on a stream without events | `single_node`, `empty` | 12 | a line of zeros for a stream without events |
| `second_order_kite` | second-order centrality by the walk of Kermarrec et al. (2009) | `kite` | 1 | the walk with step probability 1 / d_max; the variance |
| `walks_trivial` | a 4-step walk's end distribution and the walk sample's checks where node 0 is stuck or leads to a sink | `single_node`, `empty`, `pair`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 10 | a stuck walker dropped; uniform end nodes; the arc read as undirected; the start not counted |
| `orderings_trivial` | degeneracy and maximum cardinality orderings and width | `single_node`, `empty`, `pair` | 9 | ties to the largest id; an empty order; the node as its own neighbour; the arc's direction followed |
| `no_ties_trivial` | reciprocity (three forms), mean incoming distance, girth, UCINET closeness and its centralization, information centrality where there is no tie, one node or one arc | `single_node`, `empty`, `pair` | 12 | 0 for 0/0; 0 for no cycle; the arc read as a 2-cycle; 1 for one node; nan for an isolate |
| `no_edge_forced` | mixing matrices, k-plexes, node contraction, per-edge betweenness and spanning tree frequencies, planar rotations, label propagation and the community entries' mark for a graph without edges, min-degree tree decomposition, maximum weight clique, clique listing, bipartite mates, raw group betweenness, projection counts, path-growing matching, the walktrap cut, the E-I index, partition coverage and performance, normalized group degree and betweenness | `single_node`, `empty`, `pair` | 58 | node pairs counted for ties; a line of zeros for an empty list; a set smaller than the entry keeps; a community where the entry writes its mark; not planar; 0 for 0 / 0 |
| `closeness_centralization_unreachable` | UCINET's closeness centralization, undefined where a node reaches no other or none reaches it | 11 networks that are not strongly connected | 11 | 0 with unreachable pairs ignored; 1, a star's value |
| `nonplanar_embeddings` | the planar embedding entries ([-1] when not planar) | 25 nonplanar networks, each with a witness: Euler's edge bound or a checked Kuratowski subdivision | 73 | an empty embedding |
| `disconnected_undefined` | current-flow betweenness and closeness, Kemeny's constant, second order centrality, connected dominating set and tours on disconnected graphs | `gnp_und_sparse`, `multi_loops_und`, `two_triangles_isolate`, `single_node` | 39 | 0 for pairs in different components; an empty answer |
| `extendability_zero` | maximal extendability of the double cover where a leaf pins its neighbour | `florentine`, `kite`, `weighted_und`, each with a cycle cover and a leaf | 3 | the -1 sentinel the entry wrote until 23 December 2026; 1-extendable |
| `no_kfactor` | the k-factor entry for k = 1 and 2 where neither exists | 15 graphs, each with a counting witness (odd order, an isolated node, two leaves on one node, a node of degree below 2, unequal bipartite sides) | 15 | count 0 for an empty factor |
| `directed_girth` | girth of a directed graph | 12 graphs with a loop (1), a reciprocated pair and no loop (2), or the directed 7-cycle (7) | 12 | loops ignored; the graph read as undirected; no cycle |
| `walk_sample_reach` | the random walk sample's checks and size from node 0, [1, min(5, reach)] | 11 graphs, each with the search paths from node 0 | 11 | the start not counted; the whole reach; five nodes assumed |
| `ergm_directed_terms` | ERGM statistics of 37 and 31 directed terms (the first 49 and 44 statistics of `ergm_terms_stats_directed`) | `cycle7_dir`, `complete5_dir` | 2 (in part) | meandeg and density with undirected formulas; gwidegree without e^a; m2star keeping i -> j -> i; mutual per ordered pair; mutual(by) counted once inside a level |
| `map_equation_partitions` | two-level map equation of a fixed partition | `two_triangles_isolate`, `star8`, `path10`, `cycle7_dir` (directed, teleportation 0.15) | 4 | nats for bits; no exit code word in the module codebooks; the one-module codelength; teleportation left out of the exit flows |
| `rem_two_triangles` | relational event closure statistics with the product rule (transitive, cyclic, shared outgoing and incoming partners, transitive with decay); recency of the reciprocal dyad | `two_triangles_isolate` as an event stream | 6 | the minimum and binary rules; the current event in its own history; decay without ln 2 / T; the own dyad's recency; recency without the 1; shared incoming for outgoing |
| `rem_single_event` | every relational event statistic at the first event of a stream (empty history) | `pair` as an event stream | 41 | the event in its own history; undefined for a stream of one event |
| `epidemic_isolated_nodes` | expected compartment shares of discrete SI, SIS, SIR, SIRS, SEIR (with spontaneous infection) and continuous SIR, SIS epidemics | `single_node`, `empty` (five isolated nodes) | 16 | recovery in the step of infection; gamma read as the probability to stay infected; the source not infectious at step 0; no loss of immunity; spontaneous infection left out; the rate read as a mean duration; the source's component only (n = 1) |
| `sbm_single_node` | microcanonical SBM description length (total and its four terms) and the change of a node move, with and without degree correction | `single_node` | 12 | empty requested blocks counted in the partition prior; a prior over 0 .. N blocks; the vacated block kept after a move |
| `ergm_tiny_networks` | ERGM statistics and change-statistic sums of the 12 undirected and 16 directed terms of `ergm_stats_*` | `single_node`, `pair` (one arc) | 4 | isolates only beside another node; gw weight e^a r^k; gwidegree without e^a; nodeocov for nodecov; isolates lost by an impossible tie; mutual per ordered pair; the change of isolates with its sign flipped |
| `lukes_single_node` | Lukes tree partitioning (edges kept, size check) | `single_node` | 1 | one node read as not a tree; the size check failed without an edge |
| `latent_single_node` | latent space log-likelihood with its gradient, and the change of a node move | `single_node` | 5 | the node's pair with itself counted |
| `latent_pair` | latent space log-likelihood with its gradient, and the change of a node move, on a directed network | `pair` (one arc) | 5 | the network read as undirected; l after the move reported for its change |
| `latent_empty` | latent space log-likelihood with its gradient, and the change of a node move, on a network without ties | `empty` (five isolated nodes, directed) | 5 | each pair of nodes counted once; l after the move reported for its change |
| `saom_two_actors` | SAOM expected ties and changed ties, outdegree effect only | `pair` | 1 | no option to keep the state; every opportunity counted as a change |
| `approximation_small_graphs` | NetworkX's approximate node connectivity (three starts) and local connectivity, weighted dominating set, local-ratio vertex cover, minimum fill-in and minimum degree treewidth (with the decomposition checks), Greedy++ densest subgraph, Ramsey-style clique and independent set heuristics, the annealing TSP tours, the seeded procedures' checks | `path10`, `star8`, `complete6`, `cycle7_dir`, `complete5_dir`, `two_triangles_isolate`, `pair`, `single_node`, `empty`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 114 | the exact connectivity for NetworkX's start; out- plus in-degree; the cutoff ignored; minimum covers and dominating sets by size; the larger cost taken; bags not attached to the first holder; density 2m/n; the isolated node kept |
| `kplex_and_coreness_small_graphs` | maximal 2-plexes and 3-plexes (Seidman and Foster); continuous core-periphery correlation | `path10`, `star8`, `complete6`, `cycle7_dir`, `complete5_dir`, `two_triangles_isolate`, `pair`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 23 | runs of two; distance-2 sets; the size limit read as at most; a discrete core fit; the pair read as undirected |
| `dichotomize_small_graphs` | dichotomizing at weight < 2 and weight != 1 | `path10`, `star8`, `cycle7_dir`, `two_triangles_isolate`, `complete5_dir`, `pair` | 9 | weight <= 1; weight > 2; weight == 1 |
| `edge_load_traces` | NetworkX's edge load, with and without a cutoff | `path10`, `star8`, `complete6`, `two_triangles_isolate`, `cycle7_dir`, `complete5_dir`, `pair` | 11 | unordered pairs; shortest-path counts; sources outside the component left out; the cycle read as undirected; the cutoff ignored |
| `current_flow_subset_small_graphs` | current-flow betweenness between the even nodes and the nodes divisible by 3, endpoints excluded | `path10`, `star8`, `complete6` | 3 | the endpoints credited; n (n - 1) for (n - 1)(n - 2); pairs counted once; 2/n through each node |
| `nx_communities_forced` | greedy modularity (CNM, resolution 1 and 0.6), naive greedy, semi-synchronous label propagation and Louvain partitions that every run must reach | `two_triangles_isolate`, `star8`, `complete6` | 14 | the isolated node merged; a triangle split; the centre with one leaf; two triangles of K6; singletons |
| `degree_realization_traces` | whether realizations of the fixed degree sequences meet the degrees and are simple (a realization of each traced by hand) | the cases on `pair` | 2 | a degree missed; an arc listed twice |
| `io_text_readings` | DIMACS problem files and every TSPLIB explicit weight format | the cases on `pair` | 2 | LOWER_ROW read as UPPER_ROW; the ATSP matrix transposed; the min-cost arc read with its capacity |
| `community_quality_forced` | label propagation and Leiden partitions, their modularity, CPM quality and connected pieces, where every stopping state is one partition | `star8`, `complete6`, `two_triangles_isolate` | 30 | the singletons; the two triangles as one community; pairs i = i left out of CPM; one piece per node |
| `steiner_kou_small_graphs` | Kou, Markowsky and Berman's Steiner tree for the terminals 0, 3, 6 | `path10`, `star8`, `complete6`, `kite` | 4 | the whole path; a leaf's edge added; a two-edge path; a longer path used |
| `group_closeness_greedy_traces` | greedy group closeness, k = 3 | `path10`, `star8`, `complete6` | 3 | the group sorted; ties to the larger id; leaves before the centre |
| `sbm_posterior_pair` | exact microcanonical SBM partition posterior, plain, degree corrected and tempered (beta 1/2) | `pair` | 3 | the directed pair; the posterior proportional to exp(-beta Sigma) |
| `concor_star` | CONCOR split, one and two levels | `star8` | 2 | the centre apart from the leaves; equal profiles and a block of one are not split |
| `core_periphery_minres_small_graphs` | MINRES core-periphery residual (a proved minimum; 0 on a flat pattern, where every pair is tied or none is) and the unit-norm coreness where the minimizer is unique | `pair`, `two_triangles_isolate`, `empty`, `single_node`, `complete6`, `complete5_dir` | 8 | one unordered term for the directed pair; the equal-coreness value; nan (undefined) for a flat pattern; c = 0 on a complete graph; the minimizer not scaled to unit norm |
| `cycle_ratio_forced_cycles` | cycle-ratio validity checks, minimum ratio and Karp's maximum mean | `empty`, `pair`, `cycle7_dir` | 6 | an acyclic digraph returns no cycle |
| `bmatching_forced` | b-matching validity checks (exact cardinality, exact weight, greedy) | `empty`, `single_node`, `pair` | 3 | capacities b(v) = 1 + v % 3; direction ignored |
| `current_flow_partition_forced` | the current-flow divisive partition into three sets where the components decide it | `two_triangles_isolate`, `empty`, `pair` | 3 | components first; -1 when k exceeds n |
| `nx_communities_seeded_forced` | NetworkX's seeded label propagations and fluid communities, Leiden (CPM and modularity) and Kernighan-Lin where their rules leave one outcome | `two_triangles_isolate`, `empty`, `single_node`, `pair`, `complete6`, `star8`, `path10` | 11 | community indices by first appearance or by the index a community grew in; strict gains only; -1 without edges or when disconnected (fluid) |
| `reaching_uniform_weights` | weighted local and global reaching centrality with every weight equal | `uniform_weights` | 2 | the normalized form (divided by the mean edge weight); the path to itself adds 0 |
| `regular_equivalence_uniform_weights` | weighted regular equivalence with every weight equal | `uniform_weights` | 1 | tie types from total weights; the greatest regular relation |
| `pn_centrality_directed` | PN centrality, sent and received ties, signs from weights or the rule | `pair`, `cycle7_dir` | 5 | received for sent ties; each node's own tie only (signnet 1.1.0 on a directed graph); a positive tie read as negative |
| `vertex_orders_small_graphs` | degeneracy and maximum cardinality search orders and the search's width | `path10`, `star8`, `two_triangles_isolate`, `complete6`, `complete5_dir`, `cycle7_dir`, `florentine`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 30 | ties by the largest id; original instead of remaining degrees; breadth-first order; the search started at the largest degree; counts read as degrees; arcs counted twice; the ring's closing edge missed |
| `greedy_colour_small_graphs` | smallest-last and independent-set greedy colourings | `single_node` | 2 | coloured in the removal order; the other strategy's colouring; largest-first order; colours numbered from 1 |
| `one_node_forced` | covers, dominating sets, colourings, chordal cliques, community and role partitions, CONCOR, balanced triads, structural equivalence, network autocorrelation | `single_node` | 23 | empty or extra sets; colours from 1; no partition; nan where a sum over nothing is 0; 0 or 1 at a 0 / 0 lag; sna's 0 at a lag with no pairs |
| `edgeless_and_pair_forced` | vertex and dominating covers, path-growing matching, local and global node connectivity, greedy modularity communities | `empty`, `pair` | 11 | every node or both ends taken; the heavier end; -1 or n - 1 where connectivity is 0; singletons kept |
| `path_growing_matching` | path-growing matching (Drake and Hougardy) under the stated start and tie rules | `kite`, `path10`, `star8`, `complete6`, `cycle7_dir`, `two_triangles_isolate`, `complete5_dir`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 11 | the last edge on ties; the lighter or, on equal weight, the second matching kept; a new path continuing the alternation |
| `unique_kfactor` | the k-factor entry where each factor is unique | `path10`, `cycle7_dir` | 2 | the other alternate edges; a maximum matching for a missing 1-factor |
| `asteroidal_free_small_graphs` | asteroidal triple; junction tree | `single_node`, `complete6`, `two_triangles_isolate` | 4 | a triple ignoring adjacency or the path condition; a degenerate triple; no tree without edges |
| `nx_shims_contraction_input` | the edge list after contracting the last node into node 0, with and without the loop | `cycle7_dir`, `star8`, `complete6`, `path10`, `two_triangles_isolate`, `complete5_dir`, `pair`, and the four networks drawn by hand (`cut_node_multi`, `twomode_split`, `two_cliques`, `repeated_arc_dir`) | 22 | in-arcs and out-arcs swapped; the loop kept or dropped; merged pairs listed again; the last node not renamed |
| `degree_centralization_loops` | Freeman's degree centralization where every node may have a loop, total and in-degree, with the largest value derived | 41 fixtures for the total, 6 for the in-degree | 47 | the largest value for networks without loops; the average degree for the largest; a regular network read as fully centralized |
| `spectra_closed_forms` | every eigenvalue of the adjacency and modularity matrices | `star8`, `complete6`, `path10`, `single_node` | 6 | the Laplacian's spectrum; the largest degree for its square root; a diagonal of ones |
| `largest_eigenpairs_closed_forms` | the two largest eigenpairs of the signless Laplacian and of the modularity matrix | `star8`, `complete6` | 6 | the adjacency's eigenvalues; the smallest eigenvalue taken for the second |
| `cut_measures_by_hand` | cut size, volumes, normalized cut, conductance and expansions of the even nodes against the rest; the weighted mixing expansion | `empty`, `pair`, `single_node`; `uniform_weights`, `twomode_weighted` | 8 | 0 for 0 / 0; the arc read as an edge; edge expansion by one set; the weighted cut over the number of edges; weights ignored |
| `ties_degrees_and_alters_small_graphs` | Simmelian ties; degree distribution (all, in, out, without loops) with mean, variance and Gini coefficient; ego composition (alters, Blau, Shannon, IQV, own share, shares; all, in, out) | `path10`, `star8`, `complete6`, `cycle7_dir`, `complete5_dir`, `two_triangles_isolate`, `pair`, `single_node`, `empty`, the four networks drawn by hand, `florentine`, `kite` | 68 | ties without a third node; directions ignored; the sample variance; a loop counted once; a repeated edge counted once; 0 for 0/0; the ego among its alters; logarithms to base 2 |
| `cohesive_subsets_small_graphs` | 2-cliques, 3-cliques of four nodes or more, 2-clans, lambda sets | the same, without `kite` | 54 | an n-clique whose members are far apart inside it kept as an n-clan; a set missed; a double edge counted twice; single nodes dropped or kept |
| `roles_small_graphs` | bridging coefficient and centrality; block fit; hierarchy (by number of ties and by weight); eigenvector centralization | the same, without `florentine` and `kite` | 61 | the contacts' own constraint in place of the constraint each contact adds (F083); ordered pairs; arcs counted for distinct neighbours; a double edge as one path; the divisor n - 1; the correlation for its square |
| `fragmentation_small_graphs` | fragmentation, direction ignored and strong | the same | 17 | over n^2; one-way reach; nodes without a tie left out |
| `compactness_small_graphs` | compactness: the mean of 1/distance; once with weights | the same | 14 | the reciprocal of the mean distance; over n^2; direction ignored; 0 for 0/0 |
| `group_shares_small_graphs` | internal and external ties of each group, share and expected share | the same | 13 | an inside tie counted once; loops counted inside; a double edge as one; 0 for 0/0 |
| `key_players_small_graphs` | fragmentation without each node; the best two nodes by fragmentation, distance-weighted fragmentation and distance reach; the best three by reach in one step | the same | 69 | the best single nodes for the best set; direction ignored; distances ignored; the members counted or left out |
| `voterank_small_graphs` | VoteRank, each round | the same | 12 | the order by degree; a node elected without a vote; votes along the arcs; a double edge taking ability once; loops without a vote |
| `tree_ancestors_and_orders_small_graphs` | lowest common ancestors in the breadth-first tree; every topological order | `path10`, `star8`, `complete6`, `cycle7_dir`, `complete5_dir`, `two_triangles_isolate`, `pair`, `single_node`, `empty`, `repeated_arc_dir` | 16 | the smaller node; the arcs followed; an order missed; lexicographic order |
| `tree_branching_johnson_small_graphs` | lowest common ancestors of all pairs; greedy branchings; Johnson's reweighted lengths | the same and `two_cliques` | 38 | the other order among equal weights; the arc that closes a cycle kept; potentials from node 0 alone |
| `find_cycle_small_graphs` | the first cycle of a depth-first search, as it is, turned, direction ignored | the same and the networks drawn by hand | 23 | the way to the cycle kept; a double edge as one; a turn not marked |
| `edge_and_beam_search_small_graphs` | breadth-first search by edges, from every node and from one; beam search | the same | 41 | depth first; a repeated arc left out; the best among the nodes not met |
| `successor_transitivity_small_graphs` | transitivity over successors | the five directed networks | 5 | direction ignored; the repeated arc counted; 0 for 0/0 |
| `could_be_isomorphic_small_graphs` | tables of degrees, triangles and cliques of a network and a changed copy | the same 13 networks | 29 | the other answer |
| `outerplanar_small_graphs` | outerplanarity | the same 13 networks | 13 | the other answer |
| `layout_stress_small_graphs` | the stress of a given drawing, unweighted and weighted | ten of them | 11 | no weight 1/d^2; lengths left out |
| `group_geometry_small_graphs` | centre, mean and root mean square distance of groups of points (one, two, three dimensions) | eight of them | 24 | the size less 1; one group |
| `triangular_lattices_by_distance` | triangular lattices, plain and on a torus | `pair` | 1 | a diagonal turned; the torus not closed |
| `snap_text_reading` | edge lists of the Stanford collection | `pair` | 1 | a pair kept twice; an empty line as the end; the header followed |
| `panther_small_graphs` | Panther similarity, exact | `complete6`, `star8`, `two_triangles_isolate` | 3 | paths of four steps; the wrong base |
| `spatial_neighbours_by_hand` | the three nearest points under six distances, and the pairs within a radius on the sphere | `pair`, `empty`, `complete5_dir`, `repeated_arc_dir`, `complete6`, `cut_node_multi`, `cycle7_dir`, `two_triangles_isolate` | 84 | a tie given to the larger index; the point its own neighbour; the sum without its root; a pair listed once or twice; the pair at the bound left out |
| `projection_weights_by_hand` | cosine, covariance, correlation, product and degree weights of both projections | `twomode_split` | 9 | the parallel tie counted twice or once where it is not; the divisor N; the mean not taken off; shared over the larger degree |
| `spanning_tree_shares_by_hand` | the share of the spanning trees that hold one tie, or two | `cut_node_multi`, `complete6`, `two_cliques` | 8 | parallel ties as one; weights ignored; ties taken as independent; one share for all |
| `voronoi_cells_by_hand` | the cell of each node, the nearest of two centers | eleven networks of at most 10 nodes | 11 | ties to the later center; arrows or weights ignored; the way to the center |
| `weighted_node_cuts_by_hand` | the least weight of nodes that separate two nodes | eight networks of at most 10 nodes | 8 | the number of nodes; arrows ignored; a cut where there is none |
| `bmatching_optima_by_hand` | the largest and the heaviest b-matching | twelve networks of at most 10 nodes | 15 | an ordinary matching; greedy choices; a loop taken; half the sum of the bounds |
| `flow_betweenness_all_pairs_by_hand` | flow betweenness over the maximum flow of all pairs | `path10`, `star8`, `complete6`, `complete5_dir`, `cycle7_dir`, `two_triangles_isolate` | 6 | the pairs of the node left out of the total; unordered pairs |
| `informant_accuracy_by_hand` | how well each informant reports the consensus | `pair`, `empty`, `complete5_dir`, `repeated_arc_dir`, `complete6` | 9 | 0 for 0 / 0; more than half needed; either informant enough |
| `laplacian_and_ihara_closed_forms` | spectra of the signless and the normalized Laplacian, and the Ihara determinant | `path10`, `star8`, `complete6`, `two_triangles_isolate` | 16 | the Laplacian for the signless one; the sign of a vector; a factor left out; one direction round a triangle |
| `ei_index_by_hand` | the E-I index of groups and nodes | `complete6`, `star8`, `kite`, `two_cliques`, `cycle7_dir`, `complete5_dir` | 13 | internal less external; only the arcs sent; the group's value for each node |

The owner signs a sample of the hand-worked cases (`signed_by`); until then the families count as
sources and `summary.json` lists them as unsigned.
