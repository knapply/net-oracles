---
title: "Markov centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Markov centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Spectral and walk-based. Concept id: `markov_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m_{sv}\)</td><td>mean first-passage time of a random walk from \(s\) to \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The exact weighting of the first-passage times is not stated in the documentation read.

<div class="formula-block"><p class="formula-name"><strong>Markov centrality (White and Smyth 2003)</strong> <span class="applies">applies to: any, connected</span></p><div class="formula">\[C_M(v)=\frac{n-1}{\sum_{s\ne v}m_{sv}}\]</div><p class="formula-where">Inverse of the mean first-passage time to \(v\) from all other nodes: nodes that are reached quickly by a random walk are central. The documentation describes it in words; weights on the starting nodes are not stated.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_markovcent">Markovcent</a></td><td><code>cat_markovcent</code></td><td>1</td><td>The formula above (the implementation takes its code from the SANTA package).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/centiserve.html">centiserve</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Not defined: no source.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">First-passage times between components are infinite.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">The walk never reaches an isolate: infinite time.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [white2003algorithms](../../references.html#white2003algorithms) White, S.; Smyth, P. (2003) Algorithms for Estimating Relative Importance in Networks. *Proceedings of the Ninth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 266–275.
- [cornish2014santa](../../references.html#cornish2014santa) Cornish, A.J.; Markowetz, F. (2014) SANTA: Quantifying the Functional Content of Molecular Networks. *PLOS Computational Biology*, 10(9), e1003808. doi:10.1371/journal.pcbi.1003808

## Markovcent {#cat_markovcent}

Measure id: `cat_markovcent`. Original family: Centrality.

<p><strong>Definition.</strong> The formula above (the implementation takes its code from the SANTA package).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/centiserve.html">centiserve</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_markovcent-centiserve">details</a></td><td><code>markovcent</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_markovcent-centiserve"></a>**[centiserve](../../tools/centiserve.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. centiserve 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package centiserve: exported functions and help titles.

**Tools cited:** [jalili2015centiserver](../../references.html#jalili2015centiserver)
{% endraw %}
