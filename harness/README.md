# The manifest and the reference outputs

What the reference values are computed from. How to rebuild them is in `README.md` of the repository, how to have a library
judged by them in `runner/JUDGE_YOUR_LIBRARY.md`, and `keys.md` leads from the names of measures to the keys used here.

| path | holds |
|---|---|
| `manifest/AREA.yaml` | the entries: what is asked, of which networks, and who answers (below) |
| `fixtures/NAME/` | a network: `edges.csv` (`from,to` or `from,to,weight`, nodes from 0) and `meta.json` |
| `oracles/` | the programs that write the reference outputs, one for each tool and area |
| `golden/SOURCE/NETWORK/KEY.csv` | a reference output: `value` on the first line, then one line for each inner list, its numbers separated by spaces. `nan`, `inf`, `-inf` stand for themselves, `NA` for "no value" |
| `golden_beside.tsv` | the files under `golden/` that are no reference: a source's file on a network where its block in the manifest says that it holds no value (`undefined_on`, `undefined_when`, `only_on`, a `size_limit`). The scripts run such pairs of the older small networks all the same, and what a tool gives there answers another question or none. Nothing is judged against such a file; read the entry's block before taking a file for an answer (`python3 scripts/golden_audit.py beside` holds the list to the files) |
| `statements/AREA.toml` | what each entry computes and what it returns, in words that are enough to write the measure from: `computes`, `returns`, and `input` where the entry is asked of something made from the network. `None` there is the `NA` of a reference output and NaN its `nan`; "it is asked only where ..." and "has no answer" name the networks on which no source gives a value, and no library is held to one there. `python3 scripts/statements.py check` holds the texts to the manifest and the reference outputs |
| `sizes/`, `golden-sized/` | the same for larger networks (`sizes/README.md`) |
| `provenance/` | which run wrote each reference output |

## An entry

`manifest/core.yaml` is the example to read. The key of an entry is its name everywhere: the file of its reference outputs, the
line of a candidate's `entries.toml`. A key stands in one file. `python3 check_manifest.py`, from this directory, checks all that
follows, and its comments say more of the rarer keys.

| key | meaning |
|---|---|
| `params` | what is computed: `fn`, the function, and its options |
| `applies_to` | `any`, `directed` or `undirected`: the networks it is asked on |
| `requires_weights` | true: only on networks with weights |
| `compare` | how two answers are compared (next table); `values` if absent |
| `tolerance` | `{rel, abs}`: how far two numbers may lie apart; 0 and 0 is equality |
| `oracles` | the sources and what each does (below) |
| `non_numbers` | which of `nan`, `inf`, `-inf`, `NA` a reference may hold |
| `note` | words for the reader |
| `object` | the answer is an object that is tested and not compared: `check`, the test in `runner/objects.py`; `lines`, how it is written down; `proves`, what the test does show, where it cannot show the method |
| `other_side` | on a one-sided comparison, how far the answer may lie on the open side |
| `randomized` | how seeds are asked (`randomized.md`) |
| `between_components` | `exp`: a matrix whose entries between components are exactly 0 |
| `uniqueness` | `hits`: undefined where the leading singular value is not simple (`hits_uniqueness.tsv`) |
| `conditioned` | the linear system or spectrum the value comes from: a difference above the tolerance is judged again by the rounding that the network's conditioning leaves |
| `scaled` | how the numbers go with the weights, so that the absolute tolerance goes with them (`runner/scaled.py`) |
| `most` | the output that holds the highest value there is of the quality this entry is a mean of |

| `compare` | two answers are the same when |
|---|---|
| `values` | they hold the same numbers in the same order and the same inner lists, each number within the tolerance |
| `sorted` | so, after both are sorted; an inner list is sorted among the others and stays as it is, so the arc `[u, v]` is not `[v, u]` |
| `partition` | they put the same nodes together, whatever the labels |
| `sets` | they hold the same lines as sets, the order of lines and of the numbers in one left aside |
| `edges` | they hold the same lines in any order, the first two numbers of a line either way round and every other number in its place: an edge without direction, and its weight |
| `cycles` | they hold the same cycles in any order, each begun at any of its nodes and, on an undirected network, walked either way round; in a file each stands from its least node on, on an undirected network towards the smaller of that node's two neighbours |
| `ge`, `le` | each number is not below, or not above, the reference |
| `distribution` | the samples over seeds follow one law (`randomized.md`) |

## A source

Under `oracles`, one block for each source. Its name is the tool's or `definition`, the evaluation of the definition;
`definition/OTHER_KEY` reads the output of another entry. Only `call` is required.

| key | meaning |
|---|---|
| `call` | what is called, in the tool's own terms |
| `note` | words for the reader |
| `compare`, `tolerance`, `other_side` | as in the entry, for this source alone |
| `precision` | on an exact source of an entry with a sampling tolerance: its own `{rel, abs}` |
| `only_on` | the networks it is run on, where not all |
| `undefined_on`, `undefined_when` | the networks, or tags of networks, on which it has no answer |
| `undefined_reason` | why, for the last three |
| `size_limit`, `size_reason` | the largest network it is run on (`nodes`, `edges`, `nm`, `n_plus_m`), and why |
| `random_graphs` | the tags of made networks that a source with `only_on` answers too |
| `differs_on`, `differs_when` | the networks, or tags, on which it is known to differ from the established value; `reason` says why |
| `reason` | the convention or the defect behind a difference |
| `expect` | what it returns there, in a form that is tested (`declared.md`) |
| `witness`, `everywhere` | that the difference is seen, and why it covers every network (`declared.md`) |
| `held_on` | networks that a tag of `differs_when` covers and on which it is held to the value all the same (`declared.md`) |
| `pending_on`, `pending_reason` | networks on which a difference is not explained yet, and the finding |
| `partial` | true: it states a part of the answer, as a published table does |
| `lines` | which lines of its output are compared |
| `exact_on` | networks on which the tool uses an exact method in place of the one `call` names |
| `tool_version` | the version, where it is not the one of the locks |
| `sampled` | why it cannot repeat its own draws |
| `rerun`, `rerun_reason` | how far a second run may lie from the first where the last digits follow the processor, and the measured cause |
| `convention` | on an entry with `uniqueness`: `{loops, scale}` of its vectors |
| `pair` | on such an entry: `separate`, hubs and authorities come from two calls; `opposite_signs`, the call may return two that do not belong together |
| `power_tol`, `power_step` | the stopping rule of its power iteration, from which its bound is worked out |
| `distance_offset` | a constant it adds to every distance and takes off at the end |
| `seed_sample` | on a mean over seeds: the entry with the same tool's single seeds |
| `own_law` | the finding that says why its seeds follow another law |

Tags of networks are listed in `common.py` (`TAGS`). A network's own are in its `meta.json`.
