---
title: "Burstiness and memory of event times"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Burstiness and memory of event times {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_burstiness`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\(t_1\le t_2\le\dots\le t_k\)</td><td>the start times of the contacts of a node or of a pair, in order: its events</td></tr><tr><td>\(\tau_i=t_{i+1}-t_i\)</td><td>the \(i\)-th of the \(k-1\) times between events</td></tr><tr><td>\(m_\tau,\ \sigma_\tau\)</td><td>mean and standard deviation (divisor: the number of values) of the times between events</td></tr><tr><td>\(m_1,\sigma_1;\ m_2,\sigma_2\)</td><td>the same for \(\tau_1,\dots,\tau_{k-2}\) and for \(\tau_2,\dots,\tau_{k-1}\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Burstiness says whether the events of a node or a pair come evenly or in bursts, from the mean and the standard deviation of the times between them. Memory is the correlation of each such time with the next (Goh and Barabasi 2008).

*Definition partly written:* The paper by Goh and Barabasi (2008) could not be read here. The formulas are those the comparison computes, which name its Eqs. 1 and 4; that a single time between events gives no burstiness is the comparison's own rule.

<div class="formula-block"><p class="formula-name"><strong>Burstiness (Goh and Barabasi 2008)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[B=\frac{\sigma_\tau-m_\tau}{\sigma_\tau+m_\tau}\]</div><p class="formula-where">From \(-1\) (all times between events equal and not 0) towards 1. Used for at least two times between events, with \(\sigma_\tau+m_\tau&gt;0\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Memory coefficient (Goh and Barabasi 2008)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[M=\frac1{k-2}\sum_{i=1}^{k-2}\frac{(\tau_i-m_1)(\tau_{i+1}-m_2)}{\sigma_1\sigma_2}\]</div><p class="formula-where">Pearson's correlation of consecutive times between events. Defined for \(\sigma_1&gt;0\) and \(\sigma_2&gt;0\), which needs at least three of them.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_burstiness">Burstiness and memory</a></td><td><code>temporal_burstiness</code></td><td>1</td><td>\((k,B,M)\) for every node, from all its contacts or from those it sends, or for every pair of nodes that has a contact.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No events: \(k=0\), and neither \(B\) nor \(M\) is defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">\(k=0\) for that node, with no \(B\) and no \(M\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Events at the same time have a time of 0 between them. If all are 0, \(\sigma_\tau+m_\tau=0\) and \(B\) is 0/0: not defined. If all are equal and positive, \(B=-1\) and \(M\) is 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A contact of a node with itself is one event of that node, not two.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed contacts can be counted for both ends, or for the source only; a directed pair is ordered.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Every contact is an event of its own.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [goh2008burstiness](../../references.html#goh2008burstiness) Goh, K.I.; Barabási, A.L. (2008) Burstiness and memory in complex systems. *EPL (Europhysics Letters)*, 81(4), 48002. doi:10.1209/0295-5075/81/48002

## Burstiness and memory {#temporal_burstiness}

**One source on some networks:** `temporal_burstiness_nodes` on 30 of 41, `temporal_burstiness_nodes_out` on 14 of 17, `temporal_burstiness_pairs` on 30 of 41.

Measure id: `temporal_burstiness`. Original family: Temporal and events.

Name: Burstiness and memory of event times.

**Definition.** The number of events, the burstiness and the memory coefficient, per node or per pair.

<p><strong>What is computed.</strong> \((k,B,M)\) for every node, from all its contacts or from those it sends, or for every pair of nodes that has a contact.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-temporal_burstiness-tsna">details</a></td><td><code>tDegree; as.data.frame.networkDynamic</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_burstiness_nodes</code>, <code>temporal_burstiness_nodes_out</code>, <code>temporal_burstiness_pairs</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_burstiness-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**References:** [goh2008burstiness](../../references.html#goh2008burstiness)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
