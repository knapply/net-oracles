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

Corrected 14 December 2026: the -Inf was not keyplayer's. keyplayer gives no number for every set
of two nodes on an edgeless network, and the oracle script's search (best_set in
harness/oracles/r_resilience.R) returned its start value, -Inf, when no set scored a number. The
search now returns the tool's own value there (written nan); F091 stands as "no value".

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

Decision: the nine networks are admitted. The rows were held by their number at first
(`runner/unanswerable_pin.toml`, 1847 down to 8); since 25 December 2026 each has its line and reason in
`runner/unanswerable.tsv`, and `python3 -m runner.replay unanswerable --candidate cand` (after `prepare`) fails on
a row that is not there and on a line whose row has an answer; the replay workflow proves it on a list with one row
exchanged. Each row carries its kind (`no_golden`, `no_reference`, `shape`, `value`), printed with
it and counted by kind. Open work, in this order: a `no_golden` row (a script that skips
silently) becomes a computed value or an explicit declaration (`undefined_on` with the measured
reason), never stays silent; an undeclared disagreement is checked against the reason already
declared on the older fixtures and declared fixture by fixture, or reported as a finding.

State on 12 December, evening (resume here; supersedes the state of 11 December). Main
(72cca8db2, with n12-sources and ci-green) is merged.

1. The replay shards' failing rows outside the unanswerable list (171 over the four shards of run
   48908471768, 51 in shard 0) came from two defects of `replay.choose` and none of the rows'
   values; all are explained, none is waived:
   - 141 rows declared undefined, in cells where no oracle wrote a golden while another row of the
     cell is not declared: `choose` gave such a cell no pick at all, so the replay answered
     `unsupported` and the declared rows failed as `blocked:unsupported`, though they accept the
     refusal. The cell now answers the refusal (`{"nan": true}`); its undeclared rows stay listed
     as `no_reference`. (Of these, the cells whose undeclared rows had a reason already declared
     elsewhere are now declared: the eight one-mode networks in twomode.yaml's one-mode list;
     stats' core-periphery and factions searches and sna's fragmentation optimum, which run where
     the definition oracle runs.)
   - 26 rows with no golden of their own beside a pick from another oracle: `choose` compared
     the pick with the empty vector that a missing golden reads as, so an empty answer matched
     (glottolog_chibchan is a tree: igraph's empty list of cliques of three hid the missing
     definition and NetworkX goldens of `max_cliques_min3`), and a row declared `differs` was not
     compared at all; verify blocks every such row (`input_unavailable`, golden file absent).
     A row with no golden that is not declared undefined is now always listed (`no_golden`).
   - 3 rows (`st_kl` definition) and 1 (`ergm_terms_stats_directed` on go_slim) were listed or
     answerable already and pass with the fixes above.
   The mutants shards failed with them: they planted faults in rows of the unanswerable list,
   whose clean cell fails by construction (CLEAN judged FALSE on three rows); such rows are now
   left out. And an IN fault on a declared row pinned by digest (more than 4,096 values,
   `verify.pin_is_long`) is drift by design, so it is expected to fail. Unit tests in
   runner/tests/test_replay.py hold all three. Locally, `coverage` over the nine networks: 0
   failing rows outside the list.
2. The r group: every earlier update run was stopped by a runner shutdown signal. The cause is
   sna's weighted load (r_centrality_extra.R) on senate_month: sna::geodist with its negative
   lengths held more than 15 GB within 90 s (measured locally); a run of the six scripts it
   shared a part with was stopped within two minutes (48990503927). It is declared undefined
   there (and on bea_use71 and state_migration, for the zero lengths the definition side is
   already declared for). The group now runs in parts (workflow input `only_scripts`): run
   48991907453 (the six scripts) is taken; run 48990996335 (the other 26 scripts, on branch
   on-small-real-r2, a copy of this branch for the workflow's one-run-per-ref concurrency) is
   taken: 460 goldens, six of them changed beyond tolerance from run 48728709441, which predates
   main's corrections (directed LANS on the network and its transpose; the R inference script
   reading method y as Y-permutation); sna's Y-permutation p-values now agree with the
   definition's on bea_use71 within 0.03. ergm's undirected change statistics on activsg200 are
   declared undefined: one term reaches r_ergm.R's 20 s limit, so the script wrote NaN where the
   protocol, timed otherwise, wrote a value in the same run.
