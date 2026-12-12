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

Resolved: the keyplayer oracle declares `empty` in `undefined_on` with the F091 reason (the
definition's 0.4 is the value: each member counts 1, an unreachable node 1 / infinity = 0), and its
-Inf golden is removed.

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

### R3. The nine real small networks: 2,544 rows no single answer can satisfy (branch on-small-real)

With the nine `real_small_*` fixtures admitted, `python3 -m runner.replay prepare --out cand`
lists 2,544 rows in `cand/unanswerable.json`, all on those fixtures (none on the 28 older ones):

- 1,656 rows whose oracle applies, is not declared undefined and has no golden. 1,451 are
  definition rows: definition scripts skip fixtures above a node cap without a declaration (for
  example `centrality_extra_definition_oracle.py`, `MAX_NODES = 80`), so osm_village (106 nodes),
  senate_month (130), go_slim (140) and activsg200 (200) have no definition golden for hundreds of
  entries; the rest are tool rows (networkit 85, networkx 66, ergm 16, others under 12) whose
  script wrote nothing without a declaration. The oracle comparison does not see these, since it
  compares only the files a rerun writes.
- 611 cells where every oracle is declared undefined, so no reference exists at all.
- 261 rows whose golden differs from another oracle's with nothing declared on that fixture.
  Most are known conventions declared fixture by fixture in `differs_on` lists that do not name
  the new fixtures (eccentricity, radius, diameter and closeness of jgrapht, boost and bct on
  networks not strongly connected; clustering of jgrapht and bct on directed networks; PageRank of
  gephi and sknetwork); each must be checked against its declared reason before the fixture is
  added, not added wholesale.
- 16 rows whose shapes differ.

Reproduce: `python3 -m runner.replay prepare --out cand` on the branch.

Decision: the nine networks are admitted, and the count is held as a ceiling that may only fall:
`python3 -m runner.replay ceiling --candidate cand` (after `prepare`) fails when the number of rows
in `cand/unanswerable.json` rises above `runner/unanswerable_pin.toml`, and asks for the pin to be
lowered in the same change when it falls; the replay workflow proves it on a planted pin one below
the count. Each row carries its kind (`no_golden`, `no_reference`, `shape`, `value`), printed with
the count by kind and by fixture. Open work, in this order: a `no_golden` row (a script that skips
silently) becomes a computed value or an explicit declaration (`undefined_on` with the measured
reason), never stays silent; an undeclared disagreement is checked against the reason already
declared on the older fixtures and declared fixture by fixture, or reported as a finding.

State on 11 December, 9 PM (resume here). The pin `runner/unanswerable_pin.toml` holds 3,019
rows (3,031 on b849be45e, before infomap's outputs): no_golden 2,040, no_reference 689, value 274, shape 16,
all on the nine real networks. The count rose from 2,544 (the figure above, measured before main
was merged) and 2,761 (on 1134bde46) because main's N11b, N11d and unify work added entries whose
outputs on the real networks are not committed yet; it falls as they are. Left, in order:

1. Outputs not yet taken on the real networks: the `r` group (twice stopped by a runner shutdown
   signal, runs 48869920063 and 48884428550, after about 60 and 94 minutes, the second during
   r_css.R or later), `ergm_definition_oracle.py` and `trees_random_networkx_oracle.py` (more than
   30 minutes each on one thread; their outputs from run 48869920063 predate main's changes and
   were not taken). infomap's outputs from run 48894464926 are taken; graph-tool wrote none there.
   Take only `real_small_*` outputs; older fixtures show environment drift and cpnet's unseeded
   scores, and the .hashes files were left out.
   Update run 48908430511 (base-1, base-4, r on b75c28672) was dispatched at 7:50 PM to produce
   them; take its `real_small_*` outputs from branch oracles/48908430511 (if r is stopped again,
   split r_css.R and what follows into a run of their own).
2. Then `prepare`, lower the pin to the new count, and `python3 scripts/corroboration.py count`.
3. The replay shards fail on this branch, and have since the real networks were admitted (no
   green replay run on on-small-real; latest 48908471768 on a0edbfe34): coverage counts failing
   rows outside the unanswerable list, 51 in shard 0, all on real_small fixtures, nearly all
   `blocked:unsupported` ("no reference value to replay for <cell>") or `blocked:input_unavailable`
   (definition 22, tnet 9, networkx 9, igraph 6, others 1 each). `prepare` leaves these cells
   without a pick yet does not list their rows in unanswerable.json; find which case of
   `prepare` drops them (a cell with no golden from any oracle, or an input the candidate cannot
   read) and list them with a kind, so the ceiling counts them. The mutants shards fail with it.
4. The corroboration gate fails on this branch: 222 uncorroborated entries and 9,948 rows against
   the pin 221 and 6,407. The rows are the real networks' new single-source rows; the entry is
   `gmx_non_backtracking_ones` (definition only, kept from this branch). Raising the pin is a
   change to what the gate is held to and waits for review.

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
- it is read by `oracle_jobs.entry_rules` for reruns (with the existing 1e-9 floor) and by
  `agreement.pair_tol` for pairs, so corroboration uses it too;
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
