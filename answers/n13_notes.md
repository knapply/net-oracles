# N13: second sources and named reasons

Branch `n13-sources`, cut from main at 72cca8db2 (pin 43 / 37 / 4020). Goal: lower the
corroboration pin (`agreement/corroboration_pin.toml`) further, and give every entry that can
never have a second source a named, checked reason.

## State

| | uncorroborated entries | no-reference entries | uncorroborated rows | without a named reason |
|---|---|---|---|---|
| start (72cca8db2) | 43 | 37 | 4020 | (not counted) |
| named reasons | 43 | 37 | 4020 | 30 |
| weighted load | 42 | 37 | 4017 | 29 |
| undefined, heuristic | 42 | 37 | 4017 | 23 |
| current-flow partition | 41 | 37 | 4017 | 22 |

## What was done

1. **ergm's exact enumeration** (`harness/oracles/r_ergm.R`, `exact_fit`). Where ergm's MCMC
   fit gives no estimate on the small `ergm_fit_exact5/6/7` subgraphs, the ergm side's value is
   the exact maximum likelihood estimate from ergm's own enumeration: `ergm.allstats` tallies
   every network on the subgraph's dyads with ergm's statistics, `summary()` gives the observed
   statistics (or those of each completion of the missing dyads, summed out), and BFGS then Newton
   steps maximize the exact log-likelihood to a score below 1e-10 (10 significant digits written).
   The independent part is ergm's term statistics (`ttriple`, directed `gwesp`, stars, triangles);
   the likelihood is concave (strictly, at a finite maximum), so the optimizer does not choose the
   answer. The manifest key `exact_on` (harness/check_manifest.py: the fixtures must be ones the
   side runs on, and the call must say what the exact method is) names the fixtures: 19 rows of 10
   entries that had only the definition oracle. The numerical core was checked here against the
   definition oracle's tallies (real_weights_dir, gwesp and the missing-data stars: equal to
   1e-13); ergm itself needs R >= 4.4, so the goldens come from an update run (below).
2. **Reproducibility rule for ergm's Monte Carlo fits.** The verify of 12 December failed because
   the protocol's emit of `ergm_mcmle_gwesp` on karate differed from the script's in the 17th
   significant digit (byte 25 of line 2: the chains repeat with the seed, the fit's last binary
   digits do not). ergm's MCMC estimates (`ergm_fit` other than MPLE, `ergm_mcmle`) are now
   written to 12 significant digits (`mc_digits`); their Monte Carlo error is about 1e-2.
3. **Named reasons** (`agreement/no_second_source.toml`, `scripts/corroboration.py`). Kinds:
   `contract` (16: checks of the candidate's own output), `refusal` (3: `gen_invalid`,
   `implicit_invalid`, `io_invalid`), `bound` (31 no-reference entries, every side compared le or
   ge), `undefined` (3 ergm term pages that run on no fixture), `heuristic` (3 no-reference
   entries: a heuristic's arbitrary choice made by a declared tie rule on every fixture). `check`
   fails on a reason left on an entry that gained a source, an unknown kind, a reason under 12
   words, a `bound` with a side compared by value, and `undefined`/`heuristic` on an entry with a
   value-checked row. The new pinned count `unexplained_entries` (uncorroborated and no-reference
   entries without a reason) must reach zero at the lock. Tests in
   scripts/tests/test_corroboration.py; the corroboration workflow plants a dropped reason and
   must catch it ("unexplained_entries rose to").
4. **Weighted load** (`cx_load_weighted`): the definition oracle of `cx_load_weighted_definition`
   is read as a convention check on real_weights_dir, real_weights_und and uniform_weights.
   NetworkX's `_node_betweenness` (BSD source) stops at the source in a predecessor list, so the
   predecessors listed after it get no share; that fires only when the source is one of two or
   more tied predecessors. Counted on every weighted fixture: 0 times on those three, 50, 2, 10
   and 44 (source, node) pairs on les_miserables, twomode_weighted, weighted_dir, weighted_und,
   which are exactly the fixtures where the two differ.
5. **Current-flow partition** (`nx_edge_current_flow_partition`): NetworkX's tie rule was declared
   on every `symmetric_nodes` fixture, which hid the three known answers of
   `current_flow_partition_forced`. It is now declared by name on the other symmetric fixtures; on
   empty, pair and two_triangles_isolate the components give the three sets, no tie is consulted,
   and NetworkX agrees with the known answers.

## Findings

None (F100 still free).

## Leads checked and set aside

- `latent_posterior_d1`, `latent_posterior_d2` through latentnet: the exact posterior exists only
  on `pair` (two nodes), and latentnet needs at least three nodes (latent_space.yaml records it).
  No second source on that input.
- `gen_triangular_lattice` through python-igraph: `Triangular_Lattice` builds rectangular shapes
  only; NetworkX's lattices with an odd number of columns are trimmed, and on (1, 1), (2, 1),
  (3, 3), (4, 5) no igraph shape is isomorphic (checked for dimensions up to 7 x 7).
- `nxo_prominent_group_options`: NetworKit has only approximate group betweenness; no other tool
  has an exact group betweenness search.
- `steiner_kou_weighted`: no second Kou implementation (igraph's Dreyfus-Wagner is an exact
  Steiner tree, another measure).

## Remaining without a source or a reason

See `python3 scripts/corroboration.py count` and summary.json `no_second_source.unexplained`.
