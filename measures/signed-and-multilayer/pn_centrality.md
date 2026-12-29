---
title: "Positive-negative centrality"
layout: default
parent: "Signed and multilayer"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Positive-negative centrality {#concept-top}

**Not established for directed networks.** [Positive-negative centrality (signed ties)](#pn_centrality): see the first lines there.

Family: [Signed and multilayer](index.html). Subfamily: Signed networks. Concept id: `pn_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n\)</td><td>number of nodes</td></tr><tr><td>\(P,N\)</td><td>the matrices of the positive and of the negative ties, 0 or 1</td></tr><tr><td>\(I\)</td><td>the identity matrix</td></tr><tr><td>\(\mathbf 1\)</td><td>the vector of ones</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Positive-negative centrality (Everett and Borgatti 2014)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[PN=\Bigl(I-\frac{1}{2n-2}A\Bigr)^{-1}\mathbf 1,\qquad A=P-2N\]</div><p class="formula-where">A tie to a well placed node adds to a score, a negative tie takes off twice as much. The factor \(1/(2n-2)\) keeps the inverse defined. For ties received, \(A\) is replaced by \(A^{\mathsf T}\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#pn_centrality">Positive-negative centrality (signed ties)</a></td><td><code>pn_centrality</code></td><td>2</td><td>The scores for ties sent and for ties received, the signs taken from the weights or from a stated rule.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/signnet.html">signnet</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(A=0\): every score is 1.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without ties has score 1.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(2n-2=0\): not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">\(A\) gives the score by ties sent and \(A^{\mathsf T}\) by ties received; they are the same on an undirected network.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">The sign says to which matrix a tie belongs.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [everett2014networks](../../references.html#everett2014networks) Everett, M.G.; Borgatti, S.P. (2014) Networks Containing Negative Ties. *Social Networks*, 38, 111–120.

## Positive-negative centrality (signed ties) {#pn_centrality}

**Not established for directed networks.** Two readings of the index exist for directed networks: ours solves one system for the ties sent or the ties received, signnet solves a system that couples the two (F162), and neither has been checked against Everett and Borgatti (2014). What would settle it: the definition for directed networks in the paper itself: Everett and Borgatti (2014), Networks containing negative ties, Social Networks 38, 111-120.

**Not established for every form.** `pn_centrality_coupled`, `pn_centrality_signed_coupled`, `pn_centrality_signed_in_coupled`: the reading or the scale is signnet's own, which the reference restates.

**One source on some networks:** `pn_centrality` on 14 of 40, `pn_centrality_signed` on 14 of 40, `pn_centrality_signed_in` on 14 of 17.

Measure id: `pn_centrality`. Original family: Signed and multilayer.

<p><strong>Definition.</strong> The scores for ties sent and for ties received, the signs taken from the weights or from a stated rule.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-pn_centrality-ucinet">details</a></td><td><code>pncent</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/signnet.html">signnet</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (direction): On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). <a href="#why-pn_centrality-signnet">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>signnet: <code>pn_centrality</code>, <code>pn_centrality_coupled</code>, <code>pn_centrality_signed</code>, <code>pn_centrality_signed_coupled</code>, <code>pn_centrality_signed_in</code>, <code>pn_centrality_signed_in_coupled</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-pn_centrality-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-pn_centrality-signnet"></a>**[signnet](../../tools/signnet.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). The reference value applies equation 3 of Everett and Borgatti (2014) to the directed matrix. signnet's system gives its values on every directed network compared, and undirected networks agree. signnet 1.1.0 was run. Of 97 comparisons with the reference value 55 agree and 42 differ, on cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, pair, real\_small\_bea\_use71 and 9 more. Findings: [F162](../../findings.html#f162).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>pn_centrality</code></td><td>signnet</td><td>any</td><td>differs</td><td>directed, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>signnet::pn_index(g, mode = 'out') on the signed simple graph (E(g)$sign)</code></td><td>Another system on a directed graph (F162). signnet 1.1.0's pn_index couples sent and received ties: out = 1 + A in / (2n - 2) and in = 1 + A' out / (2n - 2), each node's out value from the in values of the nodes it sends to and back, so out = (I - A A' / (2n - 2)^2)^-1 (I + A / (2n - 2)) 1. The definition applies eq. 3 of Everett and Borgatti (2014) to the directed matrix: out = 1 + A out / (2n - 2). On the directed 7-cycle the coupled system gives every node 1 / (1 - a_i / (2n - 2)), a_i the value of the node's one tie. The coupled system, written out in the definition oracle (pn_centrality_coupled), gives signnet's values on every directed fixture, so it accounts for the difference. Undirected graphs match: there A is symmetric and the two systems have the same solution.</td></tr><tr><td><code>pn_centrality_signed</code></td><td>signnet</td><td>any</td><td>differs</td><td>directed, (no value) one_node</td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>signnet::pn_index(g, mode = 'out') on the signed simple graph (E(g)$sign by rule)</code></td><td>Another system on a directed graph (F162). signnet 1.1.0's pn_index couples sent and received ties: out = 1 + A in / (2n - 2) and in = 1 + A' out / (2n - 2), each node's out value from the in values of the nodes it sends to and back, so out = (I - A A' / (2n - 2)^2)^-1 (I + A / (2n - 2)) 1. The definition applies eq. 3 of Everett and Borgatti (2014) to the directed matrix: out = 1 + A out / (2n - 2). On the directed 7-cycle the coupled system gives every node 1 / (1 - a_i / (2n - 2)), a_i the value of the node's one tie. The coupled system, written out in the definition oracle (pn_centrality_signed_coupled), gives signnet's values on every directed fixture, so it accounts for the difference. Undirected graphs match: there A is symmetric and the two systems have the same solution.</td></tr><tr><td><code>pn_centrality_signed_in</code></td><td>signnet</td><td>directed</td><td>differs</td><td>directed</td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>signnet::pn_index(g, mode = 'in') on the signed simple graph (E(g)$sign by rule)</code></td><td>Another system on a directed graph (F162). signnet 1.1.0's pn_index couples sent and received ties: out = 1 + A in / (2n - 2) and in = 1 + A' out / (2n - 2), each node's out value from the in values of the nodes it sends to and back, so out = (I - A A' / (2n - 2)^2)^-1 (I + A / (2n - 2)) 1. The definition applies eq. 3 of Everett and Borgatti (2014) to the directed matrix: out = 1 + A out / (2n - 2). On the directed 7-cycle the coupled system gives every node 1 / (1 - a_i / (2n - 2)), a_i the value of the node's one tie. The coupled system, written out in the definition oracle (pn_centrality_signed_in_coupled), gives signnet's values on every directed fixture, so it accounts for the difference. Undirected graphs match: there A is symmetric and the two systems have the same solution.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/signed.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/signed.yaml); [harness/golden/signnet/](https://github.com/knapply/net-oracles/tree/main/harness/golden/signnet/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>pn_centrality</code></td><td>signnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_signed.R">r_signed.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/signnet/karate/pn_centrality.csv">karate</a></td></tr><tr><td><code>pn_centrality_signed</code></td><td>signnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_signed.R">r_signed.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/signnet/karate/pn_centrality_signed.csv">karate</a></td></tr><tr><td><code>pn_centrality_signed_in</code></td><td>signnet</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_signed.R">r_signed.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/signnet/complete5_dir/pn_centrality_signed_in.csv">complete5_dir</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f162">F162</a></td><td>signnet</td><td>convention</td><td>pn_index on a directed graph couples sent and received ties</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [tool_signnet](../../references.html#tool_signnet)
{% endraw %}
