// JGraphT oracle driver: reads the fixture corpus and writes golden files.
// Black-box use of the published jar only.  Usage:
//   java -cp <jars>:. Oracle <fixtures_dir> <out_dir>
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;
import java.util.function.*;
import org.jgrapht.*;
import org.jgrapht.alg.clique.BronKerboschCliqueFinder;
import org.jgrapht.alg.connectivity.KosarajuStrongConnectivityInspector;
import org.jgrapht.alg.scoring.*;
import org.jgrapht.alg.shortestpath.DijkstraShortestPath;
import org.jgrapht.alg.spanning.KruskalMinimumSpanningTree;
import org.jgrapht.alg.shortestpath.GraphMeasurer;
import org.jgrapht.alg.interfaces.VertexScoringAlgorithm;
import org.jgrapht.graph.*;
import org.jgrapht.alg.interfaces.MatchingAlgorithm;
import org.jgrapht.alg.matching.GreedyWeightedMatching;
import org.jgrapht.alg.matching.PathGrowingWeightedMatching;
import org.jgrapht.alg.matching.SparseEdmondsMaximumCardinalityMatching;
import org.jgrapht.alg.matching.blossom.v5.KolmogorovWeightedMatching;
import org.jgrapht.alg.matching.blossom.v5.ObjectiveSense;
import org.jgrapht.alg.shortestpath.FloydWarshallShortestPaths;
import org.jgrapht.alg.tour.HeldKarpTSP;

public class Oracle {
    static final double NAN = Double.NaN, INF = Double.POSITIVE_INFINITY;   // written nan and inf
    static Path out;
    static PrintWriter errors;

    static class Fx {
        String name; int n; boolean directed, weighted; int m;
        Integer[] src, tgt; double[] w;
    }

    // The one object that stands for node v in every graph and question. JGraphT's transitivity compares some nodes by
    // identity (F172), and Java makes a new Integer for every plain int above 127.
    static final List<Integer> NODES = new ArrayList<>();
    static Integer node(int v) {
        while (NODES.size() <= v) NODES.add(NODES.size());
        return NODES.get(v);
    }

    static Fx load(Path dir) throws IOException {
        Fx f = new Fx(); f.name = dir.getFileName().toString();
        String meta = Files.readString(dir.resolve("meta.json"));
        f.n = Integer.parseInt(find(meta, "\"n\":\\s*(\\d+)"));
        f.directed = find(meta, "\"directed\":\\s*(true|false)").equals("true");
        f.weighted = find(meta, "\"weighted\":\\s*(true|false)").equals("true");
        List<String> lines = Files.readAllLines(dir.resolve("edges.csv"));
        f.m = lines.size() - 1;
        f.src = new Integer[f.m]; f.tgt = new Integer[f.m]; f.w = new double[f.m];
        for (int i = 0; i < f.m; i++) {
            String[] p = lines.get(i + 1).split(",");
            f.src[i] = node(Integer.parseInt(p[0])); f.tgt[i] = node(Integer.parseInt(p[1]));
            f.w[i] = f.weighted ? Double.parseDouble(p[2]) : 1.0;
        }
        return f;
    }
    static String find(String s, String re) {
        Matcher m = Pattern.compile(re).matcher(s); m.find(); return m.group(1);
    }

    // Pseudograph (loops and parallel edges allowed); weights are 1 unless useW.
    static Graph<Integer, DefaultWeightedEdge> build(Fx f, boolean useW) {
        Graph<Integer, DefaultWeightedEdge> g = f.directed
            ? new DirectedWeightedPseudograph<>(DefaultWeightedEdge.class)
            : new WeightedPseudograph<>(DefaultWeightedEdge.class);
        for (int v = 0; v < f.n; v++) g.addVertex(node(v));
        for (int i = 0; i < f.m; i++) {
            DefaultWeightedEdge e = g.addEdge(f.src[i], f.tgt[i]);
            g.setEdgeWeight(e, useW ? f.w[i] : 1.0);
        }
        return g;
    }

