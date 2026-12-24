# Randomized measures: layered checks

A randomized method (Louvain, Leiden, label propagation and the like) has no single right answer,
so a flat tolerance window around one tool's value says little: it passes a wrong method whose
answers fall in the window and fails a right one that found a better optimum. The randomized lane
(`python3 -m runner randomized`, runner/randomized.py, the checks in runner/layers.py) replaces
those windows with four layers, each using only the candidate's public interface: its answers for
a list of seeds.

| layer | what is checked | on |
|---|---|---|
| (a) recompute | the quality the candidate reports equals the exact quality of the partition it returns (rational arithmetic, within `tol`, default 1e-12) | every seed, every fixture |
| (b) properties | the answer is a partition, and the exact properties every correct result of the method has: `connected` groups, `node_optimal` (no single move gains), `merge_optimal` (no merge of two groups gains), `dominant` (each node's label is one of the heaviest among its neighbours), `groups_k` (k groups), `dense` (each group of at most 12 nodes has a merge tree of well-connected parts: the Leiden refinement, below) | every seed, every fixture |
| (c) distribution | over `seeds` seeds, the law of each statistic (`quality`, `groups`) is indistinguishable from each reference tool's golden seed sample: two-sample Kolmogorov-Smirnov for a statistic with many values, chi-square homogeneity (outcomes under 10 counts pooled) for few, Holm step-down over all tests of one entry at family-wise `alpha` (0.001) | per (fixture, reference) |
| (d) determinism | the same seeds and inputs give bit-identical output: a repeat in a fresh process, a run at T threads (T = max(2, usable cores)), and the digest pinned in the candidate's expect/randomized.tsv from an earlier run (so a different platform must reproduce it) | per fixture |

Same-seed replay of a candidate's random stream is never used: matching a tool seed for seed is
circular for the candidate and, for another tool, would mean following its source.

## The manifest block

An entry opts in with `compare: distribution` and a `randomized:` block (keys checked by
harness/check_manifest.py through `runner.randomized.spec_problems`):

```yaml
louvain_seeds:
  compare: distribution
  randomized:
    returns: quality_labels      # or labels; `value` for determinism only
    objective: modularity        # modularity | cpm | spinglass_energy | map_equation | map_equation_teleport
    resolution: 1.0
    weighted: false
    properties: [merge_optimal]
    slack: 1.0e-7                # a gain below this does not count (a method's stopping rule)
    statistics: [quality, groups]
    seeds: 200
    alpha: 0.001
```

Each oracle writes its golden seed sample for seeds 0..seeds-1 (one line per seed, the statistics
of that seed's answer); the lane draws the candidate's seeds from 10001 on, so a tool that ignores
its seed is not matched by accident. A reference tool's law that differs for a known reason is
declared on its oracle side (`differs_on`/`differs_when` with the reason) and reported as
`documented`; a declaration the samples no longer support fails as stale (`--references`).

Fixtures with loops, parallel edges, zero or negative weights, or no edge are left out: the
objectives are defined on the simple graph and the tools disagree on those cases by convention.

## Entries and their sources

A law with one source is no established answer, so an entry comes in only with two libraries (or a
library and the definition oracle) whose samples agree by law on the lane fixtures
(`python3 -m runner randomized --references`; scripts/corroboration.py counts them).

| entry | sources | where a law differs, and why |
|---|---|---|
| louvain_seeds | python-igraph, NetworkX | florentine, twomode_random: tie and visit order, documented by neither tool |
| louvain_seeds_weighted | python-igraph, NetworkX | none (all 6 weighted lane fixtures; NetworKit 11.3's PLM shares the law too) |
| louvain_seeds_resolution (0.5) | python-igraph, NetworkX | florentine: tie and visit order, as for louvain_seeds (NetworKit's PLM has python-igraph's law there) |
| label_prop_seeds (dominance) | python-igraph, definition | none |
| label_prop_retention_seeds | NetworkX, python-igraph, definition | none |
| label_prop_fast_seeds | NetworkX, definition | python-igraph: its queue starts in node order, not a random one (below) |
| fluid_seeds (k = 3) | python-igraph, NetworkX | none (connected fixtures only: the method needs a connected network); layer (b) checks exactly k groups, which need not be connected |
| leiden_seeds | python-igraph, leidenalg; NetworkX, with its own law | real_small_activsg200, real_weights_und, twomode_weighted: the refinement's choice of merge, documented differently by the two libraries (below); NetworkX on 14 networks: one iteration (F251, below) |
| leiden_seeds_weighted | python-igraph, leidenalg | real_small_activsg200, real_weights_und, weighted_und: as for leiden_seeds |
| leiden_seeds_cpm (0.1) | python-igraph, leidenalg; NetworkX, with its own law | real_small_activsg200 (the number of groups; the CPM quality agrees): as for leiden_seeds; NetworkX on 14 networks: one iteration (F251, below) |

The definition oracle (harness/oracles/communities_definition_oracle.py) runs each label
propagation rule as its paper states it, with Python's own generator, in exact arithmetic, and
imports no network library.

python-igraph's fast variant (igraph's C core, variant `fast`) follows the law of Traag and
Subelj's algorithm with the queue started in index order, where the paper and NetworkX start it in
a random order: the definition's rule with that start has igraph's law on every lane fixture, and
with the random start does not on les_miserables (Kolmogorov-Smirnov p about 1e-69 on the
modularity, means 0.320 and 0.513); runner/tests/test_layers.py (IgraphFastStart) checks both. Its
side is declared different on every fixture, since 200 seeds separate the laws on some fixtures
only.

Entries checked without a reference law (no `statistics`, so no layer (c)):

| entry | layers | why no more |
|---|---|---|
| spinglass_quality | (a) the reported energy is the partition's Hamiltonian, (b) partition, (d) | simulated annealing guarantees no other property; one library (below) |
| infomap_quality | (a) the reported codelength is the partition's map equation (both-ways flow with teleportation), (b) merge optimal, (d) | no second library shares igraph's law (below) |
| louvain_modularity, _resolution | (a) the reported modularity, (b) merge optimal, (d), on the seeds of the lane | the law is judged in the louvain_seeds entries; the seed-1 value is held to references only where it is unique (below) |
| the communities entries that fix a seed (Leiden, spinglass, fluid, Infomap: `randomized: {returns: value}`) | (d) | the answer of one seed, compared value by value in the verify lane; the Leiden law is judged in leiden_seeds, _weighted and _cpm |

### Leiden: two sources, judged on the guarantees and the objective

The Leiden method iterated until an iteration changes nothing has three implementations whose
every answer meets what Traag, Waltman and van Eck (2019) guarantee for a stable iteration, and
two of them, python-igraph 1.0.0's `community_leiden(n_iterations = -1)` and leidenalg 0.12.0 (the
authors' own library; GPL, run as a black box), are the sources of leiden_seeds, _weighted and
_cpm. The tools are judged against each other on the objective and the guarantees, never on
labels:

- the guarantees, layer (b) on every seed: connected groups; node optimality (no node gains by
  moving, to another group or a new one); gamma-separation, E(C, D) <= gamma ||C|| ||D|| for every
  two groups, which is `merge_optimal`; and `dense`, below. On the 18 unweighted lane fixtures
  (modularity, and CPM at 0.1) and the 6 weighted ones, 200 seeds each, every partition of
  python-igraph, leidenalg and NetworKit 11.3's ParallelLeiden (one thread, iterations until
  stable) holds all four (harness/tools/seed_laws.py with `connected,node_optimal,merge_optimal,dense
  1e-10`; runner/tests/test_layers.py, ReferencePartitions, on 20 seeds of the first two and 10 of NetworKit);
- the objective, layers (a) and (c): the quality each reports is the exact quality of its
  partition, and the law of the quality and of the number of groups over 200 seeds agrees by the
  lane's tests (Holm at 0.001 over the pair's four tests, as the agreement and corroboration lanes
  judge two reference samples) on 15 of 18 fixtures (modularity), 3 of 6 (weighted) and 17 of 18
  (CPM). Where it does not, the two libraries reach the same outcomes with other frequencies,
  and the best quality of 200 seeds is the same in 6 of the 7 (fixture, entry) pairs (CPM on
  real_small_activsg200: 0.49102 and 0.49020).

