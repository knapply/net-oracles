---
title: "Temporal closeness"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Temporal closeness {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_closeness`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\(t_0,t_1\)</td><td>the observation window: unless given, from the first start to the last arrival</td></tr><tr><td>\(A_{ij}(t)\)</td><td>earliest arrival at \(j\) over time-respecting paths that leave \(i\) at or after \(t\) and arrive by \(t_1\); \(\infty\) if there is none</td></tr><tr><td>\(\lambda_{ij}(t)\)</td><td>latency: how long the first path from \(i\) to \(j\) takes for someone who starts waiting at time \(t\)</td></tr><tr><td>\(\tau_{ij}\)</td><td>average temporal distance from \(i\) to \(j\)</td></tr><tr><td>\(n\)</td><td>number of nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}

How soon a node reaches the others over time: the mean over the other nodes of one over the average temporal distance to them (Pan and Saramaki 2011). A node that is never reached adds 0.

*Definition partly written:* The paper by Pan and Saramaki (2011) could not be read here. The formulas are those the comparison computes, which name its Eq. 1 (average temporal distance) and Eq. 2 (closeness); that the window repeats after its end is taken over in the same way and was not checked against the text.

<div class="formula-block"><p class="formula-name"><strong>Latency from a starting time</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\lambda_{ij}(t)=\begin{cases}A_{ij}(t)-t&amp;A_{ij}(t)&lt;\infty\\ A_{ij}(t_0)+(t_1-t_0)-t&amp;\text{otherwise}\end{cases}\]</div><p class="formula-where">After the last departure that still reaches \(j\), the first path of the next period is taken, as if the window repeated. If no path reaches \(j\) at all, \(\lambda_{ij}=\infty\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Average temporal distance (Pan and Saramaki 2011)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\tau_{ij}=\frac1{t_1-t_0}\int_{t_0}^{t_1}\lambda_{ij}(t)\,dt\]</div><p class="formula-where">\(\lambda_{ij}(t)+t\) changes only at the departure times of \(i\), so the integral is a finite sum: on a piece \((x,y]\) between two such times it is \((y-x)\bigl(A-\tfrac{x+y}2\bigr)\) with \(A=\lambda_{ij}(t)+t\). Defined for \(t_1&gt;t_0\); \(\tau_{ii}=0\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Temporal closeness (Pan and Saramaki 2011)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[C_i=\frac1{n-1}\sum_{j\ne i}\frac1{\tau_{ij}}\qquad\Bigl(\tfrac1\infty=0\Bigr)\]</div><p class="formula-where">Defined for \(n\ge2\) and \(t_1&gt;t_0\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_closeness">Temporal closeness</a></td><td><code>temporal_closeness</code></td><td>1</td><td>The formula above under three path rules: contacts take no time and may follow each other at the same time; each contact starts after the one before it has ended (strict, contacts take their duration); and the wait at a node is at most a given length, in a given window.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">One node: the sum is empty and \(n-1=0\), so 0/0: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No contact: the default window has no length, \(t_1-t_0=0\): not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without contacts has \(\tau_{ij}=\infty\) to all others: 0, where the window has a length.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">\(\tau_{ij}=\infty\) adds 0 to the sum; \(n-1\) stays.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">An undirected contact can be used both ways, a directed one from source to target only.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A contact of a node with itself is on no path between two nodes and changes nothing, except that its times count towards the default window.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Contacts that start at the same time can follow each other (a wait of 0) unless the path rule is strict. A strict rule gives larger distances.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [pan2011path](../../references.html#pan2011path) Pan, R.K.; Saramäki, J. (2011) Path lengths, correlations, and centrality in temporal networks. *Physical Review E*, 84(1), 016105. doi:10.1103/PhysRevE.84.016105

## Temporal closeness {#temporal_closeness}

**One source on some networks:** `temporal_closeness` on 32 of 41, `temporal_closeness_max_wait` on 32 of 41, `temporal_closeness_pan_saramaki` on 32 of 41.

Measure id: `temporal_closeness`. Original family: Temporal and events.

**Definition.** Mean over the other nodes of one over the average temporal distance to them.

<p><strong>What is computed.</strong> The formula above under three path rules: contacts take no time and may follow each other at the same time; each contact starts after the one before it has ended (strict, contacts take their duration); and the wait at a node is at most a given length, in a given window.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-temporal_closeness-tsna">details</a></td><td><code>tPath</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_closeness</code></li>
<li>reticula (a second source, not a surveyed tool): <code>temporal_closeness_max_wait</code>, <code>temporal_closeness_pan_saramaki</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_closeness-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 32 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement. On empty, pair and single\_node it gives no value, as the source it is compared with, which says nothing of the values it gives.

**References:** [pan2011path](../../references.html#pan2011path)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
