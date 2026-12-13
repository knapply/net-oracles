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

### R4. The exact spanning tree probabilities were off by up to 3e-4 relative, and every check passed

The definition goldens of `rst_edge_freq`, `rst_pair_freq` and their weighted and `_nx` variants
(trees_random) computed the Laplacian pseudo-inverse with `np.linalg.pinv` and its default cutoff.
On karate and les_miserables the zero singular value came out near 1e-13 and was kept, so entries
of the pseudo-inverse were near 1e12 and the effective resistances were good to about 12 bits:
karate's first edge was 0.193115234375 against the exact 134716385323/697779101291 =
0.1930645..., a relative error of 2.6e-4, and up to 3e-4 elsewhere. These values were committed
on main and passed every verify, replay and agreement run. Two hosted reruns of the same script
even wrote different values (0.20751953125 and 0.207763671875 on karate's second edge), and that
passed too. N11b found the error when it added an exact second source, NetworkX's
`resistance_distance`. That source agreed with the corrected formula, inv(L + J/n) - J/n, within
1e-12, and the definition script now uses the corrected formula (merged with N11b).

Why no check caught it:

- The rows have one tolerance, `abs 0.025`. That is the sampling tolerance of a candidate's
  20,000 random trees. It also holds the oracles to each other (the agreement pair tolerance is
  twice the looser side's) and a rerun to the committed file (twice the entry's tolerance). An
  error of 3e-4 is about 80 times smaller than it.
- There was no second exact source, so nothing compared two exact values at the precision either
  of them has.

Which rows are exact and which are sampled (trees_random):

| entry | definition | networkx | candidate |
|---|---|---|---|
| `rst_edge_freq`, `rst_edge_freq_weighted` | exact: w_e times the effective resistance, inv(L + J/n) - J/n | exact: `resistance_distance`, within 1e-12 of the definition | sampled, 20,000 trees |
| `rst_pair_freq`, `rst_pair_freq_weighted` | exact: the transfer current determinant | exact (same linear algebra) | sampled |
| `rst_edge_freq_nx`, `rst_edge_freq_nx_weighted` | exact (as `rst_edge_freq`) | sampled: 2,000 draws of `nx.random_spanning_tree` (`only_on`) | sampled |
| `rst_valid*`, `rst_chi_square` | exact contract or p-value bound | exact contract | contract |

Proposed split. Each oracle gets an optional `precision: {abs, rel}`, which states the precision of
that oracle's own value. It is used in two places only:

- rerun against committed (`oracle_jobs.py entry_rules`): twice the precision instead of twice the
  entry's tolerance;
- oracle against oracle (`agreement.py pair_tol`, which corroboration also uses): when both sides
  declare a precision, twice the looser of the two; when either side is sampled, the entry's
  tolerance as today.

The candidate is never judged at a precision. The per-oracle `tolerance` key that exists today does
not serve here, because it reaches the reference pack's rows and so the candidate's judgement too
(`refpack.rows` copies it into each side). With `precision: {abs: 1.0e-12, rel: 1.0e-10}` on both
exact sides of the four exact entries, the 3e-4 error fails twice:

- rerun against committed;
- the definition against NetworkX's `resistance_distance`.

The sampled sides (`rst_edge_freq_nx`/networkx) and the candidate keep abs 0.025. The same split
applies to every entry whose candidate tolerance is a sampling tolerance and whose oracles are
exact: the epidemics expectations on networks of at most six nodes, and the Monte Carlo entries of
inference and fits that have an exact or enumerated oracle. Listing those is still open work.

Implemented for the spanning tree entries:

- `precision` is checked by `check_manifest.py`;
- it is read by `agreement.pair_tol` for pairs, so corroboration uses it too (it was also read for
  reruns; since B15 every side not marked `sampled` reruns at 1e-9 and integers exactly, with or
  without a precision: `oracle_jobs.rerun_tolerance`);
- the four exact entries declare it on both of their exact sides, and the `_nx` entries on their
  definition side;
- every exact pair still agrees under it (corroboration unchanged).

The plant is in scripts/tests: karate's first three edges as the old pinv wrote them. They agree with
the exact values at the sampling tolerance, differ at the declared precision, and a rerun of the
definition side is held to 1e-9. The agreement lane judges a released pack, so it applies the
precision from the next pack on.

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
