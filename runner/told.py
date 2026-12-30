"""What an answer may depend on, and whether the candidate is told it.

A candidate is handed a network (its file, n, directed, weighted, the modes of a two-mode network) and a call (the
entry, what its own entries.toml says, the comparison mode). It is never told which network of the catalogue it holds.
So nothing that an entry's `params` say by the name of a network may decide an answer, unless the runner says it of
the network at hand:

    a table by network     params.nodes = {gnp_dir_dense: [...], real_weights_dir: [...]}: the value of the network
                           at hand goes into the call as settings.given.nodes (`given`), and the entry is asked on no
                           network the table does not name
    a list of networks     params.skip, params.fixtures (WHERE_ASKED): where the references were run. The candidate
                           needs none of it, because a cell that the list leaves out has no source and is not asked
                           (verify.build, `silent`); a cell it leaves out that is asked all the same is a problem here
    a word                 a value that happens to be the name of a network too (WORDS)

`problems` holds the manifest to this: a name of a network anywhere else in an entry's params is refused.
"""

# a list of networks in `params`: True where the listed ones are the only ones the references were run on, False
# where they are the ones left out
WHERE_ASKED = {"fixtures": True, "skip": False}
# (entry, parameter): a word of the measure that is also the name of a network
WORDS = {("construct_empty", "shape"), ("temporal_burstiness_pairs", "scope")}


def tables(params, names):
    """The parameters of `params` that are tables by network: a mapping whose every key is the name of a network."""
    return sorted(k for k, v in (params or {}).items() if isinstance(v, dict) and v and set(v) <= set(names))


def given(params, gid, names):
    """{parameter: its value on network `gid`} of the tables by network: what the call says of the network at hand.
    A table that does not name the network gives nothing (such a cell is not asked: `problems`)."""
    return {k: params[k][gid] for k in tables(params, names) if gid in params[k]}


def _names_in(value, names):
    if isinstance(value, dict):
        return any(k in names for k in value) or any(_names_in(v, names) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_names_in(v, names) for v in value)
    return isinstance(value, str) and value in names


def naming(manifest, names):
    """{entry: {parameter: "table" | "list" | "word" | "unknown"}} for every parameter that holds the name of a network."""
    out = {}
    for _area, key, spec in manifest:
        params = spec.get("params") or {}
        by_net = tables(params, names)
        for p, v in params.items():
            if not _names_in(v, names):
                continue
            kind = ("table" if p in by_net and not any(_names_in(x, names) for x in v.values()) else
                    "list" if p in WHERE_ASKED and isinstance(v, list) and set(v) <= set(names) else
                    "word" if (key, p) in WORDS and isinstance(v, str) else "unknown")
            out.setdefault(key, {})[p] = kind
    return out


def problems(manifest, names, asked, sent):
    """What the manifest says by the name of a network and the candidate is not told. `asked` is the set of cells
    (network, entry) that a candidate with every entry is asked, `sent` {(network, entry): settings.given} of them."""
    out = []
    specs = {key: spec for _area, key, spec in manifest}
    for key, found in sorted(naming(manifest, names).items()):
        params = specs[key].get("params") or {}
        for p, kind in sorted(found.items()):
            cells = sorted(g for g, k in asked if k == key)
            if kind == "unknown":
                out.append(f"{key}: params.{p} names a network, and is neither a table by network, a list of where the "
                           "entry is asked (runner/told.py WHERE_ASKED) nor a word (WORDS): no candidate is told which network it holds")
            elif kind == "table":
                for g in cells:
                    if g not in params[p]:
                        out.append(f"{key}: asked on {g}, of which params.{p} says nothing")
                    elif (sent.get((g, key)) or {}).get(p) != params[p][g]:
                        out.append(f"{key} on {g}: the call does not give params.{p} of that network (settings.given)")
            elif kind == "list":
                only = WHERE_ASKED[p]
                for g in cells:
                    if (g in params[p]) != only:
                        out.append(f"{key}: asked on {g}, which params.{p} leaves out: an answer there needs what only the "
                                   "list says, and no candidate is told which network it holds")
    return out