`dense` is what the refinement phase builds. A part X merges into a refined part T of its
community C only when both are well connected to C, E(X, C - X) >= gamma ||X|| (||C|| - ||X||) and
likewise for T, and the merge does not lower the quality, E(X, T) >= gamma ||X|| ||T||; merged
parts are the next level's nodes, and an iteration ends when every community is one aggregate
node. So a group of a stable iteration has a binary merge tree all of whose merges pass the three
tests (the paper's subpartition gamma-density). ||S|| is the number of nodes with CPM; with
modularity at resolution r it is the strength K_S, and gamma is r / 2m. runner/layers.py decides
whether such a tree exists exactly (integer arithmetic, dynamic programming over the subsets of a
group: 3^k pairs), for groups of at most 12 nodes; a larger group is reported as not decided, never
passed as decided. On the lane fixtures that decides 81% of python-igraph's and leidenalg's groups
under modularity and 91 to 92% under CPM at 0.1 (40 seeds of each; gnp_und_dense at CPM 0.1 has
only larger groups). Its evidence: hand-worked cases (a 3-path in one group is dense at CPM 1/2 and
not above; the 4-cycle at CPM 0.6 is connected and node optimal yet not dense, and python-igraph's
Leiden never returns it there, 200 seeds), a second implementation read top down from the
definition (400 random small graphs and partitions, both answers), and what it rejects: the 4-cycle
and 5-cycle groups above pass every other property, and on the lane fixtures it rejects partitions
of NetworkX's Leiden and Louvain, scikit-network's Leiden and python-igraph's Louvain
(twomode_random: 9 to 17 of 40 seeds each), though each of those also fails node optimality, so
on these tools' outputs it adds no rejection the other properties miss.

Why the laws part: past the guarantees, the outcome depends on which merge the refinement picks
among those that do not lower the quality, which the two libraries document differently:
python-igraph draws at random (its `beta`, 0.01, the "parameter affecting the randomness in the
Leiden algorithm. This affects only the refinement step of the algorithm"); leidenalg merges a
node into one of its neighbouring communities that improves the quality
(`Optimiser.merge_nodes_constrained`, `refine_consider_comms` ALL_NEIGH_COMMS) and documents no
draw. So the law is not uniquely defined beyond the guarantees, and where it differs the manifest
declares it (differs_on, with the p-values); the candidate's own sample is judged against each
reference on the other fixtures, and its every answer against the guarantees everywhere.

Libraries whose answers do not have the stable iteration's guarantees, or that are no source:

| library | properties | the reason, from its documentation or source |
|---|---|---|
| NetworkX 3.7 `leiden_communities` | not node-optimal (karate: 125 of 200 seeds leave a node whose move gains) | one iteration, where the guarantee needs a stable one; a side of leiden_seeds and _cpm all the same, declared to follow its own law with the cause (F251, below) |
| scikit-network 0.33.5 `Leiden` (tolerances 0) | not node-optimal (karate: 26 of 40 seeds) | stops on a tolerance and does not iterate to a stable iteration |
| NetworKit 11.3 `ParallelLeiden` | all hold (200 seeds, every lane fixture) | a third library with the guarantees, kept out of the entries: modularity only (no CPM), and its law differs from python-igraph's on davis_twomode and southern_women (p 3e-19), florentine (p 8e-9), real_weights_und (p 2e-4) and, weighted, real_small_activsg200 (p 1.6e-19): its source moves a singleton to the neighbouring subcommunity of largest gain (greedy), after its own well-connectedness tests |

### NetworkX's Leiden

NetworkX 3.7's `leiden_communities` follows another law than python-igraph's on 14 of the 18 lane
networks, under modularity and under CPM at 0.1, with the same objective, resolution and theta =
beta = 0.01. Its mean quality is lower on 13 of them for each, by at most 0.022 and 0.030; on
florentine it is 0.0002 higher under modularity and the same to 5 digits under CPM. No side leaves an entry because it disagrees: it stays a side of both,
declared, with the cause. harness/tools/nx_leiden_cause.py runs NetworkX's own functions (BSD) under
a driver that reproduces `leiden_communities` seed for seed, and changes one step at a time (200
seeds, 18 networks; the columns count networks, and seeds of 3,600, modularity / CPM):

| variant | python-igraph's law | its law after one iteration | a node's move gains | a merge of two groups gains |
|---|---|---|---|---|
| NetworkX as it is | 4 / 4 | 13 / 11 | 1993 / 1531 | 15 / 53 |
| python-igraph, `n_iterations = 1` | 5 / 6 | 18 / 18 | 2009 / 1515 | 0 / 0 |
| returns the moved partition, not its refinement | 4 / 4 | 14 / 12 | 1996 / 1780 | 0 / 0 |
| iterates until nothing changes | 12 / 6 | 4 / 4 | 0 / 756 | 0 / 0 |
| and offers a node an empty community | 15 / 12 | 4 / 5 | 0 / 0 | 0 / 0 |
| and refines in random order, merging at a gain of 0 too | 15 / 14 | 4 / 5 | 0 / 0 | 0 / 0 |

- The cause is the stopping rule. NetworkX makes one iteration in the sense of Traag, Waltman and van Eck
  (2019), moving, refining and aggregating until a level gains at most 1e-7, and has no argument to
  start another from its result; the sources iterate until an iteration changes nothing.
  python-igraph stopped after one iteration misses node optimality as often as NetworkX does. The paper
  guarantees node optimality and subset optimality only for a stable iteration, and NetworkX's
  documentation does not promise them: a limitation.
- Its moving phase never offers a node an empty community, which the paper's does. Under CPM that
  leaves nodes that would gain alone even after iterating, and disconnected groups.
- Connected groups hold on every seed of NetworkX's. Gamma-separation, which the paper guarantees after
  every iteration, does not: 15 and 53 partitions have two groups whose merge gains. The function
  returns the refined partition, and its refinement asks for a gain and a connection above 0 where
  the paper asks for 0 or more, so a node exactly on the bound stays alone. That is the defect of
  F251, with a five-node case. The refinement also visits nodes in the order of a Python set where the
  documentation says random; on its own that changed no verdict (100 seeds, five networks).
- With every step as in the paper the laws still differ on 3 and 4 networks, by at most 0.0038 in the
  mean and in both directions, with every guarantee met: past the guarantees the law is not unique, as
  between python-igraph and leidenalg above.

### The map equation

`map_equation` and `map_equation_teleport` (runner/layers.py) are the two-level map equation of
Rosvall and Bergstrom (2008, "Maps of random walks on complex networks reveal community
structure", PNAS 105:1118), in bits,
L = q log q - 2 sum_c q_c log q_c - sum_v p_v log p_v + sum_c (q_c + P_c) log(q_c + P_c),
with the flow as the tools define it. `map_equation`: the undirected flow of the paper (p_v =
k_v / 2m, q_c the weight leaving c over 2m, no teleportation), what Infomap (`directed = False`)
and python-igraph 1.0's `community_infomap` minimize. `map_equation_teleport`: every link in both
directions and the directed flow with teleportation tau = 0.15 to a node drawn uniformly, recorded
in the codelength (Infomap's `to_nodes` and `recorded_teleportation`; a node without out-links
always teleports), what R igraph's `cluster_infomap` (C core before 1.0) minimizes on an
undirected network: its codelengths are this map equation of its partitions within 1e-9 bits
(karate: 4.6060586123500666, the committed infomap_quality reference, both 4.60605861235 here). The
undirected flow is exact (rational); the stationary law with teleportation is iterated in doubles
to their rounding, and only the logarithms are doubles. The hand-worked cases, a second
implementation (harness/oracles/map_equation.py, a linear solve) and the gains of layer (b)
against recomputation are runner/tests/test_layers.py, MapEquation. Layer (b) moves a node only to
a module it has a link to, or to a new module, and merges only linked modules, as both tools do.

### Infomap: no second source

Each pair was run on the 18 lane fixtures with 200 seeds (`harness/tools/seed_laws.py`, the
commands in its docstring; Infomap's seeds start at 1, so seed s + 1), 10 trials a seed, Holm at
0.001 over the four tests of a fixture:

| flow | libraries | law | properties |
|---|---|---|---|
| map_equation | python-igraph 1.0.0 `community_infomap`, Infomap 2.16.0 (`directed = False`) | differ on 6 of 18: gnp_und_sparse (chi-square p 7e-25), les_miserables (p 2e-5), real_small_activsg200 (p 4e-23), real_weights_und (p 5e-12), uniform_weights (p 3e-14), weighted_und (p 2e-18); the other 12 are settled (every seed of both reaches one codelength) | merge optimal on every seed of both; node optimality fails for both (gnp_und_sparse 65 and 73 of 200 seeds), connected modules for Infomap (3 seeds) |
| map_equation_teleport | R igraph 1.6.0 `cluster_infomap`, Infomap 2.16.0 (directed, both ways, teleportation 0.15 to nodes, recorded) | differ on 4 of 18: gnp_und_sparse (groups p 1e-88: Infomap joins isolated nodes, 200 of 200 seeds with a disconnected module), les_miserables (p 4e-23), real_small_activsg200 (p 4e-61), real_weights_und (p 3e-19); the others agree | merge optimal on every seed of both; node optimality fails for both |

R igraph 1.6.0 is the version installed where the evidence was drawn, not the 2.3.4 of the
reference outputs; the two share the objective (the same mean codelength of set.seed(1..5) to the
last digit on 18 of the 21 fixtures of infomap_quality; on gnp_und_sparse, les_miserables and
real_small_activsg200 their draws differ). So the flat window infomap_quality stays, with
layers (a), (b) and (d) on the candidate's partitions: the codelength recomputed within 1e-9 bits
(R igraph reports codelengths up to 9.2e-10 from the exact value, its visit rates being iterated;
Infomap within 6.6e-13; python-igraph 1.0 within 3.6e-15), and no merge of two linked modules
shorter by more than Infomap's core-loop threshold 1e-10.

### Spinglass: no second source

The Hamiltonian of Reichardt and Bornholdt (2006), H = -sum_{i<j} (A_ij - gamma k_i k_j / 2m)
delta(c_i, c_j), with gamma as igraph's `community_spinglass` takes it (runner/tests/test_layers.py,
Spinglass, checks H = -(m Q_gamma + gamma sum_i k_i^2 / 4m) against igraph's modularity at three
gammas). Its partitions hold no property beyond being a partition: on python-igraph's own (20
seeds a fixture, `seed_laws.py ig_spinglass -`, the properties read on modularity, of which H at
gamma 1 is a decreasing affine function), node optimality fails on 12 of the 16 connected lane
fixtures, merge optimality on 12, and connected groups on real_small_activsg200. No other library
implements the method: NetworkX, NetworKit, scikit-network and leidenalg have no spin-glass
community search, and R igraph runs the same C code as python-igraph (one lineage, not a second
source); a definition oracle would have to follow igraph's annealing schedule and move rule, which
only its (GPL) source states. So spinglass_quality keeps its flat window, with layers (a), (b)
(partition) and (d).

### Louvain modularity

louvain_modularity, _weighted and _resolution compared the candidate's seed-1 modularity with
reference files that held the modularity of the candidate's own seed-1 partition (the manifest's
"exact modularity of the candidate's Louvain partition"), files no script wrote: a pin of the
candidate's own output. Each value is now layer (a) on an oracle's own seed-1 partition, written by
a script: NetworkX's modularity of louvain_communities(seed = 1) (communities_networkx_oracle.py),
and the exact modularity of the definition's own Louvain partition (groups_definition_oracle.py:
the method as Blondel et al. 2008 state it, random node order from random.Random(1), exact gains,
aggregation until a level moves nothing; it imports no network library). A seed's modularity is a
reference only where the method's outcome has one modularity: 100 seeds each of NetworkX and
python-igraph and 30 of the definition reach a single value on complete6, kite, star8,
two_triangles_isolate (and single_node, no edge: NaN) at resolution 1, and on those and
gnp_und_dense, real_small_senate_month and twomode_random at resolution 0.5. Both sides are read
only there (only_on); everywhere else, every other fixture and every graph the fuzz draws, the
value is declared undefined (not unique), so no tool is compared with another's draw. A first
version declared the other fixtures as differing (differs_on), and the push fuzz on c6529f225
(run 50702198354) then compared the two draws on its random graphs: two untriaged keys, on 23 and 20 graphs
(definition 0.7333 against NetworkX 0.7339 on one graph), each a second local optimum, not a
fault. The candidate is judged on every fixture by the
lane: layers (a), (b) merge optimal and (d) on its partitions for every seed, its law in the
louvain_seeds entries.

