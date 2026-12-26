---
title: "Dominating set"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Dominating set {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Covers and dominating sets. Concept id: `dominating_set`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(D\)</td><td>set of nodes</td></tr><tr><td>\(w(v)\)</td><td>node weight, 1 when unweighted</td></tr><tr><td>\(\gamma(G)\)</td><td>domination number</td></tr></tbody></table></div>

## Definition {#concept-definition}

A set of nodes such that every other node has a neighbor in it.

<div class="formula-block"><p class="formula-name"><strong>Dominating set (Haynes, Hedetniemi and Slater 1998)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[D\ \text{dominates}\iff\forall v\in V:\ v\in D\ \text{or}\ N(v)\cap D\ne\emptyset\qquad(\text{digraph: some }u\in D\text{ with }(u,v)\in E)\]</div><p class="formula-where">Every node is in \(D\) or next to a member (for a digraph, a successor of a member). \(\gamma(G)=\min|D|\), NP-hard.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Greedy weighted dominating set (approximation; Vazirani 2001)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\text{add }v\text{ minimizing }\frac{w(v)}{|\text{newly dominated nodes by }v|}\text{ until all dominated}\]</div><p class="formula-where">Logarithmic-factor approximation, \(H_{\Delta+1}\), of the minimum weight dominating set; the order of choices depends on ties.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#dominating_set">Dominating sets</a></td><td><code>dominating_set</code></td><td>1</td><td>Collective entry for dominating-set tests and constructions.</td></tr><tr><td><a href="#st_dominating">Dominating</a></td><td><code>st_dominating</code></td><td>1</td><td>The test that a given set dominates every node.</td></tr><tr><td><a href="#ap_dominating_set">Dominating set (approximate)</a></td><td><code>ap_dominating_set</code></td><td>1</td><td>The set chosen by the greedy least-weight-per-newly-dominated rule, as node ids in the order chosen.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(D=\emptyset\) dominates.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Every node must be in \(D\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">An isolated node has no neighbour, so it belongs to every dominating set.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">The node.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">The centre is a dominating set of size 1.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Any single node.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal ratios in the greedy rule: not fixed by the definition.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">For a digraph domination is by successors, so a source with no in-neighbour must be in \(D\) or have a dominator.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [haynes1998fundamentals](../../references.html#haynes1998fundamentals) Haynes, T.W.; Hedetniemi, S.T.; Slater, P.J. (1998) Fundamentals of Domination in Graphs. doi:10.1201/9781482246582
- [vazirani2001approximation](../../references.html#vazirani2001approximation) Vazirani, V.V. (2001) Approximation Algorithms. doi:10.1007/978-3-662-04565-7

## Dominating sets {#dominating_set}

Measure id: `dominating_set`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Collective entry for dominating-set tests and constructions.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-dominating_set-networkx">details</a></td><td><code>connected_dominating_set; dominating_set; is_connected_dominating_set; is_dominating_set; min_edge_dominating_set; min_weighted_dominating_set</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-dominating_set-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Dominating {#st_dominating}

Measure id: `st_dominating`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The test that a given set dominates every node.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_dominating</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_dominating</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>[nx.is_dominating_set(G, even nodes), nx.is_dominating_set(G, [0])]</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_dominating</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_dominating.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Dominating set (approximate) {#ap_dominating_set}

**One source on some networks:** `ap_dominating_set` on 29 of 41.

Measure id: `ap_dominating_set`. Original family: Graph theory and combinatorics.

**Definition.** Greedy dominating set of least node weight (weight per newly covered node), as node ids in the order chosen.

<p><strong>What is computed.</strong> The set chosen by the greedy least-weight-per-newly-dominated rule, as node ids in the order chosen.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-ap_dominating_set-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_dominating_set</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_dominating_set-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_dominating_set</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sorted(nx.approximation.min_weighted_dominating_set(G_sorted, weight = 'w')) with w(v) = v mod 3</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_dominating_set</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_dominating_set.csv">karate</a></td></tr></tbody></table></div>

**References:** [vazirani2001approximation](../../references.html#vazirani2001approximation)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
