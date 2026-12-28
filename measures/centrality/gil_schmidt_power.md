---
title: "Gil-Schmidt power index"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Gil-Schmidt power index {#concept-top}

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `gil_schmidt_power`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(d(s,t)\)</td><td>length of a shortest path from \(s\) to \(t\): number of edges, or the total of the edge lengths for a weighted graph; \(\infty\) if \(t\) cannot be reached from \(s\)</td></tr><tr><td>\(R(v)\)</td><td>nodes reachable from \(v\), \(v\) excluded</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Gil-Schmidt power index (Gil and Schmidt 1996)</strong> <span class="applies">applies to: any, normalized</span></p><div class="formula">\[P(v)=\frac{\sum_{i\in R(v)}1/d(v,i)}{|R(v)|}\qquad (P(v)=0\text{ if }R(v)=\emptyset)\]</div><p class="formula-where">Mean inverse distance over the reachable nodes: 1 when \(v\) is adjacent to every node it reaches; the smallest nonzero value is \(1/(n-1)\). Without normalization the sum \(\sum_{i\in R(v)}1/d(v,i)\) is returned (Sinclair 2009 discusses its centralization).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_gilschmidt">Gilschmidt</a></td><td><code>cat_gilschmidt</code></td><td>1</td><td>The formula above, normalized by \(|R(v)|\) by default.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(P=0\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">\(P=0\) by definition.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Defined: only reachable nodes enter.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Out-reachable set; sinks score 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The diagonal has no effect.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Distances do not change.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [gil1996mexican](../../references.html#gil1996mexican) Gil-Mendieta, J.; Schmidt, S. (1996) The Origin of the Mexican Network of Power. Proceedings of the International Social Network Conference, Charleston, SC
- [sinclair2007centralization](../../references.html#sinclair2007centralization) Sinclair, P.A. (2009) Network Centralization with the Gil Schmidt Power Centrality Index. *Social Networks*, 31(3), 214–219. doi:10.1016/j.socnet.2009.04.004

## Gilschmidt {#cat_gilschmidt}

Measure id: `cat_gilschmidt`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The formula above, normalized by \(|R(v)|\) by default.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_gilschmidt-sna">details</a></td><td><code>gilschmidt</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_gilschmidt-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. sna 2.8 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package sna: exported functions and help titles.

**Tools cited:** [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
