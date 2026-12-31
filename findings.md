---
title: Findings
layout: default
nav_order: 6
---

{% raw %}

# Findings

What was found in the surveyed tools: 135 defects, 58 conventions and 48 limitations, told apart by [one rule](#rule). Every defect says who is affected and carries a complete program that shows it, with what it prints; the `reproductions` workflow runs the programs with the tool versions of the locks (`python3 scripts/reproductions.py run --env ENV`). A finding that says how often something happens over many graphs has a *sweep*, a seeded or exhaustive program in `data/sweeps` that counts it again, held by the same workflow (`python3 scripts/sweeps.py run --env ENV`); where no program here counts it, the text gives no number. `status` is *reproduced* (such a program is recorded), *observed* (seen on a shared set of test graphs) or *reported* (public discussion, not re-measured). The version is the one the finding was observed in, which for a defect is the version of the lock, or an older one where the lock has a version without it; *last tested* is the newest version it was looked for in, with the day, and *fixed in* the version that no longer shows it. The matrix marks every entry with a defect as one. Earlier wordings are kept in `data/findings_history.json`.

## What is a defect, a limitation or a convention {#rule}

A finding is judged by two texts: the published definition of the measure and the tool's own documentation. The questions are asked in this order, and the first that applies decides.

1. **Does the documentation describe the behaviour, or, where it is silent, is it another reading in use?** Then it is a *convention*, also where the published definition reads otherwise: a documented formula, a factor that is the same for every node, what a self-loop counts for, a value for 0 / 0. Where the documentation says two things, a value that follows one of them is a convention, and the finding quotes both.
2. **Does the input or the precision lie outside what the documentation or the definition covers?** Then it is a *limitation*, whether the tool refuses the input or accepts it without a word.
   - *A missing input check* is a limitation: negative lengths for a method that needs lengths of 0 or more, a negative cycle, sets that overlap where a partition is asked for.
   - *Self-loops and parallel edges* are outside where the documentation says so or the measure is defined for simple graphs only. Where the tool's graphs support them and the page of the function does not exclude them, they are covered.
   - *Rounding* is a limitation where the digits lost are those that the ordinary method in double precision loses on such an input, or that a documented tolerance, step limit or stopping rule leaves.
   - *A limit of a library underneath* is a limitation where the tool returns the library's result unchanged and the library alone gives the same; the finding names the library.
3. **Otherwise it is a** *defect*: on an input that both texts cover the tool fails, does not return, or gives a value that is wrong under each of them. This includes
   - a value that contradicts the tool's own documentation, even where another reading would explain it;
   - a result that depends on the order of the nodes, the way the function is called or nodes that play no part, whatever a loop or a parallel edge counts for;
   - rounding that decides a yes or no and so gives a value far from the right one on an ordinary input (whether two paths tie, whether an eigenvalue is 0, whether a node has a vote left), and rounding from a step the method does not need.

A defect has a program that shows it, printed below with its output, and a line that says who is affected. The program prints what the tool returns: where a value is missing it must not print one of its own.

## All findings {#all}

<p class="howto" data-filter-rows="a tool, a kind or a measure, for instance igraph defect"><strong>How to read a row.</strong> One row is one finding: the tool, the version it was seen in, the measure, the kind and a title. A <em>defect</em> is a wrong result, a <em>convention</em> a choice that the tool makes differently, a <em>limitation</em> an input that is not covered. The id leads to the full text, which for a defect has a program that shows it. To narrow the table, type in the box, for instance the name of a tool, <em>defect</em>, or a measure.</p>

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Version</th><th>Last tested</th><th>Measure</th><th>Kind</th><th>Status</th><th>Title</th></tr></thead><tbody><tr><td><a href="#f001">F001</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_betweenness.html#group-betweenness">Group / betweenness</a></td><td>defect</td><td>reproduced</td><td>group_betweenness_centrality compares float path lengths exactly</td></tr><tr><td><a href="#f002">F002</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_prominence.html#nxo_prominent">Prominent group</a></td><td>defect</td><td>reproduced</td><td>prominent_group misses the best group on disconnected graphs</td></tr><tr><td><a href="#f003">F003</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/graph_edit_distance.html#ged">Graph edit distance</a></td><td>defect</td><td>reproduced</td><td>graph_edit_distance substitutes a self-loop for an ordinary edge at no cost</td></tr><tr><td><a href="#f004">F004</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/paths-and-distances/shortest_paths.html#ord_bellman_ford">Bellman ford</a></td><td>defect</td><td>reproduced</td><td>goldberg_radzik raises NetworkXUnbounded for any negative self-loop</td></tr><tr><td><a href="#f006">F006</a></td><td>rustworkx</td><td>0.18.1</td><td>0.18.1</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>limitation</td><td>reproduced</td><td>PageRank stops on an L1 change below n * tol</td></tr><tr><td><a href="#f007">F007</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>convention</td><td>reproduced</td><td>Undirected self-loop is one arc</td></tr><tr><td><a href="#f009">F009</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>convention</td><td>reproduced</td><td>Undirected self-loop is one arc in a weighted graph</td></tr><tr><td><a href="#f010">F010</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/walktrap.html#walktrap">Walktrap</a></td><td>defect</td><td>reproduced</td><td>Walktrap passes over the pair of smallest delta sigma when it holds the group just made</td></tr><tr><td><a href="#f011">F011</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/modularity_maximization.html#leading_eigen">Leading eigen</a></td><td>limitation</td><td>reproduced</td><td>Leading-eigenvector modularity differs at 1e-6 through the ARPACK tolerance</td></tr><tr><td><a href="#f012">F012</a></td><td>keyplayer</td><td>1.0.4</td><td>1.0.4</td><td><a href="measures/centrality/key_player_single.html#kpp_single-distance_reach">Distance-weighted reach of a given set</a></td><td>convention</td><td>reproduced</td><td>Weighted scores are taken on distances divided by the smallest tie value</td></tr><tr><td><a href="#f013">F013</a></td><td>centiserve</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/communicability_betweenness.html#cx_communicability_betweenness">Communicability betweenness</a></td><td>defect</td><td>reproduced</td><td>communibet() says that an installed expm is missing</td></tr><tr><td><a href="#f014">F014</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.4</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>Eigenvector centrality adds up its iterations instead of converging: more iterations barely help</td></tr><tr><td><a href="#f015">F015</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>fixed in 0.11.4</td><td><a href="measures/communities/modularity_maximization.html#louvain_quality">Louvain quality</a></td><td>defect</td><td>reproduced</td><td>Louvain with setRandom(false) is not reproducible</td></tr><tr><td><a href="#f016">F016</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>fixed in 0.11.4</td><td><a href="measures/communities/modularity_maximization.html#louvain_quality">Louvain quality</a></td><td>defect</td><td>reproduced</td><td>Louvain sometimes does not return</td></tr><tr><td><a href="#f017">F017</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.4</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank loses probability mass at self-loops and parallel edges</td></tr><tr><td><a href="#f018">F018</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.3</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>convention</td><td>reproduced</td><td>Closeness is reached/sum of distances; 0 for a node reaching nobody</td></tr><tr><td><a href="#f019">F019</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.3</td><td><a href="measures/centrality/hits.html#hits">Hits</a></td><td>convention</td><td>reproduced</td><td>HITS uses unit Euclidean scaling and ignores self-loops</td></tr><tr><td><a href="#f021">F021</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.3</td><td><a href="measures/descriptive-statistics/local_clustering.html#average_clustering">Average clustering</a></td><td>convention</td><td>reproduced</td><td>Average clustering leaves out nodes of degree below 2</td></tr><tr><td><a href="#f022">F022</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.3</td><td><a href="measures/communities/modularity_maximization.html#louvain_quality">Louvain quality</a></td><td>convention</td><td>reproduced</td><td>Louvain resolution acts as the reciprocal of gamma</td></tr><tr><td><a href="#f023">F023</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/paths-and-distances/wiener_index.html#dm_index">Index</a></td><td>convention</td><td>reproduced</td><td>hyper_wiener_index sums over ordered pairs and is twice the published value</td></tr><tr><td><a href="#f024">F024</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/betweenness.html#cx_betweenness_subset">Betweenness subset</a></td><td>defect</td><td>reproduced</td><td>edge_betweenness_centrality_subset splits a dependency equally between predecessors, not by their path counts</td></tr><tr><td><a href="#f025">F025</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/roles-and-positions/effective_size.html#effective_size">Effective size</a></td><td>defect</td><td>reproduced</td><td>effective_size gives two values for one weighted graph, depending on whether nodes are named</td></tr><tr><td><a href="#f026">F026</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td></td><td>limitation</td><td>reproduced</td><td>Network simplex calls a feasible problem with float demands infeasible</td></tr><tr><td><a href="#f028">F028</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/k_edge_components.html#k_edge_components">K edge components</a></td><td>limitation</td><td>reproduced</td><td>k_edge_components hits the recursion limit near n = 1000</td></tr><tr><td><a href="#f029">F029</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/communities/label_propagation.html#label_propagation">Label propagation</a></td><td>convention</td><td>reproduced</td><td>Ties are broken by Python set or insertion order</td></tr><tr><td><a href="#f030">F030</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_betweenness.html#group-betweenness">Group / betweenness</a></td><td>defect</td><td>reproduced</td><td>group_betweenness_centrality depends on the order in which Python iterates the group</td></tr><tr><td><a href="#f031">F031</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/node_connectivity.html#ap_node_connectivity">Node connectivity</a></td><td>defect</td><td>reproduced</td><td>approximation.node_connectivity starts from a bound that can exceed the connectivity</td></tr><tr><td><a href="#f032">F032</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/traversal-trees-and-dags/cd_index.html#nxs_cd_index">CD index</a></td><td>convention</td><td>reproduced</td><td>cd_index pools every citer of the references, whatever its time</td></tr><tr><td><a href="#f033">F033</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>Weighted betweenness counts one shortest path per neighbour pair with parallel edges</td></tr><tr><td><a href="#f034">F034</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/generators-and-rewiring/circulant_ring_graphs.html#implicit_family">Implicit family</a></td><td>convention</td><td>reproduced</td><td>hypercube_graph nodes are bit tuples; dimension 0 is the null graph</td></tr><tr><td><a href="#f035">F035</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/communities/modularity.html#modularity">Modularity</a></td><td>convention</td><td>reproduced</td><td>Returns 0 for modularity, Louvain, density and nominal assortativity on edgeless input</td></tr><tr><td><a href="#f036">F036</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/compare_partitions.html#compare_partitions">Compare partitions</a></td><td>convention</td><td>reproduced</td><td>Adjusted Rand index is NaN on all-singleton partitions</td></tr><tr><td><a href="#f037">F037</a></td><td>cdlib</td><td>0.4.1</td><td>0.4.1</td><td><a href="measures/communities/compare_partitions.html#compare_partitions">Compare partitions</a></td><td>convention</td><td>reproduced</td><td>Adjusted Rand index is 1 on degenerate partitions</td></tr><tr><td><a href="#f038">F038</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/spinglass.html#spinglass">Spinglass</a></td><td>convention</td><td>reproduced</td><td>Spinglass counts parallel edges once</td></tr><tr><td><a href="#f039">F039</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/descriptive-statistics/triad_census.html#triad_census">Triad census</a></td><td>limitation</td><td>reproduced</td><td>Triad census counts a doubled arc as a mutual tie, and a doubled undirected edge as none, where the third node has no tie to either end</td></tr><tr><td><a href="#f040">F040</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/centrality/hits.html#hits">Hits</a></td><td>convention</td><td>reproduced</td><td>HITS returns 1 for an edgeless network</td></tr><tr><td><a href="#f041">F041</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/information_centrality.html#information_centrality">Information centrality</a></td><td>limitation</td><td>reproduced</td><td>Information centrality stops on a disconnected network</td></tr><tr><td><a href="#f042">F042</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/degree.html#degree">Degree</a></td><td>convention</td><td>reproduced</td><td>Degree ignores the diagonal of the matrix by default</td></tr><tr><td><a href="#f043">F043</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>convention</td><td>reproduced</td><td>Closeness centralization of a directed network is divided by the maximum over directed networks</td></tr><tr><td><a href="#f044">F044</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/descriptive-statistics/reciprocity.html#reciprocity">Reciprocity</a></td><td>convention</td><td>reproduced</td><td>Reciprocity by correlation is 0 on two nodes with one arc</td></tr><tr><td><a href="#f045">F045</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>Normalized betweenness divides by (n-1)(n-2) in undirected graphs</td></tr><tr><td><a href="#f046">F046</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>relative_betweenness_centrality is twice the standard value on directed graphs</td></tr><tr><td><a href="#f047">F047</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>convention</td><td>reproduced</td><td>Closeness is 0 for a node that cannot reach every other node</td></tr><tr><td><a href="#f048">F048</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>convention</td><td>reproduced</td><td>Closeness is 1 / sum of distances, with DBL_MAX for an unreachable pair</td></tr><tr><td><a href="#f049">F049</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/paths-and-distances/eccentricity.html#eccentricity">Eccentricity</a></td><td>convention</td><td>reproduced</td><td>Eccentricity, radius and diameter follow edge direction and return Infinity when a node is unreachable</td></tr><tr><td><a href="#f050">F050</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/paths-and-distances/eccentricity.html#eccentricity">Eccentricity</a></td><td>convention</td><td>reproduced</td><td>Eccentricity, radius and diameter return DBL_MAX when a node is unreachable</td></tr><tr><td><a href="#f051">F051</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/descriptive-statistics/local_clustering.html#clustering">Clustering</a></td><td>convention</td><td>reproduced</td><td>Local clustering counts ordered neighbour pairs on directed input, and a loop as a neighbour</td></tr><tr><td><a href="#f052">F052</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/descriptive-statistics/local_clustering.html#clustering">Clustering</a></td><td>convention</td><td>reproduced</td><td>Clustering counts loops and parallel edges as extra neighbours</td></tr><tr><td><a href="#f053">F053</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/descriptive-statistics/global_transitivity.html#transitivity">Transitivity</a></td><td>limitation</td><td>reproduced</td><td>Transitivity refuses directed input</td></tr><tr><td><a href="#f054">F054</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.2</td><td><a href="measures/cohesion-and-subgroups/k_core.html#coreness">Coreness</a></td><td>limitation</td><td>reproduced</td><td>Coreness and clique finders refuse non-simple input</td></tr><tr><td><a href="#f055">F055</a></td><td>BCT (Octave)</td><td>2019-03-03</td><td>2019-03-03</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>Betweenness counts ordered pairs on undirected networks</td></tr><tr><td><a href="#f056">F056</a></td><td>BCT (Octave)</td><td>2019-03-03</td><td>2019-03-03</td><td><a href="measures/descriptive-statistics/local_clustering.html#clustering">Clustering</a></td><td>convention</td><td>reproduced</td><td>clustering_coef_bd and transitivity_bd are Fagiolo's directed coefficients</td></tr><tr><td><a href="#f057">F057</a></td><td>BCT (Octave)</td><td>2019-03-03</td><td>2019-03-03</td><td><a href="measures/paths-and-distances/eccentricity.html#eccentricity">Eccentricity</a></td><td>convention</td><td>observed</td><td>charpath takes the longest finite distance; NaN for a node reaching nobody</td></tr><tr><td><a href="#f058">F058</a></td><td>BCT (Octave)</td><td>2019-03-03</td><td>2019-03-03</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree">Assortativity degree</a></td><td>defect</td><td>reproduced</td><td>Degree assortativity of a directed network is not the correlation its help names</td></tr><tr><td><a href="#f059">F059</a></td><td>BCT (Octave)</td><td>2019-03-03</td><td>2019-03-03</td><td><a href="measures/centrality/degree.html#degree">Degree</a></td><td>convention</td><td>reproduced</td><td>Degree, coreness and local efficiency count a cell once, whatever its value</td></tr><tr><td><a href="#f060">F060</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>Undirected betweenness scores both orderings of a pair</td></tr><tr><td><a href="#f061">F061</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>defect</td><td>reproduced</td><td>Closeness ignores normalized = False</td></tr><tr><td><a href="#f063">F063</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/katz_centrality.html#katz">Katz</a></td><td>defect</td><td>reproduced</td><td>Katz scores do not solve Katz's equation: each link passes on alpha more than it should</td></tr><tr><td><a href="#f064">F064</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>Eigenvector power iteration alternates on bipartite graphs and returns one of the two vectors</td></tr><tr><td><a href="#f065">F065</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/degree.html#degree">Degree</a></td><td>convention</td><td>reproduced</td><td>Core numbers of a directed graph ignore directions, and a loop adds 1 to a degree</td></tr><tr><td><a href="#f068">F068</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>convention</td><td>reproduced</td><td>PageRank of an undirected graph with isolated nodes does not sum to 1, with or without distributeSinks</td></tr><tr><td><a href="#f069">F069</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/strength.html#strength">Strength</a></td><td>convention</td><td>reproduced</td><td>weightedDegree counts out-links only</td></tr><tr><td><a href="#f070">F070</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td><a href="measures/descriptive-statistics/density.html#density">Density</a></td><td>convention</td><td>reproduced</td><td>A network object holds each tie once and no loops</td></tr><tr><td><a href="#f071">F071</a></td><td>nauty</td><td>2.8.8 (pynauty 2.8.8.1)</td><td>2.8.8 (pynauty 2.8.8.1)</td><td><a href="measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp">Vf2pp</a></td><td>limitation</td><td>reproduced</td><td>Parallel edges are not representable</td></tr><tr><td><a href="#f072">F072</a></td><td>graspologic</td><td>3.4.4</td><td>3.4.4</td><td><a href="measures/matrices-and-spectra/laplacian_matrix.html#gm_laplacian">Laplacian matrix</a></td><td>convention</td><td>reproduced</td><td>The I-DAD normalized Laplacian normalizes by in-degrees on directed graphs</td></tr><tr><td><a href="#f074">F074</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_nominal">Assortativity nominal</a></td><td>defect</td><td>reproduced</td><td>assortativity_nominal(normalized=False) raises SystemError</td></tr><tr><td><a href="#f076">F076</a></td><td>influenceR</td><td>0.1.5</td><td>0.1.5</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>influenceR betweenness counts each undirected pair twice, and bridging halves the published value</td></tr><tr><td><a href="#f077">F077</a></td><td>centiserve</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/information_centrality.html#cx_current_flow_closeness">Current flow closeness</a></td><td>convention</td><td>reproduced</td><td>Flow closeness is normalized by n - 1; closeness vitality counts ordered pairs</td></tr><tr><td><a href="#f078">F078</a></td><td>tnet</td><td>3.0.16</td><td>3.0.16</td><td><a href="measures/paths-and-distances/geodesic_distances.html#distances">Distances</a></td><td>convention</td><td>reproduced</td><td>Weighted distance and closeness are taken on weights divided by their mean</td></tr><tr><td><a href="#f079">F079</a></td><td>netrankr</td><td>2.0.0</td><td>2.0.0</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>convention</td><td>reproduced</td><td>depend_sp and depend_curflow count both orderings of an unordered pair</td></tr><tr><td><a href="#f080">F080</a></td><td>netrankr</td><td>2.0.0</td><td>2.0.0</td><td><a href="measures/centrality/information_centrality.html#information_centrality">Information centrality</a></td><td>convention</td><td>reproduced</td><td>dist_resist with invsum is the standard value divided by n</td></tr><tr><td><a href="#f081">F081</a></td><td>netrankr</td><td>2.0.0</td><td>2.0.0</td><td><a href="measures/centrality/closeness.html#closeness">Closeness</a></td><td>convention</td><td>reproduced</td><td>A sum of distances to nodes that cannot be reached inverts to 0</td></tr><tr><td><a href="#f082">F082</a></td><td>manynet</td><td>2.5.0 (netrics 1.2.0)</td><td>2.5.0 (netrics 1.2.0)</td><td><a href="measures/roles-and-positions/effective_size.html#effective_size">Effective size</a></td><td>convention</td><td>reproduced</td><td>Effective size counts outgoing ties only</td></tr><tr><td><a href="#f083">F083</a></td><td>manynet</td><td>2.5.0 (netrics 1.2.0)</td><td>2.5.0 (netrics 1.2.0)</td><td><a href="measures/roles-and-positions/hierarchy_krackhardt.html#hierarchy">Hierarchy</a></td><td>defect</td><td>reproduced</td><td>Hierarchy is taken over the contacts' own constraint, not over their shares of the node's constraint</td></tr><tr><td><a href="#f084">F084</a></td><td>blockmodeling</td><td>1.1.8</td><td>1.1.8</td><td><a href="measures/roles-and-positions/structural_equivalence.html#structural_equivalence">Structural equivalence</a></td><td>convention</td><td>reproduced</td><td>Profiles keep the entries for the two nodes themselves on asymmetric matrices</td></tr><tr><td><a href="#f085">F085</a></td><td>RSiena</td><td>1.6.6</td><td>1.6.6</td><td><a href="measures/statistical-fitting/saom_simulated_mean.html#saom_sim_mean">Saom sim mean</a></td><td>convention</td><td>reproduced</td><td>When every wave is symmetric the undirected model is simulated without a word</td></tr><tr><td><a href="#f086">F086</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/centrality/katz_centrality.html#katz">Katz</a></td><td>defect</td><td>reproduced</td><td>Katz centrality leaves out nodes without in-links, and the scores of the others are too small</td></tr><tr><td><a href="#f087">F087</a></td><td>scikit-network</td><td>0.33.5</td><td>0.33.5</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank's default solver gives a node without out-links a larger restart weight instead of spreading its rank</td></tr><tr><td><a href="#f088">F088</a></td><td>GAP Benchmark Suite</td><td>941462c7c42e</td><td>941462c7c42e</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>convention</td><td>observed</td><td>Rank held by dangling vertices is not passed on</td></tr><tr><td><a href="#f089">F089</a></td><td>GAP Benchmark Suite</td><td>941462c7c42e</td><td>941462c7c42e</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>limitation</td><td>observed</td><td>The BC verifier uses a float-epsilon tolerance against its own float accumulation</td></tr><tr><td><a href="#f091">F091</a></td><td>keyplayer</td><td>1.0.4</td><td>1.0.4</td><td><a href="measures/centrality/key_player_set.html#kpp_optimum-distance_reach">Best key player set by distance-weighted reach</a></td><td>limitation</td><td>reproduced</td><td>Distance-weighted reach has no value on a network without edges</td></tr><tr><td><a href="#f092">F092</a></td><td>remstats / remify</td><td>4.1.0 (remify 4.1.0)</td><td>4.1.0 (remify 4.1.0)</td><td><a href="measures/temporal-and-events/rem_statistic.html#rem_statistic">Relational event statistics</a></td><td>defect</td><td>reproduced</td><td>recencyContinue leaves the first time point out of the history when events are simultaneous</td></tr><tr><td><a href="#f093">F093</a></td><td>remstats / remify</td><td>remstimate 3.1.0 (remstats 4.1.0, remify 4.1.0)</td><td>remstimate 3.1.0 (remstats 4.1.0, remify 4.1.0)</td><td><a href="measures/temporal-and-events/rem_fit.html#rem_fit">Relational event model fit</a></td><td>convention</td><td>reproduced</td><td>remstimate's ordinal likelihood gives simultaneous events one normalizing term per time point</td></tr><tr><td><a href="#f094">F094</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/load_centrality.html#cx_load">Load</a></td><td>defect</td><td>reproduced</td><td>geodist counts shortest paths wrongly on valued networks</td></tr><tr><td><a href="#f095">F095</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/current_flow_betweenness.html#cx_current_flow_subset">Current flow subset</a></td><td>defect</td><td>reproduced</td><td>current_flow_betweenness_centrality_subset subtracts the all-pairs endpoint correction and returns negative values</td></tr><tr><td><a href="#f096">F096</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/components-and-connectivity/k_components.html#k_components">K components</a></td><td>defect</td><td>reproduced</td><td>cohesive_blocks returns blocks that are not maximal k-cohesive sets</td></tr><tr><td><a href="#f097">F097</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/kl_connected_subgraph.html#st_kl">Kl</a></td><td>defect</td><td>reproduced</td><td>kl_connected_subgraph ignores the path length bound k it documents</td></tr><tr><td><a href="#f098">F098</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td><a href="measures/statistical-fitting/ergm_degree_terms.html#cat_degcrossprod">Degcrossprod</a></td><td>defect</td><td>reproduced</td><td>degcrossprod is half the mean over ties of the product of the end degrees</td></tr><tr><td><a href="#f099">F099</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td><a href="measures/statistical-fitting/ergm_triad_percent.html#cat_tripercent">Tripercent</a></td><td>limitation</td><td>reproduced</td><td>tripercent is computed in about single precision (5e-8 relative)</td></tr><tr><td><a href="#f100">F100</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>defect</td><td>reproduced</td><td>Weighted betweenness exceeds its maximum when edge lengths differ by a factor of 1e10 or more</td></tr><tr><td><a href="#f101">F101</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/load_centrality.html#cx_load">Load</a></td><td>defect</td><td>reproduced</td><td>loadcent on a digraph with a single arc leaves out its own endpoint credit, and can end R with a segmentation fault</td></tr><tr><td><a href="#f102">F102</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/paths-and-distances/resistance_distance.html#cx_resistance">Resistance</a></td><td>defect</td><td>reproduced</td><td>resistance_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative</td></tr><tr><td><a href="#f103">F103</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/betweenness.html#cx_betweenness_subset">Betweenness subset</a></td><td>limitation</td><td>reproduced</td><td>Betweenness over ties or self-loops of weight 0 is outside the documented domain and is not refused</td></tr><tr><td><a href="#f104">F104</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigen_centrality gives 0 at every node of a weighted directed cycle</td></tr><tr><td><a href="#f106">F106</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/descriptive-statistics/local_clustering.html#nxo_directed_clustering">Directed clustering</a></td><td>defect</td><td>reproduced</td><td>Directed clustering counts self-loops as triangle sides and exceeds 1</td></tr><tr><td><a href="#f107">F107</a></td><td>remstats / remify</td><td>4.1.0</td><td>4.1.0</td><td><a href="measures/temporal-and-events/rem_statistic.html#rem_statistic">Relational event statistics</a></td><td>limitation</td><td>reproduced</td><td>Binary closure statistics with decay memory forget events whose decay weight underflows</td></tr><tr><td><a href="#f108">F108</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/statistical-fitting/power_law_fit.html#power_law_fit">Power-law fit of a degree distribution</a></td><td>defect</td><td>reproduced</td><td>power_law_fit's cut-off search does not return the cut-off of smallest distance</td></tr><tr><td><a href="#f109">F109</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/communicability_betweenness.html#cx_communicability_betweenness">Communicability betweenness</a></td><td>limitation</td><td>observed</td><td>Communicability betweenness subtracts nearly equal matrix exponentials and loses its digits on dense networks</td></tr><tr><td><a href="#f110">F110</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/modularity_maximization.html#leading_eigen">Leading eigen</a></td><td>defect</td><td>reproduced</td><td>Leading-eigenvector division never divides a community of two nodes, although dividing it can raise the modularity</td></tr><tr><td><a href="#f112">F112</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/components-and-connectivity/global_min_cut.html#gb_stoer_wagner">Stoer wagner</a></td><td>limitation</td><td>reproduced</td><td>mincut_value accepts negative capacities, outside the domain of its method</td></tr><tr><td><a href="#f113">F113</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>limitation</td><td>reproduced</td><td>Weighted eigenvector centrality is 0 at every node when only arcs of weight 0 close the cycles</td></tr><tr><td><a href="#f114">F114</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/traversal-trees-and-dags/maximum_branching.html#branching">Branching</a></td><td>defect</td><td>reproduced</td><td>minimum_spanning_arborescence and maximum_spanning_arborescence raise on graphs that have a spanning arborescence</td></tr><tr><td><a href="#f115">F115</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_prominence.html#nxo_prominent">Prominent group</a></td><td>defect</td><td>reproduced</td><td>prominent_group overstates the best group on directed graphs</td></tr><tr><td><a href="#f116">F116</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/communicability.html#cx_communicability">Communicability</a></td><td>limitation</td><td>reproduced</td><td>communicability leaves rounding noise where the exact value is 0 (pairs in different components), and adds to an isolated node's 1</td></tr><tr><td><a href="#f117">F117</a></td><td>netrankr</td><td>2.0.0</td><td>2.0.0</td><td><a href="measures/centrality/communicability.html#cx_communicability">Communicability</a></td><td>limitation</td><td>observed</td><td>indirect_relations(type = 'walks', FUN = walks_exp) leaves rounding noise where the exact value is 0 (pairs in different components)</td></tr><tr><td><a href="#f118">F118</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/descriptive-statistics/square_clustering.html#square_clustering">Square clustering</a></td><td>limitation</td><td>reproduced</td><td>square_clustering accepts a DiGraph, for which the measure is not defined</td></tr><tr><td><a href="#f119">F119</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp">Vf2pp</a></td><td>defect</td><td>reproduced</td><td>VF2++ misses some or all isomorphisms of directed graphs with self-loops</td></tr><tr><td><a href="#f120">F120</a></td><td>scikit-network</td><td>0.33.5</td><td>0.33.5</td><td><a href="measures/centrality/hits.html#hits">Hits</a></td><td>defect</td><td>reproduced</td><td>HITS can return normalized rounding noise instead of the scores, at random from call to call</td></tr><tr><td><a href="#f121">F121</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigenvector_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error</td></tr><tr><td><a href="#f122">F122</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/hits.html#hits">Hits</a></td><td>defect</td><td>reproduced</td><td>hub_score and authority_score on two nodes that share no neighbour return node 0 as the hub, also where it is node 1</td></tr><tr><td><a href="#f123">F123</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/paths-and-distances/mean_distance.html#mean_distance">Mean distance</a></td><td>limitation</td><td>reproduced</td><td>average_shortest_path_length has no input check: it does not return on an undirected graph with a negative edge length</td></tr><tr><td><a href="#f124">F124</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/paths-and-distances/geodesic_distances.html#distances">Distances</a></td><td>defect</td><td>reproduced</td><td>All-pairs weighted shortest distance writes the largest double, not inf, for an unreachable pair</td></tr><tr><td><a href="#f125">F125</a></td><td>graph-tool</td><td>4.1</td><td>fixed in 4.6</td><td><a href="measures/paths-and-distances/shortest_paths.html#paths_negative">Paths negative</a></td><td>defect</td><td>reproduced</td><td>Bellman-Ford search reports an undirected graph with a negative edge as minimized</td></tr><tr><td><a href="#f126">F126</a></td><td>graph-tool</td><td>4.1</td><td>fixed in 4.6</td><td><a href="measures/paths-and-distances/path_counts.html#paths_count">Paths count</a></td><td>defect</td><td>reproduced</td><td>Counting shortest paths on a weighted graph misses paths</td></tr><tr><td><a href="#f127">F127</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/paths-and-distances/wiener_index.html#dm_index">Index</a></td><td>limitation</td><td>reproduced</td><td>wiener_index has no input check: a negative edge length in an undirected graph exhausts memory and ends the process</td></tr><tr><td><a href="#f128">F128</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp">Vf2pp</a></td><td>defect</td><td>reproduced</td><td>VF2 finds no isomorphism of an undirected graph with a self-loop onto itself</td></tr><tr><td><a href="#f129">F129</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td></td><td>defect</td><td>reproduced</td><td>The terms transitive, intransitive and nodecovrange of a directed network are not what their help pages describe</td></tr><tr><td><a href="#f130">F130</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.3</td><td><a href="measures/input-and-output/graph_markup_io.html#io_tsplib">TSPLIB read and write</a></td><td>convention</td><td>reproduced</td><td>TSPLIBImporter rounds the degrees of GEO coordinates to the nearest integer</td></tr><tr><td><a href="#f131">F131</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/average_neighbor_degree.html#avg_nbr_deg">Average neighbor degree</a></td><td>defect</td><td>reproduced</td><td>Weighted average neighbor degree ignores the weights on a multigraph, but divides by them</td></tr><tr><td><a href="#f132">F132</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/intersection_array.html#st_intersection">Intersection</a></td><td>defect</td><td>reproduced</td><td>is_distance_regular is False and intersection_array raises for every cycle of 26 or more nodes</td></tr><tr><td><a href="#f133">F133</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/mixing_matrix.html#mixing">Mixing</a></td><td>defect</td><td>reproduced</td><td>node_degree_xy(nodes=...) leaves out the edges that go to a node outside the set</td></tr><tr><td><a href="#f134">F134</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/simrank.html#simrank">Simrank</a></td><td>limitation</td><td>reproduced</td><td>simrank_similarity at its default tolerance of 1e-4 is up to 8.5e-4 from the SimRank fixed point</td></tr><tr><td><a href="#f135">F135</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/communities/label_spreading.html#nxo_label_spreading">Label spreading</a></td><td>limitation</td><td>reproduced</td><td>harmonic_function and local_and_global_consistency stop after a fixed number of steps, 30 by default</td></tr><tr><td><a href="#f136">F136</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/matrices-and-spectra/bethe_hessian.html#gm_bethe_hessian">Bethe hessian</a></td><td>convention</td><td>reproduced</td><td>bethe_hessian_matrix's default regularizer is without the square root of the papers it cites</td></tr><tr><td><a href="#f137">F137</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>defect</td><td>reproduced</td><td>Weighted betweenness compares float path lengths exactly, so ties are lost or found by rounding</td></tr><tr><td><a href="#f138">F138</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/pagerank.html#nxp_pagerank">PageRank by NetworkX's iteration</a></td><td>limitation</td><td>reproduced</td><td>pagerank, eigenvector_centrality, katz_centrality and hits stop on the size of the last step, so the result is off the fixed point by more than tol</td></tr><tr><td><a href="#f139">F139</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/average_neighbor_degree.html#avg_deg_conn">Average degree connectivity</a></td><td>defect</td><td>reproduced</td><td>average_degree_connectivity of a directed graph, with the default source and target in+out, sums over successors only and divides by the total degree</td></tr><tr><td><a href="#f140">F140</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/paths-and-distances/diameter.html#diameter">Diameter</a></td><td>defect</td><td>reproduced</td><td>Exact weighted diameter is cut to a whole number</td></tr><tr><td><a href="#f160">F160</a></td><td>concorR</td><td>0.2.1</td><td>0.2.1</td><td><a href="measures/roles-and-positions/concor.html#concor">Concor</a></td><td>defect</td><td>reproduced</td><td>concor returns no block for the nodes whose correlation with the first node is missing</td></tr><tr><td><a href="#f161">F161</a></td><td>concorR</td><td>0.2.1</td><td>0.2.1</td><td><a href="measures/roles-and-positions/concor.html#concor">Concor</a></td><td>convention</td><td>reproduced</td><td>A correlation that does not exist is kept missing and left out of the later correlations; only isolates are set apart</td></tr><tr><td><a href="#f162">F162</a></td><td>signnet</td><td>1.1.0</td><td>1.1.0</td><td><a href="measures/signed-and-multilayer/pn_centrality.html#pn_centrality">Positive-negative centrality (signed ties)</a></td><td>convention</td><td>observed</td><td>pn_index on a directed graph couples sent and received ties</td></tr><tr><td><a href="#f170">F170</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/group_closeness.html#group-closeness">Group / closeness</a></td><td>defect</td><td>reproduced</td><td>GroupCloseness can start from a node that is not the most central one, and TopCloseness reports it with the best score</td></tr><tr><td><a href="#f171">F171</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/roles-and-positions/burt_constraint.html#constraint">Constraint</a></td><td>defect</td><td>reproduced</td><td>constraint of a node with a self-loop depends on the loop's weight and on the code path: NaN or 4 without neighbours, NaN for some nodes with neighbours</td></tr><tr><td><a href="#f172">F172</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.3</td><td><a href="measures/descriptive-statistics/global_transitivity.html#transitivity">Transitivity</a></td><td>defect</td><td>reproduced</td><td>ClusteringCoefficient.getGlobalClusteringCoefficient changes when nodes without edges are added to a multigraph, and when the edges are given by equal objects in place of the nodes themselves</td></tr><tr><td><a href="#f173">F173</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>Weighted PageRank does not converge where all links out of a node weigh 0: the tool divides by the out-strength 0</td></tr><tr><td><a href="#f174">F174</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/communities/modularity.html#modularity">Modularity</a></td><td>limitation</td><td>reproduced</td><td>Modularity counts only the first of several loops at a node twice</td></tr><tr><td><a href="#f190">F190</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/harmonic_centrality.html#harmonic">Harmonic</a></td><td>defect</td><td>reproduced</td><td>Weighted harmonic centrality and closeness add 1 to every distance and lose the digits of lengths far below 1</td></tr><tr><td><a href="#f191">F191</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/paths-and-distances/resistance_distance.html#cx_effective_resistance">Effective resistance</a></td><td>limitation</td><td>reproduced</td><td>Resistance distances and the current-flow measures lose digits, without a message, where weights span many orders of magnitude</td></tr><tr><td><a href="#f200">F200</a></td><td>bctpy</td><td>0.6.1</td><td>0.6.1</td><td><a href="measures/paths-and-distances/diameter.html#diameter">Diameter</a></td><td>defect</td><td>reproduced</td><td>charpath without infinite distances reports 1e20 as the eccentricity of a node that reaches no other node, and as the diameter</td></tr><tr><td><a href="#f201">F201</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/paths-and-distances/cycle_ratio.html#cycle_ratio">Minimum/maximum cycle ratio and mean cycle</a></td><td>defect</td><td>reproduced</td><td>maximum_ and minimum_cycle_mean (and _ratio) return the value for a graph without cycles on graphs that have one</td></tr><tr><td><a href="#f202">F202</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.3</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank gives NaN on a weighted graph where the edges of some node all weigh 0</td></tr><tr><td><a href="#f203">F203</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.3</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight</td></tr><tr><td><a href="#f205">F205</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.4</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank by weights gives NaN beside a node whose edges all weigh 0, and stops at the first step</td></tr><tr><td><a href="#f206">F206</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/graph-theory-and-combinatorics/simple_cycles.html#simple_cycles">Simple cycles</a></td><td>defect</td><td>reproduced</td><td>simple_cycles leaves out cycles of some directed graphs</td></tr><tr><td><a href="#f210">F210</a></td><td>rustworkx</td><td>0.18.1</td><td>0.18.1</td><td><a href="measures/matrices-and-spectra/adjacency_matrix.html#gm_adjacency">Adjacency</a></td><td>defect</td><td>reproduced</td><td>Adjacency matrix of an undirected multigraph adds the second and every further self-loop of a node twice</td></tr><tr><td><a href="#f211">F211</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/average_neighbor_degree.html#avg_nbr_deg">Average neighbor degree</a></td><td>defect</td><td>reproduced</td><td>The mean degree of a node's neighbours counts an undirected self-loop once in the sum and twice in the divisor</td></tr><tr><td><a href="#f212">F212</a></td><td>igraph (R)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/roles-and-positions/multidimensional_scaling.html#classical_mds">Classical mds</a></td><td>defect</td><td>reproduced</td><td>layout_mds (python-igraph) scales its axes wrongly where the leading eigenvalue repeats</td></tr><tr><td><a href="#f220">F220</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/vertex_coloring.html#greedy_color">Greedy color</a></td><td>defect</td><td>reproduced</td><td>greedy_color on a DiGraph gives both ends of an arc one colour</td></tr><tr><td><a href="#f221">F221</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/trophic_levels.html#cx_trophic">Trophic</a></td><td>defect</td><td>reproduced</td><td>trophic_levels with arcs of weight 0 fails with IndexError, or returns values of the order of 1e16</td></tr><tr><td><a href="#f230">F230</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_values">Assortativity values</a></td><td>defect</td><td>reproduced</td><td>Assortativity of an undirected graph depends on how its nodes are numbered</td></tr><tr><td><a href="#f231">F231</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/laplacian_centrality.html#cx_laplacian">Laplacian centrality</a></td><td>defect</td><td>reproduced</td><td>Normalized Laplacian centrality exceeds 1 on a graph with self-loops</td></tr><tr><td><a href="#f232">F232</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/modularity_maximization.html#fast_greedy">Fast greedy</a></td><td>defect</td><td>reproduced</td><td>Greedy communities: membership() stops before the last merger where the last one is the best</td></tr><tr><td><a href="#f233">F233</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/communities/modularity.html#modularity">Modularity</a></td><td>limitation</td><td>reproduced</td><td>Modularity of a directed graph is computed with the undirected formula</td></tr><tr><td><a href="#f234">F234</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td><a href="measures/statistical-fitting/ergm_open_triad.html#cat_opentriad">Opentriad</a></td><td>defect</td><td>reproduced</td><td>The change statistic of opentriad is off by 2^32</td></tr><tr><td><a href="#f235">F235</a></td><td>Gephi toolkit</td><td>0.11.3</td><td>0.11.4</td><td><a href="measures/descriptive-statistics/local_clustering.html#clustering">Clustering</a></td><td>defect</td><td>reproduced</td><td>Clustering coefficients with self-loops depend on the order of the nodes</td></tr><tr><td><a href="#f236">F236</a></td><td>rustworkx</td><td>0.18.1</td><td>0.18.1</td><td><a href="measures/paths-and-distances/geodesic_distances.html#paths_floyd_warshall">Paths floyd warshall</a></td><td>limitation</td><td>reproduced</td><td>Floyd-Warshall does not check for a negative cycle</td></tr><tr><td><a href="#f237">F237</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/matrices-and-spectra/graph_spectrum.html#graph_spectrum">Graph spectrum (eigenvalues of a graph matrix)</a></td><td>limitation</td><td>reproduced</td><td>adjacencyEigenvectors can miss the second copy of a repeated eigenvalue, or an eigenvalue 0, as SciPy's eigsh does</td></tr><tr><td><a href="#f238">F238</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/paths-and-distances/all_shortest_paths.html#paths_all_shortest">Paths all shortest</a></td><td>defect</td><td>reproduced</td><td>all_shortest_paths lists a path twice where a cycle has weight 0</td></tr><tr><td><a href="#f239">F239</a></td><td>JGraphT</td><td>1.5.2</td><td>1.5.3</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank of an undirected unweighted graph with a self-loop grows without bound</td></tr><tr><td><a href="#f240">F240</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank is 0 at every node of a graph without edges</td></tr><tr><td><a href="#f241">F241</a></td><td>bctpy</td><td>0.6.1</td><td>0.6.1</td><td><a href="measures/paths-and-distances/geodesic_distances.html#distances">Distances</a></td><td>limitation</td><td>reproduced</td><td>distance_wei has no input check: a negative connection length gives wrong distances</td></tr><tr><td><a href="#f242">F242</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigenvector_centrality(directed=False) fails on a directed graph</td></tr><tr><td><a href="#f243">F243</a></td><td>influenceR</td><td>0.1.5</td><td>0.1.5</td><td><a href="measures/roles-and-positions/burt_constraint.html#constraint">Constraint</a></td><td>defect</td><td>reproduced</td><td>Burt's constraint multiplies the wrong tie strengths along indirect paths</td></tr><tr><td><a href="#f245">F245</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/descriptive-statistics/local_clustering.html#nxo_directed_clustering">Directed clustering</a></td><td>defect</td><td>reproduced</td><td>Weighted clustering of a digraph without an arc between two nodes raises GrB_EMPTY_OBJECT</td></tr><tr><td><a href="#f251">F251</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>defect</td><td>reproduced</td><td>leiden_communities can return two communities whose merge raises the quality</td></tr><tr><td><a href="#f260">F260</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/descriptive-statistics/krackhardt_dimensions.html#krackhardt_dimensions">Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</a></td><td>defect</td><td>reproduced</td><td>lubness counts pairs that have a least upper bound by its own help page as violations</td></tr><tr><td><a href="#f261">F261</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/voterank.html#cx_voterank">Voterank</a></td><td>defect</td><td>reproduced</td><td>voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0</td></tr><tr><td><a href="#f262">F262</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/descriptive-statistics/triad_census.html#triad_census">Triad census</a></td><td>defect</td><td>reproduced</td><td>The triad census of a node subset counts two self-loops outside the subset as a mutual dyad</td></tr><tr><td><a href="#f270">F270</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/traversal-trees-and-dags/maximum_branching.html#branching">Branching</a></td><td>defect</td><td>reproduced</td><td>minimum_spanning_arborescence, maximum_spanning_arborescence and minimal_branching return weights that lost digits, and leave them in the caller's graph</td></tr><tr><td><a href="#f280">F280</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/global_min_cut.html#cut_measures">Cut measures</a></td><td>convention</td><td>reproduced</td><td>mixing_expansion with weights divides the weighted cut by twice the number of edges, not by twice their weight</td></tr><tr><td><a href="#f290">F290</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_prominence.html#nxo_prominent">Prominent group</a></td><td>defect</td><td>reproduced</td><td>prominent_group raises KeyError on directed graphs that are not strongly connected</td></tr><tr><td><a href="#f291">F291</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/group_prominence.html#nxo_prominent">Prominent group</a></td><td>defect</td><td>reproduced</td><td>prominent_group returns a group of no nodes when k is the number of nodes or no node lies on a path</td></tr><tr><td><a href="#f300">F300</a></td><td>EoN</td><td>2.0</td><td>2.0</td><td></td><td>defect</td><td>reproduced</td><td>Gillespie_simple_contagion fails with TypeError as soon as the transmission carries a weight</td></tr><tr><td><a href="#f320">F320</a></td><td>GAP Benchmark Suite</td><td>941462c7c42e</td><td>941462c7c42e</td><td><a href="measures/components-and-connectivity/connected_components.html#components">Components</a></td><td>limitation</td><td>reproduced</td><td>Nodes without an edge at the end of the id range are lost when a graph is built from edges</td></tr><tr><td><a href="#f340">F340</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/global_min_cut.html#cut_measures">Cut measures</a></td><td>limitation</td><td>reproduced</td><td>cut_size counts an arc of a directed graph twice where the two sets overlap</td></tr><tr><td><a href="#f350">F350</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/graph-theory-and-combinatorics/feedback_sets.html#feedback_sets">Feedback arc and vertex sets</a></td><td>defect</td><td>reproduced</td><td>feedback_arc_set(method='eades') removes more than its guarantee when a node has a self-loop</td></tr><tr><td><a href="#f351">F351</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/max_flow.html#max_flow">Max flow</a></td><td>defect</td><td>reproduced</td><td>maximum_flow ends in a ValueError or an IndexError on some directed networks with fractional capacities</td></tr><tr><td><a href="#f352">F352</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td></td><td>defect</td><td>reproduced</td><td>chordless_cycles returns a cycle with a chord when the chord is a pair of parallel edges, by the numbers of the nodes</td></tr><tr><td><a href="#f360">F360</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_values">Assortativity values</a></td><td>defect</td><td>reproduced</td><td>numeric_assortativity_coefficient returns inf, -inf or NaN by rounding where every arc starts at one value</td></tr><tr><td><a href="#f361">F361</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree">Assortativity degree</a></td><td>defect</td><td>reproduced</td><td>assortativity returns an infinity, 0 or a small number where every arc starts, or ends, at one value that is no whole number</td></tr><tr><td><a href="#f362">F362</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigenvector_centrality_numpy returns the real part of another eigenvalue's eigenvector on some strongly connected digraphs</td></tr><tr><td><a href="#f363">F363</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td></td><td>defect</td><td>reproduced</td><td>double_edge_swap makes one edge of two self-loops, so the graph loses an edge and two nodes their degree</td></tr><tr><td><a href="#f370">F370</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/paths-and-distances/cycle_ratio.html#cycle_ratio">Minimum/maximum cycle ratio and mean cycle</a></td><td>limitation</td><td>reproduced</td><td>minimum_ and maximum_cycle_mean (and _ratio) work to a tolerance of 0.005 that does not scale with the costs</td></tr><tr><td><a href="#f371">F371</a></td><td>powerlaw</td><td>2.0.0</td><td>2.0.0</td><td><a href="measures/statistical-fitting/power_law_fit.html#power_law_fit">Power-law fit of a degree distribution</a></td><td>defect</td><td>reproduced</td><td>The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one</td></tr><tr><td><a href="#f372">F372</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/paths-and-distances/graph_center.html#dm_center">Center</a></td><td>defect</td><td>reproduced</td><td>Weighted center and periphery return nodes that are not the center or the periphery when the lengths differ by eight orders of magnitude</td></tr><tr><td><a href="#f380">F380</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/betweenness.html#betweenness_approx">Approximate betweenness (sampling)</a></td><td>defect</td><td>reproduced</td><td>EstimateBetweenness draws one source more than asked for and divides by the number asked for</td></tr><tr><td><a href="#f381">F381</a></td><td>GraphBLAS algorithms</td><td>2023.10.0</td><td>2023.10.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>limitation</td><td>reproduced</td><td>With negative weights eigenvector centrality can be the vector of another eigenvalue</td></tr><tr><td><a href="#f390">F390</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/mixing-and-assortativity/average_neighbor_degree.html#avg_deg_conn">Average degree connectivity</a></td><td>defect</td><td>reproduced</td><td>average_degree_connectivity with weights returns a mean over edges, not the mean over the nodes of degree k that its documentation describes</td></tr><tr><td><a href="#f391">F391</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/communities/modularity_maximization.html#cnx_naive_greedy_nx">Naive greedy nx</a></td><td>defect</td><td>reproduced</td><td>naive_greedy_modularity_communities makes a merge that gains nothing, because rounding makes it look like a gain</td></tr><tr><td><a href="#f400">F400</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/spinglass.html#spinglass">Spinglass</a></td><td>defect</td><td>reproduced</td><td>cluster_spinglass reports a modularity that is not that of its partition</td></tr><tr><td><a href="#f401">F401</a></td><td>bctpy</td><td>0.6.1</td><td>0.6.1</td><td><a href="measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree">Assortativity degree</a></td><td>defect</td><td>reproduced</td><td>Degree assortativity of a directed network is not the correlation its help names</td></tr><tr><td><a href="#f402">F402</a></td><td>scikit-network</td><td>0.33.5</td><td>0.33.5</td><td><a href="measures/centrality/pagerank.html#pagerank">Pagerank</a></td><td>defect</td><td>reproduced</td><td>PageRank with solver='diteration' loses rank at random where it runs on several threads</td></tr><tr><td><a href="#f403">F403</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/descriptive-statistics/local_clustering.html#clustering">Clustering</a></td><td>convention</td><td>reproduced</td><td>Weighted clustering is scaled by the largest weight, a self-loop's included</td></tr><tr><td><a href="#f404">F404</a></td><td>graph-tool</td><td>4.1</td><td>fixed in 4.6</td><td><a href="measures/components-and-connectivity/max_flow.html#max_flow">Max flow</a></td><td>defect</td><td>reproduced</td><td>Maximum flow by push-relabel ends the process on capacities that are not sums of powers of two</td></tr><tr><td><a href="#f405">F405</a></td><td>graph-tool</td><td>4.1</td><td>fixed in 4.6</td><td><a href="measures/components-and-connectivity/global_min_cut.html#min_cut">Min cut</a></td><td>defect</td><td>reproduced</td><td>The minimum cut read from a push-relabel flow can leave source and sink on one side</td></tr><tr><td><a href="#f406">F406</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>Eigenvector centrality of an undirected graph without edges is an arbitrary vector where the documentation says zero</td></tr><tr><td><a href="#f407">F407</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/paths-and-distances/path_counts.html#paths_count">Paths count</a></td><td>defect</td><td>reproduced</td><td>The count of shortest paths is 0 where a cycle of length 0 lies on the way</td></tr><tr><td><a href="#f408">F408</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/matrices-and-spectra/bethe_hessian.html#gm_bethe_hessian">Bethe hessian</a></td><td>defect</td><td>reproduced</td><td>The default regularizer of the Bethe Hessian is 1 where the documented formula gives less</td></tr><tr><td><a href="#f409">F409</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/centrality/communicability_betweenness.html#cx_communicability_betweenness">Communicability betweenness</a></td><td>defect</td><td>reproduced</td><td>Communicability betweenness of an undirected graph is wrong, even negative, where nodes are far apart</td></tr><tr><td><a href="#f420">F420</a></td><td>ergm (statnet)</td><td>4.12.0</td><td>4.12.0</td><td></td><td>defect</td><td>reproduced</td><td>The change statistics of Symmetrize(rule = "weak") leave out the pairs tied both ways</td></tr><tr><td><a href="#f430">F430</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigenvector_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop</td></tr><tr><td><a href="#f431">F431</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/traversal-trees-and-dags/breadth_first_search.html#trav_edge_bfs">Edge bfs</a></td><td>defect</td><td>reproduced</td><td>edge_bfs without a source lists the edges node by node, not in the order of a breadth-first search</td></tr><tr><td><a href="#f432">F432</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/dedensify.html#gb_dedensify">Dedensify</a></td><td>defect</td><td>reproduced</td><td>dedensify adds edges to an undirected graph it is documented to shrink, and the original cannot be read back</td></tr><tr><td><a href="#f433">F433</a></td><td>tsna / networkDynamic</td><td>0.3.6</td><td>0.3.6</td><td><a href="measures/temporal-and-events/temporal_paths.html#temporal_paths">Temporal paths</a></td><td>defect</td><td>reproduced</td><td>tPath searching backwards misses every path that makes two contacts at the same instant</td></tr><tr><td><a href="#f434">F434</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>limitation</td><td>reproduced</td><td>Betweenness has no input check: an arc of negative length gives wrong values</td></tr><tr><td><a href="#f435">F435</a></td><td>bctpy</td><td>0.6.1</td><td>0.6.1</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>limitation</td><td>reproduced</td><td>betweenness_wei has no input check: a negative connection length gives wrong values</td></tr><tr><td><a href="#f436">F436</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>defect</td><td>reproduced</td><td>Betweenness from pivots is not rescaled with norm = False, so it is no unbiased estimate</td></tr><tr><td><a href="#f450">F450</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/paths-and-distances/cycle_ratio.html#cycle_ratio">Minimum/maximum cycle ratio and mean cycle</a></td><td>defect</td><td>reproduced</td><td>minimum_ and maximum_cycle_mean return the sum of |cost| for a graph without cycles once that sum passes about 1.3e8</td></tr><tr><td><a href="#f451">F451</a></td><td>Boost Graph Library</td><td>1.92.0</td><td>1.92.0</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>defect</td><td>reproduced</td><td>brandes_betweenness_centrality with a length of 0 depends on which end of the edge is settled first</td></tr><tr><td><a href="#f452">F452</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/isomorphism_hash.html#wl_subgraph">Weisfeiler-Lehman subgraph hashes</a></td><td>convention</td><td>reproduced</td><td>The Weisfeiler-Lehman hashes join the labels of the neighbours without a mark between them, so different neighbourhoods can share a hash</td></tr><tr><td><a href="#f453">F453</a></td><td>leidenalg</td><td>0.12.0</td><td>0.12.0</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>defect</td><td>reproduced</td><td>The refinement considers one random neighbouring community, where the documentation says that all are considered by default</td></tr><tr><td><a href="#f454">F454</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>defect</td><td>reproduced</td><td>Weighted betweenness loses or invents ties between paths whose lengths are fractions</td></tr><tr><td><a href="#f455">F455</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/communicability_betweenness.html#cx_communicability_betweenness">Communicability betweenness</a></td><td>defect</td><td>reproduced</td><td>Communicability betweenness, subgraph centrality and communicability_exp lose an edge whose weight is 0, though they use no weights; communicability keeps it</td></tr><tr><td><a href="#f456">F456</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>limitation</td><td>reproduced</td><td>On a directed network with weights over many orders of magnitude, eigenvector_centrality_numpy gives another vector at every call, without a message</td></tr><tr><td><a href="#f457">F457</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/communities/modularity_maximization.html#leading_eigen">Leading eigen</a></td><td>defect</td><td>reproduced</td><td>community_leading_eigenvector divides nothing when the weights are small: the threshold on the eigenvalue does not scale with them</td></tr><tr><td><a href="#f458">F458</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/betweenness.html#betweenness">Betweenness</a></td><td>limitation</td><td>reproduced</td><td>Infinite lengths are read three ways: no path for distances(), a path like any other for betweenness, and closeness falls to 0</td></tr><tr><td><a href="#f459">F459</a></td><td>leidenalg</td><td>0.12.0</td><td>0.12.0</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>defect</td><td>reproduced</td><td>A node with two or more self-loops is left alone: diff_move announces a loss where quality() gains</td></tr><tr><td><a href="#f460">F460</a></td><td>scikit-network</td><td>0.33.5</td><td>0.33.5</td><td><a href="measures/matrices-and-spectra/eigenvectors_matrix.html#eigenvectors_matrix">Eigenvectors of graph matrices</a></td><td>limitation</td><td>reproduced</td><td>Spectral without regularization can miss copies of the leading eigenvalue on a disconnected network</td></tr><tr><td><a href="#f461">F461</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td></td><td>defect</td><td>reproduced</td><td>connected_double_edge_swap makes one edge of two self-loops, so the graph loses an edge and two nodes their degree</td></tr><tr><td><a href="#f462">F462</a></td><td>nauty</td><td>2.8.8 (pynauty 2.8.8.1)</td><td>2.8.8 (pynauty 2.8.8.1)</td><td><a href="measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp">Vf2pp</a></td><td>limitation</td><td>reproduced</td><td>An undirected graph with a self-loop has to be given as a directed one, and pynauty neither says so nor refuses it</td></tr><tr><td><a href="#f470">F470</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>defect</td><td>reproduced</td><td>eigen_centrality of a directed network returns 0 at every node, or another vector from call to call, where the leading eigenvector is unique</td></tr><tr><td><a href="#f471">F471</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/walktrap.html#walktrap">Walktrap</a></td><td>defect</td><td>reproduced</td><td>Walktrap chooses its groups by a modularity that leaves self-loops out of the groups and the degrees</td></tr><tr><td><a href="#f472">F472</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/walktrap.html#walktrap">Walktrap</a></td><td>convention</td><td>reproduced</td><td>Walktrap counts a self-loop as two ties of its node</td></tr><tr><td><a href="#f473">F473</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/centrality/information_centrality.html#information_centrality">Information centrality</a></td><td>convention</td><td>reproduced</td><td>Information centrality divides by the number of all nodes, isolates included</td></tr><tr><td><a href="#f474">F474</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/approx_clique_independent_set.html#ap_nx_ramsey">Ramsey clique and independent set</a></td><td>limitation</td><td>reproduced</td><td>ramsey_R2 hits the recursion limit at a few hundred nodes</td></tr><tr><td><a href="#f475">F475</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/graph-theory-and-combinatorics/hamiltonian.html#st_hampath">Hampath</a></td><td>limitation</td><td>reproduced</td><td>tournament.hamiltonian_path hits the recursion limit at a few hundred nodes</td></tr><tr><td><a href="#f476">F476</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/components-and-connectivity/min_cost_flow.html#gb_mincost">Mincost</a></td><td>defect</td><td>reproduced</td><td>network_simplex may never return where a cycle of negative cost has no limit on its flow</td></tr><tr><td><a href="#f477">F477</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/centrality/eigenvector_centrality.html#eigenvector">Eigenvector</a></td><td>limitation</td><td>reproduced</td><td>eigenvector_centrality of a directed graph returns a vector that is no eigenvector, in some calls, where the largest eigenvalue is repeated</td></tr><tr><td><a href="#f478">F478</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td></td><td>limitation</td><td>reproduced</td><td>dispersion of a directed graph can change when the nodes are renamed</td></tr><tr><td><a href="#f479">F479</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/centrality/second_order_centrality.html#cx_second_order">Second order</a></td><td>defect</td><td>reproduced</td><td>second_order_centrality still uses the weights when weight=None</td></tr><tr><td><a href="#f480">F480</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/communities/modularity_maximization.html#fast_greedy">Fast greedy</a></td><td>defect</td><td>reproduced</td><td>community_fastgreedy sometimes makes a merger that is not the best one</td></tr><tr><td><a href="#f481">F481</a></td><td>NetworkX</td><td>3.7</td><td>3.7</td><td><a href="measures/matrices-and-spectra/fiedler.html#gm_fiedler">Fiedler</a></td><td>defect</td><td>reproduced</td><td>algebraic_connectivity with method='tracemin_lu' never returns where rounding keeps its residue above tol</td></tr><tr><td><a href="#f482">F482</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/inference-qap-null-models/network_autocorrelation.html#network_autocorrelation">Network autocorrelation: lag/error model, Moran, Geary</a></td><td>defect</td><td>reproduced</td><td>lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start</td></tr><tr><td><a href="#f483">F483</a></td><td>leidenalg</td><td>0.12.0</td><td>0.12.0</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>limitation</td><td>reproduced</td><td>CPM iterated until nothing improves ends, in rare runs, at groups that gain by merging</td></tr><tr><td><a href="#f484">F484</a></td><td>NetworKit</td><td>11.3</td><td>11.3</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>limitation</td><td>observed</td><td>ParallelLeiden can return, in rare runs, a partition in which one node gains by moving to a neighbouring community</td></tr><tr><td><a href="#f485">F485</a></td><td>sna</td><td>2.8</td><td>2.8</td><td><a href="measures/inference-qap-null-models/network_autocorrelation.html#network_autocorrelation">Network autocorrelation: lag/error model, Moran, Geary</a></td><td>defect</td><td>reproduced</td><td>lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0</td></tr><tr><td><a href="#f486">F486</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/statistical-fitting/power_law_fit.html#power_law_fit">Power-law fit of a degree distribution</a></td><td>defect</td><td>reproduced</td><td>power_law_fit stops short of the largest likelihood where the data are large numbers in a narrow range</td></tr><tr><td><a href="#f487">F487</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp">Vf2pp</a></td><td>limitation</td><td>observed</td><td>subgraph_isomorphism does not return within 240 minutes on one network of 77 nodes in the macOS build</td></tr><tr><td><a href="#f488">F488</a></td><td>graph-tool</td><td>4.6</td><td>4.6</td><td><a href="measures/centrality/katz_centrality.html#katz">Katz</a></td><td>defect</td><td>reproduced</td><td>katz refuses, as diverging, a directed network without a cycle whose scores are finite</td></tr><tr><td><a href="#f489">F489</a></td><td>igraph (R)</td><td>2.3.4</td><td>2.3.4</td><td><a href="measures/communities/infomap.html#infomap">Infomap</a></td><td>defect</td><td>reproduced</td><td>cluster_infomap states a codelength that no partition has where two ties join a pair of nodes</td></tr><tr><td><a href="#f490">F490</a></td><td>igraph (Python)</td><td>1.0.0</td><td>1.0.0</td><td><a href="measures/communities/modularity_maximization.html#leiden">Leiden</a></td><td>defect</td><td>reproduced</td><td>community_leiden with n_iterations = -1 does not end on a network of seven nodes</td></tr></tbody></table></div>

## F001 group\_betweenness\_centrality compares float path lengths exactly {#f001}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use group\_betweenness\_centrality with weights that are not whole numbers, on a graph where two paths can tie.

Last tested: 3.7, 2026-12-24.

**Entry:** [Group / betweenness](measures/centrality/group_betweenness.html#group-betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: group\_betweenness\_centrality compares float path lengths exactly (F001); group\_betweenness\_centrality depends on the order in which Python iterates the group (F030). [Full reason](measures/centrality/group_betweenness.html#why-group-betweenness-networkx).

**Observed:** 7.0 on the directed 8-node graph of the program.

**Expected:** 6.0 (pairs outside {0,1,2} with a shortest path through the group: (5,3),(5,4),(5,6),(7,3),(7,4),(7,6), one path each)

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_nodes_from(range(8))
arcs = [(1, 3), (3, 6), (4, 2), (5, 7), (6, 4), (7, 1)]
weights = [4.498309, 1.502522, 1.633862, 2.801985, 4.238676, 3.760802]
G.add_weighted_edges_from((a, b, w) for (a, b), w in zip(arcs, weights))
print(nx.group_betweenness_centrality(G, [0, 1, 2], normalized=False, weight='weight'))
# the same lengths as whole numbers of millionths, which float arithmetic adds exactly
for a, b, d in G.edges(data=True):
    d['weight'] = round(d['weight'] * 10**6)
print(nx.group_betweenness_centrality(G, [0, 1, 2], normalized=False, weight='weight'))
```

Prints (environment `main`):

```
7.0
6.0
```

**Notes:** Two sums of the same lengths taken in another order can differ in the last bit, so a shortest path is added or dropped. In this graph every pair has one shortest path, so 6 is right for the decimal lengths and also for the double-precision numbers they are stored as. With the lengths scaled to whole numbers the function gives 6. The same comparison in betweenness\_centrality is F137.

## F002 prominent\_group misses the best group on disconnected graphs {#f002}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use prominent\_group on a disconnected graph.

Last tested: 3.7, 2026-12-24.

**Entry:** [Prominent group](measures/centrality/group_prominence.html#nxo_prominent) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: prominent\_group misses the best group on disconnected graphs (F002); prominent\_group overstates the best group on directed graphs (F115); prominent\_group raises KeyError on directed graphs that are not strongly connected (F290); prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). [Full reason](measures/centrality/group_prominence.html#why-nxo_prominent-networkx).

**Observed:** prominent\_group(G, 2) returns (0.0, \[3, 0\])

**Expected:** group\_betweenness\_centrality(G, \[0, 2\]) is 1.0, so a better group exists

**Reproduction:**

```
import networkx as nx
G = nx.Graph([(1, 0), (3, 0)])
G.add_nodes_from(range(4))
print(nx.prominent_group(G, 2))                  # the best group of two and its value
print(nx.group_betweenness_centrality(G, [0, 2]))  # a better one
```

Prints (environment `main`):

```
(0.0, [3, 0])
1.0
```

**Notes:** The exact search maximizes the value with endpoints included and subtracts the endpoint terms afterwards.

## F003 graph\_edit\_distance substitutes a self-loop for an ordinary edge at no cost {#f003}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use graph\_edit\_distance on graphs with self-loops.

Last tested: 3.7, 2026-12-24.

**Entry:** [Graph edit distance](measures/graph-theory-and-combinatorics/graph_edit_distance.html#ged) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: graph\_edit\_distance substitutes a self-loop for an ordinary edge at no cost (F003). [Full reason](measures/graph-theory-and-combinatorics/graph_edit_distance.html#why-ged-networkx).

**Observed:** 0

**Expected:** 2 (G1: nodes 0, 1 and the loop (1,1); G2: the edge (0,1))

**Reproduction:**

```
import networkx as nx
G1 = nx.Graph([(1, 1)])
G1.add_node(0)
G2 = nx.Graph([(0, 1)])
print(nx.graph_edit_distance(G1, G2), nx.is_isomorphic(G1, G2))
```

Prints (environment `main`):

```
0.0 False
```

**Notes:** A distance of 0 says the two graphs are the same up to renaming, and is\_isomorphic says they are not. The documentation defines the distance as the least cost of the edits that make the graphs isomorphic, so 0 is wrong whatever cost one gives a loop.

## F004 goldberg\_radzik raises NetworkXUnbounded for any negative self-loop {#f004}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use goldberg\_radzik or bellman\_ford\_predecessor\_and\_distance on a graph with a self-loop of negative weight.

Last tested: 3.7, 2026-12-25.

**Entry:** [Bellman ford](measures/paths-and-distances/shortest_paths.html#ord_bellman_ford) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: goldberg\_radzik raises NetworkXUnbounded for any negative self-loop (F004). [Full reason](measures/paths-and-distances/shortest_paths.html#why-ord_bellman_ford-networkx).

**Observed:** NetworkXUnbounded ('Negative cycle detected.') from source 0, although the loop is at node 1, which node 0 does not reach

**Expected:** {0: 0}: the documentation of goldberg\_radzik says that a negative cycle in a component that does not contain the source is not detected, and that holds for the cycle of two arcs in the reproduction

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_nodes_from([0, 1])
G.add_edge(1, 1, weight=-1)                      # node 1 cannot be reached from node 0
for f in (nx.goldberg_radzik, nx.bellman_ford_predecessor_and_distance):
    try:
        print(f(G, 0)[1])
    except nx.NetworkXUnbounded as e:
        print(type(e).__name__, e)
G.add_edge(1, 2, weight=-1)                      # the same with a negative cycle of two arcs
G.add_edge(2, 1, weight=-1)
G.remove_edge(1, 1)
print(nx.goldberg_radzik(G, 0)[1])
```

Prints (environment `main`):

```
NetworkXUnbounded Negative cycle detected.
NetworkXUnbounded Negative cycle detected.
{0: 0}
```

**Notes:** The documentation of goldberg\_radzik says: "In the case where the (di)graph is not connected, if a component not containing the source contains a negative (di)cycle, it will not be detected." bellman\_ford\_predecessor\_and\_distance behaves the same way.

## F006 PageRank stops on an L1 change below n \* tol {#f006}

Tool: [rustworkx](tools/rustworkx.html) 0.18.1. Kind: limitation. Status: reproduced.

Last tested: 0.18.1, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (self-loops): rustworkx counts an undirected self-loop once, as NetworkX does; the reference value, like igraph, counts it twice. [Full reason](measures/centrality/pagerank.html#why-pagerank-rustworkx).

**Observed:** The iteration ends when the last step is below n \* tol in the 1-norm: with tol 1e-6 on a random directed graph of 2,000 nodes, damping 0.85, the scores are 1.8e-3 from the exact ones in the 1-norm.

**Expected:** The exact solution. The documentation states the rule: the function stops when the error "is smaller than the error tolerance multiplied by the number of nodes".

**Reproduction:**

```
import numpy as np
import rustworkx as rx
n = 2000
arcs = sorted({(i, (i * i + 7 * k * k + k) % n) for i in range(n) for k in range(1, 6)} - {(i, i) for i in range(n)})
g = rx.PyDiGraph()
g.add_nodes_from(range(n))
g.add_edges_from([(u, v, 1.0) for u, v in arcs])
A = np.zeros((n, n))
for u, v in arcs:
    A[u, v] = 1
exact = np.linalg.solve(np.eye(n) - 0.85 * (A / A.sum(1)[:, None]).T, np.full(n, 0.15 / n))
for tol in (1e-6, 1e-9):
    x = rx.pagerank(g, alpha=0.85, tol=tol)
    print(f"tol {tol:.0e}, n tol {n * tol:.0e}: 1-norm of the error {sum(abs(x[v] - exact[v]) for v in range(n)):.3e}")
```

Prints (environment `rustworkx`):

```
tol 1e-06, n tol 2e-03: 1-norm of the error 2.186e-03
tol 1e-09, n tol 2e-06: 1-norm of the error 2.275e-06
```

**Notes:** The same rule as in NetworkX (F138). Compared with an exact linear solve.

## F007 Undirected self-loop is one arc {#f007}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** path graph 0-1-2 with a loop at node 1: 0.5745 at node 1

**Expected:** 0.6316 when the loop counts as two edge ends (igraph convention)

**Reproduction:**

```
import networkx as nx
G = nx.Graph([(0, 1), (1, 2), (1, 1)])
print(nx.pagerank(G, tol=1e-12)[1])
H = nx.MultiDiGraph([(0, 1), (1, 0), (1, 2), (2, 1), (1, 1), (1, 1)])   # the loop as two edge ends
print(nx.pagerank(H, tol=1e-12)[1])
```

Prints (environment `main`):

```
0.5744680851060346
0.6315789473680382
```

**Notes:** rustworkx and JGraphT follow the one-arc reading; Graph and MultiGraph agree in NetworkX.

## F009 Undirected self-loop is one arc in a weighted graph {#f009}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank gives NaN on a weighted graph where the edges of some node all weigh 0 (F202); PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight (F203); PageRank of an undirected unweighted graph with a self-loop grows without bound (F239). [Full reason](measures/centrality/pagerank.html#why-pagerank-jgrapht).

**Observed:** On the path 0 - 1 - 2 with a loop at node 1, every edge of weight 1, the score of node 1 is 0.5745, as in NetworkX (F007).

**Expected:** 0.6316 where the loop counts as two edge ends (igraph).

**Reproduction:**

```
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Repro {
    public static void main(String[] a) {
        WeightedPseudograph<Integer, DefaultWeightedEdge> g = new WeightedPseudograph<>(DefaultWeightedEdge.class);
        for (int i = 0; i < 3; i++) g.addVertex(i);
        for (int[] e : new int[][] {{0, 1}, {1, 2}, {1, 1}}) g.setEdgeWeight(g.addEdge(e[0], e[1]), 1.0);
        PageRank<Integer, DefaultWeightedEdge> p = new PageRank<>(g, 0.85, 1000, 1e-12);
        System.out.printf("node with the loop: %.4f%n", p.getVertexScore(1));
    }
}
```

Prints (environment `jgrapht`):

```
node with the loop: 0.5745
```

**Notes:** For weighted graphs only: on an unweighted undirected graph with a loop the scores grow without bound (F239).

## F010 Walktrap passes over the pair of smallest delta sigma when it holds the group just made {#f010}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use cluster\_walktrap: the hierarchy, and sometimes the best partition, differs from the published method's.

Last tested: 2.3.4, 2026-12-24.

**Entry:** [Walktrap](measures/communities/walktrap.html#walktrap) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Walktrap passes over the pair of smallest delta sigma when it holds the group just made (F010); Walktrap chooses its groups by a modularity that leaves self-loops out of the groups and the degrees (F471). [Full reason](measures/communities/walktrap.html#why-walktrap-igraph).

**Observed:** On the 6-node graph of the program it merges {1, 3} and then {4, 6}, with delta sigma 0.000362, although joining 6 to {1, 3} costs 0.000126. On Zachary's karate club the best level has modularity 0.353222, where the published rule gives 0.419790.

**Expected:** merge the pair with the minimum delta sigma = \|C1\|\|C2\|/(\|C1\|+\|C2\|) r^2 / n (Pons and Latapy 2006)

**Reproduction:**

```
library(igraph)
# a square 1-3-6-4 with pendant nodes 2 (at 3) and 5 (at 4)
e <- rbind(c(1, 3), c(1, 4), c(2, 3), c(3, 6), c(4, 5), c(4, 6))
m <- cluster_walktrap(graph_from_edgelist(e, directed = FALSE), weights = NA, steps = 4)$merges
# delta sigma of a merge, from the definition (Pons and Latapy 2006): each node with a loop, four steps
A <- diag(6); A[e] <- 1; A[e[, 2:1]] <- 1; d <- rowSums(A)
P <- A / d; P <- P %*% P; P <- P %*% P
delta <- function(a, b) length(a) * length(b) / (length(a) + length(b)) *
  sum((colMeans(P[a, , drop = FALSE]) - colMeans(P[b, , drop = FALSE]))^2 / d) / 6
cat("merges", m[1, ], "then", m[2, ], "\n")
cat(sprintf("delta sigma of the second merge %.8f, of 6 with the first group %.8f\n",
            delta(m[2, 1], m[2, 2]), delta(6, m[1, ])))
# the same on Zachary's karate club: the best level of igraph's merges, and of the merges the definition makes
g <- make_graph("Zachary"); n <- vcount(g)
A <- as_adjacency_matrix(g, sparse = FALSE) + diag(n); d <- rowSums(A)
P <- A / d; P <- P %*% P; P <- P %*% P
delta <- function(a, b) length(a) * length(b) / (length(a) + length(b)) *
  sum((colMeans(P[a, , drop = FALSE]) - colMeans(P[b, , drop = FALSE]))^2 / d) / n
groups <- as.list(1:n); best <- -1
while (length(groups) > 1) {
  k <- combn(length(groups), 2)
  k <- k[, apply(k, 2, function(z) any(A[groups[[z[1]]], groups[[z[2]]]] > 0)), drop = FALSE]
  z <- k[, which.min(apply(k, 2, function(z) delta(groups[[z[1]]], groups[[z[2]]])))]
  groups <- c(groups[-z], list(unlist(groups[z])))
  best <- max(best, modularity(g, rep(seq_along(groups), lengths(groups))[order(unlist(groups))], weights = NULL))
}
cat(sprintf("karate: modularity %.6f by igraph, %.6f by the definition\n",
            max(modularity(cluster_walktrap(g, weights = NA, steps = 4))), best))
```

Prints (environment `r`):

```
merges 1 3 then 4 6 
delta sigma of the second merge 0.00036197, of 6 with the first group 0.00012630
karate: modularity 0.353222 by igraph, 0.419790 by the definition
```

**Notes:** Found by replaying the merge sequence and evaluating the definition at each step. The pair passed over mostly joins a node to the group made by the merge just before. The sweep, with python-igraph 1.0.0, meets it on 31 of 1000 random graphs of 6 to 12 nodes; on 29 of them every better pair holds that newest group. It decides the answer on small known networks as well: on the Southern Women network the best level has 0.315301 against 0.320098. The modularity of the best level can come out higher or lower than with the published rule: 0.21138759 against 0.21065583 on a random graph of 2,000 nodes. The cause is not known: the tool was run as a black box.

**Sweep:** the counts over many graphs come from [`F010.py`](data/sweeps/F010.py) (environment `pyigraph`), which prints:

```
connected random graphs of 6 to 12 nodes: 1000
with a merge that is not of least delta sigma: 31
where every better pair holds the group made just before: 29
```

References: [pons2006computing](references.html#pons2006computing)

## F011 Leading-eigenvector modularity differs at 1e-6 through the ARPACK tolerance {#f011}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: limitation. Status: reproduced.

Last tested: 2.3.4, 2026-12-25.

**Entry:** [Leading eigen](measures/communities/modularity_maximization.html#leading_eigen) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Leading-eigenvector division never divides a community of two nodes, although dividing it can raise the modularity (F110). [Full reason](measures/communities/modularity_maximization.html#why-leading_eigen-igraph).

**Observed:** 0.5404499 on Les Miserables (weighted)

**Expected:** 0.5404514 from the exact eigenvector

**Reproduction:**

```
# the 77 characters of Les Miserables (Knuth 1993) and the 254 pairs that share a chapter, with the number of chapters
from <- c(1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 4, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11,
  11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 13, 17, 17, 17, 17, 17, 17, 17, 18, 18, 18, 18, 18,
  18, 18, 18, 19, 19, 19, 19, 19, 20, 20, 20, 20, 21, 21, 21, 22, 22, 23, 24, 24, 24, 24, 24, 24, 25, 25, 25, 25, 25,
  25, 25, 25, 25, 26, 26, 26, 26, 26, 26, 26, 26, 26, 26, 26, 26, 26, 27, 27, 27, 27, 27, 27, 27, 28, 28, 28, 28, 28,
  28, 28, 28, 28, 28, 28, 28, 29, 29, 30, 30, 30, 30, 30, 31, 35, 35, 35, 35, 36, 36, 36, 37, 37, 38, 40, 40, 42, 42,
  42, 42, 42, 42, 42, 42, 42, 47, 47, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 49, 50, 50,
  50, 50, 50, 52, 52, 52, 52, 55, 56, 56, 56, 56, 56, 56, 56, 56, 56, 58, 58, 58, 58, 58, 58, 58, 58, 59, 59, 59, 59,
  59, 59, 59, 59, 59, 59, 60, 60, 60, 60, 60, 60, 60, 61, 61, 61, 61, 61, 61, 62, 62, 62, 62, 62, 63, 63, 63, 63, 63,
  64, 64, 64, 64, 65, 65, 65, 66, 66, 67, 69, 69, 69, 69, 70, 70, 70, 71, 71, 72, 74)
to <- c(2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 4, 11, 11, 12, 13, 14, 15, 16, 24, 25, 26, 27, 28, 29, 30, 32, 33, 34, 35,
  36, 37, 38, 39, 44, 45, 49, 50, 52, 56, 59, 65, 69, 70, 71, 72, 73, 24, 18, 19, 20, 21, 22, 23, 24, 19, 20, 21, 22,
  23, 24, 27, 56, 20, 21, 22, 23, 24, 21, 22, 23, 24, 22, 23, 24, 23, 24, 24, 25, 26, 28, 30, 31, 32, 26, 27, 28, 42,
  43, 51, 69, 70, 71, 27, 28, 40, 41, 42, 43, 49, 56, 69, 70, 71, 72, 76, 28, 44, 50, 52, 55, 56, 73, 29, 30, 32, 34,
  44, 49, 59, 69, 70, 71, 72, 73, 45, 46, 35, 36, 37, 38, 39, 32, 36, 37, 38, 39, 37, 38, 39, 38, 39, 39, 53, 56, 43,
  56, 58, 63, 69, 70, 71, 72, 76, 48, 49, 56, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 69, 70, 72, 74, 75, 76, 77, 51,
  52, 55, 56, 57, 53, 54, 55, 56, 56, 57, 58, 59, 60, 62, 63, 64, 65, 66, 59, 60, 62, 63, 64, 65, 66, 68, 60, 61, 62,
  63, 64, 65, 66, 67, 71, 77, 61, 62, 63, 64, 65, 66, 67, 62, 63, 64, 65, 66, 67, 63, 64, 65, 66, 67, 64, 65, 66, 67,
  77, 65, 66, 67, 77, 66, 67, 77, 67, 77, 77, 70, 71, 72, 76, 71, 72, 76, 72, 76, 76, 75)
chapters <- c(1, 8, 10, 1, 1, 1, 1, 2, 1, 5, 6, 3, 3, 1, 1, 1, 1, 1, 9, 7, 12, 31, 17, 8, 2, 3, 1, 2, 3, 3, 2, 2, 2,
  3, 1, 1, 2, 2, 19, 4, 1, 1, 1, 1, 1, 1, 2, 4, 4, 4, 3, 3, 3, 3, 4, 4, 3, 3, 3, 3, 1, 1, 4, 3, 3, 3, 3, 4, 3, 3, 3,
  5, 4, 4, 4, 4, 4, 2, 1, 5, 1, 1, 2, 13, 4, 1, 2, 1, 1, 1, 1, 1, 1, 5, 1, 1, 3, 2, 1, 2, 5, 6, 4, 1, 3, 1, 1, 3, 2,
  1, 21, 2, 1, 1, 1, 1, 1, 1, 6, 1, 2, 1, 1, 1, 3, 2, 2, 2, 1, 1, 1, 2, 3, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1, 1, 2, 5, 1,
  1, 1, 1, 1, 1, 1, 1, 2, 4, 1, 7, 6, 1, 2, 7, 5, 5, 3, 1, 1, 1, 1, 2, 2, 1, 1, 1, 9, 1, 12, 1, 1, 1, 2, 6, 1, 1, 1,
  7, 5, 1, 9, 1, 5, 2, 1, 2, 1, 2, 2, 1, 1, 3, 15, 4, 6, 17, 4, 10, 5, 3, 1, 1, 2, 5, 13, 5, 9, 5, 1, 2, 3, 2, 2, 2,
  1, 6, 3, 6, 5, 1, 6, 12, 5, 2, 1, 4, 5, 1, 1, 7, 3, 1, 2, 1, 1, 6, 4, 2, 3, 4, 2, 3, 2, 1, 1, 3)
g <- igraph::make_graph(rbind(from, to), directed = FALSE)
found <- igraph::cluster_leading_eigen(g, weights = chapters)
cat("modularity:", sprintf("%.7f", igraph::modularity(found)), "\n")
cat("groups:", length(found), "\n")
```

Prints (environment `r`):

```
modularity: 0.5404499
groups: 8
```

**Notes:** igraph 2.3.4 stops ARPACK's iteration at a tolerance that leaves an entry near zero on the other side (les\_miserables). The definition's eigenvector is computed densely.

## F012 Weighted scores are taken on distances divided by the smallest tie value {#f012}

Tool: [keyplayer](tools/keyplayer.html) 1.0.4. Kind: convention. Status: reproduced.

Last tested: 1.0.4, 2026-12-24.

**Entry:** [Distance-weighted reach of a given set](measures/centrality/key_player_single.html#kpp_single-distance_reach) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`kpp_distance_reach_single`, `kpp_distance_reach_single_in`): the group's own nodes added and the sum divided by n. keyplayer itself returns the mean of 1/d over the nodes outside the group, without the group itself. Before comparing, our script takes a step (`kpp_distance_reach_single_weighted`): divided by the smallest edge value; the group's own nodes added and the sum divided by n. keyplayer itself returns a score in which every 1/d is multiplied by the smallest edge value; the mean of 1/d over the nodes outside the group, without the group itself.

**Observed:** 0.447619 for an end of the path with lengths 0.5, 2, 1

**Expected:** 0.895238, the mean of 1/d over the other nodes; the smallest tie value is 0.5 and keyplayer's score is that multiple of it

**Reproduction:**

```
suppressPackageStartupMessages(library(igraph))
W <- matrix(0, 4, 4)
W[cbind(c(1, 2, 3), c(2, 3, 4))] <- c(0.5, 2, 1)
W <- W + t(W)                                     # the path 1-2-3-4 with lengths 0.5, 2, 1
D <- distances(graph_from_adjacency_matrix(W, mode = "undirected", weighted = TRUE))
x <- keyplayer::mreach.closeness(W, 1, M = Inf, binary = FALSE, cmode = "outdegree")
y <- mean(1 / D[1, -1])
cat("keyplayer", sprintf("%.6f", x), "\n")
cat("mean of 1 / d", sprintf("%.6f", y), "times the smallest tie value", sprintf("%.6f", y * 0.5), "\n")
```

Prints (environment `r`):

```
keyplayer 0.447619 
mean of 1 / d 0.895238 times the smallest tie value 0.447619
```

**Notes:** On the random weighted networks tried keyplayer's M-reach closeness with binary = FALSE equals the mean of 1/d times the smallest tie value to 1e-9; its weighted fragmentation index is shifted by the same factor. The factor keeps the scores in \[0, 1\]. It is the division by the largest 1/d of the paper (An and Liu 2016, eq. 7), taken over the whole network and not over the nodes left. The tool was used as a black box.

## F013 communibet() says that an installed expm is missing {#f013}

Tool: [centiserve](tools/centiserve.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you call communibet() of centiserve 1.0.0.

Last tested: 1.0.0, 2026-12-25.

**Entry:** [Communicability betweenness](measures/centrality/communicability_betweenness.html#cx_communicability_betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: communibet() says that an installed expm is missing (F013). [Full reason](measures/centrality/communicability_betweenness.html#why-cx_communicability_betweenness-centiserve).

**Observed:** With expm 1.0-1 installed: "The 'expm' package needed for this function to work. Please install it."

**Expected:** A value: the package is installed.

**Reproduction:**

```
library(igraph)
cat("expm is installed:", "expm" %in% rownames(installed.packages()), "\n")
cat(tryCatch(centiserve::communibet(make_ring(4)), error = conditionMessage), "\n")
```

Prints (environment `r`):

```
expm is installed: TRUE 
The 'expm' package needed for this function to work. Please install it. 
```

**Notes:** A trace of requireNamespace shows the call it is given: with logical.return, warn.conflicts and verbose, which are arguments of library() and which it cannot use, so it reports the package as missing. In R 4.3.3 the call works once expm is loaded, in R 4.6.2 not even then. With a requireNamespace that drops the three arguments the same function gives the definition's values on connected networks. Run as a black box.

## F014 Eigenvector centrality adds up its iterations instead of converging: more iterations barely help {#f014}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you use Gephi's eigenvector centrality: the values are 1e-5 to 1e-1 off at any practical number of iterations.

Last tested: 0.11.4, 2026-12-24.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Eigenvector centrality adds up its iterations instead of converging: more iterations barely help (F014). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-gephi).

**Observed:** Zachary's karate club, node 0, by the number of iterations set: 0.941 after 1, 0.957540 after 100, 0.953256 after 1,000, 0.952067 after 100,000 and 0.952103 after 100,000,000.

**Expected:** 0.952132

**Reproduction:**

```
import java.util.*;
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static double[] scores(int runs) {
        // a triangle 0-1-2 with node 3 attached to node 2
        GraphModel gm = graph(4, false, new int[][] {{0, 1}, {0, 2}, {1, 2}, {2, 3}});
        EigenvectorCentrality ec = new EigenvectorCentrality();
        ec.setDirected(false);
        if (runs > 0) ec.setNumRuns(runs);
        ec.execute(gm);
        double[] x = new double[4];
        for (Node v : gm.getGraph().getNodes())
            x[Integer.parseInt((String) v.getId())] = (Double) v.getAttribute(EigenvectorCentrality.EIGENVECTOR);
        return x;
    }
    public static void main(String[] a) {
        System.out.printf("default %d runs: %.6f%n", new EigenvectorCentrality().getNumRuns(), scores(0)[0]);
        System.out.printf("10^6 runs: %.6f%n", scores(1000000)[0]);
        System.out.printf("eigenvector: %.6f%n", 1 / (2.1700864866260337 - 1));   // x0 l = x0 + x2, l the largest root of l^3 - l^2 - 3 l + 1
    }
}
```

Prints (environment `gephi`):

```
default 100 runs: 0.854024
10^6 runs: 0.854637
eigenvector: 0.854638
```

**Notes:** The rule, found from the values after 1, 2, 3 and more steps: the sums of the iteration are never cleared (z = z + A x, x = z / max z), so what is left of another eigenvalue falls as a power of the number of steps and not geometrically. The rule gives the tool's values to the last digit. The error is 1e-3 to 1e-5 on small connected networks and reached 0.5 on a power grid of 200 nodes. Run as a black box; the rule and the values are the same in version 0.11.4.

References: [bonacich1987power](references.html#bonacich1987power)

## F015 Louvain with setRandom(false) is not reproducible {#f015}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you need the same Louvain partition twice from one JVM.

Last tested: 0.11.4, 2026-12-24. **Fixed in 0.11.4:** 200 runs of the program give one modularity.

**Entry:** [Louvain quality](measures/communities/modularity_maximization.html#louvain_quality) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Louvain with setRandom(false) is not reproducible (F015, fixed in 0.11.4); Louvain sometimes does not return (F016, fixed in 0.11.4). [Full reason](measures/communities/modularity_maximization.html#why-louvain_quality-gephi).

**Observed:** karate modularity 0.3950, 0.4156, 0.4033, ... on repeated runs in one JVM

**Expected:** identical results for identical input

**Reproduction:**

```
import java.util.*;
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static double modularity(GraphModel gm) {
        Modularity m = new Modularity();
        m.setRandom(false); m.setResolution(1.0);
        m.execute(gm);
        return m.getModularity();
    }
    public static void main(String[] a) {
        int n = 20;                                                // a cycle of 20 nodes
        int[][] edges = new int[n][];
        for (int i = 0; i < n; i++) edges[i] = new int[] {i, (i + 1) % n};
        Set<Double> values = new TreeSet<>();
        for (int run = 0; run < 200; run++) values.add((double) Math.round(1e6 * modularity(graph(n, false, edges))) / 1e6);
        System.out.println("more than one modularity in 200 runs: " + (values.size() > 1));
    }
}
```

Prints (environment `gephi`):

```
more than one modularity in 200 runs: true
```

**Notes:** The result follows the identity hash order of objects the statistic creates, so the main thread of a fresh JVM repeats its values, and pooled threads or earlier work do not.

References: [blondel2008fast](references.html#blondel2008fast)

## F016 Louvain sometimes does not return {#f016}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you run Gephi's modularity many times in one JVM: a run may never return.

Last tested: 0.11.4, 2026-12-24. **Fixed in 0.11.4:** every run of the program returned.

**Entry:** [Louvain quality](measures/communities/modularity_maximization.html#louvain_quality) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Louvain with setRandom(false) is not reproducible (F015, fixed in 0.11.4); Louvain sometimes does not return (F016, fixed in 0.11.4). [Full reason](measures/communities/modularity_maximization.html#why-louvain_quality-gephi).

**Observed:** On a triangle one of the ninth to thirteenth runs on the main thread of a fresh JVM does not return within 6 s; from pooled threads a run now and then did not return either.

**Expected:** a result on every run

**Reproduction:**

```
import java.util.*;
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static double modularity(GraphModel gm) {
        Modularity m = new Modularity();
        m.setRandom(false); m.setResolution(1.0);
        m.execute(gm);
        return m.getModularity();
    }
    static volatile int run = 0;
    static volatile long started = System.nanoTime();

    public static void main(String[] a) {
        Thread watch = new Thread(() -> {
            while (System.nanoTime() - started < 20e9) {
                try { Thread.sleep(200); } catch (InterruptedException e) { return; }
            }
            System.out.println("a run did not return within 20 s");
            System.out.flush();
            Runtime.getRuntime().halt(0);
        });
        watch.setDaemon(true);
        watch.start();
        for (; run < 20000; run++) {                               // a triangle, a fresh graph each time
            modularity(graph(3, false, new int[][] {{0, 1}, {1, 2}, {0, 2}}));
            started = System.nanoTime();
        }
        System.out.println("every run returned");
        System.exit(0);
    }
}
```

Prints (environment `gephi`):

```
a run did not return within 20 s
```

**Notes:** It was not seen on a single edge, two edges, or two nodes without edges.

References: [blondel2008fast](references.html#blondel2008fast)

## F017 PageRank loses probability mass at self-loops and parallel edges {#f017}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you use Gephi's PageRank on a graph with self-loops or parallel edges.

Last tested: 0.11.4, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank loses probability mass at self-loops and parallel edges (F017); PageRank by weights gives NaN beside a node whose edges all weigh 0, and stops at the first step (F205). [Full reason](measures/centrality/pagerank.html#why-pagerank-gephi).

**Observed:** Undirected edges 0-0, 0-1, 1-2 with damping 0.85: the scores sum to 0.4807; directed arcs 0 -&gt; 0, 0 -&gt; 1, 1 -&gt; 0: 0.7875. With 0-1 doubled in place of the loop the sum is 0.3790, and 0.5080 for a directed graph with a doubled arc.

**Expected:** Scores that sum to 1, as they do without the loop and the doubled edge. A parallel edge is two transitions or one, and a loop is one transition or none; under each reading the scores sum to 1.

**Reproduction:**

```
import java.util.*;
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static void pagerank(int n, boolean directed, int[][] edges) {
        GraphModel gm = graph(n, directed, edges);
        PageRank pr = new PageRank();
        pr.setDirected(directed); pr.setProbability(0.85); pr.setEpsilon(1e-14);
        pr.execute(gm);
        double sum = 0;
        for (Node v : gm.getGraph().getNodes()) sum += (Double) v.getAttribute(PageRank.PAGERANK);
        System.out.printf("%.6f%n", sum);
    }
    public static void main(String[] a) {
        pagerank(3, false, new int[][] {{0, 1}, {1, 2}});          // no loop: the scores sum to 1
        pagerank(3, false, new int[][] {{0, 0}, {0, 1}, {1, 2}});  // with a self-loop they do not
        pagerank(2, true, new int[][] {{0, 0}, {0, 1}, {1, 0}});
        pagerank(3, false, new int[][] {{0, 1}, {0, 1}, {1, 2}});  // with a parallel edge
        pagerank(3, true, new int[][] {{0, 1}, {0, 1}, {0, 2}, {1, 0}, {2, 0}});
    }
}
```

Prints (environment `gephi`):

```
1.000000
0.480707
0.787500
0.378995
0.508039
```

**Notes:** One rule gives the scores of the random graphs it was tried on, to 1e-9: a node's rank goes to each distinct neighbour but itself in shares of 1 / its degree, and that degree counts loops and every parallel edge. The iteration also ends at the first step in which no score grows, so where all fall it ends after one step. Run as a black box; the same in version 0.11.4.

## F018 Closeness is reached/sum of distances; 0 for a node reaching nobody {#f018}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: convention. Status: reproduced.

Last tested: 0.11.3, 2026-12-25.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (unreachable nodes): Gephi gives 0 to a node that reaches no other node; the reference value is undefined there. [Full reason](measures/centrality/closeness.html#why-closeness-gephi).

**Observed:** (nodes reached)/(sum of distances); setNormalized has no effect on closeness

**Expected:** (n-1)/(sum of distances) with undefined for nodes that reach nobody

**Reproduction:**

```
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static void print(String what, GraphModel gm, String column) {
        StringBuilder s = new StringBuilder(what + ":");
        for (int i = 0; i < gm.getGraph().getNodeCount(); i++)
            s.append(" ").append(String.format(java.util.Locale.ROOT, "%.4f", ((Number) gm.getGraph().getNode("" + i).getAttribute(column)).doubleValue()));
        System.out.println(s);
    }
    public static void main(String[] a) {
        GraphModel gm = graph(4, true, new int[][] {{0, 1}, {1, 2}});      // node 3 alone, node 2 without a way out
        GraphDistance d = new GraphDistance();
        d.setDirected(true);
        d.execute(gm);
        print("closeness", gm, GraphDistance.CLOSENESS);
        gm = graph(4, true, new int[][] {{0, 1}, {1, 2}});
        d = new GraphDistance();
        d.setDirected(true);
        d.setNormalized(true);
        d.execute(gm);
        print("setNormalized(true)", gm, GraphDistance.CLOSENESS);
    }
}
```

Prints (environment `gephi`):

```
closeness: 0.6667 1.0000 0.0000 0.0000
setNormalized(true): 0.6667 1.0000 0.0000 0.0000
```

**Notes:** Harmonic closeness is sum(1/d)/(nodes reached).

References: [freeman1978centrality](references.html#freeman1978centrality)

## F019 HITS uses unit Euclidean scaling and ignores self-loops {#f019}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: convention. Status: reproduced.

Last tested: 0.11.3, 2026-12-25.

**Entry:** [Hits](measures/centrality/hits.html#hits) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization, self-loops and undefined values): Gephi scales the scores to length 1 and leaves self-loops out; the reference value scales them to a maximum of 1 and counts loops. [Full reason](measures/centrality/hits.html#why-hits-gephi).

**Observed:** unit-length vectors; 0 on an edgeless network

**Expected:** tool-specific scaling

**Reproduction:**

```
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static void print(String what, GraphModel gm, String column) {
        StringBuilder s = new StringBuilder(what + ":");
        for (int i = 0; i < gm.getGraph().getNodeCount(); i++)
            s.append(" ").append(String.format(java.util.Locale.ROOT, "%.4f", ((Number) gm.getGraph().getNode("" + i).getAttribute(column)).doubleValue()));
        System.out.println(s);
    }
    public static void main(String[] a) {
        for (int[][] edges : new int[][][] {{{0, 1}, {0, 2}}, {{0, 1}, {0, 2}, {1, 1}}, {}}) {
            GraphModel gm = graph(3, true, edges);
            Hits h = new Hits();
            h.setUndirected(false);
            h.execute(gm);
            print("authorities, " + edges.length + " arcs", gm, Hits.AUTHORITY);
        }
    }
}
```

Prints (environment `gephi`):

```
authorities, 2 arcs: 0.0000 0.7071 0.7071
authorities, 3 arcs: 0.0000 0.7071 0.7071
authorities, 0 arcs: 0.0000 0.0000 0.0000
```

**Notes:** Arcs 0 -&gt; 1, 0 -&gt; 2 and a loop at 1: hubs 1, 0, 0 and authorities 0, 0.707107, 0.707107; three nodes without arcs: 0 everywhere. Entries hits\_hubs and hits\_authorities rescale before they compare.

References: [kleinberg1999authoritative](references.html#kleinberg1999authoritative)

## F021 Average clustering leaves out nodes of degree below 2 {#f021}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: convention. Status: reproduced.

Last tested: 0.11.3, 2026-12-25.

**Entry:** [Average clustering](measures/descriptive-statistics/local_clustering.html#average_clustering) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (self-loops): Gephi counts a self-loop as a neighbour of its node; the reference value leaves loops out. [Full reason](measures/descriptive-statistics/local_clustering.html#why-average_clustering-gephi).

**Observed:** nodes of degree 0 or 1 are excluded from the average (their local value is 0)

**Expected:** average over all nodes with local value 0 for those nodes

**Reproduction:**

```
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static void print(String what, GraphModel gm, String column) {
        StringBuilder s = new StringBuilder(what + ":");
        for (int i = 0; i < gm.getGraph().getNodeCount(); i++)
            s.append(" ").append(String.format(java.util.Locale.ROOT, "%.4f", ((Number) gm.getGraph().getNode("" + i).getAttribute(column)).doubleValue()));
        System.out.println(s);
    }
    public static void main(String[] a) {
        GraphModel gm = graph(4, false, new int[][] {{0, 1}, {1, 2}, {2, 0}, {2, 3}});     // a triangle and a node of degree 1
        ClusteringCoefficient c = new ClusteringCoefficient();
        c.setDirected(false);
        c.execute(gm);
        print("local", gm, ClusteringCoefficient.CLUSTERING_COEFF);
        System.out.println("average " + c.getAverageClusteringCoefficient());
    }
}
```

Prints (environment `gephi`):

```
local: 1.0000 1.0000 0.3333 0.0000
average 0.7777777777777777
```

**Notes:** A triangle with a pendant node: local values 1, 1, 1/3, 0 and average 0.7778 (over three nodes), where the mean over the four is 0.5833.

## F022 Louvain resolution acts as the reciprocal of gamma {#f022}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: convention. Status: reproduced.

Last tested: 0.11.3, 2026-12-25.

**Entry:** [Louvain quality](measures/communities/modularity_maximization.html#louvain_quality) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Louvain with setRandom(false) is not reproducible (F015, fixed in 0.11.4); Louvain sometimes does not return (F016, fixed in 0.11.4). [Full reason](measures/communities/modularity_maximization.html#why-louvain_quality-gephi).

**Observed:** On two triangles joined by an edge a resolution of 0.1 gives three or four groups (which, varies between runs: F015), 1 gives two and 10 one: a larger number makes larger groups, where a larger gamma makes smaller ones. getModularity() always returns the gamma = 1 modularity of the groups.

**Expected:** modularity at the requested resolution

**Reproduction:**

```
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static GraphModel graph(int n, boolean directed, int[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance(
            Configuration.builder().enableParallelEdgesSameType(true).build());
        Node[] v = new Node[n];
        for (int i = 0; i < n; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, directed));
        return gm;
    }
    static double modularity(int[][] edges, Object[] group, double gamma) {
        double q = 0, m = edges.length;
        for (int[] e : edges) if (group[e[0]].equals(group[e[1]])) q += 1 / m;
        for (Object c : new java.util.HashSet<>(java.util.Arrays.asList(group))) {
            double d = 0;
            for (int[] e : edges) for (int v : e) if (group[v].equals(c)) d++;
            q -= gamma * d * d / (4 * m * m);
        }
        return q;
    }
    public static void main(String[] a) {
        int[][] two = {{0, 1}, {1, 2}, {2, 0}, {3, 4}, {4, 5}, {5, 3}, {0, 3}};      // two triangles joined by an edge
        for (double r : new double[] {1.0, 0.1, 10.0}) {
            java.util.TreeSet<Integer> counts = new java.util.TreeSet<>();
            boolean one = true, asked = true;
            for (int run = 0; run < 100; run++) {                                    // the groups vary from run to run
                GraphModel gm = graph(6, false, two);
                Modularity m = new Modularity();
                m.setRandom(false);
                m.setUseWeight(false);
                m.setResolution(r);
                m.execute(gm);
                Object[] group = new Object[6];
                for (int i = 0; i < 6; i++) group[i] = gm.getGraph().getNode("" + i).getAttribute(Modularity.MODULARITY_CLASS);
                counts.add(new java.util.HashSet<>(java.util.Arrays.asList(group)).size());
                one &= Math.abs(m.getModularity() - modularity(two, group, 1)) < 1e-9;
                asked &= Math.abs(m.getModularity() - modularity(two, group, 1 / r)) < 1e-9;
            }
            System.out.printf(java.util.Locale.ROOT, "resolution %.1f, 100 runs: groups %s; getModularity is that of the groups at gamma = 1: %b, at gamma = 1 / resolution: %b%n",
                r, counts.first() > 2 ? "more than 2" : counts.size() == 1 ? "" + counts.first() : "" + counts, one, asked);
        }
    }
}
```

Prints (environment `gephi`):

```
resolution 1.0, 100 runs: groups 2; getModularity is that of the groups at gamma = 1: true, at gamma = 1 / resolution: true
resolution 0.1, 100 runs: groups more than 2; getModularity is that of the groups at gamma = 1: true, at gamma = 1 / resolution: false
resolution 10.0, 100 runs: groups 1; getModularity is that of the groups at gamma = 1: true, at gamma = 1 / resolution: false
```

**Notes:** No resolution value other than 1 can be compared.

References: [blondel2008fast](references.html#blondel2008fast)

## F023 hyper\_wiener\_index sums over ordered pairs and is twice the published value {#f023}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Index](measures/paths-and-distances/wiener_index.html#dm_index) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): One node (or none) has no pair to average over: 0/0, nan. [Full reason](measures/paths-and-distances/wiener_index.html#why-dm_index-networkx). Before comparing, our script takes a step (`dm_hyper_wiener`): halved. NetworkX itself returns twice the published index.

**Observed:** 30.0 on the path of 4 nodes: 1/2 of the sum of d + d^2 over ordered pairs, as its documentation writes the formula

**Expected:** 15 by Randic (1993), who counts each pair of nodes once

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(4)
d = [abs(u - v) for u in G for v in G if u < v]
print(nx.hyper_wiener_index(G))
print(sum(x + x * x for x in d) / 2)              # Randic (1993): over unordered pairs
```

Prints (environment `main`):

```
30.0
15.0
```

**Notes:** Its documentation states the formula it computes, so this is a convention. schultz\_index and gutman\_index state theirs too.

References: [randic1993novel](references.html#randic1993novel)

## F024 edge\_betweenness\_centrality\_subset splits a dependency equally between predecessors, not by their path counts {#f024}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use edge\_betweenness\_centrality\_subset with targets that are not all nodes.

Last tested: 3.7, 2026-12-25.

**Entry:** [Betweenness subset](measures/centrality/betweenness.html#cx_betweenness_subset) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: edge\_betweenness\_centrality\_subset splits a dependency equally between predecessors, not by their path counts (F024). [Full reason](measures/centrality/betweenness.html#why-cx_betweenness_subset-networkx).

**Observed:** 0.25 for the edge (2, 6) and 0.25 for (5, 6) in the program, with source 0 and target 7.

**Expected:** Values in the ratio 1 to 2: the documented sum of sigma(s, t \| e) / sigma(s, t) is 1/3 for (2, 6) and 2/3 for (5, 6), since 1 of the 3 shortest paths from 0 to 7 passes through node 2 and 2 pass through node 5. NetworkX halves values of undirected graphs, which makes them 1/6 and 1/3; the halving is not the fault.

**Reproduction:**

```
import networkx as nx
from fractions import Fraction
G = nx.Graph([(0, 1), (1, 2), (0, 3), (0, 4), (3, 5), (4, 5), (2, 6), (5, 6), (6, 7)])
b = nx.edge_betweenness_centrality_subset(G, [0], [7], normalized=False)
paths = list(nx.all_shortest_paths(G, 0, 7))      # the documented formula: the share of paths that use the edge
for e in [(2, 6), (5, 6)]:
    share = Fraction(sum(set(e) <= set(p) for p in paths), len(paths))
    print(e, b[e], float(share / 2))              # an undirected value is halved
```

Prints (environment `main`):

```
(2, 6) 0.25 0.16666666666666666
(5, 6) 0.25 0.3333333333333333
```

**Notes:** NetworkX's source was read (BSD): \_accumulate\_edges\_subset passes the dependency of a node that is no target to each predecessor in equal parts, instead of in proportion to the predecessors' path counts. The two agree only where the predecessors have equal counts. igraph's edge\_betweenness with sources and targets follows the formula.

References: [brandes2008variants](references.html#brandes2008variants)

## F025 effective\_size gives two values for one weighted graph, depending on whether nodes are named {#f025}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call effective\_size without naming nodes on a weighted graph, or on a directed graph with a node without out-links.

Last tested: 3.7, 2026-12-24.

**Entry:** [Effective size](measures/roles-and-positions/effective_size.html#effective_size) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: effective\_size gives two values for one weighted graph, depending on whether nodes are named (F025). [Full reason](measures/roles-and-positions/effective_size.html#why-effective_size-networkx).

**Observed:** 1.5, 1.0, 1.5 for the triangle with weights 1, 3, 1 when every node is asked for by default (the matrix path); on the arc 0 -&gt; 1 node 1 has effective size 1.0 by default and nan when named

**Expected:** 7/6, 1, 7/6: at node 0, p(0,1) = 1/4 and p(0,2) = 3/4; contact 1 is worth 1 - 3/4 (its tie to 2 is as strong as its strongest) and contact 2 is worth 1 - 1/4 x 1/3, so 1/4 + 11/12. naming the nodes gives this

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_weighted_edges_from([(0, 1, 1), (0, 2, 3), (1, 2, 1)])
print(nx.effective_size(G, weight='weight'))
print(nx.effective_size(G, nodes=list(G), weight='weight'))   # the same nodes, by the documented sum
H = nx.DiGraph([(0, 1)])
print(nx.effective_size(H))
print(nx.effective_size(H, nodes=list(H)))
```

Prints (environment `main`):

```
{0: 1.5, 1: 1.0, 2: 1.5}
{0: 1.1666666666666665, 1: 1.0, 2: 1.1666666666666665}
{0: 1.0, 1: 1.0}
{0: 1.0, 1: nan}
```

**Notes:** The two code paths, with and without `nodes`, agree on every unweighted undirected graph of 2 to 4 nodes without loops that was tried, and differ on weighted ones and on directed ones with a sink.

References: [burt1992structural](references.html#burt1992structural)

## F026 Network simplex calls a feasible problem with float demands infeasible {#f026}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** NetworkXUnfeasible ('total node demand is not zero') for demands 0.1, 0.2 and -0.3, whose float sum is 5.6e-17

**Expected:** the flow of 0.1 and 0.2, as in tenths

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_node(0, demand=0.1)
G.add_node(1, demand=0.2)
G.add_node(2, demand=-0.3)
G.add_edge(2, 0)
G.add_edge(2, 1)
try:
    print(nx.network_simplex(G))
except nx.NetworkXUnfeasible as e:
    print(type(e).__name__, e)
for v in G:
    G.nodes[v]['demand'] = round(10 * G.nodes[v]['demand'])
print(nx.network_simplex(G)[1])                   # the same problem in tenths
```

Prints (environment `main`):

```
NetworkXUnfeasible total node demand is not zero
{0: {}, 1: {}, 2: {0: 1, 1: 2}}
```

**Notes:** Its documentation warns that floating-point weights or demands can fail through roundoff, so this is a limitation.

## F028 k\_edge\_components hits the recursion limit near n = 1000 {#f028}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [K edge components](measures/components-and-connectivity/k_edge_components.html#k_edge_components) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** RecursionError

**Expected:** a result

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(1500)
try:
    print(len(list(nx.k_edge_components(G, k=3))))
except RecursionError:
    print("RecursionError")
```

Prints (environment `main`):

```
RecursionError
```

**Notes:** list(nx.k\_edge\_components(nx.path\_graph(1100), 3)) raises RecursionError with Python's default limit; 900 nodes work. A higher sys.setrecursionlimit lifts it.

## F029 Ties are broken by Python set or insertion order {#f029}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [Label propagation](measures/communities/label_propagation.html#label_propagation) <a class="st st-t st-nj" href="method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Not judged: it is documented to differ, and no other source can confirm its value. [Full reason](measures/communities/label_propagation.html#why-label_propagation-networkx).

**Observed:** results depend on iteration order

**Expected:** a tie rule is no part of the algorithm as this catalogue writes it

**Reproduction:**

```
import networkx as nx
square = [(0, 1), (1, 2), (0, 3), (3, 2)]
for edges in (square, square[::-1]):      # one graph, its edges added in the two orders
    print(nx.shortest_path(nx.Graph(edges), 0, 2))
```

Prints (environment `main`):

```
[0, 1, 2]
[0, 3, 2]
```

**Notes:** Same for greedy modularity, lowest common ancestors, dispersion, shortest-path choice and minimum cuts.

## F030 group\_betweenness\_centrality depends on the order in which Python iterates the group {#f030}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use group\_betweenness\_centrality with node labels that are not 0 to n - 1, string labels for example.

Last tested: 3.7, 2026-12-24.

**Entry:** [Group / betweenness](measures/centrality/group_betweenness.html#group-betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: group\_betweenness\_centrality compares float path lengths exactly (F001); group\_betweenness\_centrality depends on the order in which Python iterates the group (F030). [Full reason](measures/centrality/group_betweenness.html#why-group-betweenness-networkx).

**Observed:** 0.0 for the group \[3, 11\] and 1.0 for the same group written \[11, 3\] on the single arc 3 -&gt; 11

**Expected:** 0: no node lies outside the group, so no pair is counted, and the order of a group means nothing

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(3, 11)])                         # one arc; both nodes are in the group
print(nx.group_betweenness_centrality(G, [3, 11], normalized=False))
print(nx.group_betweenness_centrality(G, [11, 3], normalized=False))
```

Prints (environment `main`):

```
0.0
1.0
```

**Notes:** NetworkX's source was read (BSD): the matrix updates walk the group as a set in one loop and as an intersection of sets in the loop inside it, and the two can iterate in different orders: when labels collide in Python's hash table (3 and 11), and for string labels from one process to the next. In the sweep 1103 of 11164 groups of three in random graphs of 4 to 6 nodes labelled by whole numbers below 24 have a wrong value; in graphs labelled 0 to n - 1 none of 11232 has.

**Sweep:** the counts over many graphs come from [`F030.py`](data/sweeps/F030.py) (environment `main`), which prints:

```
nodes labelled by whole numbers below 24: 11164 groups of three in 1,000 random graphs, 1103 with a wrong value
nodes labelled by 0 to n - 1: 11232 groups of three in 1,000 random graphs, 0 with a wrong value
```

## F031 approximation.node\_connectivity starts from a bound that can exceed the connectivity {#f031}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use approximation.node\_connectivity on a directed graph or on one with self-loops.

Last tested: 3.7, 2026-12-24.

**Entry:** [Node connectivity](measures/components-and-connectivity/node_connectivity.html#ap_node_connectivity) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: approximation.node\_connectivity starts from a bound that can exceed the connectivity (F031). [Full reason](measures/components-and-connectivity/node_connectivity.html#why-ap_node_connectivity-networkx).

**Observed:** 2 for one node with a self-loop (6 for the complete digraph on 4 nodes)

**Expected:** 0 for one node with a loop (3 for the complete digraph on 4 nodes)

**Reproduction:**

```
import networkx as nx
G = nx.Graph([(0, 0)])
print(nx.approximation.node_connectivity(G), nx.node_connectivity(G))
K = nx.complete_graph(4, create_using=nx.DiGraph)
print(nx.approximation.node_connectivity(K), nx.node_connectivity(K))
```

Prints (environment `main`):

```
2 0
6 3
```

**Notes:** The documentation calls the result "a strict lower bound" on the number of independent paths between two nodes, and 6 is above the connectivity 3. The starting bound counts a self-loop twice and uses out- plus in-degree in a digraph.

## F032 cd\_index pools every citer of the references, whatever its time {#f032}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [CD index](measures/traversal-trees-and-dags/cd_index.html#nxs_cd_index) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (the window of citers): NetworkX counts every citer published up to the end of the window, also those published before the focal paper, and every citer of a reference whatever its date. [Full reason](measures/traversal-trees-and-dags/cd_index.html#why-nxs_cd_index-networkx).

**Observed:** On nodes 0 and 1 with the times 0 and 1 and the arc 0 -&gt; 1, cd\_index(G, 1, time\_delta=5) is 1.0, though the only citer of node 1 is earlier than node 1. For node 0 the function raises NetworkXError, since it has no citer in the window.

**Expected:** Undefined for node 1 in the published definition (Funk and Owen-Smith 2017), whose window excludes earlier citers.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_node(0, time=0)
G.add_node(1, time=1)
G.add_edge(0, 1)
print("node 1:", nx.cd_index(G, 1, time_delta=5))
try:
    print("node 0:", nx.cd_index(G, 0, time_delta=5))
except nx.NetworkXError as error:
    print("node 0:", type(error).__name__)
```

Prints (environment `main`):

```
node 1: 1.0
node 0: NetworkXError
```

**Notes:** The documentation: "considering only its predecessors who have the `time` attribute smaller than or equal to the `time` attribute of the `node` plus `time_delta`". Earlier citers meet that, so the function does what it says.

References: [funk2017dynamic](references.html#funk2017dynamic)

## F033 Weighted betweenness counts one shortest path per neighbour pair with parallel edges {#f033}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness compares float path lengths exactly, so ties are lost or found by rounding (F137). [Full reason](measures/centrality/betweenness.html#why-betweenness-networkx).

**Observed:** node 1 gets 1/2 on arcs 0-&gt;1 twice, 1-&gt;2, 0-&gt;3, 3-&gt;2

**Expected:** 2/3 when each parallel edge is a distinct path (igraph, NetworKit)

**Reproduction:**

```
import networkx as nx
arcs = [(0, 1), (0, 1), (1, 2), (0, 3), (3, 2)]        # 0 -> 1 twice
G = nx.MultiDiGraph()
G.add_weighted_edges_from((a, b, 1.0) for a, b in arcs)
b = nx.betweenness_centrality(G, normalized=False, weight="weight")
print("node 1:", b[1], "node 3:", b[3])
```

Prints (environment `main`):

```
node 1: 0.5 node 3: 0.5
```

**Notes:** With parallel arcs 0 -&gt; 1 (twice), 1 -&gt; 2, 0 -&gt; 3, 3 -&gt; 2, nodes 1 and 3 get 0.5 each. A MultiGraph keeps the arcs apart, but the search follows neighbours, not arcs.

References: [brandes2001faster](references.html#brandes2001faster)

## F034 hypercube\_graph nodes are bit tuples; dimension 0 is the null graph {#f034}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [Implicit family](measures/generators-and-rewiring/circulant_ring_graphs.html#implicit_family) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** tuple labels

**Expected:** integer labels from reading the tuple as a number

**Reproduction:**

```
import networkx as nx
print(sorted(nx.hypercube_graph(2).nodes))
print("nodes at dimension 0:", nx.hypercube_graph(0).number_of_nodes())
```

Prints (environment `main`):

```
[(0, 0), (0, 1), (1, 0), (1, 1)]
nodes at dimension 0: 0
```

**Notes:** nx.hypercube\_graph(2) has the nodes (0, 0), (0, 1), (1, 0), (1, 1); nx.hypercube\_graph(1) has 0 and 1; nx.hypercube\_graph(0) has no node, where the cube of dimension 0 is one node.

## F035 Returns 0 for modularity, Louvain, density and nominal assortativity on edgeless input {#f035}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [Modularity](measures/communities/modularity.html#modularity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (undefined values): When the weights add up to 0, as without edges, modularity is 0 / 0: NetworkX returns 0, the reference value NaN. [Full reason](measures/communities/modularity.html#why-modularity-networkx).

**Observed:** 0

**Expected:** undefined (0/0)

**Reproduction:**

```
import networkx as nx
G = nx.empty_graph(3)
print("modularity:", nx.community.modularity(G, [{0}, {1}, {2}]))
print("density of one node:", nx.density(nx.empty_graph(1)))
```

Prints (environment `main`):

```
modularity: 0
density of one node: 0
```

**Notes:** On three nodes without edges: modularity 0 for three groups and attribute assortativity 0, both 0 / 0 by definition. numeric\_assortativity\_coefficient gives NaN there.

## F036 Adjusted Rand index is NaN on all-singleton partitions {#f036}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: convention. Status: reproduced.

Last tested: 2.3.4, 2026-12-25.

**Entry:** [Compare partitions](measures/communities/compare_partitions.html#compare_partitions) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** NaN

**Expected:** 0/0 in the definition of Hubert and Arabie (1985); scikit-learn returns 1

**Reproduction:**

```
library(igraph)
singletons <- 1:4                      # every node a group of its own, in both partitions
cat("adjusted Rand index:", compare(singletons, singletons, method = "adjusted.rand"), "\n")
```

Prints (environment `r`):

```
adjusted Rand index: NaN
```

**Notes:** On two partitions of four nodes into four groups, compared with adjusted.rand: index and expected index are both 0 and the largest index is 0. python-igraph 1.0.0 gives nan as well.

References: [hubert1985comparing](references.html#hubert1985comparing)

## F037 Adjusted Rand index is 1 on degenerate partitions {#f037}

Tool: [cdlib](tools/cdlib.html) 0.4.1. Kind: convention. Status: reproduced.

Last tested: 0.4.1, 2026-12-25.

**Entry:** [Compare partitions](measures/communities/compare_partitions.html#compare_partitions) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (undefined values): For partitions of a single node the adjusted Rand index is 0 / 0: cdlib returns 1, the reference value and igraph NaN. [Full reason](measures/communities/compare_partitions.html#why-compare_partitions-cdlib). Before comparing, our script takes a step (`compare_vi`): multiplied by ln 2. cdlib itself returns the value with logarithms to base 2, where the reference value uses natural ones.

**Observed:** 1

**Expected:** 0/0 in the definition

**Reproduction:**

```
import networkx as nx
from cdlib import NodeClustering, evaluation
G = nx.path_graph(4)
singletons = NodeClustering([[0], [1], [2], [3]], G)
print("adjusted Rand index:", evaluation.adjusted_rand_index(singletons, singletons).score)
```

Prints (environment `cdlib`):

```
adjusted Rand index: 1.0
```

**Notes:** Entry compare\_adjusted\_rand on one node; the value comes from scikit-learn.

References: [hubert1985comparing](references.html#hubert1985comparing)

## F038 Spinglass counts parallel edges once {#f038}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: convention. Status: reproduced.

Last tested: 2.3.4, 2026-12-25.

**Entry:** [Spinglass](measures/communities/spinglass.html#spinglass) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: cluster\_spinglass reports a modularity that is not that of its partition (F400). [Full reason](measures/communities/spinglass.html#why-spinglass-igraph).

**Observed:** On the path 1 - 2 - 3 - 4 with its middle edge three times no run of 20 puts the nodes 2 and 3 in one group, as on the simple path; with one middle edge of weight 3 every run does.

**Expected:** The same groups for three parallel edges as for one edge of weight 3: the Hamiltonian adds up the edges between two nodes.

**Reproduction:**

```
suppressPackageStartupMessages(library(igraph))
together <- function(g, w) sum(sapply(1:20, function(s) {
  set.seed(s)
  x <- membership(cluster_spinglass(g, weights = w))
  x[2] == x[3]
}))
path <- c(1, 2, 2, 3, 3, 4)
tripled <- make_graph(c(path, 2, 3, 2, 3), directed = FALSE)      # 2 - 3 three times
cat("runs of 20 with nodes 2 and 3 in one group\n")
cat("the path 1 - 2 - 3 - 4:", together(make_graph(path, directed = FALSE), NA), "\n")
cat("its middle edge three times:", together(tripled, NA), "\n")
cat("its middle edge of weight 3:", together(make_graph(path, directed = FALSE), c(1, 3, 1)), "\n")
```

Prints (environment `r`):

```
runs of 20 with nodes 2 and 3 in one group
the path 1 - 2 - 3 - 4: 0
its middle edge three times: 0
its middle edge of weight 3: 20
```

**Notes:** The help page (cluster\_spinglass) does not say what a parallel edge counts for. The modularity that the result reports is F400.

## F039 Triad census counts a doubled arc as a mutual tie, and a doubled undirected edge as none, where the third node has no tie to either end {#f039}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: limitation. Status: reproduced.

Last tested: 2.3.4, 2026-12-26.

**Entry:** [Triad census](measures/descriptive-statistics/triad_census.html#triad_census) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges): igraph's triad census does not support parallel edges, which change its counts; the reference value counts a pair of nodes as tied or not, so parallel edges count once. [Full reason](measures/descriptive-statistics/triad_census.html#why-triad_census-igraph).

**Observed:** Type 102 (one mutual dyad) for three nodes with the arc 1 -&gt; 2 given twice, without a message; with an arc from 2 to the third node beside it, 021C, the right type. For an undirected edge given twice, type 003 (no tie).

**Expected:** Type 012 (one asymmetric dyad): no arc runs from 2 to 1. For the undirected edge type 102, as for the edge given once.

**Reproduction:**

```
library(igraph)
census <- function(edges, n = 3, directed = TRUE)
  suppressWarnings(triad_census(make_graph(edges, n = n, directed = directed)))      # it warns of an undirected graph
types <- c("003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C",
           "210", "300")
cat("one arc:", types[census(c(1, 2)) > 0], "\n")
cat("the arc twice:", types[census(c(1, 2, 1, 2)) > 0], "\n")
cat("the arc twice, and one to the third node:", types[census(c(1, 2, 1, 2, 2, 3)) > 0], "\n")
cat("one edge:", types[census(c(1, 2), directed = FALSE) > 0], "\n")
cat("the edge twice:", types[census(c(1, 2, 1, 2), directed = FALSE) > 0], "\n")
```

Prints (environment `r`):

```
one arc: 012
the arc twice: 102
the arc twice, and one to the third node: 021C
one edge: 102
the edge twice: 003
```

**Notes:** The census classifies a pair of nodes by whether a tie runs each way, so parallel ties are outside its definition; the input is not refused. Only the triads that hold the two ends and a node joined to neither are concerned, so in one network the same doubled arc counts as asymmetric in some triads and as mutual in others; all other counts are those of the network without its parallel ties, and an arc each way is mutual however often each is given. In the sweep, with python-igraph 1.0.0, that rule gives the census of all 2000 random networks of 3 to 9 nodes, directed and undirected. Of an undirected graph the page says "An undirected graph results a warning, and undefined results"; the warning says "All connections will be treated as mutual", which holds without parallel ties. simplify() before the call gives the right census. Versions 1.6.0 and 2.1.4 and python-igraph 1.0.0 do the same.

**Sweep:** the counts over many graphs come from [`F039.py`](data/sweeps/F039.py) (environment `pyigraph`), which prints:

```
random networks of 3 to 9 nodes, half of them directed: 2000
census other than that of the network without its parallel ties: 1407
census other than the rule's: 0
```

## F040 HITS returns 1 for an edgeless network {#f040}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: convention. Status: reproduced.

Last tested: 2.3.4, 2026-12-25.

**Entry:** [Hits](measures/centrality/hits.html#hits) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (several valid answers and undefined values): Hub and authority scores are not unique when the largest singular value of the adjacency matrix is repeated, as on undirected two-mode networks, networks with equal components and the directed cycle: which vector a tool returns then... [Full reason](measures/centrality/hits.html#why-hits-igraph).

**Observed:** 1

**Expected:** undefined

**Reproduction:**

```
library(igraph)
h <- hits_scores(make_empty_graph(3))
cat("hubs:", h$hub, "\n")
cat("authorities:", h$authority, "\n")
```

Prints (environment `r`):

```
hubs: 1 1 1
authorities: 1 1 1
```

**Notes:** hits\_scores(make\_empty\_graph(3)) gives 1, 1, 1 for hubs and authorities.

References: [kleinberg1999authoritative](references.html#kleinberg1999authoritative)

## F041 Information centrality stops on a disconnected network {#f041}

Tool: [sna](tools/sna.html) 2.8. Kind: limitation. Status: reproduced.

Last tested: 2.8, 2026-12-24.

**Entry:** [Information centrality](measures/centrality/information_centrality.html#information_centrality) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (several components, direction, weights and parallel edges): On a network with more than one component the matrix of the formula is singular, and sna stops or returns rounding noise (F041). [Full reason](measures/centrality/information_centrality.html#why-information_centrality-sna).

**Observed:** an error from the linear solver ('system is exactly singular') on two disjoint edges

**Expected:** a stated rule for disconnected networks

**Reproduction:**

```
two_pairs <- matrix(0, 4, 4)
two_pairs[cbind(c(1, 2, 3, 4), c(2, 1, 4, 3))] <- 1
cat(tryCatch(sna::infocent(two_pairs, gmode = "graph"), error = conditionMessage), "\n")
```

Prints (environment `r`):

```
Lapack routine dgesv: system is exactly singular: U[4,4] = 0
```

**Notes:** Stephenson and Zelen (1989) define the measure through the inverse of a matrix that is singular when the network is disconnected, so refusing is a limitation, not a wrong value. The directed valued case is no singular matrix: with cmode = 'weak' the tie values are lost, and the scores are Stephenson and Zelen's for the 0/1 network of the pairs joined by a tie of non-zero weight, to 3e-15 on weighted\_dir, real\_weights\_dir, osm\_village and state\_migration.

## F042 Degree ignores the diagonal of the matrix by default {#f042}

Tool: [sna](tools/sna.html) 2.8. Kind: convention. Status: reproduced.

Last tested: 2.8, 2026-12-25.

**Entry:** [Degree](measures/centrality/degree.html#degree) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges and self-loops): sna works on an adjacency matrix, so parallel edges count as one tie, and it leaves self-loops out by default; the reference value counts each edge. [Full reason](measures/centrality/degree.html#why-degree-sna).

**Observed:** A node with two parallel edges and a loop has degree 2 (diag = FALSE), and 3 with diag = TRUE.

**Expected:** 4 where a loop has two ends at its node.

**Reproduction:**

```
m <- matrix(0, 2, 2)
m[1, 2] <- m[2, 1] <- 2     # two parallel edges
m[2, 2] <- 1                # a loop
cat("degree:", sna::degree(m, gmode = "graph", cmode = "indegree"), "\n")
cat("with diag = TRUE:", sna::degree(m, gmode = "graph", cmode = "indegree", diag = TRUE), "\n")
```

Prints (environment `r`):

```
degree: 2 2
with diag = TRUE: 2 3
```

**Notes:** Applies to in-degree, out-degree and density. The cells are added up, so parallel edges count where the matrix holds their number. Until 25 December 2026 this finding also said that parallel edges collapse; that was the 0/1 matrix it had been given, not sna.

## F043 Closeness centralization of a directed network is divided by the maximum over directed networks {#f043}

Tool: [sna](tools/sna.html) 2.8. Kind: convention. Status: reproduced.

Last tested: 2.8, 2026-12-25.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** sna::closeness(m, gmode = "digraph", tmaxdev = TRUE) is 2.25 for 4 nodes, and 1.2 with gmode = "graph"

**Expected:** 1.2 = (n - 1)(n - 2) / (2 n - 3) in both cases by the constant UCINET documents

**Reproduction:**

```
star <- matrix(0, 4, 4)
star[1, 2:4] <- star[2:4, 1] <- 1
cat("digraph:", sna::closeness(star, gmode = "digraph", tmaxdev = TRUE), "\n")
cat("graph:", sna::closeness(star, gmode = "graph", tmaxdev = TRUE), "\n")
```

Prints (environment `r`):

```
digraph: 2.25
graph: 1.2
```

**Notes:** On undirected networks the two agree. The entry centralization\_closeness\_sna divides by the largest value a digraph has, n - 1 (the out-star), which is neither.

References: [freeman1978centrality](references.html#freeman1978centrality)

## F044 Reciprocity by correlation is 0 on two nodes with one arc {#f044}

Tool: [sna](tools/sna.html) 2.8. Kind: convention. Status: reproduced.

Last tested: 2.8, 2026-12-25.

**Entry:** [Reciprocity](measures/descriptive-statistics/reciprocity.html#reciprocity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (undefined values): On a network of two nodes and one arc the two directions are perfectly anticorrelated, so the correlation is -1; sna reports 0. [Full reason](measures/descriptive-statistics/reciprocity.html#why-reciprocity-sna).

**Observed:** 0 for the single arc 1 -&gt; 2 on two nodes, and 1 on a network without arcs

**Expected:** -1: the correlation of the entries (1, 0) with the reversed entries (0, 1)

**Reproduction:**

```
one <- matrix(c(0, 0, 1, 0), 2, 2)     # the single arc 1 -> 2
cat("one arc:", sna::grecip(one, measure = "correlation"), "\n")
cat("no arc:", sna::grecip(matrix(0, 2, 2), measure = "correlation"), "\n")
```

Prints (environment `r`):

```
one arc: 0
no arc: 1
```

**Notes:** grecip(m, measure = "correlation"); on three nodes and one arc it is -0.2, which is the correlation.

## F045 Normalized betweenness divides by (n-1)(n-2) in undirected graphs {#f045}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization): JGraphT divides undirected betweenness by (n-1)(n-2) rather than (n-1)(n-2)/2, so its normalized value is exactly half the reference value. [Full reason](measures/centrality/betweenness.html#why-betweenness-jgrapht).

**Observed:** exactly half the standard value on undirected graphs of three nodes or more (raw betweenness agrees)

**Expected:** raw / ((n-1)(n-2)/2)

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.scoring.BetweennessCentrality;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        Graph<Integer, DefaultEdge> star = graph(new SimpleGraph<>(DefaultEdge.class), 4, new int[][] {{0, 1}, {0, 2}, {0, 3}});
        System.out.println("centre of a star of 4 nodes: " + new BetweennessCentrality<>(star).getVertexScore(0));
        System.out.println("normalized: " + new BetweennessCentrality<>(star, true).getVertexScore(0));
    }
}
```

Prints (environment `jgrapht`):

```
centre of a star of 4 nodes: 3.0
normalized: 0.5
```

**Notes:** The path of 4 nodes: 0, 1/3, 1/3, 0 normalized for 0, 2, 2, 0 raw, where the standard value is 2/3. Directed graphs agree.

References: [brandes2001faster](references.html#brandes2001faster)

## F046 relative\_betweenness\_centrality is twice the standard value on directed graphs {#f046}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: convention. Status: reproduced.

Last tested: 1.92.0, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: brandes\_betweenness\_centrality with a length of 0 depends on which end of the edge is settled first (F451). [Full reason](measures/centrality/betweenness.html#why-betweenness-boost).

**Observed:** ratio 2 on directed graphs of three nodes or more (undirected agrees); 0/0 = NaN below 3 nodes

**Expected:** standard value; 0 below 3 nodes in NetworkX

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/betweenness_centrality.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, directedS> G;

int main() {
  G g(3);                              // 0 -> 1 -> 2: node 1 lies on the one path of (n - 1)(n - 2) = 2 pairs
  add_edge(0, 1, g);
  add_edge(1, 2, g);
  std::vector<double> b(3);
  auto map = make_iterator_property_map(b.begin(), get(vertex_index, g));
  brandes_betweenness_centrality(g, centrality_map(map));
  std::cout << "node 1: " << b[1];
  relative_betweenness_centrality(g, map);
  std::cout << ", relative " << b[1] << "\n";
}
```

Prints (environment `boost`):

```
node 1: 1, relative 1
```

**Notes:** Entry betweenness\_normalized: ratio 2 at every node of cycle7\_dir, gnp\_dir\_sparse and the other directed fixtures. The factor is 2 / ((n - 1)(n - 2)) on directed graphs too, where (n - 1)(n - 2) ordered pairs are counted.

References: [brandes2001faster](references.html#brandes2001faster)

## F047 Closeness is 0 for a node that cannot reach every other node {#f047}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (unreachable nodes): JGraphT gives 0 to a node that does not reach every other node, and infinity to the only node of a one-node network. [Full reason](measures/centrality/closeness.html#why-closeness-jgrapht).

**Observed:** 0 for every node of a network that is not connected. The single node of a one-node network has NaN, and Infinity when not normalized.

**Expected:** reachable-only sum

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.scoring.ClosenessCentrality;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        Graph<Integer, DefaultEdge> g = graph(new SimpleGraph<>(DefaultEdge.class), 3, new int[][] {{0, 1}});
        System.out.println("0 - 1 and a node alone: " + new ClosenessCentrality<>(g).getScores());
        Graph<Integer, DefaultEdge> one = graph(new SimpleGraph<>(DefaultEdge.class), 1, new int[][] {});
        System.out.println("one node: " + new ClosenessCentrality<>(one).getVertexScore(0) + ", not normalized " + new ClosenessCentrality<>(one, false, false).getVertexScore(0));
    }
}
```

Prints (environment `jgrapht`):

```
0 - 1 and a node alone: {0=0.0, 1=0.0, 2=0.0}
one node: NaN, not normalized Infinity
```

**Notes:** Arcs 0 -&gt; 1, 1 -&gt; 2: 2/3, 0, 0. A graph of one node gives NaN with the default settings.

References: [freeman1978centrality](references.html#freeman1978centrality)

## F048 Closeness is 1 / sum of distances, with DBL\_MAX for an unreachable pair {#f048}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: convention. Status: reproduced.

Last tested: 1.92.0, 2026-12-25.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (unreachable nodes): Boost's closeness is 1 / (sum of distances), with a huge number standing for a missing path, so a node that cannot reach every other node gets practically 0, and the only node of a one-node network infinity. [Full reason](measures/centrality/closeness.html#why-closeness-boost). Before comparing, our script takes a step (`closeness`): 1 over the largest double written as 0. Boost Graph Library itself returns 1 over the largest double, a number that is not quite 0, for a node that does not reach every other.

**Observed:** 1/3, 1/2, 1/3 on the path of 3 nodes. About 5.6e-309 for a node with one unreachable node, 0 with two; Infinity on one node.

**Expected:** normalized (n-1)/sum

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/closeness_centrality.hpp>
#include <boost/graph/exterior_property.hpp>
#include <boost/graph/floyd_warshall_shortest.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, undirectedS, no_property, property<edge_weight_t, double>> G;
typedef exterior_vertex_property<G, double> P;

void closeness(const char* what, const G& g) {
  P::matrix_type distances(num_vertices(g));
  P::matrix_map_type d(distances, g);
  floyd_warshall_all_pairs_shortest_paths(g, d);
  P::container_type c(num_vertices(g));
  P::map_type cm(c, g);
  all_closeness_centralities(g, d, cm);
  std::cout << what << ":";
  for (auto x : c) std::cout << " " << x;
  std::cout << "\n";
}

int main() {
  G path(3), apart(3), one(1);
  add_edge(0, 1, 1.0, path);
  add_edge(1, 2, 1.0, path);
  add_edge(0, 1, 1.0, apart);
  closeness("path of 3 nodes", path);
  closeness("0 - 1 and a node alone", apart);
  closeness("one node", one);
}
```

Prints (environment `boost`):

```
path of 3 nodes: 0.333333 0.5 0.333333
0 - 1 and a node alone: 5.56268e-309 5.56268e-309 0
one node: inf
```

**Notes:** Entry closeness: karate and path10 agree with 1 / sum of distances; on gnp\_dir\_sparse the sum overflows to infinity and the score is 0, on multi\_loops\_und it is 5.6e-309.

References: [freeman1978centrality](references.html#freeman1978centrality)

## F049 Eccentricity, radius and diameter follow edge direction and return Infinity when a node is unreachable {#f049}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Eccentricity](measures/paths-and-distances/eccentricity.html#eccentricity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction and unreachable nodes): JGraphT follows the direction of arcs and gives infinity to a node that cannot reach every other node; the reference value ignores direction here and takes the nodes that can be reached. [Full reason](measures/paths-and-distances/eccentricity.html#why-eccentricity-jgrapht).

**Observed:** Eccentricities 2, Infinity, Infinity on 0 -&gt; 1 -&gt; 2; diameter Infinity, radius 2.

**Expected:** longest finite shortest path

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.shortestpath.GraphMeasurer;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        Graph<Integer, DefaultEdge> g = graph(new SimpleDirectedGraph<>(DefaultEdge.class), 3, new int[][] {{0, 1}, {1, 2}});
        GraphMeasurer<Integer, DefaultEdge> m = new GraphMeasurer<>(g);
        System.out.println("eccentricities on 0 -> 1 -> 2: " + new TreeMap<>(m.getVertexEccentricityMap()));
        System.out.println("diameter " + m.getDiameter() + ", radius " + m.getRadius());
    }
}
```

Prints (environment `jgrapht`):

```
eccentricities on 0 -> 1 -> 2: {0=2.0, 1=Infinity, 2=Infinity}
diameter Infinity, radius 2.0
```

**Notes:** Arcs 0 -&gt; 1, 1 -&gt; 2: eccentricities 2, infinity, infinity, radius 2, diameter infinity.

## F050 Eccentricity, radius and diameter return DBL\_MAX when a node is unreachable {#f050}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: convention. Status: reproduced.

Last tested: 1.92.0, 2026-12-25.

**Entry:** [Eccentricity](measures/paths-and-distances/eccentricity.html#eccentricity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction and unreachable nodes): Boost follows the direction of arcs and gives infinity (the largest double) to a node that cannot reach every other node; the reference value ignores direction here and takes the nodes that can be reached. [Full reason](measures/paths-and-distances/eccentricity.html#why-eccentricity-boost). Before comparing, our script takes a step (`eccentricity`, `eccentricity_out`): the largest double written as infinity. Boost Graph Library itself returns the largest double (about 1.8e308) where no path joins some pair.

**Observed:** DBL\_MAX

**Expected:** longest finite shortest path

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/eccentricity.hpp>
#include <boost/graph/exterior_property.hpp>
#include <boost/graph/floyd_warshall_shortest.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, undirectedS, no_property, property<edge_weight_t, double>> G;
typedef exterior_vertex_property<G, double> P;

int main() {
  G g(3);                              // 0 - 1 and a node alone
  add_edge(0, 1, 1.0, g);
  P::matrix_type distances(num_vertices(g));
  P::matrix_map_type d(distances, g);
  floyd_warshall_all_pairs_shortest_paths(g, d);
  P::container_type e(3);
  P::map_type em(e, g);
  auto rd = all_eccentricities(g, d, em);
  std::cout << "eccentricities: " << e[0] << " " << e[1] << " " << e[2] << "\nradius " << rd.first << ", diameter " << rd.second << "\n";
}
```

Prints (environment `boost`):

```
eccentricities: 1.79769e+308 1.79769e+308 1.79769e+308
radius 1.79769e+308, diameter 1.79769e+308
```

**Notes:** Entry eccentricity: infinity (from DBL\_MAX) at every node of gnp\_dir\_sparse, two\_triangles\_isolate and multi\_loops\_und; the distances agree on connected networks.

## F051 Local clustering counts ordered neighbour pairs on directed input, and a loop as a neighbour {#f051}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Clustering](measures/descriptive-statistics/local_clustering.html#clustering) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction, parallel edges and self-loops): On a directed network JGraphT counts ordered pairs of neighbours, where the reference value, like NetworkX and igraph, ignores direction, so its value is half as large unless every arc is returned. [Full reason](measures/descriptive-statistics/local_clustering.html#why-clustering-jgrapht).

**Observed:** 0.5 on a directed triangle. A loop at node 0 of a triangle with a pendant node gives 1.1667, 1.5, 0.5 in place of 1, 1, 1/3; a parallel edge changes nothing.

**Expected:** 1 at each node of a triangle whose directions are left out

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.scoring.ClusteringCoefficient;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        int[][] ring = {{0, 1}, {1, 2}, {2, 0}};
        System.out.println("undirected triangle: " + new ClusteringCoefficient<>(graph(new SimpleGraph<>(DefaultEdge.class), 3, ring)).getVertexScore(0));
        System.out.println("directed triangle: " + new ClusteringCoefficient<>(graph(new SimpleDirectedGraph<>(DefaultEdge.class), 3, ring)).getVertexScore(0));
        int[][] twice = {{0, 1}, {0, 1}, {1, 2}, {2, 0}, {2, 3}};
        int[][] loop = {{0, 0}, {0, 1}, {1, 2}, {2, 0}, {2, 3}};
        System.out.println("0 - 1 twice, 1 - 2, 2 - 0, 2 - 3: " + new ClusteringCoefficient<>(graph(new Pseudograph<>(DefaultEdge.class), 4, twice)).getScores());
        System.out.println("0 - 1 once and a loop at 0: " + new ClusteringCoefficient<>(graph(new Pseudograph<>(DefaultEdge.class), 4, loop)).getScores());
    }
}
```

Prints (environment `jgrapht`):

```
undirected triangle: 1.0
directed triangle: 0.5
0 - 1 twice, 1 - 2, 2 - 0, 2 - 3: {0=1.0, 1=1.0, 2=0.3333333333333333, 3=0.0}
0 - 1 once and a loop at 0: {0=1.1666666666666667, 1=1.5, 2=0.5, 3=0.0}
```

**Notes:** The directed triangle 0 -&gt; 1, 0 -&gt; 2, 1 -&gt; 2: 0.5 at every node. Undirected with a doubled edge and a loop: 1.5, 1.5, 1.1667, above 1.

References: [fagiolo2007clustering](references.html#fagiolo2007clustering)

## F052 Clustering counts loops and parallel edges as extra neighbours {#f052}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: convention. Status: reproduced.

Last tested: 1.92.0, 2026-12-25.

**Entry:** [Clustering](measures/descriptive-statistics/local_clustering.html#clustering) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges and self-loops): Boost's clustering coefficient counts parallel edges and self-loops as extra neighbours; the reference value counts each neighbour once. [Full reason](measures/descriptive-statistics/local_clustering.html#why-clustering-boost).

**Observed:** 2/3 at a node of a triangle once one of its edges is doubled.

**Expected:** simple-graph value

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/clustering_coefficient.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, undirectedS> G;

int main() {
  G g(3);
  add_edge(0, 1, g);
  add_edge(1, 2, g);
  add_edge(2, 0, g);
  std::cout << "triangle, node 0: " << clustering_coefficient(g, 0) << "\n";
  add_edge(0, 1, g);
  std::cout << "0 - 1 twice: " << clustering_coefficient(g, 0) << "\n";
}
```

Prints (environment `boost`):

```
triangle, node 0: 1
0 - 1 twice: 0.666667
```

**Notes:** Entry clustering\_zero: 0.5 for 1/3 and 0.2 for 1/3 at nodes 2 and 3 of multi\_loops\_und; simple networks agree.

References: [fagiolo2007clustering](references.html#fagiolo2007clustering)

## F053 Transitivity refuses directed input {#f053}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: limitation. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Transitivity](measures/descriptive-statistics/global_transitivity.html#transitivity) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: ClusteringCoefficient.getGlobalClusteringCoefficient changes when nodes without edges are added to a multigraph, and when the edges are given by equal objects in place of the nodes themselves (F172). [Full reason](measures/descriptive-statistics/global_transitivity.html#why-transitivity-jgrapht).

**Observed:** "Graph must be undirected"; NaN when there is no connected triple

**Expected:** Newman's ratio with directions left out, as other tools give

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.scoring.ClusteringCoefficient;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        Graph<Integer, DefaultEdge> edge = graph(new SimpleGraph<>(DefaultEdge.class), 2, new int[][] {{0, 1}});
        System.out.println("one edge: " + new ClusteringCoefficient<>(edge).getGlobalClusteringCoefficient());
        Graph<Integer, DefaultEdge> ring = graph(new SimpleDirectedGraph<>(DefaultEdge.class), 3, new int[][] {{0, 1}, {1, 2}, {2, 0}});
        try {
            System.out.println("directed triangle: " + new ClusteringCoefficient<>(ring).getGlobalClusteringCoefficient());
        } catch (IllegalArgumentException e) {
            System.out.println("directed triangle: " + e.getMessage());
        }
    }
}
```

Prints (environment `jgrapht`):

```
one edge: NaN
directed triangle: Graph must be undirected
```

**Notes:** getGlobalClusteringCoefficient throws IllegalArgumentException on a directed graph.

## F054 Coreness and clique finders refuse non-simple input {#f054}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: limitation. Status: reproduced.

Last tested: 1.5.2, 2026-12-25.

**Entry:** [Coreness](measures/cohesion-and-subgroups/k_core.html#coreness) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** "Graph must be simple"; coreness refuses directed input; the clique finder accepts directed input but does not return the maximal cliques of the underlying graph

**Expected:** cores and cliques of the simple graph, as other tools give

**Reproduction:**

```
import java.util.*;
import org.jgrapht.*;
import org.jgrapht.graph.*;
import org.jgrapht.alg.clique.BronKerboschCliqueFinder;
import org.jgrapht.alg.scoring.Coreness;

public class Repro {
    static <G extends Graph<Integer, DefaultEdge>> G graph(G g, int n, int[][] edges) {
        for (int i = 0; i < n; i++) g.addVertex(i);
        for (int[] e : edges) g.addEdge(e[0], e[1]);
        return g;
    }
    public static void main(String[] a) {
        int[][] twice = {{0, 1}, {0, 1}, {1, 2}, {2, 0}};
        int[][] ring = {{0, 1}, {1, 2}, {2, 0}};
        for (Graph<Integer, DefaultEdge> g : List.<Graph<Integer, DefaultEdge>>of(
                graph(new Pseudograph<>(DefaultEdge.class), 3, twice),
                graph(new SimpleDirectedGraph<>(DefaultEdge.class), 3, ring))) {
            String what = g.getType().isDirected() ? "directed triangle" : "triangle with an edge twice";
            try {
                System.out.println(what + ", core numbers: " + new Coreness<>(g).getScores());
            } catch (IllegalArgumentException e) {
                System.out.println(what + ", core numbers: " + e.getMessage());
            }
            try {
                List<Set<Integer>> found = new ArrayList<>();
                for (Set<Integer> c : new BronKerboschCliqueFinder<>(g)) found.add(new TreeSet<>(c));
                System.out.println(what + ", maximal cliques: " + found);
            } catch (IllegalArgumentException e) {
                System.out.println(what + ", maximal cliques: " + e.getMessage());
            }
        }
    }
}
```

Prints (environment `jgrapht`):

```
triangle with an edge twice, core numbers: Graph must be simple
triangle with an edge twice, maximal cliques: Graph must be simple
directed triangle, core numbers: Graph must be undirected
directed triangle, maximal cliques: [[0, 1], [1, 2]]
```

**Notes:** On the directed triangle 0 -&gt; 1, 0 -&gt; 2, 1 -&gt; 2 the clique finder lists \[0, 1, 2\], \[0, 2\], \[1, 2\] and \[2\].

## F055 Betweenness counts ordered pairs on undirected networks {#f055}

Tool: [BCT (Octave)](tools/bct.html) 2019-03-03. Kind: convention. Status: reproduced.

Last tested: 2019-03-03, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization, parallel edges and self-loops): BCT counts both orderings of a pair of nodes, so on an undirected network its value is exactly twice the reference value. [Full reason](measures/centrality/betweenness.html#why-betweenness-bct).

**Observed:** exactly twice the standard value

**Expected:** each unordered pair once

**Reproduction:**

```
addpath(genpath(getenv('BCT')));                  % the unpacked toolbox
A = zeros(4); A(1, 2) = A(2, 3) = A(3, 4) = 1; A = A + A';      % the undirected path 1 - 2 - 3 - 4
printf('betweenness_bin: %g %g %g %g\n', betweenness_bin(A));
printf('pairs with node 2 strictly between: 1 3 and 1 4\n');
```

Prints (environment `octave`):

```
betweenness_bin: 0 4 4 0
pairs with node 2 strictly between: 1 3 and 1 4
```

**Notes:** Entry betweenness: 0, 16, 28, 36 for 0, 8, 14, 18 on path10; directed fixtures agree.

References: [brandes2001faster](references.html#brandes2001faster)

## F056 clustering\_coef\_bd and transitivity\_bd are Fagiolo's directed coefficients {#f056}

Tool: [BCT (Octave)](tools/bct.html) 2019-03-03. Kind: convention. Status: reproduced.

Last tested: 2019-03-03, 2026-12-25.

**Entry:** [Clustering](measures/descriptive-statistics/local_clustering.html#clustering) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction): On directed networks BCT gives Fagiolo's directed coefficients, which weigh the kinds of directed triangles over the total degree; the reference value ignores the direction of ties among neighbours. [Full reason](measures/descriptive-statistics/local_clustering.html#why-clustering-bct).

**Observed:** values differ from the undirected-neighbourhood value on directed networks

**Expected:** the coefficient of the network with directions left out

**Reproduction:**

```
addpath(genpath(getenv('BCT')));                  % the unpacked toolbox
A = zeros(4); A(1, 2) = A(2, 3) = A(3, 1) = A(3, 4) = 1;        % the directed cycle 1 -> 2 -> 3 -> 1 and the arc 3 -> 4
U = double(A | A');                                 % the same links without their directions
printf('clustering_coef_bd: %.6f %.6f %.6f %.6f\n', clustering_coef_bd(A));
printf('clustering_coef_bu without directions: %.6f %.6f %.6f %.6f\n', clustering_coef_bu(U));
printf('transitivity_bd: %.6f\n', transitivity_bd(A));
printf('transitivity_bu without directions: %.6f\n', transitivity_bu(U));
```

Prints (environment `octave`):

```
clustering_coef_bd: 0.500000 0.500000 0.166667 0.000000
clustering_coef_bu without directions: 1.000000 1.000000 0.333333 0.000000
transitivity_bd: 0.300000
transitivity_bu without directions: 0.600000
```

**Notes:** Undirected simple networks agree.

References: [fagiolo2007clustering](references.html#fagiolo2007clustering)

## F057 charpath takes the longest finite distance; NaN for a node reaching nobody {#f057}

Tool: [BCT (Octave)](tools/bct.html) 2019-03-03. Kind: convention. Status: observed.

Last tested: 2019-03-03, 2026-12-18.

**Entry:** [Eccentricity](measures/paths-and-distances/eccentricity.html#eccentricity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction and unreachable nodes): BCT gives NaN to a node that reaches no other node. [Full reason](measures/paths-and-distances/eccentricity.html#why-eccentricity-bct).

**Observed:** NaN diameter for an edgeless network; radius ignores nodes reaching nobody

**Expected:** the largest finite distance, 0 without edges

**No program shows it:** charpath calls nanmax, which belongs to the Statistics Toolbox of MATLAB and is missing in the Octave that runs the programs here.

**Notes:** Entries eccentricity, radius and diameter: an isolated node has no finite distance, and the largest of an empty list is NaN.

## F058 Degree assortativity of a directed network is not the correlation its help names {#f058}

Tool: [BCT (Octave)](tools/bct.html) 2019-03-03. Kind: defect. Status: reproduced.

**You are affected if** you use assortativity\_bin on a directed network (flag 1 to 4).

Last tested: 2019-03-03, 2026-12-18.

**Entry:** [Assortativity degree](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Degree assortativity of a directed network is not the correlation its help names (F058). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_degree-bct).

**Observed:** 0.025156 on the directed network of the program, 20 nodes and 53 links.

**Expected:** 0.049004, the "out-degree/in-degree correlation" of the help text: the Pearson correlation, over the links, of the out-degree at the source with the in-degree at the target (Newman 2003).

**Reproduction:**

```
addpath(genpath(getenv('BCT')));                  % the unpacked toolbox
links = [1 2; 1 13; 1 14; 2 12; 2 16; 2 18; 3 10; 3 17; 4 1; ...
         4 3; 4 7; 5 7; 5 9; 5 14; 5 18; 6 7; 6 14; 7 10; ...
         8 4; 8 13; 8 17; 9 3; 9 5; 9 7; 9 11; 9 13; 10 6; ...
         10 11; 10 12; 10 14; 11 2; 11 4; 11 6; 11 18; 12 1; 12 2; ...
         12 19; 13 5; 13 16; 14 9; 15 9; 16 1; 16 2; 16 20; 17 5; ...
         17 11; 17 14; 18 2; 18 7; 18 9; 19 13; 20 18; 20 19];
A = accumarray(links, 1, [20 20]);
out = sum(A, 2); into = sum(A, 1)';
printf('%.6f\n', assortativity_bin(A, 1));
r = corrcoef(out(links(:, 1)), into(links(:, 2)));
printf('correlation of out-degree at the source and in-degree at the target %.6f\n', r(1, end));
```

Prints (environment `octave`):

```
0.025156
correlation of out-degree at the source and in-degree at the target 0.049004
```

**Notes:** The toolbox puts out-degree and in-degree into Newman's formula for undirected networks (2002, eq. 4), whose means and variances run over both ends together; the directed coefficient has a mean and a variance for each end. That formula gives the toolbox's value to the last digit on all nine directed networks compared. On an input-output network of 71 sectors the toolbox gives -0.360 for -0.152. Undirected networks (flag 0) are right. For a regular network the value is NaN, 0 / 0 by definition, which is no fault. The Python port bctpy has the same formula (F401).

References: [newman2002assortative](references.html#newman2002assortative)

## F059 Degree, coreness and local efficiency count a cell once, whatever its value {#f059}

Tool: [BCT (Octave)](tools/bct.html) 2019-03-03. Kind: convention. Status: reproduced.

Last tested: 2019-03-03, 2026-12-25.

**Entry:** [Degree](measures/centrality/degree.html#degree) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges and self-loops): BCT works on a binary matrix, which holds one tie per pair and no self-loops; the reference value counts every edge, parallel edges and loops included. [Full reason](measures/centrality/degree.html#why-degree-bct).

**Observed:** A connection of value 2 counts as one link, so parallel edges count once whether the matrix holds 1 or their number; the diagonal is not to hold loops.

**Expected:** each parallel edge and loop counted

**Reproduction:**

```
addpath(genpath(getenv('BCT')));                  % the unpacked toolbox
A = ones(4) - eye(4); A(1, 2) = A(2, 1) = 2;        % four nodes, all linked, nodes 1 and 2 by two parallel edges
printf('degrees_und: %g %g %g %g\n', degrees_und(A));
printf('sums of the rows: %g %g %g %g\n', sum(A));
printf('kcoreness_centrality_bu: %g %g %g %g\n', kcoreness_centrality_bu(A));
```

Prints (environment `octave`):

```
degrees_und: 3 3 3 3
sums of the rows: 4 4 3 3
kcoreness_centrality_bu: 3 3 3 3
```

**Notes:** The help text of degrees\_und says that weight information is discarded; the coreness and the local efficiency compared are those of binary matrices.

## F060 Undirected betweenness scores both orderings of a pair {#f060}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: convention. Status: reproduced.

Last tested: 11.3, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`betweenness`, `betweenness_weighted`): halved on undirected networks. NetworKit itself returns each unordered pair of ends counted twice: twice the reference value on undirected networks.

**Observed:** twice the standard value

**Expected:** each unordered pair once

**Reproduction:**

```
import networkit as nk
g = nk.Graph(3)
g.addEdge(0, 1)
g.addEdge(1, 2)
b = nk.centrality.Betweenness(g)
b.run()
print("the path of 3 nodes:", b.scores())
```

Prints (environment `networkit`):

```
the path of 3 nodes: [0.0, 2.0, 0.0]
```

**Notes:** The path of 3 nodes gives 0, 2, 0, and 0, 1, 0 with normalized = True, which is the standard value. The entry halves the raw scores.

References: [brandes2001faster](references.html#brandes2001faster)

## F061 Closeness ignores normalized = False {#f061}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you call closeness with normalized=False.

Last tested: 11.3, 2026-12-24.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Closeness ignores normalized = False (F061). [Full reason](measures/centrality/closeness.html#why-closeness-networkit). Before comparing, our script takes a step (`closeness`): divided by n - 1. NetworKit itself returns the normalized value, n - 1 times the reference value, also when it is asked not to normalize.

**Observed:** 0.666667, 1, 0.666667 on the path of 3 nodes with either value of the argument; 1 at every node of the complete graph of 6.

**Expected:** 1/3, 1/2, 1/3 with normalized = False, one over the sum of the distances: "If the Closeness scores should not be normalized, set normalized to False" (its documentation).

**Reproduction:**

```
import networkit as nk
G = nk.Graph(3)                                     # the path 0 - 1 - 2
G.addEdge(0, 1)
G.addEdge(1, 2)
for normalized in (True, False):
    c = nk.centrality.Closeness(G, normalized, nk.centrality.ClosenessVariant.STANDARD).run()
    print(normalized, [round(x, 6) for x in c.scores()])
```

Prints (environment `networkit`):

```
True [0.666667, 1.0, 0.666667]
False [0.666667, 1.0, 0.666667]
```

**Notes:** The argument has no effect: the values with True are right.

References: [freeman1978centrality](references.html#freeman1978centrality)

## F063 Katz scores do not solve Katz's equation: each link passes on alpha more than it should {#f063}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use NetworKit's Katz scores on a graph whose nodes do not all have the same degree.

Last tested: 11.3, 2026-12-24.

**Entry:** [Katz](measures/centrality/katz_centrality.html#katz) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Katz scores do not solve Katz's equation: each link passes on alpha more than it should (F063). [Full reason](measures/centrality/katz_centrality.html#why-katz-networkit).

**Observed:** With alpha 0.1 and beta 1 on the path of 3 nodes the middle node has 1.163934 times the score of an end.

**Expected:** 1.090909 (12/11), the solution of x = alpha A x + beta up to any scaling.

**Reproduction:**

```
import networkit as nk
import numpy as np
G = nk.Graph(3)                       # the path 0 - 1 - 2
G.addEdge(0, 1)
G.addEdge(1, 2)
x = nk.centrality.KatzCentrality(G, 0.1, 1.0, 1e-14).run().scores()
A = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
y = np.linalg.solve(np.eye(3) - 0.1 * A, np.ones(3))
print("Katz, middle over end: %.6f, by the definition %.6f" % (x[1] / x[0], y[1] / y[0]))
```

Prints (environment `networkit`):

```
Katz, middle over end: 1.163934, by the definition 1.090909
```

**Notes:** NetworKit iterates x &lt;- alpha A^T (x + 1) + beta from x = 0, so it ends at the solution of x = alpha A^T x + beta + alpha s with s the in-strengths. In the sweep that formula, brought to length 1, equals its scores within 1e-9 on all 400 random weighted graphs, and Katz's scores differ on 391 of them. The ratio of two scores changes with beta (1.478 for beta 0.1), which Katz's cannot. The documentation names alpha a damping and beta a constant added to each node and gives no equation, so the comparison is with Katz (1953) and the form every other tool computes. The scores were up to 42 percent off on real networks. Regular graphs hide it: there both vectors are constant.

**Sweep:** the counts over many graphs come from [`F063.py`](data/sweeps/F063.py) (environment `networkit`), which prints:

```
random weighted graphs of 2 to 30 nodes: 400
scores that differ from Katz's by more than 1e-6: 391
scores that differ from the rule's by more than 1e-9: 0
```

References: [katz1953new](references.html#katz1953new)

## F064 Eigenvector power iteration alternates on bipartite graphs and returns one of the two vectors {#f064}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use EigenvectorCentrality on a bipartite graph, a tree or a two-mode network for example.

Last tested: 11.3, 2026-12-25.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Eigenvector power iteration alternates on bipartite graphs and returns one of the two vectors (F064). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-networkit). Before comparing, our script takes a step (`eigenvector`, `eigenvector_weighted`): divided by its largest entry; turned to a positive sum. NetworKit itself returns a vector of another length: the definition leaves the length free; a vector of either sign: the definition leaves the sign free.

**Observed:** 0.408248, 0.816497, 0.408248 on the path of 3 nodes, for any tolerance.

**Expected:** 0.5, 0.707107, 0.5, the leading eigenvector of the path; or an error that the iteration did not converge.

**Reproduction:**

```
import networkit as nk
G = nk.Graph(3)
G.addEdge(0, 1)
G.addEdge(1, 2)
for tol in (1e-6, 1e-14):
    x = nk.centrality.EigenvectorCentrality(G, tol).run().scores()
    print("path: %.6f %.6f %.6f, eigenvector 0.500000 0.707107 0.500000" % tuple(x))
```

Prints (environment `networkit`):

```
path: 0.408248 0.816497 0.408248, eigenvector 0.500000 0.707107 0.500000
path: 0.408248 0.816497 0.408248, eigenvector 0.500000 0.707107 0.500000
```

**Notes:** On a bipartite graph the adjacency matrix has the eigenvalues r and -r, and an iteration x &lt;- A x swings between two vectors. The function returns the vector it is at, without a sign. The same stopping rule, which looks at the lengths of the iterates alone, leaves the answer to rounding where they creep: on a complete network of 9 nodes with weights from 3e-6 to 8e5 version 11.3 gives 0.6145 at one node with one thread and 0.9765 with two, where the eigenvector has 0.7782.

References: [bonacich1987power](references.html#bonacich1987power)

## F065 Core numbers of a directed graph ignore directions, and a loop adds 1 to a degree {#f065}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: convention. Status: reproduced.

Last tested: 11.3, 2026-12-25.

**Entry:** [Degree](measures/centrality/degree.html#degree) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** CoreDecomposition gives 2, 2, 2, 1 on the directed triangle with a pendant arc; a node with a loop and a double edge has degree 3.

**Expected:** the source leaves the reading open; igraph counts a loop twice

**Reproduction:**

```
import networkit as nk
g = nk.Graph(4, directed=True)
for a, b in [(0, 1), (1, 2), (2, 0), (0, 3)]:
    g.addEdge(a, b)
c = nk.centrality.CoreDecomposition(g)
c.run()
print("core numbers:", c.scores())
h = nk.Graph(2)
for a, b in [(0, 0), (0, 1), (0, 1)]:
    h.addEdge(a, b)
print("degree of a node with a loop and a double edge:", h.degree(0))
```

Prints (environment `networkit`):

```
core numbers: [2.0, 2.0, 2.0, 1.0]
degree of a node with a loop and a double edge: 3
```

**Notes:** Entries coreness and degree compare it with these readings.

## F068 PageRank of an undirected graph with isolated nodes does not sum to 1, with or without distributeSinks {#f068}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: convention. Status: reproduced.

Last tested: 11.3, 2026-12-24.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): NetworKit's distributeSinks acts on directed graphs only. [Full reason](measures/centrality/pagerank.html#why-pagerank-networkit).

**Observed:** 0.25, 0.25, 0.0375, 0.0375, sum 0.575, on an edge and two isolated nodes, with or without distributeSinks.

**Expected:** 0.434783, 0.434783, 0.065217, 0.065217, sum 1, where the rank of an isolated node is spread over all nodes, as NetworKit does on the same graph with directed arcs and distributeSinks.

**Reproduction:**

```
import networkit as nk
for directed in (False, True):
    G = nk.Graph(4, directed=directed)              # one edge, both ways, and two isolated nodes
    G.addEdge(0, 1)
    if directed:
        G.addEdge(1, 0)
    pr = nk.centrality.PageRank(G, 0.85, 1e-12, distributeSinks=nk.centrality.SinkHandling.DistributeSinks)
    x = pr.run().scores()
    print("directed" if directed else "undirected", [round(v, 6) for v in x], "sum", round(sum(x), 6))
```

Prints (environment `networkit`):

```
undirected [0.25, 0.25, 0.0375, 0.0375] sum 0.575
directed [0.434783, 0.434783, 0.065217, 0.065217] sum 1.0
```

**Notes:** The class documentation says that sink-node handling "was added for directed graphs" and is off by default, "since it is an addition to the original definition". So the loss of rank is documented, for undirected graphs whatever the argument; the argument is ignored there without a word. Without isolated nodes the scores sum to 1.

## F069 weightedDegree counts out-links only {#f069}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: convention. Status: reproduced.

Last tested: 11.3, 2026-12-25.

**Entry:** [Strength](measures/centrality/strength.html#strength) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** 2, 0, 3 on the arcs 0 -&gt; 1 (2) and 2 -&gt; 1 (3), where weightedDegreeIn gives 0, 5, 0.

**Expected:** in plus out where a tool's strength of a directed graph is the total

**Reproduction:**

```
import networkit as nk
g = nk.Graph(3, weighted=True, directed=True)
g.addEdge(0, 1, 2)
g.addEdge(2, 1, 3)
print("weightedDegree:", [g.weightedDegree(v) for v in range(3)])
print("weightedDegreeIn:", [g.weightedDegreeIn(v) for v in range(3)])
```

Prints (environment `networkit`):

```
weightedDegree: [2.0, 0.0, 3.0]
weightedDegreeIn: [0.0, 5.0, 0.0]
```

**Notes:** A node without links has 0.

## F070 A network object holds each tie once and no loops {#f070}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: convention. Status: reproduced.

Last tested: 4.12.0, 2026-12-25.

**Entry:** [Density](measures/descriptive-statistics/density.html#density) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges and self-loops): A network object of statnet holds each tie once and no self-loops, so its edge count is lower than the reference value's where there are parallel edges or loops. [Full reason](measures/descriptive-statistics/density.html#why-density-ergm).

**Observed:** summary(nw ~ edges) is 2 for a network object made from the ties 1-2, 1-2 and 2-3.

**Expected:** 3 where parallel edges are counted.

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
nw <- network(cbind(c(1, 1, 2), c(2, 2, 3)), matrix.type = "edgelist", directed = FALSE)      # 1 - 2 twice
cat("ties:", summary(nw ~ edges), " density:", summary(nw ~ density), "\n")
```

Prints (environment `r`):

```
ties: 2  density: 0.6666667
```

**Notes:** The density is then 2/3 of the 3 pairs and not a multigraph's.

## F071 Parallel edges are not representable {#f071}

Tool: [nauty](tools/nauty.html) 2.8.8 (pynauty 2.8.8.1). Kind: limitation. Status: reproduced.

Last tested: 2.8.8 (pynauty 2.8.8.1), 2026-12-25.

**Entry:** [Vf2pp](measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** Graph(2, adjacency\_dict={0: \[1, 1\]}) keeps the neighbour 1 once, and its automorphism group is that of the single edge.

**Expected:** isomorphisms that keep the number of parallel edges

**Reproduction:**

```
from pynauty import Graph, autgrp
once = Graph(2, adjacency_dict={0: [1]})
twice = Graph(2, adjacency_dict={0: [1, 1]})
print("neighbours kept for two parallel edges:", twice.adjacency_dict)
print("same group:", autgrp(once)[1] == autgrp(twice)[1])
```

Prints (environment `pynauty`):

```
neighbours kept for two parallel edges: {0: [1]}
same group: True
```

**Notes:** pynauty takes the set of neighbours of each node. The entries that need parallel edges subdivide each edge first.

## F072 The I-DAD normalized Laplacian normalizes by in-degrees on directed graphs {#f072}

Tool: [graspologic](tools/graspologic.html) 3.4.4. Kind: convention. Status: reproduced.

Last tested: 3.4.4, 2026-12-25.

**Entry:** [Laplacian matrix](measures/matrices-and-spectra/laplacian_matrix.html#gm_laplacian) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** a node without in-links gets 0 on the diagonal

**Expected:** out-degree normalization (NetworkX)

**Reproduction:**

```
import numpy as np
from graspologic.utils import to_laplacian
A = np.array([[0.0, 1.0], [0.0, 0.0]])          # the arc 0 -> 1: node 0 has no link in, node 1 no link out
print(to_laplacian(A, form="I-DAD"))
```

Prints (environment `graspologic`):

```
[[0. 0.]
 [0. 1.]]
```

**Notes:** Undirected agree.

## F074 assortativity\_nominal(normalized=False) raises SystemError {#f074}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you pass the argument normalized to assortativity\_nominal.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Assortativity nominal](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_nominal) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: assortativity\_nominal(normalized=False) raises SystemError (F074). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_nominal-pyigraph).

**Observed:** SystemError: More keyword list entries (4) than format specifiers (3), whenever the argument normalized is given.

**Expected:** -0.5, the modularity of the partition: "The unnormalized version is identical to modularity" (its documentation).

**Reproduction:**

```
import igraph as ig
g = ig.Graph([(0, 1), (1, 2), (2, 3)])
print(g.assortativity_nominal([0, 1, 0, 1]))
try:
    print(g.assortativity_nominal([0, 1, 0, 1], normalized=False))
except SystemError as e:
    print("SystemError:", e)
```

Prints (environment `pyigraph`):

```
-1.0
SystemError: More keyword list entries (4) than format specifiers (3)
```

**Notes:** The error comes from reading the arguments, so no input reaches the computation. The call without the argument works.

## F076 influenceR betweenness counts each undirected pair twice, and bridging halves the published value {#f076}

Tool: [influenceR](tools/influencer.html) 0.1.5. Kind: convention. Status: reproduced.

Last tested: 0.1.5, 2026-12-25.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** 0, 2, 0 for the betweenness of the path of 3 nodes. Bridging 0.25 at its nodes, where the mean loss of closeness is 0.5. Directed graphs are read as undirected by both.

**Expected:** 0, 1, 0; and Valente and Fujimoto's mean drop in the average inverse distance when a link of the node is removed, 0.5

**Reproduction:**

```
suppressPackageStartupMessages(library(igraph))
path <- make_graph(c(1, 2, 2, 3), directed = FALSE)
cat("betweenness:", influenceR::betweenness(path), "\n")
cat("bridging:", influenceR::bridging(path), "\n")
```

Prints (environment `r`):

```
betweenness: 0 2 0
bridging: 0.25 0.25 0.25
```

**Notes:** Twice the standard betweenness on random graphs too; now and then the result had another length than the number of nodes. Bridging was exactly half on the graphs worked out. Effective size agrees with Burt's formula on the random simple graphs tried. The difference in constraint is a defect: F243.

References: [brandes2001faster](references.html#brandes2001faster)

## F077 Flow closeness is normalized by n - 1; closeness vitality counts ordered pairs {#f077}

Tool: [centiserve](tools/centiserve.html) 1.0.0. Kind: convention. Status: reproduced.

Last tested: 1.0.0, 2026-12-25.

**Entry:** [Current flow closeness](measures/centrality/information_centrality.html#cx_current_flow_closeness) <a class="st st-t st-docs" href="method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet: the tool lists the measure, and its values have not been compared. [Full reason](measures/centrality/information_centrality.html#why-cx_current_flow_closeness-centiserve).

**Observed:** On a square with one diagonal: closeness.currentflow 1.714286, 1.333333, 1.714286, 1.333333 and closeness.vitality 6, 8, 6, 8.

**Expected:** 0.571429, 0.444444, 0.571429, 0.444444, the inverse of the summed current-flow distances (Brandes and Fleischer 2005), and 3, 4, 3, 4, the drop in the sum of distances over unordered pairs.

**Reproduction:**

```
library(igraph)
g <- make_graph(c(1, 2, 2, 3, 3, 4, 4, 1, 1, 3), directed = FALSE)      # a square with one diagonal
cat("current-flow closeness", centiserve::closeness.currentflow(g), "\n")
L <- diag(degree(g)) - as_adjacency_matrix(g, sparse = FALSE)
P <- solve(L + 1 / 4)
R <- outer(diag(P), diag(P), "+") - 2 * P
cat("1 / sum of resistances", 1 / rowSums(R), "\n")
cat("closeness vitality", centiserve::closeness.vitality(g), "\n")
W <- function(h) sum(distances(h)) / 2
cat("drop in the sum of distances", sapply(1:4, function(v) W(g) - W(delete_vertices(g, v))), "\n")
```

Prints (environment `r`):

```
current-flow closeness 1.714286 1.333333 1.714286 1.333333 
1 / sum of resistances 0.5714286 0.4444444 0.5714286 0.4444444 
closeness vitality 6 8 6 8 
drop in the sum of distances 3 4 3 4 
```

**Notes:** The factors are exactly n - 1 = 3, the usual normalization of closeness, and 2, both orderings of a pair.

## F078 Weighted distance and closeness are taken on weights divided by their mean {#f078}

Tool: [tnet](tools/tnet.html) 3.0.16. Kind: convention. Status: reproduced.

Last tested: 3.0.16, 2026-12-14.

**Entry:** [Distances](measures/paths-and-distances/geodesic_distances.html#distances) <a class="st st-t st-docs" href="method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet: the tool lists the measure, and its values have not been compared. [Full reason](measures/paths-and-distances/geodesic_distances.html#why-distances-tnet).

**Observed:** 1.5, 0.75, 2.25 on the path 1-2-3 with weights 2 and 4

**Expected:** 0.5, 0.25, 0.75 as sums of 1/w; tnet's are those times the mean weight, 3

**Reproduction:**

```
suppressPackageStartupMessages(library(tnet))
net <- cbind(i = c(1, 2, 2, 3), j = c(2, 1, 3, 2), w = c(2, 2, 4, 4))
d <- distance_w(net, directed = FALSE)
cat("tnet", d[1, 2], d[2, 3], d[1, 3], "\n")
cat("sums of 1 / w", 1 / 2, 1 / 4, 1 / 2 + 1 / 4, "times the mean weight", mean(net[, "w"]) * c(1 / 2, 1 / 4, 3 / 4), "\n")
```

Prints (environment `r`):

```
tnet 1.5 0.75 2.25 
sums of 1 / w 0.5 0.25 0.75 times the mean weight 1.5 0.75 2.25
```

**Notes:** Opsahl, Agneessens and Skvoretz (2010) define the distance by 1/w^alpha with no such factor. The factor is the same for every pair of one network, so ranks are unchanged.

## F079 depend\_sp and depend\_curflow count both orderings of an unordered pair {#f079}

Tool: [netrankr](tools/netrankr.html) 2.0.0. Kind: convention. Status: reproduced.

Last tested: 2.0.0, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`betweenness`): halved. netrankr itself returns the sum over ordered pairs: twice the reference value.

**Observed:** twice the standard value; parallel edges and loops dropped

**Expected:** each pair once

**Reproduction:**

```
suppressPackageStartupMessages({library(igraph); library(netrankr)})
path <- make_graph(c(1, 2, 2, 3), directed = FALSE)
cat("path of 3 nodes:", aggregate_positions(indirect_relations(path, type = "depend_sp"), type = "sum"), "\n")
```

Prints (environment `r`):

```
path of 3 nodes: 0 2 0
```

**Notes:** Entry betweenness: twice the reference on every undirected fixture without loops and parallel edges.

References: [brandes2001faster](references.html#brandes2001faster)

## F080 dist\_resist with invsum is the standard value divided by n {#f080}

Tool: [netrankr](tools/netrankr.html) 2.0.0. Kind: convention. Status: reproduced.

Last tested: 2.0.0, 2026-12-25.

**Entry:** [Information centrality](measures/centrality/information_centrality.html#information_centrality) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`information_centrality`): multiplied by n. netrankr itself returns 1 over the sum of the resistance distances, the reference value divided by n.

**Observed:** ratio n on all connected fixtures

**Expected:** Stephenson and Zelen's value

**Reproduction:**

```
suppressPackageStartupMessages({library(igraph); library(netrankr)})
path <- make_graph(c(1, 2, 2, 3), directed = FALSE)
cat("netrankr:", aggregate_positions(indirect_relations(path, type = "dist_resist"), type = "invsum"), "\n")
m <- matrix(0, 3, 3); m[1, 2] <- m[2, 1] <- m[2, 3] <- m[3, 2] <- 1
cat("sna:", sna::infocent(m, gmode = "graph"), "\n")
```

Prints (environment `r`):

```
netrankr: 0.3333333 0.5 0.3333333
sna: 1 1.5 1
```

**Notes:** Entry information\_centrality multiplies it by n.

## F081 A sum of distances to nodes that cannot be reached inverts to 0 {#f081}

Tool: [netrankr](tools/netrankr.html) 2.0.0. Kind: convention. Status: reproduced.

Last tested: 2.0.0, 2026-12-25.

**Entry:** [Closeness](measures/centrality/closeness.html#closeness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (unreachable nodes): netrankr gives 0 to a node that does not reach every other node, since the sum of distances is then infinite. [Full reason](measures/centrality/closeness.html#why-closeness-netrankr).

**Observed:** 0, 0, 0 for the edge 1 - 2 and a node alone.

**Expected:** 1, 1 and no value for the node alone (igraph, over the nodes reached)

**Reproduction:**

```
suppressPackageStartupMessages({library(igraph); library(netrankr)})
g <- make_graph(c(1, 2), n = 3, directed = FALSE)     # node 3 reaches nobody
cat("closeness:", aggregate_positions(indirect_relations(g, type = "dist_sp"), type = "invsum"), "\n")
```

Prints (environment `r`):

```
closeness: 0 0 0
```

**Notes:** Entry closeness. An infinite distance is kept in the sum, so a node that does not reach every other node gets 0, an isolated node too.

References: [freeman1978centrality](references.html#freeman1978centrality)

## F082 Effective size counts outgoing ties only {#f082}

Tool: [manynet](tools/manynet.html) 2.5.0 (netrics 1.2.0). Kind: convention. Status: reproduced.

Last tested: 2.5.0 (netrics 1.2.0), 2026-12-14.

**Entry:** [Effective size](measures/roles-and-positions/effective_size.html#effective_size) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction): manynet takes a node's contacts from its outgoing ties only: its value is k - t / k for k contacts with t arcs among them. [Full reason](measures/roles-and-positions/effective_size.html#why-effective_size-manynet).

**Observed:** 1 at every node of a directed 4-cycle

**Expected:** 2: Burt's proportional tie strength adds both directions, so each node has two contacts that share no tie

**Reproduction:**

```
suppressPackageStartupMessages(library(igraph))
g <- make_ring(4, directed = TRUE)
A <- as.matrix(as_adjacency_matrix(g))
size <- function(A, i) { j <- which(A[i, ] > 0); length(j) - sum(A[j, j]) / length(j) }
cat("netrics", as.numeric(netrics::node_by_effsize(g)), "\n")
cat("outgoing ties only", sapply(1:4, size, A = A), "\n")
cat("both directions", sapply(1:4, size, A = pmax(A, t(A))), "\n")
h <- make_graph(c(1, 2, 1, 2, 1, 3, 2, 3))         # two ties to node 2, one to node 3, and 2 -> 3
z <- c(2, 1); d <- c(1, 0)
cat("two parallel ties, node 1:", sprintf("%.6f", as.numeric(netrics::node_by_effsize(h))[1]), sprintf("%.6f", 2 - sum(z^2 * d) / (sum(z) * max(z))), "\n")
```

Prints (environment `r`):

```
netrics 1 1 1 1 
outgoing ties only 1 1 1 1 
both directions 2 2 2 2
two parallel ties, node 1: 1.333333 1.333333
```

**Notes:** The value is k - t / k for k out-neighbors with t directed ties among them. With parallel ties, z\_j of them to contact j, it is k - sum\_j z\_j^2 d\_j / (sum\_q z\_q max\_q z\_q), d\_j the contacts that j has a tie to: a contact is weighed by the tie to it twice, where Burt's marginal strength is that of the tie between the two contacts. The formula gives every recorded value, self-loops and parallel edges included. The efficiency divides the same value by the node's total degree, in and out.

References: [burt1992structural](references.html#burt1992structural)

## F083 Hierarchy is taken over the contacts' own constraint, not over their shares of the node's constraint {#f083}

Tool: [manynet](tools/manynet.html) 2.5.0 (netrics 1.2.0). Kind: defect. Status: reproduced.

**You are affected if** you use node\_by\_hierarchy().

Last tested: 2.5.0 (netrics 1.2.0), 2026-12-14.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** 0.043611 at the first node of a triangle with a pendant node

**Expected:** 0.009938, Burt's Coleman-Theil index of the c\_ij of node i

**Reproduction:**

```
suppressPackageStartupMessages(library(igraph))
g <- make_graph(c(1, 2, 1, 3, 2, 3, 3, 4), directed = FALSE)     # a triangle and a pendant node
A <- as.matrix(as_adjacency_matrix(g))
P <- A / rowSums(A)
C <- (P + P %*% P)^2                              # C[i, j]: what contact j adds to the constraint of i
index <- function(x) { r <- x / mean(x); sum(r * log(r)) / (length(x) * log(length(x))) }
own <- rowSums(C * A)                             # each node's own constraint
j <- 1:3                                          # of the nodes with two contacts or more
cat("netrics", sprintf("%.6f", as.numeric(netrics::node_by_hierarchy(g))[j]), "\n")
cat("Burt, over C[i, j]", sprintf("%.6f", sapply(j, function(i) index(C[i, A[i, ] > 0]))), "\n")
cat("over the contacts' own constraint", sprintf("%.6f", sapply(j, function(i) index(own[A[i, ] > 0]))), "\n")
```

Prints (environment `r`):

```
netrics 0.043611 0.043611 0.000005 
Burt, over C[i, j] 0.009938 0.009938 0.052205 
over the contacts' own constraint 0.043611 0.043611 0.000005
```

**Notes:** Burt (1992) measures how far a node's constraint is concentrated in one contact, so the index runs over c\_ij, what contact j adds to the constraint of i. The tool's value is the same index over c\_j, the contacts' own totals. On the first node of Zachary's karate club it gives 0.0285 for 0.0875. Run as a black box.

References: [burt1992structural](references.html#burt1992structural)

## F084 Profiles keep the entries for the two nodes themselves on asymmetric matrices {#f084}

Tool: [blockmodeling](tools/blockmodeling.html) 1.1.8. Kind: convention. Status: reproduced.

Last tested: 1.1.8, 2026-12-25.

**Entry:** [Structural equivalence](measures/roles-and-positions/structural_equivalence.html#structural_equivalence) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction): On a network that is not symmetric blockmodeling also compares the entries of the two nodes themselves; the reference value, like sna, leaves them out. [Full reason](measures/roles-and-positions/structural_equivalence.html#why-structural_equivalence-blockmodeling).

**Observed:** some directed networks differ; the others agree

**Expected:** the two nodes' entries for each other compared as a pair, or left out

**Reproduction:**

```
n <- 7
ring <- matrix(0, n, n)
ring[cbind(1:n, c(2:n, 1))] <- 1     # the directed cycle 1 -> 2 -> ... -> 7 -> 1
d <- as.matrix(blockmodeling::sedist(ring, method = "euclidean"))
cat("nodes 1 and 2:", d[1, 2], "\n")
others <- 3:7
cat("over their ties with the five others:", sqrt(sum((ring[1, others] - ring[2, others])^2) + sum((ring[others, 1] - ring[others, 2])^2)), "\n")
```

Prints (environment `r`):

```
nodes 1 and 2: 2
over their ties with the five others: 1.414214
```

**Notes:** Entry structural\_equivalence\_euclidean: 2 for nodes 0 and 1 of the directed cycle of 7 nodes against sqrt(2). Symmetric matrices agree.

## F085 When every wave is symmetric the undirected model is simulated without a word {#f085}

Tool: [RSiena](tools/rsiena.html) 1.6.6. Kind: convention. Status: reproduced.

Last tested: 1.6.6, 2026-12-24.

**Entry:** [Saom sim mean](measures/statistical-fitting/saom_simulated_mean.html#saom_sim_mean) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** 5.05 arcs on average after one period from the complete 5-node digraph when the second wave is complete too, always an even number; 9.29 when the second wave lacks one arc

**Expected:** 9.288, the exact expectation of the directed model from the complete network (density -1, rate 3)

**Reproduction:**

```
suppressPackageStartupMessages(library(RSiena))
leaf <- function(x) if (is.matrix(x)) list(x) else if (is.list(x)) unlist(lapply(x, leaf), recursive = FALSE) else list()
siena <- function(first, second) {                # one period from `first`: density -1, rate 3, both fixed
  data <- sienaDataCreate(net <- sienaDependent(array(c(first, second), c(5, 5, 2)), allowOnly = FALSE))
  eff <- getEffects(data)
  rate <- eff$shortName == "Rate" & eff$type == "rate"
  density <- eff$shortName == "density" & eff$type == "eval"
  eff$initialValue[rate] <- 3
  eff$initialValue[density] <- -1
  eff$fix[rate | density] <- TRUE
  eff$include[eff$shortName == "recip" & eff$type == "eval"] <- FALSE
  invisible(capture.output(alg <- sienaAlgorithmCreate(projname = NULL, useStdInits = FALSE, cond = FALSE, nsub = 0, n3 = 4000, simOnly = TRUE, seed = 1)))
  ans <- siena07(alg, data = data, effects = eff, returnDeps = TRUE, batch = TRUE, silent = TRUE)
  arcs <- vapply(leaf(ans$sims), nrow, 0)
  cat(eff$effectName[density], "| arcs always even:", all(arcs %% 2 == 0), "| mean within 0.2 of 9.288:", abs(mean(arcs) - 9.288) < 0.2, "\n")
}
complete <- 1 - diag(5)
less <- complete
less[1, 2] <- 0
siena(complete, complete)                         # both waves symmetric
siena(complete, less)                             # the same start, the second wave with one arc fewer
```

Prints (environment `r`):

```
degree (density) | arcs always even: TRUE | mean within 0.2 of 9.288: FALSE 
outdegree (density) | arcs always even: FALSE | mean within 0.2 of 9.288: TRUE
```

**Notes:** The second wave does not enter a simulation with fixed parameters, so the two calls differ only in the model RSiena chooses: the effects object names "degree (density)" for the first and "outdegree (density)" for the second. The empty network behaves the same (3.76 against 3.27). With one arc of the second wave flipped, as the oracle now asks, RSiena gives 9.285, 3.287 and 2498.59 on complete5\_dir, empty and real\_small\_state\_migration against 9.288, 3.269 and 2498.43 exactly (hosted run 51555437060).

## F086 Katz centrality leaves out nodes without in-links, and the scores of the others are too small {#f086}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: defect. Status: reproduced.

**You are affected if** you use the graphblas backend for Katz centrality on a directed graph in which some node has no in-link.

Last tested: 2023.10.0, 2026-12-25.

**Entry:** [Katz](measures/centrality/katz_centrality.html#katz) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Katz centrality leaves out nodes without in-links, and the scores of the others are too small (F086). [Full reason](measures/centrality/katz_centrality.html#why-katz-graphblas).

**Observed:** An empty mapping for the arc 0 -&gt; 1. With 1 -&gt; 2 and 2 -&gt; 1 added: 1.1111 for nodes 1 and 2, and nothing for node 0.

**Expected:** 1 and 1.1 for the one arc; 1, 1.2121 and 1.1212 for the three. x = alpha A^T x + beta gives every node at least beta, and NetworkX returns every node.

**Reproduction:**

```
import networkx as nx
for arcs in ([(0, 1)], [(0, 1), (1, 2), (2, 1)]):
    G = nx.DiGraph(arcs)
    for backend in ('graphblas', None):
        x = nx.katz_centrality(G, alpha=0.1, beta=1.0, normalized=False, backend=backend)
        print(backend or 'networkx', {v: round(float(s), 6) for v, s in x.items()})
```

Prints (environment `graphblas`):

```
graphblas {}
networkx {0: 1.0, 1: 1.1}
graphblas {1: 1.111111, 2: 1.111111}
networkx {0: 1.0, 1: 1.212121, 2: 1.121212}
```

**Notes:** A node without in-links receives no entry in the matrix product, beta is added to the entries only, and what the node would pass on is lost. A graph without edges gives an empty mapping too. PageRank on such a graph is F240.

References: [katz1953new](references.html#katz1953new)

## F087 PageRank's default solver gives a node without out-links a larger restart weight instead of spreading its rank {#f087}

Tool: [scikit-network](tools/sknetwork.html) 0.33.5. Kind: defect. Status: reproduced.

**You are affected if** you use PageRank with the default solver (or 'bicgstab') on a graph with a node without out-links; the solver 'RH' is right.

Last tested: 0.33.5, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank's default solver gives a node without out-links a larger restart weight instead of spreading its rank (F087); PageRank with solver='diteration' loses rank at random where it runs on several threads (F402). [Full reason](measures/centrality/pagerank.html#why-pagerank-sknetwork).

**Observed:** 0.111918, 0.888082 for the arc 0 -&gt; 1 with damping 0.85 from the default solver 'piteration'; 'bicgstab' gives 0.117417, 0.882583. 'RH' of the same class gives the expected values.

**Expected:** 0.350877, 0.649123, the stationary distribution of the Google matrix, in which a node without out-links jumps to every node alike (Page et al. 1999; Langville and Meyer 2004)

**Reproduction:**

```
import numpy as np
from scipy import sparse
from sknetwork.ranking import PageRank
A = sparse.csr_matrix(np.array([[0.0, 1.0], [0.0, 0.0]]))     # one arc 0 -> 1; node 1 has no way out
for solver in ('piteration', 'bicgstab', 'RH'):
    x = PageRank(damping_factor=0.85, solver=solver, n_iter=100000, tol=1e-12).fit_predict(A)
    print(solver, "%.6f %.6f" % tuple(x))
G = 0.85 * np.array([[0, 1], [0.5, 0.5]]) + 0.15 / 2          # the Google matrix: node 1 jumps anywhere
print("Google matrix %.6f %.6f" % tuple(np.linalg.matrix_power(G, 1000)[0]))
```

Prints (environment `sknetwork`):

```
piteration 0.111918 0.888082
bicgstab 0.117417 0.882583
RH 0.350877 0.649123
Google matrix 0.350877 0.649123
```

**Notes:** The scores of the default solver are the stationary vector of d P^T + b 1^T with b\_i = (1 - d) y\_i at a node with out-links and b\_i = y\_i at one without; it agrees with the definition where every node has an out-link. 'diteration' treats such nodes rightly too, but has a fault of its own (F402).

## F088 Rank held by dangling vertices is not passed on {#f088}

Tool: [GAP Benchmark Suite](tools/gapbs.html) 941462c7c42e. Kind: convention. Status: observed.

Last tested: 941462c7c42e, day not recorded.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** Scores sum to less than 1 on graphs with vertices without out-links (0.85, 0.34 and 0.18 on three benchmark graphs).

**Expected:** scores summing to 1

**No program shows it:** The reproduction environments hold no build of the GAP Benchmark Suite; the rule follows from its published source.

**Notes:** The definition with the rank of those vertices dropped gives the scores bit for bit on one thread.

References: [beamer2015gap](references.html#beamer2015gap)

## F089 The BC verifier uses a float-epsilon tolerance against its own float accumulation {#f089}

Tool: [GAP Benchmark Suite](tools/gapbs.html) 941462c7c42e. Kind: limitation. Status: observed.

Last tested: 941462c7c42e, day not recorded.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** exact scores rounded to float fail verification on two Kronecker graphs

**Expected:** a tolerance that covers the rounding of the verifier's own sums

**No program shows it:** The reproduction environments hold no build of the GAP Benchmark Suite, and the two Kronecker graphs are too large to write out.

**Notes:** The verifier compares single-precision scores with sums it forms in single precision itself.

References: [beamer2015gap](references.html#beamer2015gap)

## F091 Distance-weighted reach has no value on a network without edges {#f091}

Tool: [keyplayer](tools/keyplayer.html) 1.0.4. Kind: limitation. Status: reproduced.

Last tested: 1.0.4, 2026-12-24.

**Entry:** [Best key player set by distance-weighted reach](measures/centrality/key_player_set.html#kpp_optimum-distance_reach) <a class="st st-t st-nj" href="method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. [Full reason](measures/centrality/key_player_set.html#why-kpp_optimum-distance_reach-keyplayer). Before comparing, our script takes a step (`kpp_distance_reach_optimum_k2`): the group's own nodes added and the sum divided by n. keyplayer itself returns the mean of 1/d over the nodes outside the group, without the group itself.

**Observed:** No number (0 / 0) for any set of nodes on a network without edges.

**Expected:** 0.4: (\|S\| + sum over the other nodes of 1/d(S, v)) / n = (2 + 0) / 5, since no other node is reachable

**Reproduction:**

```
library(keyplayer)
edgeless <- matrix(0, 5, 5)
x <- kpcent(edgeless, c(1, 2), type = "mreach.closeness", M = Inf, method = "min", binary = TRUE, cmode = "outdegree")
cat("keyplayer", as.numeric(x), "\n")
cat("by the formula", (2 + 0) / 5, "\n")             # the two nodes of the set; nobody else is reached
```

Prints (environment `r`):

```
keyplayer NaN 
by the formula 0.4
```

**Notes:** keyplayer divides by the largest inverse distance in the network, which is 0 without edges. On every network with an edge that was compared it agrees with the definition.

## F092 recencyContinue leaves the first time point out of the history when events are simultaneous {#f092}

Tool: [remstats / remify](tools/remstats.html) 4.1.0 (remify 4.1.0). Kind: defect. Status: reproduced.

**You are affected if** you use recencyContinue() on event data in which events share a time point.

Last tested: 4.1.0 (remify 4.1.0), 2026-12-24.

**Entry:** [Relational event statistics](measures/temporal-and-events/rem_statistic.html#rem_statistic) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: recencyContinue leaves the first time point out of the history when events are simultaneous (F092). [Full reason](measures/temporal-and-events/rem_statistic.html#why-rem_statistic-remstats). Before comparing, our script takes a step (`rem_inertia_decay`, `rem_receiver_in_decay`, `rem_sender_out_decay`, `rem_shared_out_decay`, `rem_shared_out_weighted_decay`, `rem_transitive_decay`): multiplied by (ln 2 / 5) 2^(-1/5). remstats / remify itself returns the statistic with weights that lack the factor of the published decay. Before comparing, our script takes a step (`rem_transitive_product_decay`): the matrix of recent events multiplied by (ln 2 / 5) 2^(-1/5) and then by itself. remstats / remify itself returns the matrix alone, with weights that lack this factor.

**Observed:** With two events at every time point, the events of the first time point are missing from the history: a dyad whose only event is at time 1 has recency 0 at time 2, where 1 / (1 + 2 - 1) = 1/2 is right, and is missing from every later sum.

**Expected:** The events of time 1 in the history of every later time point, as remstats itself keeps them for its counts (reciprocity, otp) with simultaneous events and for recencyContinue without them.

**Reproduction:**

```
suppressPackageStartupMessages(library(remstats))
recency <- function(time) {
  events <- data.frame(time = time, actor1 = c("a", "b", "c", "a", "b", "c"), actor2 = c("b", "c", "a", "c", "a", "b"))
  history <- remify::remify(edgelist = events, model = "tie", actors = c("a", "b", "c"), directed = TRUE, ordinal = TRUE)
  s <- remstats(history, tie_effects = ~ recencyContinue(), memory = "full")
  s[, , "recencyContinue"]                        # a row per time point after the first, a column per dyad
}
x <- recency(c(1, 1, 2, 2, 3, 3))                 # a -> b and b -> c at time 1
cat("events in pairs, at time 2:", x[1, ], "\n")
y <- recency(1:6)                                 # a -> b alone at time 1
cat("one event at a time, at time 2:", y[1, ], "\n")
```

Prints (environment `r`):

```
events in pairs, at time 2: 0 0 0 0 0 0 
one event at a time, at time 2: 0.5 0 0 0 0 0
```

**Notes:** The definition with only the events of time 1 removed gives the tool's values exactly on every event stream that was compared. Run as a black box.

References: [arena2026remstats](references.html#arena2026remstats), [butts2008relational](references.html#butts2008relational)

## F093 remstimate's ordinal likelihood gives simultaneous events one normalizing term per time point {#f093}

Tool: [remstats / remify](tools/remstats.html) remstimate 3.1.0 (remstats 4.1.0, remify 4.1.0). Kind: convention. Status: reproduced.

Last tested: remstimate 3.1.0 (remstats 4.1.0, remify 4.1.0), 2026-12-25.

**Entry:** [Relational event model fit](measures/temporal-and-events/rem_fit.html#rem_fit) <a class="st st-t st-nj" href="method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Not judged: it is documented to differ, and no other source can confirm its value. [Full reason](measures/temporal-and-events/rem_fit.html#why-rem_fit-remstats). Before comparing, our script takes a step (`rem_fit_decay`): divided by (ln 2 / 5) 2^(-1/5). remstats / remify itself returns coefficients for statistics whose weights lack the factor of the published decay.

**Observed:** With events in simultaneous pairs, remstimate(method = "MLE") on inertia, reciprocity and otp returns coefficients that are a stationary point of the likelihood whose time point m contributes sum over its events of eta\_e - log sum over the risk set of exp(eta): largest gradient component 0.014 or less on the fixtures where it converges (hosted run 48789087007; manifest entry rem\_fit\_ties), for example 1.185, 0.778, 1.616 on complete6 where the definition gives -0.488, -0.892, -0.012.

**Expected:** Breslow's handling of ties in the partial likelihood (Butts 2008's ordinal model with a shared risk set): each event of a time point contributes eta\_e - log sum exp(eta), so a time point of k events subtracts the log-sum k times; the direct evaluation of the definition maximizes this one.

**Reproduction:**

```
library(remstats)
ev <- data.frame(time = rep(1:9, each = 2),       # two events at every time point
                 actor1 = c(3, 3, 3, 5, 1, 4, 5, 1, 2, 4, 2, 4, 5, 2, 3, 5, 4, 2),
                 actor2 = c(4, 2, 2, 2, 5, 5, 3, 3, 5, 3, 1, 1, 4, 5, 5, 2, 2, 1))
reh <- remify::remify(ev, model = "tie", actors = 1:5, directed = TRUE, ordinal = TRUE)
x <- remstats(reh, tie_effects = ~ inertia() + reciprocity())
b <- coef(remstimate::remstimate(reh = reh, stats = x, method = "MLE"))
risk <- attr(x, "riskset")
gradient <- function(terms) {      # with this many normalizing terms for the two events of a time point
  g <- c(0, 0)
  for (m in 2:9) {                 # nothing has happened before the first
    at <- x[m - 1, , ]
    p <- exp(at %*% b)
    now <- ev[ev$time == m, ]
    i <- match(paste(now$actor1, now$actor2), paste(risk$sender, risk$receiver))
    g <- g + colSums(at[i, ]) - terms * colSums(at * c(p / sum(p)))
  }
  max(abs(g))
}
cat("coefficients:", sprintf("%.3f", b), "\n")
cat("one normalizing term for a time point: largest gradient component below 0.001:", gradient(1) < 0.001, "\n")
cat("one for every event:", sprintf("%.3f", gradient(2)), "\n")
```

Prints (environment `r`):

```
coefficients: 0.431 1.133
one normalizing term for a time point: largest gradient component below 0.001: TRUE
one for every event: 6.999
```

**Notes:** At remstimate's coefficients the gradient of the per-event likelihood has largest component 5.0 to 1108 on the same fixtures; the statistics themselves agree (rem\_reciprocity\_ties, rem\_transitive\_ties). With several events to one normalizer the expression is no probability and need not be bounded: on complete5\_dir, bea\_use71 and state\_migration it grows without end along equal weights on reciprocity and otp (by 24, 48,080 and 29,066 per unit, exact counts; scripts/answer\_bounds.py own\_slope), so no estimate exists there and the coefficients returned are an arbitrary last iterate; on complete5\_dir its logarithm at them is +156.9, where that of a probability is at most 0.

References: [butts2008relational](references.html#butts2008relational)

## F094 geodist counts shortest paths wrongly on valued networks {#f094}

Tool: [sna](tools/sna.html) 2.8. Kind: defect. Status: reproduced.

**You are affected if** you use geodist, betweenness or loadcent of sna with tie values (ignore.eval = FALSE).

Last tested: 2.8, 2026-12-24.

**Entry:** [Load](measures/centrality/load_centrality.html#cx_load) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: geodist counts shortest paths wrongly on valued networks (F094); loadcent on a digraph with a single arc leaves out its own endpoint credit, and can end R with a segmentation fault (F101). [Full reason](measures/centrality/load_centrality.html#why-cx_load-sna). Before comparing, our script takes a step (`cx_load_weighted_definition`): the credit for a node's own pairs subtracted. sna itself returns the load with the two ends of every pair counted too.

**Observed:** counts\[2, 3\] = 2 for the undirected valued 4-node network of the program, with gdist\[2, 3\] = 4. loadcent and betweenness with ignore.eval = FALSE take over the counts.

**Expected:** 1: the walks from node 2 to node 3 are 2-3 (5), 2-1-3 (5), 2-4-3 (6) and 2-1-4-3 (2 + 1 + 1 = 4), so one shortest path, of length 4.

**Reproduction:**

```
W <- matrix(0, 4, 4)
e <- rbind(c(1, 2, 2), c(1, 3, 3), c(1, 4, 1), c(2, 3, 5), c(2, 4, 5), c(3, 4, 1))
W[e[, 1:2]] <- e[, 3]
W[e[, 2:1]] <- e[, 3]
g <- sna::geodist(W, ignore.eval = FALSE)
cat("from 2 to 3: distance", g$gdist[2, 3], "over", g$counts[2, 3], "paths\n")
# the paths from 2 to 3 and their lengths: only 2-1-4-3 has length 4
cat(W[2, 3], W[2, 1] + W[1, 3], W[2, 4] + W[4, 3], W[2, 1] + W[1, 4] + W[4, 3], W[2, 4] + W[4, 1] + W[1, 3], "\n")
```

Prints (environment `r`):

```
from 2 to 3: distance 4 over 2 paths
5 5 6 4 9
```

**Notes:** The distances are right and only the path counts are wrong. An evaluation in exact arithmetic and NetworkX agree with each other on every weighted network compared. sna 2.7.2 and 2.8 give the same. The tool was run as a black box. One rule gives all its counts and loads on every network tried (sna 2.7.2): the nodes wait in a list sorted by distance, and a node whose distance falls while it is first in the list, with others behind it, is not taken out, so that its arcs are gone through a second time and every shortest path through it counts twice.

References: [brandes2001faster](references.html#brandes2001faster), [butts2008sna](references.html#butts2008sna)

## F095 current\_flow\_betweenness\_centrality\_subset subtracts the all-pairs endpoint correction and returns negative values {#f095}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use current\_flow\_betweenness\_centrality\_subset with normalized=True.

Last tested: 3.7, 2026-12-24.

**Entry:** [Current flow subset](measures/centrality/current_flow_betweenness.html#cx_current_flow_subset) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: current\_flow\_betweenness\_centrality\_subset subtracts the all-pairs endpoint correction and returns negative values (F095). [Full reason](measures/centrality/current_flow_betweenness.html#why-cx_current_flow_subset-networkx). Before comparing, our script takes a step (`cx_cfb_subset`): 1 / (n - 2) added and half the unit current taken off for every pair a node ends. NetworkX itself returns a value that credits both ends of every pair with half the current and subtracts 1 / (n - 2).

**Observed:** -1/3 for the inner nodes 1 and 2 of the path 0-1-2-3 with source 0 and target 3 (normalized), and 0 without normalization; the endpoints get -5/12 and -1/4.

**Expected:** 1/6 for nodes 1 and 2 (normalized) and 1 without normalization: the whole unit current from 0 to 3 passes through each of them (Brandes and Fleischer 2005, restricted to the given sources and targets, divided by (n - 1)(n - 2) as documented); 0 for the endpoints

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(4)
for normalized in (True, False):
    x = nx.current_flow_betweenness_centrality_subset(G, [0], [3], normalized=normalized)
    print([round(x[v], 6) for v in G])
```

Prints (environment `main`):

```
[-0.416667, -0.333333, -0.333333, -0.416667]
[-0.25, -0.0, -0.0, -0.25]
```

**Notes:** The function subtracts 1/(n - 2) from every node, the endpoint correction of the measure over all pairs, in which every node ends 2(n - 1) of the ordered pairs. With subsets a node ends only the pairs of its own sources and targets, so the correction is too large and pushes values below 0. In the sweep the definition with this one change gives NetworkX's values on all 200 connected random graphs of 3 to 9 nodes, and without it on none.

**Sweep:** the counts over many graphs come from [`F095.py`](data/sweeps/F095.py) (environment `main`), which prints:

```
connected random graphs of 3 to 9 nodes, each with random sources and targets: 200
values other than the definition's: 200
values other than the rule's: 0
```

References: [brandes2005centrality](references.html#brandes2005centrality)

## F096 cohesive\_blocks returns blocks that are not maximal k-cohesive sets {#f096}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use cohesive\_blocks: a block can be smaller than the maximal one, or cut in two.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [K components](measures/components-and-connectivity/k_components.html#k_components) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: cohesive\_blocks returns blocks that are not maximal k-cohesive sets (F096). [Full reason](measures/components-and-connectivity/k_components.html#why-k_components-pyigraph).

**Observed:** On the 6-node graph of the program the blocks of cohesion 2 are the triangles {0, 1, 2} and {0, 1, 3}.

**Expected:** One block {0, 1, 2, 3} of cohesion 2. Moody and White (2003) define a k-cohesive block as a maximal subgraph of vertex connectivity at least k; {0, 1, 2, 3} stays connected after removing any one node and contains both triangles. NetworkX's k\_components gives it.

**Reproduction:**

```
import igraph as ig
# a diamond (K4 less the edge 2-3) with a pendant node on each of its two hubs
g = ig.Graph(n=6, edges=[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (0, 4), (1, 5)])
blocks = g.cohesive_blocks()
print(sorted(zip(blocks, blocks.cohesions())))
print(g.induced_subgraph([0, 1, 2, 3]).vertex_connectivity())   # a block of cohesion 2 that holds both triangles
```

Prints (environment `pyigraph`):

```
[([0, 1, 2], 2), ([0, 1, 2, 3, 4, 5], 1), ([0, 1, 3], 2)]
2
```

**Notes:** Every graph of at most 5 nodes gives maximal blocks; this 6-node case is the smallest found. It happens on real networks too: on the Florentine families one node of a 10-node block of cohesion 2 is left out. The cause is not known: the tool was run as a black box.

References: [moody2003structural](references.html#moody2003structural)

## F097 kl\_connected\_subgraph ignores the path length bound k it documents {#f097}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use kl\_connected\_subgraph or is\_kl\_connected with the default low\_memory=False.

Last tested: 3.7, 2026-12-24.

**Entry:** [Kl](measures/components-and-connectivity/kl_connected_subgraph.html#st_kl) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: kl\_connected\_subgraph ignores the path length bound k it documents (F097). [Full reason](measures/components-and-connectivity/kl_connected_subgraph.html#why-st_kl-networkx).

**Observed:** Every edge of the 4-cycle is kept with k = 2, l = 2, and is\_kl\_connected says the 4-cycle is locally (2, 2)-connected

**Expected:** An empty subgraph and False: the documentation and Chung and Lu (2004) ask for l edge-disjoint paths of length at most k; the ends of a 4-cycle edge are joined by the edge and by a path of length 3 only

**Reproduction:**

```
import networkx as nx
G = nx.cycle_graph(4)
print(sorted(nx.kl_connected_subgraph(G, 2, 2).edges()), nx.is_kl_connected(G, 2, 2))
# the paths of at most 2 edges between the ends of the edge 0-1
print([p for p in nx.all_simple_paths(G, 0, 1) if len(p) <= 3])
```

Prints (environment `main`):

```
[(0, 1), (0, 3), (1, 2), (2, 3)] True
[[0, 1]]
```

**Notes:** In the default mode each edge is tested by finding shortest paths one after another in a copy of the whole input graph, with no length limit, so k plays no part and edges already removed still carry paths. In the sweep that reading gives NetworkX's result on all 202 graphs of up to 6 nodes that have an edge; the definition gives another on 56 of them.

**Sweep:** the counts over many graphs come from [`F097.py`](data/sweeps/F097.py) (environment `main`), which prints:

```
graphs of up to 6 nodes with an edge, one of each kind: 202, k = 2 and l = 2
result other than the definition's: 56
result other than the reading's: 0
```

References: [chung2004small](references.html#chung2004small)

## F098 degcrossprod is half the mean over ties of the product of the end degrees {#f098}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: defect. Status: reproduced.

**You are affected if** you fit or read ergm models with the term degcrossprod: the statistic is half of what its help page says.

Last tested: 4.12.0, 2026-12-25.

**Entry:** [Degcrossprod](measures/statistical-fitting/ergm_degree_terms.html#cat_degcrossprod) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: degcrossprod is half the mean over ties of the product of the end degrees (F098). [Full reason](measures/statistical-fitting/ergm_degree_terms.html#why-cat_degcrossprod-ergm).

**Observed:** summary(nw ~ degcrossprod) is 12.5 on the complete graph on six nodes, where every tie joins two nodes of degree 5, and 1.333333 on the path of 4 nodes.

**Expected:** 25 and 2.666667. The help page: the statistic is "equal to the mean of the cross-products of the degrees of all pairs of nodes in the network which are tied".

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
mean_product <- function(nw) {                    # the help page's words
  ties <- as.edgelist(nw)
  d <- tabulate(ties, network.size(nw))
  mean(d[ties[, 1]] * d[ties[, 2]])
}
K6 <- network(1 - diag(6), directed = FALSE)
path <- network(rbind(c(1, 2), c(2, 3), c(3, 4)), directed = FALSE, matrix.type = "edgelist")
for (nw in list(K6, path)) cat(summary(nw ~ degcrossprod), "mean over ties", mean_product(nw), "\n")
```

Prints (environment `r`):

```
12.5 mean over ties 25 
1.333333 mean over ties 2.666667 
```

**Notes:** On the undirected networks compared the value is exactly half that mean. A coefficient fitted with the term is twice what it would be for the documented statistic; fits and simulations by ergm are consistent with each other. Run as a black box.

## F099 tripercent is computed in about single precision (5e-8 relative) {#f099}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: limitation. Status: reproduced.

Last tested: 4.12.0, 2026-12-24.

**Entry:** [Tripercent](measures/statistical-fitting/ergm_triad_percent.html#cat_tripercent) <a class="st st-t st-docs" href="method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet: the tool lists the measure, and its values have not been compared. [Full reason](measures/statistical-fitting/ergm_triad_percent.html#why-cat_tripercent-ergm).

**Observed:** summary(nw ~ tripercent("mod3")) on karate is 7.8947365283966064; with diff = TRUE the levels give 5.882352963089943, 0, 11.764705926179886

**Expected:** 150/19 = 7.894736842105263 (3 triangles inside levels over 41 - 3 = 38 connected triples there: 100 t / (two-paths - 2 t)); 100/17 = 5.882352941176471 and 200/17 = 11.764705882352942

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
nw <- network(rbind(c(1, 2), c(1, 3), c(2, 3), c(3, 4)), directed = FALSE, matrix.type = "edgelist")
x <- summary(nw ~ tripercent)                     # one triangle; 5 paths of two ties, 3 of them in the triangle
cat("off by more than 1e-8:", abs(x - 100 * 1 / (5 - 2 * 1)) > 1e-8, "\n")
cat("off by more than 1e-6:", abs(x - 100 / 3) > 1e-6, "\n")
```

Prints (environment `r`):

```
off by more than 1e-8: TRUE 
off by more than 1e-6: FALSE
```

**Notes:** 100 t / (k2 - 2 t) over the ties inside each level (t triangles, k2 two-paths) equals ergm's value on the undirected networks compared, exactly on most and within 4.5e-8 relative on the others: the digits of single precision.

## F100 Weighted betweenness exceeds its maximum when edge lengths differ by a factor of 1e10 or more {#f100}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use weighted betweenness with edge lengths that differ by a factor of 1e10 or more, very small strengths turned into lengths for example.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness exceeds its maximum when edge lengths differ by a factor of 1e10 or more (F100). [Full reason](measures/centrality/betweenness.html#why-betweenness-pyigraph).

**Observed:** 1.5 at node 0 of the path 1-0-2 when the lengths are 1 and 1e10, and for every larger ratio and an infinite length; 1.0 for ratios up to 1e9. Short routes tie as well: of two routes of 9.60819e-06 and 9.60828e-06 both are counted, and node 18 of a complete graph of 62 nodes gets 8 for 9.

**Expected:** 1 at node 0 for any positive lengths: the only path between nodes 1 and 2 passes through node 0, and the centre of a three-node path has betweenness 1 (the largest value possible with one pair). With an infinite length, nodes 1 and 2 are not connected (as igraph's own distances say), so 0.

**Reproduction:**

```
import igraph as ig
g = ig.Graph(3, [(0, 1), (0, 2)])                 # node 0 lies on the one shortest path between 1 and 2
for long in (1e9, 1e10, float('inf')):
    print(long, g.betweenness(weights=[1, long]))
```

Prints (environment `pyigraph`):

```
1000000000.0 [1.0, 0.0, 0.0]
10000000000.0 [1.5, 0.0, 0.0]
inf [1.5, 0.0, 0.0]
```

**Notes:** The threshold fits the tolerance that igraph itself names in a warning, "Some weights are smaller than the path length comparison tolerance (1e-10)". That warning is given for weights below 1e-10 and not for the lengths here, where 1e10 + 1 and 1e10 differ by less than the tolerance: node 1 is taken to lie as far from node 2 as node 0 does, and the edge 0-1 is credited in both directions. A value above the maximum is wrong under any tolerance. R igraph 1.6.0 gives the same. Run as a black box. Two routes from 1e-6 to 1e6 long tie where they differ by at most 1e-10 times the sum of their lengths and 2, so by 2e-10 however short they are, without a warning for weights above 1e-10.

## F101 loadcent on a digraph with a single arc leaves out its own endpoint credit, and can end R with a segmentation fault {#f101}

Tool: [sna](tools/sna.html) 2.8. Kind: defect. Status: reproduced.

**You are affected if** you use loadcent on a directed network with exactly one arc.

Last tested: 2.8, 2026-12-24.

**Entry:** [Load](measures/centrality/load_centrality.html#cx_load) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: geodist counts shortest paths wrongly on valued networks (F094); loadcent on a digraph with a single arc leaves out its own endpoint credit, and can end R with a segmentation fault (F101). [Full reason](measures/centrality/load_centrality.html#why-cx_load-sna). Before comparing, our script takes a step (`cx_load_weighted_definition`): the credit for a node's own pairs subtracted. sna itself returns the load with the two ends of every pair counted too.

**Observed:** 1 1 for the single arc 1 -&gt; 2, and 1 1 1 when a third node is isolated. With a second arc sna gives its usual credits (3 2 2 for the out-star of node 1). The same call ended R with a segmentation fault in some runs, with sna 2.8 and with 2.7.2.

**Expected:** 2 2 (and 2 2 1): sna's load credits each node once for itself, once for each node it reaches and once for each node that reaches it, as its values on every other network show; the interior load is 0 at both ends.

**Reproduction:**

```
load <- function(arcs) {                          # in an R process of its own, which a crash ends
  code <- sprintf("m <- matrix(0, 3, 3); m[%s] <- 1; cat(sna::loadcent(m, gmode = 'digraph', cmode = 'directed'))",
                  paste(deparse(arcs), collapse = ""))
  out <- suppressWarnings(system2(file.path(R.home("bin"), "Rscript"), c("-e", shQuote(code)), stdout = TRUE, stderr = FALSE))
  trimws(paste(out, collapse = " "))
}
cat("two arcs:", load(rbind(c(1, 2), c(1, 3))), "\n")     # each node credited for its own paths
cat("one arc gives 2 2 1:", load(rbind(c(1, 2))) == "2 2 1", "\n")
```

Prints (environment `r`):

```
two arcs: 3 2 2 
one arc gives 2 2 1: FALSE
```

**Notes:** The value read there is not defined: the same call gives 1 1 1 or a crash from run to run. The expected value rests on sna's own values on all other networks, not on a sentence of its help page. The cause is not known: the tool was run as a black box.

References: [butts2008sna](references.html#butts2008sna)

## F102 resistance\_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative {#f102}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use resistance\_distance: now and then a dense graph is off, by up to 1 percent, which graph depends on the CPU; with edge resistances and self-loops of small resistance small graphs are often off, by up to 5 percent.

Last tested: 3.7, 2026-12-24.

**Entry:** [Resistance](measures/paths-and-distances/resistance_distance.html#cx_resistance) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: resistance\_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative (F102). [Full reason](measures/paths-and-distances/resistance_distance.html#why-cx_resistance-networkx).

**Observed:** 0.185546875 for nodes 0 and 1 of a connected 12-node graph with 57 edges, and every other pair within about 2e-3 of its value but only on multiples of 2^-9 (0.166015625 where the value is 1/6).

**Expected:** 0.18539540914665847, on which numpy's SVD pseudo-inverse, netrankr and an evaluation of the definition agree to 1e-16.

**Reproduction:**

```
import networkx as nx
import numpy as np
wrong = 0
for seed in range(2000):                          # which graphs come out wrong follows the BLAS kernel
    G = nx.gnp_random_graph(12, 0.85, seed=seed)
    if not nx.is_connected(G):
        continue
    inverse = np.linalg.inv(nx.laplacian_matrix(G).toarray() + 1 / 12)   # the zero eigenvalue moved to 1
    value = inverse[0, 0] + inverse[1, 1] - 2 * inverse[0, 1]
    wrong += abs(nx.resistance_distance(G, 0, 1) - value) > 1e-9
print("some of 2000 graphs of 12 nodes off by more than 1e-9:", bool(wrong > 0))
```

Prints (environment `main`):

```
some of 2000 graphs of 12 nodes off by more than 1e-9: True
```

**Notes:** NetworkX calls numpy.linalg.pinv(L, hermitian=True) with the default cutoff of 1e-15 times the largest eigenvalue (1.2e-14 here). The zero eigenvalue comes out as -1.42e-14, outside the cutoff, so it is inverted and adds about -6e12 to every entry; the resistances cancel that only to about 1e-3. The size of the stray eigenvalue follows the BLAS kernel, so on another CPU the same graph may come out right. How many graphs come out wrong follows the machine, so no count is given; the worst seen was off by 1.8e-3. A self-loop changes no resistance, but its conductance is added to the degree of its node and taken off again, and what that rounds is left in the eigenvalue 0: two nodes joined by one resistance of 2.35864, with three loops at one and one of 0.00577436 at the other, get 2.375. Small random networks with resistances from 0.01 to 100 were right; with three loops of 1e-5 to 1 added many were not, the worst by 5.4e-2 of its largest distance.

## F103 Betweenness over ties or self-loops of weight 0 is outside the documented domain and is not refused {#f103}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Betweenness subset](measures/centrality/betweenness.html#cx_betweenness_subset) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: edge\_betweenness\_centrality\_subset splits a dependency equally between predecessors, not by their path counts (F024). [Full reason](measures/centrality/betweenness.html#why-cx_betweenness_subset-networkx).

**Observed:** 0.25 for the only edge of two nodes joined by an edge of weight 0, with sources {0} and targets {0}; 0 with weight 1. On the two nodes 0 and 1, joined by a tie of weight 3, a self-loop of weight 0 at node 1 gives that node the betweenness 1, and 0.5 where a third node without a tie is there.

**Expected:** 0: with sources and targets {0} there is no pair (s, t) with s != t, so no shortest path passes over the edge. A node of a network of two lies between no other two, so both nodes have 0, with the third node too.

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
for w in (0, 1):
    G.add_edge(0, 1, weight=w)
    print(w, nx.edge_betweenness_centrality_subset(G, [0], [0], weight='weight'))
L = nx.Graph()
L.add_weighted_edges_from([(1, 1, 0), (0, 1, 3)])                   # two nodes, a self-loop of weight 0
print(nx.betweenness_centrality(L, weight='weight', normalized=False))
L.add_node(2)
print(nx.betweenness_centrality(L, weight='weight', normalized=False))
```

Prints (environment `main`):

```
0 {(0, 1): 0.25}
1 {(0, 1): 0.0}
{1: 1.0, 0: 0.0}
{1: 0.5, 0: 0.0, 2: 0.0}
```

**Notes:** The documentation says: "For weighted graphs the edge weights must be greater than zero. Zero edge weights can produce an infinite number of equal length paths between pairs of nodes". With a zero-length edge each of its ends is recorded as the predecessor of the other at a tied distance, and the accumulation passes the source's own share back over the edge. A self-loop of weight 0 does the same within one node: the search meets it when the node is settled, at that same distance, so the node becomes its own predecessor and its count of paths doubles. The result is not halved on an undirected network of at most two nodes, where NetworkX takes it to be 0 (\_rescale in betweenness.py). In the sweep the search followed step by step gives NetworkX's own numbers on all 3000 random networks of 1 to 4 nodes with lengths 0, 1 and 3, for the nodes and for the edges (whose result is halved from two nodes on). betweenness\_centrality\_subset and group\_betweenness\_centrality count such a self-loop as well (1 and 4 at node 1 of the two); load\_centrality gives 0 there.

**Sweep:** the counts over many graphs come from [`F103.py`](data/sweeps/F103.py) (environment `main`), which prints:

```
random networks of 1 to 4 nodes with loops and the lengths 0, 1 and 3: 3000
of at most two nodes with a betweenness above 0: 170
values of nodes or edges other than those of the search followed step by step: 0
```

## F104 eigen\_centrality gives 0 at every node of a weighted directed cycle {#f104}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use eigen\_centrality of R igraph on a directed graph whose cycles share a common length factor, a directed cycle for example.

Last tested: 2.3.4, 2026-12-24.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigen\_centrality gives 0 at every node of a weighted directed cycle (F104); eigen\_centrality of a directed network returns 0 at every node, or another vector from call to call, where the leading eigenvector is unique (F470). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-igraph).

**Observed:** 0 at all seven nodes, without a warning.

**Expected:** The Perron vector, scaled to maximum 1: 0.6046, 0.8484, 0.3830, 1, 0.6027, 0.6006, 0.8999. The weighted adjacency matrix of a directed cycle is irreducible, so this vector is unique; python-igraph 1.0.0 and a dense eigendecomposition give it.

**Reproduction:**

```
library(igraph)
g <- make_graph(c(5, 6, 6, 4, 4, 0, 0, 1, 1, 3, 3, 2, 2, 5) + 1, n = 7, directed = TRUE)      # one directed cycle
w <- c(4.677381, 2.090662, 3.131581, 4.380114, 3.679362, 1.195558, 4.895162)
x <- eigen_centrality(g, directed = TRUE, weights = w)$vector
cat(x, "\n")
A <- matrix(0, 7, 7)
A[as_edgelist(g)] <- w
v <- eigen(t(A))
v <- abs(v$vectors[, which.max(Re(v$values))])
cat(sprintf("%.6f", v / max(v)), "\n")
```

Prints (environment `r`):

```
0 0 0 0 0 0 0 
0.604642 0.848409 0.382995 1.000000 0.602716 0.600595 0.899925 
```

**Notes:** Every eigenvalue of such a matrix has the same modulus, so an iterative solver cannot separate the positive one. It happens on a real network: a street network of 106 nodes, strongly connected, whose directed cycles all have even length, gets 0 at every node. igraph 1.6.0 stops with an ARPACK error on the seven-node cycle. F121 is the same difficulty in the Python package; F470 is another, on networks where one eigenvalue leads.

## F106 Directed clustering counts self-loops as triangle sides and exceeds 1 {#f106}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: defect. Status: reproduced.

**You are affected if** you use the graphblas backend for clustering of a directed graph with self-loops.

Last tested: 2023.10.0, 2026-12-24.

**Entry:** [Directed clustering](measures/descriptive-statistics/local_clustering.html#nxo_directed_clustering) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Directed clustering counts self-loops as triangle sides and exceeds 1 (F106); Weighted clustering of a digraph without an arc between two nodes raises GrB\_EMPTY\_OBJECT (F245). [Full reason](measures/descriptive-statistics/local_clustering.html#why-nxo_directed_clustering-graphblas).

**Observed:** {0: 1.5, 1: 1.125, 2: 1.125}; with arcs 0&gt;1, 1&gt;2, 2&gt;0 and the loop 0&gt;0: {0: 0.5, 1: 1.0, 2: 0.5}

**Expected:** {0: 1.0, 1: 1.0, 2: 1.0} and {0: 0.5, 1: 0.5, 2: 0.5}, as NetworkX gives: a complete digraph has clustering 1 and a self-loop is no side of a triangle

**Reproduction:**

```
import networkx as nx
G = nx.complete_graph(3, create_using=nx.DiGraph)
G.add_edge(0, 0)
for backend in ('graphblas', None):
    x = nx.clustering(G, backend=backend)
    print(backend or 'networkx', [float(x[v]) for v in G])
```

Prints (environment `graphblas`):

```
graphblas [1.5, 1.125, 1.125]
networkx [1.0, 1.0, 1.0]
```

**Notes:** Two of its three triangle products take the transpose with its diagonal, while the third and the degrees leave self-loops out. That reading gives the backend's values on two real networks to 1e-17. Without loops it agrees with NetworkX.

## F107 Binary closure statistics with decay memory forget events whose decay weight underflows {#f107}

Tool: [remstats / remify](tools/remstats.html) 4.1.0. Kind: limitation. Status: reproduced.

Last tested: 4.1.0, 2026-12-25.

**Entry:** [Relational event statistics](measures/temporal-and-events/rem_statistic.html#rem_statistic) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: recencyContinue leaves the first time point out of the history when events are simultaneous (F092). [Full reason](measures/temporal-and-events/rem_statistic.html#why-rem_statistic-remstats). Before comparing, our script takes a step (`rem_inertia_decay`, `rem_receiver_in_decay`, `rem_sender_out_decay`, `rem_shared_out_decay`, `rem_shared_out_weighted_decay`, `rem_transitive_decay`): multiplied by (ln 2 / 5) 2^(-1/5). remstats / remify itself returns the statistic with weights that lack the factor of the published decay. Before comparing, our script takes a step (`rem_transitive_product_decay`): the matrix of recent events multiplied by (ln 2 / 5) 2^(-1/5) and then by itself. remstats / remify itself returns the matrix alone, with weights that lack this factor.

**Observed:** A past event counts towards the binary statistic only while exp(-(t - 1 - t\_e) ln 2 / 5) is positive in double precision, so events more than 5,376 time units (about 1,075 half-lives) old drop out: that rule reproduces every value on both networks exactly; counting every past event, as the statistic is defined, leaves 6,665 and 406 values apart.

**Expected:** a shared partner with any past event counts, whatever its age: the decay weights are positive

**Reproduction:**

```
library(remstats)
partner <- function(late) {      # 3 -> 1 at time 1 and 3 -> 2 at time 2: node 3 sends to both 1 and 2
  ev <- data.frame(time = c(1, 2, late - 1, late), actor1 = c(3, 3, 1, 1), actor2 = c(1, 2, 3, 3))
  reh <- remify::remify(ev, model = "tie", actors = 1:3, directed = TRUE, ordinal = FALSE)
  x <- remstats(reh, tie_effects = ~ isp(unique = TRUE), memory = "decay", memory_value = 5)
  r <- attr(x, "riskset")
  x[dim(x)[1], r$sender == 1 & r$receiver == 2, dim(x)[3]]
}
for (late in c(10, 5300, 5500))
  cat("nodes that sent to both 1 and 2 before time", late, ":", partner(late), "\n")
```

Prints (environment `r`):

```
nodes that sent to both 1 and 2 before time 10 : 1
nodes that sent to both 1 and 2 before time 5300 : 1
nodes that sent to both 1 and 2 before time 5500 : 0
```

**Notes:** Seen with remstats(reh, tie\_effects = ~ isp(unique = TRUE), memory = 'decay', memory\_value = 5) on the event streams of real\_small\_bea\_use71 and real\_small\_senate\_month (harness/derived/rem.py), whose time spans exceed 5,400 units. On the other networks the time spans are shorter and remstats agrees with the definition exactly.

## F108 power\_law\_fit's cut-off search does not return the cut-off of smallest distance {#f108}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you let power\_law\_fit choose the cut-off (xmin not given) on a small sample or a short range of degrees.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Power-law fit of a degree distribution](measures/statistical-fitting/power_law_fit.html#power_law_fit) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: power\_law\_fit's cut-off search does not return the cut-off of smallest distance (F108); power\_law\_fit stops short of the largest likelihood where the data are large numbers in a narrow range (F486). [Full reason](measures/statistical-fitting/power_law_fit.html#why-power_law_fit-pyigraph).

**Observed:** xmin 3 (D 0.2091), although its own fit at the cut-off 5 has D 0.1400 (1: 0.4868, 4: 0.3553).

**Expected:** The cut-off whose fit has the smallest Kolmogorov-Smirnov distance (Clauset, Shalizi and Newman): 5.

**Reproduction:**

```
import igraph as ig
degrees = [1] + [3] * 6 + [4] + [5] * 4 + [6] * 3
fit = ig.power_law_fit(degrees, method='discrete')
print(fit.xmin, round(fit.D, 4))
for xmin in (1, 3, 4, 5):                         # its own distance at each cut-off
    print(xmin, round(ig.power_law_fit(degrees, xmin=xmin, method='discrete').D, 4))
```

Prints (environment `pyigraph`):

```
3.0 0.2091
1 0.4868
3 0.2091
4 0.3553
5 0.14
```

**Notes:** The rule, found from its output: the search never tries the largest degree, nor the second largest where the third largest occurs once. In the sweep, on 150 random lists of degrees, igraph's own distances give its choice among the cut-offs left every time; on 18 of the lists another cut-off has a smaller distance. Its distance at a fixed cut-off is also not always the definition's: it takes the gap between the two distribution functions just below each observed degree and not the one at it (0.124 for 0.171 on the degrees of the southern women network from 8 on). Run as a black box.

**Sweep:** the counts over many graphs come from [`F108.py`](data/sweeps/F108.py) (environment `pyigraph`), which prints:

```
random lists of 8 to 40 degrees from 1 to 8, five or more of them different: 150
a cut-off below the largest degree has a smaller distance than the one chosen: 18
the same among the cut-offs that the rule leaves: 0
```

## F109 Communicability betweenness subtracts nearly equal matrix exponentials and loses its digits on dense networks {#f109}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: observed.

Last tested: 3.7, 2026-12-24.

**Entry:** [Communicability betweenness](measures/centrality/communicability_betweenness.html#cx_communicability_betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Communicability betweenness, subgraph centrality and communicability\_exp lose an edge whose weight is 0, though they use no weights; communicability keeps it (F455). [Full reason](measures/centrality/communicability_betweenness.html#why-cx_communicability_betweenness-networkx).

**Observed:** On a dense network of 130 nodes and 2,791 edges (largest eigenvalue 52.6) scores are up to 0.126 (55 percent) off; the same call on another machine is right to 3e-13.

**Expected:** The values of the definition's series in extended precision, which centiserve matches to 1e-10.

**No program shows it:** Which machine loses the digits depends on its linear algebra library, so no program prints one value everywhere.

**Notes:** Each score is a sum of (e^A - e^B)\_pq / (e^A)\_pq with entries near e^52.6 = 7e22, so the result depends on the rounding of the two exponentials. On a network with largest eigenvalue 3.9 NetworkX is right.

## F110 Leading-eigenvector division never divides a community of two nodes, although dividing it can raise the modularity {#f110}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use cluster\_leading\_eigen: a community of two nodes stays whole where the method divides it; the loss of modularity is small.

Last tested: 2.3.4, 2026-12-24.

**Entry:** [Leading eigen](measures/communities/modularity_maximization.html#leading_eigen) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Leading-eigenvector division never divides a community of two nodes, although dividing it can raise the modularity (F110). [Full reason](measures/communities/modularity_maximization.html#why-leading_eigen-igraph).

**Observed:** On the 8-node graph of the program nodes 4 and 6, two pendant nodes that share no edge, stay together: the generalized modularity matrix of the pair has the leading eigenvalue 1/9, and dividing them raises the modularity from 0.104938 to 0.111111.

**Expected:** Newman's (2006) method divides a community while the leading eigenvalue of its generalized modularity matrix is positive.

**Reproduction:**

```
library(igraph)
g <- make_graph(c(0, 1, 0, 4, 1, 2, 1, 3, 1, 4, 1, 5, 1, 6, 2, 7, 4, 6) + 1, n = 8, directed = FALSE)
part <- cluster_leading_eigen(g, weights = NA)
label <- as.integer(membership(part))
together <- which(label == label[4])
cat("nodes", together, "stay together; modularity", sprintf("%.6f", modularity(g, label)), "\n")
A <- as.matrix(as_adjacency_matrix(g))
k <- rowSums(A)
B <- (A - outer(k, k) / sum(k))[together, together]
cat("leading eigenvalue", sprintf("%.6f", max(eigen(B - diag(rowSums(B)))$values)), "\n")
label[4] <- max(label) + 1L                       # divided, as the positive eigenvalue asks
cat("modularity after dividing them", sprintf("%.6f", modularity(g, label)), "\n")
```

Prints (environment `r`):

```
nodes 4 6 stay together; modularity 0.104938 
leading eigenvalue 0.111111 
modularity after dividing them 0.111111
```

**Notes:** It is not the documented stop where all signs agree: the signs of the two nodes differ. The rule is one of size: in the sweep, with python-igraph 1.0.0, Newman's method with every community of two nodes left whole gives igraph's modularity on all 3000 random sparse graphs of 12 to 20 nodes, and the method itself gives another on 24 of them. igraph's solver starts at random and gives up in about one call of a hundred; the sweep asks again then. The loss of modularity is small, 6e-3 at most where it was looked at. python-igraph gives the same partitions. Run as a black box.

**Sweep:** the counts over many graphs come from [`F110.py`](data/sweeps/F110.py) (environment `pyigraph`), which prints:

```
random trees of 12 to 20 nodes with three more edges, on which the method has one answer and igraph is asked until it gives one: 3000
modularity other than the method's: 24
modularity other than the method's with every community of two nodes left whole: 0
```

## F112 mincut\_value accepts negative capacities, outside the domain of its method {#f112}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: limitation. Status: reproduced.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Stoer wagner](measures/components-and-connectivity/global_min_cut.html#gb_stoer_wagner) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** Graph(n = 3, edges = \[(0, 1), (1, 2)\]).mincut\_value(capacity = \[-1, 1\]) is 0.0, the cut {1}\|{0, 2}, not the minimum; the documentation states no sign restriction and returns 'the value of the minimum cut'

**Expected:** a refusal, as NetworkX's stoer\_wagner gives for negative weights: minimum cut algorithms assume non-negative capacities (Stoer and Wagner 1997), and with negative ones the problem is a maximum cut in disguise. The least total capacity over the three cuts here is -1

**Reproduction:**

```
import igraph as ig
g = ig.Graph(n=3, edges=[(0, 1), (1, 2)])
print(g.mincut_value(capacity=[-1, 1]))           # the cut {0} | {1, 2} has capacity -1
```

Prints (environment `pyigraph`):

```
0.0
```

**Notes:** An exhaustive search over the bipartitions of every connected graph of three and four nodes with capacities in {-1, 1, 2} finds the path below as the smallest case. NetworkX's stoer\_wagner refuses the same input ('graph has a negative-weighted edge'). On senate\_month (votes against weighted -1) mincut\_value gives -450, a value no other source can check; the measure is declared undefined on negative weights. The tool was used as a black box.

## F113 Weighted eigenvector centrality is 0 at every node when only arcs of weight 0 close the cycles {#f113}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: limitation. Status: reproduced.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error (F121); eigenvector\_centrality(directed=False) fails on a directed graph (F242); eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop (F430). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-pyigraph).

**Observed:** \[0.0, 0.0\] with eigenvalue 0, and a warning that some centralities are nearly zero. Without the arc of weight 0 the same weighted matrix gives \[0.0, 1.0\] by igraph's own rule for acyclic graphs. R igraph 2.3.4 gives 0 0 on the same graph.

**Expected:** \[0.0, 1.0\]: the weighted matrix of in-scores is \[\[0, 0\], \[1, 0\]\], nilpotent, and its eigenvalue 0 has the single eigenvector (0, 1) up to scale; it is also igraph's answer for the graph without the zero-weight arc, which has the same matrix.

**Reproduction:**

```
import warnings
import igraph as ig
warnings.simplefilter('ignore')
g = ig.Graph(n=2, edges=[(0, 1), (1, 0)], directed=True)
print(g.eigenvector_centrality(directed=True, weights=[1.0, 0.0]))
g = ig.Graph(n=2, edges=[(0, 1)], directed=True)  # the same matrix, without the arc of weight 0
print(g.eigenvector_centrality(directed=True, weights=[1.0]))
```

Prints (environment `pyigraph`):

```
[0.0, 0.0]
[0.0, 1.0]
```

**Notes:** Such a matrix has no positive eigenvalue, so eigenvector centrality is not defined there, and igraph warns; the program silences the warning. What remains is that igraph treats two graphs with the same weighted matrix differently: it looks for a cycle among the arcs whatever their weights, and applies its rule for acyclic graphs only where there is none. The sweep takes the 4110 loopless directed graphs of two and three nodes with weights 0, 1 and 2, of which 1316 have a cycle that only an arc of weight 0 closes, and asks igraph about these with 20 seeds each. On 600 of them it raises InternalError with every seed. On 676 the two answers differ with some seed or all: the iteration starts from random numbers and what it ends with depends on the start, so how many differ in one run varies. On the other 40, which have no arc of positive weight, the two answers are the same.

**Sweep:** the counts over many graphs come from [`F113.py`](data/sweeps/F113.py) (environment `pyigraph`), which prints:

```
loopless directed graphs of two and three nodes with an arc: 4110
with a cycle that only an arc of weight 0 closes: 1316; each asked with 20 seeds
igraph raises InternalError with every seed: 600
the answer differs from that without the arcs of weight 0 with some seed: 676
the two answers are the same with every seed: 40, of them without an arc of positive weight: 40
anything else: 0
```

## F114 minimum\_spanning\_arborescence and maximum\_spanning\_arborescence raise on graphs that have a spanning arborescence {#f114}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use minimum\_ or maximum\_spanning\_arborescence: now and then the call raises on a small digraph that has one.

Last tested: 3.7, 2026-12-24.

**Entry:** [Branching](measures/traversal-trees-and-dags/maximum_branching.html#branching) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: minimum\_spanning\_arborescence and maximum\_spanning\_arborescence raise on graphs that have a spanning arborescence (F114); minimum\_spanning\_arborescence, maximum\_spanning\_arborescence and minimal\_branching return weights that lost digits, and leave them in the caller's graph (F270). [Full reason](measures/traversal-trees-and-dags/maximum_branching.html#why-branching-networkx).

**Observed:** NetworkXException ('No maximum spanning arborescence in G.', 'No minimum spanning arborescence in G.'); the same with nx.DiGraph. The documentation says that the exception is raised if the graph does not contain one.

**Expected:** The arborescence 2 -&gt; 1 -&gt; 3 -&gt; 0 of weight 3 (the only one of the first graph: node 2 has no incoming arc) and 1 -&gt; 0, 1 -&gt; 2, 0 -&gt; 3, 3 -&gt; 4 of weight 12 (the only one of the second); nx.is\_arborescence accepts both.

**Reproduction:**

```
import networkx as nx


def arcs(rows):
    G = nx.MultiDiGraph()
    G.add_weighted_edges_from(rows)
    return G


G = arcs([(0, 3, 3), (1, 3, 1), (2, 1, 1), (3, 0, 1), (3, 1, 2)])
H = arcs([(0, 3, 3), (1, 0, 3), (1, 2, 3), (3, 0, 2), (3, 4, 3), (4, 3, 1)])
for f, graph in ((nx.maximum_spanning_arborescence, G), (nx.minimum_spanning_arborescence, H)):
    try:
        print(sorted(f(graph, attr='weight').edges()))
    except nx.NetworkXException as e:
        print(type(e).__name__, e)
print(nx.is_arborescence(nx.DiGraph([(2, 1), (1, 3), (3, 0)])), nx.is_arborescence(nx.DiGraph([(1, 0), (1, 2), (0, 3), (3, 4)])))
```

Prints (environment `main`):

```
NetworkXException No maximum spanning arborescence in G.
NetworkXException No minimum spanning arborescence in G.
True True
```

**Notes:** NetworkX's source was read (BSD): both functions shift the weights (w - 2 min + max + 1 for the maximum, 2 max - min + 1 - w for the minimum), take the heaviest branching, and raise unless it is an arborescence. The shift keeps every weight positive but does not make a spanning branching outweigh every branching with fewer arcs. In the first graph the branching 0 -&gt; 3 -&gt; 1 ties with the arborescence at 9, and the search ends on the branching. In the sweep, over 20000 random digraphs of three to five nodes with weights 1 to 3 that have a spanning arborescence, the minimum raises on 17 and the maximum on 14.

**Sweep:** the counts over many graphs come from [`F114.py`](data/sweeps/F114.py) (environment `main`), which prints:

```
random digraphs of three to five nodes with a spanning arborescence: 20000
minimum_spanning_arborescence raises on 17, maximum_spanning_arborescence on 14
results that are no arborescence: 0
```

## F115 prominent\_group overstates the best group on directed graphs {#f115}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use prominent\_group on a directed graph.

Last tested: 3.7, 2026-12-24.

**Entry:** [Prominent group](measures/centrality/group_prominence.html#nxo_prominent) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: prominent\_group misses the best group on disconnected graphs (F002); prominent\_group overstates the best group on directed graphs (F115); prominent\_group raises KeyError on directed graphs that are not strongly connected (F290); prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). [Full reason](measures/centrality/group_prominence.html#why-nxo_prominent-networkx).

**Observed:** 24.0 for the group \[2, 3, 0\]; without endpoints 6.0 where the best is 2.0

**Expected:** 20.0: every 3-node group's group betweenness by exhaustive enumeration of the shortest paths (the best, 20, is reached by {1, 2, 3}, {0, 2, 4} and {0, 2, 3}); with endpoints no group can exceed the 5 x 4 = 20 ordered pairs

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_weighted_edges_from([(0, 1, 2), (0, 2, 8), (0, 3, 3), (1, 0, 3), (1, 2, 4), (2, 0, 6), (3, 2, 5), (3, 4, 9),
                           (4, 2, 1), (4, 3, 5)])
value, group = nx.prominent_group(G, 3, weight='weight', endpoints=True, normalized=False)
print(value, sorted(group))
print(nx.group_betweenness_centrality(G, sorted(group), weight='weight', endpoints=True, normalized=False))
```

Prints (environment `main`):

```
24.0 [0, 2, 3]
20.0
```

**Notes:** NetworkX's source was read (BSD): the branch-and-bound (Puzis, Elovici and Dolev 2007) updates the path-betweenness matrix after each added member with three corrections under one guard; two of them need path counts in the other direction, which are the same only when the graph is undirected. From the second member on, corrections are skipped and the next member's contribution is overstated. With a guard for each term the search returned the exhaustive maximum on the random digraphs tried. In the sweep the unchanged code gives another value than that of the best group on 95 of 100 random strongly connected digraphs of five to eight nodes, and on none of 100 connected undirected graphs.

**Sweep:** the counts over many graphs come from [`F115.py`](data/sweeps/F115.py) (environment `main`), which prints:

```
random strongly connected digraphs of five to eight nodes: 100, a value other than the best group's: 95
random connected undirected graphs of five to eight nodes: 100, a value other than the best group's: 0
```

## F116 communicability leaves rounding noise where the exact value is 0 (pairs in different components), and adds to an isolated node's 1 {#f116}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Communicability](measures/centrality/communicability.html#cx_communicability) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** 4.7e-4 between two components of a graph of 108 nodes whose exp(A) reaches 6.75e11; the entries within components are right to 2.4e-14 (relative). On an isolated node of a graph of 184 nodes whose adjacency matrix has the largest eigenvalue 79.4, 378.1044 for the exact 1; the same matrix gives 378.1044, 588.5 or 1.023 there with three eigensolvers of LAPACK (evr, ev, evd).

**Expected:** 0 between components: exp(A) is block diagonal over the connected components

**Reproduction:**

```
import networkx as nx
clique = [i for i in range(30) if i % 3 != 1]     # 20 nodes; 1-4-7 a path; 10, 13, ..., 28 isolates
G = nx.Graph()
G.add_nodes_from(range(30))
G.add_edges_from((a, b) for i, a in enumerate(clique) for b in clique[i + 1:])
G.add_edges_from([(1, 4), (4, 7)])
c = nx.communicability(G)
worst = max(abs(c[u][v]) for u in range(30) for v in range(30) if (u in clique) != (v in clique))
print("largest entry between two components, exactly 0, above 1e-12:", worst > 1e-12)
```

Prints (environment `main`):

```
largest entry between two components, exactly 0, above 1e-12: True
```

**Notes:** NetworkX computes exp(A) from the eigendecomposition of the whole matrix, and the eigenvectors of a disconnected graph are mixed between components to rounding, so an entry that is 0 comes out as rounding of the size of eps exp(lambda\_max): below that on every graph tried. That is what double precision holds of exp(A). scipy's expm of the whole matrix leaves the entry exactly 0. Between two nodes of a small component the rounding enters squared, times exp(lambda\_max) = 3e34: 377.1 is what a length of 1.1e-16 of the leading eigenvector on the isolated node gives, and the elements between that node and the large component show the same length.

References: [estrada2008communicability](references.html#estrada2008communicability)

## F117 indirect\_relations(type = 'walks', FUN = walks\_exp) leaves rounding noise where the exact value is 0 (pairs in different components) {#f117}

Tool: [netrankr](tools/netrankr.html) 2.0.0. Kind: limitation. Status: observed.

Last tested: 2.0.0, 2026-12-12.

**Entry:** [Communicability](measures/centrality/communicability.html#cx_communicability) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** 4.7e-4 between two components of a graph of 108 nodes whose exp(A) reaches 6.75e11, equal to NetworkX's value (F116) to 10 digits; the entries within components are right to 9e-15 (relative).

**Expected:** 0 between components: exp(A) is block diagonal over the connected components

**No program shows it:** What is left between two components depends on the eigenvectors that the linear algebra library returns: on four small networks tried with another build it was 8e-14 or less.

**Notes:** The size is that of eps exp(lambda\_max), the rounding of exp(A) in double precision. Run as a black box.

References: [estrada2008communicability](references.html#estrada2008communicability)

## F118 square\_clustering accepts a DiGraph, for which the measure is not defined {#f118}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Square clustering](measures/descriptive-statistics/square_clustering.html#square_clustering) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): F118: on a DiGraph NetworkX's closed form mixes successor and predecessor sets (a successor is taken to link back to the node, the common corners are counted through their own successors) and can count fewer possible squares than squares... [Full reason](measures/descriptive-statistics/square_clustering.html#why-square_clustering-networkx).

**Observed:** On G, node 0 counts squares = 1 (1 and 2 share the node 3, found as a successor of 1 whose own successors are 1 and 2) and potential = 2 - 2 - 0 - 1 = -1 possible squares, so it returns 0; on H, where 3 is a common successor of 0's successors, the square is not counted at all (0). On the corpus the directed fixtures (complete5\_dir, cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, weighted\_dir, real\_weights\_dir and the seven directed real small networks; empty and pair have no pair of neighbours) were NetworkX's values alone.

**Expected:** No value: the formula of Lind et al. (2005) and Zhang et al. (2008) that NetworkX documents is stated for undirected graphs, and this catalogue has no directed form of it. Under any reading the number of possible squares is at least the number of squares, so a value of 0 with a square present (G) and a square left uncounted (H) are wrong; the undirected reading of H gives 1.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3), (3, 1), (3, 2)])
print(nx.square_clustering(G)[0])                 # one square counted over -1 possible
H = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3)])
print(nx.square_clustering(H)[0])                 # the square 0-1-3-2 is not counted
print(nx.square_clustering(H.to_undirected())[0])
```

Prints (environment `main`):

```
0
0
1.0
```

**Notes:** NetworkX's closed form (BSD source, square\_clustering) runs on a DiGraph with G.\_adj, the successor sets: a successor u of v is taken to have v as a neighbour (its degree less one, uw\_count) whether or not u links back, the common corners x are counted through x's own successors (the predecessors of v's successors), and x is looked for only among the successors of v's successors. No other tool computes the measure on directed graphs (graphblas-algorithms stops with KeyError 'degrees+'; the definition is declared undefined there), so NetworkX's directed values are not a reference (manifest matching.yaml, square\_clustering).

## F119 VF2++ misses some or all isomorphisms of directed graphs with self-loops {#f119}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use the vf2pp functions on a directed graph with self-loops.

Last tested: 3.7, 2026-12-24.

**Entry:** [Vf2pp](measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: VF2++ misses some or all isomorphisms of directed graphs with self-loops (F119). [Full reason](measures/graph-theory-and-combinatorics/graph_isomorphism.html#why-vf2pp-networkx).

**Observed:** One label-preserving automorphism of the graph of the program, the identity.

**Expected:** 2: the identity and the swap of 0 and 2, which maps every arc onto an arc and keeps the labels. nx.is\_isomorphic with DiGraphMatcher and nauty find both.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(0, 0), (0, 1), (2, 1), (2, 2)])
nx.set_node_attributes(G, {0: 0, 1: 1, 2: 0}, 'label')
same_label = nx.algorithms.isomorphism.categorical_node_match('label', None)
vf2 = nx.algorithms.isomorphism.DiGraphMatcher(G, G, node_match=same_label)
print(len(list(nx.vf2pp_all_isomorphisms(G, G, node_label='label'))), len(list(vf2.isomorphisms_iter())))
```

Prints (environment `main`):

```
1 2
```

**Notes:** In the sweep VF2++ misses isomorphisms to a renumbered copy on 11 of 2218 random digraphs of 2 to 6 nodes with a self-loop and on none of the 782 without; undirected graphs are not affected. It may lose some or all: on 10 nodes with three self-loops it finds one of the two isomorphisms to a renumbered copy, where trying every map and nauty give two, or both, by the order in which the edges are added, and on a real network with 64 self-loops it finds none. NetworkX's source was read (BSD): when a node with a loop is popped while backtracking (isomorphism/vf2pp.py, \_restore\_Tinout\_Di) it is its own successor and ends up in two sets that should be disjoint, T1\_tilde and T1\_in, and the look-ahead then rejects a valid pair. Discarding it from the first set finds both automorphisms here and agreed with DiGraphMatcher on the random digraphs tried.

**Sweep:** the counts over many graphs come from [`F119.py`](data/sweeps/F119.py) (environment `main`), which prints:

```
directed, without a self-loop: 782 random graphs of 2 to 6 nodes, isomorphisms missed on 0, too many on 0
directed, with a self-loop: 2218 random graphs of 2 to 6 nodes, isomorphisms missed on 11, too many on 0
undirected, without a self-loop: 837 random graphs of 2 to 6 nodes, isomorphisms missed on 0, too many on 0
undirected, with a self-loop: 2163 random graphs of 2 to 6 nodes, isomorphisms missed on 0, too many on 0
```

## F120 HITS can return normalized rounding noise instead of the scores, at random from call to call {#f120}

Tool: [scikit-network](tools/sknetwork.html) 0.33.5. Kind: defect. Status: reproduced.

**You are affected if** you use HITS on a graph where few nodes are hubs, or few are authorities: a call can return noise, and the next call the right scores.

Last tested: 0.33.5, 2026-12-24.

**Entry:** [Hits](measures/centrality/hits.html#hits) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: HITS can return normalized rounding noise instead of the scores, at random from call to call (F120). [Full reason](measures/centrality/hits.html#why-hits-sknetwork). Before comparing, our script takes a step (`hits_authorities_networkx`, `hits_hubs_networkx`): divided by its sum. scikit-network itself returns a singular vector of unit length and of either sign: the definition leaves both free.

**Observed:** In some calls with the default solver and not in others node 0, the only authority with two links, gets a score near 0, and the largest score is noise of the size 1e-17 brought to unit length. On an ontology graph the default solver is wrong in some calls too.

**Expected:** The nonnegative leading singular vectors of A: the vector whose nonzero entries are positive

**Reproduction:**

```
import numpy as np
from scipy import sparse
from sknetwork.ranking import HITS

# arcs 1 -> 0, 2 -> 0, 3 -> 4 and 5 -> 6: node 0 is the one authority, with score 1
A = sparse.csr_matrix((np.ones(4), ([1, 2, 3, 5], [0, 0, 4, 6])), shape=(7, 7))
wrong = sum(HITS().fit(A).scores_col_[0] < 0.5 for _ in range(400))
print("some of 400 calls give node 0 less than half:", bool(wrong))
```

Prints (environment `sknetwork`):

```
some of 400 calls give node 0 less than half: True
```

**Notes:** The source was read (BSD): HITS.fit takes the leading singular pair from the solver and flips its sign when more entries are negative than positive, counting entries that are 0 in exact arithmetic but carry rounding residue of either sign. It then clips negative entries to 0, so a vector of the wrong sign becomes its own residue, normalized. The solver starts from a random vector. The signs of hubs and authorities are also chosen apart.

## F121 eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error {#f121}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use eigenvector\_centrality of python-igraph on a directed cycle of more than about 114 nodes.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error (F121); eigenvector\_centrality(directed=False) fails on a directed graph (F242); eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop (F430). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-pyigraph).

**Observed:** With random.seed(1): all ones up to 114 nodes; from 115 nodes an ARPACK error for most lengths, and for 132 to 139 nodes a vector that is 0 at many nodes (67 of the 134 at 134 nodes), with a warning that the graph may not be strongly connected, which it is. The program silences that warning. Other seeds give all ones at 134 nodes.

**Expected:** All ones: a directed cycle is strongly connected, so its Perron root 1 is simple and the eigenvector unique; every other eigenvalue also has modulus 1 (the n-th roots of unity), which is what an iterative solver from a random start cannot separate

**Reproduction:**

```
import random
import warnings
import igraph
warnings.simplefilter('ignore')
n = 134
g = igraph.Graph([(i, (i + 1) % n) for i in range(n)], directed=True)   # every node alike: all ones
random.seed(1)
try:
    x = g.eigenvector_centrality(directed=True, weights=None)
    print("every score equal:", max(x) - min(x) < 1e-6)
except igraph.InternalError:
    print("every score equal: False")
```

Prints (environment `pyigraph`):

```
every score equal: False
```

**Notes:** The value is unique, so this is a wrong value and not another choice. F104 is the same difficulty in the R package. Run as a black box.

## F122 hub\_score and authority\_score on two nodes that share no neighbour return node 0 as the hub, also where it is node 1 {#f122}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use hub\_score or authority\_score on a graph of two nodes that link to no common node, such as one arc 1 -&gt; 0 or a self-loop.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Hits](measures/centrality/hits.html#hits) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: hub\_score and authority\_score on two nodes that share no neighbour return node 0 as the hub, also where it is node 1 (F122). [Full reason](measures/centrality/hits.html#why-hits-pyigraph).

**Observed:** Hubs (1, 0) on every such graph. The authorities are then those of node 0's own links: (0, 0) on 1 -&gt; 0 and on the loop 1 -&gt; 1. On 0 -&gt; 1 and 0 -&gt; 0 the answer is right, and so is every one-arc digraph of three or four nodes that was tried. An undirected graph with loops alone gives (1, 0) for both, as eigenvector\_centrality does (F430). R igraph gives hub 1 and authority NaN at node 0 on 1 -&gt; 0.

**Expected:** Hubs (0, 1) on 1 -&gt; 0 and on 1 -&gt; 1, where node 1 has the only link; authorities (1, 0) and (0, 1). The matrix A A' is diagonal, with one nonzero element at node 1, so the vectors are unique, and a graph with its nodes renamed must give the same values renamed.

**Reproduction:**

```
import random
import igraph
for edges in ([(1, 0)], [(0, 1)], [(1, 1)], [(0, 0)]):      # the second and the fourth are the first and the third with the nodes renamed
    random.seed(1)
    g = igraph.Graph(n=2, edges=edges, directed=True)
    print(edges, g.hub_score(scale=True), g.authority_score(scale=True))
```

Prints (environment `pyigraph`):

```
[(1, 0)] [1.0, 0.0] [0.0, 0.0]
[(0, 1)] [1.0, 0.0] [0.0, 1.0]
[(1, 1)] [1.0, 0.0] [0.0, 0.0]
[(0, 0)] [1.0, 0.0] [1.0, 0.0]
```

**Notes:** Run as a black box.

## F123 average\_shortest\_path\_length has no input check: it does not return on an undirected graph with a negative edge length {#f123}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: limitation. Status: reproduced.

Last tested: 4.6, 2026-12-25.

**Entry:** [Mean distance](measures/paths-and-distances/mean_distance.html#mean_distance) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): Without a pair of distinct nodes joined by a path the mean distance is an empty mean (nan in the entry); graph-tool's average\_shortest\_path\_length returns 0 there. [Full reason](measures/paths-and-distances/mean_distance.html#why-mean_distance-graphtool).

**Observed:** no return (the call has to be killed)

**Expected:** an error, as the other distance functions of the library raise for a negative length (or a declared negative cycle: a negative edge of an undirected graph is one)

**Reproduction:**

```
import multiprocessing as mp
import graph_tool.all as gt

g = gt.Graph(directed=False)  # the path 0 - 1 - 2 with lengths 1 and -1
w = g.new_ep('double')
for a, b, x in [(0, 1, 1.0), (1, 2, -1.0)]:
    w[g.add_edge(a, b)] = x
p = mp.get_context('fork').Process(target=gt.average_shortest_path_length, args=(g,), kwargs={'weights': w})
p.start()
p.join(20)
print('average_shortest_path_length:', 'no answer within 20 s' if p.is_alive() else 'ended')
p.kill()
try:
    print('diameter:', gt.diameter(g, weights=w))
except ValueError as e:
    print('diameter:', e)
```

Prints (environment `graph-tool`):

```
average_shortest_path_length: no answer within 20 s
diameter: The edge weights must be non-negative.
```

**Notes:** Seen on an undirected network with 836 negative weights. The documentation names no limit on the sign. The library's other distance functions raise.

## F124 All-pairs weighted shortest distance writes the largest double, not inf, for an unreachable pair {#f124}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use shortest\_distance between all pairs with weights and test for inf.

Last tested: 4.6, 2026-12-25.

**Entry:** [Distances](measures/paths-and-distances/geodesic_distances.html#distances) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: All-pairs weighted shortest distance writes the largest double, not inf, for an unreachable pair (F124). [Full reason](measures/paths-and-distances/geodesic_distances.html#why-distances-graphtool).

**Observed:** 1.7976931348623157e+308 (DBL\_MAX) for the unreachable pair

**Expected:** inf, as the documentation states for floating point types and as the single-source form returns.

**Reproduction:**

```
import graph_tool.all as gt

g = gt.Graph(directed=True)
e = g.add_edge(0, 1)
w = g.new_ep('double')
w[e] = 1.5
# node 1 reaches no other node
print('all pairs, row of node 1:', *[float(x) for x in gt.shortest_distance(g, weights=w)[1]])
print('from node 1:', *[float(x) for x in gt.shortest_distance(g, source=1, weights=w)])
```

Prints (environment `graph-tool`):

```
all pairs, row of node 1: 1.7976931348623157e+308 0.0
from node 1: inf 0.0
```

**Notes:** The documentation: "If there is no path between two vertices, the computed distance will correspond to the maximum value allowed by the value type of dist\_map, or inf in case of floating point types". Every disconnected weighted network compared shows it. Run as a black box.

## F125 Bellman-Ford search reports an undirected graph with a negative edge as minimized {#f125}

Tool: [graph-tool](tools/graphtool.html) 4.1. Kind: defect. Status: reproduced.

**You are affected if** you use bellman\_ford\_search of graph-tool 4.1 on an undirected graph with a negative edge (4.6 is right; 4.2 to 4.5 were not run).

Last tested: 4.6, 2026-12-25. **Fixed in 4.6:** the program prints minimized: False, and so did every random undirected graph tried with a negative edge that the source reaches, where 4.1 said True on many; graph-tool 4.2 to 4.5 were not run, so the repair may be older.

**Entry:** [Paths negative](measures/paths-and-distances/shortest_paths.html#paths_negative) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Bellman-Ford search reports an undirected graph with a negative edge as minimized (F125, fixed in 4.6). [Full reason](measures/paths-and-distances/shortest_paths.html#why-paths_negative-graphtool).

**Observed:** minimized = True, with distances that are neither shortest-path lengths nor stable

**Expected:** minimized = False ('True if all edges were successfully minimized, or False if there is a negative loop in the graph'), as for the two-node graph and as gt.find\_negative\_cycle finds

**Reproduction:**

```
import graph_tool.all as gt

g = gt.Graph(directed=False)  # the path 0 - 1 - 2; the edge 1 - 2 of length -0.5 walked both ways is a negative cycle
w = g.new_ep('double')
for a, b, x in [(0, 1, 1.0), (1, 2, -0.5)]:
    w[g.add_edge(a, b)] = x
ok, dist, _ = gt.bellman_ford_search(g, g.vertex(0), w)
print('minimized:', bool(ok), 'distances:', *[float(dist[v]) for v in range(3)])
print('d(2) - 0.5 =', float(dist[2]) - 0.5, 'is below d(1) =', float(dist[1]))
```

Prints (environment `graph-tool`):

```
minimized: True distances: 0.0 0.0 -0.5
d(2) - 0.5 = -1.0 is below d(1) = 0.0
```

Prints with 4.6:

```
minimized: False distances: 0.0 0.0 -0.5
d(2) - 0.5 = -1.0 is below d(1) = 0.0
```

**Notes:** A negative edge of an undirected graph is a negative cycle: it can be walked back and forth. gt.find\_negative\_cycle finds it on the same graph. Run as a black box.

## F126 Counting shortest paths on a weighted graph misses paths {#f126}

Tool: [graph-tool](tools/graphtool.html) 4.1. Kind: defect. Status: reproduced.

**You are affected if** you use count\_shortest\_paths of graph-tool 4.1 with weights (4.6 is right; 4.2 to 4.5 were not run).

Last tested: 4.6, 2026-12-25. **Fixed in 4.6:** the program counts 2 paths, and all counts from one node were exact on the random weighted graphs tried, where 4.1 was wrong on some; graph-tool 4.2 to 4.5 were not run, so the repair may be older.

**Entry:** [Paths count](measures/paths-and-distances/path_counts.html#paths_count) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Counting shortest paths on a weighted graph misses paths (F126, fixed in 4.6); The count of shortest paths is 0 where a cycle of length 0 lies on the way (F407). [Full reason](measures/paths-and-distances/path_counts.html#why-paths_count-graphtool).

**Observed:** 1

**Expected:** 2, the number of paths all\_shortest\_paths lists and the sum of the predecessors' counts

**Reproduction:**

```
import graph_tool.all as gt

g = gt.Graph(directed=False)
w = g.new_ep('double')
for a, b, x in [(0, 6, 2), (1, 2, 2), (1, 7, 4), (2, 3, 5), (3, 4, 1), (3, 6, 1), (4, 5, 1), (5, 7, 1)]:
    w[g.add_edge(a, b)] = x
print('count_shortest_paths:', int(gt.count_shortest_paths(g, 0, 1, weights=w)))
paths = sorted([int(v) for v in p] for p in gt.all_shortest_paths(g, 0, 1, weights=w))
print('all_shortest_paths:', len(paths))
for p in paths:
    print(*p, 'length', sum(float(w[g.edge(a, b)]) for a, b in zip(p, p[1:])))
```

Prints (environment `graph-tool`):

```
count_shortest_paths: 1
all_shortest_paths: 2
0 6 3 2 1 length 10.0
0 6 3 4 5 7 1 length 10.0
```

Prints with 4.6:

```
count_shortest_paths: 2
all_shortest_paths: 2
0 6 3 2 1 length 10.0
0 6 3 4 5 7 1 length 10.0
```

**Notes:** The program is the smallest subgraph of a weighted network that keeps the miss; on the whole network one count is 2 where 8 is right. The count without weights agrees with the definition. Run as a black box.

## F127 wiener\_index has no input check: a negative edge length in an undirected graph exhausts memory and ends the process {#f127}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: limitation. Status: reproduced.

Last tested: 4.6, 2026-12-25.

**Entry:** [Index](measures/paths-and-distances/wiener_index.html#dm_index) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): One node (or none) has no pair to average over: 0/0, nan. graph-tool gives 0. [Full reason](measures/paths-and-distances/wiener_index.html#why-dm_index-graphtool).

**Observed:** unbounded memory use, then std::bad\_alloc and abort (not a Python exception)

**Expected:** a ValueError, as the library's other distance functions raise for a negative length (a negative edge of an undirected graph is a negative cycle, so distances are not defined)

**Reproduction:**

```
import multiprocessing as mp
import os
import resource
import graph_tool.all as gt

g = gt.Graph(directed=False)  # the path 0 - 1 - 2 with lengths 1 and -1
w = g.new_ep('double')
for a, b, x in [(0, 1, 1.0), (1, 2, -1.0)]:
    w[g.add_edge(a, b)] = x


def limited():
    os.dup2(os.open(os.devnull, os.O_WRONLY), 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (3 * 10**9, 3 * 10**9))
    gt.wiener_index(g, weights=w)


p = mp.get_context('fork').Process(target=limited)
p.start()
p.join()
print('wiener_index with 3 GB of address space: the process ends by signal', -p.exitcode)
try:
    print('diameter:', gt.diameter(g, weights=w))
except ValueError as e:
    print('diameter:', e)
```

Prints (environment `graph-tool`):

```
wiener_index with 3 GB of address space: the process ends by signal 6
diameter: The edge weights must be non-negative.
```

**Notes:** Seen on an undirected network with 836 negative weights, where it ended the process. F123 is the same missing check in average\_shortest\_path\_length.

## F128 VF2 finds no isomorphism of an undirected graph with a self-loop onto itself {#f128}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you search for isomorphisms with subgraph\_isomorphism on undirected graphs with self-loops.

Last tested: 4.6, 2026-12-25.

**Entry:** [Vf2pp](measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: VF2 finds no isomorphism of an undirected graph with a self-loop onto itself (F128). [Full reason](measures/graph-theory-and-combinatorics/graph_isomorphism.html#why-vf2pp-graphtool).

**Observed:** 0 mappings

**Expected:** 1 (the identity), as for the directed graphs and as gt.isomorphism reports

**Reproduction:**

```
import graph_tool.all as gt

for directed in (False, True):
    g = gt.Graph(directed=directed)  # one node and its self-loop: the identity is an isomorphism
    g.add_edge(0, 0)
    found = gt.subgraph_isomorphism(g.copy(), g, subgraph=False)
    print('directed' if directed else 'undirected', 'mappings:', len(found), 'isomorphism:', bool(gt.isomorphism(g, g.copy())))
```

Prints (environment `graph-tool`):

```
undirected mappings: 0 isomorphism: True
directed mappings: 1 isomorphism: True
```

**Notes:** In the sweep the number of isomorphisms to a renumbered copy is wrong on all 1345 undirected random graphs of up to 6 nodes with a self-loop, where graph-tool gives 0, and right on the 655 undirected ones without a self-loop and on every directed one. Run as a black box.

**Sweep:** the counts over many graphs come from [`F128.py`](data/sweeps/F128.py) (environment `graph-tool`), which prints:

```
directed, without a self-loop: 688 random graphs of up to 6 nodes, a wrong number on 0, no isomorphism found on 0
directed, with a self-loop: 1312 random graphs of up to 6 nodes, a wrong number on 0, no isomorphism found on 0
undirected, without a self-loop: 655 random graphs of up to 6 nodes, a wrong number on 0, no isomorphism found on 0
undirected, with a self-loop: 1345 random graphs of up to 6 nodes, a wrong number on 1345, no isomorphism found on 1345
```

## F129 The terms transitive, intransitive and nodecovrange of a directed network are not what their help pages describe {#f129}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: defect. Status: reproduced.

**You are affected if** you fit or read ergm models with transitive or nodecovrange on a directed network, or intransitive where a triad holds several open two-paths.

Last tested: 4.12.0, 2026-12-24.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** On the complete directed network of five nodes, transitive 60 (the ttriple statistic) and nodecovrange 88. On a directed 7-cycle, whose seven connected triads are of type 021C, intransitive is 7 and agrees with the page, and nodecovrange is 0 because every node has one in-neighbour and one out-neighbour. Where a triad holds several open two-paths, intransitive counts each of them.

**Expected:** transitive 10 and nodecovrange 44. The help page of transitive: the number of triads of type 120D, 030T, 120U or 300, with "Note the distinction from the ttriple term"; of intransitive: the number of triads of type 111D, 201, 111U, 021C or 030C; of nodecovrange: the sum over the nodes of the range of their neighbours' values. On the complete network each of the C(5, 3) = 10 triads is of type 300, and the ranges over the other four nodes are 7 + 10 + 10 + 7 + 10 = 44.

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
m <- matrix(1, 5, 5); diag(m) <- 0      # the complete directed network of five nodes
nw <- network(m, directed = TRUE)
x <- (7 * (0:4)) %% 11
nw %v% "x" <- x
cat("transitive:", summary(nw ~ transitive), "\n")
cat("triads of type 120D, 030T, 120U or 300:", sum(summary(nw ~ triadcensus)[c("triadcensus.120D", "triadcensus.030T", "triadcensus.120U", "triadcensus.300")]), "\n")
cat("nodecovrange:", summary(nw ~ nodecovrange("x")), "\n")
cat("sum of the ranges of the neighbours' values:", sum(sapply(1:5, function(i) diff(range(x[-i])))), "\n")
```

Prints (environment `r`):

```
transitive: 60
triads of type 120D, 030T, 120U or 300: 10
nodecovrange: 88
sum of the ranges of the neighbours' values: 44
```

**Notes:** The values fit other statistics: transitive the number of transitive triples, intransitive the number of open two-paths i -&gt; j -&gt; k without i -&gt; k, nodecovrange the range over the in-neighbours plus the range over the out-neighbours. The help pages were read in the installed package. Run as a black box.

## F130 TSPLIBImporter rounds the degrees of GEO coordinates to the nearest integer {#f130}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: convention. Status: reproduced.

Last tested: 1.5.3, 2026-12-24.

**Entry:** [TSPLIB read and write](measures/input-and-output/graph_markup_io.html#io_tsplib) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): F130: the importer takes the degrees as the nearest integer of the coordinate, so 39.57 (39 degrees 57 minutes) is read as 40 degrees less 43 minutes. [Full reason](measures/input-and-output/graph_markup_io.html#why-io_tsplib-jgrapht).

**Observed:** 492 for the first two cities of ulysses16; 466, 416 and 473 for the pairs (1, 3), (2, 4) and (3, 4) of its first four cities.

**Expected:** 509, 501, 474 and 541. A GEO coordinate is DDD.MM, so 39.57 is 39 degrees 57 minutes; the importer takes the nearest integer, 40, as the degrees and -43 as hundredths of minutes.

**Reproduction:**

```
import java.io.StringReader;
import org.jgrapht.graph.*;
import org.jgrapht.nio.tsplib.TSPLIBImporter;

public class Repro {
    static double rad(double x, boolean nearest) {   // DDD.MM, degrees and minutes
        int deg = (int) (nearest ? Math.rint(x) : x);
        return 3.141592 * (deg + 5.0 * (x - deg) / 3.0) / 180.0;
    }
    static int geo(double[] a, double[] b, boolean nearest) {   // the GEO distance of TSPLIB 95
        double q1 = Math.cos(rad(a[1], nearest) - rad(b[1], nearest));
        double q2 = Math.cos(rad(a[0], nearest) - rad(b[0], nearest));
        double q3 = Math.cos(rad(a[0], nearest) + rad(b[0], nearest));
        return (int) (6378.388 * Math.acos(0.5 * ((1.0 + q1) * q2 - (1.0 - q1) * q3)) + 1.0);
    }
    public static void main(String[] args) {
        String text = "NAME: ulysses2\nTYPE: TSP\nDIMENSION: 2\nEDGE_WEIGHT_TYPE: GEO\nNODE_COORD_SECTION\n"
            + "1 38.24 20.42\n2 39.57 26.15\nEOF\n";
        SimpleWeightedGraph<Integer, DefaultWeightedEdge> g = new SimpleWeightedGraph<>(DefaultWeightedEdge.class);
        int[] next = {0};
        g.setVertexSupplier(() -> next[0]++);
        new TSPLIBImporter<Integer, DefaultWeightedEdge>().importGraph(g, new StringReader(text));
        System.out.println("importer: " + g.getEdgeWeight(g.edgeSet().iterator().next()));
        double[] a = {38.24, 20.42}, b = {39.57, 26.15};
        System.out.println("degrees rounded to the nearest integer: " + geo(a, b, true));
        System.out.println("degrees cut to their integer part: " + geo(a, b, false));
    }
}
```

Prints (environment `jgrapht`):

```
importer: 492.0
degrees rounded to the nearest integer: 492
degrees cut to their integer part: 509
```

**Notes:** The TSPLIB 95 document writes deg = nint(x), and its PostScript edition calls nint "the C truncation function", while the library's FAQ describes a rounding nint; the published tours settle which is meant. With the integer part the published optimal tours of the library's five GEO instances have their published lengths (ulysses16 6859, ulysses22 7013, gr96 55209, gr202 40160, gr666 294358); with the nearest integer they are 6917, 7117, 55500, 41620 and 296748. scripts/tests/test\_definition\_domains.py checks ulysses16; oracle output harness/golden/jgrapht/pair/io\_tsplib\_geo.csv. Coordinates whose minutes are below 50 are not affected.

## F131 Weighted average neighbor degree ignores the weights on a multigraph, but divides by them {#f131}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use average\_neighbor\_degree with weight on a MultiGraph or MultiDiGraph.

Last tested: 3.7, 2026-12-24.

**Entry:** [Average neighbor degree](measures/mixing-and-assortativity/average_neighbor_degree.html#avg_nbr_deg) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted average neighbor degree ignores the weights on a multigraph, but divides by them (F131); The mean degree of a node's neighbours counts an undirected self-loop once in the sum and twice in the divisor (F211). [Full reason](measures/mixing-and-assortativity/average_neighbor_degree.html#why-avg_nbr_deg-networkx).

**Observed:** the sum of the neighbours' degrees without weights, divided by the weighted degree

**Expected:** the sum over edges of weight x degree of the neighbour, divided by the weighted degree, as on the same network held as a Graph

**Reproduction:**

```
import networkx as nx
edges = [(0, 1, 5), (0, 2, 1), (2, 3, 1)]
M = nx.MultiGraph()
M.add_weighted_edges_from(edges)
G = nx.Graph()
G.add_weighted_edges_from(edges)
for H in (M, G):  # the same network, without parallel edges, as a multigraph and as a graph
    print(sorted(nx.average_neighbor_degree(H, weight='weight').items()))
    print(sorted(nx.average_degree_connectivity(H, weight='weight').items()))
```

Prints (environment `main`):

```
[(0, 0.5), (1, 0.4), (2, 1.5), (3, 2.0)]
[(1, 0.6666666666666666), (2, 0.75)]
[(0, 1.1666666666666667), (1, 2.0), (2, 1.5), (3, 2.0)]
[(1, 2.0), (2, 1.25)]
```

**Notes:** NetworkX's source was read (BSD): the weight is looked up in the dictionary from edge key to edge data, not in an edge's data, so the default of 1 is used. In the sweep that rule gives NetworkX's values on all 1000 random multigraphs with weights, and the definition gives others on 983 of them.

**Sweep:** the counts over many graphs come from [`F131.py`](data/sweeps/F131.py) (environment `main`), which prints:

```
random multigraphs of 2 to 8 nodes with weights 1 to 5: 1000
some value other than the definition's: 983
some value other than the rule's: 0
```

## F132 is\_distance\_regular is False and intersection\_array raises for every cycle of 26 or more nodes {#f132}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you test a cycle of 26 or more nodes, or another graph of degree 2 and large diameter.

Last tested: 3.7, 2026-12-24.

**Entry:** [Intersection](measures/graph-theory-and-combinatorics/intersection_array.html#st_intersection) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: is\_distance\_regular is False and intersection\_array raises for every cycle of 26 or more nodes (F132). [Full reason](measures/graph-theory-and-combinatorics/intersection_array.html#why-st_intersection-networkx).

**Observed:** True for the cycles of up to 25 nodes, False from 26 nodes on; intersection\_array raises NetworkXError for the same graphs.

**Expected:** True, with the intersection array b = (2, 1, ..., 1), c = (1, ..., 1, 2) for n even and b = (2, 1, ..., 1), c = (1, ..., 1) for n odd. Every cycle is distance-regular: for two nodes at distance i, the numbers of neighbours of one at distance i - 1 and i + 1 from the other depend on i alone.

**Reproduction:**

```
import networkx as nx
for n in (25, 26):  # every cycle is distance-regular
    C = nx.cycle_graph(n)
    try:
        array = nx.intersection_array(C)
    except nx.NetworkXError as e:
        array = e
    print(n, nx.is_distance_regular(C), array)
```

Prints (environment `main`):

```
25 True ([2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1])
26 False Graph is not distance regular.
```

**Notes:** The source (algorithms/distance\_regular.py, BSD) stops with the error once a distance exceeds 8 log2(n) / 3. The diameter of a cycle is floor(n / 2): 12 against 12.38 at 25 nodes, 13 against 12.53 at 26. The comment there takes the bound from Theorem 1.5 of doi:10.1016/j.ejc.2004.07.004 for every distance-regular graph; the cycles, whose diameter grows as n / 2, exceed it, so it cannot be applied to graphs of degree 2.

## F133 node\_degree\_xy(nodes=...) leaves out the edges that go to a node outside the set {#f133}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use node\_degree\_xy, degree\_mixing\_dict, degree\_mixing\_matrix or degree\_assortativity\_coefficient with the argument nodes.

Last tested: 3.7, 2026-12-24.

**Entry:** [Mixing](measures/mixing-and-assortativity/mixing_matrix.html#mixing) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: node\_degree\_xy(nodes=...) leaves out the edges that go to a node outside the set (F133). [Full reason](measures/mixing-and-assortativity/mixing_matrix.html#why-mixing-networkx).

**Observed:** No pair on the path 0 - 1 - 2 - 3 with nodes = \[0, 2\]: every edge joins a node of the set to one outside it. degree\_mixing\_dict is empty too, while node\_attribute\_xy gives the three pairs.

**Expected:** (1, 2), (2, 2), (2, 1): "for each edge in G incident to a node in nodes", as the documentation of both functions says.

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(4)
nx.set_node_attributes(G, 1, 'x')
print(list(nx.node_degree_xy(G, nodes=[0, 2])))     # an edge only when both ends are in the set
print(len(list(nx.node_attribute_xy(G, 'x', nodes=[0, 2]))))    # every edge from a node of the set
```

Prints (environment `main`):

```
[]
3
```

**Notes:** NetworkX's source was read (BSD): node\_degree\_xy keeps a neighbour only if it is in nodes; degree\_mixing\_matrix, degree\_assortativity\_coefficient and average\_neighbor\_degree build on it. That numeric\_assortativity\_coefficient drops the edges to values no node of the set holds is documented ("only for attributes of nodes in container") and is not part of this.

## F134 simrank\_similarity at its default tolerance of 1e-4 is up to 8.5e-4 from the SimRank fixed point {#f134}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Simrank](measures/graph-theory-and-combinatorics/simrank.html#simrank) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** against the fixed point of Jeh and Widom's equations (iterated until no entry moves by 1e-15), the default call is up to 8.5e-4 off on the fixtures (gnp\_und\_sparse; 7.6e-4 on the weighted form, 8.5e-4 through the pairwise code path), and 4.7e-4 off at the pair (9, 1) of a ten-node path

**Expected:** the fixed point; the iteration contracts the largest entry by the importance factor c = 0.9, so an iterate whose last step was at most t is within c t / (1 - c) = 9 t of it. NetworkX's rule (numpy.allclose with atol = tolerance, or \|new - old\| &lt;= tolerance (1 + \|old\|) in the pairwise path) allows a last step of up to 1.09e-4 and 1.9e-4, hence 9.81e-4 and 1.71e-3

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(10)
for t in (1e-4, 1e-14):  # the default tolerance, and the fixed point
    print(f'{t:g}', nx.simrank_similarity(G, tolerance=t, max_iterations=10000)[9][1])
```

Prints (environment `main`):

```
0.0001 0.18475440508174384
1e-14 0.18522024000986825
```

**Notes:** NetworkX's source was read (BSD). Its documentation describes tolerance as the error tolerance used to check convergence and states the rule (no similarity value changes by more than it), so the behaviour is as documented; the distance from the value SimRank defines is nine times larger than the parameter suggests. The harness holds NetworkX to the derived bound (manifest similarity.yaml: simrank, simrank\_weighted, simrank\_pairwise) and to 1e-11 where it is asked for tolerance 1e-13 (simrank\_converged)

References: [jeh2002simrank](references.html#jeh2002simrank)

## F135 harmonic\_function and local\_and\_global\_consistency stop after a fixed number of steps, 30 by default {#f135}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Label spreading](measures/communities/label_spreading.html#nxo_label_spreading) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): NetworkX runs 30 steps of F &lt;- P F + B from F = 0 and takes the largest score of each node; a node that no seed has reached by then has every score 0 and is given the first class (finding F135). [Full reason](measures/communities/label_spreading.html#why-nxo_label_spreading-networkx).

**Observed:** On a path of 41 nodes whose first node is the only seed of class b, beside an isolated seed of class a, the default call labels the last eleven nodes of the path a: after 30 steps their scores are all 0 and the largest of equal scores is the first class. With max\_iter = 1000 every node of the path is b. An isolated node without a label is given the first class as well (node 3 above). On the fixtures: harmonic\_function differs from the harmonic function at node 6 of two\_triangles\_isolate, node 1 of multi\_loops\_und and nodes 22, 46 and 51 of gnp\_und\_sparse (all out of reach of a seed); local\_and\_global\_consistency(alpha = 0.9, max\_iter = 12) differs from the closed form at 11 of 77 nodes of les\_miserables, 6 of 200 of activsg200, 4 of 50 of weighted\_und and 1 of 40 of uniform\_weights

**Expected:** the closed forms of the papers the functions cite: the harmonic function f\_u = (D\_uu - W\_uu)^-1 W\_ul f\_l (Zhu, Ghahramani and Lafferty 2003), which is b on the whole path and has no value on a component without a seed; and F\* = (I - alpha S)^-1 Y (Zhou et al. 2004), the limit of the iteration and not its twelfth step

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_node(0, label='a')
nx.add_path(G, range(1, 42))
G.nodes[1]['label'] = 'b'
# the label b is the only one on the path, so every node of the path is b
print(''.join(nx.node_classification.harmonic_function(G)))
print(''.join(nx.node_classification.harmonic_function(G, max_iter=1000)))
```

Prints (environment `main`):

```
abbbbbbbbbbbbbbbbbbbbbbbbbbbbbbaaaaaaaaaaa
abbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
```

**Notes:** NetworkX's source was read (BSD): both functions run max\_iter steps with no convergence test and take the argmax of the scores, which is index 0 where all are 0. The number of steps is a documented parameter, so the function does what it says; the result does not say that it has not converged, and a node out of reach of every seed gets a class.

References: [zhu2003semi](references.html#zhu2003semi), [zhou2004learning](references.html#zhou2004learning)

## F136 bethe\_hessian\_matrix's default regularizer is without the square root of the papers it cites {#f136}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Bethe hessian](measures/matrices-and-spectra/bethe_hessian.html#gm_bethe_hessian) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** with r left out the function takes r = sum d^2 / sum d - 1 (1.25 on the degree sequence 3, 2, 2, 1, 0 of its own documentation: the isolated node's diagonal entry r^2 - 1 is 0.5625), and its documentation gives that ratio as the default 'r\_m' with a reference to Le and Levina

**Expected:** r\_m = sqrt(sum d^2 / sum d - 1) (Le and Levina 2015, section 3.2; Saade, Krzakala and Zdeborova 2014 take the square root of the mean degree of their model): 1.118 there, and 0.25 on that diagonal. The two agree only where sum d^2 / sum d is 1 or 2 (r = 0 or 1: a perfect matching, a 2-regular graph)

**Reproduction:**

```
import networkx as nx
G = nx.havel_hakimi_graph([3, 2, 2, 1, 0])
# an isolated node's diagonal entry is r^2 - 1
print(nx.bethe_hessian_matrix(G).toarray()[4, 4])
d = [k for _, k in G.degree()]
r = (sum(k * k for k in d) / sum(d) - 1) ** 0.5  # the paper's regularizer
print(nx.bethe_hessian_matrix(G, r=r).toarray()[4, 4])
```

Prints (environment `main`):

```
0.5625
0.2500000000000002
```

**Notes:** NetworkX's source was read (BSD): `r = sum(d**2 ...) / sum(d ...) - 1`. The function does what its documentation says, so a caller who passes r is unaffected; the default is not the regularizer of the references it names, and at it the spectrum does not have the properties those papers prove. The reference outputs pass the papers' r (manifest entries gm\_bethe\_hessian and gm\_bethe\_hessian\_weighted), where NetworkX's matrix equals the definition's

References: [le2015estimating](references.html#le2015estimating), [saade2014spectral](references.html#saade2014spectral)

## F137 Weighted betweenness compares float path lengths exactly, so ties are lost or found by rounding {#f137}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use weighted betweenness with lengths that are not whole numbers, on a graph where two paths can tie, a street grid for example.

Last tested: 3.7, 2026-12-25.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness compares float path lengths exactly, so ties are lost or found by rounding (F137). [Full reason](measures/centrality/betweenness.html#why-betweenness-networkx).

**Observed:** With the lengths 1, 2, 3, 3, 3 divided by 10: 1.0, 1.25, 1.25, 0.75, 1.0 at nodes 0 to 4 of a 5-cycle.

**Expected:** 1.5, 2.0, 1.5, 0.5, 0.5, NetworkX's own values with the lengths 1, 2, 3, 3, 3: dividing every length by 10 changes no shortest path.

**Reproduction:**

```
import networkx as nx
for s in (10, 1):  # the same graph with lengths in tenths and in whole numbers
    G = nx.Graph()
    for u, v, w in [(0, 1, 1), (1, 2, 2), (2, 4, 3), (0, 3, 3), (3, 4, 3)]:
        G.add_edge(u, v, weight=w / s)
    print(sorted(nx.betweenness_centrality(G, weight='weight', normalized=False).items()))
```

Prints (environment `main`):

```
[(0, 1.0), (1, 1.25), (2, 1.25), (3, 0.75), (4, 1.0)]
[(0, 1.5), (1, 2.0), (2, 1.5), (3, 0.5), (4, 0.5)]
```

**Notes:** 0.1 + 0.2 + 0.3 rounds to 0.6000000000000001 in one direction and to 0.6 in the other, so one pair of nodes counts two shortest paths from one end and one from the other. The quarters cannot arise from any reading of the lengths, decimal or as stored in double precision, so the value is wrong and not a matter of which ties one accepts. python-igraph gives the whole-number values with either set of lengths. On a power network of 2,000 nodes with lengths of five decimals one node gets 548153 for 548175.5. The same cause as F001. Lengths scaled to whole numbers avoid it.

## F138 pagerank, eigenvector\_centrality, katz\_centrality and hits stop on the size of the last step, so the result is off the fixed point by more than tol {#f138}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [PageRank by NetworkX's iteration](measures/centrality/pagerank.html#nxp_pagerank) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** On the small fixtures, against the exact fixed points (linear solves and eigenvectors with a certified error below 1e-13): pagerank at tol = 1e-6 is up to 1.6e-4 off on one element (bea\_use71, 71 nodes); eigenvector\_centrality at tol = 1e-6 up to 2.3e-5 (gnp\_und\_sparse); katz\_centrality at tol = 1e-6 up to 1.2e-7 normalized and 1.6e-6 not normalized (weighted\_und); hits at tol = 1e-8 up to 1.6e-9 (go\_slim). On the barbell graph of two 20-cliques and a 20-node path the PageRank vector is 2.8e-4 from the exact one in the 1-norm, where n tol = 6e-5

**Expected:** the fixed point; the stopping rule (the 1-norm of the last step below n tol, below tol for hits) bounds the distance from it only through the graph: alpha n tol / (1 - alpha) for PageRank, and for the others a factor that grows without limit as alpha rho approaches 1 or the gap at the leading eigenvalue closes

**Reproduction:**

```
import math
import networkx as nx
import numpy as np
G = nx.barbell_graph(20, 20)
n = len(G)
A = nx.to_numpy_array(G)
exact = np.linalg.solve(np.eye(n) - 0.85 * (A / A.sum(1)[:, None]).T, np.full(n, 0.15 / n))
x = nx.pagerank(G)
print('pagerank: 1-norm of the error', f'{sum(abs(x[v] - exact[v]) for v in G):.3e}', 'n tol', f'{n * 1e-6:.0e}')
G = nx.path_graph(16)
x = nx.eigenvector_centrality(G)
v = np.array([math.sin(math.pi * (i + 1) / 17) for i in range(16)])
v /= np.linalg.norm(v)
print('eigenvector: largest error', f'{max(abs(x[i] - v[i]) for i in range(16)):.3e}', 'tol', f'{1e-6:.0e}')
```

Prints (environment `main`):

```
pagerank: 1-norm of the error 2.810e-04 n tol 6e-05
eigenvector: largest error 1.368e-05 tol 1e-06
```

**Notes:** NetworkX's source was read (BSD): each function compares the 1-norm of the last step with n tol (tol for hits). The documentation of pagerank states the rule ("a tolerance of len(G) \* tol"). The measured distances are inside the bound the rule leaves on each graph, at most 0.49 of it. For PageRank a call with tol divided by the number of nodes gives a bound that does not grow with the graph: at n \* tol = 1e-13 the error is at most 5.6e-13 on 2,000 and 4,000 nodes at damping 0.85. The same rule leaves no value at all where the iteration has not met it within max\_iter steps (PowerIterationFailedConvergence).

## F139 average\_degree\_connectivity of a directed graph, with the default source and target in+out, sums over successors only and divides by the total degree {#f139}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use average\_degree\_connectivity on a directed graph without setting source.

Last tested: 3.7, 2026-12-24.

**Entry:** [Average degree connectivity](measures/mixing-and-assortativity/average_neighbor_degree.html#avg_deg_conn) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: average\_degree\_connectivity of a directed graph, with the default source and target in+out, sums over successors only and divides by the total degree (F139); average\_degree\_connectivity with weights returns a mean over edges, not the mean over the nodes of degree k that its documentation describes (F390). [Full reason](measures/mixing-and-assortativity/average_neighbor_degree.html#why-avg_deg_conn-networkx).

**Observed:** k\_nn(1) = 1.0 and k\_nn(2) = 0.5 on the arcs 0 -&gt; 1, 2 -&gt; 0. Node 0 (total degree 2) is credited with its successor 1 alone, of degree 1: 1 / 2. Nodes 1 and 2 (total degree 1): node 1 has no successor, 0 / 1, and node 2 has the successor 0, 2 / 1; their mean is 1.0.

**Expected:** k\_nn(1) = 2 and k\_nn(2) = 1, the average degree of the neighbours of the nodes of degree k: nodes 1 and 2 each have the one neighbour 0, of degree 2, and node 0 has the neighbours 1 and 2, each of degree 1.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(0, 1), (2, 0)])
print(sorted(nx.average_degree_connectivity(G).items()))
# source and target in+out: the total degree of every neighbour, predecessors too
total = dict(G.degree())
out = {}
for v in G:
    out.setdefault(total[v], []).append(sum(total[u] for u in nx.all_neighbors(G, v)) / total[v])
print(sorted((k, sum(x) / len(x)) for k, x in out.items()))
```

Prints (environment `main`):

```
[(1, 1.0), (2, 0.5)]
[(1, 2.0), (2, 1.0)]
```

**Notes:** The documentation calls source the degree used for the source node and N(i) the neighbours of i, and does not say that these are the successors. If they are, the sum has to be divided by the number of successors: a sum over the successors divided by in-degree plus out-degree is no average under any reading. NetworkX's source was read (BSD): the neighbours come from G.neighbors (successors) whatever source says, while the divisor follows source. With source = 'out' or 'in' and the matching target the values are right.

References: [pastorsatorras2001dynamical](references.html#pastorsatorras2001dynamical)

## F140 Exact weighted diameter is cut to a whole number {#f140}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use Diameter with weights that are not whole numbers.

Last tested: 11.3, 2026-12-24.

**Entry:** [Diameter](measures/paths-and-distances/diameter.html#diameter) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Exact weighted diameter is cut to a whole number (F140). [Full reason](measures/paths-and-distances/diameter.html#why-diameter-networkit).

**Observed:** 3 on the path of lengths 1.5 and 2.25, 0 on one edge of length 0.5, 12 on two edges of length 6.25; 1 on the path of lengths 0.7, 0.6, 0.7

**Expected:** 3.75, 0.5 and 12.5: the largest shortest-path distance, which NetworKit's own APSP gives; 2 on the path of lengths 0.7, 0.6, 0.7

**Reproduction:**

```
import networkit as nk
g = nk.Graph(3, weighted=True)      # the path 0 - 1 - 2 with lengths 1.5 and 2.25
g.addEdge(0, 1, 1.5)
g.addEdge(1, 2, 2.25)
d = nk.distance.Diameter(g, algo=nk.distance.DiameterAlgo.EXACT)
d.run()
apsp = nk.distance.APSP(g)
apsp.run()
print('Diameter:', d.getDiameter()[0])
print('the largest distance of APSP:', max(max(row) for row in apsp.getDistances()))
h = nk.Graph(4, weighted=True)      # the path 0 - 1 - 2 - 3 with lengths 0.7, 0.6, 0.7: 2 exactly
for a, b, w in ((0, 1, 0.7), (1, 2, 0.6), (2, 3, 0.7)):
    h.addEdge(a, b, w)
e = nk.distance.Diameter(h, algo=nk.distance.DiameterAlgo.EXACT)
e.run()
print('Diameter:', e.getDiameter()[0], 'the sum in doubles:', 0.7 + 0.6 + 0.7)
```

Prints (environment `networkit`):

```
Diameter: 3
the largest distance of APSP: 3.75
Diameter: 1 the sum in doubles: 1.9999999999999998
```

**Notes:** The sum in double precision is what is cut, not the exact distance: 0.7 + 0.6 + 0.7 is 1.9999999999999998 in doubles, so NetworKit returns 1 where the diameter is 2. A Dijkstra search in doubles from each source, its largest distance cut to a whole number, gives NetworKit's value on all 1500 random graphs of the sweep, of 2 to 7 nodes with lengths in tenths; it is not the diameter on 1326 of them. The documentation gives float as the type of the result.

**Sweep:** the counts over many graphs come from [`F140.py`](data/sweeps/F140.py) (environment `networkit`), which prints:

```
connected random graphs of 2 to 7 nodes with lengths in tenths: 1500
value other than the largest distance: 1326
value other than the largest distance in doubles cut to a whole number: 0
```

## F160 concor returns no block for the nodes whose correlation with the first node is missing {#f160}

Tool: [concorR](tools/concorr.html) 0.2.1. Kind: defect. Status: reproduced.

**You are affected if** you use concor on a small, complete or star-like network, where some profiles are constant.

Last tested: 0.2.1, 2026-12-24.

**Entry:** [Concor](measures/roles-and-positions/concor.html#concor) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: concor returns no block for the nodes whose correlation with the first node is missing (F160). [Full reason](measures/roles-and-positions/concor.html#why-concor-concorr).

**Observed:** on the 4-node path the result has six rows for four nodes, b and c listed as NA in both blocks; on a complete network every vertex is NA in both blocks, and nsplit = 2 stops with 'subscript out of bounds'

**Expected:** a partition of the nodes: each node in one block. The package's documentation says a group of structurally equivalent nodes is left unsplit (a complete network: one block of all nodes) and that a split that cannot be made gives a warning

**Reproduction:**

```
suppressPackageStartupMessages(library(concorR))
m <- matrix(0, 4, 4, dimnames = list(letters[1:4], letters[1:4]))
m[cbind(1:3, 2:4)] <- 1; m <- m + t(m)      # the path a - b - c - d
k <- matrix(1, 4, 4, dimnames = list(letters[1:4], letters[1:4])); diag(k) <- 0
for (net in list(m, k)) {                   # a partition of 4 nodes has 4 rows, each with a node's name
  r <- suppressWarnings(concor(list(net)))
  cat("rows:", nrow(r), "without a name:", sum(is.na(r$vertex)), "\n")
}
r <- tryCatch(suppressWarnings(concor(list(k), nsplit = 2)), error = function(e) conditionMessage(e))
cat("complete network, nsplit = 2:", if (is.character(r)) r else nrow(r), "\n")
```

Prints (environment `r`):

```
rows: 6 without a name: 4
rows: 8 without a name: 8
complete network, nsplit = 2: subscript out of bounds
```

**Notes:** With the two nodes' own entries left out a profile can be constant, so its correlation is 0/0; the nodes whose correlation with the first node is NA come back without a name in both blocks. Where every node keeps a correlation with the first node concorR agrees with the rule it documents on all networks compared. Run as a black box.

## F161 A correlation that does not exist is kept missing and left out of the later correlations; only isolates are set apart {#f161}

Tool: [concorR](tools/concorr.html) 0.2.1. Kind: convention. Status: reproduced.

Last tested: 0.2.1, 2026-12-25.

**Entry:** [Concor](measures/roles-and-positions/concor.html#concor) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: concor returns no block for the nodes whose correlation with the first node is missing (F160). [Full reason](measures/roles-and-positions/concor.html#why-concor-concorr).

**Observed:** against the definition of concor (such a correlation taken as 0, nodes with a constant profile set apart): different blocks on multi\_loops\_dir and real\_small\_glottolog\_chibchan at depth 1 and on those two, real\_small\_borders\_europe and real\_small\_go\_slim at depth 2; the same blocks on every other fixture where concorR has an answer

**Expected:** a choice this catalogue makes for itself (see the evidence)

**Reproduction:**

```
blocks <- function(m, missing) {      # CONCOR's first split, a correlation of 0/0 left missing or taken as 0
  diag(m) <- NA
  r <- rbind(m, t(m))
  for (k in 1:51) {
    r <- suppressWarnings(cor(r, use = "pairwise.complete.obs"))
    if (!missing) r[is.na(r)] <- 0
  }
  ifelse(r[1, ] > 0, "A", "B")
}
m <- matrix(0, 5, 5, dimnames = list(1:5, 1:5))
m[cbind(c(5, 1, 2, 3), c(1, 3, 3, 4))] <- 1      # 5 -> 1 -> 3 -> 4 and 2 -> 3
split <- concorR::concor(list(m), nsplit = 1)
cat("concorR:", split$block[match(1:5, split$vertex)], "\n")
cat("left missing:", blocks(m, TRUE), "\n")
cat("taken as 0:", blocks(m, FALSE), "\n")
```

Prints (environment `r`):

```
concorR: 2 1 1 2 2
left missing: A B B A A
taken as 0: A A B B A
```

**Notes:** What CONCOR does with a correlation of 0/0 is a choice, and this catalogue makes one for itself. concorR's rule, written out in harness/oracles/positions\_definition\_oracle.py (concor\_missing) from its outputs alone, gives concorR's blocks on every fixture where it has an answer (entries concor\_missing and concor\_missing\_depth2), so the rule accounts for every difference

## F162 pn\_index on a directed graph couples sent and received ties {#f162}

Tool: [signnet](tools/signnet.html) 1.1.0. Kind: convention. Status: observed.

Last tested: 1.1.0, 2026-12-24.

**Entry:** [Positive-negative centrality (signed ties)](measures/signed-and-multilayer/pn_centrality.html#pn_centrality) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (direction): On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). [Full reason](measures/signed-and-multilayer/pn_centrality.html#why-pn_centrality-signnet).

**Observed:** out = (I - A A' / (2n - 2)^2)^-1 (I + A / (2n - 2)) 1, the solution of out = 1 + A in / (2n - 2), in = 1 + A' out / (2n - 2); it differs from eq. 3 applied to the directed matrix, (I - A / (2n - 2))^-1 1, on most of the directed fixtures of pn\_centrality, pn\_centrality\_signed and pn\_centrality\_signed\_in

**Expected:** the solution of eq. 3 for the directed matrix

**Reproduction:**

```
suppressPackageStartupMessages({ library(signnet); library(igraph) })
A <- matrix(0, 3, 3); A[1, 2] <- 1; A[2, 3] <- -1; A[3, 1] <- 1      # 0 -> 1 (+), 1 -> 2 (-), 2 -> 0 (+)
g <- graph_from_adjacency_matrix(A, mode = "directed", weighted = "sign")
cat("pn_index out:", sprintf("%.6f", pn_index(g, mode = "out")), "\n")
A[A < 0] <- -2
cat("eq. 3 on the directed matrix:", sprintf("%.6f", solve(diag(3) - A / 4, rep(1, 3))), "\n")
```

Prints (environment `r`):

```
pn_index out: 1.333333 0.666667 1.333333
eq. 3 on the directed matrix: 1.090909 0.363636 1.272727
```

**Notes:** signnet is MIT licensed and its code was read (R/centrality\_indices.R, pn\_index: the two matrix expressions for mode in and out). The coupled system written in exact fractions (harness/oracles/signed\_definition\_oracle.py, system coupled; entries pn\_centrality\_coupled, pn\_centrality\_signed\_coupled, pn\_centrality\_signed\_in\_coupled) gives signnet's values on every directed fixture of each entry. On an undirected graph A is symmetric and both systems have the same solution. Which system a directed PN centrality should be is a question about Everett and Borgatti (2014), which signnet's documentation cites for it; the harness's pn\_centrality keeps eq. 3 on the directed matrix and records signnet's as a convention

## F170 GroupCloseness can start from a node that is not the most central one, and TopCloseness reports it with the best score {#f170}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use GroupCloseness or TopCloseness: the first node can be one that is not the most central.

Last tested: 11.3, 2026-12-24.

**Entry:** [Group / closeness](measures/centrality/group_closeness.html#group-closeness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: GroupCloseness can start from a node that is not the most central one, and TopCloseness reports it with the best score (F170). [Full reason](measures/centrality/group_closeness.html#why-group-closeness-networkit).

**Observed:** Node 2 as the group of one node, and nodes 2 and 3 as tied at closeness 6 / 9 = 0.667, although the distance sum of node 2 is 10 (closeness 0.6).

**Expected:** Node 3, the only node of distance sum 9: the first step of the greedy adds the node of greatest closeness.

**Reproduction:**

```
import networkit as nk
nk.setNumberOfThreads(1)
g = nk.Graph(7)
for a, b in [(0, 1), (1, 2), (1, 3), (2, 3), (2, 6), (3, 4), (4, 5), (4, 6)]:
    g.addEdge(a, b)
c = nk.centrality.GroupCloseness(g, k=1)
c.run()
group = c.groupMaxCloseness()
sums = []
for v in range(7):
    b = nk.distance.BFS(g, v)
    b.run()
    sums.append(int(sum(b.getDistances())))
print('group of one:', group, 'distance sum', sums[group[0]])
print('distance sums:', sums, 'the least belongs to', sums.index(min(sums)))
for first in (False, True):  # TopCloseness, first_heu True and False
    t = nk.centrality.TopCloseness(g, 1, True, first)
    t.run()
    print('TopCloseness:', t.topkNodesList())
```

Prints (environment `networkit`):

```
group of one: [2] distance sum 10
distance sums: [15, 10, 10, 9, 10, 15, 11] the least belongs to 3
TopCloseness: [2]
TopCloseness: [3]
```

**Notes:** The source was read (MIT licence, release 11.2.2; 11.3 behaves so when run). GroupCloseness takes its first node from TopCloseness. In the sweep the group of one node is not a node of least distance sum on 90 of 9000 connected random graphs of 4 to 12 nodes. In TopCloseness the search from a node stops when a lower bound of its distance sum is greater than or equal to the least sum found so far, and returns the bound; every node whose returned value is at most that sum is then accepted. A node whose bound equals the least sum is so taken for a tie, and of tied nodes the smallest id is returned. A strict comparison would do away with it; TopCloseness with sec\_heu = True uses no such cut and returns node 3.

**Sweep:** the counts over many graphs come from [`F170.py`](data/sweeps/F170.py) (environment `networkit`), which prints:

```
connected random graphs of 4 to 12 nodes: 9000
the group of one node is not a node of least distance sum: 90
```

## F171 constraint of a node with a self-loop depends on the loop's weight and on the code path: NaN or 4 without neighbours, NaN for some nodes with neighbours {#f171}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use constraint on a graph with self-loops.

Last tested: 3.7, 2026-12-24.

**Entry:** [Constraint](measures/roles-and-positions/burt_constraint.html#constraint) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: constraint of a node with a self-loop depends on the loop's weight and on the code path: NaN or 4 without neighbours, NaN for some nodes with neighbours (F171). [Full reason](measures/roles-and-positions/burt_constraint.html#why-constraint-networkx).

**Observed:** node 2, whose only link is a loop, has the constraint NaN when the loop weighs 1 and 4 at any other weight; asked for by nodes = \[2\] it is 4 at weight 1 as well. Node 0 of H has a neighbour and gets NaN, against 2.125 when asked for by nodes

**Expected:** One value whichever way the function is called and whatever the loop weighs. Without the loop, which is no tie to another node, node 2 has no contact and node 0 of H has the constraint 1.

**Reproduction:**

```
import networkx as nx
G = nx.Graph([(0, 1), (2, 2)])
print(nx.constraint(G)[2], nx.constraint(G, nodes=[2])[2])  # one node, two code paths
G[2][2]['weight'] = 2
print(nx.constraint(G, weight='weight')[2])  # the loop's weight changes it too
H = nx.Graph()
H.add_edge(0, 1, weight=0.25)
H.add_edge(0, 0, weight=0.25)
print(nx.constraint(H, weight='weight')[0], nx.constraint(H, weight='weight', nodes=[0, 1])[0])
# without the loop: a node with one tie has constraint 1
H.remove_edge(0, 0)
print(nx.constraint(H, weight='weight')[0], nx.constraint(H, weight='weight', nodes=[0, 1])[0])
```

Prints (environment `main`):

```
nan 4.0
4.0
nan 2.125
1.0 1.0
```

**Notes:** The documentation of constraint says nothing of loops or of isolated nodes. NetworkX's source was read (BSD): with nodes = None the matrix z = A + A^T is divided by its row sums and only then searched for nodes without neighbours, as sum == 2 \* diagonal. The diagonal is by then the loop's share and not its weight, so the test holds for a node with one loop of weight 1 alone, not at another weight, and also for node 0 of H. The path with nodes has no such test. That a loop counts as a tie at all is a convention and not part of this.

## F172 ClusteringCoefficient.getGlobalClusteringCoefficient changes when nodes without edges are added to a multigraph, and when the edges are given by equal objects in place of the nodes themselves {#f172}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: defect. Status: reproduced.

**You are affected if** you use getGlobalClusteringCoefficient on a multigraph or pseudograph, or on any graph whose edges were added with node objects that equal the vertices but are not the same objects, such as plain ints above 127.

Last tested: 1.5.3, 2026-12-24.

**Entry:** [Transitivity](measures/descriptive-statistics/global_transitivity.html#transitivity) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: ClusteringCoefficient.getGlobalClusteringCoefficient changes when nodes without edges are added to a multigraph, and when the edges are given by equal objects in place of the nodes themselves (F172). [Full reason](measures/descriptive-statistics/global_transitivity.html#why-transitivity-jgrapht).

**Observed:** a triangle with one doubled edge has 6/7 among 3 to 8 nodes and 3/7 among 9 or more, the added nodes having no edges. A star of 21 nodes with a loop at a leaf has 0 when its edges are added with the vertex objects themselves, and 0.0155, 3 over the 193 triples, when they are added with the same numbers as plain ints from 200 on, for which Java makes a new Integer each time

**Expected:** one value whatever the number of nodes without edges, which are in no triple: 6/7 with the parallel edges counted, 1 on the simple graph; and one value whichever equal objects name the nodes, 0 for the star, which has no triangle

**Reproduction:**

```
import org.jgrapht.alg.scoring.ClusteringCoefficient;
import org.jgrapht.graph.*;

public class Repro {
    static double of(Pseudograph<Integer, DefaultEdge> g) {
        return new ClusteringCoefficient<>(g).getGlobalClusteringCoefficient();
    }

    public static void main(String[] args) {
        Pseudograph<Integer, DefaultEdge> g = new Pseudograph<>(DefaultEdge.class);   // a triangle with one doubled edge
        for (int v = 0; v < 8; v++) g.addVertex(v);
        g.addEdge(0, 1); g.addEdge(0, 2); g.addEdge(1, 2); g.addEdge(1, 2);
        System.out.println("5 nodes without edges: " + of(g));
        g.addVertex(8);   // no edge, so no triple changes
        System.out.println("6 nodes without edges: " + of(g));

        // a plain star of nodes 200 (centre) to 220 with a loop at node 220: no triangle anywhere
        for (boolean same : new boolean[] {true, false}) {
            Pseudograph<Integer, DefaultEdge> s = new Pseudograph<>(DefaultEdge.class);
            Integer[] node = new Integer[221];
            for (int v = 200; v <= 220; v++) s.addVertex(node[v] = v);
            for (int v = 201; v <= 220; v++) s.addEdge(same ? node[200] : (Integer) 200, same ? node[v] : (Integer) v);
            s.addEdge(same ? node[220] : (Integer) 220, same ? node[220] : (Integer) 220);
            System.out.println((same ? "edges between the node objects: " : "edges between equal ints: ") + of(s));
        }
    }
}
```

Prints (environment `jgrapht`):

```
5 nodes without edges: 0.8571428571428571
6 nodes without edges: 0.42857142857142855
edges between the node objects: 0.0
edges between equal ints: 0.015544041450777202
```

**Notes:** The documentation gives 3 x triangles / triplets; what else it says of multigraphs is not recorded. Whatever counts as a triangle there, nodes without edges are in none. The tool's values are 3 T over the sum of d (d - 1) / 2; T counts a triangle once per choice of its parallel edges, but where its node of least degree has a degree below floor(sqrt(n)), the edges opposite that node count once. In the sweep that rule gives the tool's value on all 2000 random graphs of 4 to 9 nodes with up to three parallel edges in which no two joined nodes have equally many edges, and 60 more nodes without edges change the value on 1262 of them; on 2000 random graphs without parallel edges they change none. Where two joined nodes have equally many edges, which of them counts as the least can change from one run to the next with the node objects: a graph of 5 nodes among 60 without edges, built over and over from new Integer objects, has now 0.4375 and now 0.625, and always the same value when its node objects are kept. The scores of the nodes and their average changed on none of 1000 random graphs with loops and parallel edges, each built 30 times. The reference networks leave no such choice: their 24 values were the same in ten starts of the program. The same in version 1.5.3. The second part was seen in 1.5.2 alone. A triangle among 9 nodes has 1 when it is made with the vertex objects, and 1, 2 or 0, from one run to the next, when it is made with new Integer objects of the same numbers. No other value asked of JGraphT was seen to change with the kind of object but by the last digit of a sum of matched weights. Run as a black box.

**Sweep:** the counts over many graphs come from [`F172.java`](data/sweeps/F172.java) (environment `jgrapht`), which prints:

```
2000 random graphs of 4 to 9 nodes with no parallel edges: another value once 60 nodes without edges are added on 0; both values as the rule gives them on 2000
2000 random graphs of 4 to 9 nodes with up to three parallel edges, no two joined nodes with equally many: another value once 60 nodes without edges are added on 1262; both values as the rule gives them on 2000
one graph of 5 nodes built 1000 times, 0 nodes without edges added: values [1.25]
one graph of 5 nodes built 1000 times, 60 nodes without edges added: values [0.4375, 0.625]
1000 random graphs with loops and parallel edges, each built 30 times: more than one global value on some: true; another score of a node or another average on 0
```

## F173 Weighted PageRank does not converge where all links out of a node weigh 0: the tool divides by the out-strength 0 {#f173}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: defect. Status: reproduced.

**You are affected if** you use the graphblas backend for PageRank with weights, and all links out of some node weigh 0.

Last tested: 2023.10.0, 2026-12-24.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted PageRank does not converge where all links out of a node weigh 0: the tool divides by the out-strength 0 (F173); PageRank is 0 at every node of a graph without edges (F240). [Full reason](measures/centrality/pagerank.html#why-pagerank-graphblas).

**Observed:** PowerIterationFailedConvergence at any number of iterations. In the sweep it fails on all 124 random networks with such a node, and on none of the 76 without.

**Expected:** Node 2 has no weight to pass on and is dangling, its rank spread by the restart distribution, as NetworkX does: 0.4651, 0.4651, 0.0698. A step of PageRank contracts by the damping factor, so the iteration always converges

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_edge(0, 1, weight=1.0)
G.add_edge(1, 2, weight=0.0)
try:
    print(sorted(nx.pagerank(G, backend='graphblas', max_iter=10000).items()))
except nx.PowerIterationFailedConvergence as e:
    print('graphblas:', type(e).__name__)
print('networkx:', [round(x, 6) for _, x in sorted(nx.pagerank(G, tol=1e-12, max_iter=10000).items())])
```

Prints (environment `graphblas`):

```
graphblas: PowerIterationFailedConvergence
networkx: [0.465116, 0.465116, 0.069767]
```

**Notes:** graphblas-algorithms' source was read (Apache-2.0, algorithms/link\_analysis/pagerank\_alg.py): dangling nodes are those without an entry in alpha / row\_degrees. The row sum of links that weigh 0 is an entry of value 0, so the node is not taken as dangling and its factor is infinite; the iterates turn infinite and NaN, and the step never falls below the tolerance

**Sweep:** the counts over many graphs come from [`F173.py`](data/sweeps/F173.py) (environment `graphblas`), which prints:

```
random networks of 2 to 8 nodes with a node whose links out all weigh 0: 124, PowerIterationFailedConvergence on 124
random networks of 2 to 8 nodes without a node whose links out all weigh 0: 76, PowerIterationFailedConvergence on 0
```

## F174 Modularity counts only the first of several loops at a node twice {#f174}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: limitation. Status: reproduced.

Last tested: 11.3, 2026-12-24.

**Entry:** [Modularity](measures/communities/modularity.html#modularity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): On a directed graph NetworKit evaluates the formula it documents, Newman's undirected one (the squared volume of a group over 4 m^2), with out-degrees for the volumes and does not refuse the graph (F233, a limitation): the volumes add up... [Full reason](measures/communities/modularity.html#why-modularity-networkit).

**Observed:** 0.4375 for the only partition of one node with two loops; 5/9 with three

**Expected:** 0: with every node in one group the internal weight is the total and the group's volume is twice it

**Reproduction:**

```
import networkit as nk
for loops in (1, 2, 3):      # one node, one group: the modularity is 0
    g = nk.Graph(1)
    for _ in range(loops):
        g.addEdge(0, 0)
    p = nk.Partition(1)
    p.allToSingletons()
    print(loops, 'loops:', nk.community.Modularity().getQuality(p, g))
```

Prints (environment `networkit`):

```
1 loops: 0.0
2 loops: 0.4375
3 loops: 0.5555555555555556
```

**Notes:** Two loops at one node are parallel edges, and the documentation of addEdge says: "Multi-edges are not supported and will NOT be handled consistently by the graph data structure." addEdge(0, 0, checkMultiEdge=True) refuses the second loop. The same sentence covers parallel edges in the Laplacian centrality (F231). One loop at a node is supported, and there the value is Newman's modularity. NetworKit takes a node's volume as its weighted degree, where every loop counts once, plus the weight of its first loop; in the sweep that gives its value on all 1000 random weighted graphs of 1 to 7 nodes to 1e-12.

**Sweep:** the counts over many graphs come from [`F174.py`](data/sweeps/F174.py) (environment `networkit`), which prints:

```
random weighted graphs of 1 to 7 nodes, up to three loops at a node: 1000
value other than Newman's modularity: 845
value other than the rule's: 0
```

## F190 Weighted harmonic centrality and closeness add 1 to every distance and lose the digits of lengths far below 1 {#f190}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use weighted closeness or harmonic centrality with edge lengths far below 1 (below about 1e-6).

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Harmonic](measures/centrality/harmonic_centrality.html#harmonic) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted harmonic centrality and closeness add 1 to every distance and lose the digits of lengths far below 1 (F190). [Full reason](measures/centrality/harmonic_centrality.html#why-harmonic-pyigraph).

**Observed:** On one edge of length w both functions return 1 / ((1 + w) - 1): 8.3e-8 off (relative) at w = 1e-9, 10 percent off at 1e-15, and Inf (closeness NaN) at 1e-17, where 1 + w rounds to 1.

**Expected:** 1 / w, which double precision holds to 1.1e-16 at every one of these lengths; python-igraph's own distances() returns w itself

**Reproduction:**

```
import igraph
g = igraph.Graph([(0, 1)])      # one edge of length w: the value is 1 / w
for w in (1e-9, 1e-15, 1e-17):
    print(w, 'harmonic', g.harmonic_centrality(weights=[w])[0], 'closeness', g.closeness(weights=[w])[0],
          'distance', g.distances(weights=[w])[0][1], '1 / ((1 + w) - 1)', 1 / ((1 + w) - 1) if (1 + w) - 1 else 'inf')
```

Prints (environment `pyigraph`):

```
1e-09 harmonic 999999917.2596358 closeness 999999917.2596358 distance 1e-09 1 / ((1 + w) - 1) 999999917.2596358
1e-15 harmonic 900719925474099.2 closeness 900719925474099.2 distance 1e-15 1 / ((1 + w) - 1) 900719925474099.2
1e-17 harmonic inf closeness nan distance 1e-17 1 / ((1 + w) - 1) inf
```

**Notes:** Scaling every length by one factor should divide harmonic centrality by it and does not: the error is absolute in the added 1. Lengths of the size of 1 are right to about 1e-15. igraph gives no warning. R igraph 1.6.0 gives the same values. Run as a black box.

## F191 Resistance distances and the current-flow measures lose digits, without a message, where weights span many orders of magnitude {#f191}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Effective resistance](measures/paths-and-distances/resistance_distance.html#cx_effective_resistance) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** On a cycle of 8 nodes with weights from 6.5e-5 to 7.4e5 the effective graph resistance is 9.1e-7 off (relative), second-order centrality 3e-8, Kemeny's constant 1.1e-8, current-flow closeness and information centrality up to 5e-11 and current-flow betweenness 3e-10.

**Expected:** 4024988.6898921477, by exact arithmetic: on a cycle every resistance is a (T - a) / T.

**Reproduction:**

```
import networkx as nx
from fractions import Fraction as F
G = nx.Graph()
G.add_weighted_edges_from([(3, 6, 0.327684), (2, 3, 420904.0), (2, 7, 6.52942e-05), (1, 7, 0.000656957), (1, 5, 740254.0), (5, 4, 0.686481), (0, 4, 0.0603389), (6, 0, 0.0123183)])
# on a cycle R = a (T - a) / T, a the length of one way round and T that of the whole
order = [0, 6, 3, 2, 7, 1, 5, 4]
at, T = [F(0)], F(0)
for u, v in zip(order, order[1:] + order[:1]):
    T += F(G[u][v]["weight"])
    at.append(T)
R = lambda i, j: (at[j] - at[i]) * (T - at[j] + at[i]) / T
exact = sum(R(i, j) for j in range(8) for i in range(j))
print("exact:", float(exact))
# how many digits are lost hangs on the linear algebra library
print("more than 1e-9 off, relative:", abs(nx.effective_graph_resistance(G, weight="weight") / float(exact) - 1) > 1e-9)
```

Prints (environment `main`):

```
exact: 4024988.6898921477
more than 1e-9 off, relative: True
```

**Notes:** NetworkX's source was read (BSD): each function forms the Laplacian or the transition matrix in double precision and inverts it, solves with it or sums over its eigenvalues. The error is relative to the largest eigenvalue while the result hangs on the smallest nonzero one; here they are a factor of about 1e10 apart. That is what ordinary methods in double precision give on such weights, and no documentation promises more, so it is a limitation, as F109 and F116 are. On weights of one order of magnitude the same functions are right to 1e-13 or better. How much is lost there hangs on the linear algebra library under NumPy: on a cycle of 166 nodes with weights from 1.1e-6 to 9.8e5, used as conductances, the weight of one edge times the resistance between its ends (nx.resistance\_distance, invert\_weight=False) is 0.83498 in fractions. NetworkX 3.7 gives 0.7193 with NumPy 2.5.4 (OpenBLAS 0.3.34.106.0) and 0.8347 with NumPy 2.5.5 (OpenBLAS 0.3.34.237.2), both with the Haswell kernel and one thread; with the SkylakeX kernel 0.7188 and 0.8343.

## F200 charpath without infinite distances reports 1e20 as the eccentricity of a node that reaches no other node, and as the diameter {#f200}

Tool: [bctpy](tools/bctpy.html) 0.6.1. Kind: defect. Status: reproduced.

**You are affected if** you use charpath with include\_infinite=False on a network in which some node reaches no other.

Last tested: 0.6.1, 2026-12-24.

**Entry:** [Diameter](measures/paths-and-distances/diameter.html#diameter) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: charpath without infinite distances reports 1e20 as the eccentricity of a node that reaches no other node, and as the diameter (F200). [Full reason](measures/paths-and-distances/diameter.html#why-diameter-bctpy).

**Observed:** node 3 reaches nobody and has the eccentricity 1e20, which is then the diameter; 1e20 is numpy's default fill value of a masked array (np.ma.default\_fill\_value(1.0)), written where every entry of a node's row was masked out. On two separate pairs, where every node reaches one other, the values are the finite ones

**Expected:** no number that can pass for a distance: NaN for node 3, as the toolbox bctpy is ported from gives, and the diameter 2 over the finite distances

**Reproduction:**

```
import numpy as np, bct
inf = np.inf
D = np.array([[0, 1, 2, inf], [1, 0, 1, inf], [2, 1, 0, inf], [inf, inf, inf, 0]])   # node 3 reaches nobody
lam, eff, ecc, radius, diameter = bct.charpath(D, include_infinite=False)
print("eccentricity", *(float(x) for x in ecc))
print("diameter", float(diameter))
```

Prints (environment `bctpy`):

```
eccentricity 2.0 1.0 2.0 1e+20
diameter 1e+20
```

**Notes:** 1e20 is numpy's default fill value of a masked array.

## F201 maximum\_ and minimum\_cycle\_mean (and \_ratio) return the value for a graph without cycles on graphs that have one {#f201}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: defect. Status: reproduced.

**You are affected if** you use the cycle mean or ratio functions where one arc carries nearly all the cost, or costs are 0 or far below 0.005, and read infinity as "no cycle".

Last tested: 1.92.0, 2026-12-24.

**Entry:** [Minimum/maximum cycle ratio and mean cycle](measures/paths-and-distances/cycle_ratio.html#cycle_ratio) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: maximum\_ and minimum\_cycle\_mean (and \_ratio) return the value for a graph without cycles on graphs that have one (F201); minimum\_ and maximum\_cycle\_mean return the sum of \|cost\| for a graph without cycles once that sum passes about 1.3e8 (F450). [Full reason](measures/paths-and-distances/cycle_ratio.html#why-cycle_ratio-boost). Before comparing, our script takes a step (`cr_mean_max`, `cr_mean_min`, `cr_mean_weighted_max`, `cr_mean_weighted_min`, `cr_ratio_max`, `cr_ratio_min`): infinity and NaN written as no value. Boost Graph Library itself returns an infinite or undefined number for a network without a cycle.

**Observed:** infinity, the value documented for a graph without cycles, from minimum\_cycle\_mean for a loop of cost 5, and -infinity from maximum\_cycle\_mean for one of cost -5; both for the two arcs 0 -&gt; 1 -&gt; 0 of cost 0; and infinity for a loop of cost 0.002 whose node has a cheaper arc to a node without an arc out.

**Expected:** 5, -5, 0 and 0.002: the mean cost of the only cycle. The documentation returns the infinities "if graph has no cycles".

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/howard_cycle_ratio.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, directedS, no_property,
    property<edge_weight_t, double, property<edge_index_t, int>>> G;

struct Arc { int from, to; double cost; };

void means(const char* what, int n, std::vector<Arc> arcs) {
  G g(n);
  int i = 0;
  for (auto a : arcs) add_edge(a.from, a.to, {a.cost, i++}, g);
  std::cout << what << ": minimum " << minimum_cycle_mean(g, get(vertex_index, g), get(edge_weight, g), get(edge_index, g))
            << ", maximum " << maximum_cycle_mean(g, get(vertex_index, g), get(edge_weight, g), get(edge_index, g)) << "\n";
}

int main() {
  means("a loop of cost 5", 1, {{0, 0, 5}});
  means("a loop of cost -5", 1, {{0, 0, -5}});
  means("a cycle of two arcs of cost 0", 2, {{0, 1, 0}, {1, 0, 0}});
  means("a loop of cost 0.002 beside a dead end", 2, {{0, 0, 0.002}, {0, 1, 0.001}});
  means("a cycle of two arcs of cost 1", 2, {{0, 1, 1}, {1, 0, 1}});   // right
}
```

Prints (environment `boost`):

```
a loop of cost 5: minimum inf, maximum 5
a loop of cost -5: minimum -5, maximum -inf
a cycle of two arcs of cost 0: minimum inf, maximum -inf
a loop of cost 0.002 beside a dead end: minimum inf, maximum 0.002
a cycle of two arcs of cost 1: minimum 1, maximum 1
```

**Notes:** boost/graph/howard\_cycle\_ratio.hpp was read (Boost Software License): the ratio found is compared with a bound, the sum of \|cost\| over the least time, and infinity is returned where it comes within 1e-8 of it, to tell a real ratio from the start value. A cycle that holds all the cost in one arc, or a total of 0, reaches the bound. In the last case the search ends at the start value because the right ratio is within its tolerance of 0.005 (F370); the documentation says of that tolerance that a global optimum may be skipped, not that a cycle may be denied.

## F202 PageRank gives NaN on a weighted graph where the edges of some node all weigh 0 {#f202}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: defect. Status: reproduced.

**You are affected if** you use PageRank on a weighted graph in which all edges of some node weigh 0.

Last tested: 1.5.3, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank gives NaN on a weighted graph where the edges of some node all weigh 0 (F202); PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight (F203); PageRank of an undirected unweighted graph with a self-loop grows without bound (F239). [Full reason](measures/centrality/pagerank.html#why-pagerank-jgrapht).

**Observed:** 0.144, NaN, 0.428: the head of the arc of weight 0 has no score, and the scores of the others are those of the first step

**Expected:** 0.2597, 0.2597 and 0.4805, as NetworkX has it for a node of total weight 0, which spreads its rank over every node as one without arcs does; or an exception

**Reproduction:**

```
import org.jgrapht.Graph;
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Repro {
    static void scores(boolean directed, int n, double[][] edges) {
        Graph<Integer, DefaultWeightedEdge> g = directed ? new DirectedWeightedPseudograph<>(DefaultWeightedEdge.class)
                                                         : new WeightedPseudograph<>(DefaultWeightedEdge.class);
        for (int v = 0; v < n; v++) g.addVertex(v);
        for (double[] e : edges) g.setEdgeWeight(g.addEdge((int) e[0], (int) e[1]), e[2]);
        PageRank<Integer, DefaultWeightedEdge> p = new PageRank<>(g, 0.85, 10000, 1e-14);
        StringBuilder s = new StringBuilder();
        for (int v = 0; v < n; v++) s.append(String.format(java.util.Locale.ROOT, "%.4f ", p.getVertexScore(v)));
        System.out.println(s.toString().trim());
    }
    public static void main(String[] a) {
        scores(true, 3, new double[][] {{0, 1, 0}, {1, 2, 1}});   // the only arc of node 0 weighs 0
        scores(true, 3, new double[][] {{1, 2, 1}});              // without that arc
    }
}
```

Prints (environment `jgrapht`):

```
0.1444 NaN 0.4278
0.2597 0.2597 0.4805
```

**Notes:** A node whose arcs weigh 0 in total divides 0 by 0, where one without arcs is handled, so the heads of its arcs get NaN and every other node the score of the first step. In the sweep, on 6000 random directed graphs of 2 to 9 nodes with weights 0, 1 and 2, the NaN stands at the heads of such arcs and nowhere else on all 3497 graphs with such a node, and nowhere on the 2503 others. The same in version 1.5.3. Run as a black box.

**Sweep:** the counts over many graphs come from [`F202.java`](data/sweeps/F202.java) (environment `jgrapht`), which prints:

```
random weighted directed graphs of 2 to 9 nodes: 6000
some node has arcs that all weigh 0: 3497, a NaN on 3497, at the heads of such arcs and nowhere else on 3497
no such node: 2503, a NaN on 0
```

## F203 PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight {#f203}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: defect. Status: reproduced.

**You are affected if** you use PageRank on an undirected graph with self-loops whose first node is isolated.

Last tested: 1.5.3, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank gives NaN on a weighted graph where the edges of some node all weigh 0 (F202); PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight (F203); PageRank of an undirected unweighted graph with a self-loop grows without bound (F239). [Full reason](measures/centrality/pagerank.html#why-pagerank-jgrapht).

**Observed:** 0.144, NaN, 0.286; with the isolated node added last in place of first the scores are the definition's (0.0698 for it, 0.6038 for the node with the loop, 0.3264)

**Expected:** scores that do not depend on the order the nodes were added in

**Reproduction:**

```
import org.jgrapht.Graph;
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Repro {
    static void scores(boolean directed, int n, double[][] edges) {
        Graph<Integer, DefaultWeightedEdge> g = directed ? new DirectedWeightedPseudograph<>(DefaultWeightedEdge.class)
                                                         : new WeightedPseudograph<>(DefaultWeightedEdge.class);
        for (int v = 0; v < n; v++) g.addVertex(v);
        for (double[] e : edges) g.setEdgeWeight(g.addEdge((int) e[0], (int) e[1]), e[2]);
        PageRank<Integer, DefaultWeightedEdge> p = new PageRank<>(g, 0.85, 10000, 1e-14);
        StringBuilder s = new StringBuilder();
        for (int v = 0; v < n; v++) s.append(String.format(java.util.Locale.ROOT, "%.4f ", p.getVertexScore(v)));
        System.out.println(s.toString().trim());
    }
    public static void main(String[] a) {
        scores(false, 3, new double[][] {{1, 1, 1}, {1, 2, 1}});  // node 0 isolated, a loop at node 1
        scores(false, 3, new double[][] {{0, 0, 1}, {0, 1, 1}});  // the same network with the isolated node last
    }
}
```

Prints (environment `jgrapht`):

```
0.1444 NaN 0.2861
0.6038 0.3264 0.0698
```

**Notes:** Where the first node of an undirected graph has no edge of positive weight, every node with a loop gets NaN and the others the scores of the first step. In the sweep of 6000 random undirected graphs of 2 to 9 nodes with positive weights this holds on all 770 whose first node has no edge while another has a loop, and none of the 5230 others has a NaN. Directed graphs are not affected. The same in version 1.5.3. Run as a black box.

**Sweep:** the counts over many graphs come from [`F203.java`](data/sweeps/F203.java) (environment `jgrapht`), which prints:

```
random undirected graphs of 2 to 9 nodes: 6000
the first node has no edge and another has a loop: 770, NaN at the nodes with a loop and nowhere else on 770
the others: 5230, a NaN on 0
```

## F205 PageRank by weights gives NaN beside a node whose edges all weigh 0, and stops at the first step {#f205}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you use Gephi's PageRank with edge weights, and all edges of some node weigh 0.

Last tested: 0.11.4, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank loses probability mass at self-loops and parallel edges (F017); PageRank by weights gives NaN beside a node whose edges all weigh 0, and stops at the first step (F205). [Full reason](measures/centrality/pagerank.html#why-pagerank-gephi).

**Observed:** NaN, 0.3333, 0.05

**Expected:** 0.4651, 0.4651, 0.0698: node 2 has no weight to follow, so its rank spreads over all nodes, as NetworkX, igraph and the definition have it

**Reproduction:**

```
import java.util.*;
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static void scores(double[][] edges) {
        GraphModel gm = GraphModel.Factory.newInstance();
        Node[] v = new Node[3];
        for (int i = 0; i < 3; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (double[] e : edges) gm.getGraph().addEdge(gm.factory().newEdge(v[(int) e[0]], v[(int) e[1]], 0, e[2], false));
        PageRank pr = new PageRank();
        pr.setDirected(false); pr.setProbability(0.85); pr.setEpsilon(1e-14); pr.setUseEdgeWeight(true);
        pr.execute(gm);
        for (Node x : v) System.out.print(x.getAttribute(PageRank.PAGERANK) + " ");
        System.out.println();
    }
    public static void main(String[] a) {
        scores(new double[][] {{0, 1, 2}, {0, 2, 0}});   // the only edge of node 2 weighs 0
        scores(new double[][] {{0, 1, 2}});              // without that edge
    }
}
```

Prints (environment `gephi`):

```
NaN 0.3333333333333333 0.05000000000000001 
0.46511627906976666 0.46511627906976666 0.06976744186046664
```

**Notes:** Node 0 receives the rank of node 2 times 0 / 0; the other two scores are those of the first step from 1 / n. The same in version 0.11.4. Run as a black box.

## F206 simple\_cycles leaves out cycles of some directed graphs {#f206}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use simple\_cycles on a directed graph: now and then a small graph loses cycles.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Simple cycles](measures/graph-theory-and-combinatorics/simple_cycles.html#simple_cycles) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: simple\_cycles leaves out cycles of some directed graphs (F206). [Full reason](measures/graph-theory-and-combinatorics/simple_cycles.html#why-simple_cycles-pyigraph).

**Observed:** \[\] for the arcs 0 -&gt; 2, 1 -&gt; 2, 2 -&gt; 1, and the cycle 1, 2 once the arc 0 -&gt; 2 is taken away. The count is wrong on 1 of the 64 digraphs on 3 nodes and 63 of the 4096 on 4.

**Expected:** the cycle 1 -&gt; 2 -&gt; 1 in both; no digraph with a wrong count

**Reproduction:**

```
import igraph, itertools
found = lambda n, arcs: igraph.Graph(n, arcs, directed=True).simple_cycles(output="vpath")
print(found(3, [(0, 2), (1, 2), (2, 1)]))   # []
print(found(3, [(1, 2), (2, 1)]))           # [(1, 2)]
def cycles(n, arcs):                        # each cycle from its smallest node, depth first
    def go(path):
        for a, b in arcs:
            if a == path[-1]:
                if b == path[0]: yield tuple(path)
                elif b > path[0] and b not in path: yield from go(path + [b])
    return sum(1 for r in range(n) for _ in go([r]))
for n in (3, 4):
    pairs = [(a, b) for a in range(n) for b in range(n) if a != b]
    graphs = [g for k in range(len(pairs) + 1) for g in itertools.combinations(pairs, k)]
    print(n, sum(len(found(n, g)) != cycles(n, g) for g in graphs), len(graphs))
```

Prints (environment `pyigraph`):

```
[]
[(1, 2)]
3 1 64
4 63 4096
```

**Notes:** Every cycle left out is one that a depth-first walk over the nodes in the order of their numbers meets first at another node than the cycle's smallest: here 0 leads to 2 before 1. Numbering the nodes 0 -&gt; 1 -&gt; 2 -&gt; 1 instead gives the cycle. No cycle is ever invented, and undirected graphs of up to 5 nodes are all right. The R package igraph 2.3.4 gives the same counts. Run as a black box.

## F210 Adjacency matrix of an undirected multigraph adds the second and every further self-loop of a node twice {#f210}

Tool: [rustworkx](tools/rustworkx.html) 0.18.1. Kind: defect. Status: reproduced.

**You are affected if** you use the adjacency matrix of a PyGraph in which a node has two or more self-loops.

Last tested: 0.18.1, 2026-12-24.

**Entry:** [Adjacency](measures/matrices-and-spectra/adjacency_matrix.html#gm_adjacency) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Adjacency matrix of an undirected multigraph adds the second and every further self-loop of a node twice (F210). [Full reason](measures/matrices-and-spectra/adjacency_matrix.html#why-gm_adjacency-rustworkx).

**Observed:** one undirected loop enters the diagonal once (1), two of weight 1 give 3 and loops of 2, 3 and 5 give 18 = 2 + 2 \* 3 + 2 \* 5. A loop that comes when those before it add up to 0 is taken for a first one and enters once: loops of 2, -1 and -2 give -2 = (2 - 1 - 1) - 2, not -4 and not the total, -1; parallel\_edge = 'avg' gives 4 for the last instead of 10/3. PyDiGraph gives 2, 10 and 10/3

**Expected:** one rule for every loop: the total (2, 10), as one loop and the directed graph give, or twice the total (4, 20) if a loop counts in both orientations

**Reproduction:**

```
import rustworkx as rx
for edges in ([(0, 0, 1.0)], [(0, 0, 1.0)] * 2, [(0, 0, 2.0), (0, 0, 3.0), (0, 0, 5.0)],
              [(0, 0, 2.0), (0, 0, -1.0), (0, 0, -2.0)]):
    u, d = rx.PyGraph(), rx.PyDiGraph()
    for g in (u, d):
        g.add_nodes_from([0])
        g.add_edges_from(edges)
    # undirected, directed (the total weight of the loops)
    print(*(rx.adjacency_matrix(g, weight_fn=float)[0, 0] for g in (u, d)))
```

Prints (environment `rustworkx`):

```
1.0 1.0
3.0 2.0
18.0 10.0
-2.0 -1.0
```

**Notes:** The documentation of the default says that parallel edges are given "the sum of the edges' weights". Parallel edges between two nodes are added up correctly, and so are loops in a PyDiGraph.

## F211 The mean degree of a node's neighbours counts an undirected self-loop once in the sum and twice in the divisor {#f211}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use average\_neighbor\_degree or average\_degree\_connectivity on an undirected graph with self-loops.

Last tested: 3.7, 2026-12-25.

**Entry:** [Average neighbor degree](measures/mixing-and-assortativity/average_neighbor_degree.html#avg_nbr_deg) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted average neighbor degree ignores the weights on a multigraph, but divides by them (F131); The mean degree of a node's neighbours counts an undirected self-loop once in the sum and twice in the divisor (F211). [Full reason](measures/mixing-and-assortativity/average_neighbor_degree.html#why-avg_nbr_deg-networkx).

**Observed:** 4/3 for node 0, which has a loop and a link to node 1. Its degree is 3 (a loop adds 2): the loop's node is added once, (3 + 1) / 3. A node with a loop and nothing else gets 1, though its only neighbour, itself, has degree 2.

**Expected:** 2 by the documented formula, the sum of k\_j over the nodes connected to 0 divided by their number: (3 + 1) / 2. Counted by edge ends, as igraph and graph-tool do, it is (3 + 3 + 1) / 3 = 7/3. Under neither reading is it 4/3.

**Reproduction:**

```
import networkx as nx
G = nx.Graph([(0, 0), (0, 1)])
print(nx.average_neighbor_degree(G))
print(nx.average_degree_connectivity(G))
# the mean over the ends of node 0's three edge ends: 0, 0 (the loop) and 1
print(sum(G.degree(v) for v in (0, 0, 1)) / G.degree(0))
```

Prints (environment `main`):

```
{0: 1.3333333333333333, 1: 3.0}
{3: 1.3333333333333333, 1: 3.0}
2.3333333333333335
```

**Notes:** The documentation: k\_nn,i = 1 / \|N(i)\| times the sum of k\_j over j in N(i), with N(i) "the nodes that are connected to `i` by an edge". NetworkX divides by the degree in place of \|N(i)\|, which is the same without loops. The definition here counts edge ends.

## F212 layout\_mds (python-igraph) scales its axes wrongly where the leading eigenvalue repeats {#f212}

Tool: [igraph (R)](tools/igraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use layout\_mds of python-igraph on a graph with symmetric positions, a star or a complete graph for example.

Last tested: 1.0.0, 2026-12-24.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** The two axes have squared lengths 3.6464 and 0.3536 on a star with 7 leaves, 0.7134 and 0.2866 on the complete graph of 6 nodes, 0.8973 and 0.1027 on that of 8; the same with any seed. On complete graphs of 4, 5, 7 and 10 nodes they are right.

**Expected:** in classical scaling an axis has the squared length of its eigenvalue: 2 and 2 on the star (2 four times), 0.5 and 0.5 on every complete graph. R's stats::cmdscale and R igraph 1.6.0 (layout\_with\_mds, on the star) give this

**Reproduction:**

```
import igraph as ig
import numpy as np
Y = np.array(ig.Graph.Star(8).layout_mds(dim=2).coords)
D = np.array(ig.Graph.Star(8).distances())
J = np.eye(8) - 1 / 8
due = np.linalg.eigvalsh(-J @ D ** 2 @ J / 2)[:-3:-1]
print("the two largest eigenvalues:", *(round(float(x), 3) for x in due))
print("igraph's axes have these as squared lengths, within 0.01:", bool(np.allclose((Y * Y).sum(axis=0), due, atol=0.01)))
```

Prints (environment `pyigraph`):

```
the two largest eigenvalues: 2.0 2.0
igraph's axes have these as squared lengths, within 0.01: False
```

**Notes:** The two lengths add up to 4 = 2 + 2 on the star, as if the two eigenvectors taken from the repeated eigenvalue were not at right angles. Where the first three eigenvalues differ the layout is right. Run as a black box.

## F220 greedy\_color on a DiGraph gives both ends of an arc one colour {#f220}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use greedy\_color on a DiGraph; greedy\_color(G.to\_undirected()) is right.

Last tested: 3.7, 2026-12-24.

**Entry:** [Greedy color](measures/graph-theory-and-combinatorics/vertex_coloring.html#greedy_color) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: greedy\_color on a DiGraph gives both ends of an arc one colour (F220). [Full reason](measures/graph-theory-and-combinatorics/vertex_coloring.html#why-greedy_color-networkx).

**Observed:** On the one arc 0 -&gt; 1 both nodes get colour 0, with every strategy tried (largest\_first, saturation\_largest\_first); on the directed cycle of 7 nodes 5 of the 7 arcs join two nodes of one colour.

**Expected:** A colouring in which no two adjacent nodes share a colour, as the function gives for G.to\_undirected(), or an error for directed input.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(0, 1)])
print(nx.greedy_color(G, strategy="largest_first"))             # {0: 0, 1: 0}
print(nx.greedy_color(G, strategy="saturation_largest_first"))  # {0: 0, 1: 0}
C = nx.cycle_graph(7, create_using=nx.DiGraph)
c = nx.greedy_color(C, strategy="largest_first")
print(sum(c[u] == c[v] for u, v in C.edges()))                  # 5 of the 7 arcs join two nodes of one colour
print(nx.greedy_color(C.to_undirected(), strategy="largest_first"))  # a proper colouring with 3 colours
```

Prints (environment `main`):

```
{0: 0, 1: 0}
{0: 0, 1: 0}
5
{0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 1, 6: 2}
```

**Notes:** The documentation promises that "no neighbors of a node can have same color as the node itself" and does not restrict the function to undirected graphs. NetworkX's source was read (BSD): the colours to avoid are taken from G\[u\], which on a DiGraph holds the successors of u only, so a node coloured after one that points to it does not see that node's colour.

## F221 trophic\_levels with arcs of weight 0 fails with IndexError, or returns values of the order of 1e16 {#f221}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use trophic\_levels with arcs of weight 0.

Last tested: 3.7, 2026-12-24.

**Entry:** [Trophic](measures/centrality/trophic_levels.html#cx_trophic) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: trophic\_levels with arcs of weight 0 fails with IndexError, or returns values of the order of 1e16 (F221). [Full reason](measures/centrality/trophic_levels.html#why-cx_trophic-networkx).

**Observed:** IndexError on a food web in which every arc into some node weighs 0; on another, where the arcs of positive weight leave five nodes unreached from the basal node, levels of the order of -1e16 without an error. In the sweep, of 1000 random digraphs with an arc of weight 0 that have levels once such arcs are gone, 417 raise IndexError and 267 NetworkXError.

**Expected:** An arc of weight 0 is a diet share of 0, no feeding: the levels of the food web without those arcs (2, 1, 1, 1, 1 in the first example), and the NetworkXError the function raises for a node unreached from the basal nodes where those arcs leave one.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_weighted_edges_from([(0, 1, 0), (1, 0, 2), (1, 2, 0), (1, 3, 0), (2, 0, 1), (3, 0, 3), (4, 0, 3)])
try:
    nx.trophic_levels(G, weight="weight")
except IndexError as err:
    print("IndexError:", err)    # index 1 is out of bounds for axis 0 with size 1
# without the three arcs of weight 0 the same food web has levels 2, 1, 1, 1, 1
H = nx.DiGraph()
H.add_nodes_from(range(5))
H.add_weighted_edges_from([(1, 0, 2), (2, 0, 1), (3, 0, 3), (4, 0, 3)])
print(nx.trophic_levels(H, weight="weight"))   # {1: 1, 2: 1, 3: 1, 4: 1, 0: 2.0}
K = nx.DiGraph()
K.add_weighted_edges_from([(0, 1, 3), (0, 4, 3), (0, 5, 0), (0, 6, 3), (1, 0, 1), (1, 3, 0), (1, 5, 3), (2, 6, 2), (3, 1, 3),
                           (3, 5, 0), (3, 6, 0), (4, 1, 3), (4, 3, 2), (4, 5, 2), (4, 6, 2), (5, 0, 3), (6, 3, 0)])
print(abs(nx.trophic_levels(K, weight="weight")[0]) > 1e12)   # True: of the order of 1e16, no error and no level
```

Prints (environment `main`):

```
IndexError: index 1 is out of bounds for axis 0 with size 1
{1: 1, 2: 1, 3: 1, 4: 1, 0: 2.0}
True
```

**Notes:** The function takes an argument weight, of which its documentation says nothing. NetworkX's source was read (BSD): the equations are formed from the rows of the weighted adjacency matrix whose sum is not 0, so a node fed only through arcs of weight 0 is left out of them, but the basal nodes are then listed by in\_degree, which counts those arcs; the two lists differ in length. The check that every node is reached from a basal node also follows arcs of weight 0.

**Sweep:** the counts over many graphs come from [`F221.py`](data/sweeps/F221.py) (environment `main`), which prints:

```
random digraphs of 3 to 7 nodes with an arc of weight 0, and with levels once those arcs are gone: 1000
IndexError: 417
NetworkXError, as if there were no node to start from or one were out of reach: 267
levels other than those without the arcs of weight 0: 0
```

## F230 Assortativity of an undirected graph depends on how its nodes are numbered {#f230}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use NetworKit's Assortativity on an undirected graph.

Last tested: 11.3, 2026-12-24.

**Entry:** [Assortativity values](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_values) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Assortativity of an undirected graph depends on how its nodes are numbered (F230). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_values-networkit).

**Observed:** 0.612372 for the 5-node graph of the program, and -0.133631 for the same graph numbered in another way; with some numberings it is NaN.

**Expected:** -1/9 for either numbering (Newman 2002): each undirected edge is read from both ends.

**Reproduction:**

```
import networkit as nk
import numpy as np
edges = [(0, 1), (0, 2), (0, 3), (1, 2), (3, 4)]
for name in ([0, 1, 2, 3, 4], [2, 0, 1, 3, 4]):     # the same graph with its nodes numbered in two ways
    G = nk.Graph(5)
    for a, b in edges:
        G.addEdge(name[a], name[b])
    degree = [float(G.degree(v)) for v in range(5)]
    print("degree assortativity: %.6f" % nk.correlation.Assortativity(G, degree).run().getCoefficient())
k = [3, 2, 2, 2, 1]
ends = edges + [(b, a) for a, b in edges]           # an undirected edge has no first end
print("by the definition: %.6f" % np.corrcoef([k[a] for a, b in ends], [k[b] for a, b in ends])[0, 1])
```

Prints (environment `networkit`):

```
degree assortativity: 0.612372
degree assortativity: -0.133631
by the definition: -0.111111
```

**Notes:** NetworKit takes the correlation over the edges, each read once, from its larger node number to its smaller. That rule gives its value on every network compared: -0.4770 for -0.4756 on Zachary's karate club, -0.070 for -0.165 on Les Miserables, 0.018 for -0.999 on a weighted network of votes.

References: [newman2002assortative](references.html#newman2002assortative)

## F231 Normalized Laplacian centrality exceeds 1 on a graph with self-loops {#f231}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use LaplacianCentrality on a graph with self-loops.

Last tested: 11.3, 2026-12-24.

**Entry:** [Laplacian centrality](measures/centrality/laplacian_centrality.html#cx_laplacian) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Normalized Laplacian centrality exceeds 1 on a graph with self-loops (F231). [Full reason](measures/centrality/laplacian_centrality.html#why-cx_laplacian-networkit).

**Observed:** Normalized scores of 1.5 and 0.75 for the edge 0 - 1 with a self-loop at 0, and 2.0 for a node whose only edge is a self-loop.

**Expected:** At most 1. The score is documented as normalized by the energy of the full graph, and what is left without a node is a sum of squares, never negative, so no node can take away more than the whole, whatever matrix is meant.

**Reproduction:**

```
import networkit as nk
import numpy as np


def energy(n, edges):                               # sum of the squared eigenvalues of L = D - A, D the row sums of A
    A = np.zeros((n, n))
    for a, b in edges:
        A[a, b] += 1
        A[b, a] += a != b
    L = np.diag(A.sum(axis=1)) - A
    return float((L * L).sum())


for n, edges in ((3, [(0, 1), (1, 2)]), (2, [(0, 1), (0, 0)]), (1, [(0, 0)])):
    G = nk.Graph(n)
    for a, b in edges:
        G.addEdge(a, b)
    whole = energy(n, edges)
    lost = [whole - energy(n, [e for e in edges if v not in e]) for v in range(n)]
    raw = nk.centrality.LaplacianCentrality(G).run().scores()
    share = nk.centrality.LaplacianCentrality(G, normalized=True).run().scores()
    print(edges, "energy", whole, "lost with each node", lost, "NetworKit", raw, "normalized", share)
```

Prints (environment `networkit`):

```
[(0, 1), (1, 2)] energy 10.0 lost with each node [6.0, 10.0, 6.0] NetworKit [6.0, 10.0, 6.0] normalized [0.6, 1.0, 0.6]
[(0, 1), (0, 0)] energy 4.0 lost with each node [4.0, 4.0] NetworKit [12.0, 6.0] normalized [1.5, 0.75]
[(0, 0)] energy 0.0 lost with each node [0.0] NetworKit [4.0] normalized [2.0]
```

**Notes:** NetworKit's documentation names no matrix, and its graphs support self-loops (numberOfSelfLoops), so loops are covered. For L = D - A a self-loop cancels, and both nodes of the edge 0 - 1 score 1. NetworKit adds the terms of the formula for simple graphs edge by edge, and with a self-loop the sum is the loss of no matrix. On graphs without self-loops and parallel edges it agrees with the definition exactly. Parallel edges are not part of this: the documentation of addEdge says that they are not supported.

## F232 Greedy communities: membership() stops before the last merger where the last one is the best {#f232}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use membership() on the result of cluster\_fast\_greedy on a graph without a good partition, a small dense one for example.

Last tested: 2.3.4, 2026-12-24.

**Entry:** [Fast greedy](measures/communities/modularity_maximization.html#fast_greedy) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Greedy communities: membership() stops before the last merger where the last one is the best (F232). [Full reason](measures/communities/modularity_maximization.html#why-fast_greedy-igraph).

**Observed:** On the complete graph of 6 nodes the merges end in one group of modularity 0, the largest value of the function's own list, and membership() gives the groups before that merger, of modularity -0.0556.

**Expected:** One group of six nodes, modularity 0: the partition of highest modularity along the merges, which the help page of membership() promises for this method.

**Reproduction:**

```
library(igraph)
g <- make_full_graph(6)
cl <- cluster_fast_greedy(g)
cat("modularity after each merger:", sprintf("%.6f", cl$modularity), "\n")
cat("membership:", membership(cl), "\n")
cat("its modularity:", sprintf("%.6f", modularity(g, membership(cl))), "\n")
```

Prints (environment `r`):

```
modularity after each merger: -0.166667 -0.155556 -0.133333 -0.100000 -0.055556 0.000000 
membership: 1 1 1 1 1 2 
its modularity: -0.055556 
```

**Notes:** The same on two nodes and one edge, the triangle, the path of three nodes and the star of 8 nodes, in igraph 2.3.4 and 1.6.0; python-igraph 1.0.0 gives one group on each. In the sweep membership() has a lower modularity than the largest of the list on 157 of the 1094 graphs of two to five nodes with an edge.

**Sweep:** the counts over many graphs come from [`F232.R`](data/sweeps/F232.R) (environment `r`), which prints:

```
graphs of two to five nodes with an edge: 1094 
membership() has a lower modularity than the largest of the list: 157
```

References: [clauset2004finding](references.html#clauset2004finding)

## F233 Modularity of a directed graph is computed with the undirected formula {#f233}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: limitation. Status: reproduced.

Last tested: 11.3, 2026-12-24.

**Entry:** [Modularity](measures/communities/modularity.html#modularity) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): On a directed graph NetworKit evaluates the formula it documents, Newman's undirected one (the squared volume of a group over 4 m^2), with out-degrees for the volumes and does not refuse the graph (F233, a limitation): the volumes add up... [Full reason](measures/communities/modularity.html#why-modularity-networkit).

**Observed:** 0.75 for the partition of a directed triangle into one group.

**Expected:** 0: with every node in one group the share of links inside is 1 and so is the expected share.

**Reproduction:**

```
import networkit as nk
G = nk.Graph(3, directed=True)                      # the directed triangle, every node in one group
for a, b in ((0, 1), (1, 2), (2, 0)):
    G.addEdge(a, b)
p = nk.Partition(3)
p.setUpperBound(1)
for v in range(3):
    p[v] = 0
print(nk.community.Modularity().getQuality(p, G))
```

Prints (environment `networkit`):

```
0.75
```

**Notes:** The documented formula divides the squared volume of a group by 4 m^2, which fits undirected graphs, where the volumes add up to 2 m. On a directed graph NetworKit takes out-degrees for the volumes, which add up to m, and does not refuse the graph. In the sweep the formula with out-degrees gives its value on all 1000 random weighted directed graphs of 2 to 8 nodes to 1e-12 (reading modularity\_as\_networkit).

**Sweep:** the counts over many graphs come from [`F233.py`](data/sweeps/F233.py) (environment `networkit`), which prints:

```
random weighted directed graphs of 2 to 8 nodes: 1000
value other than the directed modularity: 1000
value other than the documented formula's with out-degrees: 0
```

## F234 The change statistic of opentriad is off by 2^32 {#f234}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: defect. Status: reproduced.

**You are affected if** you fit a model with the term opentriad, or read its change statistics.

Last tested: 4.12.0, 2026-12-24.

**Entry:** [Opentriad](measures/statistical-fitting/ergm_open_triad.html#cat_opentriad) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The change statistic of opentriad is off by 2^32 (F234). [Full reason](measures/statistical-fitting/ergm_open_triad.html#why-cat_opentriad-ergm).

**Observed:** -4294967300 for every pair of the complete graph of 6 nodes, which is -2^32 - 4.

**Expected:** -4: with the tie 1-2 there is no open triad (0), without it there are 4, by ergm's own summary().

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
nw <- network(matrix(1, 6, 6) - diag(6), directed = FALSE)       # the complete graph of 6 nodes
one <- nw
one[1, 2] <- 0
cat("statistic with the tie 1-2:", summary(nw ~ opentriad), "\n")
cat("without it:", summary(one ~ opentriad), "\n")
m <- ergmMPLE(nw ~ opentriad, output = "matrix")
cat("change statistic of the tie:", sprintf("%.0f", m$predictor[1, 1]), "\n")
```

Prints (environment `r`):

```
statistic with the tie 1-2: 0 
without it: 4 
change statistic of the tie: -4294967300 
```

**Notes:** A change statistic is the statistic with the tie less the statistic without it. Estimates by maximum pseudolikelihood of any model with the term are fitted to these numbers. Run as a black box.

## F235 Clustering coefficients with self-loops depend on the order of the nodes {#f235}

Tool: [Gephi toolkit](tools/gephi.html) 0.11.3. Kind: defect. Status: reproduced.

**You are affected if** you use Gephi's clustering coefficient on a graph with self-loops.

Last tested: 0.11.4, 2026-12-25.

**Entry:** [Clustering](measures/descriptive-statistics/local_clustering.html#clustering) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Clustering coefficients with self-loops depend on the order of the nodes (F235). [Full reason](measures/descriptive-statistics/local_clustering.html#why-clustering-gephi).

**Observed:** On the complete graph of 8 nodes with a loop at every node: 0.75 at two nodes and 0.9286 at the other six. On the path 0 - 1 - 2 with loops at 0 and 2: 0 at node 0 and 1 at node 2, which has a single neighbour.

**Expected:** The same value for nodes that a symmetry of the graph exchanges, whatever a loop counts for: 1 at every node of the complete graph, and 0 at both ends of the path, which have fewer than two neighbours.

**Reproduction:**

```
import org.gephi.graph.api.*;
import org.gephi.statistics.plugin.*;

public class Repro {
    static void clustering(boolean loops) {
        GraphModel gm = GraphModel.Factory.newInstance();
        Node[] v = new Node[8];
        for (int i = 0; i < 8; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int i = 0; i < 8; i++)
            for (int j = 0; j < i; j++) gm.getGraph().addEdge(gm.factory().newEdge(v[i], v[j], 0, 1.0, false));
        if (loops) for (int i = 0; i < 8; i++) gm.getGraph().addEdge(gm.factory().newEdge(v[i], v[i], 0, 1.0, false));
        ClusteringCoefficient cc = new ClusteringCoefficient();
        cc.setDirected(false);
        cc.execute(gm);
        StringBuilder s = new StringBuilder(loops ? "with a loop at each node:" : "complete graph of 8 nodes:");
        for (Node x : v) s.append(String.format(java.util.Locale.ROOT, " %.4f", ((Number) x.getAttribute(ClusteringCoefficient.CLUSTERING_COEFF)).doubleValue()));
        System.out.println(s);
    }
    static void path() {                                                    // nodes 0 and 2 are mirror images
        GraphModel gm = GraphModel.Factory.newInstance();
        Node[] v = new Node[3];
        for (int i = 0; i < 3; i++) { v[i] = gm.factory().newNode("" + i); gm.getGraph().addNode(v[i]); }
        for (int[] e : new int[][] {{0, 0}, {0, 1}, {2, 1}, {2, 2}})
            gm.getGraph().addEdge(gm.factory().newEdge(v[e[0]], v[e[1]], 0, 1.0, true));
        ClusteringCoefficient c = new ClusteringCoefficient();
        c.setDirected(false);
        c.execute(gm);
        for (Node x : v) System.out.println("node " + x.getId() + ": " + x.getAttribute(ClusteringCoefficient.CLUSTERING_COEFF));
    }
    public static void main(String[] a) {
        clustering(false);
        clustering(true);
        path();
    }
}
```

Prints (environment `gephi`):

```
complete graph of 8 nodes: 1.0000 1.0000 1.0000 1.0000 1.0000 1.0000 1.0000 1.0000
with a loop at each node: 0.7500 0.7500 0.9286 0.9286 0.9286 0.9286 0.9286 0.9286
node 0: 0.0
node 1: 0.0
node 2: 1.0
```

**Notes:** Which nodes get the other value depends on the order of the nodes, so no reading of a loop explains it. Without loops the coefficients are right. The same in version 0.11.4. Run as a black box.

References: [watts1998collective](references.html#watts1998collective)

## F236 Floyd-Warshall does not check for a negative cycle {#f236}

Tool: [rustworkx](tools/rustworkx.html) 0.18.1. Kind: limitation. Status: reproduced.

Last tested: 0.18.1, 2026-12-24.

**Entry:** [Paths floyd warshall](measures/paths-and-distances/geodesic_distances.html#paths_floyd_warshall) <a class="st st-t st-docs" href="method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet: the tool lists the measure, and its values have not been compared. [Full reason](measures/paths-and-distances/geodesic_distances.html#why-paths_floyd_warshall-rustworkx).

**Observed:** A matrix of numbers on a cycle of length -1, and no error. Its diagonal is negative (-1, -1 and -2), which is the usual sign of a negative cycle in this algorithm.

**Expected:** An error, as the library's own Bellman-Ford functions raise (NegativeCycle), or a word in the documentation: on a negative cycle no shortest distance exists.

**Reproduction:**

```
import rustworkx as rx
g = rx.PyDiGraph()
g.add_nodes_from(range(3))
g.add_edges_from([(0, 1, 1.0), (1, 2, -3.0), (2, 0, 1.0)])      # the cycle has length -1
print(rx.digraph_floyd_warshall_numpy(g, lambda w: w).tolist())
try:
    print(rx.digraph_all_pairs_bellman_ford_path_lengths(g, lambda w: w))
except rx.NegativeCycle as e:
    print("Bellman-Ford:", type(e).__name__)
```

Prints (environment `rustworkx`):

```
[[-1.0, 0.0, -3.0], [-2.0, -1.0, -4.0], [0.0, 1.0, -2.0]]
Bellman-Ford: NegativeCycle
```

**Notes:** The documentation says that the function is meant for graphs with negative weights and does not speak of negative cycles. The numbers off the diagonal are no distances. A caller can test the diagonal: a negative entry means that the node lies on a negative cycle.

## F237 adjacencyEigenvectors can miss the second copy of a repeated eigenvalue, or an eigenvalue 0, as SciPy's eigsh does {#f237}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: limitation. Status: reproduced.

Last tested: 11.3, 2026-12-25.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** On the cycle of 60 nodes most calls give 2, 1.989, 1.989 as the three largest eigenvalues and some give 2, 1.989, 1.956. scipy.sparse.linalg.eigsh alone on the same matrix does the same. On the complete network of 40 nodes with loops at two of them calls give 39.0512, -0.0512, -1 and leave out the simple eigenvalue 0; eigsh on the same matrix does so too, and finds all three when 2 is added to the diagonal.

**Expected:** 2, 1.98904, 1.98904 in every call: 2 cos(2 pi k / 60) for k = 0, 1 and 59. On the second network 39.0512, 0, -0.0512: the vector that is 1 at one loop and -1 at the other is an eigenvector of 0.

**Reproduction:**

```
import networkit as nk
from scipy.sparse.linalg import eigsh
G = nk.Graph(60)                                    # the cycle of 60 nodes: 2, then 1.98904 twice
for v in range(60):
    G.addEdge(v, (v + 1) % 60)
A = nk.algebraic.adjacencyMatrix(G)


def third(values):
    found = set()
    for _ in range(2000):                           # the solver starts from a random vector
        found.add(round(float(sorted(values(), reverse=True)[2]), 3))
        if len(found) > 1:
            break
    return sorted(found)


print("third largest eigenvalue, more than one value in repeated calls:", len(third(lambda: nk.algebraic.adjacencyEigenvectors(G, cutoff=2)[0])) > 1)
print("the same from SciPy alone:", len(third(lambda: eigsh(A, 3, which="LA", return_eigenvectors=False))) > 1)

K = nk.Graph(40)                                    # 40 nodes, all joined, loops at nodes 1 and 3: 39.0512, 0, -0.0512
for u in range(40):
    for v in range(u):
        K.addEdge(u, v)
K.addEdge(1, 1)
K.addEdge(3, 3)
calls = [nk.algebraic.adjacencyEigenvectors(K, cutoff=2)[0] for _ in range(30)]
print("some of 30 calls leave out the eigenvalue 0:", any(min(abs(v) for v in x) > 0.01 for x in calls))
```

Prints (environment `networkit`):

```
third largest eigenvalue, more than one value in repeated calls: True
the same from SciPy alone: True
some of 30 calls leave out the eigenvalue 0: True
```

**Notes:** NetworKit passes the matrix to scipy.sparse.linalg.eigsh, which runs ARPACK from a random start vector. An iteration from one start vector cannot see a second eigenvector of the same eigenvalue but for rounding, a known limit of the method. The call reports no failure, and the value changes from call to call.

## F238 all\_shortest\_paths lists a path twice where a cycle has weight 0 {#f238}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use all\_shortest\_paths with weight on a graph with an undirected edge or a directed cycle of weight 0.

Last tested: 3.7, 2026-12-25.

**Entry:** [Paths all shortest](measures/paths-and-distances/all_shortest_paths.html#paths_all_shortest) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: all\_shortest\_paths lists a path twice where a cycle has weight 0 (F238). [Full reason](measures/paths-and-distances/all_shortest_paths.html#why-paths_all_shortest-networkx).

**Observed:** \[\[0, 2\], \[0, 2\], \[0, 1, 2\]\]: the path 0, 2 twice.

**Expected:** \[\[0, 2\], \[0, 1, 2\]\]: two shortest paths, each once.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_weighted_edges_from([(0, 1, 0), (1, 0, 0), (0, 2, 1), (1, 2, 1)])
print(list(nx.all_shortest_paths(G, 0, 2, weight='weight')))
```

Prints (environment `main`):

```
[[0, 2], [0, 2], [0, 1, 2]]
```

**Notes:** The walk 0, 1, 0, 2 is as long as 0, 2 and appears as a second 0, 2. The documentation speaks of this case: "If G contains zero-weight cycles, this function will not produce all shortest paths because doing so would produce infinitely many paths of unbounded length -- instead, we only produce the shortest simple paths." A simple path listed twice is one too many. An undirected edge of weight 0 is such a cycle; a single directed arc of weight 0 is none, and gives no duplicate.

## F239 PageRank of an undirected unweighted graph with a self-loop grows without bound {#f239}

Tool: [JGraphT](tools/jgrapht.html) 1.5.2. Kind: defect. Status: reproduced.

**You are affected if** you use PageRank on an undirected unweighted graph with self-loops; the same graph built as a weighted one with weights 1 is right.

Last tested: 1.5.3, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank gives NaN on a weighted graph where the edges of some node all weigh 0 (F202); PageRank gives NaN to a node with a self-loop on an undirected graph whose first node has no edge of positive weight (F203); PageRank of an undirected unweighted graph with a self-loop grows without bound (F239). [Full reason](measures/centrality/pagerank.html#why-pagerank-jgrapht).

**Observed:** On the path 0 - 1 - 2 with a loop at node 1 the scores sum to 1.35 after 10 steps, 7.5 after 100 and 2.1e8 after 1000.

**Expected:** Scores that sum to 1, as they do when the same graph is built as a weighted graph with every weight 1.

**Reproduction:**

```
import org.jgrapht.*;
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Repro {
    static <E> void sums(String name, Graph<Integer, E> g) {
        for (int i = 0; i < 3; i++) g.addVertex(i);
        g.addEdge(0, 1);
        g.addEdge(1, 2);
        g.addEdge(1, 1);
        StringBuilder s = new StringBuilder(name);
        for (int steps : new int[] {10, 100, 1000}) {
            double sum = 0;
            for (double x : new PageRank<>(g, 0.85, steps, 1e-14).getScores().values()) sum += x;
            s.append(String.format(java.util.Locale.ROOT, " %.3e", sum));
        }
        System.out.println(s);
    }
    public static void main(String[] a) {
        sums("Pseudograph, sum of the scores after 10, 100 and 1000 steps:", new Pseudograph<>(DefaultEdge.class));
        sums("WeightedPseudograph, every weight 1:", new WeightedPseudograph<>(DefaultWeightedEdge.class));
    }
}
```

Prints (environment `jgrapht`):

```
Pseudograph, sum of the scores after 10, 100 and 1000 steps: 1.348e+00 7.499e+00 2.107e+08
WeightedPseudograph, every weight 1: 1.000e+00 1.000e+00 1.000e+00
```

**Notes:** A directed graph with a loop and a graph without loops sum to 1. The same in version 1.5.3. The cause is not known: the tool was run as a black box.

## F240 PageRank is 0 at every node of a graph without edges {#f240}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: defect. Status: reproduced.

**You are affected if** you use the graphblas backend for PageRank on a graph without edges.

Last tested: 2023.10.0, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted PageRank does not converge where all links out of a node weigh 0: the tool divides by the out-strength 0 (F173); PageRank is 0 at every node of a graph without edges (F240). [Full reason](measures/centrality/pagerank.html#why-pagerank-graphblas).

**Observed:** 0 at both nodes of a graph without edges.

**Expected:** 1/2 and 1/2: both nodes have no link to follow and spread their rank over all nodes.

**Reproduction:**

```
import networkx as nx
G = nx.empty_graph(2)
for backend in ('graphblas', None):
    print(backend or 'networkx', {v: float(s) for v, s in nx.pagerank(G, backend=backend).items()})
```

Prints (environment `graphblas`):

```
graphblas {0: 0.0, 1: 0.0}
networkx {0: 0.5, 1: 0.5}
```

**Notes:** NetworkX gives 1/2 and 1/2.

## F241 distance\_wei has no input check: a negative connection length gives wrong distances {#f241}

Tool: [bctpy](tools/bctpy.html) 0.6.1. Kind: limitation. Status: reproduced.

Last tested: 0.6.1, 2026-12-24.

**Entry:** [Distances](measures/paths-and-distances/geodesic_distances.html#distances) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (edges of weight 0): In BCT's length matrix 0 means no connection, so an edge of length 0 is dropped. [Full reason](measures/paths-and-distances/geodesic_distances.html#why-distances-bctpy).

**Observed:** 2 from node 0 to node 1.

**Expected:** 1, over node 2 (4 - 3); there is no negative cycle.

**Reproduction:**

```
import bct
import numpy as np
L = np.array([[0., 2., 4.], [0., 0., 0.], [0., -3., 0.]])   # arcs 0 -> 1 (2), 0 -> 2 (4), 2 -> 1 (-3)
print(bct.distance_wei(L)[0][0].tolist())
```

Prints (environment `bctpy`):

```
[0.0, 2.0, 4.0]
```

**Notes:** distance\_wei documents a connection-length matrix as its input and names Dijkstra's algorithm, which needs lengths of 0 or more; a negative length is outside both, but the documentation states no limit on the sign and the function does not check. On the fixture bea\_use71, with one arc of -156, distances are up to 1000 off. A limitation, as F123 and F127.

## F242 eigenvector\_centrality(directed=False) fails on a directed graph {#f242}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use eigenvector\_centrality(directed=False) on a directed graph; convert the graph with as\_undirected() first.

Last tested: 1.0.0, 2026-12-24.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error (F121); eigenvector\_centrality(directed=False) fails on a directed graph (F242); eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop (F430). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-pyigraph).

**Observed:** InternalError: "Invalid mode for eigenvector centrality", on every directed graph.

**Expected:** The scores with the directions of the arcs left out, as the documentation of the argument says ("whether to consider edge directions in a directed graph").

**Reproduction:**

```
import igraph as ig
g = ig.Graph([(0, 1), (1, 2), (2, 0), (0, 3)], directed=True)
try:
    print(g.eigenvector_centrality(directed=False))
except ig.InternalError as e:
    print("InternalError:", "Invalid mode" in str(e))
print([round(x, 6) for x in g.as_undirected().eigenvector_centrality()])
```

Prints (environment `pyigraph`):

```
InternalError: True
[1.0, 0.854638, 0.854638, 0.460811]
```

**Notes:** The same call on the undirected copy works.

## F243 Burt's constraint multiplies the wrong tie strengths along indirect paths {#f243}

Tool: [influenceR](tools/influencer.html) 0.1.5. Kind: defect. Status: reproduced.

**You are affected if** you use constraint() of influenceR.

Last tested: 0.1.5, 2026-12-24.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** 0.808642 at the two nodes of degree 3 of a square with one diagonal.

**Expected:** 0.839506: Burt (1992) adds to p\_ij the products p\_iq p\_qj, the share of i's ties that go to q times the share of q's ties that go to j; igraph gives this value.

**Reproduction:**

```
suppressPackageStartupMessages({library(igraph); library(influenceR)})
g <- make_graph(c(1, 2, 2, 3, 3, 4, 4, 1, 1, 3), directed = FALSE)      # a square with one diagonal
P <- as_adjacency_matrix(g, sparse = FALSE)
P <- P / rowSums(P)                                                    # p[i, j], the share of i's ties that go to j
burt <- function(second) sapply(1:4, function(i) sum(sapply(which(P[i, ] > 0), function(j)
  (P[i, j] + sum(P[i, -c(i, j)] * second(j, -c(i, j))))^2)))
cat("influenceR:  ", sprintf("%.6f", influenceR::constraint(g)), "\n")
cat("p_iq p_qj:   ", sprintf("%.6f", burt(function(j, q) P[q, j])), "(Burt)\n")
cat("p_iq p_jq:   ", sprintf("%.6f", burt(function(j, q) P[j, q])), "\n")
```

Prints (environment `r`):

```
influenceR:   0.808642 0.888889 0.808642 0.888889 
p_iq p_qj:    0.839506 0.888889 0.839506 0.888889 (Burt)
p_iq p_jq:    0.808642 0.888889 0.808642 0.888889 
```

**Notes:** influenceR takes p\_jq, the share of j's ties that go to q, for p\_qj. With that exchange the formula gives its value on the random simple graphs tried too; Burt's differs on many of them, by up to 12 percent. The two agree where q and j have the same degree. Run as a black box.

References: [burt1992structural](references.html#burt1992structural)

## F245 Weighted clustering of a digraph without an arc between two nodes raises GrB\_EMPTY\_OBJECT {#f245}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: defect. Status: reproduced.

**You are affected if** you use the graphblas backend for weighted clustering of a directed graph that may have no arc between two nodes.

Last tested: 2023.10.0, 2026-12-24.

**Entry:** [Directed clustering](measures/descriptive-statistics/local_clustering.html#nxo_directed_clustering) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Directed clustering counts self-loops as triangle sides and exceeds 1 (F106); Weighted clustering of a digraph without an arc between two nodes raises GrB\_EMPTY\_OBJECT (F245). [Full reason](measures/descriptive-statistics/local_clustering.html#why-nxo_directed_clustering-graphblas).

**Observed:** EmptyObject (GraphBLAS error GrB\_EMPTY\_OBJECT) from nx.clustering(G, weight='weight', backend='graphblas') on a DiGraph whose only arc is a loop, and on one without arcs

**Expected:** 0 for every node, which the same call gives without weights and with one more arc, and which NetworkX gives

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph()
G.add_nodes_from(range(2))
G.add_weighted_edges_from([(1, 1, 1.5)])            # one loop and no arc between two nodes
print(nx.clustering(G, weight="weight"))           # {0: 0, 1: 0}
try:
    nx.clustering(G, weight="weight", backend="graphblas")
except Exception as err:
    print(type(err).__name__)                       # EmptyObject (GrB_EMPTY_OBJECT)
print(dict(nx.clustering(G, backend="graphblas")))  # without weights: {0: 0.0, 1: 0.0}
G.add_weighted_edges_from([(0, 1, 2.0)])
print(dict(nx.clustering(G, weight="weight", backend="graphblas")))   # with one arc: {0: 0.0, 1: 0.0}
```

Prints (environment `graphblas`):

```
{0: 0, 1: 0}
EmptyObject
{0: 0.0, 1: 0.0}
{0: 0.0, 1: 0.0}
```

**Notes:** The weights are divided by the largest weight off the diagonal, which an empty matrix does not have. In the sweep it raises on all 73 random weighted digraphs of 2 to 7 nodes whose arcs are loops alone, and on none of the 885 others.

**Sweep:** the counts over many graphs come from [`F245.py`](data/sweeps/F245.py) (environment `graphblas`), which prints:

```
random weighted digraphs of 2 to 7 nodes whose arcs are loops alone: 73, EmptyObject on 73
random weighted digraphs of 2 to 7 nodes with an arc between two nodes: 885, EmptyObject on 0
```

## F251 leiden\_communities can return two communities whose merge raises the quality {#f251}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use leiden\_communities, mostly with metric='cpm': some seeds return two communities that should be one.

Last tested: 3.7, 2026-12-24.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: leiden\_communities can return two communities whose merge raises the quality (F251). [Full reason](measures/communities/modularity_maximization.html#why-leiden-networkx).

**Observed:** On the five-node graph of the program, communities {0}, {1} and {2, 3, 4} at CPM resolution 0.25, though joining 0 to {2, 3, 4} raises the quality by 0.25. 33 of 200 seeds do this, and in the sweep some seed from 0 to 9 does so on 14 of 300 connected random graphs of 4 to 10 nodes.

**Expected:** No two communities whose merge gains: Traag, Waltman and van Eck (2019), the method the function documents, guarantee this after every iteration.

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_nodes_from(range(5))
G.add_edges_from([(0, 4), (1, 4), (2, 3), (2, 4), (3, 4)])
P = nx.community.leiden_communities(G, metric='cpm', resolution=0.25, seed=0)
print(P)
# joining 0 to {2, 3, 4} gains 1 edge - 0.25 * 1 * 3 = 0.25
for Q in (P, [{0, 2, 3, 4}, {1}]):
    print(nx.community.constant_potts_model(G, Q, resolution=0.25))
```

Prints (environment `main`):

```
[{0}, {1}, {2, 3, 4}]
1.625
1.875
```

**Notes:** The source was read (BSD, \_merge\_node\_subset): a node is merged only when its connection to the rest of its community and the gain are above 0, where the paper's refinement takes 0 or more, and the function returns that refined partition rather than the moved one. In the example node 0 has 1 edge to the rest and the bound is 0.25 \* 1 \* 4 = 1, so it is left alone; with 0 allowed no seed tried leaves such a pair. Not part of the defect: the function makes one iteration and has no argument for another, where python-igraph can iterate until nothing changes, so its quality is lower on average (by up to 0.03 where it was compared).

**Sweep:** the counts over many graphs come from [`F251.py`](data/sweeps/F251.py) (environment `main`), which prints:

```
the five-node graph, seeds 0 to 199, resolution 0.25: 33 of 200 seeds leave two that should be one
connected random graphs of 4 to 10 nodes: 300, of them with such a result for a seed from 0 to 9: 14
```

References: [traag2019louvain](references.html#traag2019louvain)

## F260 lubness counts pairs that have a least upper bound by its own help page as violations {#f260}

Tool: [sna](tools/sna.html) 2.8. Kind: defect. Status: reproduced.

**You are affected if** you use lubness.

Last tested: 2.8, 2026-12-25.

**Entry:** [Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)](measures/descriptive-statistics/krackhardt_dimensions.html#krackhardt_dimensions) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: lubness counts pairs that have a least upper bound by its own help page as violations (F260). [Full reason](measures/descriptive-statistics/krackhardt_dimensions.html#why-krackhardt_dimensions-sna).

**Observed:** 1/3 for the arcs 1 -&gt; 2, 3 -&gt; 1, 4 -&gt; 1.

**Expected:** 2/3. The help page calls l a least upper bound of i and j when it lies on a path from every upper bound of the two to each of them. The pair 1, 2 has the upper bounds 1, 3 and 4, and 1 lies on all those paths; only the pair 3, 4 has no upper bound. One violation of at most three gives 2/3.

**Reproduction:**

```
suppressMessages(library(sna))
m <- matrix(0, 4, 4)
m[1, 2] <- m[3, 1] <- m[4, 1] <- 1          # arcs 1 -> 2, 3 -> 1, 4 -> 1
r <- reachability(m) > 0
lub <- function(i, j) {                     # help page: on a path from every upper bound to i, and on one to j
  ub <- which(r[, i] & r[, j])
  any(sapply(ub, function(l) all(r[ub, l]) && r[l, i] && r[l, j]))
}
pairs <- combn(4, 2)
has <- apply(pairs, 2, function(p) lub(p[1], p[2]))
cat("pairs without a least upper bound, by the help page:", paste(pairs[1, !has], pairs[2, !has]), "\n")
cat("score by the help page:", 1 - sum(!has) / 3, " lubness():", lubness(m), "\n")
```

Prints (environment `r`):

```
pairs without a least upper bound, by the help page: 3 4 
score by the help page: 0.6666667  lubness(): 0.3333333
```

**Notes:** A node counts as an upper bound of itself. The values lubness returns follow the opposite rule, the upper bound that reaches every other one: in the sweep it gives the score on all 4104 directed networks of three and four nodes of which three are joined, and the documented rule gives another score on 102 of them. On a sparse random digraph sna gives 0.126 where the documented rule gives 0.994. Networks in which every node reaches every other are not affected. Run as a black box.

**Sweep:** the counts over many graphs come from [`F260.R`](data/sweeps/F260.R) (environment `r`), which prints:

```
directed networks of three and four nodes, three of them joined: 4104 
a score other than the help page's: 102 
a score other than that of the upper bound that reaches every other one: 0
```

## F261 voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0 {#f261}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use voterank without number\_of\_nodes on a graph whose mean degree is not a power of 2.

Last tested: 3.7, 2026-12-24.

**Entry:** [Voterank](measures/centrality/voterank.html#cx_voterank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: voterank elects nodes that have no votes left, where rounding keeps a voting ability of 0 above 0 (F261). [Full reason](measures/centrality/voterank.html#why-cx_voterank-networkx).

**Observed:** \[2, 4, 3, 5\] on an undirected graph of 8 nodes and 12 edges: after nodes 2, 4 and 3 every voting ability that still counts is 0, and node 5 is elected on 1.1e-16 votes. In the sweep the lists of 498 of 1000 random directed graphs of 4 to 12 nodes with mean out-degree 3 hold such nodes, and those of 7 of 1000 undirected ones with mean degree 3.

**Expected:** \[2, 4, 3\]: the documentation says "Only nodes with positive number of votes are returned", and in exact arithmetic no node has a vote after the third round

**Reproduction:**

```
from fractions import Fraction
import networkx as nx

def exact(G):
    """The same rounds in fractions: stop when no node has a vote."""
    k = Fraction(2 * G.number_of_edges(), len(G))
    ability, elected = {v: Fraction(1) for v in G}, []
    while True:
        score = {v: sum(ability[u] for u in G[v]) for v in G if v not in elected}
        best = max(score, key=score.get)
        if score[best] == 0:
            return elected, score
        elected.append(best)
        ability[best] = Fraction(0)
        for u in G[best]:
            ability[u] = max(ability[u] - 1 / k, Fraction(0))

G = nx.Graph()
G.add_nodes_from(range(8))
G.add_edges_from([(0, 2), (0, 4), (2, 5), (2, 6), (2, 3), (3, 6), (3, 7), (3, 5), (4, 7), (4, 5), (4, 6), (5, 6)])
print(nx.voterank(G))                          # four nodes
elected, score = exact(G)
print(elected)                                 # three: nobody has a vote after them
print("votes of node 5:", score[5])
print(1 - 1 / 3 - 1 / 3 - 1 / 3)               # the voting ability NetworkX leaves node 6, whose elected neighbours are 2, 3 and 4
```

Prints (environment `main`):

```
[2, 4, 3, 5]
[2, 4, 3]
votes of node 5: 0
1.1102230246251565e-16
```

**Notes:** NetworkX's source was read (BSD): an elected node takes 1 / avgDegree off the voting ability of each neighbour, in double precision, with a floor of 0, and the election stops only at a score of exactly 0. With a mean degree of 3, 1 - 1/3 - 1/3 - 1/3 is 1.1e-16, so a node three of whose neighbours were elected keeps a vote.

**Sweep:** the counts over many graphs come from [`F261.py`](data/sweeps/F261.py) (environment `main`), which prints:

```
1000 random directed graphs of 4 to 12 nodes with mean out-degree 3: nodes elected without a vote on 498
1000 random undirected graphs of 4 to 12 nodes with mean degree 3: nodes elected without a vote on 7
```

References: [zhang2016identifying](references.html#zhang2016identifying)

## F262 The triad census of a node subset counts two self-loops outside the subset as a mutual dyad {#f262}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call triadic\_census with a node subset (nodelist) on a directed graph where two or more nodes outside the subset have self-loops.

Last tested: 3.7, 2026-12-24.

**Entry:** [Triad census](measures/descriptive-statistics/triad_census.html#triad_census) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The triad census of a node subset counts two self-loops outside the subset as a mutual dyad (F262). [Full reason](measures/descriptive-statistics/triad_census.html#why-triad_census-networkx).

**Observed:** three nodes with no arc between any two of them: the census of the triads that hold node 0 is one 102 (one mutual dyad), and the census of the whole graph is one 003

**Expected:** {'003': 1} both times: the subset holds a node of the only triad, and self-loops are no part of a triad

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(1, 1), (2, 2)])
G.add_node(0)
c = nx.triadic_census(G, [0])
print({k: v for k, v in c.items() if v})   # {'102': 1}
print(nx.triadic_census(G)["003"])         # 1
```

Prints (environment `main`):

```
{'102': 1}
1
```

**Notes:** On a directed network of 20 nodes with loops and the subset {0}, 102 is 2 against 1 and 003 is 55 against 56. The function halves the number of (node, mutual neighbour) pairs outside the subset, and a self-loop makes a node its own mutual neighbour; the census without a subset does not use that count

## F270 minimum\_spanning\_arborescence, maximum\_spanning\_arborescence and minimal\_branching return weights that lost digits, and leave them in the caller's graph {#f270}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use minimum\_ or maximum\_spanning\_arborescence or minimal\_branching with weights of very different size, or use the graph again afterwards.

Last tested: 3.7, 2026-12-24.

**Entry:** [Branching](measures/traversal-trees-and-dags/maximum_branching.html#branching) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: minimum\_spanning\_arborescence and maximum\_spanning\_arborescence raise on graphs that have a spanning arborescence (F114); minimum\_spanning\_arborescence, maximum\_spanning\_arborescence and minimal\_branching return weights that lost digits, and leave them in the caller's graph (F270). [Full reason](measures/traversal-trees-and-dags/maximum_branching.html#why-branching-networkx).

**Observed:** The arc of weight 0.001 beside one of 1e12 comes back with weight 0.0009765625 in the result of all three functions, and has that weight in the caller's graph after the call.

**Expected:** The weights of the arcs as given (0.001), in the result and in the graph passed in; maximum\_branching returns them.

**Reproduction:**

```
import networkx as nx
from networkx.algorithms.tree.branchings import minimal_branching
for f in (nx.minimum_spanning_arborescence, nx.maximum_spanning_arborescence, minimal_branching):
    G = nx.DiGraph()
    G.add_weighted_edges_from([(0, 1, 0.001), (1, 2, 1e12)])     # one arborescence, of these two arcs
    B = f(G)
    print(f.__name__, B[0][1]["weight"], G[0][1]["weight"])      # the arc 0 -> 1 in the result, and in G after the call
B = nx.maximum_branching(nx.DiGraph([(0, 1, {"weight": 0.001}), (1, 2, {"weight": 1e12})]))
print("maximum_branching", B[0][1]["weight"])
```

Prints (environment `main`):

```
minimum_spanning_arborescence 0.0009765625 0.0009765625
maximum_spanning_arborescence 0.0009765625 0.0009765625
minimal_branching 0.0009765625 0.0009765625
maximum_branching 0.001
```

**Notes:** NetworkX's source was read (BSD): the weights of the caller's graph are overwritten by 2 max - min + 1 - w (w - 2 min + max + 1 for the maximum), the heaviest branching is taken, and the shift is undone in both graphs by the same subtraction, in double precision. A weight so carried is known to about 1.1e-16 of twice the range of the weights, whatever its own size. The arcs themselves are the right ones here.

## F280 mixing\_expansion with weights divides the weighted cut by twice the number of edges, not by twice their weight {#f280}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Cut measures](measures/components-and-connectivity/global_min_cut.html#cut_measures) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): Where S and T overlap NetworkX 3.7 counts an arc twice (F340): its directed cut\_size adds the boundary from S to T and the boundary from T to S, and edge\_boundary matches an arc with either end in either set, so an arc from a node of both... [Full reason](measures/components-and-connectivity/global_min_cut.html#why-cut_measures-networkx).

**Observed:** On the path 0-1-2-3 with weights 3, 1 and 4, S = {0, 2} and T = the rest, every edge is cut: 1.3333 (8 over twice 3 edges), and 13.3333 with every weight ten times as large

**Expected:** 0.5 both times where the total is counted in the weights like the cut (8 / 16, 80 / 160), so that an edge of weight w counts as w parallel edges; the documentation names the number of edges

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_weighted_edges_from([(0, 1, 3), (1, 2, 1), (2, 3, 4)])
S, T = {0, 2}, {1, 3}
for scale in (1, 10):
    for u, v, d in G.edges(data=True):
        d['weight'] *= scale
    cut = nx.cut_size(G, S, T, weight='weight')
    print('cut', cut, 'total weight', G.size(weight='weight'), 'edges', G.number_of_edges(), 'mixing_expansion', round(nx.mixing_expansion(G, S, T, weight='weight'), 4))
```

Prints (environment `main`):

```
cut 8 total weight 8.0 edges 3 mixing_expansion 1.3333
cut 80 total weight 80.0 edges 3 mixing_expansion 13.3333
```

**Notes:** The documentation calls the mixing expansion the quotient of the cut size and twice the number of edges in the graph, and the function returns that quotient. With weights the result is no share: 0.888 on Les Miserables, where the share is 0.275.

## F290 prominent\_group raises KeyError on directed graphs that are not strongly connected {#f290}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use prominent\_group on a directed graph that is not strongly connected.

Last tested: 3.7, 2026-12-24.

**Entry:** [Prominent group](measures/centrality/group_prominence.html#nxo_prominent) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: prominent\_group misses the best group on disconnected graphs (F002); prominent\_group overstates the best group on directed graphs (F115); prominent\_group raises KeyError on directed graphs that are not strongly connected (F290); prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). [Full reason](measures/centrality/group_prominence.html#why-nxo_prominent-networkx).

**Observed:** KeyError: 0 with the exact and with the greedy search

**Expected:** A group: the documentation asks for no strongly connected graph, and group\_betweenness\_centrality, which the search maximizes, gives 0, 2, 2 and 0 for the four single nodes, so the best group is node 1 or node 2.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(0, 1), (1, 2), (2, 3)])          # a directed path
for greedy in (False, True):
    try:
        print(nx.prominent_group(G, 1, greedy=greedy))
    except KeyError as error:
        print('KeyError', error)
print([nx.group_betweenness_centrality(G, [v], normalized=False) for v in G])
```

Prints (environment `main`):

```
KeyError 0
KeyError 0
[0.0, 2.0, 2.0, 0.0]
```

**Notes:** In the sweep of 1000 random digraphs of four to eight nodes with k = 2 there is an answer on all 289 whose weakly connected components are all strongly connected. Of the other 711 the exact search answers on 1 and raises KeyError on the rest, and the greedy one raises on all.

**Sweep:** the counts over many graphs come from [`F290.py`](data/sweeps/F290.py) (environment `main`), which prints:

```
1000 random digraphs of four to eight nodes, k = 2
every weakly connected component strongly connected: 289 graphs, an answer on 289 with the exact search and on 289 with the greedy one, KeyError on the others
every weakly connected component not strongly connected: 711 graphs, an answer on 1 with the exact search and on 0 with the greedy one, KeyError on the others
```

## F291 prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path {#f291}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use prominent\_group with k equal to the number of nodes, or on a graph without edges.

Last tested: 3.7, 2026-12-24.

**Entry:** [Prominent group](measures/centrality/group_prominence.html#nxo_prominent) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: prominent\_group misses the best group on disconnected graphs (F002); prominent\_group overstates the best group on directed graphs (F115); prominent\_group raises KeyError on directed graphs that are not strongly connected (F290); prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). [Full reason](measures/centrality/group_prominence.html#why-nxo_prominent-networkx).

**Observed:** (0.0, \[\]) both times

**Expected:** A group of k nodes, as documented: on the path the only group of three nodes is the whole graph, with 3.0 by group\_betweenness\_centrality; on the graph without edges any two nodes, with 0.

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(3)
print(nx.prominent_group(G, 3, endpoints=True, normalized=False))   # three nodes asked of three
print(nx.group_betweenness_centrality(G, [0, 1, 2], endpoints=True, normalized=False))
print(nx.prominent_group(nx.empty_graph(5), 2))                     # two nodes asked of five
```

Prints (environment `main`):

```
(0.0, [])
3.0
(0.0, [])
```

**Notes:** The same on every graph of three nodes tried with k = 3 and on graphs without edges, for the exact and the greedy search. The documentation says that the group must have at most N - 2 nodes, so for k = N an error would do as well; an empty group is neither. On the graph without edges the value 0 is right and only the group is missing.

## F300 Gillespie\_simple\_contagion fails with TypeError as soon as the transmission carries a weight {#f300}

Tool: [EoN](tools/eon.html) 2.0. Kind: defect. Status: reproduced.

**You are affected if** you use Gillespie\_simple\_contagion with weight\_label and a current numpy.

Last tested: 2.0, 2026-12-24.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** TypeError: unhashable type: 'numpy.ndarray', with a generator passed as rng and with the function's own.

**Expected:** A run, as without the weight: weight\_label is a documented attribute of the transition graph, and all weights are 1 here.

**Reproduction:**

```
import EoN, networkx as nx, numpy as np
g = nx.path_graph(4)
nx.set_edge_attributes(g, 1, "w")
h = nx.DiGraph()
h.add_edge("I", "R", rate=1.0)
start = {0: "I", 1: "S", 2: "S", 3: "S"}
for label in (None, "w"):
    j = nx.DiGraph()
    j.add_edge(("I", "S"), ("I", "I"), rate=5.0, **({"weight_label": label} if label else {}))
    try:
        EoN.Gillespie_simple_contagion(g, h, j, start, ("I", "R"), tmax=5, rng=np.random.default_rng(1))
        print("weight_label", label, ": runs")
    except TypeError as e:
        print("weight_label", label, ": TypeError:", e)
```

Prints (environment `eon`):

```
weight_label None : runs
weight_label w : TypeError: unhashable type: 'numpy.ndarray'
```

**Notes:** The sampler of weighted transmissions looks up a weight by the pair (source, target) that rng.choice(items) returns; numpy's generator returns a drawn pair as an array, which cannot be a key. With a generator whose choice() on a list returns the element itself the same call runs.

## F320 Nodes without an edge at the end of the id range are lost when a graph is built from edges {#f320}

Tool: [GAP Benchmark Suite](tools/gapbs.html) 941462c7c42e. Kind: limitation. Status: reproduced.

Last tested: 941462c7c42e, 2026-12-24.

**Entry:** none. The matrix has no entry for this measure and tool.

**Observed:** a.el: "Graph has 2 nodes", "There are 1 components"; b.el: "Graph has 3 nodes", "There are 2 components"

**Expected:** 2 components for both: they are the same graph with two nodes renamed

**No program shows it:** The reproduction environments hold no build of the GAP Benchmark Suite; the two commands that show it are in the notes.

**Notes:** Shown by `echo '0 1' > a.el; ./cc -f a.el -s -a -n 1` against `echo '0 2' > b.el; ./cc -f b.el -s -a -n 1`: both are one edge and one node without an edge, on the nodes 0, 1, 2. An edge list states no number of nodes, and the largest id that has an edge is taken for the last node, so a node without an edge is counted when its id is below that and lost when it is above. The serialized file that the converter writes from an edge list has the same loss. Seen first on two generated benchmark graphs of 16,384 nodes whose last node has no edge: 3,866 components against 3,867 in the edge file and in every other tool. The suite's own generated graphs go the same way: `./cc -g 14 -k 1 -n 1`, a generator of 2^14 = 16,384 nodes by its help text, reports 16,381. bench/adapters/gapbs.py puts the lost nodes back into the serialized file, after which the counts agree (bench/tests/test\_equal\_work.py, GapGraph).

References: [beamer2015gap](references.html#beamer2015gap)

## F340 cut\_size counts an arc of a directed graph twice where the two sets overlap {#f340}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-24.

**Entry:** [Cut measures](measures/components-and-connectivity/global_min_cut.html#cut_measures) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): Where S and T overlap NetworkX 3.7 counts an arc twice (F340): its directed cut\_size adds the boundary from S to T and the boundary from T to S, and edge\_boundary matches an arc with either end in either set, so an arc from a node of both... [Full reason](measures/components-and-connectivity/global_min_cut.html#why-cut_measures-networkx).

**Observed:** On the digraph with the one arc 4 -&gt; 0, S = {0, 2, 4} and T = {1, 4}, the cut is 2. normalized\_cut\_size, conductance, edge\_expansion and mixing\_expansion, which divide the cut, are twice as large too. In the sweep the value differs from the count on 1234 of 2000 random digraphs with two random sets, and on none where the sets share no node.

**Expected:** 1: the documentation gives the weight of all edges from nodes in S to nodes in T and, in a directed graph, from nodes in T to nodes in S, and 4 -&gt; 0 goes from T to S and not from S to T (0 is not in T). Without 4 in S, and on the undirected graph, NetworkX returns 1.

**Reproduction:**

```
import networkx as nx
G = nx.DiGraph([(4, 0)])
S, T = {0, 2, 4}, {1, 4}
print(nx.cut_size(G, S, T))                                   # the one arc of the graph
print(list(nx.edge_boundary(G, S, T)), list(nx.edge_boundary(G, T, S)))
print(nx.cut_size(G, {0, 2}, T), nx.cut_size(G.to_undirected(), S, T))
```

Prints (environment `main`):

```
2
[(4, 0)] [(4, 0)]
1 1
```

**Notes:** NetworkX's source was read (BSD): on a digraph cut\_size adds edge\_boundary(S, T) and edge\_boundary(T, S), and edge\_boundary takes the arcs out of the first set that have one end in each set in either order, so an arc out of a node of both sets is in both lists. The documentation opens with a cut as a partition of the nodes, where the two sets share no node and the count is right; the function takes sets that overlap without a word. With an arc from a node of both sets into S or T counted twice the values are NetworkX's on all of them.

**Sweep:** the counts over many graphs come from [`F340.py`](data/sweeps/F340.py) (environment `main`), which prints:

```
random digraphs of 2 to 9 nodes with two random sets: 2000
value other than the number of arcs between the sets: 1234, with sets that share no node: 0
value other than that number with every arc out of a node of both sets counted twice: 0
```

## F350 feedback\_arc\_set(method='eades') removes more than its guarantee when a node has a self-loop {#f350}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use feedback\_arc\_set with method='eades' on a directed graph with self-loops.

Last tested: 1.0.0, 2026-12-25.

**Entry:** [Feedback arc and vertex sets](measures/graph-theory-and-combinatorics/feedback_sets.html#feedback_sets) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: feedback\_arc\_set(method='eades') removes more than its guarantee when a node has a self-loop (F350). [Full reason](measures/graph-theory-and-combinatorics/feedback_sets.html#why-feedback_sets-pyigraph).

**Observed:** With four arcs from node 1 to node 0 and one back, it removes the one arc back. With a self-loop at node 1 added it removes the loop and the four arcs, 5 of 6 edges, and keeps the one. In the sweep of random directed graphs of 2 to 5 nodes and up to 8 arcs it removes more than half of the arcs that are no loops on 5285 of 61426 with a loop and parallel arcs and on 4 of 69475 with a loop alone; without a loop, on none of 39726 and 16385.

**Expected:** The loop and the one arc back. The documentation gives the method of Eades, Lin and Smyth (Information Processing Letters 47, 1993, 319-323) and guarantees fewer than \|E\|/2 - \|V\|/6 edges removed. The method takes the node whose outgoing arcs outnumber its incoming ones the most, node 1 here, with or without the loop, so it never removes more than half of the arcs that are no loops.

**Reproduction:**

```
import igraph as ig
for loop in ([], [(1, 1)]):
    g = ig.Graph(n=2, edges=[(1, 0)] * 4 + [(0, 1)] + loop, directed=True)
    s = g.feedback_arc_set(method="eades")
    print(g.ecount(), "edges, removed", s)
```

Prints (environment `pyigraph`):

```
5 edges, removed [4]
6 edges, removed [0, 1, 2, 3, 5]
```

**Notes:** igraph was run as a black box; the only change between the two calls is the loop, which no order of the nodes can keep and which must not move the choice between them. The set it returns does leave no cycle.

**Sweep:** the counts over many graphs come from [`F350.py`](data/sweeps/F350.py) (environment `pyigraph`), which prints:

```
random directed graphs of 2 to 5 nodes and up to 8 arcs, more than half of the arcs that are no loops removed:
without a loop, without parallel arcs: 0 of 39726
without a loop, with parallel arcs: 0 of 16385
with a loop, without parallel arcs: 4 of 69475
with a loop, with parallel arcs: 5285 of 61426
```

## F351 maximum\_flow ends in a ValueError or an IndexError on some directed networks with fractional capacities {#f351}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call maximum\_flow with its default method on a directed graph whose capacities are not whole numbers.

Last tested: 3.7, 2026-12-25.

**Entry:** [Max flow](measures/components-and-connectivity/max_flow.html#max_flow) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: maximum\_flow ends in a ValueError or an IndexError on some directed networks with fractional capacities (F351). [Full reason](measures/components-and-connectivity/max_flow.html#why-max_flow-networkx).

**Observed:** ValueError: min() iterable argument is empty, from the default method (preflow\_push), on five nodes and five arcs with capacities 0.2, 0.1, 0.3, 0.2 and 0.1; with the capacities ten times as large, whole numbers, it answers. The order in which the arcs are added matters. On larger networks also IndexError: list index out of range. maximum\_flow\_value and minimum\_cut answer on all of them, and so do the other methods. In the sweep it raises on 23 of 60000 random directed graphs of 5 to 9 nodes with capacities 0.1 to 0.9, and on none with the capacities ten times as large. No case of fewer nodes or arcs was found.

**Expected:** The flow of value 0.1, which edmonds\_karp, dinitz, boykov\_kolmogorov and shortest\_augmenting\_path give. The documentation says that floating point values can cause round-off errors which change results, and recommends whole numbers; an exception is no such change.

**Reproduction:**

```
import networkx as nx
arcs = [(0, 3, 2), (2, 4, 1), (0, 1, 3), (1, 2, 2), (2, 3, 1)]
for unit in (1, 10):                      # the capacities in tenths, then the same as fractions
    G = nx.DiGraph()
    G.add_weighted_edges_from([(a, b, c / unit if unit > 1 else c) for a, b, c in arcs], weight="capacity")
    for f in (nx.flow.preflow_push, nx.flow.edmonds_karp):
        try:
            print(unit, f.__name__, nx.maximum_flow(G, 0, 4, flow_func=f)[0])
        except ValueError as e:
            print(unit, f.__name__, "ValueError:", "empty" in str(e))
```

Prints (environment `main`):

```
1 preflow_push 1
1 edmonds_karp 1
10 preflow_push ValueError: True
10 edmonds_karp 0.1
```

**Notes:** The cause, in the source (BSD, flow/preflowpush.py): a node's excess is a running sum of the flows pushed in and out. Node 3 takes 0.2 and 0.1 and gives both back in the second phase, which returns to the source what cannot reach the sink; in floating point 1.1e-16 of excess is left, while every residual arc of the node is at its capacity (0 of 0). In exact arithmetic a node with excess has an arc with room. discharge stops only at an excess equal to 0, so it relabels the node to one more than the lowest neighbour with room, and there is none: min() of nothing. Where a neighbour has room the residue wanders and the heights rise past the list of 2n levels: the IndexError. The first phase met no such node, so maximum\_flow\_value and minimum\_cut, which stop after it, answer.

**Sweep:** the counts over many graphs come from [`F351.py`](data/sweeps/F351.py) (environment `main`), which prints:

```
random directed graphs of 5 to 9 nodes: 60000
ValueError or IndexError with capacities 0.1 to 0.9: 23
the same with the capacities ten times as large, whole numbers: 0
```

## F352 chordless\_cycles returns a cycle with a chord when the chord is a pair of parallel edges, by the numbers of the nodes {#f352}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use chordless\_cycles on a multigraph with parallel edges.

Last tested: 3.7, 2026-12-25.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** The cycle through 0, 1, 2 and 3 with the edge 1 - 3 doubled inside it is returned as chordless; with 0 - 2 doubled, the same network under other numbers, it is not. The four nodes carry 6 edges in both. In the sweep the lists of 79 of 3000 random multigraphs of 4 to 8 nodes hold such cycles; nothing else is wrong with them.

**Expected:** The pair of parallel edges alone in both cases, \[\[0, 2\]\] and \[\[1, 3\]\]. The documentation: "a chordless cycle is a cycle C in a graph G where the number of edges in the induced graph G\[C\] is equal to the length of C". Its rule for parallel edges, that they may not occur in chordless cycles, speaks of the edges of a cycle and does not take them for no chord.

**Reproduction:**

```
import networkx as nx
# the cycle 0 - 1 - 2 - 3 - 0 and one chord, a pair of parallel edges
for chord in [(0, 2), (1, 3)]:
    G = nx.MultiGraph([(0, 1), (1, 2), (2, 3), (3, 0), chord, chord])
    print(chord, sorted(sorted(c) for c in nx.chordless_cycles(G)), G.subgraph([0, 1, 2, 3]).number_of_edges())
```

Prints (environment `main`):

```
(0, 2) [[0, 2]] 6
(1, 3) [[0, 1, 2, 3], [1, 3]] 6
```

**Notes:** NetworkX 3.7 is BSD: algorithms/cycles.py chordless\_cycles removes the parallel edges from the graph F it walks and keeps them in a copy B, where the search looks for chords. But the search from a node v starts with two neighbours u and w of v, and whether u and w are joined is asked of F (F.has\_edge(w, u)), and in a digraph of the whole graph only for the arc from u to w. A pair of parallel edges u - w (from w to u in a digraph) is therefore missed, and every later chord is seen. A search of our own with that one rule left out gave NetworkX's list on nearly all of the random graphs tried, and on the others a list by another order of the starting nodes.

**Sweep:** the counts over many graphs come from [`F352.py`](data/sweeps/F352.py) (environment `main`), which prints:

```
random multigraphs of 4 to 8 nodes: 3000
with a cycle in the list that has a chord: 79, of three nodes or fewer: 0
with a chordless cycle left out: 0
```

## F360 numeric\_assortativity\_coefficient returns inf, -inf or NaN by rounding where every arc starts at one value {#f360}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use numeric\_assortativity\_coefficient on a graph where all arcs start, or all end, at nodes of one value, and test only for NaN.

Last tested: 3.7, 2026-12-24.

**Entry:** [Assortativity values](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_values) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: numeric\_assortativity\_coefficient returns inf, -inf or NaN by rounding where every arc starts at one value (F360). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_values-networkx).

**Observed:** The coefficient of three arcs out of one node depends on the values at their ends: NaN for 0, 1, 2, inf for 0, 2, 4 and -inf for 0, 2, 3. Over every star of 2 to 5 arcs out of one node with whole values 0 to 4, not all ends equal: in the sweep NaN on 17630, inf on 571, -inf on 1199.

**Expected:** NaN on all of them. The coefficient is the Pearson correlation of the values at the two ends of the arcs (Newman 2003, eq. 21). Every arc starts at the same value, so the deviations at that end are all 0, and with them both the covariance and the variance: 0 / 0, whatever the other ends hold.

**Reproduction:**

```
import networkx as nx
# three arcs that all start at node 0, whose value is 1
for ends in ((0, 1, 2), (0, 2, 4), (0, 2, 3)):
    G = nx.DiGraph([(0, 1), (0, 2), (0, 3)])
    nx.set_node_attributes(G, dict(enumerate((1, *ends))), "value")
    print(nx.numeric_assortativity_coefficient(G, "value"))
```

Prints (environment `main`):

```
nan
inf
-inf
```

**Notes:** NetworkX's source was read (BSD, assortativity/correlation.py, \_numeric\_ac): the numerator is a sum of x y (e\_xy - a\_x b\_y), whose terms cancel only up to rounding, and it is divided by the square root of the product of the variances without a test for 0. Where the variance comes out 0 and the numerator does not, the result is an infinity with the sign of the rounding; a variance that is itself a residue gives a number near 0 (1.9e-8 seen). An infinity passes for a value where a caller tests for NaN only, and no correlation lies outside \[-1, 1\].

**Sweep:** the counts over many graphs come from [`F360.py`](data/sweeps/F360.py) (environment `main`), which prints:

```
stars: 19400
-inf on 1199, inf on 571, nan on 17630
```

References: [newman2003mixing](references.html#newman2003mixing)

## F361 assortativity returns an infinity, 0 or a small number where every arc starts, or ends, at one value that is no whole number {#f361}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use assortativity with values that are not whole numbers, such as strengths, where all arcs start, or all end, at one value.

Last tested: 1.0.0, 2026-12-25.

**Entry:** [Assortativity degree](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: assortativity returns an infinity, 0 or a small number where every arc starts, or ends, at one value that is no whole number (F361). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_degree-pyigraph).

**Observed:** The coefficient of three arcs out of one node depends on the value of that node and on those at the ends: NaN, 0, 2.4e-8 or -inf. Over every star of 2 to 5 arcs out of one node of value 0.1 to 0.9, with whole values 0 to 4 at the ends, not all equal: in the sweep NaN on 1241, 0 on 481, another number up to 9.4e-8 on 214, inf on 38 and -inf on 60. With the whole value 3 at the node: NaN on all 226.

**Expected:** NaN on all of them, as with whole values. The coefficient is the Pearson correlation of the values at the two ends of the arcs (Newman 2003, eq. 21). Every arc starts at the same value, so the covariance and one of the variances are 0: 0 / 0, whatever the other ends hold.

**Reproduction:**

```
import igraph as ig
# three arcs that all start at node 0, whose value is no whole number
g = ig.Graph([(0, 1), (0, 2), (0, 3)], directed=True)
for start, ends in ((0.1, (0, 0, 1)), (0.3, (0, 0, 1)), (0.3, (1, 4, 4)), (0.9, (0, 0, 3)), (3, (1, 4, 4))):
    print(g.assortativity([start, 0, 0, 0], [0, *ends], directed=True))
```

Prints (environment `pyigraph`):

```
nan
0.0
2.433349433325905e-08
-inf
nan
```

**Notes:** igraph was run as a black box. Its output is given to the last bit, on the random lists of end values tried, by five running sums over the m arcs in double precision and (S\_xy - S\_x S\_y / m) / (sqrt(S\_xx - S\_x^2 / m) sqrt(S\_yy - S\_y^2 / m)). With whole values the sums are exact and the quotient is 0 / 0; with others each difference is a rounding error, and so is their quotient. It shows on strengths, which are seldom whole numbers, where the arcs start or end at one strength. No correlation is infinite, and a 0 passes for the absence of any.

**Sweep:** the counts over many graphs come from [`F361.py`](data/sweeps/F361.py) (environment `pyigraph`), which prints:

```
value 0.1 to 0.9 at the start of the arcs, 2034 stars: -inf on 60, 0.0 on 481, another number on 214, inf on 38, nan on 1241
value 3 at the start of the arcs, 226 stars: nan on 226
```

References: [newman2003mixing](references.html#newman2003mixing)

## F362 eigenvector\_centrality\_numpy returns the real part of another eigenvalue's eigenvector on some strongly connected digraphs {#f362}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use eigenvector\_centrality\_numpy on a directed graph with long cycles, where the leading eigenvalues lie close together.

Last tested: 3.7, 2026-12-25.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality\_numpy returns the real part of another eigenvalue's eigenvector on some strongly connected digraphs (F362). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-networkx).

**Observed:** Some calls on one graph give centralities of both signs, the smallest below -0.01, and others the right vector. On a cycle of 180 nodes with two loops and two doubled arcs the calls gave the vector of the eigenvalue 1.02997 + 0.09470i, the fourth pair, where the leading one is 1.04386.

**Expected:** False: every centrality is positive on every call. The graph is strongly connected, so by the theorem of Perron and Frobenius its largest eigenvalue is real and simple and has a positive eigenvector, the only one (Bonacich 1972 takes it as the centrality).

**Reproduction:**

```
import networkx as nx
# a directed cycle of 80 nodes with a loop at node 0: strongly connected, its cycle lengths 1 and 80,
# so the leading eigenvalue is simple, larger in modulus than the rest, and its eigenvector is positive
G = nx.cycle_graph(80, create_using=nx.DiGraph)
G.add_edge(0, 0)
low = [min(nx.eigenvector_centrality_numpy(G, max_iter=5000).values()) for _ in range(12)]
print(any(x < -0.01 for x in low))
```

Prints (environment `main`):

```
True
```

**Notes:** NetworkX 3.7 is BSD: algorithms/centrality/eigenvector.py eigenvector\_centrality\_numpy calls scipy.sparse.linalg.eigs(M.T, k=1, which='LR') and returns the real part of the vector, with its sign turned so that the sum is positive; it does not look at the eigenvalue or at the signs. The eigenvalues next to the leading one differ little from it in real part on a long cycle, and the iteration settles on one of them. Each wrong vector x satisfies A'A'x - 2 Re(z) A'x + \|z\|^2 x = 0 for an eigenvalue z of the dense decomposition other than the largest, to 1e-9.

References: [bonacich1972factoring](references.html#bonacich1972factoring)

## F363 double\_edge\_swap makes one edge of two self-loops, so the graph loses an edge and two nodes their degree {#f363}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use double\_edge\_swap on a graph with two self-loops or more.

Last tested: 3.7, 2026-12-25.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** The loops at 0 and at 1, of degree 2 each, become the one edge 0 - 1: nodes 0 and 1 have degree 1 and the graph one edge in place of two. In the sweep 270 of 2000 random graphs of 4 to 8 nodes with 2 to 10 edges, loops among them, come back from ten swaps with fewer edges and other degrees.

**Expected:** True and two loops, or an exception: the function is documented to swap two edges while keeping the node degrees fixed, and to perform no swap where a new edge exists already. The two new edges u - x and v - y are here one edge, which a simple graph holds once, so this swap is none.

**Reproduction:**

```
import networkx as nx
# a loop at 0 and a loop at 1, and two nodes without an edge
G = nx.Graph([(0, 0), (1, 1)])
G.add_nodes_from([2, 3])
before = dict(G.degree())
nx.double_edge_swap(G, nswap=1, seed=1)
print(dict(G.degree()) == before, sorted(G.edges()))
```

Prints (environment `main`):

```
False [(0, 1)]
```

**Notes:** NetworkX 3.7 is BSD: algorithms/swap.py double\_edge\_swap leaves out u = x, v = y, an edge u - x and an edge v - y, but not u - x and v - y being the same pair, which happens where u = v and x = y (and only there, for v = x is an edge u - x). add\_edge then adds one edge twice and remove\_edge takes two away.

**Sweep:** the counts over many graphs come from [`F363.py`](data/sweeps/F363.py) (environment `main`), which prints:

```
random graphs of 4 to 8 nodes with 2 to 10 edges, loops among them, after ten swaps: 2000
with fewer edges than before: 270, with other degrees: 270
```

## F370 minimum\_ and maximum\_cycle\_mean (and \_ratio) work to a tolerance of 0.005 that does not scale with the costs {#f370}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: limitation. Status: reproduced.

Last tested: 1.92.0, 2026-12-25.

**Entry:** [Minimum/maximum cycle ratio and mean cycle](measures/paths-and-distances/cycle_ratio.html#cycle_ratio) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: maximum\_ and minimum\_cycle\_mean (and \_ratio) return the value for a graph without cycles on graphs that have one (F201); minimum\_ and maximum\_cycle\_mean return the sum of \|cost\| for a graph without cycles once that sum passes about 1.3e8 (F450). [Full reason](measures/paths-and-distances/cycle_ratio.html#why-cycle_ratio-boost). Before comparing, our script takes a step (`cr_mean_max`, `cr_mean_min`, `cr_mean_weighted_max`, `cr_mean_weighted_min`, `cr_ratio_max`, `cr_ratio_min`): infinity and NaN written as no value. Boost Graph Library itself returns an infinite or undefined number for a network without a cycle.

**Observed:** 2.5 where the costs are 1, 2, 3 and 7; 0.004 for the same network with every cost divided by 1000. On a directed network of 150 nodes with weights from 1e-6 to 1e6 the least mean comes out as 1.2078e-06, where it is 1.1110e-06.

**Expected:** 0.0025 = (0.002 + 0.003) / 2 in the second case, a thousandth of the first: the mean of the cycle 0 -&gt; 2 -&gt; 0. 0.004 is the mean of the other cycle.

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/howard_cycle_ratio.hpp>
#include <iostream>
using namespace boost;
typedef adjacency_list<vecS, vecS, directedS, no_property,
    property<edge_weight_t, double, property<edge_index_t, int>>> G;

// two cycles of two arcs through node 0: 0 -> 1 -> 0 of cost 1 + 7 and 0 -> 2 -> 0 of cost 2 + 3
double least(double unit) {
  G g(3);
  add_edge(0, 1, {1 * unit, 0}, g);
  add_edge(0, 2, {2 * unit, 1}, g);
  add_edge(1, 0, {7 * unit, 2}, g);
  add_edge(2, 0, {3 * unit, 3}, g);
  return minimum_cycle_mean(g, get(vertex_index, g), get(edge_weight, g), get(edge_index, g));
}

int main() {
  std::cout << "costs in units of 1: " << least(1) << "\n";        // right
  std::cout << "costs in units of 0.001: " << least(0.001) << "\n";
}
```

Prints (environment `boost`):

```
costs in units of 1: 2.5
costs in units of 0.001: 0.004
```

**Notes:** The tolerance is documented: the page of these functions prints the default FloatTraits::epsilon() of -0.005 and says that it "controls the 'tolerance' of the algorithm", that with a larger one "there is a risk to skip a global optima", and that "the best option is to leave this parameter unchanged" (documentation of Boost 1.85 to 1.91). So this is a limitation. What a user should know is that the tolerance is absolute: costs should be scaled so that 0.005 is small beside them, or another FloatTraits passed. In boost/graph/howard\_cycle\_ratio.hpp (Boost Software License) the arc chosen at a node changes only where that improves the node's distance by more than epsilon, so the mean lies at most 0.005 from the right one. On the random digraphs tried with whole costs from -3 to 7 no value was off. That a graph with a cycle can be reported as one without is F201.

## F371 The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one {#f371}

Tool: [powerlaw](tools/powerlaw.html) 2.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use the D of a power-law fit, or let Fit choose xmin, most of all on small samples.

Last tested: 2.0.0, 2026-12-25.

**Entry:** [Power-law fit of a degree distribution](measures/statistical-fitting/power_law_fit.html#power_law_fit) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The Kolmogorov-Smirnov distance D leaves out the gap at the data points, so D can be too small and the chosen cut-off another one (F371). [Full reason](measures/statistical-fitting/power_law_fit.html#why-power_law_fit-powerlaw).

**Observed:** On the degrees of the southern women network the fit from 8 on has D 0.1238; Fit then chooses the cut-off 8. For the values 1.5, 3 and 6 on a continuous scale D is 0.2988.

**Expected:** 0.171 at the cut-off 8, larger than the 0.1349 at 7, which is therefore the cut-off of smallest distance; 0.3333 for the three values. The distance is the largest gap between the two distribution functions over all x from the cut-off on (Clauset, Shalizi and Newman 2009, equation 3.9).

**Reproduction:**

```
import numpy as np
import powerlaw
from scipy.special import zeta

# the degrees of a network of 32 nodes (southern women, Davis, Gardner and Gardner 1941)
degrees = np.repeat([2, 3, 4, 5, 6, 7, 8, 10, 12, 14], [3, 5, 8, 2, 3, 3, 5, 1, 1, 1])
options = dict(discrete=True, estimate_discrete=False, parameter_ranges={"alpha": [1, 1000]}, verbose=False)

for cut in (7, 8):
    law = powerlaw.Fit(degrees, xmin=cut, **options).power_law
    tail = degrees[degrees >= cut]
    x = np.unique(tail)
    model = lambda x: 1 - zeta(law.alpha, x) / zeta(law.alpha, cut)       # P(X < x)
    below = [np.mean(tail < v) - model(v) for v in x]
    at = [np.mean(tail <= v) - model(v + 1) for v in x]
    print(cut, "D", round(law.D, 4), "below", round(np.abs(below).max(), 4), "at", round(np.abs(at).max(), 4))
print("cut-off chosen", powerlaw.Fit(degrees, **options).xmin)

# three values of a continuous scale: the share of values <= x is 1/3, 2/3 and 1
law = powerlaw.Fit([1.5, 3.0, 6.0], xmin=1.5, parameter_ranges={"alpha": [1, 1000]}, verbose=False).power_law
model = 1 - np.array([1.0, 2.0, 4.0]) ** (1 - law.alpha)
print("continuous D", round(law.D, 4), "right", round(max(abs(np.r_[model - [0, 1/3, 2/3], [1/3, 2/3, 1] - model])), 4))
```

Prints (environment `powerlaw`):

```
7 D 0.1349 below 0.1349 at 0.1349
8 D 0.1238 below 0.1238 at 0.171
cut-off chosen 8.0
continuous D 0.2988 right 0.3333
```

**Notes:** The package documents D as the largest difference between the cumulative distribution functions of the data and of the fit, and statistics.cdf as "the portion of the data that is less than or equal to X". The source was read (MIT): statistics.cdf returns the share below X, numpy.searchsorted(data, data, side='left') / n, so at each data point the step of the data is left out; the lines with side='right' stand beside it as comments. With the documented function alone D would be 0.171 at the cut-off 8 as well. igraph's distance has the same omission for whole numbers (F108).

References: [clauset2009powerlaw](references.html#clauset2009powerlaw)

## F372 Weighted center and periphery return nodes that are not the center or the periphery when the lengths differ by eight orders of magnitude {#f372}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use center or periphery with weights where the shortest edge is below 1e-8 of the longest distance.

Last tested: 4.6, 2026-12-25.

**Entry:** [Center](measures/paths-and-distances/graph_center.html#dm_center) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted center and periphery return nodes that are not the center or the periphery when the lengths differ by eight orders of magnitude (F372). [Full reason](measures/paths-and-distances/graph_center.html#why-dm_center-graphtool).

**Observed:** Node 1 as the center of the path 0-1-2-3-4-5-6 with lengths 1, 1, 1, 1, 1, 1e9, and node 5 as its periphery.

**Expected:** Node 5 as the center, whose farthest node lies at 1e9, the least of all, and nodes 0 and 6 as the periphery, which lie 1e9 + 5 apart. graph-tool returns the center as the periphery.

**Reproduction:**

```
import graph_tool.all as gt

gt.openmp_set_num_threads(1)
# a path 0-1-2-3-4-5-6: five edges of length 1 and one of 1e9
g = gt.Graph(directed=False)
w = g.new_ep('double')
g.add_vertex(7)
g.add_edge_list([(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 4, 1), (4, 5, 1), (5, 6, 1e9)], eprops=[w])
print('center:', gt.center(g, weights=w).tolist())
print('periphery:', gt.periphery(g, weights=w).tolist())
print('eccentricities:', *[f'1e9 + {x - 1e9:g}' for x in gt.eccentricity(g, weights=w, epsilon=0).a])
```

Prints (environment `graph-tool`):

```
center: [1]
periphery: [5]
eccentricities: 1e9 + 5 1e9 + 4 1e9 + 3 1e9 + 2 1e9 + 1 1e9 + 0 1e9 + 5
```

**Notes:** The documentation defines the center as the nodes of least eccentricity and says that "eccentricities that differ by a relative amount of at most 10^-12 are considered equal"; these differ by 1e-9 and more. gt.eccentricity has a documented parameter epsilon, a relative error of 1e-8 unless given, and with the default it returns 1e9 + 8 for node 5; center and periphery take no such parameter and do not mention the error, and the nodes returned are the least and the largest of those values. In the sweep the eccentricities with epsilon = 0 are exact on all 1000 connected random networks of 3 to 10 nodes with whole lengths of up to 1e9. Which nodes come out depends on the number of threads: with four the center is given as node 4 and the periphery is right. On an 8-node cycle with weights from 6.5e-5 to 7.4e5 the periphery comes out as node 2, where nodes 1 and 5 lie farthest apart. Run as a black box; the documentation was read.

**Sweep:** the counts over many graphs come from [`F372.py`](data/sweeps/F372.py) (environment `graph-tool`), which prints:

```
connected random networks of 3 to 10 nodes with whole lengths of up to 1e9: 1000
eccentricities other than the exact ones with epsilon = 0: 0
```

## F380 EstimateBetweenness draws one source more than asked for and divides by the number asked for {#f380}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: defect. Status: reproduced.

**You are affected if** you use EstimateBetweenness with few samples: every score is too large by the factor (k + 1) / k on average.

Last tested: 11.3, 2026-12-24.

**Entry:** [Approximate betweenness (sampling)](measures/centrality/betweenness.html#betweenness_approx) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: EstimateBetweenness draws one source more than asked for and divides by the number asked for (F380). [Full reason](measures/centrality/betweenness.html#why-betweenness_approx-networkit).

**Observed:** On a cycle, where every source adds the same, the total over the nodes is exactly (k + 1) / k times the exact one, in every run, with parallel and normalized on or off: 2 times for k = 1, 1.0625 times for k = 16.

**Expected:** The exact total: any k sources, scaled by n / k, give it on a cycle. The documentation calls nSamples the number of samples and says that the contributions are weighted to avoid a biased estimate.

**Reproduction:**

```
import networkit as nk
G = nk.Graph(8)
for i in range(8):
    G.addEdge(i, (i + 1) % 8)                     # a cycle: every source adds the same total
exact = sum(nk.centrality.Betweenness(G).run().scores())
print(exact)
for k in (1, 2, 4, 16, 100):
    print(k, round(sum(nk.centrality.EstimateBetweenness(G, k).run().scores()) / exact, 6))
```

Prints (environment `networkit`):

```
72.0
1 2.0
2 1.5
4 1.25
16 1.0625
100 1.01
```

**Notes:** The source was read (MIT, networkit/cpp/centrality/EstimateBetweenness.cpp, release 11.3 and the master branch of December 2026): the sources are drawn by `for (count i = 0; i <= nSamples; ++i)`, which is nSamples + 1 draws, and the sum is scaled by 2 n / nSamples. The weighting itself is right. The bias does not go away with more runs, only with a larger k: on a road-like graph of 256 nodes with k = 16 the mean total over many runs is 1.06 times the exact one.

## F381 With negative weights eigenvector centrality can be the vector of another eigenvalue {#f381}

Tool: [GraphBLAS algorithms](tools/graphblas.html) 2023.10.0. Kind: limitation. Status: reproduced.

Last tested: 2023.10.0, 2026-12-25.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges): graphblas-algorithms accepts only simple graphs, so parallel edges collapse into one and the last weight wins; the reference value counts each edge. [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-graphblas).

**Observed:** Two equal scores, which solve lambda x = A x for lambda = -0.5. NetworkX's own eigenvector\_centrality returns the same.

**Expected:** The documentation asks for the vector of the eigenvalue of largest modulus that is positive: 0.5, whose vector is (0.7071, -0.7071) or its negative, or a refusal.

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_edge(0, 1, weight=-0.5)
for backend in ('graphblas', None):
    x = nx.eigenvector_centrality(G, weight='weight', backend=backend)
    x = {v: round(float(s), 4) for v, s in x.items()}
    print(backend or 'networkx', x, 'eigenvalue', -0.5 * x[1] / x[0])
```

Prints (environment `graphblas`):

```
graphblas {0: 0.7071, 1: 0.7071} eigenvalue -0.5
networkx {0: 0.7071, 1: 0.7071} eigenvalue -0.5
```

**Notes:** The power iteration on A + I starts from a vector of equal numbers and never leaves the vectors orthogonal to the leading one where the leading one sums to 0. The documentation calls that start "a safe choice" with which a projection on the leading vector "certainly happens"; that holds for weights that are not negative (Perron and Frobenius), and it promises nonnegative values. So a negative weight is outside what it covers, a missing input check, and this is a limitation. The vector is wrong, not only its sign. NetworkX's eigenvector\_centrality\_numpy does not iterate from that start. No sign of a vector whose entries sum to 0 is documented, so the definition of eigenvector\_weighted\_networkx gives no value there.

## F390 average\_degree\_connectivity with weights returns a mean over edges, not the mean over the nodes of degree k that its documentation describes {#f390}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use average\_degree\_connectivity with weight, where nodes of the same degree have different strengths.

Last tested: 3.7, 2026-12-25.

**Entry:** [Average degree connectivity](measures/mixing-and-assortativity/average_neighbor_degree.html#avg_deg_conn) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: average\_degree\_connectivity of a directed graph, with the default source and target in+out, sums over successors only and divides by the total degree (F139); average\_degree\_connectivity with weights returns a mean over edges, not the mean over the nodes of degree k that its documentation describes (F390). [Full reason](measures/mixing-and-assortativity/average_neighbor_degree.html#why-avg_deg_conn-networkx).

**Observed:** 1.25 at degree 1: (2 + 2 + 3 + 3) / (1 + 1 + 3 + 3), the weighted sums of the nodes added up over their strengths added up, so that a node counts by its strength

**Expected:** 1.5, the mean of 2, 2, 1 and 1. The documentation calls the result "the average nearest neighbor degree of nodes with degree k" and defines the weighted value per node with 1 / s\_i, after Barrat et al. (2004), whose k\_nn(k) is a mean over the nodes of degree k

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_weighted_edges_from([(0, 1, 1), (1, 2, 1), (3, 4, 3)])
k = nx.average_neighbor_degree(G, weight='weight')
print(k)
print(sum(k[v] for v in (0, 2, 3, 4)) / 4)            # the four nodes of degree 1
print(nx.average_degree_connectivity(G, weight='weight')[1])
```

Prints (environment `main`):

```
{0: 2.0, 1: 1.0, 2: 2.0, 3: 1.0, 4: 1.0}
1.5
1.25
```

**Notes:** The two agree without weights, where the nodes of one degree share a divisor, and wherever those nodes have equal strengths, so the example in the documentation does not show the difference. On the co-appearance network of Les Miserables the value at degree 1 is 15.5238 against 17.0588.

References: [barrat2004architecture](references.html#barrat2004architecture)

## F391 naive\_greedy\_modularity\_communities makes a merge that gains nothing, because rounding makes it look like a gain {#f391}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use naive\_greedy\_modularity\_communities: now and then two communities are one although joining them does not raise the modularity.

Last tested: 3.7, 2026-12-25.

**Entry:** [Naive greedy nx](measures/communities/modularity_maximization.html#cnx_naive_greedy_nx) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: naive\_greedy\_modularity\_communities makes a merge that gains nothing, because rounding makes it look like a gain (F391). [Full reason](measures/communities/modularity_maximization.html#why-cnx_naive_greedy_nx-networkx).

**Observed:** {0, 2} and {3, 6} are joined. The modularity is 23/72 before and after; in floating point the sums are 0.3194444444444444 and 0.3194444444444445, and the difference of one unit in the last place counts as a gain.

**Expected:** {0, 2}, {3, 6} and {1, 4, 5}. The documentation says that the procedure "joins the pair of communities that most increases modularity until no such pair exists", and at this point none exists.

**Reproduction:**

```
from fractions import Fraction
import networkx as nx
G = nx.Graph([(4, 5), (2, 3), (3, 6), (2, 4), (0, 2), (1, 5)])
got = nx.community.naive_greedy_modularity_communities(G)
print([sorted(c) for c in got])
def modularity(parts):                                   # in whole fractions
    m = G.number_of_edges()
    return sum(Fraction(G.subgraph(c).number_of_edges(), m)
               - Fraction(sum(d for _, d in G.degree(c)), 2 * m) ** 2 for c in parts)
before = [{0, 2}, {3, 6}, {1, 4, 5}]                     # one merge earlier
print(modularity(before), modularity(got))
print(nx.community.modularity(G, before), nx.community.modularity(G, got))
```

Prints (environment `main`):

```
[[0, 2, 3, 6], [1, 4, 5]]
23/72 23/72
0.3194444444444444 0.3194444444444445
```

**Notes:** The whole partition's modularity is added up anew for every pair and compared with &gt; and no margin, so the order of the terms decides whether an equal value is larger. In the sweep, on 22 of 1000 random graphs of 5 to 9 nodes, the function returns fewer communities than it does with the same sums in whole fractions, and never with a lower modularity: the merge gained 0. The gain of a merge needs no such sum: it is a difference of two products of whole numbers.

**Sweep:** the counts over many graphs come from [`F391.py`](data/sweeps/F391.py) (environment `main`), which prints:

```
random graphs of 5 to 9 nodes: 1000
fewer communities than with the sums in whole fractions: 22, of them with a lower modularity: 0
```

References: [clauset2004finding](references.html#clauset2004finding)

## F400 cluster\_spinglass reports a modularity that is not that of its partition {#f400}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you read modularity() or $modularity from the result of cluster\_spinglass on a graph with weights or parallel edges; modularity(g, membership(x), weights = w) is right.

Last tested: 2.3.4, 2026-12-25.

**Entry:** [Spinglass](measures/communities/spinglass.html#spinglass) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: cluster\_spinglass reports a modularity that is not that of its partition (F400). [Full reason](measures/communities/spinglass.html#why-spinglass-igraph).

**Observed:** 0.25 for the one group of both nodes of two nodes joined by two edges.

**Expected:** 0, the modularity of any partition into one group. The help page of communities says that modularity() "gives the modularity score of the partitioning" and refers to modularity.igraph(), which gives 0.

**Reproduction:**

```
library(igraph)
g <- make_graph(c(1, 2, 1, 2), directed = FALSE)       # two nodes joined by two edges
x <- cluster_spinglass(g)
cat("groups", length(x), "reported", modularity(x), "modularity of the partition", modularity(g, membership(x)), "\n")
```

Prints (environment `r`):

```
groups 1 reported 0.25 modularity of the partition 0
```

**Notes:** In the sweep the reported value differs from modularity() of the same groups on 198 of 200 random connected graphs of 6 nodes with weights 1 to 3 and on 199 of 200 multigraphs, and on none of 200 simple graphs without weights. It is no other scaling: on two triangles joined by an edge it is 0.3571 with every weight 1 and 0.0807 with every weight 10. The partition itself is not in question. Run as a black box.

**Sweep:** the counts over many graphs come from [`F400.R`](data/sweeps/F400.R) (environment `r`), which prints:

```
random connected simple graphs without weights, 6 nodes: 200; reported value other than modularity() of the groups: 0
random connected graphs with weights 1 to 3, 6 nodes: 200; reported value other than modularity() of the groups: 198
random connected multigraphs, 6 nodes: 200; reported value other than modularity() of the groups: 199
```

## F401 Degree assortativity of a directed network is not the correlation its help names {#f401}

Tool: [bctpy](tools/bctpy.html) 0.6.1. Kind: defect. Status: reproduced.

**You are affected if** you use assortativity\_bin on a directed network (flag 1 to 4).

Last tested: 0.6.1, 2026-12-25.

**Entry:** [Assortativity degree](measures/mixing-and-assortativity/assortativity_coefficient.html#assortativity_degree) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Degree assortativity of a directed network is not the correlation its help names (F401). [Full reason](measures/mixing-and-assortativity/assortativity_coefficient.html#why-assortativity_degree-bctpy).

**Observed:** -0.666667 for the arcs 0 -&gt; 1, 0 -&gt; 2, 0 -&gt; 3, 1 -&gt; 2 with flag 1.

**Expected:** -0.577350, the "out-degree/in-degree correlation" of the help text: the Pearson correlation, over the links, of the out-degree at the source with the in-degree at the target (Newman 2003).

**Reproduction:**

```
import bct
import numpy as np
A = np.zeros((4, 4))
for a, b in [(0, 1), (0, 2), (0, 3), (1, 2)]:
    A[a, b] = 1
out, into = A.sum(axis=1), A.sum(axis=0)
i, j = np.nonzero(A)
print("%.6f" % bct.assortativity_bin(A, 1))
print("correlation of out-degree at the source and in-degree at the target %.6f" % np.corrcoef(out[i], into[j])[0, 1])
```

Prints (environment `bctpy`):

```
-0.666667
correlation of out-degree at the source and in-degree at the target -0.577350
```

**Notes:** The formula is Newman's for undirected networks (2002, eq. 4), whose means and variances run over both ends together. The same as in the toolbox bctpy is ported from (F058). Undirected networks (flag 0) are right.

## F402 PageRank with solver='diteration' loses rank at random where it runs on several threads {#f402}

Tool: [scikit-network](tools/sknetwork.html) 0.33.5. Kind: defect. Status: reproduced.

**You are affected if** you use PageRank with solver='diteration' on a machine with more than one processor; with OMP\_NUM\_THREADS=1 it is right.

Last tested: 0.33.5, 2026-12-25.

**Entry:** [Pagerank](measures/centrality/pagerank.html#pagerank) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: PageRank's default solver gives a node without out-links a larger restart weight instead of spreading its rank (F087); PageRank with solver='diteration' loses rank at random where it runs on several threads (F402). [Full reason](measures/centrality/pagerank.html#why-pagerank-sknetwork).

**Observed:** On a random directed graph of 2,000 nodes some calls with 4 threads are more than 0.01 off in the sum over the nodes, the worst seen 0.04, and the same call gives different scores from one time to the next. On the graph of one arc 0 -&gt; 1 a call returned 0.5, 0.5 for 0.350877, 0.649123.

**Expected:** The scores that one thread gives on every call, 1.7e-7 from those of the solver 'RH' in sum.

**Reproduction:**

```
import os
import subprocess
import sys

program = """
import numpy as np
from scipy import sparse
from sknetwork.ranking import PageRank
rng = np.random.default_rng(0)
A = sparse.csr_matrix((np.ones(20000), (rng.integers(0, 2000, 20000), rng.integers(0, 2000, 20000))), shape=(2000, 2000))
right = PageRank(solver="RH", n_iter=200).fit_predict(A)
worst = 0
for call in range(3000):
    x = PageRank(solver="diteration", n_iter=200, tol=1e-6).fit_predict(A)
    worst = max(worst, abs(x - right).sum())
    if worst > 0.01:
        break
print("scores of some call more than 0.01 off in sum:", bool(worst > 0.01))
"""
for threads in ("1", "4"):
    env = dict(os.environ, OMP_NUM_THREADS=threads, OMP_WAIT_POLICY="passive")
    p = subprocess.run([sys.executable, "-c", program], env=env, capture_output=True, text=True)
    print(threads, "thread(s),", p.stdout.strip())
```

Prints (environment `sknetwork`):

```
1 thread(s), scores of some call more than 0.01 off in sum: False
4 thread(s), scores of some call more than 0.01 off in sum: True
```

**Notes:** The source was read (BSD, sknetwork/linalg/diteration.pyx): the loop over the nodes runs in parallel (prange), and each step reads the rank waiting at a node and then sets it to 0, while other threads add to the same array without a lock. What arrives between the read and the reset is lost, and the scores are scaled to sum 1 afterwards, which hides the loss. How often it happens depends on the machine and its load.

## F403 Weighted clustering is scaled by the largest weight, a self-loop's included {#f403}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-25.

**Entry:** [Clustering](measures/descriptive-statistics/local_clustering.html#clustering) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** A loop of weight 8 at one corner of a triangle with weights 1 takes the coefficient of every node from 1 to 0.125.

**Expected:** 1 at every node where the weights are scaled by the largest weight between two distinct nodes, a loop being no side of a triangle.

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_weighted_edges_from([(0, 1, 1), (1, 2, 1), (2, 0, 1)])
print(nx.clustering(G, weight='weight'))
G.add_edge(0, 0, weight=8)
print(nx.clustering(G, weight='weight'))
```

Prints (environment `main`):

```
{0: 1.0, 1: 1.0, 2: 1.0}
{0: 0.125, 1: 0.125, 2: 0.125}
```

**Notes:** The documentation gives the formula: the weights are "normalized by the maximum weight in the network", and the value follows it, so this is a convention. A note on the same page says "Self loops are ignored", which holds for the triangles and the degrees and not for this maximum. average\_clustering does the same. On a table of migration between states, whose largest entry is on the diagonal, the values are 35.7 times smaller than without it.

## F404 Maximum flow by push-relabel ends the process on capacities that are not sums of powers of two {#f404}

Tool: [graph-tool](tools/graphtool.html) 4.1. Kind: defect. Status: reproduced.

**You are affected if** you use push\_relabel\_max\_flow of graph-tool 4.1 with capacities such as 0.1 and 0.2 (4.6 is right; 4.2 to 4.5 were not run).

Last tested: 4.6, 2026-12-25. **Fixed in 4.6:** every process of the program returned, and no random network tried of the same kind ended the process; graph-tool 4.2 to 4.5 were not run, so the repair may be older.

**Entry:** [Max flow](measures/components-and-connectivity/max_flow.html#max_flow) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Maximum flow by push-relabel ends the process on capacities that are not sums of powers of two (F404, fixed in 4.6). [Full reason](measures/components-and-connectivity/max_flow.html#why-max_flow-graphtool).

**Observed:** a segmentation fault: the Python process ends without an exception

**Expected:** a flow of 0: no arc leads to the sink

**Reproduction:**

```
import multiprocessing as mp
import graph_tool.all as gt


def flow(capacities):
    g = gt.Graph(directed=True)  # two arcs 0 -> 1; nodes 2 and 3 have no arc
    g.add_vertex(4)
    c = g.new_ep('double')
    for x in capacities:
        c[g.add_edge(0, 1)] = x
    gt.push_relabel_max_flow(g, 0, 3, c)  # nothing can reach node 3: the flow is 0


for capacities in [(0.25, 0.5), (0.2, 0.6)]:
    codes = []
    for _ in range(30):  # not every run ends so
        p = mp.get_context('fork').Process(target=flow, args=(capacities,))
        p.start()
        p.join()
        codes.append(p.exitcode)
    print('capacities', *capacities, 'a process ended by a signal:', any(x < 0 for x in codes))
```

Prints (environment `graph-tool`):

```
capacities 0.25 0.5 a process ended by a signal: False
capacities 0.2 0.6 a process ended by a signal: True
```

Prints with 4.6:

```
capacities 0.25 0.5 a process ended by a signal: False
capacities 0.2 0.6 a process ended by a signal: False
```

**Notes:** The capacities 0.25 and 0.5, which are exact in double precision, give the flow. Some random directed networks of 3 to 14 nodes with capacities 0.1 to 0.7 ended the process as well. Run as a black box.

## F405 The minimum cut read from a push-relabel flow can leave source and sink on one side {#f405}

Tool: [graph-tool](tools/graphtool.html) 4.1. Kind: defect. Status: reproduced.

**You are affected if** you use minimum\_st\_cut after push\_relabel\_max\_flow of graph-tool 4.1 with capacities such as 0.1 and 0.2 (4.6 is right; 4.2 to 4.5 were not run).

Last tested: 4.6, 2026-12-25. **Fixed in 4.6:** the program prints the right side, and the cut was one on every random network tried of the same kind; graph-tool 4.2 to 4.5 were not run, so the repair may be older.

**Entry:** [Min cut](measures/components-and-connectivity/global_min_cut.html#min_cut) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The minimum cut read from a push-relabel flow can leave source and sink on one side (F405, fixed in 4.6). [Full reason](measures/components-and-connectivity/global_min_cut.html#why-min_cut-graphtool).

**Observed:** the side 1 0 1 1, with the sink on the side of the source, for a flow of 1.0

**Expected:** the side 1 0 1 0 and a flow of 1.0, the capacity of the two arcs from node 0 to node 3

**Reproduction:**

```
import graph_tool.all as gt

arcs = [(1, 0, 0.7), (0, 2, 0.6), (0, 3, 0.5), (1, 2, 0.5), (0, 3, 0.5), (1, 0, 0.2), (0, 2, 0.5)]
g = gt.Graph(directed=True)
g.add_vertex(4)
c = g.new_ep('double')
for a, b, x in arcs:
    c[g.add_edge(a, b)] = x
residual = gt.push_relabel_max_flow(g, 0, 3, c)
side = [int(x) for x in gt.minimum_st_cut(g, 0, c, residual).a]
print('side of nodes 0 to 3:', *side)
print('source and sink apart:', side[0] != side[3])
print('flow into the sink:', round(float(c.a[2] - residual.a[2] + c.a[4] - residual.a[4]), 6))
```

Prints (environment `graph-tool`):

```
side of nodes 0 to 3: 1 0 1 1
source and sink apart: False
flow into the sink: 1.0
```

Prints with 4.6:

```
side of nodes 0 to 3: 1 0 1 0
source and sink apart: True
flow into the sink: 1.0
```

**Notes:** The flow stops a rounding short of the largest, so a way from the source to the sink stays open and the search for the side of the source reaches the sink. It is rare on small random directed networks. Run as a black box.

## F406 Eigenvector centrality of an undirected graph without edges is an arbitrary vector where the documentation says zero {#f406}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you call eigenvector of graph-tool 4.6 on an undirected graph without edges, or one whose weights are all 0.

Last tested: 4.6, 2026-12-25.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Eigenvector centrality of an undirected graph without edges is an arbitrary vector where the documentation says zero (F406). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-graphtool). Before comparing, our script takes a step (`eigenvector`, `eigenvector_networkx`, `eigenvector_undirected`, `eigenvector_weighted`, `eigenvector_weighted_networkx`): divided by its largest entry, or by its length for the unit-length form; turned to a positive sum. graph-tool itself returns a vector of another length: the definition leaves the length free; a vector of either sign: the definition leaves the sign free.

**Observed:** a unit vector without meaning, with negative entries: 0.383, 0.209, 0.379, -0.547, 0.606 on five nodes

**Expected:** zero at every node: 'If the graph has no edges, it is zero, and the eigenvector values will be zero as well' (documentation of graph\_tool.centrality.eigenvector, the same in 4.1 and 4.6)

**Reproduction:**

```
import graph_tool.all as gt

for n, edges in [(4, []), (4, [(0, 1)])]:
    for directed in (False, True):
        g = gt.Graph(directed=directed)
        g.add_vertex(n)
        g.add_edge_list(edges)
        value, x = gt.eigenvector(g)
        print(len(edges), 'edges, directed:', directed, 'the vector is zero:', not any(x.a))
```

Prints (environment `graph-tool`):

```
0 edges, directed: False the vector is zero: False
0 edges, directed: True the vector is zero: True
1 edges, directed: False the vector is zero: False
1 edges, directed: True the vector is zero: False
```

**Notes:** 4.1 returns zeros on the same graphs, and 4.6 does on directed ones. The documentation of 4.6 gives the Lanczos method for undirected graphs, where 4.1 had the power method. Run as a black box.

## F407 The count of shortest paths is 0 where a cycle of length 0 lies on the way {#f407}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use count\_shortest\_paths of graph-tool 4.6 with weights, some of which are 0.

Last tested: 4.6, 2026-12-25.

**Entry:** [Paths count](measures/paths-and-distances/path_counts.html#paths_count) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Counting shortest paths on a weighted graph misses paths (F126, fixed in 4.6); The count of shortest paths is 0 where a cycle of length 0 lies on the way (F407). [Full reason](measures/paths-and-distances/path_counts.html#why-paths_count-graphtool).

**Observed:** 0 paths to a node at distance 2

**Expected:** 1, the path 0 1 2 3, the only one that visits no node twice

**Reproduction:**

```
import graph_tool.all as gt

g = gt.Graph(directed=True)
g.add_edge_list([(0, 1), (1, 2), (2, 1), (2, 3)])  # 1 and 2 are joined both ways
for lengths in [(1, 1, 1, 1), (1, 0, 0, 1)]:
    w = g.new_ep('int', vals=lengths)
    print('lengths', *lengths, 'distance', gt.shortest_distance(g, 0, 3, weights=w),
          'count', int(gt.count_shortest_paths(g, 0, 3, weights=w)))
```

Prints (environment `graph-tool`):

```
lengths 1 1 1 1 distance 3 count 1
lengths 1 0 0 1 distance 2 count 0
```

**Notes:** 4.1 counts 1 here. A single undirected edge of length 0 has the same effect, as it can be walked both ways. A walk may go round the cycle any number of times at no cost, so all shortest walks are without number, which 0 does not say either. Run as a black box.

## F408 The default regularizer of the Bethe Hessian is 1 where the documented formula gives less {#f408}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you call bethe\_hessian of graph-tool 4.6 without r on a sparse graph, one whose mean excess degree is below 1 (a path, a set of short chains).

Last tested: 4.6, 2026-12-25.

**Entry:** [Bethe hessian](measures/matrices-and-spectra/bethe_hessian.html#gm_bethe_hessian) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The default regularizer of the Bethe Hessian is 1 where the documented formula gives less (F408). [Full reason](measures/matrices-and-spectra/bethe_hessian.html#why-gm_bethe_hessian-graphtool).

**Observed:** the matrix for r = 1, the Laplacian

**Expected:** the matrix for r = sqrt(sum k^2 / sum k - 1) = 0.707107, as documented and as r given returns

**Reproduction:**

```
import graph_tool.all as gt
import numpy as np

g = gt.Graph(directed=False)
g.add_edge_list([(0, 1), (1, 2)])
k = g.degree_property_map('total').a
r = float(np.sqrt((k ** 2).sum() / k.sum() - 1))       # the documented default
print('documented r', round(r, 6))
print('default  ', gt.bethe_hessian(g).toarray()[0].round(6).tolist())
print('r given  ', gt.bethe_hessian(g, r=r).toarray()[0].round(6).tolist())
print('r = 1    ', gt.bethe_hessian(g, r=1).toarray()[0].round(6).tolist())
```

Prints (environment `graph-tool`):

```
documented r 0.707107
default   [1.0, -1.0, 0.0]
r given   [0.5, -0.707107, 0.0]
r = 1     [1.0, -1.0, 0.0]
```

**Notes:** The documentation says: if not given, r = sqrt(sum k\_i^2 / sum k\_i - 1) is used. Where that is 1 or more the default agrees. bethe\_hessian is new in 4.6. Run as a black box.

## F409 Communicability betweenness of an undirected graph is wrong, even negative, where nodes are far apart {#f409}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use communicability\_betweenness of graph-tool on an undirected graph with long shortest paths (a path of 18 nodes or more, a sparse network of 200).

Last tested: 4.6, 2026-12-25.

**Entry:** [Communicability betweenness](measures/centrality/communicability_betweenness.html#cx_communicability_betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Communicability betweenness of an undirected graph is wrong, even negative, where nodes are far apart (F409). [Full reason](measures/centrality/communicability_betweenness.html#why-cx_communicability_betweenness-graphtool).

**Observed:** On the undirected path of 24 nodes -0.037 at the end node and 0.095 at its neighbour on one machine, -0.030 and 0.129 on another: rounding, whose digits hang on the linear algebra library, and a share of walks below 0

**Expected:** 0.0016 and 0.0886, from a sum of terms that are not negative; the same path with an arc each way gives them

**Reproduction:**

```
import graph_tool.all as gt

n = 24                              # a path; how far off the values are varies with the machine
arcs = [(i, i + 1) for i in range(n - 1)]
for name, directed, edges in (('undirected', False, arcs), ('both arcs', True, arcs + [(b, a) for a, b in arcs])):
    g = gt.Graph(directed=directed)
    g.add_edge_list(edges)
    b = gt.communicability_betweenness(g).a
    print(name, 'end node and its neighbour within 0.001 of the exact 0.0016 and 0.0886:',
          bool(abs(b[0] - 0.0016) < 0.001 and abs(b[1] - 0.0886) < 0.001))
```

Prints (environment `graph-tool`):

```
undirected end node and its neighbour within 0.001 of the exact 0.0016 and 0.0886: False
both arcs end node and its neighbour within 0.001 of the exact 0.0016 and 0.0886: True
```

**Notes:** A value below 0 is impossible: the measure is a mean of shares of walks. It divides by the communicability of each pair, 4e-23 for the ends of the path; graph-tool takes the exponential of an undirected graph from its eigenvectors, as documented, which leaves an error of about 1e-16 in every entry. For a digraph it scales and squares, which keeps the small entries. On the 200-node network activsg200 the undirected values are off by up to 3.7e-3 (0.0502 at node 73, where the exact value is 0.0538). As in NetworkX and centiserve (F109), from other causes of rounding. Run as a black box.

## F420 The change statistics of Symmetrize(rule = "weak") leave out the pairs tied both ways {#f420}

Tool: [ergm (statnet)](tools/ergm.html) 4.12.0. Kind: defect. Status: reproduced.

**You are affected if** you fit a model with a term inside Symmetrize(rule = "weak"), or simulate from one, on a directed network with mutual ties.

Last tested: 4.12.0, 2026-12-25.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** 0 for the tie 1 -&gt; 3 of a network where 1 and 2 are tied both ways and 2 -&gt; 3. Without the tie 2 -&gt; 1 the same change statistic is 1.

**Expected:** 1 in both networks: the weakly symmetrized network has the ties 1 - 2 and 2 - 3 either way, so 1 -&gt; 3 closes a triangle, and ergm's own summary() goes from 0 to 1.

**Reproduction:**

```
suppressPackageStartupMessages(library(ergm))
nw <- network.initialize(3, directed = TRUE)
add.edges(nw, c(1, 2, 2), c(2, 1, 3))      # 1 -> 2, 2 -> 1, 2 -> 3
with <- nw
with[1, 3] <- 1                            # and 1 -> 3, which closes the triangle 1 - 2 - 3
f <- function(x) unname(summary(x ~ Symmetrize(~triangle, rule = "weak")))
cat("statistic without and with the tie 1 -> 3:", f(nw), f(with), "\n")
m <- ergmMPLE(nw ~ Symmetrize(~triangle, rule = "weak"), output = "array")
cat("change statistic of 1 -> 3:", m$predictor[1, 3, 1], "\n")
nw[2, 1] <- 0                              # the same network without 2 -> 1
m <- ergmMPLE(nw ~ Symmetrize(~triangle, rule = "weak"), output = "array")
cat("change statistic of 1 -> 3 without the tie 2 -> 1:", m$predictor[1, 3, 1], "\n")
```

Prints (environment `r`):

```
statistic without and with the tie 1 -> 3: 0 1 
change statistic of 1 -> 3: 0 
change statistic of 1 -> 3 without the tie 2 -> 1: 1 
```

**Notes:** On the directed networks compared the sums of the change statistics equal those counted in the symmetrized network less every pair tied both ways, and where that differs from the change of summary() they differ from it. The statistic itself is right on all. simulate() adds up the same changes: in networks simulated from the network above, the statistic it reports often differs from summary() of the network. Run as a black box.

## F430 eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop {#f430}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use eigenvector\_centrality on a graph of two nodes that no edge joins and that has self-loops.

Last tested: 1.0.0, 2026-12-25.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error (F121); eigenvector\_centrality(directed=False) fails on a directed graph (F242); eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop (F430). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-pyigraph).

**Observed:** (1, 0) whichever node has the more or the heavier loops, beside the right eigenvalue, 4 for two loops: the pair returned is no eigenvector of that eigenvalue on the first graph. Directed or not, weighted or not, the same. Three nodes, and two nodes with an edge between them, give the right vector. R igraph 1.6.0 gives (1, 0) as well.

**Expected:** (0, 1) on the first graph: the matrix is diagonal, with 2 and 4, so the eigenvector of 4 is node 1's alone. Renaming the nodes must rename the values.

**Reproduction:**

```
import random
import igraph
for loops in ([(0, 0), (1, 1), (1, 1)], [(1, 1), (0, 0), (0, 0)]):      # one loop and two, then the same graph with its nodes renamed
    random.seed(1)
    print(loops, igraph.Graph(n=2, edges=loops).eigenvector_centrality(return_eigenvalue=True))
```

Prints (environment `pyigraph`):

```
[(0, 0), (1, 1), (1, 1)] ([1.0, 0.0], 4.0)
[(1, 1), (0, 0), (0, 0)] ([1.0, 0.0], 4.0)
```

**Notes:** Run as a black box. hub\_score and authority\_score on two nodes go wrong in the same place (F122).

## F431 edge\_bfs without a source lists the edges node by node, not in the order of a breadth-first search {#f431}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call edge\_bfs(G) without a source and use the order or the direction of the edges.

Last tested: 3.7, 2026-12-26.

**Entry:** [Edge bfs](measures/traversal-trees-and-dags/breadth_first_search.html#trav_edge_bfs) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: edge\_bfs without a source lists the edges node by node, not in the order of a breadth-first search (F431). [Full reason](measures/traversal-trees-and-dags/breadth_first_search.html#why-trav_edge_bfs-networkx).

**Observed:** (0, 3), (1, 2), (2, 3) on the path 0 - 3 - 2 - 1: the edge 1 - 2 comes before the edge 3 - 2 that leads to it, and is walked from its far end

**Expected:** (0, 3), (3, 2), (2, 1), as from the source 0. The documentation says: "If None, then a source is chosen arbitrarily and repeatedly until all edges from each node in the graph are searched", which edge\_dfs does.

**Reproduction:**

```
import networkx as nx
G = nx.Graph()
G.add_nodes_from(range(4))
G.add_edges_from([(0, 3), (3, 2), (2, 1)])      # the path 0 - 3 - 2 - 1
print('edge_bfs(G)    ', list(nx.edge_bfs(G)))
print('edge_bfs(G, 0) ', list(nx.edge_bfs(G, 0)))
print('edge_dfs(G)    ', list(nx.edge_dfs(G)))
```

Prints (environment `main`):

```
edge_bfs(G)     [(0, 3), (1, 2), (2, 3)]
edge_bfs(G, 0)  [(0, 3), (3, 2), (2, 1)]
edge_dfs(G)     [(0, 3), (3, 2), (2, 1)]
```

**Notes:** The result without a source is the result for all nodes as sources, in the order of the nodes: list(edge\_bfs(G)) == list(edge\_bfs(G, list(G))) on every network tried. With a source given, the order is that of a breadth-first search worked by hand. Run as a black box.

## F432 dedensify adds edges to an undirected graph it is documented to shrink, and the original cannot be read back {#f432}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call dedensify on an undirected graph in which nodes of high degree share neighbours among themselves (a bipartite graph, the karate club).

Last tested: 3.7, 2026-12-26.

**Entry:** [Dedensify](measures/graph-theory-and-combinatorics/dedensify.html#gb_dedensify) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: dedensify adds edges to an undirected graph it is documented to shrink, and the original cannot be read back (F432). [Full reason](measures/graph-theory-and-combinatorics/dedensify.html#why-gb_dedensify-networkx).

**Observed:** K3,3 goes from 9 edges to 12, K3,4 from 12 to 14, K4,4 stays at 16; both compressors of K3,3 are joined to all six nodes, so the two sides can no longer be told apart

**Expected:** no compressor on K3,3, or one (3 + 3 = 6 edges for 9). The documentation says: "Dedensification will only add a compressor node when doing so will reduce the total number of edges in the given graph."

**Reproduction:**

```
import networkx as nx
G = nx.complete_bipartite_graph(3, 3)
H, compressors = nx.dedensify(G, threshold=2)
print(G.number_of_edges(), 'edges, then', H.number_of_edges(), 'with', len(compressors), 'compressors')
print(sorted({tuple(sorted(H[c])) for c in compressors}))
D = nx.DiGraph([(a, b) for a in range(3) for b in range(3, 7)])      # one way: as documented
print(D.number_of_edges(), 'arcs, then', nx.dedensify(D, threshold=2)[0].number_of_edges())
```

Prints (environment `main`):

```
9 edges, then 12 with 2 compressors
[(0, 1, 2, 3, 4, 5)]
12 arcs, then 7
```

**Notes:** On an undirected graph the edge between two nodes of high degree is seen from either end: each side is grouped by the other, both groups get a compressor, and the 9 edges removed are counted twice, as 18. On the karate club two of the three compressors are such a pair (nodes 4, 5 with 0, 6, 10 and nodes 6, 10 with 0, 4, 5): together they take the edges from 8 to 10. A directed graph, the case of the paper (Maccioni and Abadi 2016), shrinks as documented. Run as a black box.

## F433 tPath searching backwards misses every path that makes two contacts at the same instant {#f433}

Tool: [tsna / networkDynamic](tools/tsna.html) 0.3.6. Kind: defect. Status: reproduced.

**You are affected if** you call tPath(direction = "bkwd", type = "latest.depart") on contacts recorded as instants or on a coarse clock, where one contact can follow another at the same time.

Last tested: 0.3.6, 2026-12-26.

**Entry:** [Temporal paths](measures/temporal-and-events/temporal_paths.html#temporal_paths) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: tPath searching backwards misses every path that makes two contacts at the same instant (F433). [Full reason](measures/temporal-and-events/temporal_paths.html#why-temporal_paths-tsna). Before comparing, our script takes a step (`temporal_earliest_arrival_strict`): half a time step subtracted. tsna / networkDynamic itself returns times on a clock of half steps, with which our script makes each contact take time. Before comparing, our script takes a step (`temporal_latest_departure`, `temporal_latest_departure_out`): subtracted from the first time plus the last. tsna / networkDynamic itself returns the earliest arrival with the time read backwards.

**Observed:** With 1 -&gt; 2 and 2 -&gt; 3 both at time 3, the forward search from 1 reaches 3 and the backward search from 3 does not find 1.

**Expected:** The same pairs from both ends, with latest departure 3 from node 1. The help page says that successive elements of a path have onset times "greater than or equal than those of the previous", and that with graph.step.time = 0, the default, "'transmission' can cross multiple edges in a single instant".

**Reproduction:**

```
suppressMessages(library(tsna))
two <- function(t) suppressMessages(networkDynamic::networkDynamic(
  base.net = network::network.initialize(3), verbose = FALSE,
  edge.spells = data.frame(onset = t, terminus = t, tail = 1:2, head = 2:3)))
from <- function(nd) is.finite(tPath(nd, 1, start = 0, end = 9)$tdist[3])
into <- function(nd) is.finite(tPath(nd, 3, direction = "bkwd", type = "latest.depart", start = 0, end = 9)$tdist[1])
cat("1 -> 2 at 3, 2 -> 3 at 4: forwards", from(two(c(3, 4))), "backwards", into(two(c(3, 4))), "\n")
cat("both at 3:                forwards", from(two(c(3, 3))), "backwards", into(two(c(3, 3))), "\n")
```

Prints (environment `r`):

```
1 -> 2 at 3, 2 -> 3 at 4: forwards TRUE backwards TRUE 
both at 3:                forwards TRUE backwards FALSE
```

**Notes:** On most of the small and real networks with contacts at whole times that were compared the latest departures read from the backward search differ from the definition, and on small random networks they differed only where two contacts share a time. The forward search is right on all of them, and so is the latest departure taken from it with the time read backwards, which is what the harness compares. Run as a black box.

## F434 Betweenness has no input check: an arc of negative length gives wrong values {#f434}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: limitation. Status: reproduced.

Last tested: 11.3, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`betweenness`, `betweenness_weighted`): halved on undirected networks. NetworKit itself returns each unordered pair of ends counted twice: twice the reference value on undirected networks.

**Observed:** 4 for node 1.

**Expected:** \[0, 2, 2, 0\]. No cycle is negative, so every distance is defined: from 0 to 1 and on to 3 the shortest way leads over 2 (2 - 2 = 0), so 2 lies between 0 and 1 and between 0 and 3, and 1 between 0 and 3 and between 2 and 3.

**Reproduction:**

```
import networkit as nk
g = nk.Graph(4, weighted=True, directed=True)
for a, b, w in [(0, 1, 1), (0, 2, 2), (2, 1, -2), (1, 3, 1)]:
    g.addEdge(a, b, w)
print(nk.centrality.Betweenness(g).run().scores())
```

Prints (environment `networkit`):

```
[0.0, 4.0, 2.0, 0.0]
```

**Notes:** The class takes such weights without a check; the documentation of APSP names Dijkstra's algorithm, which needs lengths of 0 or more. On the fixture bea\_use71 (one arc of -156 on no negative cycle) it differs from the definition at 39 of the 71 nodes, without a warning. A limitation, as F123 and F241.

## F435 betweenness\_wei has no input check: a negative connection length gives wrong values {#f435}

Tool: [bctpy](tools/bctpy.html) 0.6.1. Kind: limitation. Status: reproduced.

Last tested: 0.6.1, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization and parallel edges): BCT counts both orderings of a pair of nodes, so on an undirected network its value is exactly twice the reference value. [Full reason](measures/centrality/betweenness.html#why-betweenness-bctpy). Before comparing, our script takes a step (`betweenness`, `betweenness_weighted`): halved on undirected networks. bctpy itself returns each unordered pair of ends counted twice: twice the reference value on undirected networks.

**Observed:** 0 for node 2.

**Expected:** \[0, 2, 2, 0\]. No cycle is negative, so every distance is defined: from 0 to 1 and on to 3 the shortest way leads over 2 (2 - 2 = 0), so 2 lies between 0 and 1 and between 0 and 3, and 1 between 0 and 3 and between 2 and 3.

**Reproduction:**

```
import bct
import numpy as np
L = np.zeros((4, 4))
for a, b, w in [(0, 1, 1), (0, 2, 2), (2, 1, -2), (1, 3, 1)]:
    L[a, b] = w
print(bct.betweenness_wei(L).tolist())
```

Prints (environment `bctpy`):

```
[0.0, 2.0, 0.0, 0.0]
```

**Notes:** betweenness\_wei documents a connection-length matrix as its input; it settles the nodes by their distance, which needs lengths of 0 or more, and does not check. On the fixture bea\_use71 (one arc of -156 on no negative cycle) it differs from the definition at 48 of the 71 nodes. A limitation, as F241, the same in distance\_wei.

## F436 Betweenness from pivots is not rescaled with norm = False, so it is no unbiased estimate {#f436}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you call betweenness of graph-tool with pivots and norm = False and read the result as an estimate of the betweenness.

Last tested: 4.6, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Betweenness from pivots is not rescaled with norm = False, so it is no unbiased estimate (F436); Weighted betweenness loses or invents ties between paths whose lengths are fractions (F454). [Full reason](measures/centrality/betweenness.html#why-betweenness-graphtool).

**Observed:** On a path of 5 nodes the mean over all 10 samples of 2 pivots is \[0, 1.2, 1.6, 1.2, 0\] with norm = False, 2/5 of the exact values. With norm = True it equals the exact values.

**Expected:** \[0, 3, 4, 3, 0\], the exact values. The documentation of pivots says of the option, for either value of norm: "if the vertices are randomly chosen the result will be an unbiased estimator".

**Reproduction:**

```
from itertools import combinations
import graph_tool.all as gt

g = gt.Graph(directed=False)
g.add_edge_list([(0, 1), (1, 2), (2, 3), (3, 4)])
samples = [list(s) for s in combinations(range(5), 2)]
for norm in (True, False):
    exact = gt.betweenness(g, norm=norm)[0].a
    mean = sum(gt.betweenness(g, pivots=s, norm=norm)[0].a.copy() for s in samples) / len(samples)
    print(norm, [round(float(x), 4) for x in exact], [round(float(x), 4) for x in mean])
```

Prints (environment `graph-tool`):

```
True [0.0, 0.5, 0.6667, 0.5, 0.0] [0.0, 0.5, 0.6667, 0.5, 0.0]
False [0.0, 3.0, 4.0, 3.0, 0.0] [0.0, 1.2, 1.6, 1.2, 0.0]
```

**Notes:** With norm = False the result is the plain sum over the pivots; with norm = True it is multiplied by (n - 1) / (k - 1) at a pivot and (n - 1) / k elsewhere before it is divided by the number of pairs. The program takes every sample once, so the means are exact and hold no chance.

References: [brandes2007centrality](references.html#brandes2007centrality)

## F450 minimum\_ and maximum\_cycle\_mean return the sum of \|cost\| for a graph without cycles once that sum passes about 1.3e8 {#f450}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: defect. Status: reproduced.

**You are affected if** you call the cycle mean or ratio functions with costs that add up to more than 1.3e8 on a graph that may have no cycle.

Last tested: 1.92.0, 2026-12-26.

**Entry:** [Minimum/maximum cycle ratio and mean cycle](measures/paths-and-distances/cycle_ratio.html#cycle_ratio) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: maximum\_ and minimum\_cycle\_mean (and \_ratio) return the value for a graph without cycles on graphs that have one (F201); minimum\_ and maximum\_cycle\_mean return the sum of \|cost\| for a graph without cycles once that sum passes about 1.3e8 (F450). [Full reason](measures/paths-and-distances/cycle_ratio.html#why-cycle_ratio-boost). Before comparing, our script takes a step (`cr_mean_max`, `cr_mean_min`, `cr_mean_weighted_max`, `cr_mean_weighted_min`, `cr_ratio_max`, `cr_ratio_min`): infinity and NaN written as no value. Boost Graph Library itself returns an infinite or undefined number for a network without a cycle.

**Observed:** 2e8 and -2e8 for the path 0 -&gt; 1 -&gt; 2 with two costs of 1e8. With two costs of 1e7 the answer is right.

**Expected:** infinity and -infinity: the documentation returns them "if the graph has no cycles".

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/howard_cycle_ratio.hpp>
#include <iostream>
using namespace boost;
typedef adjacency_list<vecS, vecS, directedS, no_property,
    property<edge_weight_t, double, property<edge_index_t, int>>> G;

// 0 -> 1 -> 2: no cycle
void path(double cost) {
  G g(3);
  add_edge(0, 1, {cost, 0}, g);
  add_edge(1, 2, {cost, 1}, g);
  std::cout << "two arcs of cost " << cost << ": minimum "
            << minimum_cycle_mean(g, get(vertex_index, g), get(edge_weight, g), get(edge_index, g)) << ", maximum "
            << maximum_cycle_mean(g, get(vertex_index, g), get(edge_weight, g), get(edge_index, g)) << "\n";
}

int main() {
  path(1e7);
  path(1e8);   // the bound is 2e8: 1e-8 less is the same double
}
```

Prints (environment `boost`):

```
two arcs of cost 1e+07: minimum inf, maximum -inf
two arcs of cost 1e+08: minimum 2e+08, maximum -2e+08
```

**Notes:** boost/graph/howard\_cycle\_ratio.hpp was read (Boost Software License): the search starts from a bound, the sum of \|cost\| over the least time, and says that there is no cycle where the ratio it ends at is beyond the bound less 1e-8. From a bound of 2^27 = 1.34e8 on, 1e-8 is less than half the distance to the next double, so the bound less 1e-8 is the bound itself and the comparison fails. F201 is the same comparison taking a real ratio for the bound. Three arcs of weights 3, 6 and 1e16 without a cycle show the same.

## F451 brandes\_betweenness\_centrality with a length of 0 depends on which end of the edge is settled first {#f451}

Tool: [Boost Graph Library](tools/boost.html) 1.92.0. Kind: defect. Status: reproduced.

**You are affected if** you compute betweenness with a weight map in which a length is 0.

Last tested: 1.92.0, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: brandes\_betweenness\_centrality with a length of 0 depends on which end of the edge is settled first (F451). [Full reason](measures/centrality/betweenness.html#why-betweenness-boost).

**Observed:** 0.5 for node 0 and 0.25 for node 1, which are alike: the triangle has a length of 0 between them and of 1 from each to node 2.

**Expected:** 0.5 for both. From 0 to 2 there are two shortest paths of length 1, one through 1; from 1 to 2 two, one through 0.

**Reproduction:**

```
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/betweenness_centrality.hpp>
#include <iostream>
#include <vector>
using namespace boost;
typedef adjacency_list<vecS, vecS, undirectedS, no_property, property<edge_weight_t, double>> G;

int main() {
  G g(3);                       // a triangle: 0-1 of length 0, 0-2 and 1-2 of length 1
  add_edge(0, 1, 0.0, g);
  add_edge(0, 2, 1.0, g);
  add_edge(1, 2, 1.0, g);
  std::vector<double> c(3);
  brandes_betweenness_centrality(g, centrality_map(make_iterator_property_map(c.begin(), get(vertex_index, g)))
                                        .weight_map(get(edge_weight, g)));
  for (double x : c) std::cout << x << " ";
  std::cout << "\n";
}
```

Prints (environment `boost`):

```
0.5 0.25 0 
```

**Notes:** The documentation asks for weights that are "non-negative", so 0 is covered, and defines the value by "the number of shortest paths". boost/graph/betweenness\_centrality.hpp and dijkstra\_shortest\_paths.hpp were read (Boost Software License): the search gives an edge to the count only while its far end is not settled. Of two nodes joined by an edge of length 0 the one settled first never hears of the paths that reach it by the other, and which one that is depends on the heap. The count worked out from that rule equals Boost's own to the last digit on the networks with lengths of 0 that were compared.

## F452 The Weisfeiler-Lehman hashes join the labels of the neighbours without a mark between them, so different neighbourhoods can share a hash {#f452}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: convention. Status: reproduced.

Last tested: 3.7, 2026-12-26.

**Entry:** [Weisfeiler-Lehman subgraph hashes](measures/graph-theory-and-combinatorics/isomorphism_hash.html#wl_subgraph) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** One hash for two nodes with two neighbours each, of degrees 1 and 12 and of degrees 2 and 11: both read "2" + "1" + "12" = "2" + "11" + "2" = "2112".

**Expected:** Two hashes: the second round of the refinement tells a node by the degrees of its neighbours, and scikit-network's colours differ.

**Reproduction:**

```
import warnings
import networkx as nx

warnings.simplefilter("ignore")
G = nx.Graph([(0, 2), (0, 3), (1, 4), (1, 5), (5, 27)])
G.add_edges_from((2, x) for x in range(6, 17))
G.add_edges_from((4, x) for x in range(17, 27))
h = nx.weisfeiler_lehman_subgraph_hashes(G, iterations=2, digest_size=8)
for v in (0, 1):
    print("node", v, "has neighbours of degrees", sorted(G.degree(x) for x in G[v]), "and the hashes", *h[v])
```

Prints (environment `main`):

```
node 0 has neighbours of degrees [1, 12] and the hashes 1bf41ef6fd6f6f6c 0fe751c4fe7f3b3b
node 1 has neighbours of degrees [2, 11] and the hashes 1bf41ef6fd6f6f6c 0fe751c4fe7f3b3b
```

**Notes:** The documentation says two things. The rule is stated: "all labels of nodes adjacent to u are concatenated", and without attributes the first labels are the degrees. It also says that "there exist strong guarantees that non-isomorphic graphs will get different hashes", which this rule does not give where a degree has two digits; from the next round on the labels are hashes of one length and the text is read in one way. Hence a convention, with both quoted. A label attribute in which every label has the same number of characters (the degree written as 0002) avoids it. On a network of 1,266 nodes neighbours of degrees 2 and 75 met neighbours of degrees 27 and 5.

## F453 The refinement considers one random neighbouring community, where the documentation says that all are considered by default {#f453}

Tool: [leidenalg](tools/leidenalg.html) 0.12.0. Kind: defect. Status: reproduced.

**You are affected if** you rely on the documented default of Optimiser.refine\_consider\_comms, or compare the numbers of communities with those of another library.

Last tested: 0.12.0, 2026-12-26.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The refinement considers one random neighbouring community, where the documentation says that all are considered by default (F453); A node with two or more self-loops is left alone: diff\_move announces a loss where quality() gains (F459). [Full reason](measures/communities/modularity_maximization.html#why-leiden-leidenalg). Before comparing, our script takes a step (`leiden_cpm`, `leiden_seeds_cpm`): 0.1 n subtracted and the rest divided by 2m. leidenalg itself returns the quality without the factor 1/(2m), the diagonal left out of its sum.

**Observed:** The value of Optimiser().refine\_consider\_comms is 4, RAND\_NEIGH\_COMM, and the partitions are those of that setting, seed by seed.

**Expected:** "The default is leidenalg.ALL\_NEIGH\_COMMS" (the documentation of the attribute).

**Reproduction:**

```
import igraph as ig, leidenalg as la

g = ig.Graph.Famous("Zachary")

def runs(**settings):
    out = []
    for seed in range(200):
        o = la.Optimiser()
        o.set_rng_seed(seed)
        for name, value in settings.items():
            setattr(o, name, value)
        p = la.CPMVertexPartition(g, resolution_parameter=0.1)
        o.optimise_partition(p, n_iterations=-1)
        out.append(p.membership)
    return out

print("the default is documented:", "The default is :attr:`leidenalg.ALL_NEIGH_COMMS`" in la.Optimiser.refine_consider_comms.__doc__)
print("ALL_NEIGH_COMMS", la.ALL_NEIGH_COMMS, "RAND_NEIGH_COMM", la.RAND_NEIGH_COMM, "default", la.Optimiser().refine_consider_comms)
default = runs()
print("as with RAND_NEIGH_COMM:", default == runs(refine_consider_comms=la.RAND_NEIGH_COMM))
print("as with ALL_NEIGH_COMMS:", default == runs(refine_consider_comms=la.ALL_NEIGH_COMMS))
```

Prints (environment `leidenalg`):

```
the default is documented: True
ALL_NEIGH_COMMS 2 RAND_NEIGH_COMM 4 default 4
as with RAND_NEIGH_COMM: True
as with ALL_NEIGH_COMMS: False
```

**Notes:** Run as a black box; the documentation was read in the package. Both settings improve the quality until nothing changes; it is the value or the documentation that is wrong. The setting is why leidenalg and igraph differ in how many groups they return: on a network of 1,266 nodes (CPM, resolution 0.1) leidenalg gives more groups in the mean over many seeds than it does with ALL\_NEIGH\_COMMS or than igraph does, by about 3%; igraph with a beta of 100 gives about as many as leidenalg.

## F454 Weighted betweenness loses or invents ties between paths whose lengths are fractions {#f454}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use betweenness of graph-tool with weights that are not whole numbers, on a graph where two paths can tie, a street grid for example.

Last tested: 4.6, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Betweenness from pivots is not rescaled with norm = False, so it is no unbiased estimate (F436); Weighted betweenness loses or invents ties between paths whose lengths are fractions (F454). [Full reason](measures/centrality/betweenness.html#why-betweenness-graphtool).

**Observed:** A 6-cycle whose nodes 0 and 3 are joined by two routes of the same three lengths in another order, 0.1, 0.2, 0.3 and 0.3, 0.1, 0.2: 2.25, 2.0, 1.75, 1.75, 2.0, 2.25 at nodes 0 to 5.

**Expected:** 2.5, 2.0, 1.5, 1.5, 2.0, 2.5, graph-tool's own values with the lengths 1, 2, 3 and 3, 1, 2. The two routes add up the same numbers, so they tie whether the lengths are the decimals or the doubles that stand for them.

**Reproduction:**

```
import graph_tool.all as gt
for s in (10, 1):  # the same graph with lengths in tenths and in whole numbers
    g = gt.Graph(directed=False)
    w = g.new_edge_property('double')
    for u, v, x in [(0, 1, 1), (1, 2, 2), (2, 3, 3), (0, 5, 3), (5, 4, 1), (4, 3, 2)]:
        w[g.add_edge(u, v)] = x / s
    print([float(x) for x in gt.betweenness(g, weight=w, norm=False)[0].a])
```

Prints (environment `graph-tool`):

```
[2.25, 2.0, 1.75, 1.75, 2.0, 2.25]
[2.5, 2.0, 1.5, 1.5, 2.0, 2.5]
```

**Notes:** One route's sum rounds up on the way and the other's does not, so the pair of nodes counts one shortest path from one end and two from the other. The quarters follow from no reading of the lengths. The documentation of betweenness does not say how path lengths are compared; its epsilon is the error of an estimate from sampled sources. On five networks of 1,394 to 2,919 nodes, with lengths of up to five decimals or 1 / w of whole numbers, igraph gives the values of exact fractions at every place compared (to 1e-12). graph-tool gives neither these nor the values of doubles added without rounding: on a power network of 2,000 nodes one node is off by 75.1 from the first and one by 336.5 from the second. Many of the ties there are ties of the decimals only. NetworkX does the same (F137). Lengths scaled to whole numbers avoid it.

## F455 Communicability betweenness, subgraph centrality and communicability\_exp lose an edge whose weight is 0, though they use no weights; communicability keeps it {#f455}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use communicability\_betweenness\_centrality, communicability\_exp, subgraph\_centrality, subgraph\_centrality\_exp or estrada\_index on a network with an edge attribute `weight` that is 0 somewhere.

Last tested: 3.7, 2026-12-26.

**Entry:** [Communicability betweenness](measures/centrality/communicability_betweenness.html#cx_communicability_betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Communicability betweenness, subgraph centrality and communicability\_exp lose an edge whose weight is 0, though they use no weights; communicability keeps it (F455). [Full reason](measures/centrality/communicability_betweenness.html#why-cx_communicability_betweenness-networkx).

**Observed:** On the path of 4 nodes, connected, a weight of 0 on the middle edge turns the communicability betweenness of node 1 from 0.7157 into nan and the communicability of nodes 1 and 2 by communicability\_exp from 1.5710 into 0, while communicability still gives 1.5710. On a tree of 99 nodes with 26 edges of weight 0 communicability betweenness is nan at every node.

**Expected:** The values without weights: the documentation of these functions defines them on the adjacency matrix of a simple network, and an edge with a weight other than 0 counts as 1. communicability and communicability\_exp are documented as two ways to one number.

**Reproduction:**

```
import warnings
import networkx as nx

warnings.simplefilter("ignore")
P = nx.path_graph(4)
Z = P.copy()
Z[1][2]["weight"] = 0.0             # the same four nodes and three edges
for f in (nx.communicability_betweenness_centrality, nx.communicability, nx.communicability_exp,
          nx.subgraph_centrality, nx.subgraph_centrality_exp):
    a, b = f(P)[1], f(Z)[1]
    if isinstance(a, dict):
        a, b = a[2], b[2]
    print(f"{f.__name__}: {a:.4f} without weights, {b:.4f} with a weight of 0")
print(f"estrada_index: {nx.estrada_index(P):.4f}, {nx.estrada_index(Z):.4f}")
```

Prints (environment `main`):

```
communicability_betweenness_centrality: 0.7157 without weights, nan with a weight of 0
communicability: 1.5710 without weights, 1.5710 with a weight of 0
communicability_exp: 1.5710 without weights, 0.0000 with a weight of 0
subgraph_centrality: 2.2273 without weights, 1.5431 with a weight of 0
subgraph_centrality_exp: 2.2273 without weights, 1.5431 with a weight of 0
estrada_index: 7.6357, 6.1723
```

**Notes:** NetworkX's source was read (BSD): the functions take the matrix of the weights (to\_numpy\_array reads the attribute `weight`) and set its nonzero elements to 1, so an edge of weight 0 is no edge. Where that parts two nodes, communicability betweenness divides 0 by 0.

## F456 On a directed network with weights over many orders of magnitude, eigenvector\_centrality\_numpy gives another vector at every call, without a message {#f456}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-26.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality\_numpy returns the real part of another eigenvalue's eigenvector on some strongly connected digraphs (F362). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-networkx).

**Observed:** On a directed ring of 13 nodes with the weights 1e6, 1e5, ..., 1e-6 node 6 has 0.7036; from call to call it got values from -0.60 to 0.96. The largest error at a node was between 0.0075 and 1.40, and often a value was below 0. On 7 nodes with the weights 1e6, 1e4, ..., 1e-6 nodes 3 and 4 both have 0.7071; node 3 got 0.64 to 0.78, and many calls were off by more than 0.01. No call gave a warning. NetworkX's other function, eigenvector\_centrality, is right on both networks: on 7 nodes within 3e-5 at its default tolerance; on 13 its default of 100 steps is too few, which it says (PowerIterationFailedConvergence), and with max\_iter=1000 it is within 9e-5. With a tolerance of 1e-12 both are within 1e-10.

**Expected:** The same vector at every call. On a ring x\[k + 1\] = w\[k\] x\[k\] / r, r the geometric mean of the weights; here r is 1, so the exact vector is made of powers of ten, scaled to length 1. The documentation: "if `G` is (strongly) connected, there is a unique eigenvector $x$, and all its entries are strictly positive", and of the result: "The associated vector has unit Euclidean norm and the values are nonnegative."

**Reproduction:**

```
import math
import networkx as nx

def ring(powers):                      # a directed ring, the arc k -> k + 1 of weight 10 ** powers[k]
    n, G = len(powers), nx.DiGraph()
    G.add_weighted_edges_from((k, (k + 1) % n, 10.0 ** p) for k, p in enumerate(powers))
    # the weights multiply to 1, so the leading eigenvalue is 1 and x[k + 1] = 10 ** powers[k] * x[k], exactly
    at = [sum(powers[:k]) for k in range(n)]
    x = [10.0 ** (a - max(at)) for a in at]
    return G, [v / math.sqrt(sum(u * u for u in x)) for v in x]

for powers in ([6, 4, 2, 0, -2, -4, -6], [6, 5, 4, 3, 2, 1, 0, -1, -2, -3, -4, -5, -6]):
    G, exact = ring(powers)
    calls = [list(nx.eigenvector_centrality_numpy(G, weight="weight").values()) for _ in range(40)]
    off = [max(abs(a - b) for a, b in zip(x, exact)) for x in calls]
    power = list(nx.eigenvector_centrality(G, weight="weight", max_iter=10000, tol=1e-12).values())
    print(len(powers), "nodes, exact:", [f"{v:.4g}" for v in exact])
    print("  eigenvector_centrality_numpy, 40 calls, not one vector:", len({tuple(x) for x in calls}) > 1)
    print("  the largest error is above 0.01:", max(off) > 0.01)
    print("  eigenvector_centrality is within 1e-10:", max(abs(a - b) for a, b in zip(power, exact)) < 1e-10)
```

Prints (environment `main`):

```
7 nodes, exact: ['7.071e-13', '7.071e-07', '0.007071', '0.7071', '0.7071', '0.007071', '7.071e-07']
  eigenvector_centrality_numpy, 40 calls, not one vector: True
  the largest error is above 0.01: True
  eigenvector_centrality is within 1e-10: True
13 nodes, exact: ['7.036e-22', '7.036e-16', '7.036e-11', '7.036e-07', '0.0007036', '0.07036', '0.7036', '0.7036', '0.07036', '0.0007036', '7.036e-07', '7.036e-11', '7.036e-16']
  eigenvector_centrality_numpy, 40 calls, not one vector: True
  the largest error is above 0.01: True
  eigenvector_centrality is within 1e-10: True
```

**Notes:** Double precision cannot hold the leading eigenvalue of such a matrix by this method. NetworkX's source was read (BSD): the function asks SciPy's eigs (ARPACK) for the eigenvalue of largest real part and returns the real part of its vector; eigs starts from a random vector (its documentation of v0: "Default: random"). An error of about 1e-16 of the norm of the matrix, here 1e6, is what such a solver leaves, and the left and right eigenvectors are so nearly at right angles that this much moves the leading eigenvalue from 1 to between 2 and 3.5 on the 13 nodes. Each vector returned is right for a matrix that close to the one given, another at every call. Of `tol` the documentation says "Relative accuracy for eigenvalues (stopping criterion). The default value of 0 implies machine precision." It names round-off as a source of "inconsistent results for the same graph" for networks that are not strongly connected, which the function therefore refuses; these are strongly connected. The digits lost are those that the method loses on such an input, and the library underneath gives the same alone, so it is a limitation, as F191 is. Other methods keep them: a power iteration on A + I only adds and multiplies positive numbers, so every element is right relative to itself (eigenvector\_centrality, rustworkx, graphblas-algorithms), and a dense solver that scales the matrix first (numpy.linalg.eigvals) finds the eigenvalue 1 to 1e-14 on both rings, though 4.3 for 1.68 on a ring of 102 nodes with weights from 1.2e-6 to 9.8e5 in no order. F362 is another matter: there the vector is that of another eigenvalue of a well-scaled matrix. NetworkX 3.7, NumPy 2.5.5, SciPy 1.18.1.

## F457 community\_leading\_eigenvector divides nothing when the weights are small: the threshold on the eigenvalue does not scale with them {#f457}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use community\_leading\_eigenvector (cluster\_leading\_eigen in R) with weights so small that a leading eigenvalue of the modularity matrix lies below 1e-8; multiply the weights by a constant first, which changes nothing in the measure.

Last tested: 1.0.0, 2026-12-26.

**Entry:** [Leading eigen](measures/communities/modularity_maximization.html#leading_eigen) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: community\_leading\_eigenvector divides nothing when the weights are small: the threshold on the eigenvalue does not scale with them (F457). [Full reason](measures/communities/modularity_maximization.html#why-leading_eigen-pyigraph).

**Observed:** Two triangles joined by one edge, every edge of the same weight w: two communities, modularity 0.3571, for w of 5.8e-9 and more; one community, modularity 0, for w of 5.7e-9 and less, without a warning.

**Expected:** The same two communities at every w. Newman's method (Phys. Rev. E 74, 036104, 2006) divides a community while the leading eigenvalue of its modularity matrix is positive and the division raises the modularity. Multiplying every weight by a constant multiplies the eigenvalue by it and leaves the modularity of every division as it is.

**Reproduction:**

```
import igraph as ig

E = [(0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5), (2, 3)]    # two triangles joined by one edge
g = ig.Graph(E)
for w in (1, 1e-6, 1e-8, 5.8e-9, 5.7e-9, 1e-9, 1e-20):
    ws = [w] * 7
    lead = g.community_leading_eigenvector(weights=ws).membership
    print(f"every weight {w:g}: leading eigenvector {lead}, modularity {g.modularity(lead, weights=ws):.4f}")
ws = [1e-9] * 7
print("the same at 1e-9 by louvain, fast greedy, walktrap:", g.community_multilevel(weights=ws).membership,
      g.community_fastgreedy(weights=ws).as_clustering().membership, g.community_walktrap(weights=ws).as_clustering().membership)
```

Prints (environment `pyigraph`):

```
every weight 1: leading eigenvector [0, 0, 0, 1, 1, 1], modularity 0.3571
every weight 1e-06: leading eigenvector [0, 0, 0, 1, 1, 1], modularity 0.3571
every weight 1e-08: leading eigenvector [0, 0, 0, 1, 1, 1], modularity 0.3571
every weight 5.8e-09: leading eigenvector [0, 0, 0, 1, 1, 1], modularity 0.3571
every weight 5.7e-09: leading eigenvector [0, 0, 0, 0, 0, 0], modularity 0.0000
every weight 1e-09: leading eigenvector [0, 0, 0, 0, 0, 0], modularity 0.0000
every weight 1e-20: leading eigenvector [0, 0, 0, 0, 0, 0], modularity 0.0000
the same at 1e-9 by louvain, fast greedy, walktrap: [0, 0, 0, 1, 1, 1] [0, 0, 0, 1, 1, 1] [0, 0, 0, 1, 1, 1]
```

**Notes:** The leading eigenvalue of this network is sqrt(3) w, and w = 5.7735e-9, where the answer changes, makes it 1e-8: the threshold is an absolute one. In a fuzzed network the threshold leaves a division undone that is worth 2.5e-6 of modularity. igraph's other methods give the two communities on this network at every weight down to 1e-20: Louvain, fast greedy, Walktrap, Leiden, Infomap, edge betweenness and label propagation. The documentation of the R package asks of the weights only that they be "a positive numeric vector", with "a larger edge weight means a stronger connection for this function". cluster\_leading\_eigen of the R package 1.6.0 does the same. F110 is another defect of the function (a community of two nodes is never divided). Run as a black box.

## F458 Infinite lengths are read three ways: no path for distances(), a path like any other for betweenness, and closeness falls to 0 {#f458}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: limitation. Status: reproduced.

Last tested: 1.0.0, 2026-12-26.

**Entry:** [Betweenness](measures/centrality/betweenness.html#betweenness) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness exceeds its maximum when edge lengths differ by a factor of 1e10 or more (F100). [Full reason](measures/centrality/betweenness.html#why-betweenness-pyigraph).

**Observed:** On the path a -&gt; b -&gt; c where the tie b -&gt; c has length infinity: distances() gives infinity from a to c, as for a node out of reach; betweenness() gives b the value 1 and edge\_betweenness() 2 to both ties, as if the path from a to c counted; closeness() of a is 0, though b is at distance 1, and diameter() is infinity.

**Expected:** A length of infinity read as no tie, as distances() reads it: betweenness 0 at every node, closeness 1 for a and diameter 1, what igraph gives when the tie is left out. A tie of strength 0, whose length 1 / 0 is infinite, comes to this.

**Reproduction:**

```
import igraph as ig

INF = float("inf")
g = ig.Graph([(0, 1), (1, 2)], directed=True)      # a -> b -> c
for w in ([1, 1], [INF, INF], [1, INF]):
    print("lengths", w)
    print("  distances from a:", g.distances(0, weights=w)[0])
    print("  betweenness:", g.betweenness(weights=w), " edge betweenness:", g.edge_betweenness(weights=w))
    print("  closeness, out:", g.closeness(mode="out", weights=w), " diameter:", g.diameter(weights=w))
h = ig.Graph([(0, 1)], n=3, directed=True)
print("without the second tie: betweenness", h.betweenness(), " closeness, out:", h.closeness(mode="out"), " diameter:", h.diameter())
```

Prints (environment `pyigraph`):

```
lengths [1, 1]
  distances from a: [0.0, 1.0, 2.0]
  betweenness: [0.0, 1.0, 0.0]  edge betweenness: [2.0, 2.0]
  closeness, out: [0.6666666666666666, 1.0, nan]  diameter: 2
lengths [inf, inf]
  distances from a: [0.0, inf, inf]
  betweenness: [0.0, 1.0, 0.0]  edge betweenness: [2.0, 2.0]
  closeness, out: [0.0, 0.0, nan]  diameter: inf
lengths [1, inf]
  distances from a: [0.0, 1.0, inf]
  betweenness: [0.0, 1.0, 0.0]  edge betweenness: [2.0, 2.0]
  closeness, out: [0.0, 0.0, nan]  diameter: inf
without the second tie: betweenness [0.0, 0.0, 0.0]  closeness, out: [1.0, nan, nan]  diameter: 1
```

**Notes:** The documentation of the R package calls the argument an "optional positive weight vector for calculating weighted betweenness" that is "interpreted as distances"; igraph neither refuses it nor warns. That makes it a limitation: leave such ties out. The R package 1.6.0 gives the same numbers. Run as a black box.

## F459 A node with two or more self-loops is left alone: diff\_move announces a loss where quality() gains {#f459}

Tool: [leidenalg](tools/leidenalg.html) 0.12.0. Kind: defect. Status: reproduced.

**You are affected if** you run leidenalg on a graph in which a node has two or more self-loops; replace parallel self-loops by one with their summed weight.

Last tested: 0.12.0, 2026-12-26.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The refinement considers one random neighbouring community, where the documentation says that all are considered by default (F453); A node with two or more self-loops is left alone: diff\_move announces a loss where quality() gains (F459). [Full reason](measures/communities/modularity_maximization.html#why-leiden-leidenalg). Before comparing, our script takes a step (`leiden_cpm`, `leiden_seeds_cpm`): 0.1 n subtracted and the rest divided by 2m. leidenalg itself returns the quality without the factor 1/(2m), the diagonal left out of its sum.

**Observed:** Two nodes with two self-loops each and one edge between them, CPM at resolution 0.1: diff\_move(0, 1) announces -0.2 for joining them, and quality() rises by 1.8. find\_partition, run until nothing changes, leaves the two apart at quality 7.6 with every seed from 1 to 100, where one group has 9.4.

**Expected:** +1.8 announced, and one group. The documentation of diff\_move: "The difference returned by diff\_move should be equivalent to first determining the quality of the partition, then calling move\_node, and then determining again the quality of the partition and looking at the difference."

**Reproduction:**

```
import igraph as ig
import leidenalg as la


def two(k, **kw):                       # two nodes with k self-loops each and one edge between them
    return ig.Graph([(0, 0)] * k + [(1, 1)] * k + [(0, 1)], **kw)


tenth = {"resolution_parameter": 0.1}
kinds = {"CPM at 0.1": (la.CPMVertexPartition, tenth), "RBER at 0.1": (la.RBERVertexPartition, tenth),
         "RBConfiguration at 0.1": (la.RBConfigurationVertexPartition, tenth), "Modularity": (la.ModularityVertexPartition, {})}
print("joining the two nodes: the gain that diff_move announces, and what quality() gains")
for name, (kind, more) in kinds.items():
    for k in range(4):
        apart, one = kind(two(k), initial_membership=[0, 1], **more), kind(two(k), initial_membership=[0, 0], **more)
        print(f"  {name}, {k} loops: {apart.diff_move(0, 1):+.4f} {one.quality() - apart.quality():+.4f}")
print("find_partition, CPM at 0.1, seeds 1 to 100, until nothing changes:")
kind, more = kinds["CPM at 0.1"]
for k in (1, 2):
    found = [la.find_partition(two(k), kind, n_iterations=-1, seed=s, **more) for s in range(1, 101)]
    print(f"  {k} loops: {sorted({(tuple(p.membership), round(p.quality(), 6)) for p in found})},",
          f"one group has {kind(two(k), initial_membership=[0, 0], **more).quality():.6f}")
one = ig.Graph([(0, 0), (1, 1), (0, 1)])
p = la.find_partition(one, kind, weights=[2, 2, 1], n_iterations=-1, seed=1, **more)
print(f"  one loop of weight 2 in place of two: {p.membership} {p.quality():.6f}")
```

Prints (environment `leidenalg`):

```
joining the two nodes: the gain that diff_move announces, and what quality() gains
  CPM at 0.1, 0 loops: +1.8000 +1.8000
  CPM at 0.1, 1 loops: +1.8000 +1.8000
  CPM at 0.1, 2 loops: -0.2000 +1.8000
  CPM at 0.1, 3 loops: -2.2000 +1.8000
  RBER at 0.1, 0 loops: +1.8000 +1.8000
  RBER at 0.1, 1 loops: +1.4000 +1.4000
  RBER at 0.1, 2 loops: -1.0000 +1.0000
  RBER at 0.1, 3 loops: -3.4000 +0.6000
  RBConfiguration at 0.1, 0 loops: +1.9000 +1.9000
  RBConfiguration at 0.1, 1 loops: +1.7000 +1.7000
  RBConfiguration at 0.1, 2 loops: -0.5000 +1.5000
  RBConfiguration at 0.1, 3 loops: -2.7000 +1.3000
  Modularity, 0 loops: +0.5000 +0.5000
  Modularity, 1 loops: -0.1667 -0.1667
  Modularity, 2 loops: -0.5000 -0.3000
  Modularity, 3 loops: -0.6429 -0.3571
find_partition, CPM at 0.1, seeds 1 to 100, until nothing changes:
  1 loops: [((0, 0), 5.4)], one group has 5.400000
  2 loops: [((0, 1), 7.6)], one group has 9.400000
  one loop of weight 2 in place of two: [0, 0] 9.400000
```

**Notes:** For CPM the announced gain is 2 (k - 1) too small for a node with k &gt; 1 self-loops, whatever else it is tied to, and right for k = 0 and 1: so on each of the 4809 moves of the sweep, in 400 random graphs of 2 to 7 nodes, 2436 of them of a node with two self-loops or more. On this network RBER and RBConfiguration are off by the same amount, ModularityVertexPartition by that over 2 m (with the right sign), and Surprise and Significance differ from quality() there too. One self-loop of the summed weight gives the right gain and the right partition. Run as a black box.

**Sweep:** the counts over many graphs come from [`F459.py`](data/sweeps/F459.py) (environment `leidenalg`), which prints:

```
moves of one node in 400 random graphs of 2 to 7 nodes: 4809, of a node with two or more self-loops: 2436
announced gain other than the change of quality(): 2436
announced gain other than that change less 2 (k - 1) for a node of k > 1 self-loops: 0
```

## F460 Spectral without regularization can miss copies of the leading eigenvalue on a disconnected network {#f460}

Tool: [scikit-network](tools/sknetwork.html) 0.33.5. Kind: limitation. Status: reproduced.

Last tested: 0.33.5, 2026-12-26.

**Entry:** [Eigenvectors of graph matrices](measures/matrices-and-spectra/eigenvectors_matrix.html#eigenvectors_matrix) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a> Before comparing, our script takes a step (`eig_normalized_embedding`): turned to a fixed sign; multiplied by the square root of the degree; scaled to unit length; the eigenvalues subtracted from 1. scikit-network itself returns a vector of either sign: the definition leaves the sign free; the eigenvector of the random-walk matrix, not of the symmetric one; a vector of another length: the definition leaves the length free; the eigenvalues of the transition matrix, one minus those of the Laplacian.

**Observed:** On three paths of 30 nodes the second and third eigenvalue of the normalized Laplacian (1 less the eigenvalues that Spectral gives for the random walk) come out as 0 and 0 in some calls and 0 and 0.005862 in others. On a random network of 63 nodes in three parts they are 0.12584 and 0.13481 in every call. Random networks of 20 to 60 nodes in three parts often lost one copy or two; none was seen to below 20 nodes.

**Expected:** 0 and 0: the eigenvalue 1 of the random walk has a vector for each part of the network, so three parts have it three times. The documentation: "Eigenvectors are considered in increasing order (for the Laplacian matrix L) or decreasing order (for the transition matrix of the random walk P) of eigenvalues, skipping the first." Regularization 0 is a value it allows ("Regularization factor α so that the adjacency matrix is A + α 11^T / n. If negative, regularization is applied only if the graph is disconnected"): the matrix is then that of the network as given, in parts or not. The documentation does not say that a disconnected network needs regularization.

**Reproduction:**

```
import numpy as np
from scipy import sparse
from sknetwork.embedding import Spectral


def second_and_third(a):
    s = Spectral(n_components=2, regularization=0, normalized=False).fit(a)
    return [f"{abs(1 - x):.6f}" for x in s.eigenvalues_]


def due(a):
    d = np.asarray(a.sum(axis=1)).ravel()
    w = np.linalg.eigvalsh(np.eye(len(d)) - a.toarray() / np.sqrt(np.outer(d, d)))
    return [f"{abs(x):.6f}" for x in w[1:3]]


for n in (5, 30):
    path = np.eye(n, k=1) + np.eye(n, k=-1)
    a = sparse.csr_matrix(np.kron(np.eye(3), path))         # three times the path, side by side
    calls = [second_and_third(a) for _ in range(200)]
    print(f"three paths of {n} nodes: due {due(a)}, given by every one of 200 calls:", all(c == due(a) for c in calls))
```

Prints (environment `sknetwork`):

```
three paths of 5 nodes: due ['0.000000', '0.000000'], given by every one of 200 calls: True
three paths of 30 nodes: due ['0.000000', '0.000000'], given by every one of 200 calls: False
```

**Notes:** The solver is SciPy's eigsh, as the traceback of a call that fails to converge shows: ARPACK, an iteration from one random start vector, sees a second vector of the same eigenvalue by rounding alone. F237 is the same in NetworKit. The eigenpairs that are returned are right; the missing ones go without a warning.

## F461 connected\_double\_edge\_swap makes one edge of two self-loops, so the graph loses an edge and two nodes their degree {#f461}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you use connected\_double\_edge\_swap on a graph with two self-loops or more.

Last tested: 3.7, 2026-12-26.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** The loops at 0 and 3 become one edge 0 - 3: both nodes go from degree 3 to 2, and the graph has four edges in place of five. In the sweep 20 swaps lose an edge or more on 704 of 3000 random connected graphs of 4 to 12 nodes with a loop at half of the nodes. On random trees of 4 to 13 nodes with a loop at most nodes, 28 of 3000 calls stop with the error that an edge is not in the graph.

**Expected:** The graph with its five edges and every node its degree: the documentation describes a swap of two edges for two others, says that no swap is performed where one of the new edges exists already, and mentions no restriction on self-loops. The two new edges u - x and v - y are here one edge, which a simple graph holds once.

**Reproduction:**

```
import networkx as nx
# a path of 4 nodes with a loop at each end
G = nx.Graph([(0, 1), (1, 2), (2, 3), (0, 0), (3, 3)])
before = dict(G.degree())
nx.connected_double_edge_swap(G, nswap=20, seed=7)
print(dict(G.degree()) == before, sorted(G.edges()))
```

Prints (environment `main`):

```
False [(0, 1), (0, 3), (1, 2), (2, 3)]
```

**Notes:** NetworkX 3.7 is BSD: algorithms/swap.py connected\_double\_edge\_swap leaves out u = x, v = y, an edge u - x and an edge v - y, but not u - x and v - y being the same pair, which happens where u = v and x = y. add\_edge then adds one edge twice. Where the swap is taken back later, remove\_edge is called twice for that edge and raises. The same slip as F363 in double\_edge\_swap, in code of its own. Our own run of the documented steps with the same draws gave the same graphs, the errors included.

**Sweep:** the counts over many graphs come from [`F461.py`](data/sweeps/F461.py) (environment `main`), which prints:

```
random connected graphs of 4 to 12 nodes, a loop at half of the nodes: 3000; an edge or more lost in 20 swaps: 704; stopped, an edge is not in the graph: 1
random trees of 4 to 13 nodes, a loop at most nodes: 3000; an edge or more lost in 20 swaps: 1788; stopped, an edge is not in the graph: 28
```

## F462 An undirected graph with a self-loop has to be given as a directed one, and pynauty neither says so nor refuses it {#f462}

Tool: [nauty](tools/nauty.html) 2.8.8 (pynauty 2.8.8.1). Kind: limitation. Status: reproduced.

Last tested: 2.8.8 (pynauty 2.8.8.1), 2026-12-27.

**Entry:** [Vf2pp](measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp) <a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a> Agrees with the reference value on every compared input.

**Observed:** On three nodes with the edge 0-1 and a loop at node 2, given with directed=False, autgrp counts one automorphism. On 9 nodes with the edges 1-2, 2-7 and 3-4 and loops at 7 and 8 it also puts node 5 in an orbit of its own. No error and no warning. Of the 1,024 graphs of the program that have a loop 77 come out wrong; given with directed=True none does.

**Expected:** Two automorphisms on the three nodes: the identity and the exchange of 0 and 1. On the 9 nodes 12, and nodes 0, 5 and 6, which have no edge, are one orbit. Every map of the nodes tried.

**Reproduction:**

```
from itertools import combinations, permutations

import pynauty


def by_hand(n, edges):
    """(orbits, number of automorphisms): every map of the nodes tried."""
    held = {frozenset(e) for e in edges}
    maps = [p for p in permutations(range(n)) if {frozenset(p[v] for v in e) for e in held} == held]
    return [min(p[v] for p in maps) for v in range(n)], len(maps)


def nauty(n, edges, digraph, turned=False):
    at = [n - 1 - v for v in range(n)] if turned else list(range(n))
    near = {v: set() for v in range(n)}
    for a, b in edges:
        near[at[a]].add(at[b])
        near[at[b]].add(at[a])
    return pynauty.Graph(n, directed=digraph, adjacency_dict={v: sorted(w) for v, w in near.items()})


def wrong(n, edges, digraph):
    """What pynauty says of the graph that is not so: its orbits, their number of maps, or two forms for one graph."""
    g = nauty(n, edges, digraph)
    _, one, ten, orbits, _ = pynauty.autgrp(g)
    first = [orbits.index(x) for x in orbits]
    out = [] if (first, round(one * 10 ** ten)) == by_hand(n, edges) else [(first, round(one * 10 ** ten), by_hand(n, edges))]
    return out + ["two forms"] * (pynauty.certificate(g) != pynauty.certificate(nauty(n, edges, digraph, True)))


graphs = []
for n in range(1, 5):
    places = [(v, v) for v in range(n)] + list(combinations(range(n), 2))
    graphs += [(n, [e for k, e in enumerate(places) if at >> k & 1]) for at in range(2 ** len(places))]
graphs.append((9, [(1, 2), (2, 7), (3, 4), (7, 7), (8, 8)]))
for loops in (False, True):
    those = [g for g in graphs if any(a == b for a, b in g[1]) is loops]
    for digraph in (False, True):
        bad = [(g, wrong(*g, digraph)) for g in those if wrong(*g, digraph)]
        print(f"{'with' if loops else 'without'} loops, directed={digraph}: wrong on {len(bad)} of {len(those)}", *bad[:1])
```

Prints (environment `pynauty`):

```
without loops, directed=False: wrong on 0 of 75
without loops, directed=True: wrong on 0 of 75
with loops, directed=False: wrong on 77 of 1024 ((3, [(2, 2), (0, 1)]), [([0, 0, 2], 1, ([0, 0, 2], 2))])
with loops, directed=True: wrong on 0 of 1024
```

**Notes:** The announcement of nauty 2.9.1 (nauty mailing list, September 2025): "It has always been the case that options.digraph needs to be set to TRUE for undirected graphs with loops"; from that version on two of its interfaces set it themselves. pynauty takes its place from directed=True, and the version here has nauty 2.8.8. A graph with loops given with every edge in both directions and directed=True is the same graph. So the wrong count comes from an input that nauty excludes, and nauty documents it: a limitation, not a defect. pynauty stands between: it takes the loop, does not set the option and gives no warning; its README describes the graph's arguments without a word on loops (the manual that comes inside the package was not read).

## F470 eigen\_centrality of a directed network returns 0 at every node, or another vector from call to call, where the leading eigenvector is unique {#f470}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use eigen\_centrality of R igraph with directed = TRUE, on a sparse network above all (one to two ties a node).

Last tested: 2.3.4, 2026-12-26.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigen\_centrality gives 0 at every node of a weighted directed cycle (F104); eigen\_centrality of a directed network returns 0 at every node, or another vector from call to call, where the leading eigenvector is unique (F470). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-igraph).

**Observed:** On five nodes and seven arcs, strongly connected, 0 at every node in every call. On eight nodes and ten arcs the right vector in a few calls, and in the others a vector with 0 at five nodes and 1 at a node whose score is 0.307, beside the value 0.5856, the real part of a complex eigenvalue. The error is as large as it can be: on the scale from 0 to 1, up to 1 at a node. No call gives a warning or an error, and the ARPACK information returned says that it converged (info 0, nconv 1).

**Expected:** The documentation: the scores "correspond to the values of the principal eigenvector of the graph's adjacency matrix", and the measure "is meaningful only for (strongly) connected graphs", which both are. Their largest eigenvalue, 1.3626 and 1.2521, is simple and the next in size is 11% and 6% below it, so the vector is unique and positive at every node: (0.6287, 1, 0.7339, 0.5386, 0.8567) on the five nodes, by a dense eigendecomposition.

**Reproduction:**

```
library(igraph)
warned <- 0
score <- function(g) withCallingHandlers(eigen_centrality(g, directed = TRUE, weights = NA)$vector,
                                         warning = function(w) warned <<- warned + 1)
right <- function(g) {      # the vector of the largest eigenvalue, and how far the next one is below it in size
  e <- eigen(t(as_adjacency_matrix(g, sparse = FALSE)))
  k <- which.max(Re(e$values))
  v <- abs(Re(e$vectors[, k]))
  cat(sprintf("largest eigenvalue %.4f, the next in size %.4f\n", Re(e$values[k]), max(Mod(e$values[-k]))))
  v / max(v)
}
five <- make_graph(c(1,2, 1,5, 2,3, 3,2, 3,4, 4,5, 5,1))
cat("strongly connected:", is_connected(five, mode = "strong"), "\n")
x <- right(five)
cat("igraph:", round(score(five), 4), "\nexact: ", round(x, 4), "\n")
eight <- make_graph(c(1,2, 2,3, 2,6, 3,4, 4,5, 5,6, 6,4, 6,7, 7,8, 8,1))
cat("strongly connected:", is_connected(eight, mode = "strong"), "\n")
x <- right(eight)
calls <- replicate(1000, score(eight))
off <- apply(abs(calls - x), 2, max)
cat("1000 calls, some right:", any(off < 1e-9), "- some off by more than 0.9:", any(off > 0.9),
    "- 0 at a node:", any(calls == 0), "\n")
cat("warnings:", warned, "\n")
```

Prints (environment `r`):

```
strongly connected: TRUE
largest eigenvalue 1.3626, the next in size 1.2078
igraph: 0 0 0 0 0
exact:  0.6287 1 0.7339 0.5386 0.8567
strongly connected: TRUE
largest eigenvalue 1.2521, the next in size 1.1778
1000 calls, some right: TRUE - some off by more than 0.9: TRUE - 0 at a node: TRUE
warnings: 0
```

**Notes:** No smaller network without loops and parallel arcs shows it: of the strongly connected ones whose leading eigenvalue no other shares in size, the 13 of three nodes, the 1485 of four and the 480 of five nodes with six arcs are right in the sweep, and 240 of the 5460 of five nodes with seven arcs get 0 at every node. Among larger random networks it was rarer the more arcs a node has. The documentation offers a check for networks without cycles, "whether the eigenvalue is very close to zero": it finds the vectors of zeros, whose value is 0, and not the others. The start of the iteration is drawn from R's random numbers, so set.seed makes a call repeat its answer, right or wrong. F104 is the case where all eigenvalues share one size, which an iteration cannot separate; here nothing is shared. Version 2.1.4 gives the same on both networks; 1.6.0 and python-igraph 1.0.0 are right on them, so in R it came in between 1.6.0 and 2.1.4. The cause is not known: the tool was run as a black box.

**Sweep:** the counts over many graphs come from [`F470.R`](data/sweeps/F470.R) (environment `r`), which prints:

```
3 nodes: 13 networks, a wrong vector on 0, 0 at every node on 0
4 nodes: 1485 networks, a wrong vector on 0, 0 at every node on 0
5 nodes, 6 arcs: 480 networks, a wrong vector on 0, 0 at every node on 0
5 nodes, 7 arcs: 5460 networks, a wrong vector on 240, 0 at every node on 240
```

## F471 Walktrap chooses its groups by a modularity that leaves self-loops out of the groups and the degrees {#f471}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use cluster\_walktrap on a network with self-loops: the modularity it writes is wrong, and the groups may be those of a worse level.

Last tested: 2.3.4, 2026-12-26.

**Entry:** [Walktrap](measures/communities/walktrap.html#walktrap) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Walktrap passes over the pair of smallest delta sigma when it holds the group just made (F010); Walktrap chooses its groups by a modularity that leaves self-loops out of the groups and the degrees (F471). [Full reason](measures/communities/walktrap.html#why-walktrap-igraph).

**Observed:** On two nodes joined by an edge, each with a loop, cluster\_walktrap writes the modularity -0.056 for the two nodes apart and 0.222 for both in one group, and returns the one group.

**Expected:** 0.1667 apart and 0 together, which is what igraph's own modularity() gives for the same groups: one group of all nodes has modularity 0 whatever the network is. The documentation calls `modularity` "the vector of the modularity scores" and the membership that of "the split corresponding to the highest modularity value", which here is the two nodes apart.

**Reproduction:**

```
library(igraph)
g <- make_graph(c(1,2, 1,1, 2,2), directed = FALSE)      # one edge, and a loop at each end
w <- cluster_walktrap(g)
cat("written by cluster_walktrap: apart", w$modularity[1], "together", w$modularity[2], "\n")
cat("modularity() of the same:    apart", modularity(g, c(1, 2)), "together", modularity(g, c(1, 1)), "\n")
cat("groups:", membership(w), "\n")
```

Prints (environment `r`):

```
written by cluster_walktrap: apart -0.05555556 together 0.2222222
modularity() of the same:    apart 0.1666667 together 0
groups: 1 1
```

**Notes:** What it writes is (2 e - (sum of k)^2 / 2m) / 2m summed over the groups, with the loops in the number of ties m but neither in the ties e within a group nor in the degrees k; the level it chooses follows that number. In the sweep, with python-igraph 1.0.0, the level chosen is one of the largest such number on all 5230 networks of two to four nodes with one or two loops at some nodes and no parallel edges. On 4405 of them another level of the same run has a higher modularity. On Zachary's karate club with a loop at every node it returns 3 groups and writes 0.367; their modularity is 0.459, and 6 groups of the same run have 0.513. Of 500 random networks of 30 nodes, 60 edges and 6 loops, 184 get a level that is not the best, by up to 0.051. The level can be chosen again from the merges with cut\_at() and modularity(). Networks without loops are not concerned. Versions 1.6.0 and 2.1.4 and python-igraph 1.0.0 write the same numbers.

**Sweep:** the counts over many graphs come from [`F471.py`](data/sweeps/F471.py) (environment `pyigraph`), which prints:

```
networks of two to four nodes with an edge, one or two loops at some nodes: 5230
the level chosen is not one with the largest number of the finding: 0
another level of the same run has a higher modularity: 4405
500 random networks of 30 nodes, 60 edges and 6 loops: another level has a higher modularity on 184, by up to 0.051
```

References: [pons2006computing](references.html#pons2006computing)

## F472 Walktrap counts a self-loop as two ties of its node {#f472}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: convention. Status: reproduced.

Last tested: 2.3.4, 2026-12-26.

**Entry:** [Walktrap](measures/communities/walktrap.html#walktrap) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Walktrap passes over the pair of smallest delta sigma when it holds the group just made (F010); Walktrap chooses its groups by a modularity that leaves self-loops out of the groups and the degrees (F471). [Full reason](measures/communities/walktrap.html#why-walktrap-igraph).

**Observed:** On four nodes with two loops at node 2 it joins 1 and 4 first, which is the pair of smallest delta sigma where each loop counts as two ties of node 2.

**Expected:** Counted as one tie each, the loops make 1 and 2 the best pair, by a factor of 17. Two is what a loop counts for in igraph's degrees and in its modularity; the choice for the walk is a convention, and one is what this catalogue's definition takes.

**Reproduction:**

```
library(igraph)
e <- rbind(c(1, 2), c(1, 3), c(1, 4), c(2, 3), c(2, 4), c(2, 2), c(2, 2))      # two loops at node 2
first <- cluster_walktrap(graph_from_edgelist(e, directed = FALSE), steps = 4)$merges[1, ]
cat("igraph joins", first, "first\n")
# delta sigma (Pons and Latapy 2006), four steps, each node with the loop that the method adds
n <- 4
delta <- function(a, b, loop) {
  A <- diag(n)
  for (k in seq_len(nrow(e))) {
    i <- e[k, 1]; j <- e[k, 2]
    if (i == j) A[i, i] <- A[i, i] + loop else A[i, j] <- A[j, i] <- A[i, j] + 1
  }
  d <- rowSums(A)
  P <- A / d; P <- P %*% P; P <- P %*% P
  sum((P[a, ] - P[b, ])^2 / d) / 2 / n
}
for (loop in 1:2) cat(sprintf("a loop as %d: delta sigma of {1, 2} %.7f, of {1, 4} %.7f\n",
                              loop, delta(1, 2, loop), delta(1, 4, loop)))
```

Prints (environment `r`):

```
igraph joins 1 4 first
a loop as 1: delta sigma of {1, 2} 0.0000002, of {1, 4} 0.0000032
a loop as 2: delta sigma of {1, 2} 0.0000052, of {1, 4} 0.0000033
```

**Notes:** The sweep, with python-igraph 1.0.0, compares every merge on the 997 networks of two to four nodes with a loop, at most one at a node, with exact arithmetic: with loops of two ties some merge is not of smallest delta sigma on 1 of them, with loops of one tie on 43; the 1 passes over a pair as in F010. The loop that the method itself adds to every node counts once, with the mean weight of the node's ties. Parallel edges add up: on the 4161 networks of two to four nodes with up to three edges a pair and no loop all but 21 runs are the published method's, and those 21 pass over a pair that holds the group just made (F010). Whichever way a loop is counted in the walk, the modularity written beside the merges is another matter (F471).

**Sweep:** the counts over many graphs come from [`F472.py`](data/sweeps/F472.py) (environment `pyigraph`), which prints:

```
networks of two to four nodes with an edge and a loop, at most one at a node: 997
some merge not of least delta sigma where a loop counts as 2: 1
some merge not of least delta sigma where a loop counts as 1: 43
networks of two to four nodes with up to three edges a pair and no loop: 4161
some merge not of least delta sigma where parallel edges add up: 21, with the newest group in every better pair: 21
```

References: [pons2006computing](references.html#pons2006computing)

## F473 Information centrality divides by the number of all nodes, isolates included {#f473}

Tool: [sna](tools/sna.html) 2.8. Kind: convention. Status: reproduced.

Last tested: 2.8, 2026-12-26.

**Entry:** [Information centrality](measures/centrality/information_centrality.html#information_centrality) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (several components, direction, weights and parallel edges): On a network with more than one component the matrix of the formula is singular, and sna stops or returns rounding noise (F041). [Full reason](measures/centrality/information_centrality.html#why-information_centrality-sna).

**Observed:** 1.0909, 1.7143, 1.0909 on a path of three nodes beside an isolate, where the path alone has 1, 1.5, 1: a node without a tie changes the scores of all the others.

**Expected:** The help page of infocent removes "all isolates (whose information centralities are zero in any event)" and then divides by \|V(G)\|, the nodes of the whole network, which is what it computes. On a connected network the two counts are the same. With the number of nodes that have a tie the path keeps 1, 1.5, 1.

**Reproduction:**

```
path <- matrix(0, 3, 3)
path[cbind(c(1, 2, 2, 3), c(2, 1, 3, 2))] <- 1
beside <- matrix(0, 4, 4)
beside[1:3, 1:3] <- path      # the same path and a node without a tie
cat("path of three:    ", sna::infocent(path, gmode = "graph"), "\n")
cat("and an isolate:   ", sna::infocent(beside, gmode = "graph"), "\n")
C <- solve(diag(rowSums(path)) + 1 - path)
for (n in 3:4) cat("formula with n =", n, "", 1 / (diag(C) + (sum(diag(C)) - 2 * rowSums(C)) / n), "\n")
```

Prints (environment `r`):

```
path of three:     1 1.5 1
and an isolate:    1.090909 1.714286 1.090909 0
formula with n = 3  1 1.5 1
formula with n = 4  1.090909 1.714286 1.090909
```

**Notes:** The formula of the page, 1 / (c\_ii + (T - 2 R) / n) with n the number of all nodes, gives the tool's scores to 2.3e-16 on larger networks with isolates too; with n the nodes that have a tie the largest difference at a node is 0.019 to 0.087. With more than one component that has ties the matrix is singular (F041). Scores of networks with different numbers of isolates cannot be compared; leaving the isolates out before the call gives the scores of the rest alone.

## F474 ramsey\_R2 hits the recursion limit at a few hundred nodes {#f474}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-28.

**Entry:** [Ramsey clique and independent set](measures/graph-theory-and-combinatorics/approx_clique_independent_set.html#ap_nx_ramsey) <a class="st st-t st-nj" href="method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Not judged: it is documented to differ, and no other source can confirm its value. [Full reason](measures/graph-theory-and-combinatorics/approx_clique_independent_set.html#why-ap_nx_ramsey-networkx).

**Observed:** RecursionError on 400 nodes without an edge

**Expected:** a clique of one node, and the independent set of all 400 nodes

**Reproduction:**

```
import networkx as nx
for n in (200, 400):
    G = nx.empty_graph(n)
    try:
        clique, independent = nx.approximation.ramsey_R2(G)
        print(n, len(clique), len(independent))
    except RecursionError:
        print(n, "RecursionError")
```

Prints (environment `main`):

```
200 1 200
400 RecursionError
```

**Notes:** The documentation of ramsey\_R2 says that it is "a recursive implementation which could run into trouble for large recursions"; it names no size, and the pages of clique\_removal, maximum\_independent\_set and max\_clique, which call it, do not repeat it. The function calls itself once for each node it sets apart, and each call takes several frames of Python. The size depends on the setup: called from the top of a program with NetworkX 3.7, Python 3.12 or 3.13 and its default limit of 1,000 frames, the first size that fails is 332, and 249 where the package nx-parallel 0.4 is installed as a backend, unused (each size was tried in turn). Stars, whose leaves form an independent set, and complete graphs of 200 nodes work and of 400 do not. clique\_removal and maximum\_independent\_set, which call it, fail on the 400 nodes without an edge, and max\_clique on the complete graph of 400 nodes. A higher sys.setrecursionlimit lifts it.

## F475 tournament.hamiltonian\_path hits the recursion limit at a few hundred nodes {#f475}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-28.

**Entry:** [Hampath](measures/graph-theory-and-combinatorics/hamiltonian.html#st_hampath) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): The procedure is published for tournaments, and the single arc is the only tournament of the corpus with one Hamiltonian path. [Full reason](measures/graph-theory-and-combinatorics/hamiltonian.html#why-st_hampath-networkx).

**Observed:** RecursionError on the transitive tournament of 400 nodes

**Expected:** the path 0, 1, ..., 399, the only Hamiltonian path of that tournament

**Reproduction:**

```
import networkx as nx
for n in (200, 400):
    G = nx.DiGraph((i, j) for i in range(n) for j in range(i + 1, n))
    try:
        print(n, nx.tournament.hamiltonian_path(G) == list(range(n)))
    except RecursionError:
        print(n, "RecursionError")
```

Prints (environment `main`):

```
200 True
400 RecursionError
```

**Notes:** The function removes one node and calls itself for the rest, with several frames of Python a call. The size depends on the setup: called from the top of a program with NetworkX 3.7, Python 3.12 or 3.13 and its default limit of 1,000 frames, the first size that fails is 332, and 249 where the package nx-parallel 0.4 is installed as a backend, unused (each size was tried in turn). A higher sys.setrecursionlimit lifts it.

## F476 network\_simplex may never return where a cycle of negative cost has no limit on its flow {#f476}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call network\_simplex, min\_cost\_flow or max\_flow\_min\_cost with whole-number weights, some of them negative, and edges without a capacity.

Last tested: 3.7, 2026-12-27.

**Entry:** [Mincost](measures/components-and-connectivity/min_cost_flow.html#gb_mincost) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: network\_simplex may never return where a cycle of negative cost has no limit on its flow (F476). [Full reason](measures/components-and-connectivity/min_cost_flow.html#why-gb_mincost-networkx).

**Observed:** No answer after 10 s on 3 nodes and 4 edges with whole-number weights. With a capacity of 1000 on every edge the same call answers at once.

**Expected:** NetworkXUnbounded, which the documentation promises for a cycle of negative cost whose edges have no limit on their capacity, and which the call raises on most such networks.

**Reproduction:**

```
import signal
import networkx as nx


def stop(*_):
    raise TimeoutError


signal.signal(signal.SIGALRM, stop)
for capacity in ({}, {"capacity": 1000}):
    G = nx.DiGraph()
    G.add_nodes_from([(0, {"demand": -1}), 1, (2, {"demand": 1})])
    for u, v, w in [(0, 1, -1), (0, 2, -2), (1, 0, -2), (2, 1, 0)]:
        G.add_edge(u, v, weight=w, **capacity)
    signal.alarm(10)
    try:
        print(nx.network_simplex(G)[0])
    except TimeoutError:
        print("no answer after 10 s")
    signal.alarm(0)
```

Prints (environment `main`):

```
no answer after 10 s
-4001
```

**Notes:** On small random digraphs with weights from -2 to 2 and one unit to send, some with a cycle of negative cost gave no answer, and all without one ended. A generated network of 58 nodes and 480 edges did not end in 180 s. Without a capacity an edge takes infinite flow, and the documentation says of whole numbers alone that the method ends.

## F477 eigenvector\_centrality of a directed graph returns a vector that is no eigenvector, in some calls, where the largest eigenvalue is repeated {#f477}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: limitation. Status: reproduced.

Last tested: 1.0.0, 2026-12-27.

**Entry:** [Eigenvector](measures/centrality/eigenvector_centrality.html#eigenvector) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: eigenvector\_centrality on a long directed cycle returns 0 at many nodes, or raises an ARPACK error (F121); eigenvector\_centrality(directed=False) fails on a directed graph (F242); eigenvector\_centrality on two nodes with self-loops and no edge between them returns (1, 0), also where node 1 has the heavier loop (F430). [Full reason](measures/centrality/eigenvector_centrality.html#why-eigenvector-pyigraph).

**Observed:** Two answers from call to call, each beside the eigenvalue 2. The second, (1, 1, 0, 0, 0.25, 0), is no eigenvector: node 5's value is 0, while its neighbours' values add up to 0.25, and node 4's add up to 1.25, not to twice 0.25.

**Expected:** (0, 0, 0, 0, 1, 1) in every call. The pairs 0, 1 and 4, 5 each have the eigenvalue 2, and an arc leads from the first to the second. Nodes 4 and 5 ask for 2 x4 = x4 + x5 + x1 + x3 and 2 x5 = x4 + x5, so x1 + x3 = 0, and with it x0 = x1 = 0: the eigenvalue is repeated and has one eigenvector.

**Reproduction:**

```
import random
import warnings
from collections import Counter
import igraph as ig

warnings.simplefilter('ignore')
arcs = [(0, 0), (0, 1), (1, 0), (1, 1), (4, 4), (4, 5), (5, 4), (5, 5), (1, 4), (2, 3), (3, 4)]
g = ig.Graph(n=6, edges=arcs, directed=True)
random.seed(1)
calls = Counter()
for _ in range(1000):
    x, value = g.eigenvector_centrality(directed=True, return_eigenvalue=True)
    off = max(abs(sum(x[u] for u, v in arcs if v == w) - 2 * x[w]) for w in range(6))
    calls[tuple(round(y, 4) + 0.0 for y in x), round(value, 6), round(off, 4)] += 1
for (x, value, off), k in calls.most_common():
    print(x, 'eigenvalue', value, 'the equation is off by', off, 'in more than 100 calls:', k > 100)
```

Prints (environment `pyigraph`):

```
(0.0, 0.0, 0.0, 0.0, 1.0, 1.0) eigenvalue 2.0 the equation is off by 0.0 in more than 100 calls: True
(1.0, 1.0, 0.0, 0.0, 0.25, 0.0) eigenvalue 2.0 the equation is off by 0.75 in more than 100 calls: True
```

**Notes:** The wrong answer is a definite one: with e the eigenvector it is the z at right angles to e that solves (B - 2) z = e, B the matrix of arcs into each node, with its negative values set to 0 and its largest to 1. On networks of 10 and of 4 nodes some calls gave that vector, to 5e-15; the others were right. Weighted or not, the same. The documentation says: "Eigenvector centrality is meaningful only for connected graphs. Graphs that are not connected should be decomposed into connected components, and the eigenvector centrality calculated for each separately." It does not say what connected means for a directed graph; the page of the R interface to the same library does, "meaningful only for (strongly) connected graphs" (2.3.4), and the graph of the program is connected but not strongly. So this is a limitation: the input is one that the documentation does not vouch for. Neither page says that the vector returned may solve no equation, and the eigenvalue beside it is right, so nothing in the answer tells the two apart. The call may warn of values near 0, on right answers as well. Run as a black box; the start of the iteration is random.

## F478 dispersion of a directed graph can change when the nodes are renamed {#f478}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: limitation. Status: reproduced.

Last tested: 3.7, 2026-12-27.

**Entry:** none. The finding belongs to no measure of the matrix.

**Observed:** 1 for the dispersion from d to c with the nodes named 0, 1, 2, 3, and 0 with the names of a and b exchanged.

**Expected:** One number whatever the names. Backstrom and Kleinberg define dispersion for a friendship, which has no direction, so neither of the two is given by their definition.

**Reproduction:**

```
import networkx as nx
arcs = [('b', 'a'), ('c', 'a'), ('c', 'b'), ('d', 'a'), ('d', 'b'), ('d', 'c')]
for names in ({'a': 0, 'b': 1, 'c': 2, 'd': 3}, {'a': 1, 'b': 0, 'c': 2, 'd': 3}):
    G = nx.DiGraph((names[u], names[v]) for u, v in arcs)
    print(nx.dispersion(G, names['d'], names['c'], normalized=False))
```

Prints (environment `main`):

```
1
0
```

**Notes:** The function goes through the pairs s, t of common neighbours once, in the order of a Python set, and asks whether t is among the neighbours of s and whether the two share one. In a directed graph the arc b -&gt; a is seen from b only, and a self-loop puts a node among its own neighbours, so the answer depends on which of the two comes first. In the sweep some value changes under one renaming on 669 of 1000 random directed graphs of 5 to 10 nodes. On 1000 undirected graphs without self-loops every value is that of the definition. The documentation asks for "a NetworkX graph", refers to the paper and does not mention directed graphs, which the paper does not cover: a limitation.

**Sweep:** the counts over many graphs come from [`F478.py`](data/sweeps/F478.py) (environment `main`), which prints:

```
1000 random directed graphs of 5 to 10 nodes: some value changed under one renaming on 669
1000 random undirected graphs of 5 to 10 nodes without self-loops: some value other than the definition's on 0
```

## F479 second\_order\_centrality still uses the weights when weight=None {#f479}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you pass weight=None, or another attribute than "weight", for a graph whose edges have an attribute "weight".

Last tested: 3.7, 2026-12-27.

**Entry:** [Second order](measures/centrality/second_order_centrality.html#cx_second_order) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: second\_order\_centrality still uses the weights when weight=None (F479). [Full reason](measures/centrality/second_order_centrality.html#why-cx_second_order-networkx).

**Observed:** On the path 0-1-2-3 with weight 5 on its first edge, weight=None gives 4.163, 2.781, 7.099, 11.419, which are neither the values without weights nor those with them.

**Expected:** 6.633, 3.464, 3.464, 6.633, the values of the path without weights: the documentation says of the argument "If None then each edge has weight 1".

**Reproduction:**

```
import networkx as nx
G = nx.path_graph(4)
print([round(x, 3) for x in nx.second_order_centrality(G).values()])
G[0][1]['weight'] = 5
print([round(x, 3) for x in nx.second_order_centrality(G, weight=None).values()])   # the same edges, each of weight 1
```

Prints (environment `main`):

```
[6.633, 3.464, 3.464, 6.633]
[4.163, 2.781, 7.099, 11.419]
```

**Notes:** The function balances the walk with the weights it was asked to use and then takes its transition matrix from the attribute "weight", whatever was asked. Without that attribute on the graph the answer is right.

## F480 community\_fastgreedy sometimes makes a merger that is not the best one {#f480}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you use community\_fastgreedy and rely on each merger being the one that raises the modularity most, or compare its result with another program's.

Last tested: 1.0.0, 2026-12-28.

**Entry:** [Fast greedy](measures/communities/modularity_maximization.html#fast_greedy) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: community\_fastgreedy sometimes makes a merger that is not the best one (F480). [Full reason](measures/communities/modularity_maximization.html#why-fast_greedy-pyigraph).

**Observed:** On 8 nodes and 10 edges the fourth merger joins nodes 5 and 6 and gives a modularity of 0.215.

**Expected:** Node 2 joined to the group of 0, 3 and 7, which gives 0.225. The documentation says that the algorithm "merges individual nodes into communities in a way that greedily maximizes the modularity score of the graph", and names Clauset, Newman and Moore, whose rule takes the largest gain at each step.

**Reproduction:**

```
import igraph
from itertools import combinations
g = igraph.Graph([(6, 5), (3, 2), (7, 3), (7, 0), (5, 4), (5, 2), (7, 2), (4, 1), (6, 4), (3, 0)])
label = list(range(8))
def merged(a, b):                                   # the groups once a and b are one, and their modularity
    new = [a if x == b else x for x in label]
    return round(g.modularity(new), 4), new
for a, b in g.community_fastgreedy().merges[:4]:    # igraph numbers a new group 8, 9, ...
    best = max(merged(x, y)[0] for x, y in combinations(set(label), 2))
    value, new = merged(a, b)
    print("igraph's merger gives", value, "- the best one", best)
    label = [max(8, max(label) + 1) if x == a else x for x in new]
```

Prints (environment `pyigraph`):

```
igraph's merger gives -0.05 - the best one -0.05
igraph's merger gives 0.02 - the best one 0.02
igraph's merger gives 0.145 - the best one 0.145
igraph's merger gives 0.215 - the best one 0.225
```

**Notes:** Run as a black box; the gains are whole numbers here (modularity times the square of twice the number of edges), so no tie and no rounding is behind it: 14 is taken where 16 is there. In the sweep 122 of 300 random graphs of 70 nodes and 150 edges have such a merger, 537 in all, and 9 of 20000 of 10 nodes and 14 edges have one. The partition returned can have a lower modularity than the best mergers lead to. R igraph 2.3.4 returns the same modularity as python-igraph on a larger graph where several mergers are not the best.

**Sweep:** the counts over many graphs come from [`F480.py`](data/sweeps/F480.py) (environment `pyigraph`), which prints:

```
20000 random graphs of 10 nodes and 14 edges: such a merger on 9, 9 in all
300 random graphs of 70 nodes and 150 edges: such a merger on 122, 537 in all
```

References: [clauset2004finding](references.html#clauset2004finding)

## F481 algebraic\_connectivity with method='tracemin\_lu' never returns where rounding keeps its residue above tol {#f481}

Tool: [NetworkX](tools/networkx.html) 3.7. Kind: defect. Status: reproduced.

**You are affected if** you call algebraic\_connectivity or fiedler\_vector with method='tracemin\_lu' and a small tol on a network whose weights lie far apart: at 1e-10, by a factor of ten million.

Last tested: 3.7, 2026-12-28.

**Entry:** [Fiedler](measures/matrices-and-spectra/fiedler.html#gm_fiedler) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: algebraic\_connectivity with method='tracemin\_lu' never returns where rounding keeps its residue above tol (F481). [Full reason](measures/matrices-and-spectra/fiedler.html#why-gm_fiedler-networkx). Before comparing, our script takes a step (`gm_fiedler_vector`, `gm_fiedler_vector_normalized`): negated where its sign is not the fixed one. NetworkX itself returns a vector of either sign: the definition leaves the sign free.

**Observed:** On a path of 7 nodes with five edges of weight 1 and one of 10,000,000 the call with tol=1e-10 does not end; with 1,000,000 it answers in a hundredth of a second.

**Expected:** 0.0489435027, the second smallest eigenvalue of the normalized Laplacian (a dense eigensolver gives it, and so does the default method), or an error after a limit of steps, as NetworkX's power iterations have. The documentation of both functions names no limit below which the call cannot end; the docstring of the internal function that iterates does warn: "There is no limit on number of iterations."

**Reproduction:**

```
import networkx, signal
def stop(*_):
    raise TimeoutError
signal.signal(signal.SIGALRM, stop)
for heavy in (1e6, 1e7):
    G = networkx.Graph()
    G.add_weighted_edges_from([(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 4, 1), (4, 5, 1), (5, 6, heavy)])
    for method in ("tracemin_pcg", "tracemin_lu"):
        signal.alarm(5)
        try:
            x = networkx.algebraic_connectivity(G, normalized=True, tol=1e-10, method=method, seed=1)
            print(f"{heavy:g} {method} {x:.10f}")
        except TimeoutError:
            print(f"{heavy:g} {method} no answer in 5 s")
        signal.alarm(0)
```

Prints (environment `main`):

```
1e+06 tracemin_pcg 0.0489436739
1e+06 tracemin_lu 0.0489436739
1e+07 tracemin_pcg 0.0489435027
1e+07 tracemin_lu no answer in 5 s
```

**Notes:** The iteration ends only when its residue is below tol. Written out at each round, the residue falls to 1.3e-11 in 8 rounds with an edge of 1,000,000; with one of 10,000,000 it stands between 2.2e-10 and 2.7e-10 from the eighth round to the 5,000th, and with one of 1,000,000,000 between 3.8e-9 and 9.4e-9: rounding, and nothing counts the rounds. Seeds 1, 2 and 3 behave alike.

## F482 lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start {#f482}

Tool: [sna](tools/sna.html) 2.8. Kind: defect. Status: reproduced.

**You are affected if** you fit the disturbance model of lnam (W2) and rho2 comes out above 1 for a matrix whose rows are divided by their sums.

Last tested: 2.8, 2026-12-28.

**Entry:** [Network autocorrelation: lag/error model, Moran, Geary](measures/inference-qap-null-models/network_autocorrelation.html#network_autocorrelation) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start (F482); lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0 (F485). [Full reason](measures/inference-qap-null-models/network_autocorrelation.html#why-network_autocorrelation-sna).

**Observed:** rho2 = 1.2626 with log-likelihood -6.6517 on two triangles and a node without a tie. Started at rho = 0.8 the same call gives 0.7940 with -6.5737, which is higher. No warning comes with the first answer, the result holds no convergence code, and summary() gives its rho2 a p-value of 5.8e-05.

**Expected:** 0.7940: the help page calls rho2 "the MLE for rho2", and by the published log-likelihood of the model, which is lnam's own number at both answers, 0.794 is the highest of all rho between -100 and 100 and not only of those between -1 and 1.

**Reproduction:**

```
W <- matrix(0, 7, 7)          # two triangles and a node without a tie, each row divided by its sum
W[cbind(c(1,2,1,3,2,3,4,5,4,6,5,6), c(2,1,3,1,3,2,5,4,6,4,6,5))] <- 1 / 2
y <- c(0, 7, 3, 10, 6, 2, 9)
x <- cbind(1, c(0, 3, 1, 4, 2, 0, 3))
loglik <- function(rho) {     # y = x beta + e, e = rho W e + nu: the normal log-likelihood at its best beta and sigma
  A <- diag(7) - rho * W
  s2 <- mean(qr.resid(qr(A %*% x), A %*% y)^2)
  -7 / 2 * (log(2 * pi * s2) + 1) + as.numeric(determinant(A)$modulus)
}
invisible(suppressWarnings(requireNamespace("numDeriv", quietly = TRUE)))
said <- 0
fit <- function(what, ...) {
  f <- withCallingHandlers(sna::lnam(y, x, W2 = W, ...), warning = function(w) said <<- said + 1)
  cat(sprintf("%-22s rho %7.4f  log-likelihood %.4f  the formula there %.4f\n", what, f$rho2, f$lnlik.model, loglik(f$rho2)))
  f
}
f <- fit("lnam, as it is called:")
invisible(fit("1000 steps allowed:", control = list(maxit = 1000)))
invisible(fit("started at rho = 0.8:", theta.seed = c(2, 2, 0.8, 0.5)))
all <- seq(-100, 100, by = 0.001)
all <- all[abs(all - 1) > 1e-9 & abs(all + 2) > 1e-9]
cat(sprintf("the formula, highest of all rho from -100 to 100: rho %.3f  %.4f\n", all[which.max(sapply(all, loglik))], max(sapply(all, loglik))))
cat("warnings:", said, "- a convergence code in the result:", any(grepl("conv", names(f))), "\n")
```

Prints (environment `r`):

```
lnam, as it is called: rho  1.2626  log-likelihood -6.6517  the formula there -6.6517
1000 steps allowed:    rho  1.2626  log-likelihood -6.6517  the formula there -6.6517
started at rho = 0.8:  rho  0.7940  log-likelihood -6.5737  the formula there -6.5737
the formula, highest of all rho from -100 to 100: rho 0.794  -6.5737
warnings: 0 - a convergence code in the result: FALSE
```

**Notes:** At rho = 1 the matrix I - rho W is singular and the log-likelihood falls to minus infinity; the search steps over that point and climbs a lower peak behind it. A limit of 1,000 steps and the method "CG" end at the same place. It is rare: in the sweep, on random networks of ten and twenty nodes with four ties a node on average, one covariate and a true rho of 0.5, the disturbance model ends so on 3 of 600 networks and the lag model (W1) on 0 of 600; other networks have other rates. Two other cases are not counted here. On more networks lnam ends outside \[-1, 1\] with a higher log-likelihood than any rho inside has: it does not keep to the usual parameter space, which is a convention. And on one network it stayed at a peak inside while the log-likelihood was higher at the end -1 and beyond. The way round: start from many points (theta.seed: the coefficients, rho, sigma), keep the answers with rho in \[-1, 1\] (\[-1/r, 1/r\] with r the largest absolute row sum, for a matrix whose rows are not divided by their sums; r the largest absolute eigenvalue where weights are negative), and of those take the one with the highest log-likelihood. The highest of all answers can lie outside. No answer kept means that more starts are needed: on one of the three networks only the start at 0.9 among -0.9, -0.8, ..., 0.9 led inside. The p-value, the method "CG" and the list of starts were tried with version 2.7.2, whose answers to the program and the sweep are those of 2.8. Run as a black box.

**Sweep:** the counts over many graphs come from [`F482.R`](data/sweeps/F482.R) (environment `r`), which prints:

```
error model, 10 nodes: 300 networks; past an end with a lower log-likelihood than one inside: 1; past an end with a higher one: 57; inside, below the highest there: 1; the highest inside: 241; no fit: 0; warnings: 0; another log-likelihood than the formula's: 0
error model, 20 nodes: 300 networks; past an end with a lower log-likelihood than one inside: 2; past an end with a higher one: 6; inside, below the highest there: 0; the highest inside: 292; no fit: 0; warnings: 0; another log-likelihood than the formula's: 0
error model, both sizes: 600 networks; past an end with a lower log-likelihood than one inside: 3
lag model, 10 nodes: 300 networks; past an end with a lower log-likelihood than one inside: 0; past an end with a higher one: 1; inside, below the highest there: 0; the highest inside: 299; no fit: 0; warnings: 0; another log-likelihood than the formula's: 0
lag model, 20 nodes: 300 networks; past an end with a lower log-likelihood than one inside: 0; past an end with a higher one: 0; inside, below the highest there: 0; the highest inside: 300; no fit: 0; warnings: 0; another log-likelihood than the formula's: 0
lag model, both sizes: 600 networks; past an end with a lower log-likelihood than one inside: 0
```

## F483 CPM iterated until nothing improves ends, in rare runs, at groups that gain by merging {#f483}

Tool: [leidenalg](tools/leidenalg.html) 0.12.0. Kind: limitation. Status: reproduced.

Last tested: 0.12.0, 2026-12-28.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: The refinement considers one random neighbouring community, where the documentation says that all are considered by default (F453); A node with two or more self-loops is left alone: diff\_move announces a loss where quality() gains (F459). [Full reason](measures/communities/modularity_maximization.html#why-leiden-leidenalg). Before comparing, our script takes a step (`leiden_cpm`, `leiden_seeds_cpm`): 0.1 n subtracted and the rest divided by 2m. leidenalg itself returns the quality without the factor 1/(2m), the diagonal left out of its sum.

**Observed:** CPM at resolution 0.1 with n\_iterations = -1. On a network of 8 nodes 5 of 3,000 seeds, and on a random two-mode network 4 of 3,000 seeds, end at a partition two of whose groups give a higher quality() when merged. On the other networks tried, and under modularity with or without weights, none did.

**Expected:** A partition in which no two groups gain by merging, which every other run returns. The documentation promises less: with a negative number of iterations the algorithm is "run until an iteration in which there was no improvement", and one iteration can find none by chance where another would.

**Reproduction:**

```
import igraph as ig, leidenalg as la

g = ig.Graph(n=8, edges=[(5, 7), (0, 2), (0, 4), (0, 6), (1, 2), (1, 3), (1, 5), (1, 7),
                         (2, 3), (2, 4), (2, 5), (2, 6), (2, 7), (3, 5), (3, 7), (4, 6)])

def search(seed, **settings):
    o = la.Optimiser()
    o.set_rng_seed(seed)
    for name, value in settings.items():
        setattr(o, name, value)
    p = la.CPMVertexPartition(g, resolution_parameter=0.1)
    o.optimise_partition(p, n_iterations=-1)
    return p

def merged_gains(p):
    one = la.CPMVertexPartition(g, initial_membership=[0] * 8, resolution_parameter=0.1)
    return len(p) == 2 and one.quality() > p.quality() + 1e-9

p = search(1488)
print("seed 1488:", p.membership, "quality", round(p.quality(), 6))
one = la.CPMVertexPartition(g, initial_membership=[0] * 8, resolution_parameter=0.1)
print("the two groups merged: quality", round(one.quality(), 6))
print("seeds of 3000 whose two groups gain by merging:", sum(merged_gains(search(s)) for s in range(3000)))
print("with ALL_NEIGH_COMMS:", sum(merged_gains(search(s, refine_consider_comms=la.ALL_NEIGH_COMMS)) for s in range(3000)))
```

Prints (environment `leidenalg`):

```
seed 1488: [1, 0, 0, 0, 1, 0, 1, 0] quality 23.4
the two groups merged: quality 26.4
seeds of 3000 whose two groups gain by merging: 5
with ALL_NEIGH_COMMS: 0
```

**Notes:** Run as a black box; the gain is counted from the edges between the groups and their sizes, and quality() agrees. It goes with the setting of F453: the default refinement tries one random neighbouring community, and with ALL\_NEIGH\_COMMS none of the same seeds fails on either network. igraph's community\_leiden has none in as many seeds on any of the networks. No documentation that could be read promises more; the paper was not consulted for this.

**Sweep:** the counts over many graphs come from [`F483.py`](data/sweeps/F483.py) (environment `leidenalg`), which prints:

```
two cliques, leidenalg: 5 of 3000 seeds [1488, 1495, 2126, 2425, 2566]
two cliques, with ALL_NEIGH_COMMS: 0 of 3000 seeds []
two cliques, igraph: 0 of 3000 seeds []
a two-mode network, leidenalg: 4 of 3000 seeds [360, 1588, 2085, 2422]
a two-mode network, with ALL_NEIGH_COMMS: 0 of 3000 seeds []
a two-mode network, igraph: 0 of 3000 seeds []
```

## F484 ParallelLeiden can return, in rare runs, a partition in which one node gains by moving to a neighbouring community {#f484}

Tool: [NetworKit](tools/networkit.html) 11.3. Kind: limitation. Status: observed.

Last tested: 11.3, 2026-12-28.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): Not unique: past what a stable iteration guarantees, which every library's answers meet on every seed (connected, node optimal, gamma-separated, dense), the law of the outcome depends on how the refinement picks the part a node merges... [Full reason](measures/communities/modularity_maximization.html#why-leiden-networkit).

**Observed:** Weighted modularity, one thread, iterations = 100, on a power grid of 200 nodes: in 2 of 3,000 seeds one node gains 5.0e-5 by moving to a neighbour's community. Windows and macOS have such runs too, at other seeds, with the same node and the same gain. On the other weighted networks tried, and without weights, none did.

**Expected:** A partition that no single move improves, which every other run returns. The documentation promises less: `iterations` is a "maximum count of Leiden runs", and nothing is said of the partition.

**No program shows it:** It takes a weighted network of 200 nodes, too long to print here (the sweep of this finding holds it); no run on many small random networks shows it.

**Notes:** NetworKit's own Modularity().getQuality rises by 5.0e-5 when the node is moved. Taking nodes out of the network while a failing seed remains stops at 156 nodes. The cause is not known.

**Sweep:** the counts over many graphs come from [`F484.py`](data/sweeps/F484.py) (environment `networkit`), which prints:

```
seed 2108: node 191 gains 5e-05
seed 2446: node 191 gains 5e-05
2 of 3000 seeds
```

## F485 lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0 {#f485}

Tool: [sna](tools/sna.html) 2.8. Kind: defect. Status: reproduced.

**You are affected if** you fit the disturbance model of lnam (W2) and rho2 comes out as 0, or as a number like 1e-8, with NaN for its standard error.

Last tested: 2.8, 2026-12-28.

**Entry:** [Network autocorrelation: lag/error model, Moran, Geary](measures/inference-qap-null-models/network_autocorrelation.html#network_autocorrelation) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: lnam can end past the pole at rho = 1, at a lower log-likelihood than it reports for another start (F482); lnam returns rho = 0, where the log-likelihood is lowest, when the slope there is 0 (F485). [Full reason](measures/inference-qap-null-models/network_autocorrelation.html#why-network_autocorrelation-sna).

**Observed:** rho2 = 0 with log-likelihood -10.6585 on a path of five nodes, by the plain call. The formula is higher on both sides of 0, and the same call started at rho = -0.3 gives -0.6474 with -10.1256. The warning "NaNs produced" comes with the answer, and summary() prints NaN for the standard errors of the coefficients and of rho2.

**Expected:** -0.647: the help page says that the parameters are estimated by maximum likelihood, and by the published log-likelihood of the model, which is lnam's own number at both answers, that is the highest of all rho between -100 and 100. Neither the page nor the warning says that a start has to be given.

**Reproduction:**

```
W <- matrix(0, 5, 5)                    # a path of five nodes, each row divided by its sum
W[cbind(c(1, 2, 2, 3, 3, 4, 4, 5), c(2, 1, 3, 2, 4, 3, 5, 4))] <- c(1, 1, 1, 1, 1, 1, 1, 1) / c(1, 2, 2, 2, 2, 2, 2, 1)
y <- c(4, 8, 0, 8, 4)
x <- cbind(1, c(1, 3, 0, 1, 0))
loglik <- function(rho) {               # y = x beta + e, e = rho W e + nu: the normal log-likelihood at its best beta and sigma
  A <- diag(5) - rho * W
  s2 <- mean(qr.resid(qr(A %*% x), A %*% y)^2)
  -5 / 2 * (log(2 * pi * s2) + 1) + as.numeric(determinant(A)$modulus)
}
invisible(suppressWarnings(requireNamespace("numDeriv", quietly = TRUE)))
said <- character()
fit <- function(what, ...) {
  f <- withCallingHandlers(sna::lnam(y, x, W2 = W, ...), warning = function(w) { said <<- c(said, conditionMessage(w)); invokeRestart("muffleWarning") })
  cat(sprintf("%-22s rho %7.4f  log-likelihood %.4f\n", what, round(f$rho2, 6) + 0, f$lnlik.model))
  f
}
f <- fit("lnam, as it is called:")
invisible(fit("1000 steps allowed:", control = list(maxit = 1000)))
invisible(fit("started at rho = -0.3:", theta.seed = c(3, 1, -0.3, 2)))
for (rho in c(-0.1, 0, 0.1)) cat(sprintf("the formula at rho = %4.1f: %.4f\n", rho, loglik(rho)))
all <- seq(-100, 100, by = 0.001)
all <- all[abs(abs(all) - 1) > 1e-9]
v <- sapply(all, loglik)
cat(sprintf("the formula, highest of all rho from -100 to 100: rho %.3f  %.4f\n", all[which.max(v)], max(v)))
cat("warnings:", unique(said), "- a convergence code in the result:", any(grepl("conv", names(f))), "\n")
```

Prints (environment `r`):

```
lnam, as it is called: rho  0.0000  log-likelihood -10.6585
1000 steps allowed:    rho  0.0000  log-likelihood -10.6585
started at rho = -0.3: rho -0.6474  log-likelihood -10.1256
the formula at rho = -0.1: -10.6442
the formula at rho =  0.0: -10.6585
the formula at rho =  0.1: -10.6491
the formula, highest of all rho from -100 to 100: rho -0.647  -10.1256
warnings: NaNs produced - a convergence code in the result: FALSE 
```

**Notes:** Where the residuals r of the ordinary regression satisfy r'Wr = 0, the log-likelihood of the disturbance model has slope 0 at rho = 0 when W has no self-loops, whether 0 is a peak or the lowest point. Without a start given, lnam then answers 0 in both cases, as a search by the slope does that begins at 0; a limit of 1,000 steps changes nothing. It takes data in which that sum is 0: whole numbers on a small network, or a node whose residual is always 0 because it alone has a value of some covariate, if its ties are the only ones. In the sweep it happens on 7 of 1,448 sparse networks with y and x in whole numbers, all of five nodes and two of them the same, and on 0 of 300 networks of ten nodes and 0 of 300 networks of twenty nodes with y and x drawn from normal numbers. On four of the seven the log-likelihood rises without an end, as rho grows or towards 1, so that no estimate exists; on the other three the highest peak lies outside \[-1, 1\]. On the path above it is inside, and the highest of all. A tiny change of y does not help: with normal numbers of standard deviation 0.0001 and less added, the answer was still below 0.00001 in size. The way round: give a start with rho away from 0 on either side (theta.seed: the coefficients, rho, sigma) and take the answer with the higher log-likelihood. The reproduction and the sweep give the same with versions 2.7.2 and 2.8; the trial with normal numbers added to y was made with 2.7.2 alone. Run as a black box.

**Sweep:** the counts over many graphs come from [`F485.R`](data/sweeps/F485.R) (environment `r`), which prints:

```
  5 nodes, ties 4>2 2>4: -3.5269 where it stays; highest in [-1, 1] none; of all rho none, it rises without an end towards 1.000
  5 nodes, ties 1>3 5>3 5>4: -3.5269 where it stays; highest in [-1, 1] -3.3992 at -0.999; of all rho -0.4780 at 9.333
  5 nodes, ties 5>4: -3.5269 where it stays; highest in [-1, 1] -2.6871 at 0.999; of all rho -0.7804 at 5.012
  5 nodes, ties 3>4: -3.5269 where it stays; highest in [-1, 1] -3.4915 at -0.999; of all rho none, it still rises at 1000 and beyond
  5 nodes, ties 1>4 3>4: -3.5269 where it stays; highest in [-1, 1] -3.4653 at -0.999; of all rho -3.2324 at -5.012
  5 nodes, ties 5>4 4>5: -3.5269 where it stays; highest in [-1, 1] -2.8189 at 0.762; of all rho none, it still rises at 1000 and beyond
  5 nodes, ties 4>2 2>4: -3.5269 where it stays; highest in [-1, 1] none; of all rho none, it rises without an end towards 1.000
sparse networks of 5 to 9 nodes, y and x in whole numbers: 1480 networks; rho stays at 0: 24; and the log-likelihood is lowest there: 7; no answer, for an error or within 5 s: 32; answers: 1448
networks of 10 nodes, four ties a node on average, y and x drawn from normal numbers: 300 networks; rho stays at 0: 0; and the log-likelihood is lowest there: 0; no answer, for an error or within 5 s: 0; answers: 300
networks of 20 nodes, four ties a node on average, y and x drawn from normal numbers: 300 networks; rho stays at 0: 0; and the log-likelihood is lowest there: 0; no answer, for an error or within 5 s: 0; answers: 300
```

## F486 power\_law\_fit stops short of the largest likelihood where the data are large numbers in a narrow range {#f486}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you fit whole numbers that all lie close together and far from 0, such as the degrees of a dense network, by the discrete method.

Last tested: 1.0.0, 2026-12-29.

**Entry:** [Power-law fit of a degree distribution](measures/statistical-fitting/power_law_fit.html#power_law_fit) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: power\_law\_fit's cut-off search does not return the cut-off of smallest distance (F108); power\_law\_fit stops short of the largest likelihood where the data are large numbers in a narrow range (F486). [Full reason](measures/statistical-fitting/power_law_fit.html#why-power_law_fit-pyigraph).

**Observed:** Twenty each of 10,000, 10,001 and 10,002: exponent 2146.77, with a log-likelihood of -111.55. From 500 on: 344.04.

**Expected:** 6932.87, with a log-likelihood of -83.18, and 347.97 from 500 on: the docstring calls the discrete method exact maximum likelihood estimation.

**Reproduction:**

```
import math
import igraph as ig

def loglik(a, data):                        # the discrete power law from min(data) on, p(x) = x^-a / (sum of k^-a over k >= min(data))
    q, tail, k = min(data), 0.0, 0
    while k == 0 or term > 1e-18 * tail:
        term = math.exp(-a * math.log1p(k / q))
        tail, k = tail + term, k + 1
    return -a * math.fsum(math.log(x / q) for x in data) - len(data) * math.log(tail)

for q in (100, 500, 2000, 10000):
    data = [q] * 20 + [q + 1] * 20 + [q + 2] * 20
    a = ig.power_law_fit(data, xmin=q, method="discrete").alpha
    lo, hi = 0.5 * q, q                     # the log-likelihood is concave in a: its highest point by thirds
    for _ in range(100):
        x, y = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        lo, hi = (x, hi) if loglik(x, data) < loglik(y, data) else (lo, y)
    print(f"{q}: igraph {a:.2f} ({loglik(a, data):.4f}), highest at {lo:.2f} ({loglik(lo, data):.4f})")
```

Prints (environment `pyigraph`):

```
100: igraph 70.70 (-83.4531), highest at 70.71 (-83.4531)
500: igraph 344.04 (-83.2368), highest at 347.97 (-83.2330)
2000: igraph 1164.24 (-84.0353), highest at 1387.69 (-83.1915)
10000: igraph 2146.77 (-111.5471), highest at 6932.87 (-83.1804)
```

**Notes:** The log-likelihood is written out in the reproduction, igraph's own number for its answer is the same, and it is concave, so it has one highest point. The answers fit one rule, found from the output alone: the search ends once the slope of the log-likelihood is no more than 0.00001 of the exponent, and the log-likelihood gets flatter as the numbers grow. In the sweep, on 100 random lists of 60 numbers, no slope left is larger than that, and the exponent is off by up to 0.0033% for numbers from 100 on and by up to 0.63% from 1,000 on. For small degrees nothing is seen. The distance of the fit moves with the exponent, so the cut-off can change: on a network of 500 nodes with degrees 327 to 383 igraph chooses 375, where its exponent is 136.23 and the best is 137.80, and with the best exponents 364 has the smallest distance. Run as a black box.

**Sweep:** the counts over many graphs come from [`F486.py`](data/sweeps/F486.py) (environment `pyigraph`), which prints:

```
random lists of 60 numbers, 20 from each of five first numbers on: 100
from 100: exponent off by 4.4e-05% to 0.0033%, log-likelihood lower by up to 3.5e-08; slope over the exponent at most 3.4e-06
from 300: exponent off by 0.0013% to 0.017%, log-likelihood lower by up to 9e-07; slope over the exponent at most 2.0e-06
from 1000: exponent off by 0.029% to 0.63%, log-likelihood lower by up to 0.0012; slope over the exponent at most 1.0e-05
from 3000: exponent off by 0.74% to 2.6%, log-likelihood lower by up to 0.021; slope over the exponent at most 3.3e-06
from 10000: exponent off by 25% to 33%, log-likelihood lower by up to 4.1; slope over the exponent at most 8.1e-06
```

## F487 subgraph\_isomorphism does not return within 240 minutes on one network of 77 nodes in the macOS build {#f487}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: limitation. Status: observed.

Last tested: 4.6, 2026-12-29.

**Entry:** [Vf2pp](measures/graph-theory-and-combinatorics/graph_isomorphism.html#vf2pp) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: VF2 finds no isomorphism of an undirected graph with a self-loop onto itself (F128). [Full reason](measures/graph-theory-and-combinatorics/graph_isomorphism.html#why-vf2pp-graphtool).

**Observed:** In the macOS build (arm64) of graph-tool 4.6, gt.subgraph\_isomorphism(h, g, max\_n=5000, subgraph=False), with g the network les\_miserables (77 nodes, undirected) and h its copy with the nodes numbered backwards, gave nothing within 240 minutes, twice. Called alone in a new process it had not returned after 60 s either; a sample of the process shows it in Boost's vf2\_graph\_iso, trying pairs of nodes.

**Expected:** Isomorphisms: the two networks are the same up to the numbers of the nodes, and on Linux the call lists the 5,000 asked for at once.

**No program shows it:** On macOS only: the programs here run on Linux, where the same call returns at once.

**Notes:** Platforms runs 52378332290 and 52466453974, each stopped after 240 minutes, and run 52507784384, which names the cell under way and samples the process; with this one cell left out the script came to its end there. The search of VF2 can take a number of steps exponential in the nodes, and the order in which it tries them decides how many: that the macOS build tries them in another order is likely and not shown. Whether the call would end is not known. A first version of this entry named girth, read off the files that were missing; gt.girth answers this network on macOS in 2 s. Run as a black box.

## F488 katz refuses, as diverging, a directed network without a cycle whose scores are finite {#f488}

Tool: [graph-tool](tools/graphtool.html) 4.6. Kind: defect. Status: reproduced.

**You are affected if** you use graph-tool's katz on a directed network without a cycle that has a path of more than 30 arcs, with alpha times the weights above 1.

Last tested: 4.6, 2026-12-30.

**Entry:** [Katz](measures/centrality/katz_centrality.html#katz) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: katz refuses, as diverging, a directed network without a cycle whose scores are finite (F488). [Full reason](measures/centrality/katz_centrality.html#why-katz-graphtool).

**Observed:** On the directed path whose arcs weigh 3, with alpha 0.5, the right scores up to 30 nodes and an exception from 31 nodes on: 'the Katz centrality diverges: alpha must be smaller than the inverse of the largest eigenvalue of the adjacency matrix'.

**Expected:** A network without a cycle has the eigenvalue 0 alone, so every alpha meets the condition that the documentation sets, 'smaller than the inverse of the largest eigenvalue'. No walk is longer than n - 1 arcs, so the sum of the walks ends: 1 at the first node, and 1.5 times the score before it and 1 more at each later one.

**Reproduction:**

```
import graph_tool.all as gt
import numpy as np


def katz(n):                      # the path 0 -> 1 -> ... of n nodes, each arc of weight 3
    g = gt.Graph([(i, i + 1) for i in range(n - 1)], directed=True)
    try:
        x = gt.katz(g, alpha=0.5, weight=g.new_ep("double", val=3.0), norm=False).a
    except ValueError as e:
        return str(e)
    right = [1.0]                 # x_v = 0.5 * 3 * x_(v-1) + 1, and nothing comes before node 0
    while len(right) < n:
        right.append(1.5 * right[-1] + 1)
    return "right: " + str(bool(np.allclose(x, right, rtol=1e-9)))


for n in (30, 31, 200):
    print(n, "nodes,", katz(n))
```

Prints (environment `graph-tool`):

```
30 nodes, right: True
31 nodes, the Katz centrality diverges: alpha must be smaller than the inverse of the largest eigenvalue of the adjacency matrix
200 nodes, the Katz centrality diverges: alpha must be smaller than the inverse of the largest eigenvalue of the adjacency matrix
```

**Notes:** Met on a path of 151 nodes with weights from 1 to 9, where the definition, NetworkX and rustworkx give the scores. The same from 31 nodes on with alpha times the weight 1.2, 1.5, 2, 3, 5 and 10, from 32 on with 1.1, and never up to 151 nodes with 1 or 0.9; the epsilon of the call, 1e-6 or 1e-15, changes nothing there. Of random directed paths, trees and networks without a cycle of 25 to 119 nodes on which the walks of k arcs add up to more with each k for over 30 steps running it refused all but one of 9,131. The documentation says that a directed system is solved with GMRES, and that the condition on alpha is checked by whether the solution is nonnegative: that the solution found has a value below 0 there, where the exact one has none, is likely and not shown, as is a restart of the method after 30 steps. Run as a black box.

References: [katz1953new](references.html#katz1953new)

## F489 cluster\_infomap states a codelength that no partition has where two ties join a pair of nodes {#f489}

Tool: [igraph (R)](tools/igraph.html) 2.3.4. Kind: defect. Status: reproduced.

**You are affected if** you use cluster\_infomap of R igraph on a network with parallel edges and read or compare its codelength.

Last tested: 2.3.4, 2026-12-27.

**Entry:** [Infomap](measures/communities/infomap.html#infomap) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: cluster\_infomap states a codelength that no partition has where two ties join a pair of nodes (F489). [Full reason](measures/communities/infomap.html#why-infomap-igraph).

**Observed:** 2.309 bits on a network of six nodes in which one pair is joined by two ties.

**Expected:** At least 2.5103 bits, the codelength of the shortest of all 203 partitions of the six nodes, each worked out by the map equation with every tie walked in both directions and a jump to a random node, counted, with probability 0.15: the flow with which igraph's codelength is the exact one, to 1e-8 bits, on networks without parallel ties. No reading of the two loops brings the least below that.

**Reproduction:**

```
library(igraph)
# six nodes; the tie 1-4 is there twice, and node 3 has two loops
ties <- c(1,4, 1,4, 3,3, 3,2, 4,3, 2,1, 3,3, 6,5, 1,6, 4,2, 5,1)
g <- make_graph(ties, directed = FALSE)
f <- function(x) ifelse(x > 0, x * log2(pmax(x, 1e-300)), 0)
tau <- 0.15
flow <- function(loop) {              # every tie both ways; parallel ties add up; a loop counts 0, 1 or 2
  a <- matrix(0, 6, 6)
  for (e in split(ties, rep(1:11, each = 2)))
    if (e[1] == e[2]) a[e[1], e[1]] <- a[e[1], e[1]] + loop
    else { a[e[1], e[2]] <- a[e[1], e[2]] + 1; a[e[2], e[1]] <- a[e[2], e[1]] + 1 }
  s <- (1 - tau) * a / rowSums(a)
  p <- rep(1 / 6, 6)
  for (i in 1:1000) p <- as.vector(p %*% s) + tau / 6
  list(p = p, move = p * s)
}
bits <- function(w, group) {          # the map equation, jumps recorded
  away <- outer(group, group, "!=")
  leave <- rowSums(w$move * away) + tau * w$p * rowSums(away) / 6
  q <- tapply(leave, group, sum)
  f(sum(q)) - 2 * sum(f(q)) - sum(f(w$p)) + sum(f(q + tapply(w$p, group, sum)))
}
groups <- list(1)                     # all 203 ways to put six nodes in groups
for (i in 2:6) groups <- unlist(lapply(groups, function(x) lapply(1:(max(x) + 1), function(k) c(x, k))), FALSE)
stated <- mean(sapply(1:5, function(s) { set.seed(s); cluster_infomap(g, nb.trials = 10)$codelength }))
cat("cluster_infomap:", round(stated, 4), "bits\n")
for (loop in 0:2) {
  w <- flow(loop)
  cat("loops counted", loop, "times: the shortest of", length(groups), "partitions has",
      round(min(sapply(groups, function(x) bits(w, x))), 4), "bits\n")
}
```

Prints (environment `r`):

```
cluster_infomap: 2.309 bits
loops counted 0 times: the shortest of 203 partitions has 2.5103 bits
loops counted 1 times: the shortest of 203 partitions has 2.5311 bits
loops counted 2 times: the shortest of 203 partitions has 2.5178 bits
```

**Notes:** The smallest case is two nodes joined by two ties: 0.5252 bits, where both nodes are visited equally often and one module needs 1 bit. With one tie, or with three to eight, it gives 1. The order of the ties matters: with weights 1 and 3 for the two ties of one pair, beside a third node, the length is right, and with 3 and 1 it is not. Directed networks with a repeated arc have the same fault. The stated length can also be too long: 2.9496 bits on a network of nine nodes in two parts, where one module for each part needs 2.5763. With each group of parallel ties merged into one tie whose weight is their sum the codelength is again that of the partition returned, so simplify() with the weights added up avoids it. python-igraph 1.0.0, whose community\_infomap takes the undirected flow without jumps, gives the length of its partition with parallel ties as without. The smallest case, the order and the merging were tried with version 1.6.0, which gives the same lengths as 2.3.4 on the networks of six and nine nodes. The cause is not known: the tool was run as a black box.

References: [rosvall2008maps](references.html#rosvall2008maps)

## F490 community\_leiden with n\_iterations = -1 does not end on a network of seven nodes {#f490}

Tool: [igraph (Python)](tools/pyigraph.html) 1.0.0. Kind: defect. Status: reproduced.

**You are affected if** you call community\_leiden with a negative n\_iterations, which is documented to run until a stable iteration: with some states of the random numbers it never returns.

Last tested: 1.0.0, 2026-12-30.

**Entry:** [Leiden](measures/communities/modularity_maximization.html#leiden) <a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: community\_leiden with n\_iterations = -1 does not end on a network of seven nodes (F490). [Full reason](measures/communities/modularity_maximization.html#why-leiden-pyigraph).

**Observed:** With 2 of 40 seeds the call has not returned after 5 seconds of processor time, on a network of seven nodes whose weights are small whole numbers.

**Expected:** An end after a few iterations, as with the other seeds: a negative number of iterations is documented to run until a stable iteration is encountered, one during which the quality was not increased, and with seed 30 the division after 2, 3 and 1,000 iterations is one and the same.

**Reproduction:**

```
import os, random, resource
import igraph as ig

ties = [(5, 6, 4), (5, 4, 4), (5, 5, 8), (2, 0, 1), (3, 1, 4), (2, 0, 9), (1, 2, 1), (2, 3, 2), (2, 5, 7), (6, 2, 9), (6, 0, 6), (6, 6, 1), (3, 4, 1)]


def leiden(seed, steps):
    random.seed(seed)
    g = ig.Graph([t[:2] for t in ties])
    return g.community_leiden(objective_function="modularity", weights=[t[2] for t in ties], n_iterations=steps).membership


def ends(seed, seconds=5):                      # n_iterations = -1, in a process of its own
    child = os.fork()
    if child == 0:
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
        leiden(seed, -1)
        os._exit(0)
    return os.waitpid(child, 0)[1] == 0


print("seeds of 1 to 40 with which n_iterations = -1 has not ended after 5 s:", [s for s in range(1, 41) if not ends(s)])
for steps in (2, 3, 1000):
    print("seed 30 after", steps, "iterations:", leiden(30, steps))
```

Prints (environment `pyigraph`):

```
seeds of 1 to 40 with which n_iterations = -1 has not ended after 5 s: [30, 36]
seed 30 after 2 iterations: [0, 1, 0, 1, 1, 1, 0]
seed 30 after 3 iterations: [0, 1, 0, 1, 1, 1, 0]
seed 30 after 1000 iterations: [0, 1, 0, 1, 1, 1, 0]
```

**Notes:** Met on a random network, where the call ran into a time limit. The 1,000 iterations take a hundredth of a second, so the call is not slow, it goes on. The division that stays has the modularity 262/1083 in exact arithmetic and the best one 105/361, so it is not the best either. Why an iteration that leaves the division as it was does not count as stable is not known. A fixed number of iterations always ends. Run as a black box.

## No longer on the list {#withdrawn}

False, part of another finding, no disagreement, or held back until a program shows it. Their numbers are not used again.

- <a id="f005"></a>F005: Part of [F138](#f138), which has the same stopping rule for four functions of NetworkX.
- <a id="f008"></a>F008: Not a property of rustworkx: its pagerank takes directed graphs only, and the reading of an undirected self-loop as one arc was that of the conversion to a directed graph made here.
- <a id="f020"></a>F020: No disagreement: Gephi counts a self-loop twice in a degree, as the reference value does. The entry of Gephi for the degree says so.
- <a id="f027"></a>F027: It said that NetworkX's maximum_spanning_arborescence returns a lighter arborescence than the maximum. Over 18,540 random digraphs of 4 to 6 nodes no returned arborescence, minimum or maximum, was lighter or heavier than the optimum by enumeration (23 December 2026). What the function does get wrong is [F114](#f114).
- <a id="f062"></a>F062: No disagreement: NetworKit numbers edges in its own order (G.edgeId), its documentation promises no other, and the scores agree edge by edge.
- <a id="f066"></a>F066: NetworKit lists a node without edges as a clique of one node in the versions checked (11.2.2 and 11.3, run on 24 December 2026), so the finding was false.
- <a id="f067"></a>F067: The same defect as [F140](#f140), found twice.
- <a id="f073"></a>F073: The difference was our own. It said that egor's comp_ei counts each neighbour once; our script gave egor one alter for a neighbour, whatever the number and direction of the ties. egor counts the rows of its table of alters: with one for every tie it gives the reference values on all 41 networks.
- <a id="f075"></a>F075: Not a finding: python-igraph has no function for alpha and power centrality, which the R package has. The matrix has no entry for it.
- <a id="f090"></a>F090: A report on a public forum about graph-tool 3.9 that was never measured here and has no primary source.
- <a id="f105"></a>F105: The same defect as [F017](#f017): one rule loses the rank at self-loops and at parallel edges.
- <a id="f111"></a>F111: The same defect as [F119](#f119), found first on a larger graph.
- <a id="f204"></a>F204: The same defect as [F235](#f235): the clustering coefficient with self-loops.
- <a id="f250"></a>F250: Held back until a program shows it. It said that remstimate stops short of the maximum of its own likelihood on two event streams, from stored outputs alone and without the convergence state of the runs.
{% endraw %}