3. Main's new oracles on the real networks: each script main changed was run here on the nine
   networks (60 to 120 s per cell) and every failure declared with its measured reason (negative
   weights for igraph's k shortest paths, NetworkX's voronoi_cells, Floyd-Warshall, local and
   global consistency; disconnected graphs for NetworkX's Euler circuit; several lowest common
   ancestors for dag_lca). Main's definition now enumerates bounded chordless cycles on every
   fixture by filtering every short cycle, which did not end within 120 s on bea_use71 and
   senate_month; the definition now searches induced paths only (equal to the filtered
   enumeration on every older fixture, and to NetworkX's digest on all nine networks; test in
   scripts/tests/test_compact_goldens.py). Their goldens come from update run 48990998757
   (base-1 to base-4, pyigraph, rustworkx, powerlaw, system; branch on-small-real-py), taken for
   the real networks only (the older fixtures' changes in that run are last-digit drift of
   main's goldens). The unbounded chordless cycles of the definition now run on every fixture
   as well (the search ends everywhere), equal to NetworkX's as sets on all 145 files.
   trees_random_networkx_oracle.py ran into the 9000 s script limit in that run (8847 s in the
   run before): NetworkX draws one spanning tree of senate_month in 60 s, and the weighted draws
   there use the votes against (-1) as conductances, which define no distribution (the exact
   "probabilities" fell outside [0, 1]); the four weighted entries are declared undefined on
   negative weights, on both sides.
4. The corroboration pin is raised once, audited: agreement/corroboration_raise.tsv lists every
   uncorroborated row of the nine networks and of the compact entries this branch added, and
   `corroboration.py check` fails when a listed row gains a second source (it leaves the list and
   the pin falls) or when an uncorroborated row of that scope is not listed. Main's pin (after
   n12-sources): 43 entries, 37 without reference, 4020 rows; outside the scope the entries stay
   at 43 and the rows fall to 4004. After main's n13-sources (pin 39 entries, 37 without
   reference, 3998 rows, 20 entries without a named reason): 40, 37, 6435, 21; outside the scope
   39, 37, 3982 and 20. The scope holds 2453 rows of the nine networks and the entry
   gmx_non_backtracking_ones (also the one entry without a named reason it adds); nine rows are
   Infomap's codelength and 22 python-igraph's communities and Voronoi cells, one source so far.
   harness/golden_missing.tsv (golden_audit.py missing) lists the same 1847 rows as the replay's
   unanswerable list, so both fall together.
5. Figures now: `prepare` lists 1847 rows (pin lowered from 3019, then 2077, 1924, 1902 and
   1880): no_golden 1732, no_reference 115, value 0, shape 0. The undeclared refusals that main's
   NETORACLES_UNDECLARED check fails on (verify 49058269820: networkit and graphblas) were found
   all at once by asking each Python tool for every unanswerable cell through the adapter:
   NetworKit's 22 (group degree on the networks with self-loops, the standard closeness on those
   not strongly connected, the strength below) and 33 more, each declared with the tool's own
   message (negative weights refused by python-igraph, rustworkx and scikit-network; zero weights
   read as strengths, lengths 1/0; power iterations that do not converge on glottolog_chibchan
   and go_slim; graphs that are not connected; NetworkX's greedy modularity tie-break on
   activsg200). NetworKit's
   directed strength called a method NetworKit 11 does not have (weightedInDegree): with
   weightedDegreeIn it equals NetworkX's on weighted_dir, real_weights_dir and osm_village, so the
   declaration that hid it is gone. Every value and shape row is explained, fixture by
   fixture, as a convention (a `differs_on` reason reproduced on the network by a rule stated in
   the manifest), a tool's defect (findings F104, which the fuzz lane found first, and F105 to F112, each with a minimal case) or a value
   not uniquely defined (`undefined_on` or `undefined_when`, mostly negative weights: senate_month
   codes votes against as -1). Three oracle corrections came out of it, each equal to the tool
   after the fix: the sna tie matrix in r_descriptive_more.R is built from edge presence, not from
   summed weight (dyad census, Krackhardt dimensions and motif censuses on bea_use71, senate_month
   and state_migration; goldens regenerated locally with sna 2.7.2, the counts are deterministic
   and the verify run checks them against the pinned 2.8); the REM definition's min-triad closure
   leaves out third actors equal to the sender or receiver (rem_transitive_weighted and
   rem_shared_out_weighted_decay, now equal to remstats); the Euler circuit definition walks an
   undirected graph in the order of NetworkX's copy (multi_loops_und, senate_month). Open: the
   no_golden rows (definition scripts above their node caps, mostly) and the no_reference rows
   (main's community sources on the nine networks: Infomap's codelength is taken from update run
   49025553491, partitions within tolerance kept; python-igraph's communities on the nine networks are
   taken from update run 49034062208, 23 goldens; their 22 rows with no other oracle's golden
   moved from no_reference to no_golden).
