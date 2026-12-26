---
title: "Label spreading"
layout: default
parent: "Communities"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Label spreading {#concept-top}

Family: [Communities](index.html). Subfamily: Other detection algorithms. Concept id: `label_spreading`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(W\)</td><td>symmetric weight matrix, \(D\) its diagonal degree matrix</td></tr><tr><td>\(Y\)</td><td>\(n\times K\) matrix of initial class indicators for the labelled nodes (0 rows for unlabelled)</td></tr><tr><td>\(S=D^{-1/2}WD^{-1/2}\)</td><td>normalized weight matrix</td></tr><tr><td>\(\alpha\in(0,1)\)</td><td>weight of neighbours against the initial labels</td></tr><tr><td>\(P=D^{-1}W\)</td><td>transition matrix, split into labelled (\(l\)) and unlabelled (\(u\)) blocks</td></tr></tbody></table></div>

## Definition {#concept-definition}

Classes for unlabeled nodes, spread from the nodes with a known class along the edges.

<div class="formula-block"><p class="formula-name"><strong>Harmonic function (Zhu, Ghahramani and Lafferty 2003)</strong> <span class="applies">applies to: connected, undirected</span></p><div class="formula">\[f_u=(I-P_{uu})^{-1}P_{ul}f_l\]</div><p class="formula-where">Labels of the unlabelled nodes are the weighted average of their neighbours' values with the labelled values fixed; the probability that a random walk first hits each class. Needs every component to contain a labelled node.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Local and global consistency (Zhou et al. 2004)</strong> <span class="applies">applies to: connected, undirected</span></p><div class="formula">\[F^\star=(1-\alpha)(I-\alpha S)^{-1}Y\]</div><p class="formula-where">The fixed point of \(F\leftarrow\alpha SF+(1-\alpha)Y\); the class of node \(v\) is \(\arg\max_kF^\star_{vk}\). When several classes tie, the node is flagged as tied.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#nxo_label_spreading">Label spreading</a></td><td><code>nxo_label_spreading</code></td><td>1</td><td>The best class of every node and whether its top score ties: from the harmonic function (labelled nodes fixed) or from local and global consistency with \(\alpha\) and a fixed number of iterations.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No propagation: unlabelled nodes keep zero scores.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">An isolate has \(D_{vv}=0\): not defined for the normalized matrix.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node). It differs as the manifest declares on others (two_triangles_isolate: nxo_harmonic_function; gnp_und_sparse: nxo_harmonic_function).">agrees</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">A component without a labelled node has no information: scores 0 and the class is undetermined.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (two_triangles_isolate: nxo_harmonic_function; gnp_und_sparse: nxo_harmonic_function; multi_loops_und: nxo_harmonic_function).">differs</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal top scores: the class is not determined by the definition.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite). It differs as the manifest declares on others (les_miserables: nxo_local_global_weighted).">agrees</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights enter \(W\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (real_weights_und). It differs as the manifest declares on others (weighted_und: nxo_local_global_weighted).">agrees</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(\alpha\) must lie in \((0,1)\) for the inverse to exist; with a fixed iteration count the result is not yet the fixed point.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). It differs as the manifest declares on others (two_triangles_isolate: nxo_harmonic_function; gnp_und_sparse: nxo_harmonic_function). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (two_triangles_isolate: nxo_harmonic_function; gnp_und_sparse: nxo_harmonic_function; multi_loops_und: nxo_harmonic_function). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite). It differs as the manifest declares on others (les_miserables: nxo_local_global_weighted). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (real_weights_und). It differs as the manifest declares on others (weighted_und: nxo_local_global_weighted). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [zhu2003semi](../../references.html#zhu2003semi) Zhu, X.; Ghahramani, Z.; Lafferty, J. (2003) Semi-Supervised Learning Using Gaussian Fields and Harmonic Functions. *Proceedings of the Twentieth International Conference on Machine Learning*, 912–919.
- [zhou2004learning](../../references.html#zhou2004learning) Zhou, D.; Bousquet, O.; Lal, T.N.; Weston, J.; Schölkopf, B. (2004) Learning with Local and Global Consistency. *Advances in Neural Information Processing Systems 16*, 321–328.

## Label spreading {#nxo_label_spreading}

**One source on some networks:** `nxo_harmonic_function` on 3 of 24, `nxo_local_global_weighted` on 4 of 8.

Measure id: `nxo_label_spreading`. Original family: Communities.

**Definition.** Classes for unlabeled nodes, spread from the nodes with a known class along the edges.

<p><strong>What is computed.</strong> The best class of every node and whether its top score ties: from the harmonic function (labelled nodes fixed) or from local and global consistency with \(\alpha\) and a fixed number of iterations.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>harmonic_function; local_and_global_consistency</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nxo_harmonic_function</code>, <code>nxo_harmonic_function_30_steps</code>, <code>nxo_local_global_weighted</code>, <code>nxo_local_global_weighted_12_steps</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nxo_harmonic_function</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.node_classification.harmonic_function(G), labels (v // 4) % 3 on nodes v % 4 == 0 (graph without weights; its default of 30 iterations)</code></td><td>NetworkX runs 30 steps of F &lt;- P F + B from F = 0 and takes the largest score of each node; a node that no seed has reached by then has every score 0 and is given the first class (finding F135). The harmonic function (the definition) has no value on a component without a seed, and the node has no class there (-1): node 6 of two_triangles_isolate, node 1 of multi_loops_und, nodes 22, 46 and 51 of gnp_und_sparse. Where every node is within reach of a seed the 30 steps differ from the limit by ||P_uu^30|| times the limit itself, which no number bounds over all graphs (P_uu the walk among the unlabelled nodes: on a path of 41 nodes behind one seed the scores of the last eleven are still 0), so the difference is declared on every graph; on the other 18 fixtures the class after 30 steps is the class of the limit at every node.</td></tr><tr><td><code>nxo_local_global_weighted</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.node_classification.local_and_global_consistency(G, alpha = 0.9, max_iter = 12)</code></td><td>max_iter = 12 is NetworkX's cap on its own iteration F &lt;- alpha S F + (1 - alpha) Y from F = 0, and no part of the value of Zhou et al. (2004), F* = (I - alpha S)^-1 Y up to the factor 1 - alpha. After k steps the scores of a class are within alpha^k sqrt(s) of their limit in the 2-norm (||S||_2 &lt;= 1; s the number of seeds of the class): 0.28 sqrt(s) at k = 12 and alpha = 0.9, against scores of 1 - alpha = 0.1 at a seed, so the class that leads after 12 steps need not be the class of the limit (finding F135). It is not on 11 of the 77 nodes of les_miserables, 6 of 200 of activsg200, 4 of 50 of weighted_und and 1 of 40 of uniform_weights; real_weights_und and twomode_weighted agree at every node.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/nx_order.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/nx_order.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nxo_harmonic_function</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxo_harmonic_function.csv">karate</a></td></tr><tr><td><code>nxo_local_global_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/nxo_local_global_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f135">F135</a></td><td>NetworkX</td><td>limitation</td><td>harmonic_function and local_and_global_consistency stop after a fixed number of steps, 30 by default</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
