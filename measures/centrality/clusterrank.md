---
title: "ClusterRank"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# ClusterRank {#concept-top}

Family: [Centrality](index.html). Subfamily: Spectral and walk-based. Concept id: `clusterrank`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(\tau_i\)</td><td>neighbours of \(i\)</td></tr><tr><td>\(c_i\)</td><td>local clustering coefficient of \(i\)</td></tr><tr><td>\(k^{\mathrm{out}}_j\)</td><td>out-degree of \(j\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>ClusterRank (Chen et al. 2013)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[s_i=f(c_i)\sum_{j\in\tau_i}\bigl(k^{\mathrm{out}}_j+1\bigr),\qquad f(c)=10^{-c}\]</div><p class="formula-where">Sum over the neighbours of their out-degree plus one (the neighbour itself), penalized by the node's own clustering: high clustering lowers the score.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_clusterrank">Clusterrank</a></td><td><code>cat_clusterrank</code></td><td>1</td><td>The formula above.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/centiserve.html">centiserve</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">\(s=0\) (empty sum).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(s=0\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The clustering coefficient and neighbour sets are defined on simple graphs.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Neighbour sets and degrees: parallel edges change \(k^{\mathrm{out}}\) but not \(\tau_i\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">The paper defines it for directed networks; undirected graphs are read as symmetric.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [chen2013clusterrank](../../references.html#chen2013clusterrank) Chen, D.B.; Gao, H.; Lü, L.; Zhou, T. (2013) Identifying Influential Nodes in Large-Scale Directed Networks: The Role of Clustering. *PLoS ONE*, 8(10), e77455. doi:10.1371/journal.pone.0077455

## Clusterrank {#cat_clusterrank}

Measure id: `cat_clusterrank`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The formula above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/centiserve.html">centiserve</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_clusterrank-centiserve">details</a></td><td><code>clusterrank</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_clusterrank-centiserve"></a>**[centiserve](../../tools/centiserve.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. centiserve 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package centiserve: exported functions and help titles.

**Tools cited:** [jalili2015centiserver](../../references.html#jalili2015centiserver)
{% endraw %}