6. The runner workflow's tools job (`runner emit --tool networkx`, the protocol's 600 s cell
   limit) failed on this branch since the real networks came in. Measured alone on senate_month:
   small-world sigma 623 s (declared undefined there with that reason), SimRank converged 374 s,
   SimRank pairwise 82 s, hierarchy 109 s, effective size 109 s; earlier, the naive greedy
   modularity (over 600 s on activsg200) and the spanning tree check (55 draws at 60 s) were
   declared size skips. No limit is raised. The job then ran into its 60 min job limit (run
   49020290952): the adapter (harness/unit_adapter.py) computed pairs the manifest declares
   undefined, which the unit loop skips on the real small networks (NetworkX's automorphism group
   of activsg200, go_slim and senate_month did not end). The adapter now refuses them with their
   reason (test in runner/tests/test_units.py). Measured locally after the fix, one fixture per
   child, four at once: senate_month 1372 s, osm_village 548 s, activsg200 512 s, go_slim 367 s;
   every written file equals the committed golden (layout stress within its declared 2e-2). The
   55 goldens of such declared pairs, which no script writes again, are removed. The same gap
   on the other paths (verify 49040727801 failed on it: the R protocol wrote ergm's undirected
   change statistics on activsg200, which the script, declared, did not): the R adapter host
   (runner/adapters/host.R) now refuses a declared pair; R's declared_skip reads undefined_when on
   the fixture's tags and direction, as the Python one does (it read undefined_on only: 111 pairs
   of six R tools ran where the Python side skipped them); the 12 R scripts with a loop of their
   own call it; and a batch driver's files of declared pairs (jgrapht, boost, bct, gephi) are
   dropped before they are installed. Tests in runner/tests/test_units.py, one of them the R
   decision against the Python one on every pair. Under the host the shared R loop
   (harness/unit.R) did not load at all: it read `root` from the global environment, which a script
   sourced into the host's own environment does not set (verify 49063223736: homophily, the first
   tool on that loop, stopped with "object 'root' not found"; the runs before stopped earlier, at
   ergm). It now uses the directory the scripts run from, and the host test loads its unit through
   unit.R as the scripts do.
