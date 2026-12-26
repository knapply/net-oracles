---
title: "KL-connected subgraph"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# KL-connected subgraph {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Robustness and percolation. Concept id: `kl_connected_subgraph`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(k\)</td><td>largest length of a path that counts</td></tr><tr><td>\(l\)</td><td>number of paths asked for</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Locally (k, l)-connected graph</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\forall\,uv\in E:\ \text{there are } l \text{ edge-disjoint paths of length at most } k \text{ from } u \text{ to } v\]</div><p class="formula-where">The edge itself is one of the paths (Chung and Lu 2004).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Maximum locally (k, l)-connected subgraph</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[H^{*}=\bigcup\{H\subseteq G:\ H\text{ is locally }(k,l)\text{-connected}\}\]</div><p class="formula-where">The union of two such subgraphs is again one, so the largest exists and is unique. It is found by taking away edges that fail until none does.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_kl">Kl</a></td><td><code>st_kl</code></td><td>1</td><td>The edges of \(H^{*}\), for \(k=2\) and \(l=2,3\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No edge to keep: the empty subgraph.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">With \(k=2\) every edge of a complete graph has \(n-2\) paths of length 2 and itself, so all edges stay when \(n\ge l+1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The node set splits into two classes with edges only between classes (periodic structure; two-mode data)."><strong>Bipartite or two-mode graph</strong></td><td class="def">With \(k=2\) no edge has a path of length 2 beside it, so nothing stays when \(l\ge2\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">With \(l=1\) every edge stays.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Bipartite or two-mode graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [chung2004small](../../references.html#chung2004small) Chung, F.; Lu, L. (2004) The Small World Phenomenon in Hybrid Power Law Graphs. *Complex Networks*, 650, 89–104.

## Kl {#st_kl}

**One source on some networks:** `st_kl` on 29 of 41.

Measure id: `st_kl`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The edges of \(H^{*}\), for \(k=2\) and \(l=2,3\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: kl_connected_subgraph ignores the path length bound k it documents (F097). <a href="#why-st_kl-networkx">details</a></td><td><code>kl_connected_subgraph</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_kl</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_kl-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. kl\_connected\_subgraph ignores the path length bound k it documents (F097). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 35 comparisons with the reference value 10 agree and 25 differ. Findings: [F097](../../findings.html#f097). **State by the comparisons alone** (checked, differs by convention): kl\_connected\_subgraph documents paths of length at most k but counts paths of any length, found in the whole network (F097), so it keeps edges whose ends have no short second path. Under that rule the reference value is NetworkX's. NetworkX 3.7 was run. Of 35 comparisons with the reference value 10 agree and 25 differ, on cut\_node\_multi, davis\_twomode, florentine, gnp\_dir\_sparse, gnp\_und\_sparse, karate and 19 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_kl</code></td><td>NetworkX</td><td>any</td><td>differs</td><td></td><td>direction</td><td>abs 0, rel 0</td><td><code>per edge: 1 if kept by nx.kl_connected_subgraph(G_sorted, 2, l), l = 2, 3</code></td><td>F097: kl_connected_subgraph documents paths of length at most k but counts paths of any length, found one after another in the whole input graph rather than in the subgraph being built, so it keeps edges whose ends have no common neighbour (a 4-cycle is kept whole). Re-running that reading (has the edge's ends another path in the graph, and a third after removing a shortest one) reproduces NetworkX on all 27 fixtures, and on the five real networks listed (activsg200, borders_africa, borders_europe, go_slim, osm_village: equal on every edge, measured); the fixtures listed are those where it differs from the definition.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_kl</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_kl.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f097">F097</a></td><td>NetworkX</td><td>defect</td><td>kl_connected_subgraph ignores the path length bound k it documents</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
