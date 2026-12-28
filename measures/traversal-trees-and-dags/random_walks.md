---
title: "Random walks"
layout: default
parent: "Traversal, trees and DAGs"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Random walks {#concept-top}

Family: [Traversal, trees and DAGs](index.html). Subfamily: Traversal and orderings. Concept id: `random_walks`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(W=(X_0,X_1,\dots)\)</td><td>random walk on the graph</td></tr><tr><td>\(p,q\)</td><td>return and in-out parameters of a biased walk</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The documented tool entries are not specified beyond their names (walk length, restart rule, sampling scheme not recorded).

<div class="formula-block"><p class="formula-name"><strong>Simple random walk (Kemeny and Snell 1960)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\Pr(X_{t+1}=v\mid X_t=u)=\frac{w(u,v)}{\sum_{x}w(u,x)}\]</div><p class="formula-where">Move along an out-edge chosen in proportion to its weight (uniformly if unweighted); not defined at a node without out-edges.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Biased second-order walk (Grover and Leskovec 2016)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\Pr(X_{t+1}=x\mid X_t=v,X_{t-1}=u)\propto\alpha_{pq}(u,x)\,w(v,x),\quad \alpha_{pq}=\begin{cases}1/p&amp;d_{ux}=0\\1&amp;d_{ux}=1\\1/q&amp;d_{ux}=2\end{cases}\]</div><p class="formula-where">Return parameter \(p\) and in-out parameter \(q\) bias the step by the distance \(d_{ux}\) of the candidate from the previous node; \(p=q=1\) is the simple walk.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#random_walk_sampling">Random walk generation and sampling</a></td><td><code>random_walk_sampling</code></td><td>3</td><td>Walks used to sample nodes or edges (visit counts, subgraph samples); the sampling scheme is a property of the tool.</td></tr><tr><td><a href="#random_walk">Random walks</a></td><td><code>random_walk</code></td><td>3</td><td>Walks drawn from the simple (or biased) transition rule; the results depend on the random seed.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without out-edges has no next step: the walk stops, restarts or stays, which the transition formula does not decide.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is a possible step \(u\to u\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights bias the step in proportion; zero-weight edges are never taken, and negative weights are outside the definition.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Out-edges only for directed input.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [kemeny1960finite](../../references.html#kemeny1960finite) Kemeny, J.G.; Snell, J.L. (1960) Finite Markov Chains.
- [grover2016node2vec](../../references.html#grover2016node2vec) Grover, A.; Leskovec, J. (2016) node2vec: Scalable Feature Learning for Networks. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 855–864. doi:10.1145/2939672.2939754

## Random walk generation and sampling {#random_walk_sampling}

**Not established for every form.** `rws_nodes_weighted`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `rws_nodes` on 23 of 41.

Measure id: `random_walk_sampling`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> Walks used to sample nodes or edges (visit counts, subgraph samples); the sampling scheme is a property of the tool.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_walk_sampling-jgrapht">details</a></td><td><code>RandomWalkVertexIterator</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_walk_sampling-boost">details</a></td><td><code>loop_erased_random_walk</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>rws_nodes</code>, <code>rws_nodes_weighted</code>, <code>rws_visits</code>, <code>rws_visits_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-random_walk_sampling-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).
- <a id="why-random_walk_sampling-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Boost Graph Library 1.92 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [siek2002boost](../../references.html#siek2002boost)

## Random walks {#random_walk}

**Not established for every form.** `rw_valid`, `rw_valid_weighted`: the reference is the same on every network, so a match says nothing about the tool.

Measure id: `random_walk`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> Walks drawn from the simple (or biased) transition rule; the results depend on the random seed.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>generate_random_paths; random_walk</code></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_walk-igraph">details</a></td><td><code>random_edge_walk; random_walk</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): An undirected self-loop is two of the ways out of its node to igraph, one to the entry. <em>(reason incomplete)</em> <a href="#why-random_walk-pyigraph">details</a></td><td><code>random_walk</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_walk-rustworkx">details</a></td><td><code>digraph_generate_random_path; generate_random_path; graph_generate_random_path</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>rw_end</code>, <code>rw_end_weighted</code>, <code>rw_valid</code>, <code>rw_valid_weighted</code></li>
<li>igraph (Python): <code>rw_end</code>, <code>rw_end_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-random_walk-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-random_walk-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> An undirected self-loop is two of the ways out of its node to igraph, one to the entry. Without such a loop the two agree. igraph (Python) 1.0.0 was run. Of 54 comparisons with the reference value 52 agree and 2 differ, on cut\_node\_multi. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-random_walk-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>rw_end</code></td><td>igraph (Python)</td><td>any</td><td>differs</td><td>loops</td><td></td><td>abs 0.025, rel 0</td><td><code>share of the end nodes of 20000 walks g.random_walk(0, 4, mode = 'out', stuck = 'return') (random.seed(1))</code></td><td>An undirected self-loop is two of the ways out of its node to igraph, one to the entry. Without such a loop the two agree.</td></tr><tr><td><code>rw_end_weighted</code></td><td>igraph (Python)</td><td>any</td><td>differs</td><td>loops, (no value) negative_weights</td><td></td><td>abs 0.025, rel 0</td><td><code>as rw_end with weights = the arc weights; edges of weight 0, which are never taken, are left out</code></td><td>An undirected self-loop is two of the ways out of its node to igraph, one to the entry. Without such a loop the two agree.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/random_walks.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/random_walks.yaml); [harness/golden/pyigraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/pyigraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>rw_end</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/karate/rw_end.csv">karate</a></td></tr><tr><td><code>rw_end_weighted</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/cut_node_multi/rw_end_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
