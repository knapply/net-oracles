---
title: "Chromatic and Tutte polynomials"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Chromatic and Tutte polynomials {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Coloring. Concept id: `graph_polynomials`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(x,y\)</td><td>indeterminates</td></tr><tr><td>\(c(A)\)</td><td>number of connected components of the spanning subgraph \((V,A)\)</td></tr><tr><td>\(r(A)\)</td><td>rank \(n-c(A)\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Chromatic polynomial (Birkhoff 1912; Whitney)</strong> <span class="applies">applies to: simple</span></p><div class="formula">\[P(G,x)=\sum_{A\subseteq E}(-1)^{|A|}x^{c(A)}\]</div><p class="formula-where">\(P(G,k)\) counts the proper \(k\)-colourings (maps \(V\to\{1..k\}\) with adjacent nodes different) for integer \(k\). Deletion-contraction: \(P(G)=P(G-e)-P(G/e)\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Tutte polynomial (Tutte 1954)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[T(G;x,y)=\sum_{A\subseteq E}(x-1)^{r(E)-r(A)}(y-1)^{|A|-r(A)}\]</div><p class="formula-where">A two-variable invariant specializing to the chromatic polynomial, \(P(G,x)=(-1)^{n-c}x^{c}\,T(G;1-x,0)\), to the number of spanning trees, \(T(1,1)\), and to other counts. Both sums have \(2^m\) terms.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_chromatic_polynomial">Chromatic polynomial</a></td><td><code>cat_chromatic_polynomial</code></td><td>1</td><td>The chromatic polynomial; documented only.</td></tr><tr><td><a href="#st_polynomials">Polynomials</a></td><td><code>st_polynomials</code></td><td>1</td><td>The coefficients of the chromatic and Tutte polynomials of the simple graph; exponential cost.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(P=1\) (one colouring of no nodes).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(P=x^n\).</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(P=x\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(P(K_n,x)=x(x-1)\cdots(x-n+1)\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop makes every colouring improper: \(P=0\).</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges do not change \(P\) but do change the Tutte polynomial.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">\(P\) is the product over the components.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directions are ignored.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [birkhoff1912determinant](../../references.html#birkhoff1912determinant) Birkhoff, G.D. (1912) A Determinant Formula for the Number of Ways of Coloring a Map. *Annals of Mathematics*, 14(1/4), 42–46. doi:10.2307/1967597
- [tutte1954contribution](../../references.html#tutte1954contribution) Tutte, W.T. (1954) A Contribution to the Theory of Chromatic Polynomials. *Canadian Journal of Mathematics*, 6, 80–91. doi:10.4153/CJM-1954-010-9

## Chromatic polynomial {#cat_chromatic_polynomial}

Measure id: `cat_chromatic_polynomial`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The chromatic polynomial; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_chromatic_polynomial-networkx">details</a></td><td><code>chromatic_polynomial</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_chromatic_polynomial-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Polynomials {#st_polynomials}

Measure id: `st_polynomials`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The coefficients of the chromatic and Tutte polynomials of the simple graph; exponential cost.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>tutte_polynomial</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_polynomials</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_polynomials</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>coefficients of sympy.Poly(nx.chromatic_polynomial(G), x) and of nx.tutte_polynomial(G) in x, y; asked up to 20 edges, a limit of the script</code></td><td>NetworkX is not asked above 20 edges. That is a limit of this validation's script and no limit of NetworkX: its recursion grows exponentially with the edges, and the direct evaluation that checks it stops there too.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_polynomials</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete6/st_polynomials.csv">complete6</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
