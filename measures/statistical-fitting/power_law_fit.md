---
title: "Power-law fit of a degree distribution"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Power-law fit of a degree distribution {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: Model fitting. Concept id: `power_law_fit`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(x_i\)</td><td>observed values (degrees) with \(x_i\ge x_{\min}\)</td></tr><tr><td>\(n\)</td><td>number of observations in the tail</td></tr><tr><td>\(\alpha\)</td><td>power-law exponent</td></tr><tr><td>\(x_{\min}\)</td><td>lower cutoff of the power law</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The maximum likelihood exponent and the minimum-\\(x\\) rule of Clauset et al. are written; the tool options (implementation of the discrete case, whether the Kolmogorov-Smirnov scan is used) were not recorded.

<div class="formula-block"><p class="formula-name"><strong>Continuous maximum likelihood exponent (Clauset, Shalizi and Newman 2009)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\hat\alpha=1+n\Bigl[\sum_{i=1}^{n}\ln\frac{x_i}{x_{\min}}\Bigr]^{-1}\]</div><p class="formula-where">For \(p(x)\propto x^{-\alpha}\), \(x\ge x_{\min}\). Defined if not all \(x_i\) equal \(x_{\min}\) (otherwise the sum is 0).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Discrete approximation</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\hat\alpha\simeq1+n\Bigl[\sum_{i=1}^{n}\ln\frac{x_i}{x_{\min}-\tfrac12}\Bigr]^{-1}\]</div><p class="formula-where">Approximation for integer data with \(x_{\min}\gtrsim6\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Choice of the cutoff</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\hat x_{\min}=\arg\min_{x_{\min}}\ \max_{x\ge x_{\min}}\bigl|S(x)-P(x;\hat\alpha,x_{\min})\bigr|\]</div><p class="formula-where">The cutoff minimizing the Kolmogorov-Smirnov distance between the empirical distribution \(S\) of the tail and the fitted power law \(P\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#power_law_fit">Power-law fit of a degree distribution</a></td><td><code>power_law_fit</code></td><td>2</td><td>Exponent and cutoff of a power law fitted to the degree distribution by the formulas above (continuous or discrete).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/powerlaw.html">powerlaw</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All degrees are 0; no positive observations exist and the fit is not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">All degrees are equal: the tail has no spread and the exponent is not defined (the sum of logs is 0 for \(x_{\min}\) equal to the degree).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [clauset2009powerlaw](../../references.html#clauset2009powerlaw) Clauset, A.; Shalizi, C.R.; Newman, M.E.J. (2009) Power-Law Distributions in Empirical Data. *SIAM Review*, 51(4), 661–703. doi:10.1137/070710111

## Power-law fit of a degree distribution {#power_law_fit}

**Not established for every form.** `gt_plfit_alpha_continuous_small`, `gt_plfit_alpha_small`, `gt_plfit_loglik_small`: the reading or the scale is igraph (R)'s own, which the reference restates.

**One source on some networks:** `gt_plfit_xmin` on 5 of 33.

Measure id: `power_law_fit`. Original family: Statistical fitting.

<p><strong>Definition.</strong> Exponent and cutoff of a power law fitted to the degree distribution by the formulas above (continuous or discrete).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-power_law_fit-igraph">details</a></td><td><code>fit_power_law</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: power_law_fit's cut-off search does not return the cut-off of smallest distance (F108); power_law_fit stops short of the largest likelihood where the data are large numbers in a narrow range (F486). <a href="#why-power_law_fit-pyigraph">details</a></td><td><code>power_law_fit</code></td><td>API listing</td></tr><tr><td><a href="../../tools/powerlaw.html">powerlaw</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one (F371). <a href="#why-power_law_fit-powerlaw">details</a></td><td><code>powerlaw.Fit</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 10 (entries of the manifest, by tool)</summary>
<ul>
<li>powerlaw: <code>gt_plfit_alpha</code>, <code>gt_plfit_alpha_continuous</code>, <code>gt_plfit_distance</code>, <code>gt_plfit_loglik</code>, <code>gt_plfit_xmin_bounded</code></li>
<li>igraph (Python): <code>gt_plfit_alpha_continuous_small</code>, <code>gt_plfit_alpha_small</code>, <code>gt_plfit_distance</code>, <code>gt_plfit_loglik_small</code>, <code>gt_plfit_xmin</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-power_law_fit-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-power_law_fit-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> igraph (Python) gives a wrong result on some inputs. power\_law\_fit's cut-off search does not return the cut-off of smallest distance (F108); power\_law\_fit stops short of the largest likelihood where the data are large numbers in a narrow range (F486). Each finding has a program that shows it, with what it prints and the versions it was run on. igraph (Python) 1.0.0 was run for the comparisons. Of 67 comparisons with the reference value 62 agree and 5 differ. Findings: [F108](../../findings.html#f108), [F486](../../findings.html#f486). **State by the comparisons alone** (checked, differs by convention): igraph measures the gap only just below each observed value and misses the gap at the observed values themselves, so it underestimates the distance of the cut-off 8 (0.124 against the true 0.171) and picks it over the true minimizer 7 (0.135). On senate\_month the same gap: igraph's distance at its choice 26 is 0.194, the true one 0.521, above the 0.316 at the definition's 99. On osm\_village igraph's search returns 2 (distance 0.209) although its own fit at the cut-off 6 has 0.054, the definition's choice: its search never tries the largest degree, nor the second largest where the third largest occurs once (F108). On bea\_use71 that leaves out the definition's 133 (distance 0.084; the degrees end in 131, 133, 133, 134) for 126 (0.089). igraph (Python) 1.0.0 was run. Of 67 comparisons with the reference value 62 agree and 5 differ, on davis\_twomode, real\_small\_bea\_use71, real\_small\_osm\_village, real\_small\_senate\_month and southern\_women. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-power_law_fit-powerlaw"></a>**[powerlaw](../../tools/powerlaw.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> powerlaw gives a wrong result on some inputs. The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one (F371). Each finding has a program that shows it, with what it prints and the versions it was run on. powerlaw 2.0.0 was run for the comparisons. Of 169 comparisons with the reference value 169 agree and 0 differ. The networks compared do not meet the defect. Findings: [F371](../../findings.html#f371).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gt_plfit_xmin</code></td><td>igraph (Python)</td><td>any</td><td>differs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>ig.power_law_fit(degrees, method='discrete').xmin</code></td><td>igraph measures the gap only just below each observed value and misses the gap at the observed values themselves, so it underestimates the distance of the cut-off 8 (0.124 against the true 0.171) and picks it over the true minimizer 7 (0.135). On senate_month the same gap: igraph's distance at its choice 26 is 0.194, the true one 0.521, above the 0.316 at the definition's 99. On osm_village igraph's search returns 2 (distance 0.209) although its own fit at the cut-off 6 has 0.054, the definition's choice: its search never tries the largest degree, nor the second largest where the third largest occurs once (F108). On bea_use71 that leaves out the definition's 133 (distance 0.084; the degrees end in 131, 133, 133, 134) for 126 (0.089).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/graph_theory.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/graph_theory.yaml); [harness/golden/pyigraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/pyigraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gt_plfit_xmin</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_theory_pyigraph_oracle.py">graph_theory_pyigraph_oracle.py</a> or <a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/karate/gt_plfit_xmin.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f108">F108</a></td><td>igraph (Python)</td><td>defect</td><td>power_law_fit's cut-off search does not return the cut-off of smallest distance</td></tr><tr><td><a href="../../findings.html#f371">F371</a></td><td>powerlaw</td><td>defect</td><td>The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one</td></tr><tr><td><a href="../../findings.html#f486">F486</a></td><td>igraph (Python)</td><td>defect</td><td>power_law_fit stops short of the largest likelihood where the data are large numbers in a narrow range</td></tr></tbody></table></div>

**Rules fitted to the tool's output.** Each of these rules was found by running the tool, from its output alone. That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a definition and no second source.

- igraph (Python), <code>gt_plfit_xmin</code>: fitted to the tool's output, <code>gt_plfit_xmin_as_igraph</code>

**Tools cited:** [alstott2014powerlaw](../../references.html#alstott2014powerlaw), [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
