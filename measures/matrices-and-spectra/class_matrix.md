---
title: "Class matrix"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Class matrix {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Graph matrices. Concept id: `class_matrix`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(c(v)\)</td><td>class of node \(v\), from a node attribute</td></tr><tr><td>\(K\)</td><td>set of classes</td></tr><tr><td>\(M=(M_{ab})\)</td><td>class (image) matrix, \(a,b\in K\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Class matrix (blockmodel count matrix; Wasserman and Faust 1994)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[M_{ab}=\sum_{e:\ c(s(e))=a,\ c(t(e))=b}w(e)\]</div><p class="formula-where">Total edge weight (count) from class \(a\) to class \(b\). For an undirected edge between different classes both \(M_{ab}\) and \(M_{ba}\) receive it; an undirected edge inside one class is counted once in \(M_{aa}\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gm_class_matrix">Class matrix</a></td><td><code>gm_class_matrix</code></td><td>2</td><td>Edge counts (or weights) between classes defined by a node attribute, with the classes in a given row and column order.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">With no nodes the class set is empty and \(M\) is 0\(\times\)0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All entries are 0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop lies inside its node's class and adds to \(M_{aa}\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed input fills \(M_{ab}\) and \(M_{ba}\) separately, so \(M\) is not symmetric; undirected input gives a symmetric \(M\) except that the diagonal counts each edge once.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [wasserman1994social](../../references.html#wasserman1994social) Wasserman, S.; Faust, K. (1994) Social Network Analysis: Methods and Applications. doi:10.1017/CBO9780511815478

## Class matrix {#gm_class_matrix}

Measure id: `gm_class_matrix`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> Edge counts (or weights) between classes defined by a node attribute, with the classes in a given row and column order.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-gm_class_matrix-networkx">details</a></td><td><code>attr_matrix</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-gm_class_matrix-graphtool">details</a> Before comparing, our script takes a step (<code>gm_class_matrix</code>, <code>gm_class_matrix_weighted</code>): the two cells of a pair of classes added on undirected networks. graph-tool itself returns every edge counted in one cell only, from its first end to its second.</td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>gm_class_matrix</code>, <code>gm_class_matrix_weighted</code></li>
<li>NetworkX: <code>gm_class_matrix</code>, <code>gm_class_matrix_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gm_class_matrix-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.
- <a id="why-gm_class_matrix-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gm_class_matrix</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.attr_matrix(G, node_attr = lambda v: v % 3, rc_order = [0, 1, 2])</code></td><td></td></tr><tr><td><code>gm_class_matrix_weighted</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.attr_matrix(G, edge_attr = 'weight', node_attr = lambda v: v % 3, rc_order = [0, 1, 2])</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/graph_matrices.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/graph_matrices.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gm_class_matrix</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_matrices_networkx_oracle.py">graph_matrices_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/gm_class_matrix.csv">karate</a></td></tr><tr><td><code>gm_class_matrix_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_matrices_networkx_oracle.py">graph_matrices_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/gm_class_matrix_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
