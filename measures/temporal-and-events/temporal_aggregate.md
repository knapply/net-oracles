---
title: "Aggregated temporal network"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Aggregated temporal network {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_aggregate`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\(\mathcal C_{uv}\)</td><td>the contacts of the pair: from \(u\) to \(v\), or between them when undirected; with a window, only those active in it</td></tr><tr><td>\([a,b)\)</td><td>the window, if one is given</td></tr></tbody></table></div>

## Definition {#concept-definition}

The static network that a temporal one adds up to: for every pair of nodes the number of its contacts, their total duration, the first start and the last end.

*Definition partly written:* No original source is named: the sums are those the comparison states. The review by Holme and Saramaki (2012) is cited for the notion of a temporal network.

<div class="formula-block"><p class="formula-name"><strong>Whole range</strong> <span class="applies">applies to: any</span></p><div class="formula">\[c_{uv}=|\mathcal C_{uv}|,\quad D_{uv}=\sum_{\mathcal C_{uv}}(e-s),\quad \min_{\mathcal C_{uv}}s,\quad \max_{\mathcal C_{uv}}e\]</div><p class="formula-where">One row for each pair with a contact.</p></div>

<div class="formula-block"><p class="formula-name"><strong>In a window</strong> <span class="applies">applies to: any</span></p><div class="formula">\[D_{uv}=\sum_{\mathcal C_{uv}}\max\bigl(0,\ \min(e,b)-\max(s,a)\bigr)\]</div><p class="formula-where">Only the durations are cut to the window. The first start and the last end are those of the whole contacts and can lie outside it.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_aggregate">Aggregated temporal network</a></td><td><code>temporal_aggregate</code></td><td>1</td><td>A table (from, to, count, total duration, first start, last end) over the whole range, or over the contacts active in \([1,4)\). An undirected pair is written as the first of the contacts counted names it.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No pair has a contact: an empty table.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Several contacts of one pair are what the counts and sums add up.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The contacts of a node with itself are a pair of their own.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed: \((u,v)\) and \((v,u)\) are two pairs. Undirected: they are one.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without contacts is in no row.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [holme2012temporal](../../references.html#holme2012temporal) Holme, P.; Saramäki, J. (2012) Temporal Networks. *Physics Reports*, 519(3), 97–125. doi:10.1016/j.physrep.2012.03.001

## Aggregated temporal network {#temporal_aggregate}

**One source on some networks:** `temporal_aggregate` on 30 of 41, `temporal_aggregate_window` on 30 of 41.

Measure id: `temporal_aggregate`. Original family: Temporal and events.

**Definition.** Per pair of nodes the number of contacts, their total duration, the first start and the last end.

<p><strong>What is computed.</strong> A table (from, to, count, total duration, first start, last end) over the whole range, or over the contacts active in \([1,4)\). An undirected pair is written as the first of the contacts counted names it.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-temporal_aggregate-tsna">details</a></td><td><code>as.data.frame.networkDynamic; edgeDuration</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_aggregate</code>, <code>temporal_aggregate_window</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_aggregate-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 33 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**References:** [holme2012temporal](../../references.html#holme2012temporal)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
