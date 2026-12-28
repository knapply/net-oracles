---
title: "Graph description and exchange formats"
layout: default
parent: "Input and output"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph description and exchange formats {#concept-top}

Family: [Input and output](index.html). Subfamily: Graph description formats. Concept id: `graph_markup_io`. 14 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(\mathrm{write}_f,\ \mathrm{read}_f\)</td><td>writer and reader of format \(f\)</td></tr><tr><td>\(\mathrm{carry}(f)\)</td><td>the features format \(f\) can store: node identifiers, edge endpoints with direction, edge weights, node attributes</td></tr><tr><td>\(\simeq_{\mathrm{carry}(f)}\)</td><td>equality of two networks on the features in \(\mathrm{carry}(f)\): same node identifiers, same multiset of directed edges, same weights and attributes</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The format grammars (GEXF, GML, GraphML, Pajek, node-link JSON) are specified in documents not read for this survey; only the round-trip property that was compared is stated. DIMACS, GRAPH6, GRAPHDB, GRAPHVIZ, LEDA, LEMON, NODELINKJSON, SVG and TSPLIB are listed by documented tools and are not specified in the sources.

<div class="formula-block"><p class="formula-name"><strong>Round-trip property compared in this survey</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathrm{read}_f(\mathrm{write}_f(G))\ \simeq_{\mathrm{carry}(f)}\ G\]</div><p class="formula-where">A format is read and written correctly when reading the written file returns a network equal to the original on every feature the format can carry. This is the property checked, in both directions between tools; it is not a published formula of a format. A format that cannot store a feature (attributes in Pajek, a double quote inside a Pajek label) is checked only on what it can carry.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#io_dimacs">DIMACS read and write</a></td><td><code>io_dimacs</code></td><td>2</td><td>DIMACS maximum flow files read: a problem line, the source and the target, and an arc with its capacity per line.</td></tr><tr><td><a href="#io_gexf">GEXF read and write</a></td><td><code>io_gexf</code></td><td>4</td><td>GEXF read and write, checked for round trips against the reference on nodes, directed edges, weights and attributes.</td></tr><tr><td><a href="#io_gml">GML read and write</a></td><td><code>io_gml</code></td><td>4</td><td>GML read and write, checked for round trips on the same features.</td></tr><tr><td><a href="#io_graph6">GRAPH6 read and write</a></td><td><code>io_graph6</code></td><td>2</td><td>graph6 read: the number of nodes, then the upper triangle of the adjacency matrix column by column, six bits per character.</td></tr><tr><td><a href="#io_graphdb">GRAPHDB read and write</a></td><td><code>io_graphdb</code></td><td>1</td><td>Documented-only entry; format not specified in the sources.</td></tr><tr><td><a href="#io_graphml">GraphML read and write</a></td><td><code>io_graphml</code></td><td>5</td><td>GraphML read and write, checked for round trips on the same features.</td></tr><tr><td><a href="#io_graphviz">GRAPHVIZ read and write</a></td><td><code>io_graphviz</code></td><td>3</td><td>Documented-only entry; format not specified in the sources.</td></tr><tr><td><a href="#io_leda">LEDA read and write</a></td><td><code>io_leda</code></td><td>2</td><td>LEDA read and written: a header, the direction, the labelled nodes, and one line per edge with its label.</td></tr><tr><td><a href="#io_lemon">LEMON read and write</a></td><td><code>io_lemon</code></td><td>1</td><td>Documented-only entry; format not specified in the sources.</td></tr><tr><td><a href="#io_json">Node-link JSON read and write</a></td><td><code>io_json</code></td><td>2</td><td>Node-link JSON read and write, checked for round trips on the same features.</td></tr><tr><td><a href="#io_nodelinkjson">NODELINKJSON read and write</a></td><td><code>io_nodelinkjson</code></td><td>1</td><td>Documented-only entry; format not specified in the sources.</td></tr><tr><td><a href="#io_pajek">Pajek .net read and write</a></td><td><code>io_pajek</code></td><td>2</td><td>Pajek .net read and write, checked for round trips on what the format carries: no attribute columns, a missing link value read as 1.</td></tr><tr><td><a href="#io_svg">SVG read and write</a></td><td><code>io_svg</code></td><td>1</td><td>Documented-only entry; format not specified in the sources.</td></tr><tr><td><a href="#io_tsplib">TSPLIB read and write</a></td><td><code>io_tsplib</code></td><td>1</td><td>TSPLIB read: the coordinates of the nodes, and the distance function that gives every pair its weight.</td></tr></tbody></table></div>

