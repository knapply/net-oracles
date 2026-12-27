# Open points for the next corpus release

Entries without an established value that a new network, a second program or a little work here could settle. They
change the corpus, so they wait for its next release. What each entry says of itself today stands in
`agreement/no_second_source.toml`.

| Entry | What is missing | What would settle it | Work |
|---|---|---|---|
| `ap_large_clique_size` | the greedy clique follows the order of a Python set wherever two degrees tie | networks in which no two nodes that compete have the same degree | small: two or three networks, and a definition by the published rule |
| `ap_clique_removal` | the recursion follows the same kind of order | networks in which every choice is forced | small, with the networks above |
| `label_prop_semisync` | several end states are right | networks with one end state, found by listing them all | small |
| `ergm_terms_operators`, `ergm_terms_tergm_undefined`, `ergm_terms_valued_only` | no network of the corpus carries what the terms need (inner terms, a series of networks, tie values as the response) | an argument set for each term, and one network with each kind of input | medium: one entry per group of terms, with definitions |
| `layout_stress_vs_kamada_kawai`, `layout_stress_vs_kamada_kawai_weighted` | the least stress of a layout is not known, only what one descent reaches | networks whose least stress is known exactly (a path, a complete network of three nodes), or a lower bound that is proved | medium |
| `gb_dedensify` | one program gives the network with its compressor nodes | a second program, or the published rule written here on networks without ties in degree | small |
| `bcapprox_mean`, `bcapprox_spread`, `clapprox_mean` | the bound is on the error of a sample, and is worked out here alone | the exact spread over every sample on small networks, by two programs | medium |
| `core_periphery_weighted`, `core_periphery_weighted_vs_cpnet` | the best core for tie values is searched for twice, both times here | a program written by others that lists every core | none known |
| `infomap_quality` | igraph's search gives an upper bound only | the least codelength (`harness/oracles/codelength_exact.py`) as the other side, once the flow igraph uses is stated | small |
| `infomap_partition` and its weighted form on `repeated_arc_dir` | Infomap searches there with another directed flow than the one the entry scores by, and stops at a partition that is longer by the entry's score | one stated flow for search and score, or an entry for each | small |
| `bmatching_greedy_half`, `bmatching_greedy_upper` | both programs' values rest on steps written here | a program of others that takes a capacity for each node and gives the weight itself | none known |

## Networks wanted

A new network needs reference outputs of every tool, so it waits for the next release of the corpus. Each line
names what the committed networks never show and what would show it.

- A connected, undirected, unweighted simple network with one loop, for `cx_cfb_subset_nx`: the entry's networks
  have no loop where all its sides answer, so what each side does with one is not compared.
- A network with exactly one asteroidal triple, for `st_asteroidal` (a spider with three legs of two edges, 7
  nodes): on the networks of today either there is none or several are right, and only a check of the answer's
  properties holds it.
- A planar network whose rotation at each node is forced up to reflection or free of choice (disjoint edges, a
  cycle), for `pl_embedding` and `st_embedding`: elsewhere several embeddings are right.
- A path of four nodes with a loop at either end (0-1, 1-2, 2-3, 0-0, 3-3), for `swap_connected`: NetworkX makes one
  edge of the two loops there, and on every network of today its reading `swap_connected_as_networkx` equals the
  definition. With it the pair leaves the open ones of `harness/inseparable.toml` (68 to 67).
