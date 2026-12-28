// env: jgrapht
// PageRank of JGraphT on random undirected graphs with self-loops, where every edge has a positive weight (weight 0 is F202):
// a score is NaN where the first node has no edge and some node has a loop, at the nodes with a loop.
import java.util.*;
import org.jgrapht.Graph;
import org.jgrapht.alg.scoring.PageRank;
import org.jgrapht.graph.*;

public class Sweep {
    public static void main(String[] args) {
        Random r = new Random(203);
        int first = 0, firstLoops = 0, other = 0, otherNaN = 0;
        for (int k = 0; k < 6000; k++) {
            int n = 2 + r.nextInt(8);
            Graph<Integer, DefaultWeightedEdge> g = new WeightedPseudograph<>(DefaultWeightedEdge.class);
            boolean[] loop = new boolean[n];
            boolean any = false;
            for (int v = 0; v < n; v++) g.addVertex(v);
            for (int a = 0; a < n; a++) for (int b = a; b < n; b++) if (r.nextDouble() < 1.5 / n) {
                g.setEdgeWeight(g.addEdge(a, b), 1 + r.nextInt(2));
                if (a == b) { loop[a] = true; any = true; }
            }
            PageRank<Integer, DefaultWeightedEdge> p = new PageRank<>(g, 0.85, 1000, 1e-12);
            boolean nan = false, same = true;
            for (int v = 0; v < n; v++) {
                boolean x = Double.isNaN(p.getVertexScore(v));
                nan |= x;
                same &= x == loop[v];
            }
            if (any && g.degreeOf(0) == 0) { first++; if (same) firstLoops++; }
            else { other++; if (nan) otherNaN++; }
        }
        System.out.println("random undirected graphs of 2 to 9 nodes: " + (first + other));
        System.out.println("the first node has no edge and another has a loop: " + first + ", NaN at the nodes with a loop and nowhere else on " + firstLoops);
        System.out.println("the others: " + other + ", a NaN on " + otherNaN);
    }
}
