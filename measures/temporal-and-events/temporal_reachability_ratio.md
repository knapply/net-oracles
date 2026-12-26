---
title: "Temporal reachability ratio"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Temporal reachability ratio {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_reachability_ratio`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\(t_0,t_1\)</td><td>the observation window: unless given, from the first start to the last arrival</td></tr><tr><td>\(R(i)\)</td><td>number of nodes other than \(i\) that a time-respecting path from \(i\) reaches in the window</td></tr><tr><td>\(n\)</td><td>number of nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}

The share of ordered pairs of distinct nodes that are joined by a time-respecting path (Holme 2005).

*Definition partly written:* The paper by Holme (2005) could not be read here. The formula is the one the comparison computes and names after it.

<div class="formula-block"><p class="formula-name"><strong>Reachability ratio (Holme 2005)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[f=\frac{1}{n(n-1)}\sum_i R(i)\]</div><p class="formula-where">The mean size of the forward reachable set over its largest possible size. Defined for \(n\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_reachability_ratio">Temporal reachability ratio</a></td><td><code>temporal_reachability_ratio</code></td><td>1</td><td>One number for the network, contacts taking no time and simultaneous contacts allowed to follow each other.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">One node: 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(R(i)=0\) for every node: 0 for \(n\ge2\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without contacts adds 0 above and \(2(n-1)\) ordered pairs below.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Every pair has a contact of its own: 1, whatever the times.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">An undirected contact can be used both ways, a directed one from source to target only.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A contact of a node with itself reaches no other node and changes nothing.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Contacts that start at the same time can follow each other, unless the path rule is strict, which can only lower the share.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [holme2005network](../../references.html#holme2005network) Holme, P. (2005) Network Reachability of Real-World Contact Sequences. *Physical Review E*, 71(4), 046119. doi:10.1103/PhysRevE.71.046119

## Temporal reachability ratio {#temporal_reachability_ratio}

Measure id: `temporal_reachability_ratio`. Original family: Temporal and events.

**Definition.** The share of ordered pairs of distinct nodes joined by a time-respecting path.

<p><strong>What is computed.</strong> One number for the network, contacts taking no time and simultaneous contacts allowed to follow each other.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-temporal_reachability_ratio-tsna">details</a></td><td><code>tPath</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_reachability_ratio</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_reachability_ratio-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [holme2005network](../../references.html#holme2005network)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