Of the earlier 86 files, the 38 unweighted files of each side compare byte for byte as follows.
On each side 19 are unchanged, among them every file of a fixture with one modularity, and 19
differ, each on a declared fixture where the oracle's own seed-1 partition is another local
optimum than the candidate's (davis_twomode and southern_women at resolution 1: candidate
0.31365989142785, NetworkX 0.30911501073096831, the definition 0.33183941421537683; the other
differences are of the same kind, listed by `git diff` on the two entries). 4 files per side are
new (real_small_activsg200 and real_small_senate_month at both resolutions). The 10 files of
louvain_modularity_weighted are removed with the entry: on none of its five fixtures does the
outcome have one modularity, so it had no reference value, and louvain_seeds_weighted judges the
candidate's weighted Louvain by all four layers. On the sized tier the NetworkX packs held the
candidate's values too (kept with the candidates' scripts). There the outcome is not unique
either: NetworkX 3.7's seeds 1 to 5 reach 4 or 5 different modularities on each of the nine mid
networks (mid_dense_und_1000 0.06814 to 0.07184, mid_sbm_und_4000 0.45708 to 0.48108, and so on),
so the NetworkX side of both entries runs on the small corpus only (size_limit 500 nodes) and the
sized values leave the packs as not planned.

### The windows on a mean quality

