---
title: "Network autocorrelation"
layout: default
parent: "Inference (QAP, null models)"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Network autocorrelation {#concept-top}

Family: [Inference (QAP, null models)](index.html). Subfamily: QAP and permutation tests. Concept id: `network_autocorrelation`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(y\)</td><td>vector of node outcomes</td></tr><tr><td>\(W\)</td><td>\(n\times n\) weight matrix of the network (row-normalized in the usual formulation)</td></tr><tr><td>\(\rho,\lambda\)</td><td>autocorrelation parameters</td></tr><tr><td>\(X,\beta\)</td><td>covariates and coefficients</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The lag and error models are written (Anselin 1988). The Moran and Geary indices that the sources also list are named only; their formulas are not written here.

<div class="formula-block"><p class="formula-name"><strong>Network effects (lag) model (Anselin 1988)</strong> <span class="applies">applies to: any, weighted</span></p><div class="formula">\[y=\rho Wy+X\beta+\varepsilon,\qquad \varepsilon\sim N(0,\sigma^2I)\]</div><p class="formula-where">The outcome of a node depends on the weighted outcomes of its neighbours. The reduced form \(y=(I-\rho W)^{-1}(X\beta+\varepsilon)\) requires \(I-\rho W\) to be invertible, i.e. \(1/\rho\) is not an eigenvalue of \(W\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Network disturbances (error) model (Anselin 1988)</strong> <span class="applies">applies to: any, weighted</span></p><div class="formula">\[y=X\beta+u,\qquad u=\lambda Wu+\varepsilon\]</div><p class="formula-where">The dependence sits in the error term instead of the outcome.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#network_autocorrelation">Network autocorrelation: lag/error model, Moran, Geary</a></td><td><code>network_autocorrelation</code></td><td>2</td><td>Lag or error model estimated by maximum likelihood. The function nacf of sna is run as well: its covariance, Moran and Geary types are compared with their formulas, the undefined value written by our script at a lag without pairs, where nacf reports 0. Its type correlation is recorded as it returns it: 1 at lag 0 and otherwise the covariance over the variance with divisor n - 1, which is (n - 1) / n times Moran's I and not the covariance over the one at lag 0 that its help page describes.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">The model is defined only for \(\rho\) (or \(\lambda\)) with \(I-\rho W\) non-singular; for a row-normalized \(W\) this holds for \(|\rho|&lt;1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node with no ties has a zero row in \(W\); row normalization is then 0/0 and a convention is needed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [anselin1988spatial](../../references.html#anselin1988spatial) Anselin, L. (1988) Spatial Econometrics: Methods and Models. doi:10.1007/978-94-015-7799-1

## Network autocorrelation: lag/error model, Moran, Geary {#network_autocorrelation}

**One source on some networks:** `network_autocorrelation_covariance` on 13 of 41, `network_autocorrelation_geary` on 13 of 41, `network_autocorrelation_geary_exact` on 1 of 11, `network_autocorrelation_geary_total` on 7 of 17, `network_autocorrelation_moran` on 13 of 41, `network_autocorrelation_moran_exact` on 1 of 11, `network_autocorrelation_moran_in` on 8 of 17, `network_error_model` on 8 of 38, `network_lag_model` on 4 of 38.

Measure id: `network_autocorrelation`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Lag or error model estimated by maximum likelihood. The function nacf of sna is run as well: its covariance, Moran and Geary types are compared with their formulas, the undefined value written by our script at a lag without pairs, where nacf reports 0. Its type correlation is recorded as it returns it: 1 at lag 0 and otherwise the covariance over the variance with divisor n - 1, which is (n - 1) / n times Moran's I and not the covariance over the one at lag 0 that its help page describes.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start (F482); lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0 (F485). <a href="#why-network_autocorrelation-sna">details</a></td><td><code>lnam; nacf</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-network_autocorrelation-ucinet">details</a></td><td><code>Geary; Network autocorrelation (continuous, 6.753): Moran, Geary; lautocorr</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 11 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>network_autocorrelation_correlation_sna</code>, <code>network_autocorrelation_covariance</code>, <code>network_autocorrelation_geary</code>, <code>network_autocorrelation_geary_exact</code>, <code>network_autocorrelation_geary_total</code>, <code>network_autocorrelation_moran</code>, <code>network_autocorrelation_moran_exact</code>, <code>network_autocorrelation_moran_in</code>, <code>network_error_model</code>, <code>network_lag_model</code>, <code>network_lag_model_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-network_autocorrelation-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> sna gives a wrong result on some inputs. lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start (F482); lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0 (F485). Each finding has a program that shows it, with what it prints and the versions it was run on. sna 2.8 was run for the comparisons. Of 259 comparisons with the reference value 199 agree and 60 differ. Findings: [F482](../../findings.html#f482), [F485](../../findings.html#f485). **State by the comparisons alone** (checked, differs by convention): A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there. The likelihood still rises at rho = -1, an end of the parameter space of a row-normalized W; the definition stops there, sna's unconstrained BFGS goes beyond it. On two\_triangles\_isolate the maximum lies inside, at 0.794, and sna ends past the pole at rho = 1, at 1.263 with a lower likelihood (F482). The likelihood still rises at rho = -1, the end of the parameter space of a row-normalized W; the definition stops there, sna's unconstrained BFGS goes beyond it. sna 2.8 was run. Of 259 comparisons with the reference value 199 agree and 60 differ, on complete5\_dir, complete6, cut\_node\_multi, empty, gnp\_dir\_dense, gnp\_und\_dense and 8 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-network_autocorrelation-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>network_autocorrelation_covariance</code></td><td>sna</td><td>any</td><td>differs</td><td>directed, undirected, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::nacf(m, num7, lag.max = 3, type = 'covariance', neighborhood.type = 'out', mode = mode), as returned</code></td><td>A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there.</td></tr><tr><td><code>network_autocorrelation_geary</code></td><td>sna</td><td>any</td><td>differs</td><td>directed, undirected, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::nacf(m, num7, lag.max = 3, type = 'geary', neighborhood.type = 'out', mode = mode), as returned</code></td><td>A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there.</td></tr><tr><td><code>network_autocorrelation_geary_total</code></td><td>sna</td><td>directed</td><td>differs</td><td>directed, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::nacf(m, num7, lag.max = 3, type = 'geary', neighborhood.type = 'total', mode = 'digraph'), as returned</code></td><td>A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there.</td></tr><tr><td><code>network_autocorrelation_moran</code></td><td>sna</td><td>any</td><td>differs</td><td>directed, undirected, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::nacf(m, num7, lag.max = 3, type = 'moran', neighborhood.type = 'out', mode = mode), as returned</code></td><td>A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there.</td></tr><tr><td><code>network_autocorrelation_moran_in</code></td><td>sna</td><td>directed</td><td>differs</td><td>directed, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::nacf(m, num7, lag.max = 3, type = 'moran', neighborhood.type = 'in', mode = 'digraph'), as returned</code></td><td>A lag with no pairs at that distance (lag 2 or 3 of a dense or small network) has no value, 0 / 0; sna writes 0 there.</td></tr><tr><td><code>network_error_model</code></td><td>sna</td><td>any</td><td>differs</td><td></td><td></td><td>abs 1e-06, rel 0.0005</td><td><code>sna::lnam(y, x = cbind(1, num3), W2 = W, control = list(maxit = 30))</code></td><td>The likelihood still rises at an end of the parameter space (-1, 1) of a row-normalized W; the definition stops there, sna's unconstrained BFGS goes beyond it.</td></tr><tr><td><code>network_lag_model</code></td><td>sna</td><td>any</td><td>differs</td><td></td><td></td><td>abs 1e-06, rel 0.0005</td><td><code>sna::lnam(y, x = cbind(1, num3), W1 = W, control = list(maxit = 30))</code></td><td>The likelihood still rises at rho = -1, the end of the parameter space of a row-normalized W; the definition stops there, sna's unconstrained BFGS goes beyond it.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/inference.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/inference.yaml); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>network_autocorrelation_covariance</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/network_autocorrelation_covariance.csv">karate</a></td></tr><tr><td><code>network_autocorrelation_geary</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/network_autocorrelation_geary.csv">karate</a></td></tr><tr><td><code>network_autocorrelation_geary_total</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/complete5_dir/network_autocorrelation_geary_total.csv">complete5_dir</a></td></tr><tr><td><code>network_autocorrelation_moran</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/network_autocorrelation_moran.csv">karate</a></td></tr><tr><td><code>network_autocorrelation_moran_in</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/complete5_dir/network_autocorrelation_moran_in.csv">complete5_dir</a></td></tr><tr><td><code>network_error_model</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/network_error_model.csv">karate</a></td></tr><tr><td><code>network_lag_model</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_inference.R">r_inference.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/network_lag_model.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f482">F482</a></td><td>sna</td><td>defect</td><td>lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start</td></tr><tr><td><a href="../../findings.html#f485">F485</a></td><td>sna</td><td>defect</td><td>lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0</td></tr></tbody></table></div>

**Rules fitted to the tool's output.** Each of these rules was found by running the tool, from its output alone. That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a definition and no second source.

- sna, <code>network_autocorrelation_correlation_sna</code>: fitted to the tool's output

**Left out of the network before the tool was asked**

- sna, `network_lag_model`, `network_lag_model_weighted`, `network_error_model`: The weight matrix is that of ties between distinct nodes: the script sets its diagonal to 0 before it asks; lnam uses the diagonal it is given and answers otherwise with one.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
