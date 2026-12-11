# Proposals awaiting a decision

Changes to how agreement is counted that need a decision first. Each one
gives the change, the case for it and the case against it.

## Narrow the approximation [[shared]] lineage to the scripts that call NetworkX

**Change.** In `lineage.toml`, the `[[shared]]` line for area `approximation`
counts every definition entry (`entries = "*"`) as NetworkX lineage. The
proposal lists the entries by name instead, leaving out the five `_valid`
entries: `ap_clique_removal_valid`, `ap_nx_ramsey_valid`,
`ap_nx_random_valid`, `ap_nx_anneal_valid` and `ap_tw_min_degree_valid`.

**For.** The line exists because `approximation_definition_oracle.py` reruns
NetworkX's procedures for some entries (for example
`apx.local_node_connectivity` in `ap_node_connectivity`). The five `_valid`
measures do not import or call NetworkX. They return the results the
published guarantees require: all checks pass, or `-1` where the input has no
answer. `ap_nx_anneal_valid` also runs its own connectivity search over the
edges. Counting them as NetworkX overstates the shared lineage. The rule
that `[[shared]]` lines are reviewed per entry where the script mixes both
kinds is already followed for `centrality_extra` (`entries =
["cx_cfb_approx"]`).

**Against.** These definition values are constants. They state what the
guarantee requires and recompute nothing from the candidate's output. The
property checks themselves run in the NetworkX oracle and in the candidate.
Counting a constant as a second source corroborates the claim "the output
is valid" only through the NetworkX side's checks. A reader could fairly say
that one implementation of the checks is checking itself. If the change is
made, these entries would be counted as corroborated. A stricter option is
to give the `_valid` entries an independent check script, one that re-checks
the candidate's sets and tours from the raw edges without NetworkX, and
count that as the definition side.

**Effect.** Up to 5 entries move from uncorroborated to corroborated. The
pin in `corroboration_pin.toml` would be lowered by the same amount.

## Bound entries

Entries compared by `compare: le` or `compare: ge` are never value-checked
by `scripts/corroboration.py`, so a second source on them does not change
the counts. A guarantee check (a value on the right side of a proven bound)
is the strongest evidence available for an approximation. Counting a row
where every side holds the bound as corroborated would credit that work.
The case against: a bound row says the value is acceptable, not that it is
the same value, and the counts currently mean "same value from independent
code".
