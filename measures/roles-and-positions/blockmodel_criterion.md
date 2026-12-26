---
title: "Blockmodel criterion function"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Blockmodel criterion function {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Blockmodels. Concept id: `blockmodel_criterion`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n_r,n_c\)</td><td>Rows and columns of a block.</td></tr><tr><td>\(s_t\)</td><td>Cells of the block that hold a tie.</td></tr><tr><td>\(s_d\)</td><td>Ties on the diagonal of a diagonal block.</td></tr><tr><td>\(p_r,p_c\)</td><td>Rows and columns that hold at least one tie.</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Criterion (Doreian, Batagelj and Ferligoj 2005)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P(C)=\sum_{B}\min_{T}\delta(B,T)\]</div><p class="formula-where">For a partition, the sum over the blocks of the fewest cells that disagree with an allowed ideal block type; 0 when every block is ideal.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Inconsistencies per block type</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\delta_{\text{null}}=s_t,\quad \delta_{\text{com}}=n_rn_c-s_t,\quad \delta_{\text{reg}}=(n_c-p_c)n_r+(n_r-p_r)p_c\]</div><p class="formula-where">On a diagonal block the diagonal is judged apart, at the smaller of \(s_d\) and \(n_r-s_d\), for null and complete blocks.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_c_crit_fun">Crit Fun C</a></td><td><code>cat_c_crit_fun</code></td><td>1</td><td>The criterion of a given partition for the block types null and complete (structural equivalence), null and regular (regular equivalence), or these with row-regular and column-regular.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/blockmodeling.html">blockmodeling</a></th></tr></thead><tbody><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">The criterion is binary: every arc is a tie whatever its weight, as in the density of blocks.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">A cell is tied or not: parallel edges count once.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Every block is a null block: 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [doreian2005generalized](../../references.html#doreian2005generalized) Doreian, P.; Batagelj, V.; Ferligoj, A. (2005) Generalized Blockmodeling. doi:10.1017/CBO9780511584176

## Crit Fun C {#cat_c_crit_fun}

**One source on some networks:** `blockmodel_criterion_generalized` on 1 of 37, `blockmodel_criterion_regular` on 2 of 37, `blockmodel_criterion_structural` on 3 of 37.

Measure id: `cat_c_crit_fun`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The criterion of a given partition for the block types null and complete (structural equivalence), null and regular (regular equivalence), or these with row-regular and column-regular.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/blockmodeling.html">blockmodeling</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_c_crit_fun-blockmodeling">details</a></td><td><code>critFunC</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>blockmodeling: <code>blockmodel_criterion_generalized</code>, <code>blockmodel_criterion_regular</code>, <code>blockmodel_criterion_structural</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_c_crit_fun-blockmodeling"></a>**[blockmodeling](../../tools/blockmodeling.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> blockmodeling 1.1.8 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [ziberna2007generalized](../../references.html#ziberna2007generalized)
{% endraw %}
