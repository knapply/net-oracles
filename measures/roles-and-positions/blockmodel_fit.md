---
title: "Fit of a blockmodel to its network"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Fit of a blockmodel to its network {#concept-top}

**Not established: one source.** [Squared correlation](#block_fit): see the first lines there.

Family: [Roles and positions](index.html). Subfamily: Blockmodels. Concept id: `blockmodel_fit`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(x_{ij}\)</td><td>1 if there is a tie from \(i\) to \(j\), else 0</td></tr><tr><td>\(b(i)\)</td><td>block of node \(i\)</td></tr><tr><td>\(d_{rs}\)</td><td>density of the ties from block \(r\) to block \(s\) over pairs of distinct nodes</td></tr><tr><td>\(\bar x,\ \bar d\)</td><td>means of \(x_{ij}\) and of \(d_{b(i)b(j)}\) over all ordered pairs \(i\ne j\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

How much of the pattern of ties the block densities account for: the squared correlation between the ties and the density of the block each of them lies in.

*Definition partly written:* The comparison names no source for the squared correlation as a measure of fit, and none was found. The block densities are those of the block density page.

<div class="formula-block"><p class="formula-name"><strong>Density of the network</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\bar x=\frac{1}{n(n-1)}\sum_{i\ne j}x_{ij}\]</div><p class="formula-where">Reported beside the fit. Defined for \(n\ge2\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Fit</strong> <span class="applies">applies to: any</span></p><div class="formula">\[R^2=\frac{\Bigl(\sum_{i\ne j}(x_{ij}-\bar x)(d_{b(i)b(j)}-\bar d)\Bigr)^2}{\sum_{i\ne j}(x_{ij}-\bar x)^2\ \sum_{i\ne j}(d_{b(i)b(j)}-\bar d)^2}\]</div><p class="formula-where">From 0 to 1; 1 when every block is full or empty. Defined when both the ties and the block densities vary.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#block_fit">Squared correlation</a></td><td><code>block_fit</code></td><td>1</td><td>The density of the network and the squared correlation, for a partition of the nodes that is given.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">There is no pair of distinct nodes: neither value is defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Density 0; the ties do not vary, so \(R^2\) is 0/0: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Density 1; the ties do not vary: \(R^2\) is not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">If all blocks have the same density, as with a single block, the densities do not vary and \(R^2\) is 0/0, although the ties may vary.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops are left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges count as one tie.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">An undirected tie is counted in both directions, which changes neither value.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [white1976social](../../references.html#white1976social) White, H.C.; Boorman, S.A.; Breiger, R.L. (1976) Social structure from multiple networks. I. Blockmodels of roles and positions. *American Journal of Sociology*, 81(4), 730–780. doi:10.1086/226141

## Squared correlation {#block_fit}

**Not established: one source.** A value of it is still to be written by the next run of the tools (`block_fit`).

Measure id: `block_fit`. Original family: Roles and positions.

Name: Fit of a blockmodel (squared correlation).

**Definition.** The density of a network and the squared correlation of its ties with the density of their blocks.

<p><strong>What is computed.</strong> The density of the network and the squared correlation, for a partition of the nodes that is given.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-block_fit-sna">details</a></td><td><code>blockmodel; gden</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>block_fit</code></li>
<li>stats (a second source, not a surveyed tool): <code>block_fit</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-block_fit-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> sna 2.8 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [white1976social](../../references.html#white1976social)

**Tools cited:** [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