## References {#concept-references}

- [himsolt1997gml](../../references.html#himsolt1997gml) Himsolt, M. (1997) GML: A Portable Graph File Format.
- [brandes2002graphml](../../references.html#brandes2002graphml) Brandes, U.; Eiglsperger, M.; Herman, I.; Himsolt, M.; Marshall, M.S. (2002) GraphML Progress Report: Structural Layer Proposal. *Graph Drawing (GD 2001)*, 2265, 501–512. doi:10.1007/3-540-45848-4\_59
- [gexf2009](../../references.html#gexf2009) GEXF Working Group (2009) GEXF File Format. https://gexf.net
- [batagelj1998pajek](../../references.html#batagelj1998pajek) Batagelj, V.; Mrvar, A. (1998) Pajek: Program for Large Network Analysis. *Connections*, 21(2), 47–57.

## DIMACS read and write {#io_dimacs}

Measure id: `io_dimacs`. Original family: Input and output.

<p><strong>Definition.</strong> DIMACS maximum flow files read: a problem line, the source and the target, and an arc with its capacity per line.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_dimacs-pyigraph">details</a></td><td><code>Read_DIMACS; write_dimacs</code></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_dimacs-jgrapht">details</a></td><td><code>DIMACSEventDrivenImporter; DIMACSExporter; DIMACSImporter</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>io_dimacs_flow</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_dimacs-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.
- <a id="why-io_dimacs-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [michail2020jgrapht](../../references.html#michail2020jgrapht)

## GEXF read and write {#io_gexf}

Measure id: `io_gexf`. Original family: Input and output.

<p><strong>Definition.</strong> GEXF read and write, checked for round trips against the reference on nodes, directed edges, weights and attributes.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gexf-networkx">details</a></td><td><code>generate_gexf; read_gexf; write_gexf</code></td><td>documentation</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gexf-networkit">details</a></td><td><code>GEXFReader; GEXFWriter</code></td><td>API listing</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gexf-jgrapht">details</a></td><td><code>GEXFExporter; SimpleGEXFEventDrivenImporter; SimpleGEXFImporter</code></td><td>API listing</td></tr><tr><td><a href="../../tools/gephi.html">Gephi toolkit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gexf-gephi">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_gexf-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-io_gexf-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.
- <a id="why-io_gexf-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).
- <a id="why-io_gexf-gephi"></a>**[Gephi toolkit](../../tools/gephi.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Gephi toolkit 0.11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Gephi toolkit 0.11.3 javadoc (published class list of org.gephi.statistics.plugin).

**Tools cited:** [bastian2009gephi](../../references.html#bastian2009gephi), [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [staudt2016networkit](../../references.html#staudt2016networkit)

## GML read and write {#io_gml}

Measure id: `io_gml`. Original family: Input and output.

<p><strong>Definition.</strong> GML read and write, checked for round trips on the same features.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gml-networkx">details</a></td><td><code>generate_gml; parse_gml; read_gml; write_gml</code></td><td>documentation</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gml-igraph">details</a></td><td></td><td>documentation</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gml-pyigraph">details</a></td><td><code>Read_GML; write_gml</code></td><td>API listing</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gml-networkit">details</a></td><td><code>GMLGraphReader; GMLGraphWriter</code></td><td>API listing</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_gml-jgrapht">details</a></td><td><code>GmlEventDrivenImporter; GmlExporter; GmlImporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_gml-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-io_gml-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-io_gml-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-io_gml-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.
- <a id="why-io_gml-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [staudt2016networkit](../../references.html#staudt2016networkit)

## GRAPH6 read and write {#io_graph6}

Measure id: `io_graph6`. Original family: Input and output.

<p><strong>Definition.</strong> graph6 read: the number of nodes, then the upper triangle of the adjacency matrix column by column, six bits per character.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_graph6-networkx">details</a></td><td><code>from_graph6_bytes; from_sparse6_bytes; read_graph6; read_sparse6; to_graph6_bytes; to_sparse6_bytes; write_graph6; write_sparse6</code></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graph6-jgrapht">details</a></td><td><code>Graph6Sparse6EventDrivenImporter; Graph6Sparse6Exporter; Graph6Sparse6Importer</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>io_graph6</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_graph6-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.
- <a id="why-io_graph6-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht)

## GRAPHDB read and write {#io_graphdb}

Measure id: `io_graphdb`. Original family: Input and output.

<p><strong>Definition.</strong> Documented-only entry; format not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphdb-pyigraph">details</a></td><td><code>Read_GraphDB</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_graphdb-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## GraphML read and write {#io_graphml}

Measure id: `io_graphml`. Original family: Input and output.

<p><strong>Definition.</strong> GraphML read and write, checked for round trips on the same features.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-networkx">details</a></td><td><code>generate_graphml; parse_graphml; read_graphml; write_graphml_lxml; write_graphml_xml</code></td><td>documentation</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-igraph">details</a></td><td></td><td>documentation</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-pyigraph">details</a></td><td><code>Read_GraphML; Read_GraphMLz; write_graphml; write_graphmlz</code></td><td>API listing</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-networkit">details</a></td><td><code>GraphMLReader; GraphMLWriter</code></td><td>API listing</td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-rustworkx">details</a></td><td><code>read_graphml</code></td><td>API listing</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphml-jgrapht">details</a></td><td><code>GraphMLEventDrivenImporter; GraphMLExporter; GraphMLImporter; SimpleGraphMLEdgeListImporter; SimpleGraphMLEventDrivenImporter; SimpleGraphMLImporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_graphml-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-io_graphml-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-io_graphml-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-io_graphml-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.
- <a id="why-io_graphml-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.
- <a id="why-io_graphml-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [staudt2016networkit](../../references.html#staudt2016networkit), [tool_rustworkx](../../references.html#tool_rustworkx)

## GRAPHVIZ read and write {#io_graphviz}

Measure id: `io_graphviz`. Original family: Input and output.

<p><strong>Definition.</strong> Documented-only entry; format not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphviz-pyigraph">details</a></td><td><code>write_dot</code></td><td>API listing</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphviz-networkit">details</a></td><td><code>DotGraphWriter</code></td><td>API listing</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_graphviz-jgrapht">details</a></td><td><code>DOTEventDrivenImporter; DOTExporter; DOTImporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_graphviz-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-io_graphviz-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.
- <a id="why-io_graphviz-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [michail2020jgrapht](../../references.html#michail2020jgrapht), [staudt2016networkit](../../references.html#staudt2016networkit)

## LEDA read and write {#io_leda}

Measure id: `io_leda`. Original family: Input and output.

<p><strong>Definition.</strong> LEDA read and written: a header, the direction, the labelled nodes, and one line per edge with its label.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>parse_leda; read_leda</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_leda-pyigraph">details</a></td><td><code>write_leda</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>io_leda</code>, <code>io_leda_igraph</code></li>
<li>igraph (Python): <code>io_leda_igraph</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_leda-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)

## LEMON read and write {#io_lemon}

Measure id: `io_lemon`. Original family: Input and output.

<p><strong>Definition.</strong> Documented-only entry; format not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_lemon-jgrapht">details</a></td><td><code>LemonExporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_lemon-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Node-link JSON read and write {#io_json}

Measure id: `io_json`. Original family: Input and output.

<p><strong>Definition.</strong> Node-link JSON read and write, checked for round trips on the same features.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_json-networkx">details</a></td><td></td><td>documentation</td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_json-jgrapht">details</a></td><td><code>JSONEventDrivenImporter; JSONExporter; JSONImporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_json-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-io_json-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht)

## NODELINKJSON read and write {#io_nodelinkjson}

Measure id: `io_nodelinkjson`. Original family: Input and output.

<p><strong>Definition.</strong> Documented-only entry; format not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_nodelinkjson-rustworkx">details</a></td><td><code>from_node_link_json_file</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_nodelinkjson-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Tools cited:** [tool_rustworkx](../../references.html#tool_rustworkx)

## Pajek .net read and write {#io_pajek}

Measure id: `io_pajek`. Original family: Input and output.

<p><strong>Definition.</strong> Pajek .net read and write, checked for round trips on what the format carries: no attribute columns, a missing link value read as 1.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_pajek-networkx">details</a></td><td><code>generate_pajek; parse_pajek; read_pajek; write_pajek</code></td><td>documentation</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_pajek-igraph">details</a></td><td></td><td>documentation</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_pajek-pyigraph">details</a></td><td><code>Read_Pajek; write_pajek</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_pajek-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-io_pajek-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-io_pajek-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)

## SVG read and write {#io_svg}

Measure id: `io_svg`. Original family: Input and output.

<p><strong>Definition.</strong> Documented-only entry; format not specified in the sources.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_svg-pyigraph">details</a></td><td><code>write_svg</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_svg-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## TSPLIB read and write {#io_tsplib}

Measure id: `io_tsplib`. Original family: Input and output.

<p><strong>Definition.</strong> TSPLIB read: the coordinates of the nodes, and the distance function that gives every pair its weight.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): F130: the importer takes the degrees as the nearest integer of the coordinate, so 39.57 (39 degrees 57 minutes) is read as 40 degrees less 43 minutes. <em>(reason incomplete)</em> <a href="#why-io_tsplib-jgrapht">details</a></td><td><code>TSPLIBImporter</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>JGraphT: <code>io_tsplib</code>, <code>io_tsplib_geo</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_tsplib-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> F130: the importer takes the degrees as the nearest integer of the coordinate, so 39.57 (39 degrees 57 minutes) is read as 40 degrees less 43 minutes. The document writes nint for the degrees and its PostScript edition calls that "the C truncation function" (the library's FAQ describes a rounding nint); what settles it is that the published optimal tour of ulysses16 has its published length 6859 only with the integer part (6917 with the nearest integer). JGraphT 1.5.2 was run. Of 2 comparisons with the reference value 1 agrees and 1 differs, on pair. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>io_tsplib_geo</code></td><td>JGraphT</td><td>any</td><td>differs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>JGraphT 1.5.2: TSPLIBImporter on a SimpleWeightedGraph (oracles/system/io_formats_jgrapht/IoOracle.java)</code></td><td>F130: the importer takes the degrees as the nearest integer of the coordinate, so 39.57 (39 degrees 57 minutes) is read as 40 degrees less 43 minutes. The document writes nint for the degrees and its PostScript edition calls that "the C truncation function" (the library's FAQ describes a rounding nint); what settles it is that the published optimal tour of ulysses16 has its published length 6859 only with the integer part (6917 with the nearest integer).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/io_formats.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/io_formats.yaml); [harness/golden/jgrapht/](https://github.com/knapply/net-oracles/tree/main/harness/golden/jgrapht/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>io_tsplib_geo</code></td><td>JGraphT</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/io_formats_jgrapht_oracle.py">io_formats_jgrapht_oracle.py</a> or <a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/jgrapht_oracle.py">jgrapht_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/jgrapht/pair/io_tsplib_geo.csv">pair</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f130">F130</a></td><td>JGraphT</td><td>convention</td><td>TSPLIBImporter rounds the degrees of GEO coordinates to the nearest integer</td></tr></tbody></table></div>

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
