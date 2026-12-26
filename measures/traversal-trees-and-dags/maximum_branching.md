---
title: "Maximum branching"
layout: default
parent: "Traversal, trees and DAGs"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Maximum branching {#concept-top}

Family: [Traversal, trees and DAGs](index.html). Subfamily: Spanning trees and branchings. Concept id: `maximum_branching`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(w(e)\)</td><td>edge weight</td></tr><tr><td>\(B\subseteq E\)</td><td>arc set with in-degree \(\le1\) at every node and no cycle: a branching</td></tr><tr><td>\(r\)</td><td>root of an arborescence</td></tr></tbody></table></div>

## Definition {#concept-definition}

Optimum branching or spanning arborescence of a directed network (Edmonds).

*Definition partly written:* cat\_branching\_dag\_to is known by name only (the branching it builds from a DAG is not specified in the sources).

<div class="formula-block"><p class="formula-name"><strong>Optimum branching (Edmonds 1967; Chu and Liu 1965)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[B^{*}=\arg\max_{B\ \text{branching}}\sum_{e\in B}w(e),\qquad \text{an arborescence: a branching with }n-1\text{ arcs, every node reachable from }r\]</div><p class="formula-where">A branching is an acyclic arc set with in-degree at most 1; the maximum-weight one is found by contracting cycles (Edmonds 1967; Camerini et al. 1979; Gabow et al. 1986). Arcs of non-positive weight can be left out of a maximum branching (but not out of a spanning arborescence).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Greedy branching</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[\text{add arcs in decreasing weight while in-degree}\le1\text{ and no cycle arises}\]</div><p class="formula-where">A heuristic: it returns a branching but not necessarily one of maximum weight.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#branching">Branching</a></td><td><code>branching</code></td><td>1</td><td>An optimum branching or arborescence (by edge positions) and its total weight.</td></tr><tr><td><a href="#gb_branching_weight">Branching weight</a></td><td><code>gb_branching_weight</code></td><td>1</td><td>The total weight of an optimum branching.</td></tr><tr><td><a href="#cat_branching_dag_to">Dag to branching</a></td><td><code>cat_branching_dag_to</code></td><td>1</td><td>A branching built from a DAG by a documented tool; the sources record only the name.</td></tr><tr><td><a href="#nxs_greedy_branching">Greedy branching</a></td><td><code>nxs_greedy_branching</code></td><td>1</td><td>The greedy heuristic branching, not the optimum.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">The empty branching of weight 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">The empty branching.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is a cycle: never in a branching.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">At most one of the parallel arcs into a node can be used: the heaviest.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal weights give several optimum branchings with the same total weight.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">A zero-weight arc adds nothing to the weight: optimum branchings may or may not contain it.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">A negative arc is left out of a maximum branching; a spanning arborescence may be forced to contain it.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">A spanning arborescence from \(r\) exists only if every node is reachable from \(r\); a branching always exists.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Needs a digraph.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [edmonds1967optimum](../../references.html#edmonds1967optimum) Edmonds, J. (1967) Optimum Branchings. *Journal of Research of the National Bureau of Standards, Section B*, 71B(4), 233–240. doi:10.6028/jres.071B.032
- [chu1965shortest](../../references.html#chu1965shortest) Chu, Y.J.; Liu, T.H. (1965) On the Shortest Arborescence of a Directed Graph. *Scientia Sinica*, 14, 1396–1400.
- [camerini1979note](../../references.html#camerini1979note) Camerini, P.M.; Fratta, L.; Maffioli, F. (1979) A Note on Finding Optimum Branchings. *Networks*, 9(4), 309–312. doi:10.1002/net.3230090403
- [gabow1986efficient](../../references.html#gabow1986efficient) Gabow, H.N.; Galil, Z.; Spencer, T.; Tarjan, R.E. (1986) Efficient Algorithms for Finding Minimum Spanning Trees in Undirected and Directed Graphs. *Combinatorica*, 6(2), 109–122. doi:10.1007/BF02579168

## Branching {#branching}

Measure id: `branching`. Original family: Traversal, trees and DAGs.

**Definition.** Optimum branching or spanning arborescence of a directed network (Edmonds).

<p><strong>What is computed.</strong> An optimum branching or arborescence (by edge positions) and its total weight.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: minimum_spanning_arborescence and maximum_spanning_arborescence raise on graphs that have a spanning arborescence (F114); minimum_spanning_arborescence, maximum_spanning_arborescence and minimal_branching return weights that lost digits, and leave them in the caller's graph (F270). <a href="#why-branching-networkx">details</a></td><td><code>maximum_branching; maximum_spanning_arborescence; minimal_branching; minimum_branching; minimum_spanning_arborescence</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 5 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>tree_max_arborescence</code>, <code>tree_max_branching</code>, <code>tree_min_arborescence</code>, <code>tree_min_branching</code>, <code>tree_minimal_branching</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-branching-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. minimum\_spanning\_arborescence and maximum\_spanning\_arborescence raise on graphs that have a spanning arborescence (F114); minimum\_spanning\_arborescence, maximum\_spanning\_arborescence and minimal\_branching return weights that lost digits, and leave them in the caller's graph (F270). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 71 comparisons with the reference value 71 agree and 0 differ. Findings: [F114](../../findings.html#f114), [F270](../../findings.html#f270). **State by the comparisons alone** (not judged): NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on real\_weights\_dir, and no other source can confirm its value there. On empty, gnp\_dir\_sparse, multi\_loops\_dir, real\_small\_borders\_africa, real\_small\_borders\_europe, real\_small\_glottolog\_chibchan and 1 more it gives no value, as the source it is compared with, which says nothing of the values it gives. Of 71 comparisons with the reference value 71 agree and 0 differ.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>tree_max_arborescence</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.maximum_spanning_arborescence(M, attr = 'weight').size(weight = 'weight'); NA on NetworkXException</code></td><td></td></tr><tr><td><code>tree_max_branching</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.maximum_branching(M, attr = 'weight').size(weight = 'weight')</code></td><td></td></tr><tr><td><code>tree_min_arborescence</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.minimum_spanning_arborescence(M, attr = 'weight').size(weight = 'weight'); NA on NetworkXException</code></td><td></td></tr><tr><td><code>tree_min_branching</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.minimum_branching(M, attr = 'weight').size(weight = 'weight')</code></td><td></td></tr><tr><td><code>tree_minimal_branching</code></td><td>NetworkX</td><td>directed</td><td>differs</td><td>fractional_weights</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.algorithms.tree.branchings.minimal_branching(M, attr = 'weight').size(weight = 'weight')</code></td><td>NetworkX takes the shift off again by a subtraction in double precision, so weights far below the largest come back without their last digits, in the result and in the caller's graph (F270, a defect): on 7 nodes with weights from 1.6e-5 to 8.4e5 the branching of weight 0.0076926781 weighs 0.0076926784.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/trees.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/trees.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>tree_max_arborescence</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_networkx_oracle.py">trees_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/tree_max_arborescence.csv">complete5_dir</a></td></tr><tr><td><code>tree_max_branching</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_networkx_oracle.py">trees_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/tree_max_branching.csv">complete5_dir</a></td></tr><tr><td><code>tree_min_arborescence</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_networkx_oracle.py">trees_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/tree_min_arborescence.csv">complete5_dir</a></td></tr><tr><td><code>tree_min_branching</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_networkx_oracle.py">trees_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/tree_min_branching.csv">complete5_dir</a></td></tr><tr><td><code>tree_minimal_branching</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_networkx_oracle.py">trees_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/tree_minimal_branching.csv">complete5_dir</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f114">F114</a></td><td>NetworkX</td><td>defect</td><td>minimum_spanning_arborescence and maximum_spanning_arborescence raise on graphs that have a spanning arborescence</td></tr><tr><td><a href="../../findings.html#f270">F270</a></td><td>NetworkX</td><td>defect</td><td>minimum_spanning_arborescence, maximum_spanning_arborescence and minimal_branching return weights that lost digits, and leave them in the caller's graph</td></tr></tbody></table></div>

**References:** [camerini1979note](../../references.html#camerini1979note), [chu1965shortest](../../references.html#chu1965shortest), [edmonds1967optimum](../../references.html#edmonds1967optimum), [gabow1986efficient](../../references.html#gabow1986efficient)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Branching weight {#gb_branching_weight}

Measure id: `gb_branching_weight`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> The total weight of an optimum branching.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>branching_weight</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gb_branching_weight</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gb_branching_weight</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.maximum_branching(M, preserve_attrs=True)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/traversal_b.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/traversal_b.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gb_branching_weight</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/traversal_b_networkx_oracle.py">traversal_b_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/gb_branching_weight.csv">complete5_dir</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Dag to branching {#cat_branching_dag_to}

Measure id: `cat_branching_dag_to`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> A branching built from a DAG by a documented tool; the sources record only the name.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_branching_dag_to-networkx">details</a></td><td><code>dag_to_branching</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_branching_dag_to-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Greedy branching {#nxs_greedy_branching}

**One source on some networks:** `nxs_greedy_branching_max` on 30 of 41, `nxs_greedy_branching_min` on 31 of 41.

Measure id: `nxs_greedy_branching`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The greedy heuristic branching, not the optimum.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-nxs_greedy_branching-networkx">details</a></td><td><code>greedy_branching</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nxs_greedy_branching_max</code>, <code>nxs_greedy_branching_min</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-nxs_greedy_branching-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 33 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nxs_greedy_branching_max</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sorted(greedy_branching(D, attr = 'weight', kind = 'max').edges())</code></td><td></td></tr><tr><td><code>nxs_greedy_branching_min</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sorted(greedy_branching(D, attr = 'weight', kind = 'min').edges())</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/nx_shims.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/nx_shims.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nxs_greedy_branching_max</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_shims_networkx_oracle.py">nx_shims_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxs_greedy_branching_max.csv">karate</a></td></tr><tr><td><code>nxs_greedy_branching_min</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_shims_networkx_oracle.py">nx_shims_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxs_greedy_branching_min.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
