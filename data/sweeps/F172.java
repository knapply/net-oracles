// env: jgrapht
// The global clustering coefficient of JGraphT on random multigraphs, before and after nodes without edges are added.
import java.util.*;
import org.jgrapht.alg.scoring.ClusteringCoefficient;
import org.jgrapht.graph.*;

public class Sweep {
    static double of(int n, List<int[]> edges) {
        Pseudograph<Integer, DefaultEdge> g = new Pseudograph<>(DefaultEdge.class);
        Integer[] node = new Integer[n];
        for (int v = 0; v < n; v++) { node[v] = v; g.addVertex(node[v]); }
        for (int[] e : edges) g.addEdge(node[e[0]], node[e[1]]);
        return new ClusteringCoefficient<>(g).getGlobalClusteringCoefficient();
    }

    public static void main(String[] args) {
        for (int most = 1; most <= 3; most += 2) {
            Random r = new Random(172);
            int changed = 0;
            for (int k = 0; k < 2000; k++) {
                int n = 4 + r.nextInt(6);
                List<int[]> edges = new ArrayList<>();
                for (int a = 0; a < n; a++) for (int b = 0; b < a; b++) if (r.nextDouble() < 0.5)
                    for (int t = 1 + r.nextInt(most); t > 0; t--) edges.add(new int[] {a, b});
                double x = of(n, edges), y = of(n + 60, edges);
                if (Double.isNaN(x) != Double.isNaN(y) || Math.abs(x - y) > 1e-9) changed++;
            }
            System.out.println("2000 random graphs of 4 to 9 nodes with " + (most == 1 ? "no" : "up to three") + " parallel edges: another value once 60 nodes without edges are added on " + changed);
        }
    }
}
