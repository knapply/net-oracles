---
title: "Symmetrize"
layout: default
parent: "Data transforms"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Symmetrize {#concept-top}

Family: [Data transforms](index.html). Subfamily: Matrix and tie transformations. Concept id: `symmetrize`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(X=(x_{uv})\)</td><td>square matrix, possibly asymmetric</td></tr><tr><td>\(Y=(y_{uv})\)</td><td>symmetrized matrix, \(y_{uv}=y_{vu}\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Methods are written from the names in the documented entries without a cited source; which methods each tool offers, and the default, are not recorded.

<div class="formula-block"><p class="formula-name"><strong>Maximum (union, 'or')</strong> <span class="applies">applies to: any</span></p><div class="formula">\[y_{uv}=\max(x_{uv},x_{vu})\]</div><p class="formula-where">Keeps a tie if present in either direction.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Minimum (intersection, 'and', strong)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[y_{uv}=\min(x_{uv},x_{vu})\]</div><p class="formula-where">Keeps a tie only if reciprocated.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Sum</strong> <span class="applies">applies to: any</span></p><div class="formula">\[y_{uv}=x_{uv}+x_{vu}\]</div><p class="formula-where">Adds the two directions.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Mean</strong> <span class="applies">applies to: any</span></p><div class="formula">\[y_{uv}=\tfrac12(x_{uv}+x_{vu})\]</div><p class="formula-where">Averages the two directions.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Upper or lower triangle</strong> <span class="applies">applies to: any</span></p><div class="formula">\[y_{uv}=x_{\min(u,v),\max(u,v)}\ \text{or}\ x_{\max(u,v),\min(u,v)}\]</div><p class="formula-where">Copies one triangle onto the other; depends on the node order.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#symmetrize_methods">Full symmetrize method set and dichotomize by density</a></td><td><code>symmetrize_methods</code></td><td>5</td><td>Collective entry for the full method set of a documented tool, with dichotomization by density.</td></tr><tr><td><a href="#cat_symmetrise">Symmetrise</a></td><td><code>cat_symmetrise</code></td><td>1</td><td>Symmetrization as listed by another documented tool; method not specified in the sources.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ergm.html">ergm (statnet)</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/tnet.html">tnet</a></th></tr></thead><tbody><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The diagonal satisfies \(y_{uu}=x_{uu}\) for max, min and mean, and \(2x_{uu}\) for the sum.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Max, min, sum and mean differ on valued data; on 0/1 data max is 'or' and min is 'and'.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Only asymmetric input is changed; a symmetric matrix is unchanged by max, min and mean.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## Full symmetrize method set and dichotomize by density {#symmetrize_methods}

**One source on some networks:** `dichotomize_density` on 8 of 41, `symmetrize_max` on 1 of 41, `symmetrize_min` on 1 of 41.

Measure id: `symmetrize_methods`. Original family: Data transforms.

<p><strong>Definition.</strong> Collective entry for the full method set of a documented tool, with dichotomization by density.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): The definition reads a tie as present when its summed weight is not 0, so parallel edges whose weights cancel (or a zero weight) leave no tie; NetworkX keeps every edge it is given. <em>(reason incomplete)</em> <a href="#why-symmetrize_methods-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): O2: the script hands igraph the weight matrix without the diagonal, where an absent arc and an arc of weight 0 are both 0 and make no edge. <em>(reason incomplete)</em> <a href="#why-symmetrize_methods-igraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): sna takes a quantile of all the cells of the matrix (the diagonal and the absent ties included) and keeps those strictly above it. <em>(reason incomplete)</em> <a href="#why-symmetrize_methods-sna">details</a></td><td><code>symmetrize</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ergm.html">ergm (statnet)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-symmetrize_methods-ergm">details</a></td><td><code>Symmetrize</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-symmetrize_methods-ucinet">details</a></td><td><code>Symmetrize</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 14 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (R): <code>symmetrize_max</code>, <code>symmetrize_mean</code>, <code>symmetrize_min</code>, <code>symmetrize_product</code>, <code>symmetrize_strong</code>, <code>symmetrize_sum</code>, <code>symmetrize_weak</code></li>
<li>NetworkX: <code>symmetrize_strong</code>, <code>symmetrize_weak</code></li>
<li>sna: <code>dichotomize_density</code>, <code>symmetrize_lower</code>, <code>symmetrize_strong</code>, <code>symmetrize_upper</code>, <code>symmetrize_weak</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-symmetrize_methods-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> The definition reads a tie as present when its summed weight is not 0, so parallel edges whose weights cancel (or a zero weight) leave no tie; NetworkX keeps every edge it is given. NetworkX 3.7 was run. Of 74 comparisons with the reference value 68 agree and 6 differ, on real\_small\_bea\_use71, real\_small\_senate\_month and real\_small\_state\_migration. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-symmetrize_methods-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> O2: the script hands igraph the weight matrix without the diagonal, where an absent arc and an arc of weight 0 are both 0 and make no edge; igraph combines only the arcs present, the definition takes the maximum of the two entries with an absent arc read as 0. A negative entry stays an edge: bea\_use71's arc 0 -&gt; 67 of weight -156 has no reverse arc, so the definition's max(-156, 0) = 0 leaves no tie and igraph keeps the tie with weight -156; every other tie of the 2302 is equal (measured). A negative entry without its reverse: the definition's min(a, 0) = a keeps the tie, which igraph's mutual mode drops (bea\_use71; every other tie is equal, measured on all 35 fixtures with edges). As for NetworkX: igraph keeps every edge it is given, the definition only ties whose summed weight is not 0. Measured on the real networks: igraph's ties are exactly those of the edges with the weights ignored (bea\_use71 2346 weak and 1471 strong, senate\_month 2791, state\_migration 1326), the definition's exactly those of non-zero summed weight (2303, 1396, 2721, 1272 weak and 1126 strong). igraph (R) 2.3.4 was run. Of 261 comparisons with the reference value 253 agree and 8 differ, on real\_small\_bea\_use71, real\_small\_senate\_month and real\_small\_state\_migration. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-symmetrize_methods-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> sna takes a quantile of all the cells of the matrix (the diagonal and the absent ties included) and keeps those strictly above it; the definition keeps whole weight levels from the largest down while the ties (loops excluded) stay within floor(0.3 x possible ties). The two give the same ties when the quantile falls on a weight level and no loop or tie of weight equal to the cut is in play; they differ on the loops of multi\_loops\_dir and multi\_loops\_und and on the single tie of pair, and on cut\_node\_multi, repeated\_arc\_dir and the three real networks listed, where re-running that reading (the 0.7 quantile of every cell of the summed weight matrix, numpy's linear interpolation, which is R's default, cells strictly above it) gives sna's cells exactly: cut\_node\_multi 6 ties, one of them a loop (the quantile is 1.5), against 1 (the ties of the next weight would pass the cap of 4), repeated\_arc\_dir all 7 (the quantile is 0) against 5 (the cap is 6), bea\_use71 1512 cells (50 on the diagonal) against the definition's cap of 1491 ties, senate\_month 1885 (the quantile is 0, so every positive tie) against 2515, state\_migration 810 (52 on the diagonal) against 795. sna 2.8 was run. Of 183 comparisons with the reference value 175 agree and 8 differ, on cut\_node\_multi, multi\_loops\_dir, multi\_loops\_und, pair, real\_small\_bea\_use71, real\_small\_senate\_month and 2 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-symmetrize_methods-ergm"></a>**[ergm (statnet)](../../tools/ergm.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. ergm (statnet) 4.12.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: network, ergm and tergm exported functions and help titles; ergm term list from search.ergmTerms().
- <a id="why-symmetrize_methods-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [hunter2008ergm](../../references.html#hunter2008ergm)

## Symmetrise {#cat_symmetrise}

Measure id: `cat_symmetrise`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Symmetrization as listed by another documented tool; method not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tnet.html">tnet</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_symmetrise-tnet">details</a></td><td><code>symmetrise_w</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_symmetrise-tnet"></a>**[tnet](../../tools/tnet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. tnet 3.0.16 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package tnet: exported functions and help titles.

**Tools cited:** [opsahl2010node](../../references.html#opsahl2010node)
{% endraw %}
