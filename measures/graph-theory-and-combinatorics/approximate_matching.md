---
title: "Approximate and b-matching"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Approximate and b-matching {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Matching. Concept id: `approximate_matching`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(b(v)\)</td><td>capacity of node \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Defined from the textbook notions without a cited primary source; which approximation and which \\(b\\) a tool uses is said at its entry.

<div class="formula-block"><p class="formula-name"><strong>\(b\)-matching</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[F\subseteq E:\ \deg_F(v)\le b(v)\ \ \forall v\]</div><p class="formula-where">A matching is the case \(b\equiv1\). A maximal matching is a 2-approximation of a maximum matching in size; greedy weighted matching gives a 2-approximation in weight.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#matching_approx">Approximate and b-matching</a></td><td><code>matching_approx</code></td><td>3</td><td>Matchings by a greedy rule or by growing paths, which have at least half of the largest weight, and \(b\)-matchings, the largest and the approximate ones.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Empty matching.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop uses its node twice; conventions vary.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Many matchings of the same size or weight.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## Approximate and b-matching {#matching_approx}

**Not established for every form.** `bmatching_cardinality`, `bmatching_weight`: no tool returns this value: the tools give parts of it, and a script written here computes the rest. `gt_match_greedy`: the answer follows JGraphT's own order or tie rule, which the reference restates.

Measure id: `matching_approx`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Matchings by a greedy rule or by growing paths, which have at least half of the largest weight, and \(b\)-matchings, the largest and the approximate ones.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-matching_approx-networkx">details</a> Before comparing, our script takes a step (<code>bmatching_cardinality</code>): the number of edges of the network subtracted. NetworkX itself returns a matching of a larger network (Tutte's gadget) our script builds, which has that many more edges. Before comparing, our script takes a step (<code>bmatching_weight</code>): the total weight of the edges subtracted. NetworkX itself returns a matching of a larger network (Tutte's gadget) our script builds, heavier by that weight.</td><td></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>BMatcher; BSuitorMatcher; DynamicBSuitorMatcher; PathGrowingMatcher; SuitorMatcher</code></td><td>API listing</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-matching_approx-jgrapht">details</a></td><td><code>PathGrowingWeightedMatching</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 5 (entries of the manifest, by tool)</summary>
<ul>
<li>JGraphT: <code>gt_match_greedy</code>, <code>gt_match_valid</code></li>
<li>NetworKit: <code>bmatching_greedy_bsuitor</code></li>
<li>NetworkX: <code>bmatching_cardinality</code>, <code>bmatching_weight</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-matching_approx-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-matching_approx-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> JGraphT 1.5.2 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 33 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
