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

Random walks. Entries grouped here: Random walk generation and sampling; Random walks.

*Definition partly written:* The documented tool entries are not specified beyond their names (walk length, restart rule, sampling scheme not recorded).

<div class="formula-block"><p class="formula-name"><strong>Simple random walk (Kemeny and Snell 1960)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\Pr(X_{t+1}=v\mid X_t=u)=\frac{w(u,v)}{\sum_{x}w(u,x)}\]</div><p class="formula-where">Move along an out-edge chosen in proportion to its weight (uniformly if unweighted); not defined at a node without out-edges.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Biased second-order walk (Grover and Leskovec 2016)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\Pr(X_{t+1}=x\mid X_t=v,X_{t-1}=u)\propto\alpha_{pq}(u,x)\,w(v,x),\quad \alpha_{pq}=\begin{cases}1/p&amp;d_{ux}=0\\1&amp;d_{ux}=1\\1/q&amp;d_{ux}=2\end{cases}\]</div><p class="formula-where">Return parameter \(p\) and in-out parameter \(q\) bias the step by the distance \(d_{ux}\) of the candidate from the previous node; \(p=q=1\) is the simple walk.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#random_walk_sampling">Random walk generation and sampling</a></td><td><code>random_walk_sampling</code></td><td>3</td><td>Walks used to sample nodes or edges (visit counts, subgraph samples); the sampling scheme is a property of the tool.</td></tr><tr><td><a href="#random_walk">Random walks</a></td><td><code>random_walk</code></td><td>3</td><td>Walks drawn from the simple (or biased) transition rule; the results depend on the random seed.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without out-edges has no next step: the walk stops, restarts or stays, which the transition formula does not decide.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is a possible step \(u\to u\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights bias the step in proportion; zero-weight edges are never taken, and negative weights are outside the definition.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Out-edges only for directed input.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## Random walk generation and sampling {#random_walk_sampling}

**Not established for every form.** `rws_nodes_weighted`: the reference is the same on every network, so a match says nothing about the tool.

**One source on some networks:** `rws_nodes` on 23 of 37, `rws_visits_weighted` on 2 of 12.

Measure id: `random_walk_sampling`. Original family: Traversal, trees and DAGs.

**Definition.** Random walk generation and sampling.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: a documented difference that no other side can judge. <a href="#why-random_walk_sampling-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-random_walk_sampling-jgrapht">details</a></td><td><code>RandomWalkVertexIterator</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-random_walk_sampling-boost">details</a></td><td><code>loop_erased_random_walk</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-random_walk_sampling-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> No checked state for NetworkX: the cross-tool agreement lane on reference pack 2026.12.6 has no judged row that supports one. The manifest documents a difference on multi\_loops\_dir/rws\_visits, multi\_loops\_und/rws\_visits and real\_small\_go\_slim/rws\_visits, and no other side judges it there; its value equals the reference on complete5\_dir/rws\_nodes, complete6/rws\_nodes, cycle7\_dir/rws\_nodes, davis\_twomode/rws\_nodes, florentine/rws\_nodes, gnp\_dir\_dense/rws\_nodes and 17 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula, so the two are one source and their equality is no agreement; its value equals the others' on les\_miserables/rws\_nodes\_weighted, real\_small\_activsg200/rws\_nodes\_weighted, real\_small\_osm\_village/rws\_nodes\_weighted, real\_small\_state\_migration/rws\_nodes\_weighted, real\_weights\_dir/rws\_nodes\_weighted, real\_weights\_und/rws\_nodes\_weighted and 3 more, but there the reference is one constant on every fixture (harness/constant\_references.tsv), so agreeing on it says nothing about the input; it agrees on 47 units.
- <a id="why-random_walk_sampling-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. JGraphT 1.5.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*)); API names: RandomWalkVertexIterator.
- <a id="why-random_walk_sampling-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. Boost Graph Library 1.90 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits); API names: loop\_erased\_random\_walk.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [siek2002boost](../../references.html#siek2002boost)

## Random walks {#random_walk}

**Not established for every form.** `rw_valid`, `rw_valid_weighted`: the reference is the same on every network, so a match says nothing about the tool.

**One source on some networks:** `rw_end_weighted` on 2 of 12.

Measure id: `random_walk`. Original family: Traversal, trees and DAGs.

**Definition.** Random walks.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td><code>generate_random_paths; random_walk</code></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-random_walk-igraph">details</a></td><td><code>random_edge_walk; random_walk</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td><code>random_walk</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-random_walk-rustworkx">details</a></td><td><code>digraph_generate_random_path; generate_random_path; graph_generate_random_path</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-random_walk-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. igraph (R) 2.3.4 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (R package igraph: exported functions and help titles); API names: random\_edge\_walk; random\_walk.
- <a id="why-random_walk-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. rustworkx 0.18.1 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (rustworkx public functions and generators); API names: digraph\_generate\_random\_path; generate\_random\_path; graph\_generate\_random\_path.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