    // Non-numbers stay out of band (reference format 2, runner/cells.py): NaN as nan, infinities as inf / -inf.
    static double mark(double x) { return x; }

    static String fmt(double x) {
        return Double.isNaN(x) ? "nan" : x == Double.POSITIVE_INFINITY ? "inf" : x == Double.NEGATIVE_INFINITY ? "-inf" : Double.toString(x);
    }

    // With a third argument "objects" the driver also writes, beside a property entry's checks, the
    // objects they were computed from (<entry>.object.csv: runner/tests/object_cases.py reads them).
    static boolean objects = false;

    static void put(Fx f, String variant, List<?> rows) throws IOException {
        Path d = out.resolve(f.name); Files.createDirectories(d);
        try (PrintWriter pw = new PrintWriter(d.resolve(variant + ".csv").toFile())) {
            pw.print("value\n");
            for (Object r : rows) {
                if (r instanceof double[]) {
                    StringBuilder sb = new StringBuilder();
                    for (double x : (double[]) r) { if (sb.length() > 0) sb.append(' '); sb.append(fmt(x)); }
                    pw.print(sb + "\n");
                } else if (r instanceof String) pw.print(r + "\n");      // NA: no value
                else pw.print(fmt(((Number) r).doubleValue()) + "\n");
            }
        }
    }

    static List<Double> scores(VertexScoringAlgorithm<Integer, Double> a, int n, double nanMark) {
        List<Double> r = new ArrayList<>();
        Map<Integer, Double> s = a.getScores();
        for (int v = 0; v < n; v++) {
            double x = s.get(v);
            r.add(x);
        }
        return r;
    }

    interface Job { void run() throws Exception; }
    static void tryRun(Fx f, String variant, Job j) {
        try { j.run(); }
        catch (Throwable t) {
            errors.println(f.name + "\t" + variant + "\t" + t.getClass().getSimpleName() + ": "
                + String.valueOf(t.getMessage()).replace('\n', ' '));
        }
    }

