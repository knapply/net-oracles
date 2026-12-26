---
title: "Share of ties inside each group"
layout: default
parent: "Mixing and assortativity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Share of ties inside each group {#concept-top}

**Not established: one source.** [Observed and baseline share](#group_shares): see the first lines there.

Family: [Mixing and assortativity](index.html). Subfamily: Segregation and homophily indices. Concept id: `group_shares`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n_g\)</td><td>number of members of group \(g\); \(n\) nodes in all</td></tr><tr><td>\(I_g\)</td><td>ties of the members of \(g\) to members of \(g\), counted once for each member: a tie inside the group counts twice</td></tr><tr><td>\(E_g\)</td><td>ties of the members of \(g\) to other groups, counted once each</td></tr></tbody></table></div>

## Definition {#concept-definition}

For each group the share of its members' ties that stay in the group, beside the share that ties drawn without regard to groups would have.

*Definition partly written:* The comparison names no source for these shares, and none was found. The formulas are those it computes.

<div class="formula-block"><p class="formula-name"><strong>Observed share</strong> <span class="applies">applies to: any</span></p><div class="formula">\[S_g=\frac{I_g}{I_g+E_g}\]</div><p class="formula-where">Defined for a group whose members have a tie.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Baseline</strong> <span class="applies">applies to: any</span></p><div class="formula">\[W_g=\frac{n_g-1}{n-1}\]</div><p class="formula-where">The share of the other nodes that are in the group. Defined for \(n\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#group_shares">Observed and baseline share</a></td><td><code>group_shares</code></td><td>0</td><td>For every group \((n_g,I_g,E_g,S_g,W_g)\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(W_g=0/0\) and there is no tie: neither share is defined.</td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(I_g+E_g=0\): \(S_g\) is not defined; \(W_g\) is.</td></tr><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">A group of one node has \(I_g=0\) and \(W_g=0\); if all nodes are in one group, \(S_g=1\) where it has a tie, and \(W_g=1\).</td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Left out: a tie of a node with itself says nothing about its choice between groups. Counting them raises \(I_g\).</td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Every parallel edge counts.</td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed: sent and received ties are counted together unless one of them is asked for; a tie inside the group then counts once.</td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## Observed and baseline share {#group_shares}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`group_shares`).

Measure id: `group_shares`. Original family: Mixing and assortativity.

Name: Share of ties inside each group, with its baseline.

**Definition.** Per group its size, the ties of its members inside and outside it, the share inside, and the share expected from its size.

<p><strong>What is computed.</strong> For every group \((n_g,I_g,E_g,S_g,W_g)\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>homophily (a second source, not a surveyed tool): <code>group_shares</code></li>
</ul>
</details>

**Rules fitted to the tool's output.** Each of these rules was found by running the tool: its documentation does not state it. That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a definition and no second source.

- homophily, <code>group_shares</code>: fitted to the tool's output, <code>group_shares_as_homophily</code>
{% endraw %}
