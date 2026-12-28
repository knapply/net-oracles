---
title: "Edge percolated component"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Edge percolated component {#concept-top}

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `epc`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(p\)</td><td>probability that an edge is removed (default 0.5 in the tool's documentation)</td></tr><tr><td>\(c(u,v)\)</td><td>percolated connectivity: the fraction of random edge-deleted copies of \(G\) in which \(u\) and \(v\) are still connected</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Edge percolated component (Lin et al. 2008)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\mathrm{EPC}(v)=\sum_{u\in V}c(v,u)\]</div><p class="formula-where">Expected size of the component of \(v\) after each edge is removed independently with probability \(p\); estimated from a number of random copies (1000 in the documentation), so values are random.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_epc">Epc</a></td><td><code>cat_epc</code></td><td>1</td><td>The formula above, estimated by simulation.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/centiserve.html">centiserve</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(\mathrm{EPC}=1\) if \(c(v,v)=1\) is included in the sum, 0 otherwise; the definition does not state whether \(u=v\) is summed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">Its component is always itself: the smallest value.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Components never merge, so \(c=0\) across components.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(p\in[0,1]\); \(p=1\) leaves no edges, \(p=0\) leaves the original components.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [lin2008hubba](../../references.html#lin2008hubba) Lin, C.Y.; Chin, C.H.; Wu, H.H.; Chen, S.H.; Ho, C.W.; Ko, M.T. (2008) Hubba: Hub Objects Analyzer, a Framework of Interactome Hubs Identification for Network Biology. *Nucleic Acids Research*, 36(suppl\_2), W438–W443.
- [jalili2015centiserver](../../references.html#jalili2015centiserver) Jalili, M.; Salehzadeh-Yazdi, A.; Asgari, Y.; Arab, S.S.; Yaghmaie, M.; Ghavami, B. et al. (2015) CentiServer: A Comprehensive Resource, Web-Based Application and R Package for Centrality Analysis. *PLOS ONE*, 10(11), e0143111. doi:10.1371/journal.pone.0143111

## Epc {#cat_epc}

Measure id: `cat_epc`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The formula above, estimated by simulation.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/centiserve.html">centiserve</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_epc-centiserve">details</a></td><td><code>epc</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_epc-centiserve"></a>**[centiserve](../../tools/centiserve.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. centiserve 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package centiserve: exported functions and help titles.

**Tools cited:** [jalili2015centiserver](../../references.html#jalili2015centiserver)
{% endraw %}