    public static void main(String[] a) throws Exception {
        Path fixtures = Paths.get(a[0]); out = Paths.get(a[1]); Files.createDirectories(out);
        objects = a.length > 2 && a[2].equals("objects");
        errors = new PrintWriter(out.resolve("ERRORS.tsv").toFile());
        errors.println("fixture\tvariant\terror");
        List<Path> dirs = new ArrayList<>();
        try (DirectoryStream<Path> ds = Files.newDirectoryStream(fixtures)) {
            for (Path p : ds) if (Files.exists(p.resolve("meta.json"))) dirs.add(p);
        }
        Collections.sort(dirs);
        for (Path d : dirs) {
            Fx f = load(d);
            Graph<Integer, DefaultWeightedEdge> g = build(f, false);
            Graph<Integer, DefaultWeightedEdge> gw = f.weighted ? build(f, true) : null;
            int n = f.n;
            tryRun(f, "betweenness", () -> put(f, "betweenness", scores(new BetweennessCentrality<>(g, false), n, NAN)));
            tryRun(f, "betweenness_normalized", () -> put(f, "betweenness_normalized", scores(new BetweennessCentrality<>(g, true), n, NAN)));
            if (gw != null) tryRun(f, "betweenness_weighted", () -> put(f, "betweenness_weighted", scores(new BetweennessCentrality<>(gw, false), n, NAN)));
            tryRun(f, "closeness", () -> put(f, "closeness", scores(new ClosenessCentrality<>(g, false, false), n, -1)));
            tryRun(f, "closeness_normalized", () -> put(f, "closeness_normalized", scores(new ClosenessCentrality<>(g, false, true), n, -1)));
            if (f.directed) tryRun(f, "closeness_in", () -> put(f, "closeness_in", scores(new ClosenessCentrality<>(g, true, true), n, -1)));
            if (gw != null) tryRun(f, "closeness_weighted", () -> put(f, "closeness_weighted", scores(new ClosenessCentrality<>(gw, false, true), n, -1)));
            tryRun(f, "harmonic", () -> put(f, "harmonic", scores(new HarmonicCentrality<>(g, false, false), n, -1)));
            if (f.directed) tryRun(f, "harmonic_in", () -> put(f, "harmonic_in", scores(new HarmonicCentrality<>(g, true, false), n, -1)));
            tryRun(f, "pagerank_networkx", () -> put(f, "pagerank_networkx", scores(new PageRank<>(g, 0.85, 10000, 1e-14), n, NAN)));
            if (gw != null) tryRun(f, "pagerank_weighted", () -> put(f, "pagerank_weighted", scores(new PageRank<>(gw, 0.85, 10000, 1e-14), n, NAN)));
            tryRun(f, "clustering_zero", () -> put(f, "clustering_zero", scores(new ClusteringCoefficient<>(g), n, NAN)));
            tryRun(f, "average_clustering_zero", () -> put(f, "average_clustering_zero",
                List.of(mark(new ClusteringCoefficient<>(g).getAverageClusteringCoefficient()))));
            tryRun(f, "transitivity", () -> put(f, "transitivity",
                List.of(mark(new ClusteringCoefficient<>(g).getGlobalClusteringCoefficient()))));
            tryRun(f, "coreness_all", () -> {
                Map<Integer, Integer> c = new Coreness<>(g).getScores();
                List<Double> r = new ArrayList<>();
                for (int v = 0; v < n; v++) r.add((double) c.get(v));
                put(f, "coreness_all", r);
            });
            tryRun(f, "max_cliques", () -> {
                // A graph of n nodes and degeneracy d has up to (n - d) 3^(d / 3) maximal cliques (Eppstein,
                // Loeffler and Strash 2010): beyond d = 60 (a random graph of 190 nodes and density 0.8 has
                // 145; no golden is above 28) the list is not asked for.
                if (!f.directed && n > 0 && Collections.max(new Coreness<>(g).getScores().values()) > 60)
                    throw new IllegalArgumentException("not enumerated: degeneracy above 60");
                List<double[]> rows = new ArrayList<>();
                for (Set<Integer> c : (Iterable<Set<Integer>>) () -> new BronKerboschCliqueFinder<>(g).iterator()) {
                    double[] r = c.stream().sorted().mapToDouble(Integer::doubleValue).toArray();
                    rows.add(r);
                }
                put(f, "max_cliques", rows);
                int best = 0; for (double[] r : rows) best = Math.max(best, r.length);
                put(f, "clique_number", List.of((double) best));
            });
            tryRun(f, "distances", () -> {
                DijkstraShortestPath<Integer, DefaultWeightedEdge> sp = new DijkstraShortestPath<>(g);
                put(f, "distances", matrix(sp, n));
            });
            if (gw != null) tryRun(f, "distances_weighted", () ->
                put(f, "distances_weighted", matrix(new DijkstraShortestPath<>(gw), n)));
            tryRun(f, "diameter", () -> {
                GraphMeasurer<Integer, DefaultWeightedEdge> gm = new GraphMeasurer<>(g);
                double dmt = gm.getDiameter();
                put(f, "diameter", List.of(dmt));
                double rad = gm.getRadius();
                put(f, "radius", List.of(rad));
                Map<Integer, Double> ecc = gm.getVertexEccentricityMap();
                List<Double> r = new ArrayList<>();
                for (int v = 0; v < n; v++) r.add(ecc.get(v));
                put(f, "eccentricity", r);
                if (f.directed) put(f, "eccentricity_out", r);
            });
            if (!f.directed) {
                tryRun(f, "tree_mst_weight", () -> put(f, "tree_mst_weight",
                    List.of(new KruskalMinimumSpanningTree<>(g).getSpanningTree().getWeight())));
                if (gw != null) tryRun(f, "tree_mst_weight_weighted", () -> put(f, "tree_mst_weight_weighted",
                    List.of(new KruskalMinimumSpanningTree<>(gw).getSpanningTree().getWeight())));
            } else {
                tryRun(f, "conn_strong_partition", () -> {
                    List<Set<Integer>> comps = new KosarajuStrongConnectivityInspector<>(g).stronglyConnectedSets();
                    double[] id = new double[n];
                    for (int c = 0; c < comps.size(); c++) for (int v : comps.get(c)) id[v] = c;
                    List<Double> r = new ArrayList<>(); for (double x : id) r.add(x);
                    put(f, "conn_strong_partition", r);
                });
            }
            matchingAndTours(f);
        }
        errors.close();
    }

