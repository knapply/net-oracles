# env: networkit
"""NetworKit's exact weighted diameter against the largest distance summed in doubles and cut to a whole number."""
import random

import networkit as nk

nk.setNumberOfThreads(1)
rng = random.Random(140)
graphs = off = wrong = 0
while graphs < 1500:
    n = rng.randint(2, 7)
    g, arcs = nk.Graph(n, weighted=True), {}
    for a in range(n):
        for b in range(a):
            if rng.random() < 0.5:
                w = rng.randint(1, 99) / 10
                g.addEdge(a, b, w)
                arcs[a, b] = arcs[b, a] = w
    far = 0.0
    for s in range(n):
        dist, left = {s: 0.0}, set(range(n))
        while left & set(dist):
            v = min(left & set(dist), key=dist.get)
            left.remove(v)
            for (a, b), w in arcs.items():
                if a == v and b in left:
                    dist[b] = min(dist.get(b, float("inf")), dist[v] + w)
        if left:
            break
        far = max(far, *dist.values())
    if left:                                # not connected
        continue
    graphs += 1
    d = nk.distance.Diameter(g, algo=nk.distance.DiameterAlgo.EXACT)
    d.run()
    got = d.getDiameter()[0]
    off += got != int(far)
    wrong += abs(got - far) > 1e-9
print(f"connected random graphs of 2 to 7 nodes with lengths in tenths: {graphs}")
print(f"value other than the largest distance: {wrong}")
print(f"value other than the largest distance in doubles cut to a whole number: {off}")