7. Verify 49070888438 (ebe7d6b3a): every group passed except r, and every R tool's protocol output
   through netrankr was the scripts' bytes. Two things are open there:
   - Fixed in the next head: sna's QAP logistic regression on activsg200 (lr_qap, lr_qap_p) took
     177 s alone, measured, against r_inference.R's 300 s per-fit limit, and in this run passed
     the limit and wrote nothing (the unwritten audit failed on its two goldens). It is declared
     with that measurement and the goldens are removed.
   - Open: the protocol step stopped at remstats on senate_month, whose child crossed the runner's
     8192 MB resident limit (runner/config.toml mem_mb), while the script loop ran the same cells
     without a limit on the same machine. Not measured here (remstats is not installed locally).
     The size makes one cell plausible on its own: 2791 events by 16,770 directed dyads is
     375 MB of doubles per statistic, four statistics in some entries, before the copies
     r_rem.R makes of the array. To decide: give the oracles workflow's protocol step an emit
     config of its own with a higher mem_mb (the step checks bytes, not resources, and the
     scripts' run on the same runner bounds the need), or measure the peak per entry and declare
     the ones over the limit (which also drops their goldens from the script loop).
   - Decided: the first. The r group's protocol step now passes emit --mem-mb, the machine's
     memory less 2 GB, read from /proc/meminfo and logged with `free -m` in the step; every other
     use of the protocol keeps 8192 MB. Emit now records each cell's peak resident memory in its
     report (out/emit-<tool>.json, in the r group's artifact) and the step prints every cell at
     or over 1 GB. A cell that still crosses that limit is to be declared a size skip
     (size_limit, size_reason) with its measured peak, in the script and the protocol alike.
     Measured in verify 49086689994 (e377c2499; the runner had 15,982 MB, `free -m`, so the
     limit was 13,934 MB): every R tool through netrankr again wrote the scripts' bytes, and
     remstats on senate_month ran 31 cells at 3,828 to 6,204 MB before rem_inertia_type1 crossed
     the limit at 14,000 MB (sampled at the crossing, so its need is at least that; the script
     loop wrote it without a limit on the same runner). Its typed risk set holds every
     (sender, receiver, type) at every event. Elsewhere that entry peaked at 6,222 MB
     (bea_use71) and 3,094 MB (activsg200). It is now a size skip: remstats' rem_inertia_type1
     has size_limit {nm: 300000} with that measurement as its size_reason (senate_month has
     n * m = 362,830, bea_use71 275,551), its golden on senate_month is removed, and the row
     joins the corroboration raise (definition alone answers it; pin 6436). A size_limit now
     also keeps an oracle off a real small network over it, the same rule in
     harness/common.py size_skip, r_lib/declared.R, the R host, the Python adapter, verify's
     small-tier rows and golden_audit's plan. Not yet measured, because the child stopped at
     the crossing: eight senate_month cells after it in the plan (rem_fit_recency,
     rem_inertia_weighted, rem_recency_dyad_ties, rem_reciprocity_ties,
     rem_shared_out_weighted_decay, rem_transitive_ties, rem_transitive_type1,
     rem_transitive_weighted). rem_transitive_type1 has the same typed risk set and peaked
     4 to 5 percent above rem_inertia_type1 on every other fixture, so it is likely to cross
     too; it is not declared before a measurement says so.
   - Verify 49105757176 (31b2c4422, main 8b9381a76 merged) measured it: rem_transitive_type1
     on senate_month crossed at 13,944 MB (6,470 MB at most elsewhere) and is a size skip too,
     with the same size_limit; its golden is removed and its row joins the raise (pin 6437).
     The child stopped there again, so seven cells of senate_month stay unmeasured
     (rem_fit_recency, rem_inertia_weighted, rem_recency_dyad_ties, rem_reciprocity_ties,
     rem_shared_out_weighted_decay, rem_transitive_ties, rem_transitive_weighted; the script
     loop wrote each). Emit now finishes a fixture's plan in a fresh child after a cell crosses
     the memory limit and fails only then, so the next run measures all of them at once. A
     peak is the child's resident memory while the cell ran, which includes what the R
     process holds from earlier cells (4,704 MB just before rem_inertia_type1 in this run),
     so a cell's own need is smaller than its peak; the limit applies to the child as a whole.
   - The same verify found a time limit leaking in r_ergm.R: the term catalog sets a 20 s
     transient limit per term and never lifted it, and a transient limit holds until the
     top-level call ends, which in a script is its whole loop. Every later cell that sets no
     limit of its own (the Monte Carlo fits ergm_mcmle_*) then ran under 20 s from the last
     term: ergm_mcmle_gwesp on karate was not written by the script loop (the unwritten
     audit failed on it) while the protocol, one cell per call, wrote its golden bytes. The
     limit is now lifted after each term, and a test requires every finite limit an R
     script sets to be lifted (it fails on the old r_ergm.R).
   - Verify 49130980308 (f8279bebf): success, every group. The protocol ran every remstats cell
     of senate_month with the two size skips refused, and wrote the scripts' bytes for all
     1524 files of the tool. The seven cells measured for the first time, as peaks of the child
     (limit 13,934 MB of 15,982 MB): rem_fit_recency 11,863 MB, rem_transitive_weighted 6,133,
     rem_inertia_weighted 5,419, rem_shared_out_weighted_decay 5,419, rem_reciprocity_ties
     5,062, rem_recency_dyad_ties 4,705, rem_transitive_ties 3,991. None crosses, so nothing
     more is declared; rem_fit_recency is the closest, 2,071 MB under the limit. The unwritten
     audit passed: with the time limit lifted, ergm_mcmle_gwesp on karate was written by the
     script loop.
   - Open (follow-up): the two size skips rest on the child's whole resident memory, which
     includes what the R process held from earlier cells (about 4.7 GB before the type-1 cells).
     Each cell's own need is therefore between about 9.2 GB (if nothing held was reused)
     and its measured peak (if all of it was), and neither has been measured in a fresh child;
     the script loop wrote both on the same 16 GB runner without a limit. To settle it: run
     the two cells alone, each in a new R process, and record the peak. If a fresh child stays
     under the limit, the size skips go and the two goldens on senate_month come back.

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
| `rst_edge_freq_nx`, `rst_pair_freq_nx` and their weighted variants | exact (as `rst_edge_freq`, `rst_pair_freq`) | sampled: 2,000 draws of `nx.random_spanning_tree` (`only_on`) | sampled |
| `rst_valid*`, `rst_chi_square` | exact contract or p-value bound | exact contract | contract |

Proposed split. Each oracle gets an optional `precision: {abs, rel}`, which states the precision of
that oracle's own value. It is used in two places only:

- rerun against committed (`oracle_jobs.py entry_rules`): twice the precision instead of twice the
  entry's tolerance;
- oracle against oracle (`agreement.py pair_tol`, which corroboration also uses): when both sides
  declare a precision, twice the looser of the two; when one side is sampled, its tolerance and the
  other's precision; when both are, the entry's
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
