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
| (b) properties | the answer is a partition, and the exact properties every correct result of the method has: `connected` groups, `node_optimal` (no single move gains), `merge_optimal` (no merge of two groups gains), `dominant` (each node's label is one of the heaviest among its neighbours), `groups_k` (k groups) | every seed, every fixture |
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
    objective: modularity        # modularity | cpm | spinglass_energy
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
| label_prop_seeds (dominance) | python-igraph, definition | none |
| label_prop_retention_seeds | NetworkX, python-igraph, definition | none |
| label_prop_fast_seeds | NetworkX, definition | python-igraph: its queue starts in node order, not a random one (below) |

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
| spinglass_quality | (a) the reported energy is the partition's Hamiltonian, (b) partition, (d) | simulated annealing guarantees no other property; one library (igraph) |
| fluid_quality | (b) exactly k groups, (d) | fluid groups need not be connected (NetworkX's and igraph's are not, on karate and les_miserables); the two libraries' laws are untested |
| the communities entries that fix a seed (Leiden, spinglass, fluid, Infomap: `randomized: {returns: value}`) | (d) | the answer of one seed, compared value by value in the verify lane |

### Leiden: no second source yet

The Leiden method iterated to a stable iteration has one library whose samples pass every property
of the method on every lane fixture and whose law no other library shares, so its three seed-sample
entries (modularity, weighted modularity, CPM at 0.1; runner/tests/test_layers.py holds their
blocks) wait. Each candidate source was run on the 18 lane fixtures with 200 seeds against
python-igraph 1.0.0's `community_leiden(n_iterations = -1)` (Holm at 0.001 over the four tests of
a fixture; harness/tools/seed_laws.py reproduces each figure):

| library | properties | law against python-igraph | the reason, from its documentation or source |
|---|---|---|---|
| NetworkX 3.7 `leiden_communities` | not node-optimal (karate: 125 of 200 seeds leave a node whose move gains) | differs | stops when an iteration gains at most 1e-7 and returns its refined partition |
| scikit-network 0.33.5 `Leiden` (tolerances 0) | not node-optimal (karate: 26 of 40 seeds) | differs on 12 of 18 (40 seeds) | stops on a tolerance and does not iterate to a stable iteration |
| leidenalg 0.12.0 (GPL: run as a black box) | all hold | differs: modularity on real_small_activsg200 (p 1e-4), real_weights_und (p 1e-5), twomode_weighted (p 3e-5); weighted on real_small_activsg200 (p 2e-24), real_weights_und (p 9e-12), weighted_und (p 3e-8); CPM groups on real_small_activsg200 (p 4e-7); its mean is the lower each time | its documentation: the refinement merges a subcommunity only into one that improves the quality, the best, and does not check that it is well connected to the rest of its community; igraph's refinement draws among the improving ones at random (its `beta`) |
| NetworKit 11.3 `ParallelLeiden` (one thread, iterations until stable, `setSeed(s)`) | all hold | differs on davis_twomode and southern_women (p 1e-19), florentine (p 8e-9), real_weights_und (p 2e-4); modularity only, no CPM | its source: the refinement moves a singleton to the neighbouring subcommunity of largest gain (greedy), after its own well-connectedness tests |

leidenalg and NetworKit also differ from each other (davis_twomode p 1e-21, florentine p 3e-10,
twomode_random p 5e-8), so the three implementations of the converged method have three laws: the
outcome of the Leiden method is not uniquely defined beyond its properties, which layer (b) checks
on any candidate already.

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
