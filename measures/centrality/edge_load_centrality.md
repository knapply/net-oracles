---
title: "Edge load centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Edge load centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Betweenness, load and flow. Concept id: `edge_load_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(\mathrm{succ}_t(u)\)</td><td>neighbours \(w\) of \(u\) with \(d(u,w)+d(w,t)=d(u,t)\): the next nodes on shortest paths from \(u\) to \(t\)</td></tr><tr><td>\(f_{st}(u)\)</td><td>share of the unit sent from \(s\) to \(t\) that reaches \(u\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Load carried by every edge when each node sends one unit to every other node along shortest paths and the units split equally at every branching.

<div class="formula-block"><p class="formula-name"><strong>Flow reaching a node (Goh et al. 2001)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[f_{st}(s)=1,\qquad f_{st}(w)=\sum_{u:\,w\in\mathrm{succ}_t(u)}\frac{f_{st}(u)}{|\mathrm{succ}_t(u)|}\]</div><p class="formula-where">A unit of flow is sent from \(s\) to \(t\); at every node it is split equally among the next nodes on shortest paths to \(t\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Edge load</strong> <span class="applies">applies to: edge</span></p><div class="formula">\[\ell(u,w)=\sum_{s\ne t}\ \mathbf 1[w\in\mathrm{succ}_t(u)]\,\frac{f_{st}(u)}{|\mathrm{succ}_t(u)|}\]</div><p class="formula-where">Total flow carried by edge \((u,w)\) over all ordered pairs; the node load is the analogous sum of \(f_{st}(v)\) over \(s,t\ne v\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cx_edge_load">Edge load</a></td><td><code>cx_edge_load</code></td><td>1</td><td>The edge load above for every edge, optionally with the paths limited to a cutoff length: \(\ell(u,w)\) and \(\ell(w,u)\) of a digraph, their sum for an undirected edge. NetworkX's edge load is another quantity and is held as its reading.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No edge; the result is empty.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is never a next step on a shortest path: load 0.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: cx_edge_load, cx_edge_load_cutoff; multi_loops_dir: cx_edge_load, cx_edge_load_cutoff).">differs</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The definition is stated on nodes and neighbour sets; how parallel edges share a node-level flow is not defined by the definition.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: cx_edge_load, cx_edge_load_cutoff; multi_loops_dir: cx_edge_load, cx_edge_load_cutoff).">differs</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Pairs without a path send no flow.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (two_triangles_isolate: cx_edge_load, cx_edge_load_cutoff; gnp_und_sparse: cx_edge_load, cx_edge_load_cutoff; multi_loops_und: cx_edge_load, cx_edge_load_cutoff).">differs</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Splitting equally at each node is the definition; it differs from splitting equally among whole shortest paths (betweenness) whenever shortest paths branch and rejoin.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (karate: cx_edge_load, cx_edge_load_cutoff; kite: cx_edge_load, cx_edge_load_cutoff; les_miserables: cx_edge_load, cx_edge_load_cutoff).">differs</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Next nodes are those on minimum-total-length paths when weights are lengths.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (weighted_und: cx_edge_load, cx_edge_load_cutoff; weighted_dir: cx_edge_load, cx_edge_load_cutoff; real_weights_und: cx_edge_load, cx_edge_load_cutoff; real_weights_dir: cx_edge_load, cx_edge_load_cutoff).">differs</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: cx_edge_load, cx_edge_load_cutoff; multi_loops_dir: cx_edge_load, cx_edge_load_cutoff). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: cx_edge_load, cx_edge_load_cutoff; multi_loops_dir: cx_edge_load, cx_edge_load_cutoff). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (two_triangles_isolate: cx_edge_load, cx_edge_load_cutoff; gnp_und_sparse: cx_edge_load, cx_edge_load_cutoff; multi_loops_und: cx_edge_load, cx_edge_load_cutoff). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (karate: cx_edge_load, cx_edge_load_cutoff; kite: cx_edge_load, cx_edge_load_cutoff; les_miserables: cx_edge_load, cx_edge_load_cutoff). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (weighted_und: cx_edge_load, cx_edge_load_cutoff; weighted_dir: cx_edge_load, cx_edge_load_cutoff; real_weights_und: cx_edge_load, cx_edge_load_cutoff; real_weights_dir: cx_edge_load, cx_edge_load_cutoff). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [goh2001universal](../../references.html#goh2001universal) Goh, K.I.; Kahng, B.; Kim, D. (2001) Universal Behavior of Load Distribution in Scale-Free Networks. *Physical Review Letters*, 87(27), 278701. doi:10.1103/PhysRevLett.87.278701
- [brandes2008variants](../../references.html#brandes2008variants) Brandes, U. (2008) On Variants of Shortest-Path Betweenness Centrality and Their Generic Computation. *Social Networks*, 30(2), 136–145. doi:10.1016/j.socnet.2007.11.001
- [newman2001scientific](../../references.html#newman2001scientific) Newman, M.E.J. (2001) Scientific Collaboration Networks. II. Shortest Paths, Weighted Networks, and Centrality. *Physical Review E*, 64(1), 016132. doi:10.1103/PhysRevE.64.016132

## Edge load {#cx_edge_load}

**One source on some networks:** `cx_edge_load` on 32 of 41, `cx_edge_load_cutoff` on 35 of 41.

Measure id: `cx_edge_load`. Original family: Centrality.

**Definition.** Load carried by every edge when each node sends one unit to every other node along shortest paths and the units split equally at every branching.

<p><strong>What is computed.</strong> The edge load above for every edge, optionally with the paths limited to a cutoff length: \(\ell(u,w)\) and \(\ell(w,u)\) of a digraph, their sum for an undirected edge. NetworkX's edge load is another quantity and is held as its reading.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): NetworkX's procedure is not the load carried to the edges: every source credits both orders of every edge with 1, whether or not a path of its own uses the edge, and what a node passes on is divided by the number of its own predecessors... <em>(reason incomplete)</em> <a href="#why-cx_edge_load-networkx">details</a></td><td><code>edge_load_centrality</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>cx_edge_load</code>, <code>cx_edge_load_cutoff</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_edge_load-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> NetworkX's procedure is not the load carried to the edges: every source credits both orders of every edge with 1, whether or not a path of its own uses the edge, and what a node passes on is divided by the number of its own predecessors one step later. On six nodes all joined each edge carries the two units of its own pair, and NetworkX writes 6, one for each source. NetworkX 3.7 was run. Of 78 comparisons with the reference value 3 agree and 75 differ, on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 32 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_edge_load</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.edge_load_centrality(G), values for (u, v) and (v, u) of every edge</code></td><td>NetworkX credits both orders of every edge with 1 for every source and divides what a node passes on one step later; the load of the paper is what passes over the edge.</td></tr><tr><td><code>cx_edge_load_cutoff</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.edge_load_centrality(G, cutoff = 2)</code></td><td>NetworkX credits both orders of every edge with 1 for every source and divides what a node passes on one step later; the load of the paper is what passes over the edge.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_edge_load</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_edge_load.csv">karate</a></td></tr><tr><td><code>cx_edge_load_cutoff</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_edge_load_cutoff.csv">karate</a></td></tr></tbody></table></div>

**References:** [brandes2008variants](../../references.html#brandes2008variants), [goh2001universal](../../references.html#goh2001universal)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
