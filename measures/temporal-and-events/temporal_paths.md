---
title: "Temporal paths"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Temporal paths {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_paths`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,t)\)</td><td>a contact: an edge from source \(u\) to target \(v\) (or between \(u\) and \(v\) if undirected) active at time \(t\)</td></tr><tr><td>\(t_0,t_1\)</td><td>start and end of the observation window; only contacts with \(t_0\le t\le t_1\) are used</td></tr><tr><td>\(A(s,v)\)</td><td>earliest arrival time at \(v\) over time-respecting paths from \(s\); \(\infty\) if there is none</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Time-respecting path and earliest arrival (Kempe et al. 2002; Holme and Saramaki 2012)</strong> <span class="applies">applies to: any, directed, undirected</span></p><div class="formula">\[A(s,v)=\min\Bigl\{t_k:\ (s{=}v_0,v_1,t_1),\dots,(v_{k-1},v_k{=}v,t_k)\text{ contacts},\ t_0\le t_1\le\dots\le t_k\le t_1^{\mathrm{end}}\Bigr\},\qquad A(s,s)=t_0\]</div><p class="formula-where">A path may wait at a node and may use several contacts with the same time (traversal time 0, non-strict ordering \(t_i\le t_{i+1}\)). \(t_1^{\mathrm{end}}\) is the end of the window. Unreachable nodes have \(A=\infty\). Strict ordering \(t_i&lt;t_{i+1}\) would give a different value on simultaneous contacts.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_paths">Temporal paths</a></td><td><code>temporal_paths</code></td><td>1</td><td>Earliest-arrival time from a source to every node (as arrival time, i.e. the start plus the elapsed time); other criteria (latest departure, fastest, shortest) change the minimized quantity and are not covered.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(A(s,s)=t_0\) and no other node exists.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No contacts: \(A(s,v)=\infty\) for every \(v\ne s\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without contacts is never reached: \(A=\infty\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">If no time-respecting path along source to target exists, \(A=\infty\); reachability is not symmetric.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">For undirected contacts both orientations are usable; for directed contacts only source to target.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Contacts with equal times can be chained when the ordering is non-strict, as in the formula above.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Repeated contacts only add candidate times; the minimum in \(A\) is unchanged by duplicates of the same time.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>tsna / networkDynamic</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [kempe2002connectivity](../../references.html#kempe2002connectivity) Kempe, D.; Kleinberg, J.; Kumar, A. (2002) Connectivity and Inference Problems for Temporal Networks. *Journal of Computer and System Sciences*, 64(4), 820–842. doi:10.1006/jcss.2002.1829
- [holme2012temporal](../../references.html#holme2012temporal) Holme, P.; Saramäki, J. (2012) Temporal Networks. *Physics Reports*, 519(3), 97–125. doi:10.1016/j.physrep.2012.03.001

## Temporal paths {#temporal_paths}

**One source on some networks:** `temporal_earliest_arrival_duration` on 2 of 37, `temporal_earliest_arrival_max_wait` on 2 of 37, `temporal_fastest` on 36 of 37, `temporal_fastest_duration_strict` on 30 of 37, `temporal_fastest_in` on 36 of 37, `temporal_fastest_max_wait` on 30 of 37, `temporal_latest_departure` on 36 of 37, `temporal_latest_departure_duration_strict` on 30 of 37, `temporal_latest_departure_max_wait` on 30 of 37, `temporal_latest_departure_out` on 36 of 37, `temporal_shortest` on 2 of 37, `temporal_shortest_in` on 2 of 37, `temporal_shortest_max_wait` on 2 of 37, `temporal_shortest_window` on 2 of 37.

Measure id: `temporal_paths`. Original family: Temporal and events.

<p><strong>Definition.</strong> Earliest-arrival time from a source to every node (as arrival time, i.e. the start plus the elapsed time); other criteria (latest departure, fastest, shortest) change the minimized quantity and are not covered.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: tPath searching backwards misses every path that makes two contacts at the same instant (F433). <a href="#why-temporal_paths-tsna">details</a> Before comparing, our script takes a step (<code>temporal_earliest_arrival_strict</code>): half a time step subtracted. tsna / networkDynamic itself returns times on a clock of half steps, with which our script makes each contact take time. Before comparing, our script takes a step (<code>temporal_latest_departure</code>, <code>temporal_latest_departure_out</code>): subtracted from the first time plus the last. tsna / networkDynamic itself returns the earliest arrival with the time read backwards.</td><td><code>tPath</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 22 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_earliest_arrival</code>, <code>temporal_earliest_arrival_delay</code>, <code>temporal_earliest_arrival_in</code>, <code>temporal_earliest_arrival_instantaneous</code>, <code>temporal_earliest_arrival_instantaneous_traversal1</code>, <code>temporal_earliest_arrival_strict</code>, <code>temporal_fastest</code>, <code>temporal_fastest_in</code>, <code>temporal_latest_departure</code>, <code>temporal_latest_departure_out</code></li>
<li>reticula (a second source, not a surveyed tool): <code>temporal_earliest_arrival_duration</code>, <code>temporal_earliest_arrival_max_wait</code>, <code>temporal_earliest_arrival_window</code>, <code>temporal_fastest_duration_strict</code>, <code>temporal_fastest_max_wait</code>, <code>temporal_latest_departure_duration_strict</code>, <code>temporal_latest_departure_max_wait</code>, <code>temporal_shortest</code>, <code>temporal_shortest_in</code>, <code>temporal_shortest_max_wait</code>, <code>temporal_shortest_strict</code>, <code>temporal_shortest_window</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_paths-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> tsna / networkDynamic gives a wrong result on some inputs. tPath searching backwards misses every path that makes two contacts at the same instant (F433). Each finding has a program that shows it, with what it prints and the versions it was run on. tsna / networkDynamic 0.3.6 was run for the comparisons. Of 222 comparisons with the reference value 222 agree and 0 differ. The networks compared do not meet the defect. Findings: [F433](../../findings.html#f433).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>temporal_earliest_arrival_instantaneous</code></td><td>tsna / networkDynamic</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>start + tPath(nd, v, 'fwd', 'earliest.arrive', start, end, graph.step.time = 0)$tdist for every v</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/temporal.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/temporal.yaml); [harness/golden/tsna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/tsna/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>temporal_earliest_arrival_instantaneous</code></td><td>tsna / networkDynamic</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_temporal.R">r_temporal.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/tsna/karate/temporal_earliest_arrival_instantaneous.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f433">F433</a></td><td>tsna / networkDynamic</td><td>defect</td><td>tPath searching backwards misses every path that makes two contacts at the same instant</td></tr></tbody></table></div>

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
