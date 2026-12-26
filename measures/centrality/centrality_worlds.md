---
title: "Centrality of an uncertain network"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Centrality of an uncertain network {#concept-top}

Family: [Centrality](index.html). Subfamily: Distance-based. Concept id: `centrality_worlds`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(p\)</td><td>probability that an edge exists; each edge is drawn for itself, parallel edges too</td></tr><tr><td>\(G_1,\dots,G_k\)</td><td>the networks drawn</td></tr><tr><td>\(d_w(u,v)\)</td><td>number of edges on a shortest path from \(u\) to \(v\) in \(G_w\)</td></tr><tr><td>\(r_w(v)\)</td><td>number of nodes other than \(v\) from which \(v\) is reached in \(G_w\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Centrality when each tie exists only with some probability: the measure is computed in many networks drawn from those probabilities (possible worlds) and summarized for each node.

*Definition partly written:* The papers the comparison names for possible worlds (Potamias et al. 2010) and for the effect of missing ties on centrality (Frantz et al. 2009; Smith and Moody 2013) could not be read here. Which ties a given seed draws is no part of a definition, so the drawn networks are an input that every source shares: what is compared is the value in each of them, not the drawing.

<div class="formula-block"><p class="formula-name"><strong>Probability of a world</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P(G_w)=p^{\,|E_w|}(1-p)^{\,|E|-|E_w|}\]</div><p class="formula-where">\(E_w\subseteq E\) are the edges that exist in \(G_w\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Closeness in a world (Wasserman and Faust 1994)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[C_w(v)=\frac{r_w(v)}{n-1}\cdot\frac{r_w(v)}{\sum_{u}d_w(u,v)}\]</div><p class="formula-where">The sum is over the nodes that reach \(v\). It is 0 where no node reaches \(v\), since the first factor is.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Harmonic centrality in a world</strong> <span class="applies">applies to: any</span></p><div class="formula">\[H_w(v)=\sum_{u\ne v,\ d_w(u,v)&lt;\infty}\frac1{d_w(u,v)}\]</div><p class="formula-where">Not normalized.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Summary over the worlds</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\bar C(v)=\frac1k\sum_{w}C_w(v),\qquad s(v)=\sqrt{\tfrac1{k-1}\sum_w\bigl(C_w(v)-\bar C(v)\bigr)^2}\]</div><p class="formula-where">With the quantiles at 0.05, 0.5 and 0.95, interpolated linearly between the ordered values (Hyndman and Fan's type 7). \(s\) is defined for \(k\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#centrality_worlds">Over sampled possible worlds</a></td><td><code>centrality_worlds</code></td><td>1</td><td>Closeness, harmonic centrality or the number of nodes \(r_w(v)\) that reach \(v\), for every node in every world; or the summary of the closeness over the worlds.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Every value is 0: no other node exists.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Every world is the network itself; every value is 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">0 in every world.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Distances into \(v\) are used in a directed network.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights are ignored: distances count edges.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Two nodes joined by \(q\) parallel edges stay adjacent with probability \(1-(1-p)^q\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is on no shortest path and changes nothing.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">A drawn network is often disconnected even where the network is not, which is why the form of closeness must be stated.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(p=1\) gives the centrality of the network itself, \(p=0\) gives 0 everywhere.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [potamias2010nearest](../../references.html#potamias2010nearest) Potamias, M.; Bonchi, F.; Gionis, A.; Kollios, G. (2010) k-Nearest Neighbors in Uncertain Graphs. *Proceedings of the VLDB Endowment*, 3(1), 997–1008. doi:10.14778/1920841.1920967
- [frantz2009robustness](../../references.html#frantz2009robustness) Frantz, T.L.; Cataldo, M.; Carley, K.M. (2009) Robustness of Centrality Measures under Uncertainty: Examining the Role of Network Topology. *Computational and Mathematical Organization Theory*, 15(4), 303–328. doi:10.1007/s10588-009-9063-5
- [smith2013structural](../../references.html#smith2013structural) Smith, J.A.; Moody, J. (2013) Structural Effects of Network Sampling Coverage I: Nodes Missing at Random. *Social Networks*, 35(4), 652–668. doi:10.1016/j.socnet.2013.09.003
- [wasserman1994social](../../references.html#wasserman1994social) Wasserman, S.; Faust, K. (1994) Social Network Analysis: Methods and Applications. doi:10.1017/CBO9780511815478

## Over sampled possible worlds {#centrality_worlds}

**Not established for every form.** `worlds_closeness_summary`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

Measure id: `centrality_worlds`. Original family: Centrality.

Name: Centrality over sampled possible worlds.

**Definition.** Closeness, harmonic centrality or reach of each node in every drawn network, or their summary.

<p><strong>What is computed.</strong> Closeness, harmonic centrality or the number of nodes \(r_w(v)\) that reach \(v\), for every node in every world; or the summary of the closeness over the worlds.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-centrality_worlds-networkx">details</a> Before comparing, our script takes a step (<code>worlds_reach</code>): 1 subtracted. NetworkX itself returns the size of the node's component, the node itself included.</td><td><code>closeness_centrality; harmonic_centrality; ancestors; node_connected_component</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>worlds_closeness</code>, <code>worlds_closeness_summary</code>, <code>worlds_harmonic</code>, <code>worlds_reach</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centrality_worlds-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [potamias2010nearest](../../references.html#potamias2010nearest), [frantz2009robustness](../../references.html#frantz2009robustness), [smith2013structural](../../references.html#smith2013structural), [wasserman1994social](../../references.html#wasserman1994social)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
