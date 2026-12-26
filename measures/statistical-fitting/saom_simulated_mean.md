---
title: "SAOM simulated mean statistics"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# SAOM simulated mean statistics {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: SAOM effects. Concept id: `saom_simulated_mean`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(x\)</td><td>directed network (state)</td></tr><tr><td>\(x^{(ij)}\)</td><td>\(x\) with the tie variable \((i,j)\) toggled; \(x^{(ii)}=x\) means no change</td></tr><tr><td>\(\lambda_i\)</td><td>rate of change opportunities of actor \(i\)</td></tr><tr><td>\(f_i(x)\)</td><td>objective function \(\sum_k\beta_ks_{ik}(x)\)</td></tr><tr><td>\(s_{ik}\)</td><td>effect statistic: outdegree \(\sum_jx_{ij}\), reciprocity \(\sum_jx_{ij}x_{ji}\), ...</td></tr></tbody></table></div>

## Definition {#concept-definition}

Simulates periods of network change under a stochastic actor-oriented model (Snijders): actors take ministeps at a common rate and toggle one tie by a multinomial logit of the objective function; returns, per run, the target statistics followed by the changed ties, the ministeps taken and no networks. The effects are named from the SAOM vocabulary; the covariates are the columns of the call.

<div class="formula-block"><p class="formula-name"><strong>Stochastic actor-oriented model (Snijders 2001; Snijders 1996)</strong> <span class="applies">applies to: any, directed</span></p><div class="formula">\[\Pr(i\text{ toggles }(i,j)\mid x)=\frac{\exp f_i(x^{(ij)})}{\sum_{h}\exp f_i(x^{(ih)})},\qquad \text{waiting time to the next opportunity}\sim\mathrm{Exp}\Bigl(\sum_i\lambda_i\Bigr)\]</div><p class="formula-where">Actors take ministeps at a common rate and change one tie variable by a multinomial logit of the objective function after the change; the sum in the denominator includes the choice of no change. Continuous time runs over a period of length 1 between observations. Simulation starts at the first observed network and the statistics of the final network are averaged over replications, so the mean is random.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Simulated mean</strong> <span class="applies">applies to: any, directed</span></p><div class="formula">\[\bar s_k=\frac1R\sum_{r=1}^{R}s_k\bigl(x^{(r)}_{\mathrm{end}}\bigr)\]</div><p class="formula-where">Mean of the effect statistics over \(R\) simulated end networks; it converges to the model expectation after one period from the start network.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#saom_sim_mean">Saom sim mean</a></td><td><code>saom_sim_mean</code></td><td>1</td><td>Mean statistics of simulated end networks with fixed rate and effect parameters (density, reciprocity); no estimation.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/rsiena.html">RSiena</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Three or more actors are needed by the tool; the definition itself has choices for any \(n\ge2\).</td><td><a class="st st-w st-nov" href="#why-saom_sim_mean-rsiena" title="RSiena needs at least three actors (no value on empty, pair and single_node fixtures).">no value</a></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">A complete start network is a valid state of the model; the definition simulates from it like from any other network, so the mean tie count moves from the start value towards the model's stationary value over the period.</td><td><a class="st st-w st-conv" href="../../findings.html#f085" title="When every observed wave is symmetric, as on the complete network, RSiena reads the network as undirected and simulates its undirected model: a mean of about 5.0 arcs against 9.3 for the directed model. With one arc of the second wave flipped, which does not enter the simulation, RSiena gives 9.29.">differs</a></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Replications differ by seed; only means over many replications are compared.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li><strong>RSiena</strong>: no value. RSiena needs at least three actors (no value on empty, pair and single_node fixtures). <em>(reasons.json saom_sim_mean)</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>RSiena</strong>: differs. When every observed wave is symmetric, as on the complete network, RSiena reads the network as undirected and simulates its undirected model: a mean of about 5.0 arcs against 9.3 for the directed model. With one arc of the second wave flipped, which does not enter the simulation, RSiena gives 9.29. <em>(reasons.json saom_sim_mean)</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [snijders2001statistical](../../references.html#snijders2001statistical) Snijders, T.A.B. (2001) The Statistical Evaluation of Social Network Dynamics. *Sociological Methodology*, 31(1), 361–395. doi:10.1111/0081-1750.00099
- [snijders1996stochastic](../../references.html#snijders1996stochastic) Snijders, T.A.B. (1996) Stochastic Actor-Oriented Models for Network Change. *The Journal of Mathematical Sociology*, 21(1-2), 149–172. doi:10.1080/0022250X.1996.9990178
- [snijders2010introduction](../../references.html#snijders2010introduction) Snijders, T.A.B.; van de Bunt, G.G.; Steglich, C.E.G. (2010) Introduction to Stochastic Actor-Based Models for Network Dynamics. *Social Networks*, 32(1), 44–60. doi:10.1016/j.socnet.2009.02.004

## Saom sim mean {#saom_sim_mean}

**One source on some networks:** `saom_sim_reciprocity` on 1 of 16.

Measure id: `saom_sim_mean`. Original family: Statistical fitting.

**Definition.** Simulates periods of network change under a stochastic actor-oriented model (Snijders): actors take ministeps at a common rate and toggle one tie by a multinomial logit of the objective function; returns, per run, the target statistics followed by the changed ties, the ministeps taken and no networks. The effects are named from the SAOM vocabulary; the covariates are the columns of the call.

<p><strong>What is computed.</strong> Mean statistics of simulated end networks with fixed rate and effect parameters (density, reciprocity); no estimation.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/rsiena.html">RSiena</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (direction): When every observed wave is symmetric RSiena takes the network as undirected and simulates its undirected model (F085), a mean of about 5.0 arcs against 9.3 for the directed one. <a href="#why-saom_sim_mean-rsiena">details</a></td><td><code>siena07</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>RSiena: <code>saom_sim_density</code>, <code>saom_sim_reciprocity</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-saom_sim_mean-rsiena"></a>**[RSiena](../../tools/rsiena.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> When every observed wave is symmetric RSiena takes the network as undirected and simulates its undirected model (F085), a mean of about 5.0 arcs against 9.3 for the directed one. With one arc of the second wave changed, which does not enter the simulation, the two agree. RSiena 1.6.6 was run. Of 28 comparisons with the reference value 24 agree and 4 differ, on complete5\_dir and real\_small\_state\_migration. Findings: [F085](../../findings.html#f085).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>saom_sim_density</code></td><td>RSiena</td><td>directed</td><td>no-value-on-some-inputs</td><td></td><td>ties</td><td>abs 0.5, rel 0.02</td><td><code>RSiena siena07(simOnly = TRUE, returnDeps = TRUE, cond = FALSE, n3 = 8000) with density = -1 and basic rate 3, both fixed; on a symmetric first wave the second wave has one arc flipped, so that RSiena simulates the directed model (finding F085); the statistics are computed from the simulated networks (r_siena.R)</code></td><td>RSiena needs at least three actors.</td></tr><tr><td><code>saom_sim_reciprocity</code></td><td>RSiena</td><td>directed</td><td>no-value-on-some-inputs</td><td></td><td>ties</td><td>abs 0.5, rel 0.02</td><td><code>RSiena siena07(simOnly = TRUE, returnDeps = TRUE, cond = FALSE, n3 = 8000) with density = -1, reciprocity = 1 and basic rate 3, all fixed; on a symmetric first wave the second wave has one arc flipped, so that RSiena simulates the directed model (finding F085); the statistics are computed from the simulated networks (r_siena.R)</code></td><td>RSiena needs at least three actors.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/ergm.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/ergm.yaml); [harness/golden/rsiena/](https://github.com/knapply/net-oracles/tree/main/harness/golden/rsiena/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>saom_sim_density</code></td><td>RSiena</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_siena.R">r_siena.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/rsiena/complete5_dir/saom_sim_density.csv">complete5_dir</a></td></tr><tr><td><code>saom_sim_reciprocity</code></td><td>RSiena</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_siena.R">r_siena.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/rsiena/complete5_dir/saom_sim_reciprocity.csv">complete5_dir</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f085">F085</a></td><td>RSiena</td><td>convention</td><td>When every wave is symmetric the undirected model is simulated without a word</td></tr></tbody></table></div>

**Tools cited:** [ripley2026manual](../../references.html#ripley2026manual)
{% endraw %}
