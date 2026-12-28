---
title: "Approximate node connectivity"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Approximate node connectivity {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Connectivity numbers. Concept id: `node_connectivity`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\), \(m=|E|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(\kappa(G)\)</td><td>node connectivity: the fewest nodes whose removal disconnects \(G\), or \(n-1\) for a complete graph (Whitney 1932)</td></tr><tr><td>\(\tilde\kappa(G)\)</td><td>the greedy lower bound</td></tr></tbody></table></div>

## Definition {#concept-definition}

The fewest nodes whose removal disconnects the network or leaves a single node; some functions compute only a lower bound of it.

<div class="formula-block"><p class="formula-name"><strong>Node connectivity (Whitney 1932)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\kappa(G)=\min_{s,t\text{ non-adjacent}}\kappa(s,t)\qquad(\kappa(K_n)=n-1)\]</div><p class="formula-where">Menger's theorem equates \(\kappa(s,t)\) with the maximum number of internally node-disjoint \(s\)-\(t\) paths.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Approximation (White and Newman 2001)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\tilde\kappa(s,t)=\#\text{paths found by repeatedly taking a shortest }s\text{-}t\text{ path and deleting its inner nodes}\]</div><p class="formula-where">A lower bound \(\tilde\kappa(s,t)\le\kappa(s,t)\) obtained greedily; the graph value is the minimum over pairs (or over the sampled pairs), so it is an upper-bounded estimate and not exact. The result depends on which shortest path is chosen at each step.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ap_node_connectivity">Node connectivity</a></td><td><code>ap_node_connectivity</code></td><td>1</td><td>The greedy node-disjoint-path approximation of the node connectivity of the whole network: a lower bound on \(\kappa(G)\) per pair, depending on the order of the search.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">Not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(\kappa=0\) by convention.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">1 if tied (\(K_2\)).</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (pair: ap_node_connectivity_any).">differs</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">\(\kappa=0\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">\(\kappa=0\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Irrelevant.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Irrelevant to node-disjoint paths.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">For a directed graph the strong node connectivity is used; the approximation is for undirected graphs.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">The greedy choice among equal shortest paths changes \(\tilde\kappa\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(\kappa=n-1\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6). It differs as the manifest declares on others (complete5_dir: ap_node_connectivity_any).">agrees</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">1.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (pair: ap_node_connectivity_any). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). It differs as the manifest declares on others (complete5_dir: ap_node_connectivity_any). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [white2001fast](../../references.html#white2001fast) White, D.R.; Newman, M.E.J. (2001) Fast Approximation Algorithms for Finding Node-Independent Paths in Networks. *Santa Fe Institute Working Papers*(01-07-035).
- [whitney1932congruent](../../references.html#whitney1932congruent) Whitney, H. (1932) Congruent Graphs and the Connectivity of Graphs. *American Journal of Mathematics*, 54(1), 150–168. doi:10.2307/2371086
- [menger1927allgemeinen](../../references.html#menger1927allgemeinen) Menger, K. (1927) Zur allgemeinen Kurventheorie. *Fundamenta Mathematicae*, 10, 96–115. doi:10.4064/fm-10-1-96-115

## Node connectivity {#ap_node_connectivity}

**One source on some networks:** `ap_node_connectivity` on 29 of 41, `ap_node_connectivity_any` on 30 of 41, `ap_node_connectivity_any_networkx` on 31 of 41.

Measure id: `ap_node_connectivity`. Original family: Graph theory and combinatorics.

**Definition.** Approximate node connectivity of the whole network by greedy node-disjoint shortest paths.

<p><strong>What is computed.</strong> The greedy node-disjoint-path approximation of the node connectivity of the whole network: a lower bound on \(\kappa(G)\) per pair, depending on the order of the search.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: approximation.node_connectivity starts from a bound that can exceed the connectivity (F031). <a href="#why-ap_node_connectivity-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_node_connectivity</code>, <code>ap_node_connectivity_any</code>, <code>ap_node_connectivity_any_networkx</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_node_connectivity-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. approximation.node\_connectivity starts from a bound that can exceed the connectivity (F031). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 4 comparisons with the reference value 0 agree and 4 differ. Findings: [F031](../../findings.html#f031). **State by the comparisons alone** (checked, differs by convention): NetworkX starts from its own least degree (a loop counted twice, out- plus in-degree in a digraph), which can exceed the node connectivity; the definition's `simple` start is the least loop-free degree. The entry ap\_node\_connectivity\_any\_networkx takes NetworkX's start and holds it to its value. NetworkX 3.7 was run. Of 4 comparisons with the reference value 0 agree and 4 differ, on complete5\_dir, pair, real\_small\_state\_migration and weighted\_dir. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_node_connectivity</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.approximation.node_connectivity(G_sorted)</code></td><td></td></tr><tr><td><code>ap_node_connectivity_any</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, loops, (no value) null_graph</td><td></td><td>abs 0, rel 0</td><td><code>nx.approximation.node_connectivity(G) on the fixture as given (directed kept, loops kept, parallel edges merged)</code></td><td>NetworkX starts from its own least degree (a loop counted twice, out- plus in-degree in a digraph), which can exceed the node connectivity; the definition's <code>simple</code> start is the least loop-free degree. The entry ap_node_connectivity_any_networkx takes NetworkX's start and holds it to its value.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_node_connectivity</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_node_connectivity.csv">karate</a></td></tr><tr><td><code>ap_node_connectivity_any</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_node_connectivity_any.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f031">F031</a></td><td>NetworkX</td><td>defect</td><td>approximation.node_connectivity starts from a bound that can exceed the connectivity</td></tr></tbody></table></div>

**References:** [white2001fast](../../references.html#white2001fast)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
