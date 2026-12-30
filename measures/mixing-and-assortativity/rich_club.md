---
title: "Rich club"
layout: default
parent: "Mixing and assortativity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Rich club {#concept-top}

Family: [Mixing and assortativity](index.html). Subfamily: Rich club. Concept id: `rich_club`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(k_i\)</td><td>degree of node \(i\)</td></tr><tr><td>\(V_{&gt;k}=\{i:k_i&gt;k\}\)</td><td>the nodes richer than \(k\)</td></tr><tr><td>\(N_{&gt;k}=|V_{&gt;k}|\)</td><td>their number</td></tr><tr><td>\(E_{&gt;k}\)</td><td>number of edges among the nodes of \(V_{&gt;k}\)</td></tr><tr><td>\(\phi_{\mathrm{rand}}(k)\)</td><td>average rich-club coefficient of degree-preserving randomizations of the graph (Maslov and Sneppen 2002 rewiring)</td></tr></tbody></table></div>

## Definition {#concept-definition}

How densely the nodes of degree above k are tied to each other, for every k; often divided by the same figure in random networks with the same degrees.

*Definition partly written:* The two weighted variants are documented only (tnet), with no formula in the sources checked.

<div class="formula-block"><p class="formula-name"><strong>Rich-club coefficient (Zhou and Mondragon 2004)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\phi(k)=\frac{2E_{&gt;k}}{N_{&gt;k}(N_{&gt;k}-1)}\]</div><p class="formula-where">Density of the subgraph induced by nodes of degree greater than \(k\). Defined only when \(N_{&gt;k}\ge2\); undirected simple graphs.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Normalized rich-club coefficient (Colizza et al. 2006)</strong> <span class="applies">applies to: undirected, simple, normalized</span></p><div class="formula">\[\rho(k)=\frac{\phi(k)}{\phi_{\mathrm{rand}}(k)}\]</div><p class="formula-where">Ratio to the value in a null model with the same degrees; \(\rho&gt;1\) indicates rich-club ordering. Depends on the randomization (number of rewired graphs and the random draws).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#rich_club">Rich club</a></td><td><code>rich_club</code></td><td>3</td><td>The coefficient \(\phi(k)\) for every degree \(k\), optionally normalized to \(\rho(k)\) by averaging randomizations (the normalized form is stochastic).</td></tr><tr><td><a href="#cat_richclub_weighted">Weighted richclub</a></td><td><code>cat_richclub_weighted</code></td><td>1</td><td>Weighted rich-club coefficient as documented for tnet (not run); the weighted definition is not recorded in the sources.</td></tr><tr><td><a href="#cat_local_richclub_weighted">Weighted richclub local</a></td><td><code>cat_local_richclub_weighted</code></td><td>1</td><td>Weighted local rich-club coefficient as documented for the R package tnet (not run); its definition is not recorded in the sources.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/bct.html">BCT (Octave)</a></th><th><a href="../../tools/tnet.html">tnet</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">For \(k\) such that fewer than two nodes have degree above \(k\), the denominator is 0: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No node has degree above 0: \(N_{&gt;k}=0\) for every \(k\ge0\): not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The definition is for simple graphs; loops are not edges between two distinct rich nodes.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The definition is for simple graphs; parallel edges are not part of \(E_{&gt;k}\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(\phi(k)=1\) whenever \(N_{&gt;k}\ge2\); for the complete graph \(N_{&gt;k}=0\) for \(k\ge n-1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Many nodes share a degree; \(V_{&gt;k}\) is a strict inequality, so ties at the threshold fall outside the club.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">The normalized form needs a null-model ensemble; with too few randomizations or an unrewirable graph \(\phi_{\mathrm{rand}}\) can be 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [zhou2004rich](../../references.html#zhou2004rich) Zhou, S.; Mondragón, R.J. (2004) The Rich-Club Phenomenon in the Internet Topology. *IEEE Communications Letters*, 8(3), 180–182. doi:10.1109/LCOMM.2004.823426
- [colizza2006detecting](../../references.html#colizza2006detecting) Colizza, V.; Flammini, A.; Serrano, M.Á.; Vespignani, A. (2006) Detecting Rich-Club Ordering in Complex Networks. *Nature Physics*, 2(2), 110–115. doi:10.1038/nphys209
- [maslov2002specificity](../../references.html#maslov2002specificity) Maslov, S.; Sneppen, K. (2002) Specificity and Stability in Topology of Protein Networks. *Science*, 296(5569), 910–913. doi:10.1126/science.1065103

## Rich club {#rich_club}

**One source on some networks:** `rich_club_normalized` on 3 of 11.

Measure id: `rich_club`. Original family: Generators and rewiring.

**Definition.** Rich-club coefficient of an undirected network for every degree, optionally normalized by degree-preserving randomizations.

<p><strong>What is computed.</strong> The coefficient \(\phi(k)\) for every degree \(k\), optionally normalized to \(\rho(k)\) by averaging randomizations (the normalized form is stochastic).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition (1 of 2 entries); other tools only (1 of 2 entries)</td><td></td><td><code>rich_club_coefficient</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>other tools only</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-rich_club-pyigraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-rich_club-bct">details</a></td><td><code>rich_club_bd; rich_club_bu; rich_club_wd; rich_club_wu</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>rich_club</code>, <code>rich_club_normalized</code></li>
<li>igraph (Python): <code>rich_club_normalized</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-rich_club-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It is documented to differ on davis\_twomode, gnp\_und\_dense, gnp\_und\_sparse, les\_miserables, multi\_loops\_und, real\_weights\_und and 6 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on complete6, cut\_node\_multi and real\_small\_senate\_month. Of 8 comparisons with the reference value 8 agree and 0 differ.
- <a id="why-rich_club-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>rich_club</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) loops</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.rich_club_coefficient(G, normalized = False)</code></td><td>The coefficient is defined on simple graphs (Zhou and Mondragon 2004): a self-loop is no tie between two members of the club, and NetworkX refuses it.</td></tr><tr><td><code>rich_club_normalized</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) loops</td><td>normalization</td><td>abs 1e-12, rel 1e-09</td><td><code>nx.rich_club_coefficient(G, normalized = True, Q = 20, n_samples = 200, seed = 7)</code></td><td>as for small_world_sigma (the normalization averages 200 rewired graphs)</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/rewiring.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/rewiring.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>rich_club</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/rewiring_networkx_oracle.py">rewiring_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/rich_club.csv">karate</a></td></tr><tr><td><code>rich_club_normalized</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/rewiring_networkx_oracle.py">rewiring_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/rich_club_normalized.csv">karate</a></td></tr></tbody></table></div>

**References:** [colizza2006detecting](../../references.html#colizza2006detecting), [maslov2002specificity](../../references.html#maslov2002specificity), [zhou2004rich](../../references.html#zhou2004rich)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [rubinov2010complex](../../references.html#rubinov2010complex)

## Weighted richclub {#cat_richclub_weighted}

Measure id: `cat_richclub_weighted`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Weighted rich-club coefficient as documented for tnet (not run); the weighted definition is not recorded in the sources.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tnet.html">tnet</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_richclub_weighted-tnet">details</a></td><td><code>weighted_richclub_tm; weighted_richclub_w</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_richclub_weighted-tnet"></a>**[tnet](../../tools/tnet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. tnet 3.0.16 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package tnet: exported functions and help titles.

**Tools cited:** [opsahl2010node](../../references.html#opsahl2010node)

## Weighted richclub local {#cat_local_richclub_weighted}

Measure id: `cat_local_richclub_weighted`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Weighted local rich-club coefficient as documented for the R package tnet (not run); its definition is not recorded in the sources.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tnet.html">tnet</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_local_richclub_weighted-tnet">details</a></td><td><code>weighted_richclub_local_w</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_local_richclub_weighted-tnet"></a>**[tnet](../../tools/tnet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. tnet 3.0.16 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package tnet: exported functions and help titles.

**Tools cited:** [opsahl2010node](../../references.html#opsahl2010node)
{% endraw %}
