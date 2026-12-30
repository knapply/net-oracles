---
title: "D-separators"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# D-separators {#concept-top}

**Not established: no reference value.** [D separated](#gb_d_separated): see the first lines there.

Family: [Components and connectivity](index.html). Subfamily: Cuts and separators. Concept id: `d_separator`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G\)</td><td>directed acyclic graph</td></tr><tr><td>\(X,Y,Z\)</td><td>disjoint node sets</td></tr><tr><td>\(\mathrm{de}(w)\)</td><td>descendants of \(w\) (including \(w\))</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* cat\_d\_find\_minimal\_separator and cat\_d\_is\_minimal\_separator (NetworkX) are documented only and were never run; minimality and the search options are not recorded.

<div class="formula-block"><p class="formula-name"><strong>d-separation (Pearl 1988)</strong> <span class="applies">applies to: directed, acyclic</span></p><div class="formula">\[Z\text{ d-separates }X\text{ and }Y\iff\text{every path between them is blocked by }Z\]</div><p class="formula-where">A path is blocked by \(Z\) if it contains a chain \(a\to w\to b\) or fork \(a\leftarrow w\to b\) with \(w\in Z\), or a collider \(a\to w\leftarrow b\) with \(\mathrm{de}(w)\cap Z=\emptyset\). Defined for DAGs; the sets must be disjoint.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gb_d_separated">D separated</a></td><td><code>gb_d_separated</code></td><td>1</td><td>Whether a given set \(Z\) d-separates the node 0 from node \(n-1\) (the test).</td></tr><tr><td><a href="#cat_d_find_minimal_separator">Find minimal d separator</a></td><td><code>cat_d_find_minimal_separator</code></td><td>1</td><td>Documented for NetworkX as finding a minimal d-separator; not recorded in detail.</td></tr><tr><td><a href="#cat_d_is_minimal_separator">Is minimal d separator</a></td><td><code>cat_d_is_minimal_separator</code></td><td>1</td><td>Documented for NetworkX as testing minimality of a d-separator; not recorded in detail.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">Empty \(Z\): d-separated iff no path connects \(X\) and \(Y\) without colliders; sets that overlap are not valid input.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Two adjacent nodes cannot be d-separated by any set.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair).">agrees</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Direction matters: blocking depends on the arrow pattern, not on reachability alone.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Defined for directed acyclic graphs; cycles are excluded.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_dense).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [pearl1988probabilistic](../../references.html#pearl1988probabilistic) Pearl, J. (1988) Probabilistic Reasoning in Intelligent Systems: Networks of Plausible Inference. doi:10.1016/C2009-0-27609-4

## D separated {#gb_d_separated}

**Not established: no reference value.** A value of it is still to be written by the next run of the tools (`gb_d_separated_sets`). The reference is the same on every network, so a match says nothing about the tool (`gb_d_separated`).

Measure id: `gb_d_separated`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> Whether a given set \(Z\) d-separates the node 0 from node \(n-1\) (the test).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where neither side has a value. <a href="#why-gb_d_separated-networkx">details</a></td><td><code>is_d_separator</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gb_d_separated</code>, <code>gb_d_separated_sets</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gb_d_separated-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. On complete5\_dir, cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, pair and 8 more neither it nor the side it is compared with has a value, so none of its values is tested there. It agrees on empty, real\_small\_glottolog\_chibchan and real\_small\_go\_slim, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gb_d_separated</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.is_d_separator(M, 0, n - 1, {1})</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/traversal_b.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/traversal_b.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gb_d_separated</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/traversal_b_networkx_oracle.py">traversal_b_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/gb_d_separated.csv">complete5_dir</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Find minimal d separator {#cat_d_find_minimal_separator}

Measure id: `cat_d_find_minimal_separator`. Original family: Components and connectivity.

<p><strong>Definition.</strong> Documented for NetworkX as finding a minimal d-separator; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_d_find_minimal_separator-networkx">details</a></td><td><code>find_minimal_d_separator</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_d_find_minimal_separator-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Is minimal d separator {#cat_d_is_minimal_separator}

Measure id: `cat_d_is_minimal_separator`. Original family: Components and connectivity.

<p><strong>Definition.</strong> Documented for NetworkX as testing minimality of a d-separator; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_d_is_minimal_separator-networkx">details</a></td><td><code>is_minimal_d_separator</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_d_is_minimal_separator-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
