# N11a second sources: state and resume note

Branch n11a-second-sources. Every N11a entry (rem_* and temporal_*) now has a
second source on at least some fixtures; none is uncorroborated.

## Second sources added

- remstats (harness/oracles/r_rem.R): typed statistics (inertia.1,
  transitive.1), weighted statistics, binary decay, tied event streams
  (one row per time point), and rem_fit_ties through remstimate.
- tsna/networkDynamic (harness/oracles/r_temporal.R): earliest arrival
  (plain, _in, delay, traversal 1, strict), latest departure, fastest, reach
  in/out, reachability ratio, activity slices and sliding/tumbling windows.
  Spells are [s, s + step] because tsna only traverses an edge while its
  spell covers the whole step.
- Known-answer families: temporal_contacts (cycle7_dir), temporal_star
  (star8), rem_two_triangles (two_triangles_isolate), rem_single_event
  (pair). Every plant is caught (scripts/corroboration.py check).

## Disagreements, explained

- F092: remstats leaves the first time point out of the recency history
  when events are simultaneous (rem_recency_dyad_ties, differs_on).
- F093: remstimate's tie likelihood uses one normalizer per time point
  (rem_fit_ties, differs_on; gradients measured).

## Remaining gaps

- Product-rule triads, reciprocal recency, and the temporal max_wait,
  duration, window and shortest rules have only the families as a second
  source: no other tool offers them.
- Fits without an MLE, and empty/single_node rows (vacuous on both sides),
  stay split by design.

## Runs

- 48789087007 and 48797496105: update runs, tsna and remstats goldens
  accepted.
- 48805814025: update run for the strict earliest-arrival tsna goldens.
  If its goldens are not committed yet, take harness/golden/tsna/* and
  .hashes/r_temporal.R.json from its oracles-r artifact, then rerun
  scripts/corroboration.py count and check and lower the pin.
