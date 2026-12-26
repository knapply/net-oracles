---
title: "Posterior of a stochastic block model"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Posterior of a stochastic block model {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: Model fitting. Concept id: `sbm_posterior`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(b\)</td><td>a partition of the nodes into blocks that have no names: partitions that differ only in the labels are one</td></tr><tr><td>\(\Sigma(b)\)</td><td>description length of the network with the partition, in nats</td></tr><tr><td>\(\beta\)</td><td>inverse temperature; 1 for the posterior</td></tr></tbody></table></div>

## Definition {#concept-definition}

The probability of every partition of the nodes into blocks given the network, and drawing partitions with that probability instead of taking only the best one (Peixoto 2017).

*Definition partly written:* The papers by Peixoto (2017, 2020) could not be read here. The description length is that of the block model fit page, whose closed forms are not transcribed; the weight of a partition is the one the comparison enumerates and the sampler documents.

<div class="formula-block"><p class="formula-name"><strong>Posterior (Peixoto 2017)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P_\beta(b)=\frac{e^{-\beta\Sigma(b)}}{\sum_{b'}e^{-\beta\Sigma(b')}}\]</div><p class="formula-where">The sum runs over all partitions of the node set, so it can be worked out only for a few nodes; a Markov chain draws from \(P_\beta\) without it (Peixoto 2020).</p></div>

<div class="formula-block"><p class="formula-name"><strong>What is compared</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\pi_{ij}=\sum_{b:\ b_i=b_j}P_\beta(b),\qquad P_\beta(B=k)=\sum_{b:\ |b|=k}P_\beta(b)\]</div><p class="formula-where">The chance that two nodes share a block, and that there are \(k\) blocks. Both can be estimated from draws.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#sbm_sample_posterior">Posterior sampling</a></td><td><code>sbm_sample_posterior</code></td><td>1</td><td>\(\pi_{ij}\) for all pairs \(i&lt;j\), then \(P_\beta(B=k)\) for \(k=1,\dots,n\): without and with degree correction at \(\beta=1\), and without it at \(\beta=\tfrac12\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">One partition, with probability 1.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Defined by the priors alone; not compared.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(\beta=0\) gives every partition the same probability; \(\beta\to\infty\) leaves only those of least description length.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Partitions with the same description length have the same probability.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The model is one of multigraphs: every parallel edge counts.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [peixoto2017nonparametric](../../references.html#peixoto2017nonparametric) Peixoto, T.P. (2017) Nonparametric Bayesian inference of the microcanonical stochastic block model. *Physical Review E*, 95(1), 012317. doi:10.1103/PhysRevE.95.012317
- [peixoto2020mergesplit](../../references.html#peixoto2020mergesplit) Peixoto, T.P. (2020) Merge-split Markov chain Monte Carlo for community detection. *Physical Review E*, 102(1), 012305. doi:10.1103/PhysRevE.102.012305

## Posterior sampling {#sbm_sample_posterior}

Measure id: `sbm_sample_posterior`. Original family: Statistical fitting.

Name: Sampling the posterior of a block model.

**Definition.** Partitions drawn with their posterior probability: how often two nodes share a block, and how many blocks there are.

<p><strong>What is computed.</strong> \(\pi_{ij}\) for all pairs \(i&lt;j\), then \(P_\beta(B=k)\) for \(k=1,\dots,n\): without and with degree correction at \(\beta=1\), and without it at \(\beta=\tfrac12\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-sbm_sample_posterior-graphtool">details</a></td><td><code>BlockState.multiflip_mcmc_sweep</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>sbm_posterior</code>, <code>sbm_posterior_dc</code>, <code>sbm_posterior_tempered</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-sbm_sample_posterior-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [peixoto2017nonparametric](../../references.html#peixoto2017nonparametric), [peixoto2020mergesplit](../../references.html#peixoto2020mergesplit)

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