louvain_quality, louvain_quality_weighted, leiden_quality and leiden_cpm_quality hold means over 20
seeds, and compare them within a flat window (0.02, 0.005, 0.03, 0.015) that no derivation gives
(harness/tolerance_unbounded.tsv). Where both sides have a seed sample, the window is retired: the
manifest names a side's sample (`seed_sample: louvain_seeds/networkx`), and on a network where both
samples exist and neither is declared to follow another law, the pair is judged by layer (c) on the
samples and not by the window on the means. A side declared to follow another law whose cause is
found names the finding (`own_law: F251`, NetworkX's Leiden): the laws judge its pairs too, a
difference counts as documented, and one the tests no longer see on a declared network fails as stale.
A difference declared without a cause of that kind leaves the window in place. The agreement and corroboration lanes do so for two
references (runner/randomized.py seed_pair), and `runner verify` for a candidate that entries.toml
maps the seeds entry for, whose rows the randomized lane then judges (listed under
`judged_by_seeds` in the run's summary). A candidate with no seed sample is held to the window.

The mean says nothing that the sample does not: NetworkX's and leidenalg's means are the means of
seeds 1 to 20 of their own samples, to 1e-9, and R igraph's, drawn from R's generator, lie within 2.0
standard errors of python-igraph's samples on every network (scripts/tests/test_seed_windows.py).
What the window caught beside layer (c) was measured on the committed samples of 200 seeds
(python-igraph's, resampled, against both reference samples, each p-value multiplied by 150, more
than the tests of an entry):

| fault | window, two sides apart | layer (c) |
|---|---|---|
| every seed's quality lower by a constant | from the window's width | on every lane network from 0.007 (louvain_quality) and 0.0001 (the other three) |
| 20 % of the seeds collapse to one group | found in 61 to 100 % of trials | in every trial |
| 10 % of them | 19 to 92 % | 44 to 58 % |
| 5 % of them | 3 to 64 % | 1 to 15 % |

So one thing is given up: a method that fails on one seed in ten or twenty and is right on the
others can pass layer (c) at 200 seeds, and the window would have found some of those cases, most
often louvain_quality_weighted's at 0.005. Layer (b) does not close this gap under modularity: with
all nodes in one group no merge is left to gain and no single node gains by leaving (it loses
k^2 / 2m^2), the group is as connected as the network, and `dense` is decided for at most 12 nodes. More seeds
close it, not a window. A window that two samples of one law must pass would be no
help: 3.9 sd sqrt(2 / 20) is 0.028 on twomode_random, where one run's quality has a standard
deviation of 0.023, against the 0.02 of louvain_quality.

Where the window is the only comparison it stays, listed as not derived. What would remove it:

| where | what is missing | seeds and cost |
|---|---|---|
| Gephi (both Louvain entries) | a sample as an oracle side of louvain_seeds and louvain_seeds_weighted. Gephi has no seed: the sample is the 200 successive runs of one fresh JVM, which Louvain20.java already prints one by one (`R index value`); it takes a run count of 200 and the number of groups beside the modularity | 10 times the runs of today on 18 and 6 networks of at most 200 nodes, one JVM each; not timed |
| the 6 (network, entry) pairs whose laws are declared different | a cause that the tools document, or a third source | none; a declared difference is the answer there |
| loops and parallel edges (multi_loops_und) | the objective of layers (a) to (c) on a multigraph: multiplicities as weights, a loop as degree 2, as igraph and NetworkX count them | 200 seeds on one network of 20 nodes: seconds; a rule in runner/layers.py and its hand-worked cases |
| the sized networks | the lane reads the small corpus only; a sample per network in the packs, and a candidate's 200 seeds per network | reference side, one core: at most 170 s a network for NetworkX's Louvain and 80 s for its Leiden, 35 s for python-igraph's (1,000 to 5,000 nodes); about 45 minutes over the 16 mid networks, estimated from four of them. A shorter sample of 50 seeds costs a quarter and finds shifts about twice as large |
| spinglass_quality | a second library, which does not exist (above) | none |

## The candidate

entries.toml maps each entry it implements under `[randomized]`; the call receives the graph and
a list of seeds and returns, per seed, a block `[L, values...]` (L values: the quality first when
`returns` is quality_labels, then a label per node). An entry mapped under `[verify]` with a
`randomized: {returns: value}` block is checked for determinism only.

## Evidence that the alarms fire

Every run plants five faults through runner/adapters/fault_proxy.py on a fixture where the
candidate's answers vary, and each must be flagged:

| plant | fault | caught by |
|---|---|---|
| RQ | reported quality off by 1e-6 | (a) recompute |
| RDIS | one node moved into a group it has no edge to, quality reported honestly | (b) connected or dominant |
| RCONST | the same answer for every seed | (c) distribution |
| RUNIF | labels drawn uniformly per seed among the groups the answer had | (c) distribution |
| RNOND | answers depend on something besides the seed | (d) determinism |

`python3 -m runner selftest` runs the same plants against a stub candidate
(runner/adapters/stub_random.py) and a temporary reference built from it, and the mutation run
(`--mutate all|one`) shows every surviving row is explained.
