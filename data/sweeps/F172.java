// env: jgrapht
// The global clustering coefficient of JGraphT on random multigraphs, before and after nodes without edges are added.
// Where two joined nodes have equally many edges, the value on the larger graph can change from one run to the next: it goes
// with the identity hashes of the node objects. So the count takes graphs without such nodes, and the last lines show the others.
import java.util.*;
import org.jgrapht.alg.scoring.ClusteringCoefficient;
import org.jgrapht.graph.*;

public class Sweep {
    static double of(int n, List<int[]> edges) {
        return made(n, edges).getGlobalClusteringCoefficient();
    }

    static ClusteringCoefficient<Integer, DefaultEdge> made(int n, List<int[]> edges) {
        Pseudograph<Integer, DefaultEdge> g = new Pseudograph<>(DefaultEdge.class);
        Integer[] node = new Integer[n];
        for (int v = 0; v < n; v++) { node[v] = 1000 + v; g.addVertex(node[v]); }       // new objects each time
        for (int[] e : edges) g.addEdge(node[e[0]], node[e[1]]);
        return new ClusteringCoefficient<>(g);
    }

    // 3 T over the pairs of edges that meet: a triangle once per choice of its parallel edges, but where its node of least
    // degree has fewer than floor(sqrt(n)) edges, the edges opposite that node count once
    static double rule(int n, List<int[]> edges) {
        int[][] m = new int[n][n];
        int[] degree = new int[n];
        for (int[] e : edges) { m[e[0]][e[1]]++; m[e[1]][e[0]]++; degree[e[0]]++; degree[e[1]]++; }
        long triangles = 0, pairs = 0;
        for (int d : degree) pairs += (long) d * (d - 1) / 2;
        for (int a = 0; a < n; a++) for (int b = 0; b < a; b++) for (int c = 0; c < b; c++) {
            int least = degree[a] < degree[b] ? (degree[a] < degree[c] ? a : c) : (degree[b] < degree[c] ? b : c);
            int all = m[a][b] * m[b][c] * m[a][c], opposite = least == a ? m[b][c] : least == b ? m[a][c] : m[a][b];
            if (all > 0) triangles += degree[least] < (int) Math.sqrt(n) ? all / opposite : all;
        }
        return 3.0 * triangles / pairs;
    }

    static boolean same(double x, double y) {
        return Double.isNaN(x) ? Double.isNaN(y) : Math.abs(x - y) <= 1e-9;
    }

    static List<int[]> draw(Random r, int n, int most) {
        List<int[]> edges = new ArrayList<>();
        for (int a = 0; a < n; a++) for (int b = 0; b < a; b++) if (r.nextDouble() < 0.5)
            for (int t = 1 + r.nextInt(most); t > 0; t--) edges.add(new int[] {a, b});
        return edges;
    }

    static boolean tied(int n, List<int[]> edges) {
        int[] degree = new int[n];
        for (int[] e : edges) { degree[e[0]]++; degree[e[1]]++; }
        return edges.stream().anyMatch(e -> degree[e[0]] == degree[e[1]]);
    }

    public static void main(String[] args) {
        for (int most = 1; most <= 3; most += 2) {
            Random r = new Random(172);
            int changed = 0, ruled = 0;
            for (int k = 0; k < 2000; ) {
                int n = 4 + r.nextInt(6);
                List<int[]> edges = draw(r, n, most);
                if (most > 1 && tied(n, edges)) continue;
                double x = of(n, edges), y = of(n + 60, edges);
                if (!same(x, y)) changed++;
                if (same(x, rule(n, edges)) && same(y, rule(n + 60, edges))) ruled++;
                k++;
            }
            System.out.println("2000 random graphs of 4 to 9 nodes with " + (most == 1 ? "no parallel edges" : "up to three parallel edges, no two joined nodes with equally many")
                + ": another value once 60 nodes without edges are added on " + changed + "; both values as the rule gives them on " + ruled);
        }
        // nodes 0, 2 and 4 have six edges each and are joined
        List<int[]> edges = List.of(new int[] {1, 0}, new int[] {2, 0}, new int[] {2, 0}, new int[] {2, 1}, new int[] {3, 1},
            new int[] {4, 0}, new int[] {4, 0}, new int[] {4, 0}, new int[] {4, 2}, new int[] {4, 2}, new int[] {4, 2});
        for (int more : new int[] {0, 60}) {
            Set<Double> values = new TreeSet<>();
            for (int k = 0; k < 1000; k++) values.add(of(5 + more, edges));
            System.out.println("one graph of 5 nodes built 1000 times, " + more + " nodes without edges added: values " + values);
        }
        Random r = new Random(5);
        int global = 0, others = 0;
        for (int k = 0; k < 1000; k++) {
            int n = 4 + r.nextInt(6);
            List<int[]> graph = draw(r, n, 3);
            for (int v = 0; v < n; v++) if (r.nextDouble() < 0.3) graph.add(new int[] {v, v});
            Set<Double> values = new HashSet<>();
            Set<List<Double>> scores = new HashSet<>();
            for (int again = 0; again < 30; again++) {
                var c = made(n + 60, graph);
                values.add(c.getGlobalClusteringCoefficient());
                List<Double> all = new ArrayList<>(List.of(c.getAverageClusteringCoefficient()));
                for (int v = 0; v < n; v++) all.add(c.getVertexScore(1000 + v));
                scores.add(all);
            }
            if (values.size() > 1) global++;
            if (scores.size() > 1) others++;
        }
        System.out.println("1000 random graphs with loops and parallel edges, each built 30 times: more than one global value on some: " + (global > 0)
            + "; another score of a node or another average on " + others);
    }
}
