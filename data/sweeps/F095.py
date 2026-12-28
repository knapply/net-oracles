# env: main
"""current_flow_betweenness_centrality_subset with normalized=True against the definition with the correction of the finding."""
import random

import networkx as nx
import numpy as np

rng = random.Random(95)
graphs = rule_off = wrong = 0
while graphs < 200:
    n = rng.randint(3, 9)
    G = nx.gnp_random_graph(n, 0.5, seed=rng.randrange(10 ** 6))
    if not nx.is_connected(G):
        continue
    graphs += 1
    S, T = (rng.sample(range(n), rng.randint(1, n - 1)) for _ in "st")
    C = np.linalg.pinv(nx.laplacian_matrix(G).toarray().astype(float))
    through, inner = np.zeros(n), np.zeros(n)
    for s in S:
        for t in T:
            if s != t:
                p = C[:, s] - C[:, t]
                flow = np.array([sum(abs(p[v] - p[u]) for u in G[v]) / 2 for v in range(n)])
                through += flow                       # half of the unit that starts or ends there is in it, at s and t
                flow[[s, t]] = 0
                inner += flow
    scale = 1 / ((n - 1) * (n - 2))
    rule, right = through * scale - 1 / (n - 2), inner * scale
    got = nx.current_flow_betweenness_centrality_subset(G, S, T, normalized=True)
    got = np.array([got[v] for v in range(n)])
    rule_off += np.abs(got - rule).max() > 1e-9
    wrong += np.abs(got - right).max() > 1e-9
print(f"connected random graphs of 3 to 9 nodes, each with random sources and targets: {graphs}")
print(f"values other than the definition's: {wrong}")
print(f"values other than the rule's: {rule_off}")