    // Weighted matchings of the input edges (loops and weights of zero or less
    // left out, parallel edges kept so each match names its input position) and
    // the exact tour of the shortest-path closure.
    static void matchingAndTours(Fx f) {
        Graph<Integer, DefaultWeightedEdge> pg = new WeightedPseudograph<>(DefaultWeightedEdge.class);
        for (int v = 0; v < f.n; v++) pg.addVertex(node(v));
        Map<DefaultWeightedEdge, Integer> pos = new HashMap<>();
        for (int i = 0; i < f.m; i++) {
            if (f.src[i].equals(f.tgt[i]) || !(f.w[i] > 0)) continue;
            DefaultWeightedEdge e = pg.addEdge(f.src[i], f.tgt[i]);
            pg.setEdgeWeight(e, f.w[i]);
            pos.put(e, i);
        }
        tryRun(f, "gt_match_greedy", () -> {
            List<Double> r = new ArrayList<>();
            for (DefaultWeightedEdge e : new GreedyWeightedMatching<>(pg, false).getMatching().getEdges())
                r.add((double) pos.get(e));
            Collections.sort(r);
            put(f, "gt_match_greedy", r);
        });
        tryRun(f, "gt_match_valid", () -> {
            Set<DefaultWeightedEdge> greedy = new GreedyWeightedMatching<>(pg, false).getMatching().getEdges();
            Set<DefaultWeightedEdge> growing = new PathGrowingWeightedMatching<>(pg, false).getMatching().getEdges();
            Set<Integer> ends = new HashSet<>();
            boolean maximal = true;
            for (DefaultWeightedEdge e : greedy) { ends.add(pg.getEdgeSource(e)); ends.add(pg.getEdgeTarget(e)); }
            for (DefaultWeightedEdge e : pg.edgeSet())
                if (!ends.contains(pg.getEdgeSource(e)) && !ends.contains(pg.getEdgeTarget(e))) maximal = false;
            if (objects) {
                List<Double> o = new ArrayList<>();
                for (Set<DefaultWeightedEdge> s : List.of(greedy, growing)) {
                    List<Double> at = new ArrayList<>();
                    for (DefaultWeightedEdge e : s) at.add((double) pos.get(e));
                    Collections.sort(at);
                    o.add((double) at.size()); o.addAll(at);
                }
                put(f, "gt_match_valid.object", o);
            }
            put(f, "gt_match_valid", List.of(disjoint(pg, greedy) ? 1.0 : 0.0, maximal ? 1.0 : 0.0,
                disjoint(pg, growing) ? 1.0 : 0.0));
        });
        // The weight of a heaviest matching of the simple graph, directions ignored
        // and parallel edges keeping their largest weight: the reference of the
        // approximate matchings' bounds (once per method, two methods).
        for (String v : new String[] {"gt_match_half_bound", "gt_match_upper_bound"})
            tryRun(f, v, () -> {
                Graph<Integer, DefaultWeightedEdge> g = merged(f, true);
                double total = 0;
                for (DefaultWeightedEdge e : new KolmogorovWeightedMatching<>(g, ObjectiveSense.MAXIMIZE).getMatching().getEdges())
                    total += g.getEdgeWeight(e);
                put(f, v, List.of(total, total));
            });
        if (!f.directed) optimalMatchings(f);
        if (f.directed || f.n > 18) return;   // the exact search stops at 18 nodes, as for the definition
        Graph<Integer, DefaultWeightedEdge> sw = new SimpleWeightedGraph<>(DefaultWeightedEdge.class);
        for (int v = 0; v < f.n; v++) sw.addVertex(node(v));
        for (int i = 0; i < f.m; i++) {     // the lightest of parallel edges: the closure's distance
            if (f.src[i].equals(f.tgt[i])) continue;
            DefaultWeightedEdge have = sw.getEdge(f.src[i], f.tgt[i]);
            if (have == null) sw.setEdgeWeight(sw.addEdge(f.src[i], f.tgt[i]), f.w[i]);
            else sw.setEdgeWeight(have, Math.min(sw.getEdgeWeight(have), f.w[i]));
        }
        if (f.n < 3) return;    // a tour is a cycle: the manifest declares one and two nodes undefined
        tryRun(f, "gt_tsp_exact_length", () -> {
            FloydWarshallShortestPaths<Integer, DefaultWeightedEdge> fw = new FloydWarshallShortestPaths<>(sw);
            Graph<Integer, DefaultWeightedEdge> cg = new SimpleWeightedGraph<>(DefaultWeightedEdge.class);
            for (int v = 0; v < f.n; v++) cg.addVertex(node(v));
            for (int u = 0; u < f.n; u++)
                for (int v = u + 1; v < f.n; v++)      // no edge between nodes that no path joins
                    if (!Double.isInfinite(fw.getPathWeight(node(u), node(v)))) cg.setEdgeWeight(cg.addEdge(node(u), node(v)), fw.getPathWeight(node(u), node(v)));
            GraphPath<Integer, DefaultWeightedEdge> tour = new HeldKarpTSP<Integer, DefaultWeightedEdge>().getTour(cg);
            if (tour == null) {     // JGraphT's own answer: the graph has no tour
                for (String v : new String[] {"gt_tsp_exact_length", "gt_tsp_exact_valid", "gt_tsp_heuristics_bound",
                                              "gt_tsp_christofides_ratio"}) put(f, v, List.of("NA"));
                return;
            }
            put(f, "gt_tsp_exact_length", List.of(tour.getWeight()));
            // the optimum as the reference of the heuristics' bounds: no tour is
            // shorter (five heuristics), and Christofides' is at most 3/2 of it
            double opt = tour.getWeight();
            put(f, "gt_tsp_heuristics_bound", List.of(opt, opt, opt, opt, opt));
            put(f, "gt_tsp_christofides_ratio", List.of(1.5 * opt));
            List<Integer> vs = tour.getVertexList();
            double sum = 0;
            for (int i = 0; i + 1 < vs.size(); i++) sum += cg.getEdgeWeight(cg.getEdge(vs.get(i), vs.get(i + 1)));
            boolean ok = vs.size() == f.n + 1 && vs.get(0) == 0 && vs.get(f.n) == 0
                && new HashSet<>(vs).size() == f.n && Math.abs(sum - tour.getWeight()) <= 1e-9 * Math.max(1, sum);
            put(f, "gt_tsp_exact_valid", List.of(ok ? 1.0 : 0.0));
            if (objects) {
                List<Double> o = new ArrayList<>(List.of(tour.getWeight()));
                for (int v : vs) o.add((double) v);
                put(f, "gt_tsp_exact_valid.object", o);
            }
        });
    }

