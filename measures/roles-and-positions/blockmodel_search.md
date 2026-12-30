---
title: "Direct blockmodel search"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Direct blockmodel search {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Blockmodels. Concept id: `blockmodel_search`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(\mathcal P\)</td><td>a partition of the nodes into \(k\) groups, none of them empty</td></tr><tr><td>\(R,S\)</td><td>two groups, with \(r\) and \(s\) nodes; the block \((R,S)\) holds the ties from \(R\) to \(S\)</td></tr><tr><td>\(t\)</td><td>number of ties in the block</td></tr><tr><td>\(p_r,p_c\)</td><td>number of rows and of columns of the block that hold a tie</td></tr><tr><td>\(\mathcal B\)</td><td>the block types that are allowed</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The criterion and the search are written for the binary approach with the block types used here. The other approaches (valued, sum of squares) and block types are not.

<div class="formula-block"><p class="formula-name"><strong>Criterion of a partition</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P(\mathcal P)=\sum_{R,S}\ \min_{B\in\mathcal B}\delta_B(R,S)\]</div><p class="formula-where">Every block takes the allowed type with the fewest inconsistencies (Doreian, Batagelj and Ferligoj 2005).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Inconsistencies of a block</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\delta_{\text{null}}=t,\quad\delta_{\text{complete}}=rs-t,\quad\delta_{\text{regular}}=(s-p_c)\,r+(r-p_r)\,p_c\]</div><p class="formula-where">In a null or complete block on the diagonal the ties of nodes to themselves are counted apart: the smaller of the number that are there and the number that are not.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Search</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathcal P^{*}=\arg\min_{\mathcal P}P(\mathcal P)\]</div><p class="formula-where">The least value is unique; several partitions may attain it. A search that does not try them all may stop at a larger value.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#blockmodel_search">Direct blockmodel search (structural, regular, generalised block types)</a></td><td><code>blockmodel_search</code></td><td>2</td><td>The least criterion found for 2 or 3 groups, with structural (null, complete), regular (null, regular) or generalised block types.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/blockmodeling.html">blockmodeling</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Every block is null: criterion 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(k\) must not be larger than \(n\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">The partition is not unique; the criterion is.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">The binary approach needs a rule for what counts as a tie, and the definition fixes none; the reference value takes an arc of positive weight.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [doreian2005generalized](../../references.html#doreian2005generalized) Doreian, P.; Batagelj, V.; Ferligoj, A. (2005) Generalized Blockmodeling. doi:10.1017/CBO9780511584176
- [ziberna2007generalized](../../references.html#ziberna2007generalized) Žiberna, A. (2007) Generalized Blockmodeling of Valued Networks. *Social Networks*, 29(1), 105–126. doi:10.1016/j.socnet.2006.04.002

## Direct blockmodel search (structural, regular, generalised block types) {#blockmodel_search}

**Not established for every form.** `blockmodel_search_generalized_k3`, `blockmodel_search_regular`, `blockmodel_search_structural`, `blockmodel_search_structural_k3`: only a limit is compared, and two independent sources give the same one.

Measure id: `blockmodel_search`. Original family: Roles and positions.

<p><strong>Definition.</strong> The least criterion found for 2 or 3 groups, with structural (null, complete), regular (null, regular) or generalised block types.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-blockmodel_search-ucinet">details</a></td><td></td><td>published documentation</td></tr><tr><td><a href="../../tools/blockmodeling.html">blockmodeling</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): A search shows no partition to be the best: its number is held to the least criterion where every partition is recounted, on the fixtures of at most 12 nodes that have a node for each cluster. <em>(reason incomplete)</em> <a href="#why-blockmodel_search-blockmodeling">details</a></td><td><code>optParC; optRandomParC</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>blockmodeling: <code>blockmodel_least_generalized_k3</code>, <code>blockmodel_least_regular</code>, <code>blockmodel_least_structural</code>, <code>blockmodel_least_structural_k3</code>, <code>blockmodel_search_generalized_k3</code>, <code>blockmodel_search_regular</code>, <code>blockmodel_search_structural</code>, <code>blockmodel_search_structural_k3</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-blockmodel_search-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-blockmodel_search-blockmodeling"></a>**[blockmodeling](../../tools/blockmodeling.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> A search shows no partition to be the best: its number is held to the least criterion where every partition is recounted, on the fixtures of at most 12 nodes that have a node for each cluster. blockmodeling 1.1.8 was run. Of 158 comparisons with the reference value 50 agree and 108 differ, on davis\_twomode, florentine, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense, gnp\_und\_sparse and 21 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [ziberna2007generalized](../../references.html#ziberna2007generalized)
{% endraw %}
