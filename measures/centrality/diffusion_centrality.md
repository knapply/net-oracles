---
title: "Diffusion centrality and diffusion degree"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Diffusion centrality and diffusion degree {#concept-top}

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `diffusion_centrality`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(A\)</td><td>adjacency matrix: \(A_{uv}\) is the number of edges from \(u\) to \(v\), or their total weight for a weighted graph</td></tr><tr><td>\(q\)</td><td>probability that a node passes information to a neighbour</td></tr><tr><td>\(T\)</td><td>number of rounds</td></tr><tr><td>\(\lambda_v\)</td><td>propagation probability of node \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Expected number of times a piece of news from a node is heard, over all nodes, when each tie passes it on with a fixed probability in each of T rounds (Banerjee et al. 2013). A node that hears it again counts again.

*Definition partly written:* The diffusion-efficiency entry and the second tool's function of the same name are described by name and documentation summary only.

<div class="formula-block"><p class="formula-name"><strong>Diffusion centrality (Banerjee et al. 2013)</strong> <span class="applies">applies to: any, weighted</span></p><div class="formula">\[\mathrm{DC}(v)=\Bigl[\sum_{t=1}^{T}(qA)^{t}\,\mathbf 1\Bigr]_v\]</div><p class="formula-where">Expected total number of times the nodes hear a piece of news that starts at \(v\), in \(T\) rounds in which each tie passes it on with probability \(q\). A node that hears it several times is counted each time, and \(v\) itself is counted when it comes back, so the value can exceed the number of nodes; it is not the expected number of nodes reached. The tool takes \(P=qA\) as input and \(T\) defaults to the network size.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Diffusion degree (Pal et al. 2014)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[\mathrm{DD}(v)=\lambda_v k^{\mathrm{out}}(v)+\sum_{u\in N^{\mathrm{out}}(v)}\lambda_u k^{\mathrm{out}}(u)\]</div><p class="formula-where">As described in the documentation: the contribution of the node itself plus that of its neighbours, each a propagation probability times degree; \(\lambda\) defaults to 1.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_diffusion">Diffusion</a></td><td><code>cat_diffusion</code></td><td>2</td><td>Diffusion centrality of one tool (formula one); another tool's function of the same name is a heat-diffusion computation and is a different quantity.</td></tr><tr><td><a href="#cat_degree_diffusion">Diffusion degree</a></td><td><code>cat_degree_diffusion</code></td><td>1</td><td>Diffusion degree, second formula.</td></tr><tr><td><a href="#cat_diffusion_efficiency">Diffusion efficiency</a></td><td><code>cat_diffusion_efficiency</code></td><td>1</td><td>Pairwise diffusion efficiency, the inverse of mean first-passage time of a random walk (Goni et al. 2014); a different quantity grouped here by the catalogue.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sknetwork.html">scikit-network</a></th><th><a href="../../tools/bct.html">BCT (Octave)</a></th><th><a href="../../tools/keyplayer.html">keyplayer</a></th><th><a href="../../tools/centiserve.html">centiserve</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Diffusion centrality 0 without edges; diffusion degree 0 with \(\lambda\)-weighted degree 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All scores 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is a diagonal entry of \(A\) and feeds back into the sum.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">\(A\) counts parallel edges.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(T\) a positive integer, \(q\in[0,1]\); the series is finite so it converges for any \(q\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [banerjee2013diffusion](../../references.html#banerjee2013diffusion) Banerjee, A.; Chandrasekhar, A.G.; Duflo, E.; Jackson, M.O. (2013) The Diffusion of Microfinance. *Science*, 341(6144), 1236498. doi:10.1126/science.1236498
- [pal2014centrality](../../references.html#pal2014centrality) Pal, S.K.; Kundu, S.; Murthy, C.A. (2014) Centrality Measures, Upper Bound, and Influence Maximization in Large Scale Directed Social Networks. *Fundamenta Informaticae*, 130(3), 317–342.
- [goni2014resting](../../references.html#goni2014resting) Goñi, J.; van den Heuvel, M.P.; Avena-Koenigsberger, A. et al. (2014) Resting-Brain Functional Connectivity Predicted by Analytic Measures of Network Communication. *Proceedings of the National Academy of Sciences*, 111(2), 833–838. doi:10.1073/pnas.1315529111
- [an2016keyplayer](../../references.html#an2016keyplayer) An, W.; Liu, Y.H. (2016) keyplayer: An R Package for Locating Key Players in Social Networks. *The R Journal*, 8(1), 257–268. doi:10.32614/RJ-2016-018

## Diffusion {#cat_diffusion}

Measure id: `cat_diffusion`. Original family: Centrality.

<p><strong>Definition.</strong> Diffusion centrality of one tool (formula one); another tool's function of the same name is a heat-diffusion computation and is a different quantity.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sknetwork.html">scikit-network</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_diffusion-sknetwork">details</a></td><td><code>Diffusion; diffusion</code></td><td>API listing</td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_diffusion-keyplayer">details</a></td><td><code>diffusion</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_diffusion-sknetwork"></a>**[scikit-network](../../tools/sknetwork.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. scikit-network 0.33.5 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: scikit-network public classes and functions.
- <a id="why-cat_diffusion-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. keyplayer 1.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package keyplayer: exported functions and help titles.

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [tool_sknetwork](../../references.html#tool_sknetwork)

## Diffusion degree {#cat_degree_diffusion}

Measure id: `cat_degree_diffusion`. Original family: Centrality.

<p><strong>Definition.</strong> Diffusion degree, second formula.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/centiserve.html">centiserve</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_degree_diffusion-centiserve">details</a></td><td><code>diffusion.degree</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_degree_diffusion-centiserve"></a>**[centiserve](../../tools/centiserve.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. centiserve 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package centiserve: exported functions and help titles.

**Tools cited:** [jalili2015centiserver](../../references.html#jalili2015centiserver)

## Diffusion efficiency {#cat_diffusion_efficiency}

Measure id: `cat_diffusion_efficiency`. Original family: Centrality.

<p><strong>Definition.</strong> Pairwise diffusion efficiency, the inverse of mean first-passage time of a random walk (Goni et al. 2014); a different quantity grouped here by the catalogue.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_diffusion_efficiency-bct">details</a></td><td><code>diffusion_efficiency</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_diffusion_efficiency-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).

**Tools cited:** [rubinov2010complex](../../references.html#rubinov2010complex)
{% endraw %}
