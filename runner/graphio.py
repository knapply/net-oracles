"""Canonical graph files and the load proof.

The canonical file is the catalog's edge list: edges sorted, each as two
little-endian u32 (undirected edges stored with the smaller endpoint first),
followed by an f64 weight when the graph is weighted. The catalog's sha256 is
the digest of the file bytes. The node count travels in the catalog row (and
in the `load` request), so isolated nodes need no encoding.
"""
import hashlib
import struct


def _norm(edges, directed, weighted):
    out = []
    for e in edges:
        u, v = int(e[0]), int(e[1])
        if not directed and u > v:
            u, v = v, u
        out.append((u, v, float(e[2])) if weighted else (u, v))
    out.sort()
    return out


def write_canonical(path, edges, directed=False, weighted=False):
    """Write the canonical file and return its sha256 hex digest."""
    fmt = "<IId" if weighted else "<II"
    data = b"".join(struct.pack(fmt, *e) for e in _norm(edges, directed, weighted))
    with open(path, "wb") as f:
        f.write(data)
    return hashlib.sha256(data).hexdigest()


def read_canonical(path, directed=False, weighted=False):
    fmt = "<IId" if weighted else "<II"
    size = struct.calcsize(fmt)
    with open(path, "rb") as f:
        data = f.read()
    if len(data) % size:
        raise ValueError(f"{path}: size {len(data)} is not a multiple of {size}")
    return [struct.unpack_from(fmt, data, i) for i in range(0, len(data), size)]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def degree_sequence(n, edges, directed=False):
    """Degrees by node: loops count 2 when undirected; in + out when directed."""
    deg = [0] * n
    for e in edges:
        deg[e[0]] += 1
        deg[e[1]] += 1
    return deg


def degree_digest(degrees):
    """sha256 of the ascending degree sequence, each degree as a little-endian u32: the one degree
    digest of the runner (the catalogs, every adapter and every load proof use it)."""
    return hashlib.sha256(b"".join(struct.pack("<I", int(d)) for d in sorted(degrees))).hexdigest()


def edge_digest(edges, directed=False, weighted=False):
    """Order-independent digest of the edge list the loaded graph holds: the edges as the canonical
    file writes them (an undirected edge with its smaller endpoint first; a directed one as given, so
    reversing it changes the digest; the weight as an f64 when weighted, so a dropped or changed
    weight does, with -0.0 taken as 0.0), sorted, with the flags in front, hashed. Which edges, their
    direction and their weights are all in it; the order they are listed in is not. Parallel edges
    count as often as they are held. For an unweighted undirected graph the byte string after the
    first line is the canonical file itself."""
    fmt = "<IId" if weighted else "<II"
    h = hashlib.sha256(f"edges 1\n{int(bool(directed))} {int(bool(weighted))}\n".encode())
    for e in _norm(((e[0], e[1], (e[2] + 0.0) if weighted else 0.0) for e in edges), directed, weighted):
        h.update(struct.pack(fmt, *e))
    return h.hexdigest()


def describe(n, edges, directed=False, weighted=False):
    return {"n": n, "m": len(edges), "degree_digest": degree_digest(degree_sequence(n, edges, directed)),
            "edge_digest": edge_digest(edges, directed, weighted)}
