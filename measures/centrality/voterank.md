---
title: "VoteRank"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# VoteRank {#concept-top}

**Not established: one source.** [Voterank](#cx_voterank): see the first lines there.

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `voterank`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(\bar k\)</td><td>mean degree of the graph</td></tr><tr><td>\(a_v\)</td><td>voting ability of \(v\), initially 1</td></tr><tr><td>\(s_v\)</td><td>score of \(v\): total voting ability of its neighbours</td></tr></tbody></table></div>

## Definition {#concept-definition}

VoteRank: up to a given number of influential spreaders, chosen one at a time by voting, in the order chosen.

<div class="formula-block"><p class="formula-name"><strong>VoteRank (Zhang et al. 2016)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[s_v=\sum_{u\in N(v)}a_u;\ \ \text{select }v^*=\arg\max_{v\notin S}s_v;\ \ a_{v^*}\leftarrow 0;\ \ a_u\leftarrow\max\bigl(a_u-\tfrac1{\bar k},0\bigr)\ \ (u\in N(v^*))\]</div><p class="formula-where">Up to \(r\) spreaders are chosen one at a time; the output is the sequence of chosen nodes. Ties between equal scores are resolved by the implementation's order (the definition does not fix it).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cx_voterank">Voterank</a></td><td><code>cx_voterank</code></td><td>2</td><td>The sequence of up to \(r\) nodes chosen by the voting rounds above.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">The one node has score 0; whether it is chosen depends on the stopping rule (a score of 0 ends the selection).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All scores 0: nothing is chosen.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">Score 0: never chosen while others have votes.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal top scores need a tie-break; the definition leaves it open, so the order of chosen nodes can differ between implementations.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(r\ge 1\); \(\bar k=0\) (no edges) makes the decrement \(1/\bar k\) undefined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [zhang2016identifying](../../references.html#zhang2016identifying) Zhang, J.X.; Chen, D.B.; Dong, Q.; Zhao, Z.D. (2016) Identifying a Set of Influential Spreaders in Complex Networks. *Scientific Reports*, 6, 27823. doi:10.1038/srep27823

## Voterank {#cx_voterank}

**Not established: one source.** The reading or the scale is NetworkX's own, which the reference restates (`cx_voterank`).

Measure id: `cx_voterank`. Original family: Centrality.

**Definition.** VoteRank: up to a given number of influential spreaders, chosen one at a time by voting, in the order chosen.

<p><strong>What is computed.</strong> The sequence of up to \(r\) nodes chosen by the voting rounds above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0 (F261). <a href="#why-cx_voterank-networkx">details</a></td><td><code>voterank</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cx_voterank-graphtool">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>cx_voterank</code></li>
<li>NetworkX: <code>cx_voterank</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_voterank-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0 (F261). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 2 comparisons with the reference value 0 agree and 2 differ. Findings: [F261](../../findings.html#f261). **State by the comparisons alone** (checked, differs by convention): Two nodes can have exactly the same number of votes; the reference value elects the first in the order of the nodes, while NetworkX's floating-point sums leave the other one ahead by a rounding error, and the order differs from there on. NetworkX 3.7 was run. Of 2 comparisons with the reference value 0 agree and 2 differ, on real\_small\_bea\_use71 and weighted\_und.
- <a id="why-cx_voterank-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_voterank</code></td><td>NetworkX</td><td>any</td><td>differs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.voterank(G)</code></td><td>In the fourth round nodes 23 and 43 of weighted_und score exactly 939/133 each; the definition elects the first in node order, while NetworkX's floating-point sums leave 43 a rounding error ahead, so the two orders differ from the fourth node on. On bea_use71 nodes 7 and 30 tie exactly at 37312/3881 in round 39, and the two orders swap them. Neither the rule nor NetworkX's documentation orders a tie, so both lists are right, and one may end sooner than the other (case cx_voterank--networkx--12aea983: 3, 4, 1 against 3, 4, 0, 1). On generated graphs the same rounding also makes NetworkX elect nodes without a vote (F261): it takes 1 / &lt;k&gt; off a voting ability in double precision, 1 - 1/3 - 1/3 - 1/3 is 1.1e-16, and a score made of such rests counts as votes, where its documentation returns "only nodes with positive number of votes" (case cx_voterank--networkx--f9d94650: 9 nodes against 7). On these two networks both lists end where the exact scores do. No tag marks such a graph, so the fuzz lane holds NetworkX's list to the rounds themselves (fuzz/known/oracle_bugs.toml, O38).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_voterank</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_voterank.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f261">F261</a></td><td>NetworkX</td><td>defect</td><td>voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0</td></tr></tbody></table></div>

**References:** [zhang2016identifying](../../references.html#zhang2016identifying)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
