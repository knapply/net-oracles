---
title: "leidenalg"
layout: default
parent: Tools
---

{% raw %}

# leidenalg

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>leidenalg</code></td></tr><tr><td>Language</td><td>C++ / Python</td></tr><tr><td>Version tested</td><td>0.12.0</td></tr><tr><td>License</td><td>GPL-3.0-or-later</td></tr><tr><td>Homepage</td><td><https://leidenalg.readthedocs.io></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#traag2019louvain">traag2019louvain</a></td></tr></tbody></table></div>

## How it was run

Imported in CPython over python-igraph's graph objects and run as a black box through find\_partition (its source is never read); the Leiden method's own implementation by its authors, a second source for the Leiden seed samples.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Communities</td><td>Modularity-based detection</td><td><a href="../measures/communities/modularity_maximization.html">Modularity maximization (Louvain, Leiden, greedy, spectral, exact)</a></td><td><a href="../measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td></td><td>Different convention (random choices): The Leiden algorithm leaves open how the refinement picks the part a node is merged into, and leidenalg and igraph document different rules. <a href="../measures/communities/modularity_maximization.html#why-leiden-leidenalg">details</a> Before comparing, our script takes a step (<code>leiden_cpm</code>, <code>leiden_seeds_cpm</code>): 0.1 n subtracted and the rest divided by 2m. leidenalg itself returns the quality without the factor 1/(2m), the diagonal left out of its sum.</td></tr></tbody></table></div>
{% endraw %}
