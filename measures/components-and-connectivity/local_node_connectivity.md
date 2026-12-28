---
title: "Local node connectivity"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Local node connectivity {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Connectivity numbers. Concept id: `local_node_connectivity`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\), \(m=|E|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(\kappa(s,t)\)</td><td>maximum number of internally node-disjoint \(s\)-\(t\) paths (Menger 1927); for non-adjacent \(s,t\) the minimum number of nodes whose removal separates them</td></tr><tr><td>\(\lambda(s,t)\)</td><td>the edge analogue</td></tr></tbody></table></div>

## Definition {#concept-definition}

The fewest nodes whose removal separates two given nodes that are not adjacent; equal to the number of paths between them that share no inner node (Menger).

<div class="formula-block"><p class="formula-name"><strong>Local node connectivity</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\kappa(s,t)=\min\{|X|:X\subseteq V\setminus\{s,t\},\ s,t\text{ separated in }G-X\}\quad(s,t\text{ non-adjacent})\]</div><p class="formula-where">For adjacent nodes no node set separates them, so the separator form is not defined and the path form (counting the direct edge as one path) applies. Computed by maximum flow in a node-split digraph (Even and Tarjan 1975).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Average node connectivity</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\bar\kappa(G)=\frac{\sum_{s\ne t}\kappa(s,t)}{n(n-1)}\]</div><p class="formula-where">Mean of \(\kappa(s,t)\) over ordered pairs.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#all_pairs_node">All pairs node</a></td><td><code>all_pairs_node</code></td><td>3</td><td>\(\kappa(s,t)\) for every ordered pair as an \(n\times n\) matrix (0 on the diagonal).</td></tr><tr><td><a href="#average_node">Average node</a></td><td><code>average_node</code></td><td>3</td><td>The mean \(\bar\kappa(G)\) over ordered pairs.</td></tr><tr><td><a href="#local_connectivity">Local connectivity</a></td><td><code>local_connectivity</code></td><td>3</td><td>\(\kappa(s,t)\) or \(\lambda(s,t)\) for one pair (node 0 to node \(n-1\)).</td></tr><tr><td><a href="#ap_local_connectivity">Local connectivity (approximate)</a></td><td><code>ap_local_connectivity</code></td><td>1</td><td>The greedy approximation of \(\kappa(s,t)\) by successive node-disjoint shortest paths, with an optional cutoff on the number of paths.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No pair.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (single_node: conn_average_node).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">\(\kappa=1\) if tied (the direct edge).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">0 across components.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">0 when \(t\) is unreachable from \(s\); asymmetric for directed graphs.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed graphs give an asymmetric matrix.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Irrelevant.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges do not add to node-disjoint paths beyond one direct edge.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(n-1\) for every pair.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">1 between leaves, 1 centre-leaf.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">With a cutoff \(c\) the approximate value is at most \(c\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (single_node: conn_average_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [menger1927allgemeinen](../../references.html#menger1927allgemeinen) Menger, K. (1927) Zur allgemeinen Kurventheorie. *Fundamenta Mathematicae*, 10, 96–115. doi:10.4064/fm-10-1-96-115
- [even1975network](../../references.html#even1975network) Even, S.; Tarjan, R.E. (1975) Network Flow and Testing Graph Connectivity. *SIAM Journal on Computing*, 4(4), 507–518. doi:10.1137/0204043
- [esfahanian1984computing](../../references.html#esfahanian1984computing) Esfahanian, A.H.; Hakimi, S.L. (1984) On Computing the Connectivities of Graphs and Digraphs. *Networks*, 14(2), 355–366. doi:10.1002/net.3230140211

## All pairs node {#all_pairs_node}

Measure id: `all_pairs_node`. Original family: Components and connectivity.

**Definition.** Local node connectivity of every ordered pair, as an n-by-n matrix.

<p><strong>What is computed.</strong> \(\kappa(s,t)\) for every ordered pair as an \(n\times n\) matrix (0 on the diagonal).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>conn_all_pairs_node</code></li>
<li>NetworkX: <code>conn_all_pairs_node</code></li>
<li>igraph (Python): <code>conn_all_pairs_node</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>conn_all_pairs_node</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.all_pairs_node_connectivity(G), with 0 on the diagonal</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/connectivity.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/connectivity.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>conn_all_pairs_node</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/connectivity_networkx_oracle.py">connectivity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/conn_all_pairs_node.csv">karate</a></td></tr></tbody></table></div>

**References:** [esfahanian1984computing](../../references.html#esfahanian1984computing), [even1975network](../../references.html#even1975network), [menger1927allgemeinen](../../references.html#menger1927allgemeinen)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Average node {#average_node}

Measure id: `average_node`. Original family: Components and connectivity.

**Definition.** Local node connectivity of every ordered pair, as an n-by-n matrix.

<p><strong>What is computed.</strong> The mean \(\bar\kappa(G)\) over ordered pairs.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): One node, or none, has no pair, and the mean of nothing has no value. <em>(reason incomplete)</em> <a href="#why-average_node-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): One node, or none, has no pair, and the mean of nothing has no value. graph-tool writes 0. <em>(reason incomplete)</em> <a href="#why-average_node-graphtool">details</a></td><td><code>vertex_average</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>conn_average_node</code></li>
<li>NetworkX: <code>conn_average_node</code></li>
<li>igraph (Python): <code>conn_average_node</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-average_node-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> One node, or none, has no pair, and the mean of nothing has no value. NetworkX writes 0. NetworkX 3.7 was run. Of 41 comparisons with the reference value 40 agree and 1 differs, on single\_node. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-average_node-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> One node, or none, has no pair, and the mean of nothing has no value. graph-tool writes 0. graph-tool 4.6 was run. Of 41 comparisons with the reference value 40 agree and 1 differs, on single\_node. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>conn_average_node</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>one_node, null_graph</td><td></td><td>abs 0, rel 1e-14</td><td><code>nx.average_node_connectivity(G)</code></td><td>One node has no pair and no mean; NetworkX writes 0.</td></tr><tr><td><code>conn_average_node</code></td><td>graph-tool</td><td>any</td><td>differs</td><td>one_node, null_graph</td><td></td><td>abs 0, rel 1e-14</td><td><code>gt.average_vertex_connectivity(g) on the simple graph without loops (parallel edges merged) (graphtool_more_oracle.py)</code></td><td>One node, or none, has no pair, and the mean of nothing has no value. graph-tool writes 0.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/connectivity.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/connectivity.yaml); [harness/golden/graphtool/](https://github.com/knapply/net-oracles/tree/main/harness/golden/graphtool/); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>conn_average_node</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/connectivity_networkx_oracle.py">connectivity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/conn_average_node.csv">karate</a></td></tr><tr><td><code>conn_average_node</code></td><td>graph-tool</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graphtool_more_oracle.py">graphtool_more_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/graphtool/karate/conn_average_node.csv">karate</a></td></tr></tbody></table></div>

**References:** [esfahanian1984computing](../../references.html#esfahanian1984computing), [even1975network](../../references.html#even1975network), [menger1927allgemeinen](../../references.html#menger1927allgemeinen)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Local connectivity {#local_connectivity}

Measure id: `local_connectivity`. Original family: Components and connectivity.

<p><strong>Definition.</strong> \(\kappa(s,t)\) or \(\lambda(s,t)\) for one pair (node 0 to node \(n-1\)).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a></td><td>the definition</td><td>Before comparing, our script takes a step (<code>conn_local_node</code>): one path added when the two nodes are adjacent. igraph (Python) itself returns the number of paths with the edge between the two nodes left out: igraph has no answer for adjacent nodes.</td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>conn_local_edge</code>, <code>conn_local_node</code></li>
<li>NetworkX: <code>conn_local_edge</code>, <code>conn_local_node</code></li>
<li>igraph (Python): <code>conn_local_edge</code>, <code>conn_local_node</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>conn_local_edge</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.connectivity.local_edge_connectivity(G, 0, n - 1)</code></td><td></td></tr><tr><td><code>conn_local_node</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.connectivity.local_node_connectivity(G, 0, n - 1)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/connectivity.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/connectivity.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>conn_local_edge</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/connectivity_networkx_oracle.py">connectivity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/conn_local_edge.csv">karate</a></td></tr><tr><td><code>conn_local_node</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/connectivity_networkx_oracle.py">connectivity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/conn_local_node.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Local connectivity (approximate) {#ap_local_connectivity}

**One source on some networks:** `ap_local_connectivity` on 30 of 39.

Measure id: `ap_local_connectivity`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The greedy approximation of \(\kappa(s,t)\) by successive node-disjoint shortest paths, with an optional cutoff on the number of paths.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-ap_local_connectivity-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_local_connectivity</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_local_connectivity-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 33 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_local_connectivity</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes</td><td></td><td>abs 0, rel 0</td><td><code>[local_node_connectivity(G_sorted, 0, n - 1), local_node_connectivity(G_sorted, n - 1, 1, cutoff = 2)]</code></td><td>Below three nodes nodes 0, 1 and n - 1 are not all distinct: one of the two pairs is a node and itself, which no path joins.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_local_connectivity</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_local_connectivity.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
