---
title: "Core-periphery (discrete)"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Core-periphery (discrete) {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Core-periphery. Concept id: `core_periphery`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(a_{ij}\)</td><td>1 if there is a tie between \(i\) and \(j\), else 0</td></tr><tr><td>\(c_i\in\{0,1\}\)</td><td>core (1) or periphery (0) membership</td></tr><tr><td>\(\delta_{ij}=c_ic_j\)</td><td>ideal pattern: ties exactly between pairs of core nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}

Discrete core-periphery fit: the core membership that best matches the ideal pattern, by tabu search from random starts.

*Definition partly written:* core\_periphery\_en (the Estevez-Nordlund variant) is documented only (UCINET), never run, and its definition is not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Discrete core-periphery fit (Borgatti and Everett 1999)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\rho(c)=\mathrm{corr}\bigl((a_{ij})_{i&lt;j},(c_ic_j)_{i&lt;j}\bigr),\qquad c^\star=\arg\max_{c\in\{0,1\}^n}\rho(c)\]</div><p class="formula-where">The membership vector with the best match to the ideal pattern, found by a heuristic search (tabu search, Glover 1989, from random starts), so the optimum is not guaranteed and tied optima depend on the starts. The correlation is 0/0 when ties or pattern are constant.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#core_periphery">Core periphery</a></td><td><code>core_periphery</code></td><td>3</td><td>The discrete membership vector that best matches the ideal pattern, found by tabu search from random starts, together with its fit \(\rho\).</td></tr><tr><td><a href="#core_periphery_en">Estevez-Nordlund variant</a></td><td><code>core_periphery_en</code></td><td>1</td><td>Documented as the Estevez-Nordlund variant (UCINET); the definition is not recorded in the sources.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/bct.html">BCT (Octave)</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/cpnet.html">cpnet</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Constant ties: the correlation is 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">With fewer than three nodes there are too few pairs to distinguish a core.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Constant ties: correlation 0/0; every node can be core.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several memberships can attain the same fit, and a swap of the labels core and periphery changes the pattern; heuristic search returns one of them.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">The number of starts and the stopping rule of the search are parameters of the procedure, not of the definition.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>cpnet</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [borgatti1999models](../../references.html#borgatti1999models) Borgatti, S.P.; Everett, M.G. (1999) Models of Core/Periphery Structures. *Social Networks*, 21(4), 375–395. doi:10.1016/S0378-8733(99)00019-2
- [glover1989tabu](../../references.html#glover1989tabu) Glover, F. (1989) Tabu Search—Part I. *ORSA Journal on Computing*, 1(3), 190–206. doi:10.1287/ijoc.1.3.190

## Core periphery {#core_periphery}

**Not established for every form.** `core_periphery_weighted`: no tool returns this value: both sides are scripts written here. `core_periphery_weighted_vs_cpnet`: only a limit is compared, not a value. `core_periphery_ones_vs_cpnet`, `core_periphery_vs_cpnet`, `core_periphery_zeros_vs_cpnet`: the reference is the best result of one tool's search, a limit; the quantity itself is established by another entry.

**One source on some networks:** `core_periphery` on 15 of 16, `core_periphery_ones` on 15 of 16, `core_periphery_zeros` on 15 of 16.

Measure id: `core_periphery`. Original family: Roles and positions.

**Definition.** Discrete core-periphery fit: the core membership that best matches the ideal pattern, by tabu search from random starts.

<p><strong>What is computed.</strong> The discrete membership vector that best matches the ideal pattern, found by tabu search from random starts, together with its fit \(\rho\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-core_periphery-bct">details</a></td><td><code>core_periphery_dir</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-core_periphery-ucinet">details</a></td><td><code>Core/periphery: categorical (Borgatti-Everett), continuous coreness, Estevez-Nordlund variant (6.833); catcp</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/cpnet.html">cpnet</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>nothing else</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-core_periphery-cpnet">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>cpnet: <code>core_periphery_ones_vs_cpnet</code>, <code>core_periphery_vs_cpnet</code>, <code>core_periphery_weighted_vs_cpnet</code>, <code>core_periphery_zeros_vs_cpnet</code></li>
<li>stats (a second source, not a surveyed tool): <code>core_periphery</code>, <code>core_periphery_ones</code>, <code>core_periphery_weighted</code>, <code>core_periphery_zeros</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-core_periphery-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).
- <a id="why-core_periphery-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-core_periphery-cpnet"></a>**[cpnet](../../tools/cpnet.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> cpnet 0.0.21 was run, but no comparison settles whether its value is right. It is documented to differ on les\_miserables, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine, gnp\_dir\_dense, gnp\_dir\_sparse and 30 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>core_periphery_ones_vs_cpnet</code></td><td>cpnet</td><td>any</td><td>no-value-on-some-inputs (a limit: at least the reference value, the other side is not judged)</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes, (no value) edgeless</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>correlation, core-periphery pairs expected tied, of the core set of cpnet.BE().detect(G)</code></td><td>The observed values do not vary (no edge, or every pair tied) or too few nodes leave every ideal pattern constant: the definition has no value there, so there is nothing to bound.</td></tr><tr><td><code>core_periphery_vs_cpnet</code></td><td>cpnet</td><td>any</td><td>no-value-on-some-inputs (a limit: at least the reference value, the other side is not judged)</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes, (no value) edgeless</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>correlation, links 'missing', of the core set of cpnet.BE().detect(G) (undirected, unweighted, no loops)</code></td><td>The observed values do not vary (no edge, or every pair tied) or too few nodes leave every ideal pattern constant: the definition has no value there, so there is nothing to bound.</td></tr><tr><td><code>core_periphery_weighted_vs_cpnet</code></td><td>cpnet</td><td>any</td><td>no-value-on-some-inputs (a limit: at least the reference value, the other side is not judged)</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes, (no value) edgeless</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>correlation with weighted values of the core set of cpnet.BE().detect(G) (unweighted)</code></td><td>On les_miserables the core set cpnet returns makes the ideal pattern constant, so it has no correlation and bounds nothing; the script wrote -1, which every candidate passes, until 24 December 2026. The observed values do not vary (no edge, or every pair tied) or too few nodes leave every ideal pattern constant: the definition has no value there, so there is nothing to bound.</td></tr><tr><td><code>core_periphery_zeros_vs_cpnet</code></td><td>cpnet</td><td>any</td><td>no-value-on-some-inputs (a limit: at least the reference value, the other side is not judged)</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes, (no value) edgeless</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>correlation, core-periphery pairs expected untied, of the core set of cpnet.BE().detect(G)</code></td><td>On les_miserables the core set cpnet returns makes the ideal pattern constant, so it has no correlation and bounds nothing; the script wrote -1, which every candidate passes, until 24 December 2026. The observed values do not vary (no edge, or every pair tied) or too few nodes leave every ideal pattern constant: the definition has no value there, so there is nothing to bound.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/groups.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/groups.yaml); [harness/golden/cpnet/](https://github.com/knapply/net-oracles/tree/main/harness/golden/cpnet/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>core_periphery_ones_vs_cpnet</code></td><td>cpnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cpnet_oracle.py">cpnet_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cpnet/karate/core_periphery_ones_vs_cpnet.csv">karate</a></td></tr><tr><td><code>core_periphery_vs_cpnet</code></td><td>cpnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cpnet_oracle.py">cpnet_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cpnet/karate/core_periphery_vs_cpnet.csv">karate</a></td></tr><tr><td><code>core_periphery_weighted_vs_cpnet</code></td><td>cpnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cpnet_oracle.py">cpnet_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cpnet/les_miserables/core_periphery_weighted_vs_cpnet.csv">les_miserables</a></td></tr><tr><td><code>core_periphery_zeros_vs_cpnet</code></td><td>cpnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cpnet_oracle.py">cpnet_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cpnet/karate/core_periphery_zeros_vs_cpnet.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- cpnet, `core_periphery_ones_vs_cpnet`, `core_periphery_zeros_vs_cpnet`, `core_periphery_weighted_vs_cpnet`: cpnet gets the undirected network without its self-loops, which the script takes out before it asks; BE of cpnet 0.0.21 returned another core set with them on 9 of 12 random networks.

**References:** [borgatti1999models](../../references.html#borgatti1999models), [glover1989tabu](../../references.html#glover1989tabu)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [rubinov2010complex](../../references.html#rubinov2010complex), [tool_cpnet](../../references.html#tool_cpnet)

## Estevez-Nordlund variant {#core_periphery_en}

Measure id: `core_periphery_en`. Original family: Roles and positions.

<p><strong>Definition.</strong> Documented as the Estevez-Nordlund variant (UCINET); the definition is not recorded in the sources.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-core_periphery_en-ucinet">details</a></td><td><code>enordcp</code></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-core_periphery_en-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)
{% endraw %}
