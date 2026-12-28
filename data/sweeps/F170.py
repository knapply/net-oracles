# env: networkit
"""How often GroupCloseness with a group of one returns a node that is not one of the most central."""
import random

import networkit as nk

nk.setNumberOfThreads(1)
rng = random.Random(170)
graphs = wrong = strict = 0
while graphs < 9000:
    n = rng.randint(4, 12)
    g = nk.Graph(n)
    for a in range(n):
        for b in range(a):
            if rng.random() < 2.5 / n:
                g.addEdge(a, b)
    sums = []
    for v in range(n):
        s = nk.distance.BFS(g, v)
        s.run()
        sums.append(sum(s.getDistances()))
    if max(sums) > n * n:                    # not connected
        continue
    graphs += 1
    c = nk.centrality.GroupCloseness(g, k=1)
    c.run()
    wrong += sums[c.groupMaxCloseness()[0]] != min(sums)
print(f"connected random graphs of 4 to 12 nodes: {graphs}")
print(f"the group of one node is not a node of least distance sum: {wrong}")
