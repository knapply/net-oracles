---
title: "Outerplanarity"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Outerplanarity {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Planarity. Concept id: `outerplanarity`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>the network without directions, parallel edges and loops</td></tr><tr><td>\(G+z\)</td><td>\(G\) with one more node \(z\) joined to every node of \(G\)</td></tr><tr><td>\(K_4,\ K_{2,3}\)</td><td>the complete graph on four nodes; the complete bipartite graph on two and three nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}

Whether a network can be drawn in the plane without crossings and with every node on the outer face (Chartrand and Harary 1967).

*Definition partly written:* The paper by Chartrand and Harary (1967) could not be read here. Both characterisations are those the comparison uses and names after it; it computes the first with two planarity tests that share no code.

<div class="formula-block"><p class="formula-name"><strong>By one more node</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[G\ \text{outerplanar}\iff G+z\ \text{planar}\]</div><p class="formula-where">The new node can be put in the outer face exactly when every node lies on it.</p></div>

<div class="formula-block"><p class="formula-name"><strong>By forbidden parts (Chartrand and Harary 1967)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[G\ \text{outerplanar}\iff G\ \text{contains no subdivision of}\ K_4\ \text{or}\ K_{2,3}\]</div><p class="formula-where">A part of \(G\) of that kind is a certificate that it is not outerplanar, and can be checked without a planarity test.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#is_outerplanar">Outerplanarity test</a></td><td><code>is_outerplanar</code></td><td>1</td><td>Yes or no; and, where the answer is no, whether the edges given as a certificate are exactly a subdivision of \(K_4\) or \(K_{2,3}\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Three nodes or fewer: outerplanar, since both forbidden parts have at least four.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Outerplanar.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Outerplanar exactly when every component is.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops play no part.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges play no part.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directions play no part.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(K_4\) is planar and not outerplanar; \(K_n\) is not for any \(n\ge4\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">Outerplanar, as every tree.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [chartrand1967planar](../../references.html#chartrand1967planar) Chartrand, G.; Harary, F. (1967) Planar Permutation Graphs. *Annales de l'Institut Henri Poincaré B, Probabilités et Statistiques*, 3(4), 433–438.

## Outerplanarity test {#is_outerplanar}

**Not established for every form.** `pl_outerplanar_valid`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `pl_outerplanar` on 28 of 41.

Measure id: `is_outerplanar`. Original family: Graph theory and combinatorics.

**Definition.** Whether every node can lie on the outer face of a drawing without crossings.

<p><strong>What is computed.</strong> Yes or no; and, where the answer is no, whether the edges given as a certificate are exactly a subdivision of \(K_4\) or \(K_{2,3}\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-is_outerplanar-networkx">details</a></td><td><code>is_planar</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>pl_outerplanar</code>, <code>pl_outerplanar_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-is_outerplanar-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement. On cut\_node\_multi, cycle7\_dir, empty, pair, path10, real\_small\_glottolog\_chibchan and 6 more it gives no value, as the source it is compared with, which says nothing of the values it gives. It agrees on complete5\_dir, complete6, davis\_twomode, florentine, gnp\_dir\_dense, gnp\_dir\_sparse and 23 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**References:** [chartrand1967planar](../../references.html#chartrand1967planar)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
