---
title: "Centroid centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Centroid centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Distance-based. Concept id: `centroid_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(d(s,t)\)</td><td>length of a shortest path from \(s\) to \(t\): number of edges, or the total of the edge lengths for a weighted graph; \(\infty\) if \(t\) cannot be reached from \(s\)</td></tr><tr><td>\(\gamma_v(w)\)</td><td>number of nodes closer to \(v\) than to \(w\): \(|\{u:\ d(v,u)&lt;d(w,u)\}|\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Centroid value (Scardoni et al. 2009)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[C_{\mathrm{cen}}(v)=\min_{w\ne v}\bigl(\gamma_v(w)-\gamma_w(v)\bigr)\]</div><p class="formula-where">Worst-case advantage of \(v\) over a competitor \(w\) in the number of nodes it is strictly closer to; high values mean \(v\) is closer to many nodes than any rival.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_centroid">Centroid</a></td><td><code>cat_centroid</code></td><td>1</td><td>The formula above.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/centiserve.html">centiserve</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Not defined: the minimum over an empty set of competitors \(w\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">Whether \(u=v\) and \(u=w\) are counted in \(\gamma\) is not stated in the definition; if they are, \(\gamma_v(w)=\gamma_w(v)=1\) and the value is 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Infinite distances make \(d(v,u)&lt;d(w,u)\) true for nodes of \(v\)'s component and false otherwise; the definition does not exclude such pairs.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Nodes at equal distance from \(v\) and \(w\) are counted for neither (strict inequality).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">The centre is strictly closer than any leaf \(w\) to every node except \(w\) (equidistant or farther), so its value is positive and the leaves' values are negative.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Two nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [scardoni2009centiscape](../../references.html#scardoni2009centiscape) Scardoni, G.; Petterlini, M.; Laudanna, C. (2009) Analyzing Biological Network Parameters with CentiScaPe. *Bioinformatics*, 25(21), 2857–2859. doi:10.1093/bioinformatics/btp517
- [grabler2012centilib](../../references.html#grabler2012centilib) Gräbler, J.; Koschuetzki, D.; Schreiber, F. (2012) CentiLib: Comprehensive Analysis and Exploration of Network Centralities. *Bioinformatics*, 28(8), 1178–1179.

## Centroid {#cat_centroid}

Measure id: `cat_centroid`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The formula above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/centiserve.html">centiserve</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_centroid-centiserve">details</a></td><td><code>centroid</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_centroid-centiserve"></a>**[centiserve](../../tools/centiserve.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. centiserve 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package centiserve: exported functions and help titles.

**Tools cited:** [jalili2015centiserver](../../references.html#jalili2015centiserver)
{% endraw %}
