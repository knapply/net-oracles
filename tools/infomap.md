---
title: "Infomap"
layout: default
parent: Tools
---

{% raw %}

# Infomap

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>infomap</code></td></tr><tr><td>Language</td><td>C++ / Python</td></tr><tr><td>Version tested</td><td>2.16.0</td></tr><tr><td>License</td><td>AGPL-3.0-or-later</td></tr><tr><td>Homepage</td><td><https://www.mapequation.org/infomap/></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#rosvall2008maps">rosvall2008maps</a></td></tr></tbody></table></div>

## How it was run

Imported in CPython; run on edge lists with several trials.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Communities</td><td>Other detection algorithms</td><td><a href="../measures/communities/infomap.html">Infomap</a></td><td><a href="../measures/communities/infomap.html#infomap">Infomap</a></td><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td></td><td>Different convention (self-loops): Infomap counts an undirected self-loop once in the flow of its node; the reference value counts it twice, as in the node's degree. <a href="../measures/communities/infomap.html#why-infomap-infomap">details</a></td></tr></tbody></table></div>
{% endraw %}
