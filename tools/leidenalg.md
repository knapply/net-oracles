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
{% endraw %}
