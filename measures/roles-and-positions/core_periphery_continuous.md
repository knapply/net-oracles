---
title: "Core-periphery (continuous)"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Core-periphery (continuous) {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Core-periphery. Concept id: `core_periphery_continuous`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(a_{ij}\)</td><td>1 if there is a tie between \(i\) and \(j\), else 0 (symmetric)</td></tr><tr><td>\(c_i\in[0,1]\)</td><td>coreness of node \(i\)</td></tr><tr><td>\(\delta_{ij}=c_ic_j\)</td><td>the ideal tie pattern for the coreness vector</td></tr></tbody></table></div>

## Definition {#concept-definition}

Continuous core-periphery fit: a coreness score per node by MINRES or by correlation with the pattern c\_i c\_j.

<div class="formula-block"><p class="formula-name"><strong>Continuous core-periphery fit (Borgatti and Everett 1999)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\rho(c)=\mathrm{corr}\bigl((a_{ij})_{i&lt;j},(c_ic_j)_{i&lt;j}\bigr),\qquad c^\star=\arg\max_{c}\rho(c)\]</div><p class="formula-where">Coreness is chosen to maximize the Pearson correlation between observed ties and the pattern \(c_ic_j\) over distinct pairs. The correlation is 0/0 when the ties or the pattern are constant (an empty or complete graph, or constant \(c\)).</p></div>

<div class="formula-block"><p class="formula-name"><strong>MINRES coreness (Comrey 1962; Boyd et al. 2010)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[c^\star=\arg\min_{c}\sum_{i&lt;j}\bigl(a_{ij}-c_ic_j\bigr)^2\]</div><p class="formula-where">Least-squares fit of the rank-one pattern to the off-diagonal adjacency entries; unique up to sign, with the sign fixed by non-negativity.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#core_periphery_continuous">Core periphery continuous</a></td><td><code>core_periphery_continuous</code></td><td>2</td><td>A coreness score per node, by the MINRES fit or by maximum correlation with the pattern \(c_ic_j\); the score is up to the scaling of \(c\) fixed by the solver.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/cpnet.html">cpnet</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Constant ties: the correlation is 0/0 and MINRES gives \(c=0\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than three nodes: fewer than three pairs to fit.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Constant ties: correlation 0/0; the least-squares solution is \(c_i=1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal coreness values are possible; the optimum is not unique when the matrix has a repeated leading eigenvalue (symmetric structures).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [borgatti1999models](../../references.html#borgatti1999models) Borgatti, S.P.; Everett, M.G. (1999) Models of Core/Periphery Structures. *Social Networks*, 21(4), 375–395. doi:10.1016/S0378-8733(99)00019-2
- [comrey1962minimum](../../references.html#comrey1962minimum) Comrey, A.L. (1962) The Minimum Residual Method of Factor Analysis. *Psychological Reports*, 11(1), 15–18. doi:10.2466/pr0.1962.11.1.15
- [boyd2010computing](../../references.html#boyd2010computing) Boyd, J.P.; Fitzgerald, W.J.; Mahutga, M.C.; Smith, D.A. (2010) Computing Continuous Core/Periphery Structures for Social Relations Data with MINRES/SVD. *Social Networks*, 32(2), 125–137. doi:10.1016/j.socnet.2009.09.003

## Core periphery continuous {#core_periphery_continuous}

**Not established for every form.** `core_periphery_minres_vs_cpnet`: the reference is the best result of one tool's search, a limit; the quantity itself is established by another entry.

**One source on some networks:** `core_periphery_correlation` on 35 of 38, `core_periphery_minres` on 7 of 38, `core_periphery_minres_coreness` on 5 of 32.

Measure id: `core_periphery_continuous`. Original family: Roles and positions.

**Definition.** Continuous core-periphery fit: a coreness score per node by MINRES or by correlation with the pattern c\_i c\_j.

<p><strong>What is computed.</strong> A coreness score per node, by the MINRES fit or by maximum correlation with the pattern \(c_ic_j\); the score is up to the scaling of \(c\) fixed by the solver.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-core_periphery_continuous-ucinet">details</a></td><td><code>contcp</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/cpnet.html">cpnet</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>nothing else</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-core_periphery_continuous-cpnet">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>cpnet: <code>core_periphery_minres_vs_cpnet</code></li>
<li>psych (a second source, not a surveyed tool): <code>core_periphery_minres</code>, <code>core_periphery_minres_coreness</code></li>
<li>stats (a second source, not a surveyed tool): <code>core_periphery_correlation</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-core_periphery_continuous-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-core_periphery_continuous-cpnet"></a>**[cpnet](../../tools/cpnet.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> cpnet 0.0.21 was run, but no comparison settles whether its value is right. It is documented to differ on star8, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine, gnp\_dir\_dense, gnp\_dir\_sparse and 29 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>core_periphery_minres_vs_cpnet</code></td><td>cpnet</td><td>any</td><td>no-value-on-some-inputs (a limit: at most the reference value, the other side is not judged)</td><td>(no value) null_graph, (no value) one_node, (no value) edgeless</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>smallest residual sum of squares sum (a_ij - c_i c_j)^2 over the coreness vectors of cpnet.MINRES, Rombach and Rossa without a negative element; where one of the three fails there is no value</code></td><td>The observed values do not vary (no edge, or every pair tied) or too few nodes leave every ideal pattern constant: the definition has no value there, so there is nothing to bound.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/groups.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/groups.yaml); [harness/golden/cpnet/](https://github.com/knapply/net-oracles/tree/main/harness/golden/cpnet/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>core_periphery_minres_vs_cpnet</code></td><td>cpnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cpnet_oracle.py">cpnet_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cpnet/karate/core_periphery_minres_vs_cpnet.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- cpnet, `core_periphery_minres_vs_cpnet`: cpnet gets the undirected network without its self-loops, which the script takes out before it asks; MINRES and Rossa of cpnet 0.0.21 returned another coreness with them on all of 12 random networks, Rombach on 11.

**References:** [borgatti1999models](../../references.html#borgatti1999models), [boyd2010computing](../../references.html#boyd2010computing), [comrey1962minimum](../../references.html#comrey1962minimum)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [tool_cpnet](../../references.html#tool_cpnet)
{% endraw %}