    // Maximum matchings of the simple undirected graph without loops; parallel
    // edges keep their largest weight (their smallest for the minimum).
    static Graph<Integer, DefaultWeightedEdge> merged(Fx f, boolean keepMax) {
        Graph<Integer, DefaultWeightedEdge> g = suppliedGraph(f.n);
        for (int v = 0; v < f.n; v++) g.addVertex(node(v));
        for (int i = 0; i < f.m; i++) {
            if (f.src[i].equals(f.tgt[i])) continue;
            DefaultWeightedEdge e = g.getEdge(f.src[i], f.tgt[i]);
            if (e == null) g.setEdgeWeight(g.addEdge(f.src[i], f.tgt[i]), f.w[i]);
            else g.setEdgeWeight(e, keepMax ? Math.max(g.getEdgeWeight(e), f.w[i]) : Math.min(g.getEdgeWeight(e), f.w[i]));
        }
        return g;
    }

    // Kolmogorov's matching adds vertices of its own: they are numbered from n.
    static Graph<Integer, DefaultWeightedEdge> suppliedGraph(int n) {
        return new SimpleWeightedGraph<>(org.jgrapht.util.SupplierUtil.createIntegerSupplier(n),
            org.jgrapht.util.SupplierUtil.createDefaultWeightedEdgeSupplier());
    }

