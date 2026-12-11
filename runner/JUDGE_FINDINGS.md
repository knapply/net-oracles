# What the replay candidate and its mutants found

The replay candidate (`runner/adapters/replay.py`, driven by `runner/replay.py`, run by
`.github/workflows/replay.yml`) answers every manifest entry on every small-tier fixture from the
committed goldens, and its mutants plant one fault of each kind in one row of every (output kind,
tolerance class) group. This file records what they found: judge findings (a planted fault the
judge lets through, or an equivalent answer it fails) and reference findings (rows no candidate can
pass). Each entry has a minimal reproduction.

## Judge findings

None at the time of writing: in the matrix of 47 groups by 14 faults (492 planted rows), every
fault meant to fail was judged with the outcome it plants (`caught`), and every equivalent answer
passed (`ok`). Cells a group cannot carry (`-`) are listed in the matrix; for example a scalar has
no node order to permute and an exact tolerance has no value just inside it.

Reproduce: `python3 -m runner.replay prepare --out cand && python3 -m runner.replay mutants
--candidate cand --out mutants`.

The matrix's own control: with `--plant-judge-hole` the judge's two-sided comparison runs at ten
times each row's tolerance, and the value planted 1.25 times the tolerance away (OUT) must come out
`MISSED`; the workflow requires it on the `vector/rel` and `vector/abs+rel` groups, so a matrix
that could not see a judge hole would fail too.

## Reference findings

### R1. `empty/kpp_distance_reach_optimum_k2`: two oracles disagree with no declaration

The cell has two oracles and no declaration on `empty` (`harness/manifest/resilience.yaml`,
`kpp_distance_reach_optimum_k2`):

    harness/golden/definition/empty/kpp_distance_reach_optimum_k2.csv   0.40000000000000002
    harness/golden/keyplayer/empty/kpp_distance_reach_optimum_k2.csv    -Inf

The candidate answers once per (fixture, entry) and is judged against both, so no candidate can
pass both rows: a correct one (0.4: two of the five nodes reach themselves, the others nothing)
fails the keyplayer row as `mismatch.value`. The keyplayer value is the defect recorded as F091 in
findings.md (distance-weighted reach is -Inf on a network without edges); the manifest declares it
for `pair` and `single_node` only. Suggested fix: `undefined_on` (or `differs_on`) for `empty` on
the keyplayer oracle, with the F091 reason.

Reproduce: `python3 -m runner.replay prepare --out cand` lists it in `cand/unanswerable.json`; a
verify run of the replay on `--fixtures empty` fails on that row alone.

### R2. 123 rows declared undefined hold a golden that differs from the other oracles'

On 123 rows the manifest declares the oracle undefined on the fixture, but the oracle's golden
exists and holds a value or a marker (-999, 1e+20, -Inf, a shorter list) that differs from the
other oracles' answer. The verify lane asks any candidate for a reason for each such row
(`expect/reasons.toml`), so every candidate carries the same 123 reasons. The replay writes them
(`cand/expect/reasons.toml`, each naming the two goldens). Largest groups: `rem_fit_*` / remstats
(45), `hits_*` / pyigraph and sknetwork (32), bctpy `diameter`, `diameter_weighted`, `eccentricity`, `radius`,
`dm_global_efficiency`, `transitivity_networkx` (21), jgrapht `max_cliques`, `clique_number` (9). Suggested fix: the oracle
scripts write no golden (or NaN) where the manifest declares them undefined, so the reason is the
manifest's and not every candidate's.

Resolved on the reference side: the verify lane now takes the manifest's `undefined_reason` as the
reason of such a row (the row's detail quotes it), so a candidate carries none; its value there is
still held by a pin, and a declaration with no reason still fails the row as unexplained. The replay
writes no `expect/reasons.toml` any more. The goldens are kept: the agreement table reads them as
`value_vs_undefined`.

## Observations (by design, not findings)

- The judge does not make the candidate's vector canonical: the protocol asks the adapter to send
  the canonical form of the entry's mode (`runner.references.mode_values`). A partition sent with
  labels that are not in first-appearance order, or a `sorted` vector sent unsorted, fails; it can
  never pass wrongly. The mutants plant node-order and relabelling faults before the canonical
  form (`PERM_RAW`, `RELABEL_EQ`, `RELABEL_BAD`), and a swap after it (`PERM`), to show both sides.
- Rows that are not value-checked (declared differences, declared undefined, partial tables) are
  held by pins written from the replay's own run (`verify --pin`), so they pass by construction;
  the coverage tables count them under their classes, apart from `match`. The mutants show that a
  change to a pinned value fails as `drift`.
