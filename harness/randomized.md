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
| (b) properties | the answer is a partition, and the exact properties every correct result of the method has: `connected` groups, `node_optimal` (no single move gains), `merge_optimal` (no merge of two groups gains), `dominant` (each node's label is one of the heaviest among its neighbours), `groups_k` (k groups), `dense` (each group has a merge tree of well-connected parts: the Leiden refinement, below; a group the exact search cannot settle is reported as not decided) | every seed, every fixture |
| (c) distribution | over `seeds` seeds, the law of each statistic (`quality`, `groups`) is indistinguishable from each reference tool's golden seed sample: two-sample Kolmogorov-Smirnov for a statistic with many values, chi-square homogeneity (outcomes under 10 counts pooled) for few, and two tests for answers that repeat one another across seeds; Holm step-down over all tests of one entry at family-wise `alpha` (0.001): the entry's whole family, every lane fixture and reference the manifest does not declare away, whichever of them a run selects | per (fixture, reference), and per statistic over all fixtures together |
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
    screen_blocks: 2             # fresh blocks of `seeds` seeds after the reference sample (below)
```

Each oracle writes its golden seed sample for seeds 0..seeds-1 (one line per seed, the statistics
of that seed's answer); the lane draws the candidate's seeds from 10001 on, so a tool that ignores
its seed is not matched by accident. A reference tool's law that differs for a known reason is
declared on its oracle side (`differs_on`/`differs_when` with the reason) and reported as
`documented`; a declaration the samples no longer support fails as stale (`--references`).

The family of layer (c) is fixed by the manifest: Holm runs over two tests per statistic and two for
repeated answers for every lane fixture and reference of the entry that is not declared away, and one
per statistic over all fixtures together, with two for answers given again on all of them (`family_size`), also when a run
selects some fixtures only (`--fixtures`). Tests that were not run count as not rejected, so a run
of a part rejects only what the whole run rejects, and its passing rows read `partial family`: the
whole run may still reject them. Before this the family was the run's own tests, and one sample
failed in a two-fixture run (threshold 0.001 / 8) and passed in the whole run (0.001 / 128).

### A law that fails once

A library whose law is that of a reference fails the family of an entry with a probability of at most 0.001 (Holm at
`alpha`). There are ten such entries, so a run of all of them fails one by chance in up to 1 run of 100, by design: a
level far below that would let a law pass that differs a little. The lane does not ask a second time by itself. A second
sample is the run over again, and a run that repeats whatever failed until it passes is a search for a pass. To ask a
law again, with seeds that no answer was drawn with before:

    python3 -m runner randomized --candidate mylib --entries louvain_seeds --first-seed 20001

The seeds are then 20001 to 20200 in place of 10001 to 10200. No digest is pinned for them, so the `determinism` rows
hold within that run alone, and a fault that found no place is only named, as in every narrowed run.

What the second sample says. If the same rows fail again, the law differs: two independent failures of a right law
have a probability of at most one in a million. They are not quite independent, since both samples stand beside the
same reference sample of 200 seeds, and a reference sample that is itself far out fails both; `--references` (the
screen below) shows such a sample by the fresh blocks of the same tool. If the second sample passes, the first failure
was the one in a thousand: report both runs, the failed one too. One repeat, decided before its result is seen, is
a test; the best of several is not.

### Repeated answers

A sample of 200 seeds that holds 100 answers twice has the right law and half the draws. Two tests of one network look for it
(`layers.repeats`). The pairs of seeds with one outcome are counted and held to the count that a random
half of the candidate's and the reference's outcomes together would have, by a bound that needs nothing
of the law (Chernoff). And for each lag, the pairs of seeds that far apart whose whole answers are the same are
held to the share of equal outcomes among the reference's own pairs (Fisher's exact test, times the lags tried):
this sees a cycle of the seeds, or each answer given twice in a row, also where the law has few outcomes: 200 of 200 such samples
on laws of 13 and 37 outcomes.

In random order these two see little. Half of the seeds answered, each answer given twice and shuffled, passes every test of one
network on 200 of 200 samples, on laws of 4, 13 and 37 outcomes (`leiden_seeds`, `louvain_seeds` on karate and on les_miserables); a tenth
answered, each given ten times, is refused by them in 8 of 200 samples with 37 outcomes and in none with 13, and by the tests of
the statistics in 199 and 111. What shows it is how often each outcome comes: answers that are all given twice come an even number of
times each, where half of the outcomes of a right sample come an odd one. A whole run counts, over all networks together, the
outcomes that come a number of times that is no multiple of 2, and of 3, and holds the count to its exact law over every split of the
candidate's and a reference's answers (`randomized.given_again`, the row `ENTRY/all/pooled:repeats`): nothing is assumed of
the law of the measure but that the two have one. Not all established tools do, and beside a law of more outcomes a right sample seems to
lack some (python-igraph's fast label propagation beside the definition's), so on each network the count is held beside the reference
that makes it the least odd, and beside none whose own row the candidate fails. In 5 of 5 samples of each entry but one, half of the seeds each answered twice and a third each three times are refused
there, and none of the 52 fresh blocks of the established tools; a tenth ten times is refused by the tests of one network. The one is `leiden_seeds_weighted`, with too few networks of
too few outcomes: its row says so.

What still passes: a part of the answers given again. Three quarters of the seeds answered and a quarter of these given twice is
refused where the laws have many outcomes, and on `leiden_seeds_cpm` in none of 5 samples and on `louvain_seeds_weighted` in 2. And a
run of some of the networks has no such row. On a network where nearly every seed gives one answer, repeats are what the law asks for
and nothing can be seen.

### All networks together, and what a pass can miss

One network with 200 seeds shows a worse search only when it is much worse. So a whole run also sums the
rank sums of a statistic over the networks (`randomized.pooled`), where a shift that is lost on each adds
up. The established tools of an entry are not all of one law to that precision (leidenalg and igraph stand
3.3 standard deviations apart on the CPM quality), so a candidate is refused only when it stands further
from every one of them than they stand from one another, by more than the family's level. The mean of a
statistic is what this sees; a change that leaves the mean rank where it was is left to the tests of each network.

Every passing row says the least fault of two kinds that would have been refused, computed from the run's own answers: how
many answers given in turn, and the share of answers from a worse search (each the worst of 20 of the
candidate's own) at which half of the runs would fail. The last lines of a run sum this up per entry. On the
samples of the tracked tools the share is 4 to 43% (1% for one sample) over all networks together, and 30% and more on one network alone;
a worse search in fewer answers than that passes. The share of all networks was stated as half of what it is until 30 December 2026: of
60 runs drawn at the share it gave, none was refused on any of three entries; of 40 at the share stated now, 18 to 27 on six samples of five entries.

### The screen

Two reference tools are admitted as one law on a fixture only after a screen on fresh draws
(`python3 -m runner randomized --references`, `reference_rows`). After its reference sample each
oracle writes `screen_blocks` further blocks of `seeds` seeds each (seeds 200..399 and 400..599,
the same call; on the fixtures of the committed corpus only), from which no candidate verdict is
read. Block k of one side is tested against block k of the other with the lane's tests, and a
pair whose smallest p-value is under 0.01 in both fresh blocks differs, as does a pair whose
reference samples differ (Holm at `alpha` over the pair's tests). Two tools of one law are flagged
with probability at most (4 x 0.01) squared, 1.6e-3, a pair with two statistics (four tests), so
about 0.3 of the pairs screened here by chance: the screen errs towards declaring a difference,
which only takes the fixture out of what a candidate is held to against that reference, where
admitting a pair that differs fails a correct candidate. The check fails on a pair
that differs and is not declared, on a pair that is not declared and lacks the fresh blocks on
either side (it is not admitted unscreened), and on a declaration that neither the reference
samples nor the fresh blocks support.

One block cannot do this. python-igraph's and NetworkX's Louvain samples on twomode_weighted pass
the pair test of the reference samples (p 3.2e-4 against the threshold 0.001 / 4), yet 25 fresh
blocks of NetworkX against python-igraph's reference sample gave p-values between 2.8e-10 and
6.0e-4, and 12 of them fell under the lane's first Holm threshold (7.8e-6): a candidate that is
NetworkX failed against the other source in about half of all draws, and its published match
rested on the seeds of one block. The pair is now declared (below), and every other pair is held
to the screen. runner/tests/test_reference_screen.py plants each case: two fresh blocks that
differ, a pair without fresh blocks, a stale declaration, the twomode_weighted declaration taken
out, and a sample whose verdict changed with the fixtures selected.

Fixtures with loops, parallel edges, zero or negative weights, or no edge are left out: the
objectives are defined on the simple graph and the tools disagree on those cases by convention.

## Entries and their sources

A law with one source is no established answer, so an entry comes in only with two libraries (or a
library and the definition oracle) whose samples agree by law on the lane fixtures
(`python3 -m runner randomized --references`; scripts/corroboration.py counts them).

| entry | sources | where a law differs, and why |
|---|---|---|
| louvain_seeds | python-igraph, NetworkX | florentine, twomode_random, twomode_weighted (by the screen): tie and visit order, documented by neither tool |
| louvain_seeds_weighted | python-igraph, NetworkX | none (all 6 weighted lane fixtures; NetworKit 11.3's PLM shares the law too) |
| louvain_seeds_resolution (0.5) | python-igraph, NetworkX | florentine: tie and visit order, as for louvain_seeds (NetworKit's PLM has python-igraph's law there) |
| label_prop_seeds (dominance) | python-igraph, definition | none |
| label_prop_retention_seeds | NetworkX, python-igraph, definition | none |
| label_prop_fast_seeds | NetworkX, definition | python-igraph: its queue starts in node order, not a random one (below) |
| fluid_seeds (k = 3) | python-igraph, NetworkX | none (connected fixtures only: the method needs a connected network); layer (b) checks exactly k groups, which need not be connected |
| leiden_seeds | python-igraph, leidenalg, NetworKit; NetworkX, with its own law | davis_twomode, florentine, real_small_activsg200, real_weights_und, southern_women, twomode_random, twomode_weighted, and by the screen uniform_weights and weighted_und: the refinement's choice of merge, made differently by the three libraries; listed when any two differ (below); NetworkX on 14 networks, by itself: one iteration (F251, below) |
| leiden_seeds_weighted | python-igraph, leidenalg, NetworKit | real_small_activsg200, real_weights_und, weighted_und, and by the screen uniform_weights: as for leiden_seeds |
| leiden_seeds_cpm (0.1) | python-igraph, leidenalg; NetworkX, with its own law | real_small_activsg200 (the number of groups; the CPM quality agrees), and by the screen gnp_und_sparse, les_miserables and twomode_random: as for leiden_seeds; NetworkX on 14 networks, by itself: one iteration (F251, below) |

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
| the communities entries that fix a seed (Leiden, spinglass, fluid, Infomap: `randomized: {returns: value}`) | (d) | the answer of one seed, compared value by value in the verify lane; the Leiden law is judged in leiden_seeds, _weighted and _cpm, and the seed-1 Leiden values are held to each library's most frequent outcome where it is settled (below) |

### Leiden: three sources, judged on the guarantees and the objective

The Leiden method iterated until an iteration changes nothing has three implementations whose
answers meet, but for the rare runs named below, what Traag, Waltman and van Eck (2019) guarantee for a stable iteration:
python-igraph 1.0.0's `community_leiden(n_iterations = -1)`, leidenalg 0.12.0 (the authors' own
library; GPL, run as a black box) and NetworKit 11.3's `ParallelLeiden` (one thread, up to 100
iterations, which a stable partition ends; MIT). All three are the sources of leiden_seeds and
leiden_seeds_weighted, the first two of leiden_seeds_cpm (ParallelLeiden has no constant Potts
model). The tools are judged against each other on the objective and the guarantees, never on
labels:

- the guarantees, layer (b) on every seed: connected groups; node optimality (no node gains by
  moving, to another group or a new one); gamma-separation, E(C, D) <= gamma ||C|| ||D|| for every
  two groups, which is `merge_optimal`; and `dense`, below. On the 18 unweighted lane fixtures
  (modularity, and CPM at 0.1) and the 6 weighted ones, 200 seeds each, every partition of the
  three libraries holds all four (harness/tools/seed_laws.py with `connected,node_optimal,merge_optimal,dense
  1e-10`; runner/tests/test_layers.py, ReferencePartitions, on 20 seeds of the first two and 10 of NetworKit).
  More seeds find exceptions. leidenalg with CPM at 0.1: two groups gain by merging in 5 of 3000 seeds on two_cliques and 4 of
  3000 on twomode_random (seed 360: its own quality() is 39.4, and 39.8 with the two merged), none on the other 17 networks;
  its documentation of `n_iterations = -1` says that it runs until an iteration without an improvement, and nothing
  of the partition (F483). NetworKit on real_small_activsg200 with weights: a node gains by a move in 2 of 3000 seeds on
  Linux, 1 of 600 on Windows and 3 of 600 on macOS (F484). python-igraph: none of 3000 on any network of the three entries.
  How a candidate with such a run is judged is below ("Answers that can be improved in rare runs");
- the objective, layers (a) and (c): the quality each reports is the exact quality of its
  partition, and the law of the quality and of the number of groups over 200 seeds agrees by the
  lane's tests (Holm at 0.001 over a pair's four tests, as the agreement and corroboration lanes
  judge two reference samples) for every pair of libraries on 11 of 18 fixtures (modularity),
  3 of 6 (weighted) and 17 of 18 (CPM, two libraries); the screen on two fresh blocks (above)
  admits 9, 2 and 14 of those. Where a pair does not, the libraries reach
  the same outcomes with other frequencies, and the best quality of 200 seeds is the same except
  on davis_twomode and southern_women (NetworKit's 200 seeds stop at 0.33449, the other two reach
  0.33601) and under CPM on real_small_activsg200 (0.49102 and 0.49020).

A fixture where any two of the libraries differ is listed in `differs_on` on every side: the law
is not uniquely defined there, so no candidate is held to any one library's law on it (a
candidate with NetworKit's rule would be failed on davis_twomode against the other two, and one
with theirs against NetworKit). `python3 -m runner randomized --references` reports every pair: a
pair that differs on a listed fixture is documented, a pair that agrees there says that the
fixture is listed for another pair, a listed fixture where no pair differs fails as a stale
declaration, and a pair that differs on a fixture nobody lists fails
(runner/tests/test_reference_pairs.py plants each).

`dense` is what the refinement phase builds. A part X merges into a refined part T of its
community C only when both are well connected to C, E(X, C - X) >= gamma ||X|| (||C|| - ||X||) and
likewise for T, and the merge does not lower the quality, E(X, T) >= gamma ||X|| ||T||; merged
parts are the next level's nodes, and an iteration ends when every community is one aggregate
node. So a group of a stable iteration has a binary merge tree all of whose merges pass the three
tests (the paper's subpartition gamma-density). ||S|| is the number of nodes with CPM; with
modularity at resolution r it is the strength K_S, and gamma is r / 2m. runner/layers.py decides
whether such a tree exists exactly, in integers, by two methods:

- the subsets: dynamic programming over every subset of the group (3^k pairs), the definition
  read bottom up, for groups of at most 12 nodes;
- the search: the dense parts themselves, built from the single nodes by merging. A part is kept
  when it is well connected, two kept parts merge when the merge does not lower the quality, and
  the group is dense exactly when the whole group is reached; when the parts run out first, no
  tree exists. Only dense parts are built and only pairs joined by an edge are tried (two parts
  without an edge cannot pass the merge test once gamma ||X|| ||T|| is above the slack, which is
  checked first; otherwise the search steps aside), so the work follows the number of dense parts
  of the group, not 2^k. A node that is not well connected on its own settles the answer at once.
  The search has a budget (60000 merges tried, or 150 times as many kept parts looked at: under
  a second); past it the group is decided by the subsets when it has at most 12 nodes and is
  otherwise reported as not decided, never passed as decided. The lane's row then reads, for
  example, `200 answers; 3 of them with a reservation, the first: seed 7: not decided on 1
  group(s) of 30 to 30 nodes`.

On the lane fixtures the subsets alone decided 81% of python-igraph's and leidenalg's groups
under modularity, 77% weighted and 91 to 92% under CPM at 0.1 (40 seeds of each; gnp_und_dense at
CPM 0.1 has only larger groups); with the search every group of the three libraries is decided,
and dense, each in under 0.1 s (harness/tools/dense_coverage.py: 3372, 3371 and 3324 groups
under modularity, 1675, 1700 and 1678 weighted, 4983 and 5021 under CPM). What stays not decided
is a group with very many dense parts and no easy tree: two cliques of 15 nodes joined by one
edge, in one group at CPM 0.3, hold tens of thousands of dense parts and end the budget
(runner/tests/test_layers.py).

The evidence for the search: it gives the subsets' answer wherever both decide (1500 random graphs
of 2 to 11 nodes with random groups, weighted and not, both objectives and both answers; groups of
13 and 14 nodes with the subsets run past their limit), under any budget (a search cut short says
not decided, never the other answer); every tree it finds is returned and checked by a separate
reading of the definition in rational arithmetic (layers.dense_tree_problem, which rejects a tree
that misses a node, repeats one, lowers the quality at a merge or holds a part that is not well
connected); and on cycles of 3 to 40 nodes its answer is the one worked out by hand on arcs, both
answers past 12 nodes (a ring of 13 at CPM 0.1 is not dense: an arc of two nodes has 2 edges out
against 0.1 * 2 * 11; the subsets could not say). The evidence for the property itself: hand-worked
cases (a 3-path in one group is dense at CPM 1/2 and not above; the 4-cycle at CPM 0.6 is
connected and node optimal yet not dense, and python-igraph's Leiden never returns it there, 200
seeds), a second implementation of the subsets read top down from the definition (400 random
small graphs and partitions, both answers), and what it rejects: the 4-cycle and 5-cycle groups
above pass every other property, and on the lane fixtures it rejects partitions of NetworkX's
Leiden and Louvain, scikit-network's Leiden and python-igraph's Louvain (22 to 37 of 720
partitions each under modularity, 40 seeds a fixture, groups of more than 12 nodes among them;
NetworkX's Leiden 96 of 720 under CPM), though each of those also fails node optimality, so on
these tools' outputs it adds no rejection the other properties miss.

Why the laws part: past the guarantees, the outcome depends on which merge the refinement picks
among those that do not lower the quality, which the three libraries do differently:
python-igraph draws at random (its `beta`, 0.01, the "parameter affecting the randomness in the
Leiden algorithm. This affects only the refinement step of the algorithm"); leidenalg merges a
node into a neighbouring community drawn at random, with a chance in proportion to the neighbours it has
there, if that improves the quality (`Optimiser.refine_consider_comms`, whose value is
RAND_NEIGH_COMM although its documentation gives ALL_NEIGH_COMMS as the default, F453); that is the
whole of the difference between the two: with ALL_NEIGH_COMMS set, leidenalg has 266.2 groups in the
mean on a network of 1,266 nodes (CPM at 0.1), python-igraph 265.5 and leidenalg as it comes 273.6, and
python-igraph with a `beta` of 100, a draw among all of them, 274.3; NetworKit's source moves a singleton to the neighbouring subcommunity of largest gain
(greedy), after its own well-connectedness tests. So the law is not uniquely defined beyond the
guarantees, and where it differs the manifest declares it (differs_on, with the p-values of each
pair); the candidate's own sample is judged against each reference on the other fixtures, and its
every answer against the guarantees everywhere.

The seed-1 entries (leiden_modularity, leiden_modularity_weighted, leiden_cpm) hold a candidate's
one answer to the outcome most of 200 seeds reach, which is a reference only where it is settled:
its lead over the next outcome has a one-sided binomial probability below 0.05 if the two were
equally likely. python-igraph's side declares where it is not (undefined_on); leidenalg's and
NetworKit's sides (modularity only) are held on the fixtures where their own outcome is settled
(only_on), simple graphs only, and wherever two libraries are held their outcomes are the same
value. harness/tools/leiden_modes.py prints every count. Elsewhere the seed-1 value has no
established answer: the most frequent outcomes are draws themselves (on davis_twomode the three
libraries' are 0.33601, 0.33449 and 0.32016 under modularity, only the first settled).

Libraries whose answers do not have the stable iteration's guarantees, or that are no source:

| library | properties | the reason, from its documentation or source |
|---|---|---|
| NetworkX 3.7 `leiden_communities` | not node-optimal (karate: 125 of 200 seeds leave a node whose move gains) | one iteration, where the guarantee needs a stable one; a side of leiden_seeds and _cpm all the same, declared to follow its own law with the cause (F251, below) |
| scikit-network 0.33.5 `Leiden` (tolerances 0) | not node-optimal (karate: 26 of 40 seeds) | stops on a tolerance and does not iterate to a stable iteration |

### Statistics that rounding decides

A search whose merges tie exactly is decided there by rounding, and another processor or compiler rounds otherwise. On
such a network the law of a statistic belongs to the build: python-igraph 1.0.0 gives other partitions on arm64 than on
x86, from the same random stream, and both are right. A candidate cannot be held to one build's law, so the statistic is
not judged there. This makes the lane judge less.

The criterion is measured, not chosen (harness/tools/last_place.py): the law must survive moving the resolution by one unit
in the last place, up and down, which moves every tie to one side and nothing else by more than rounding. It is run for
every entry with a resolution, on every network of the lane and for every library of the entry, 1,200 seeds a sample, with
the lane's two tests. The tests of one entry form one family (Holm at 0.001: 608 tests for leiden_seeds, 456 tests for leiden_seeds_cpm, 144 tests for leiden_seeds_weighted, 304 tests for louvain_seeds, 304 tests for louvain_seeds_resolution, 96 tests for louvain_seeds_weighted), so by chance
at most one entry in a thousand would put any network on the list. The same seeds are used on both sides, which makes the
tests cautious. A network is on the list when any of the libraries is rejected there. That no test rejects says only that
nothing was seen in 1,200 seeds; the nearest that stays off the list is louvain_seeds on twomode_random (quality, p 7.9e-6).

runner/catalog/last_place.tsv holds every verdict with its smallest p-value, the seeds and the sha256 of the network. The judge
(runner/rounding.py) reads it: a statistic listed there gives the row `law:STATISTIC` with the outcome `not_judged` and the
reason, which counts neither as agreed nor in the family of the entry's tests, and the summary of a run names them. On a
network that the table does not hold, or that has changed since, the statistics are judged and the row and the summary say that
the criterion has not been run there.

| entry | network | still judged by law | smallest p-value (libraries rejected) |
|---|---|---|---|
| leiden_seeds | twomode_random | the number of groups | quality 1.5e-69 (networkx) |
| leiden_seeds | twomode_weighted | no statistic: a worse search goes unseen | groups 7.95e-08 (networkx); quality 2.65e-22 (networkx) |
| leiden_seeds_cpm | florentine | no statistic: a worse search goes unseen | groups 3.43e-256 (networkx, pyigraph); quality 1.09e-112 (networkx, pyigraph) |
| leiden_seeds_cpm | gnp_und_sparse | the quality | groups 2.44e-93 (networkx, pyigraph) |
| leiden_seeds_cpm | karate | the quality | groups 0 (networkx, pyigraph) |
| leiden_seeds_cpm | les_miserables | no statistic: a worse search goes unseen | groups 0 (leidenalg, networkx, pyigraph); quality 8.62e-50 (networkx, pyigraph) |
| leiden_seeds_cpm | real_small_activsg200 | no statistic: a worse search goes unseen | groups 1.93e-109 (networkx, pyigraph); quality 4.04e-18 (pyigraph) |
| leiden_seeds_cpm | real_weights_und | the quality | groups 1.08e-18 (networkx, pyigraph) |
| leiden_seeds_cpm | twomode_random | no statistic: a worse search goes unseen | groups 8.9e-10 (pyigraph); quality 2.56e-33 (leidenalg, pyigraph) |
| leiden_seeds_cpm | uniform_weights | the quality | groups 1.67e-118 (leidenalg, networkx, pyigraph) |
| leiden_seeds_cpm | weighted_und | the quality | groups 3.74e-26 (networkx, pyigraph) |
| louvain_seeds | twomode_weighted | no statistic: a worse search goes unseen | groups 2.66e-51 (networkx, pyigraph); quality 1.19e-111 (networkx, pyigraph) |
| louvain_seeds_resolution | kite | no statistic: a worse search goes unseen | groups 3.38e-34 (networkx, pyigraph); quality 3.38e-34 (networkx, pyigraph) |

Where no statistic is left, a worse search goes unseen: a candidate that returns the worst of 20 answers for every seed
passes there, since each of its partitions is right. The plant RWORST is that candidate on a network where the quality is
judged, and is flagged; runner/tests/test_rounding.py holds the gap on each of the networks above. The checks of the
partition itself (layers (a), (b) and (d)) are made everywhere. Singletons fail them on all 19 networks of
leiden_seeds_cpm, and one group for all nodes on 13; on the other six (complete6, gnp_und_dense, kite, star8, two_cliques,
twomode_weighted) one group is a partition that nothing improves.

### Answers that can be improved in rare runs

A partition that a move or a merge improves is never called right. Two libraries return one in rare runs:

| entry | property | library | network | seeds that fail | finding |
|---|---|---|---|---|---|
| leiden_seeds_cpm | merge_optimal | leidenalg | two_cliques | 5 of 3000 | F483 |
| leiden_seeds_cpm | merge_optimal | leidenalg | twomode_random | 4 of 3000 | F483 |
| leiden_seeds_weighted | node_optimal | networkit | real_small_activsg200 | 2 of 3000 | F484 |

These are all the failures of `connected`, `node_optimal` and `merge_optimal` in 3,000 seeds of python-igraph, leidenalg and
NetworKit on every network of the three Leiden entries (Linux, x86; `last_place.py failures`,
runner/catalog/rare_failures.tsv). A candidate that fails a property no more often than the worst of these lines for its entry and property
is `documented`, with the number of the finding; above that, or where the table has no line, it is wrong. "No more often" is
Fisher's exact test, one-sided at 0.05, of the candidate's seeds against the library's. What that means for the 200 seeds of one
run, on one network:

| entry | property | most failures still documented | a candidate with the library's rate is called wrong | with ten times the rate | with thirty times |
|---|---|---|---|---|---|
| leiden_seeds_cpm | merge_optimal | 2 (p 0.066; 3: 0.011) | 0.5% | 65% | 100% |
| leiden_seeds_weighted | node_optimal | 1 (p 0.18; 2: 0.021) | 0.8% | 39% | 91% |

So one run of 200 seeds does not reliably tell ten times the rate from the known one; more seeds do, and every such run shows its
failures in the row either way. The plants RRARE, RTEN and RONE of the selftest hold three cases: the known rate, ten times
it where the seeds suffice (10 of 100 against 10 of 1,000), and one failure where no library has any. NetworKit on macOS has 3 failures in 600 seeds, more than on Linux;
the table keeps the Linux count, the stricter of the two.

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
(karate: 4.6060586123500666, the committed infomap_quality reference, both 4.60605861235 here). That holds
where no two links join the same pair of nodes: with parallel links the length it reports is not that of its
partition (F489), so infomap_quality has no igraph value there. The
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
two_cliques, twomode_split and two_triangles_isolate (and single_node, no edge: NaN) at resolution 1,
and on those and cut_node_multi, gnp_und_dense, real_small_senate_month and twomode_random at
resolution 0.5 (on cut_node_multi at resolution 1, 5 of 200 seeds of the definition and 10 of 300
of NetworkX end at 0.2107 and the others at 0.2314). Both sides are read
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

Every run plants seven faults through runner/adapters/fault_proxy.py on a fixture where the
candidate's answers vary, and each must be flagged:

| plant | fault | caught by |
|---|---|---|
| RQ | reported quality off by 1e-6 | (a) recompute |
| RDIS | one node moved into a group it has no edge to, quality reported honestly | (b) connected or dominant |
| RCONST | the same answer for every seed | (c) distribution |
| RTURN | the second half of the seeds given the answers of the first half again | (c) distribution, repeated answers |
| RUNIF | labels drawn uniformly per seed among the groups the answer had | (c) distribution |
| RWORST | each answer the worst of 20 of the candidate's own | (c) distribution, where the quality is judged |
| RNOND | answers depend on something besides the seed | (d) determinism |

`python3 -m runner selftest` runs the same plants against a stub candidate
(runner/adapters/stub_random.py) and a temporary reference built from it, and the mutation run
(`--mutate all|one`) shows every surviving row is explained.
