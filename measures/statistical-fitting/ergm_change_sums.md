---
title: "ERGM change statistics"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# ERGM change statistics {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: Model fitting. Concept id: `ergm_change_sums`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(y\)</td><td>the network as a matrix of tie indicators \(y_{ij}\in\{0,1\}\) (simple graph, no loops); \(y^{ij+}\) and \(y^{ij-}\) have the tie \((i,j)\) set to 1 and 0</td></tr><tr><td>\(g(y)\)</td><td>vector of network statistics</td></tr><tr><td>\(\theta\)</td><td>coefficient vector</td></tr><tr><td>\(\delta_{ij}(y)\)</td><td>change statistic \(g(y^{ij+})-g(y^{ij-})\)</td></tr><tr><td>\(n\)</td><td>number of nodes</td></tr><tr><td>\(x_i\)</td><td>a nodal attribute</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Exponential random graph model (Frank and Strauss 1986; Holland and Leinhardt 1981)</strong> <span class="applies">applies to: any, simple</span></p><div class="formula">\[\Pr_\theta(Y=y)=\frac{\exp\{\theta^{\top}g(y)\}}{\kappa(\theta)},\qquad \kappa(\theta)=\sum_{y'}\exp\{\theta^{\top}g(y')\}\]</div><p class="formula-where">An exponential family on networks with sufficient statistics \(g\). The normalizing constant sums over all networks of the node set, so it is not computable except for tiny \(n\). Defined for simple graphs; the tool networks used in the comparison hold the simple graph underlying the input (loops dropped, repeated pairs once).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Conditional log-odds of a tie</strong> <span class="applies">applies to: any, simple</span></p><div class="formula">\[\operatorname{logit}\Pr_\theta\bigl(Y_{ij}=1\mid Y_{-ij}=y_{-ij}\bigr)=\theta^{\top}\delta_{ij}(y)\]</div><p class="formula-where">Follows from the model; it is what pseudolikelihood fits and what a toggle in a Markov chain uses.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Sum of change statistics</strong> <span class="applies">applies to: any, simple</span></p><div class="formula">\[c(y)=\sum_{(i,j)}\delta_{ij}(y)\]</div><p class="formula-where">The change statistic of every dyad, added over all dyads of the observed network (the quantity that enters the score of the pseudolikelihood). For a term that is a sum over ties it equals the number of dyads in which the tie can add to the statistic.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ergm_change_sums">Ergm change sums</a></td><td><code>ergm_change_sums</code></td><td>1</td><td>Column sums of the change-statistic matrix over all dyads for the listed terms, directed or undirected; the terms are those of ergm_statistics.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ergm.html">ergm (statnet)</a></th></tr></thead><tbody><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">Nodefactor has one statistic (see ergm_statistics).</td><td><span class="st st-w st-nov" title="nodefactor() gives one statistic on two nodes.">no value</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No dyads: every sum is empty, 0, and nodefactor has no level left.</td><td><span class="st st-w st-nov" title="A network of one node has no dyads, and nodefactor() has no level left.">no value</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed networks have \(n(n-1)\) dyads, undirected \(n(n-1)/2\); the change statistics of the same term differ accordingly.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The model is for simple graphs: parallel edges collapse to one tie before any statistic is computed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The model has no loops; loops are dropped.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Two nodes</summary><ul><li><strong>ergm (statnet)</strong>: no value. nodefactor() gives one statistic on two nodes. <em>(conventions.json ergm_change_sums)</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>ergm (statnet)</strong>: no value. A network of one node has no dyads, and nodefactor() has no level left. <em>(conventions.json ergm_change_sums)</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [frank1986markov](../../references.html#frank1986markov) Frank, O.; Strauss, D. (1986) Markov Graphs. *Journal of the American Statistical Association*, 81(395), 832–842. doi:10.1080/01621459.1986.10478342
- [strauss1990pseudolikelihood](../../references.html#strauss1990pseudolikelihood) Strauss, D.; Ikeda, M. (1990) Pseudolikelihood Estimation for Social Networks. *Journal of the American Statistical Association*, 85(409), 204–212. doi:10.1080/01621459.1990.10475327
- [morris2008specification](../../references.html#morris2008specification) Morris, M.; Handcock, M.S.; Hunter, D.R. (2008) Specification of Exponential-Family Random Graph Models: Terms and Computational Aspects. *Journal of Statistical Software*, 24(4), 1–24. doi:10.18637/jss.v024.i04
- [holland1981exponential](../../references.html#holland1981exponential) Holland, P.W.; Leinhardt, S. (1981) An Exponential Family of Probability Distributions for Directed Graphs. *Journal of the American Statistical Association*, 76(373), 33–50. doi:10.1080/01621459.1981.10477598

## Ergm change sums {#ergm_change_sums}

**Not established for every form.** `ergm_terms_change_sums_bipartite`, `ergm_terms_change_sums_directed`, `ergm_terms_change_sums_undirected`: the reading or the scale is ergm (statnet)'s own, which the reference restates.

**One source on some networks:** `ergm_terms_change_sums_directed_contested` on 2 of 4, `ergm_terms_change_sums_undirected_contested` on 6 of 8.

Measure id: `ergm_change_sums`. Original family: Statistical fitting.

<p><strong>Definition.</strong> Column sums of the change-statistic matrix over all dyads for the listed terms, directed or undirected; the terms are those of ergm_statistics.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ergm.html">ergm (statnet)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): Every term agrees except two. <em>(reason incomplete)</em> <a href="#why-ergm_change_sums-ergm">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 7 (entries of the manifest, by tool)</summary>
<ul>
<li>ergm (statnet): <code>ergm_change_sums_directed</code>, <code>ergm_change_sums_undirected</code>, <code>ergm_terms_change_sums_bipartite</code>, <code>ergm_terms_change_sums_directed</code>, <code>ergm_terms_change_sums_directed_contested</code>, <code>ergm_terms_change_sums_undirected</code>, <code>ergm_terms_change_sums_undirected_contested</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ergm_change_sums-ergm"></a>**[ergm (statnet)](../../tools/ergm.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Every term agrees except two. Symmetrize(~triangle, rule = "weak"), F420: ergm's change statistic counts the shared partners of a pair in the symmetrized network without the pairs tied both ways (multi\_loops\_dir: 332, the definition 382), while its own statistic, summary() with the tie less summary() without it, gives the definition's change at every pair. cycle(3:4) on three nodes: ergm writes no statistic for the longer cycle, where the definition counts none. F129: the changes of the statistics that ergm\_terms\_stats\_directed\_contested names, which are not those the help pages describe. Every term agrees except tripercent, which ergm computes in single precision: its ratio T / (T + O) is rounded to a 32-bit float before the factor 100 (karate: 100 x float32(3/38) = 7.8947365283966064 against 300/38 = 7.894736842105263), and which it writes as 0 where there is no two-path among the nodes of the term, 0 / 0 by the definition. A change statistic that starts from no two-path is the whole value in ergm and undefined here. ergm's change statistics for these terms are not the differences of its own statistics. opentriad: each change statistic of a pair that the toggle moves carries an offset of -2^32 (complete6: -15 x 2^32 - 60 over its 15 pairs, the definition's -60; an unsigned 32-bit count wrapping below zero). degcrossprod: the change is the new sum of d\_i d\_j over the edges divided by twice the old edge count (complete6: each removal changes summary()'s 25/2 to 155/14, a change of 10/7, but ergmMPLE reports 13/6 = 25/2 - 310/30). degcor: summary() is undefined on regular graphs (zero variance) and ergm's change sums are finite or infinite where the definition's are NaN, and differ elsewhere (star8: 7.444 against 294/99). ergm (statnet) 4.12.0 was run. Of 60 comparisons with the reference value 40 agree and 20 differ, on complete5\_dir, complete6, cycle7\_dir, florentine, kite, multi\_loops\_dir and 5 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ergm_change_sums_directed</code></td><td>ergm (statnet)</td><td>directed</td><td>no-value-on-some-inputs</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes</td><td>direction, normalization</td><td>abs 1e-14, rel 1e-12</td><td><code>mple &lt;- ergmMPLE(nw ~ &lt;the terms of ergm_stats_directed&gt;, output = "matrix"); colSums(mple$predictor * mple$weights)</code></td><td>nodefactor() gives one statistic on two nodes (see ergm_stats_directed).</td></tr><tr><td><code>ergm_change_sums_undirected</code></td><td>ergm (statnet)</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) null_graph, (no value) one_node, (no value) two_nodes</td><td>direction, normalization</td><td>abs 1e-14, rel 1e-12</td><td><code>mple &lt;- ergmMPLE(nw ~ &lt;the terms of ergm_stats_undirected&gt;, output = "matrix"); colSums(mple$predictor * mple$weights)</code></td><td>A network of one node has no dyads, and nodefactor() has no level left (see ergm_stats_undirected).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/ergm.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/ergm.yaml); [harness/golden/ergm/](https://github.com/knapply/net-oracles/tree/main/harness/golden/ergm/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ergm_change_sums_directed</code></td><td>ergm (statnet)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_ergm.R">r_ergm.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/ergm/complete5_dir/ergm_change_sums_directed.csv">complete5_dir</a></td></tr><tr><td><code>ergm_change_sums_undirected</code></td><td>ergm (statnet)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_ergm.R">r_ergm.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/ergm/karate/ergm_change_sums_undirected.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hunter2008ergm](../../references.html#hunter2008ergm)
{% endraw %}
