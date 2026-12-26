---
title: "Successor transitivity"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Successor transitivity {#concept-top}

**Not established: one source.** [Successor transitivity](#nxo_successor_transitivity): see the first lines there.

Family: [Descriptive statistics](index.html). Subfamily: Clustering and transitivity. Concept id: `successor_transitivity`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(S(v)\)</td><td>successors of \(v\) (nodes \(w\) with an arc from \(v\) to \(w\))</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Defined by the NetworkX documentation of its directed transitivity (triangles over successor sets); no original paper is cited in the sources, so no reference is given.

<div class="formula-block"><p class="formula-name"><strong>Successor transitivity</strong> <span class="applies">applies to: directed, simple</span></p><div class="formula">\[T_S=\frac{\sum_{v}\sum_{w\in S(v)}|S(v)\cap S(w)|}{\sum_v|S(v)|\,(|S(v)|-1)}\]</div><p class="formula-where">Share of ordered pairs of successors of \(v\) that are joined by an arc between them, the pair \((w,x)\) with \(w\in S(v)\), \(x\in S(v)\cap S(w)\); defined when some node has two or more successors.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#nxo_successor_transitivity">Successor transitivity</a></td><td><code>nxo_successor_transitivity</code></td><td>1</td><td>The ratio above for a directed graph, taking parallel arcs once.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">The denominator is 0: not defined.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (empty: nxo_successor_transitivity).">differs</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">No node has two successors: the denominator is 0: not defined.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (pair: nxo_successor_transitivity).">differs</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Not defined (denominator 0).</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops are not arcs between distinct successors; the simple reading drops them.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_dir).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Successor sets are sets: parallel arcs count once.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_dir).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Defined for directed graphs; reverse arcs are different successors.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_dense).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (empty: nxo_successor_transitivity). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (pair: nxo_successor_transitivity). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## Successor transitivity {#nxo_successor_transitivity}

**Not established: one source.** The reading or the scale is NetworkX's own, which the reference restates (`nxo_successor_transitivity`).

Measure id: `nxo_successor_transitivity`. Original family: Descriptive statistics.

<p><strong>Definition.</strong> The ratio above for a directed graph, taking parallel arcs once.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-nxo_successor_transitivity-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nxo_successor_transitivity</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-nxo_successor_transitivity-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, cycle7\_dir, empty, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir and 10 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nxo_successor_transitivity</code></td><td>NetworkX</td><td>directed</td><td>differs</td><td>directed</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>nx.transitivity(nx.DiGraph(G)) (triangles over successors)</code></td><td>Where no node has two successors there is no value (0 / 0); NetworkX writes 0.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/nx_order.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/nx_order.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nxo_successor_transitivity</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/nxo_successor_transitivity.csv">complete5_dir</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
