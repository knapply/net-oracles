---
title: "Inter-event times"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Inter-event times {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_inter_event`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\(t_1\le t_2\le\dots\le t_k\)</td><td>the start times of the contacts of a node or of a pair, in order: its events</td></tr><tr><td>\(\tau_i=t_{i+1}-t_i\)</td><td>the \(i\)-th of the \(k-1\) times between events</td></tr></tbody></table></div>

## Definition {#concept-definition}

The times between consecutive events of a node, an event being the start of one of its contacts.

*Definition partly written:* The paper by Goh and Barabasi (2008), which the comparison follows for these times, could not be read here.

<div class="formula-block"><p class="formula-name"><strong>Inter-event times</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\tau_i=t_{i+1}-t_i,\qquad i=1,\dots,k-1\]</div><p class="formula-where">Only the starts of the contacts count, not their ends. Defined for \(k\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_inter_event">Inter-event times</a></td><td><code>temporal_inter_event</code></td><td>1</td><td>A list (node, time) by node and then in order of time, every contact counted for both of its ends.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No events: an empty list.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without contacts, or with one, is not in the list.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Two events at the same time have a time of 0 between them, which is listed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A contact of a node with itself is one event of that node, not two.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Every contact is an event of its own.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [goh2008burstiness](../../references.html#goh2008burstiness) Goh, K.I.; Barabási, A.L. (2008) Burstiness and memory in complex systems. *EPL (Europhysics Letters)*, 81(4), 48002. doi:10.1209/0295-5075/81/48002

## Inter-event times {#temporal_inter_event}

**One source on some networks:** `temporal_inter_event_nodes` on 30 of 41.

Measure id: `temporal_inter_event`. Original family: Temporal and events.

**Definition.** The times between the starts of consecutive contacts of each node.

<p><strong>What is computed.</strong> A list (node, time) by node and then in order of time, every contact counted for both of its ends.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-temporal_inter_event-tsna">details</a></td><td><code>tDegree</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_inter_event_nodes</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_inter_event-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 32 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**References:** [goh2008burstiness](../../references.html#goh2008burstiness)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
