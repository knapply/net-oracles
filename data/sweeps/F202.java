// env: jgrapht
// PageRank of JGraphT on random graphs with weights 0, 1 and 2: where a score is NaN, and what the others are.
// Expected of the finding: NaN at the head of every arc of a node whose arcs all weigh 0, the score of the first step elsewhere.
import java.util.*;
import org.jgrapht.Graph;
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Sweep {
    public static void main(String[] args) {
        Random r = new Random(202);
        int with = 0, withNaN = 0, heads = 0, without = 0, withoutNaN = 0;
        for (int k = 0; k < 6000; k++) {
            int n = 2 + r.nextInt(8);
            Graph<Integer, DefaultWeightedEdge> g = new DirectedWeightedPseudograph<>(DefaultWeightedEdge.class);
            double[] total = new double[n];
            int[] count = new int[n];
            List<int[]> arcs = new ArrayList<>();
            for (int v = 0; v < n; v++) g.addVertex(v);
            for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) if (r.nextDouble() < 1.5 / n) {
                int w = r.nextInt(3);
                g.setEdgeWeight(g.addEdge(a, b), w);
                total[a] += w; count[a]++; arcs.add(new int[] {a, b});
            }
            boolean[] head = new boolean[n];
            boolean has = false;
            for (int[] e : arcs) if (total[e[0]] == 0) { head[e[1]] = true; has = true; }
            PageRank<Integer, DefaultWeightedEdge> p = new PageRank<>(g, 0.85, 1000, 1e-12);
            boolean nan = false, same = true;
            for (int v = 0; v < n; v++) {
                boolean x = Double.isNaN(p.getVertexScore(v));
                nan |= x;
                same &= x == head[v];
            }
            if (has) { with++; if (nan) withNaN++; if (same) heads++; }
            else { without++; if (nan) withoutNaN++; }
        }
        System.out.println("random weighted directed graphs of 2 to 9 nodes: " + (with + without));
        System.out.println("some node has arcs that all weigh 0: " + with + ", a NaN on " + withNaN + ", at the heads of such arcs and nowhere else on " + heads);
        System.out.println("no such node: " + without + ", a NaN on " + withoutNaN);
    }
}