    // The matching's weight under g and 1 if no two of its edges share an end.
    static double[] summary(Graph<Integer, DefaultWeightedEdge> g, Set<DefaultWeightedEdge> m, double size) {
        double total = 0;
        for (DefaultWeightedEdge e : m) total += g.getEdgeWeight(e);
        return new double[] {size, total, disjoint(g, m) ? 1 : 0};
    }

    // A copy of g whose weights are base + sign * w: with base above the total
    // weight, a heaviest matching of the copy is a largest matching of g that is
    // the heaviest (sign 1) or the lightest (sign -1) among the largest.
    static Graph<Integer, DefaultWeightedEdge> shifted(Graph<Integer, DefaultWeightedEdge> g, double sign,
                                                     Map<DefaultWeightedEdge, DefaultWeightedEdge> back) {
        double total = 0;
        for (DefaultWeightedEdge e : g.edgeSet()) total += Math.abs(g.getEdgeWeight(e));
        Graph<Integer, DefaultWeightedEdge> h = suppliedGraph(g.vertexSet().size());
        for (Integer v : g.vertexSet()) h.addVertex(v);
        for (DefaultWeightedEdge e : g.edgeSet()) {
            DefaultWeightedEdge c = h.addEdge(g.getEdgeSource(e), g.getEdgeTarget(e));
            h.setEdgeWeight(c, total + 1 + sign * g.getEdgeWeight(e));
            back.put(c, e);
        }
        return h;
    }

    static void optimalMatchings(Fx f) {
        Graph<Integer, DefaultWeightedEdge> gmax = merged(f, true);
        tryRun(f, "matching_max", () -> {
            Set<DefaultWeightedEdge> m = new SparseEdmondsMaximumCardinalityMatching<>(gmax).getMatching().getEdges();
            put(f, "matching_max", List.of(new double[] {m.size(), m.size(), disjoint(gmax, m) ? 1 : 0}));
        });
        if (!f.weighted) return;
        tryRun(f, "matching_max_weight", () -> {
            Set<DefaultWeightedEdge> m = new KolmogorovWeightedMatching<>(gmax, ObjectiveSense.MAXIMIZE).getMatching().getEdges();
            put(f, "matching_max_weight", List.of(summary(gmax, m, -1)));
        });
        for (String v : new String[] {"matching_max_weight_card", "matching_min_weight"}) {
            boolean heavy = v.equals("matching_max_weight_card");
            Graph<Integer, DefaultWeightedEdge> g = heavy ? gmax : merged(f, false);
            tryRun(f, v, () -> {
                Map<DefaultWeightedEdge, DefaultWeightedEdge> back = new HashMap<>();
                Graph<Integer, DefaultWeightedEdge> h = shifted(g, heavy ? 1 : -1, back);
                Set<DefaultWeightedEdge> m = new HashSet<>();
                for (DefaultWeightedEdge e : new KolmogorovWeightedMatching<>(h, ObjectiveSense.MAXIMIZE).getMatching().getEdges())
                    m.add(back.get(e));
                put(f, v, List.of(summary(g, m, m.size())));
            });
        }
    }

    static boolean disjoint(Graph<Integer, DefaultWeightedEdge> g, Set<DefaultWeightedEdge> m) {
        Set<Integer> seen = new HashSet<>();
        for (DefaultWeightedEdge e : m) {
            int a = g.getEdgeSource(e), b = g.getEdgeTarget(e);
            if (a == b || !seen.add(a) || !seen.add(b)) return false;
        }
        return true;
    }

    static List<double[]> matrix(DijkstraShortestPath<Integer, DefaultWeightedEdge> sp, int n) {
        List<double[]> rows = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            double[] r = new double[n];
            for (int j = 0; j < n; j++) {
                double x = i == j ? 0.0 : sp.getPathWeight(node(i), node(j));
                r[j] = x;
            }
            rows.add(r);
        }
        return rows;
    }
}
