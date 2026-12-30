"""References for the verify lane: the goldens of a reference directory as records,
the public manifest, and the comparison modes of the manifest.

A reference directory is an extracted reference pack (refpack-TAG.tar.zst, with
PACK.json and FILES.sha256; open_pack checks and extracts one) or a harness/
directory of this repository: either holds fixtures/, manifest/ and
golden/<oracle>/<fixture>/<entry>.csv. An imported reference is a record of lane
`golden`: the values of one golden file after the entry's comparison mode, the
file's sha256 and the pack (or directory) as provenance. A reference is data
read in the verify driver, never in the candidate's process.

Modes (manifest `compare`), applied alike to the candidate's values (inside the
adapter) and to a golden file's values (here), so both sides reach the judge as
flat vectors:

    values     as given; a line of several numbers is a group
    sorted     order does not matter; a line of several numbers stays as it is (an arc u -> v
               is not the arc v -> u)
    partition  group labels are arbitrary: relabelled by first appearance
    sets       a collection of groups: order within and between groups does not matter
    edges      a collection of lists: their order does not matter, nor which of the first two
               numbers of one comes first; the others stand in their places (an undirected
               edge and its weight)
    cycles     a collection of cycles: their order does not matter, nor where one is begun,
               nor, on an undirected network, which way round it is walked
    ge, le     as values (the ordered comparison is made by verify.py)
    distribution  a seed sample, one line per seed (`quality groups`): the order of the lines does
               not matter (sorted); two samples are compared by runner.layers.two_sample, never value
               by value (runner/randomized.py, harness/randomized.md)

A grouped vector (one where some element is not a single number) is written as
a header, -inf and the number of groups, then each group as its length followed
by its numbers; plain vectors stay plain. A separator value would be ambiguous
(with +inf as separator, [(1, inf), (2)] and [(1), (inf, 2)] flattened alike),
and so would bare length prefixes against a plain vector: five empty groups
would read [0, 0, 0, 0, 0], the plain answer of five zeros. With the header a
plain vector reads as a grouped one only if it starts with -inf followed by
exactly the encoded counts.
"""
import hashlib
import json
import math
import os

from runner import cells, schema

# The modes whose answer is a list of lists in any order, by what is free inside one list:
#   sets    its numbers in any order (a clique, a component: a true set)
#   edges   the first two numbers either way round, the rest in their places (an undirected edge
#           and its weight)
#   cycles  where it is begun, and on an undirected network also which way round it is walked
# Where nothing is free inside a list (an arc u -> v, a path) the mode is `sorted`, which orders
# the lists and leaves each as it is. One list of names, read by every place that compares, so
# that a form is never weaker in one lane than in another.
LISTS = ("sets", "edges", "cycles")
MODES = ("values", "sorted", "partition") + LISTS + ("ge", "le", "distribution")
PACK_SCHEMA = 1


class ReferenceError_(RuntimeError):
    pass


# ----------------------------------------------------------- packs

def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fixture_names(refs, sub="fixtures"):
    """The networks of a reference directory: the folders of `sub` that hold a meta.json, in order. The folder
    holds other files too (LICENCES.txt), so whoever wants the names takes them from here."""
    base = os.path.join(refs, sub)
    return sorted(x for x in os.listdir(base) if os.path.isfile(os.path.join(base, x, "meta.json")))


def yaml_load(text):
    """YAML read by libyaml where it is built in: the same values as yaml.safe_load, some ten times as fast."""
    import yaml
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def unknown_fixtures(asked, have):
    """Refuse a fixture name that is in no corpus of the run: a filter that selects nothing would
    otherwise read as a run with nothing wrong."""
    import difflib
    bad = sorted(set(asked) - set(have))
    if bad:
        near = {x: difflib.get_close_matches(x, sorted(have), 1) for x in bad}
        raise ReferenceError_("no fixture named " + ", ".join(x + (f" (nearest: {near[x][0]})" if near[x] else "") for x in bad)
                              + f"; the run has {len(have)}: {', '.join(sorted(have)[:60])}")


def format_problems(refs):
    """A reference directory in a format other than the one this runner judges by, as one sentence.
    Format 1 wrote "undefined" and "infinite" as ordinary numbers chosen per area (-999, -1, an empty
    line), so a right answer would be compared with a marker and called wrong."""
    try:
        have = cells.format_of(os.path.join(refs, "golden"))
    except cells.CellError as e:
        return [str(e)]
    if have == cells.FORMAT:
        return []
    meta = pack_meta(refs) or {}
    name = f"pack {meta['version']}" if meta.get("version") else refs
    return [f"{name} is in reference format {have}, which this runner cannot judge by (it reads format "
            f"{cells.FORMAT}, golden/{cells.FORMAT_FILE}): take a newer pack, or give no pack and judge by "
            "the harness/ of this checkout"]


def check_dir(refs, pack=False):
    """Problems of a reference directory: missing parts, and for a pack, every file against
    FILES.sha256 and the pack schema. With `pack` the directory must be a pack: a directory without
    PACK.json and FILES.sha256 (the markers that tie it to a release) is refused, not read as a
    plain directory."""
    out = [f"{refs}: no {d}/" for d in ("fixtures", "manifest", "golden") if not os.path.isdir(os.path.join(refs, d))]
    listing = os.path.join(refs, "FILES.sha256")
    if not out:
        out += format_problems(refs)
    if pack:
        out += [f"{refs}: no {m} (not a reference pack)" for m in ("PACK.json", "FILES.sha256")
                if not os.path.exists(os.path.join(refs, m))]
        if out:
            return out
    if os.path.exists(os.path.join(refs, "PACK.json")):
        with open(os.path.join(refs, "PACK.json")) as f:
            meta = json.load(f)
        if meta.get("schema") != PACK_SCHEMA:
            out.append(f"pack schema {meta.get('schema')!r} not supported (this runner reads {PACK_SCHEMA})")
        if meta.get("kind") != "refpack":
            out.append(f"PACK.json: kind {meta.get('kind')!r}, not a reference pack")
        if not os.path.exists(listing):
            out.append("PACK.json without FILES.sha256")
            return out
        listed = {}
        with open(listing) as f:
            for line in f:
                d, p = line.rstrip("\n").split("  ", 1)
                listed[p] = d
        have = set()
        for root, _dirs, files in os.walk(refs):
            for name in files:
                rel = os.path.relpath(os.path.join(root, name), refs).replace(os.sep, "/")
                if rel != "FILES.sha256":
                    have.add(rel)
        for p in sorted(have ^ set(listed)):
            out.append(f"{p}: " + ("not in FILES.sha256" if p in have else "in FILES.sha256, missing"))
        for p in sorted(have & set(listed)):
            if _sha_file(os.path.join(refs, p)) != listed[p]:
                out.append(f"{p}: sha256 differs from FILES.sha256")
    return out


def open_pack(path, sha256, dest):
    """Check the archive's sha256, extract it into `dest` and check every file. Returns `dest`."""
    import tarfile
    have = _sha_file(path)
    if have != sha256:
        raise ReferenceError_(f"{os.path.basename(path)}: sha256 {have} is not the pinned {sha256}")
    try:
        import zstandard
    except ImportError:
        raise ReferenceError_("reading a pack needs the zstandard module")
    os.makedirs(dest, exist_ok=True)
    with open(path, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, \
            tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            if not m.isfile() or m.name.startswith("/") or ".." in m.name.split("/"):
                raise ReferenceError_(f"{os.path.basename(path)}: unexpected member {m.name!r}")
            t.extract(m, dest, filter="data") if hasattr(tarfile, "data_filter") else t.extract(m, dest)
    bad = check_dir(dest, pack=True)
    if bad:
        raise ReferenceError_("pack: " + "; ".join(bad[:5]))
    return dest


def pin_problems(refs, pin, sha256):
    """Differences between an opened pack and a candidate's pin ({tag, commit, refpack_sha256}):
    the archive's sha256, PACK.json's version and harness commit must all be the pinned ones."""
    meta = pack_meta(refs) or {}
    out = []
    for key in ("tag", "commit", "refpack_sha256"):
        if not pin.get(key):
            out.append(f"pin.toml: no {key}")
    if out:
        return out
    if sha256 != pin["refpack_sha256"]:
        out.append(f"pack sha256 {sha256} is not the pinned {pin['refpack_sha256']}")
    if meta.get("version") != pin["tag"]:
        out.append(f"PACK.json version {meta.get('version')!r} is not the pinned tag {pin['tag']!r}")
    if meta.get("harness_commit") != pin["commit"]:
        out.append(f"PACK.json harness commit {meta.get('harness_commit')!r} is not the pinned {pin['commit']!r}")
    return out


def label(refs):
    """Provenance of a reference directory: PACK.json's version and commit, else the directory."""
    p = os.path.join(refs, "PACK.json")
    if os.path.exists(p):
        with open(p) as f:
            meta = json.load(f)
        return f"refpack-{meta['version']}@{meta['harness_commit']}"
    return "dir:" + os.path.abspath(refs)


def pack_meta(refs):
    p = os.path.join(refs, "PACK.json")
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


# ------------------------------------------------------- the manifest

def load_manifest(refs, keys=None, overlay=None, refused=None):
    """Manifest entries [(file stem, key, spec)] in file order; `keys` (a container) keeps only
    the entries a candidate implements. A key may appear once. `overlay`: the path of a
    candidate's overlay.yaml (entries beyond the public manifest, appended under the stem
    `overlay`; see load_overlay, also for `refused`), or None."""
    out, seen = [], {}
    mdir = os.path.join(refs, "manifest")
    for name in sorted(os.listdir(mdir)):
        if not name.endswith(".yaml"):
            continue
        with open(os.path.join(mdir, name)) as f:
            for key, spec in (yaml_load(f) or {}).items():
                if key in seen:
                    raise ReferenceError_(f"manifest entry {key!r} is defined twice")
                seen[key] = spec
                if keys is None or key in keys:
                    out.append((name[:-5], key, spec))
    if overlay is not None and os.path.exists(overlay):
        for key, spec in load_overlay(refs, overlay, seen, refused):
            if keys is None or key in keys:
                out.append((OVERLAY_AREA, key, spec))
    return out


OVERLAY_AREA = "overlay"


# What a row of an overlay may say in its own words, each held to the manifest below or taking the row out of what is
# judged; any other word (`draws`, `precision`, `randomized`, ...) has to stand in the manifest's entry the same.
OVERLAY_ENTRY = {"compare", "tolerance", "other_side", "scaled", "params", "oracles", "applies_to", "requires_weights", "most", "object", "uniqueness"}
OVERLAY_BLOCK = {"compare", "tolerance", "other_side", "partial", "lines", "only_on", "undefined_on", "undefined_when", "undefined_reason",
                 "reason", "call"}


def overlay_problem(refs, spec, block, tool, entry, source):
    """Why an overlay's row may not read `tool`'s output of the manifest entry `source`, or None."""
    from runner import declared
    side = ((source or {}).get("oracles") or {}).get(tool)
    if source is None or tool not in source["oracles"]:
        return f"the manifest has no {entry!r} of {tool!r}, so nothing says how near an answer must come"
    side = side or {}
    kept = lambda s, b, key, none: b.get(key, s.get(key, none))
    mine, theirs = kept(spec, block, "compare", "values"), kept(source, side, "compare", "values")
    one_sided = theirs in ("ge", "le")
    if mine != theirs:
        return f"compared as {mine!r}, which the manifest compares as {theirs!r}"
    read = lambda e: "values" if e.get("compare", "values") in ("ge", "le") else e.get("compare", "values")
    if read(spec) != read(source):
        return f"read as {read(spec)!r}, which the manifest reads as {read(source)!r}"
    for own, its, free in ((spec, source, OVERLAY_ENTRY), (block, side, OVERLAY_BLOCK)):
        for k in sorted(set(own) - free):
            if k not in its or own[k] != its[k]:
                return f"`{k}`, which the manifest does not say of it"
    if block.get("partial") and not side.get("partial"):
        return "`partial`, which the manifest does not say of it"
    mine, theirs = kept(spec, block, "tolerance", {}), kept(source, side, "tolerance", {})
    for k in ("rel", "abs"):
        if not float(mine.get(k, 0)) <= float(theirs.get(k, 0)):
            return f"tolerance {k} {float(mine.get(k, 0)):g}, wider than the manifest's {float(theirs.get(k, 0)):g}"
    ends = kept(source, side, "other_side", None)
    if one_sided and ends is not None:
        own = kept(spec, block, "other_side", None)
        if own is None:
            return "no `other_side`, where the manifest limits the open side of the bound"
        for k in ("rel", "abs"):
            if not float(own.get(k, 0)) <= float(ends.get(k, 0)):
                return f"other_side {k} {float(own.get(k, 0)):g}, wider than the manifest's {float(ends.get(k, 0)):g}"
    if "scaled" in source and spec.get("scaled") != source["scaled"]:
        return f"without `scaled: {source['scaled']}`, by which the manifest's absolute tolerance goes with the weights"
    for k in ("most", "object", "uniqueness"):
        if k in spec and spec[k] != source.get(k):
            return f"`{k}`, which the manifest does not say of it"
    if ("object" in spec or "uniqueness" in spec) and spec.get("params") != source.get("params"):
        return "`params` other than the manifest's, by which the runner checks the answer"
    if "lines" in block and not block["lines"]:
        return "`lines` names none, so nothing would be compared"
    for fx in block["only_on"]:
        with open(os.path.join(refs, "fixtures", str(fx), "meta.json")) as f:
            meta = json.load(f)
        tags = set(meta.get("tags", [])) | {"directed" if meta["directed"] else "undirected"}
        if fx in side.get("differs_on", []) or tags & declared.difference_tags(side, fx):
            return f"on {fx!r} the manifest says that {tool} differs from the established value"
        if fx in side.get("pending_on", []):
            return f"on {fx!r} the manifest has {tool}'s value under review"
        none = lambda b: fx in b.get("undefined_on", []) or bool(tags & set(b.get("undefined_when", [])))  # noqa: E731
        if not none(block) and (none(side) or fx not in side.get("only_on", [fx])):
            return f"on {fx!r} the manifest says that {tool} gives no value"
        if none(block) and not none(side) and fx in side.get("only_on", [fx]):
            return f"undefined on {fx!r}, where the manifest does not say that {tool} gives no value"
    return None


def load_overlay(refs, path, public, refused=None):
    """The entries of a candidate's overlay.yaml [(key, spec)]: rows beyond the public manifest,
    written as manifest entries, each of whose oracles reads another entry's goldens. Refused,
    naming the key: a key of the public manifest (`public`), an oracle key not of the form
    `<tool>/<entry>`, an oracle without `only_on`, and an `<entry>` with no golden in the pack
    on a fixture of its `only_on`. The candidate chooses which tool's output such a row reads, so
    the row is held to that output as the manifest holds it (overlay_problem): no wider tolerance,
    no open side that the manifest limits, no way past the comparison (`most`, `object`, `uniqueness`)
    that the manifest does not give, no other comparison or reading, no fixture where the manifest says that the tool differs or has no
    value, and no word of the candidate's own that it differs, is under review or has no value. `public` maps a manifest's keys to its entries; a set asks for the keys alone. `refused`: a
    list that takes the refusals which a reference directory causes (a fixture or golden it does not
    have, a source its manifest does not hold so), and the entry is left out: how a plan on a
    changed tree says which rows are lost (verify --tree-plan). Without it the first one ends the run."""
    import yaml
    with open(path) as f:
        try:
            data = yaml_load(f)
        except yaml.YAMLError as e:
            raise ReferenceError_(f"overlay.yaml: not YAML ({str(e).splitlines()[0]})")
    if data is None:
        return []
    if not isinstance(data, dict):
        raise ReferenceError_("overlay.yaml: not a mapping of entry keys to manifest entries")
    fixtures = os.path.join(refs, "fixtures")
    out = []

    def lacks(message):
        if refused is None:
            raise ReferenceError_(message)
        refused.append(message)
    for key, spec in data.items():
        lost = len(refused or ())
        where = f"overlay.yaml: entry {key!r}"
        if key in public:
            raise ReferenceError_(f"{where} is already in the public manifest")
        if not isinstance(spec, dict) or not isinstance(spec.get("oracles"), dict) or not spec["oracles"]:
            raise ReferenceError_(f"{where}: needs `oracles`, a mapping of `<tool>/<entry>` keys")
        for oracle, os_ in spec["oracles"].items():
            parts = str(oracle).split("/")
            if len(parts) != 2 or not all(parts):
                raise ReferenceError_(f"{where}: oracle key {oracle!r} is not of the form <tool>/<entry> "
                                      "(an overlay row reads another entry's goldens)")
            only = (os_ or {}).get("only_on") if isinstance(os_, dict) else None
            if not isinstance(only, list) or not only:
                raise ReferenceError_(f"{where}: oracle {oracle!r} has no `only_on` (the fixtures it is read on)")
            tool, entry = parts
            undefined = set(os_.get("undefined_on", []))
            for fx in only:
                if not os.path.isfile(os.path.join(fixtures, str(fx), "meta.json")):
                    lacks(f"{where}: oracle {oracle!r}: only_on names {fx!r}, no fixture of the pack")
                    continue
                if fx not in undefined and not os.path.isfile(golden_path(refs, tool, str(fx), entry)):
                    lacks(f"{where}: oracle {oracle!r}: {entry!r} has no golden of {tool!r} on {fx!r} in the pack")
            if isinstance(public, dict) and len(refused or ()) == lost:
                bad = overlay_problem(refs, spec, os_, tool, entry, public.get(entry))
                if bad:
                    lacks(f"{where}: oracle {oracle!r}: {bad}")
        if len(refused or ()) == lost:
            out.append((key, spec))
    return out


def golden_source(oracle, variant):
    """The (oracle, variant) whose golden files an oracle key reads: a key
    `<oracle>/<variant>` reads another entry's files."""
    if "/" in oracle:
        base, other = oracle.split("/", 1)
        return base, other
    return oracle, variant


# ------------------------------------------------------------- goldens

def golden_path(refs, oracle, fixture, variant):
    return os.path.join(refs, "golden", oracle, fixture, variant + ".csv")


def parse_golden(path, fmt=None):
    """Numbers, or tuples of numbers for lines holding several values; None
    when the file does not exist. Cells are read by runner/cells.py in the reference format of the
    file's golden/ directory (`fmt`, else golden/FORMAT); an empty line is an empty group."""
    try:
        with open(path) as f:
            text = f.read()
    except (FileNotFoundError, NotADirectoryError):      # no such file, or a parent is a file
        return None
    if fmt is None:
        fmt = cells.format_of(cells.golden_dir_of(path))
    return parse_golden_text(text, fmt)


def read_reference(path, spec=None):
    """(values, None), (None, None) without the file, or (None, why) for a reference that is refused:
    a cell its format does not spell, or, from reference format 2 on, a non-number (nan, inf, -inf,
    NA) that the manifest entry `spec` does not list in `non_numbers` (NaN is an answer only where
    the entry says so). A format-1 directory predates the declarations and is read as it is."""
    try:
        fmt = cells.format_of(cells.golden_dir_of(path))
        values = parse_golden(path, fmt)
    except cells.CellError as e:
        return None, str(e)
    if values is None or fmt < 2 or spec is None:
        return values, None
    extra = cells.tokens_in(values) - set(spec.get("non_numbers") or ())
    if extra:
        return None, ("holds " + ", ".join(sorted(extra)) + ", which the entry does not declare "
                      "(manifest non_numbers)")
    return values, None


def parse_golden_text(text, fmt=cells.FORMAT):
    """The body of a golden file as parse_golden reads it (the one parser: a stored golden and the
    golden text an adapter answers a fetch with are read here, by runner/cells.py). An adapter's
    golden text is always of the current format: it is what the oracle script writes today."""
    return cells.parse_text(text, fmt)


# A measure whose every reference output holds the same numbers on every fixture and from every oracle,
# over at least CONSTANT_MIN files, holds no information about the input: a vector of ones for "the
# property holds", a fixed count. A candidate that returns the constant without computing anything
# matches each of its rows, so such a row is no value check (the verify lane classes it
# match_constant, the corroboration and agreement lanes count it apart). Numbers are compared, not
# bytes (1 and 1.0 are one number), and a cell that holds a marker (-1, nan or NA) or a file of
# markers alone neither shows nor hides a constant: "1, or -1 where there is nothing to test" is
# constant on every row that tests anything. A row of markers alone is not a constant row (marker_row).
# scripts/golden_audit.py constant lists them (harness/constant_references.tsv).
CONSTANT_MIN = 3
MARKER_CELLS = ("-1", "nan", "NA")


def marker_row(values):
    """True when a flat vector holds markers alone (-1, NaN or NA), an empty one included."""
    return all(x != x or x == -1 for x in values)


def _constant_cells(body):
    """The cells of a golden body, line by line, numbers by value; None for a marker."""
    out = []
    for line in body.split("\n"):
        for c in line.replace(",", " ").split() or [""]:
            if c in MARKER_CELLS or c == "":
                out.append(None)
                continue
            try:
                x = float(c)
            except ValueError:
                out.append(c)
                continue
            out.append(None if x == -1 or x != x else x)
        out.append("\n")
    return out


def constant_references(refs, names=None):
    """{golden name: (one body with its lines joined by ';', files)} of the golden names of a
    reference directory whose files (golden/<oracle>/<fixture>/<name>.csv) all hold the same numbers
    after the header line, markers left out, over at least CONSTANT_MIN files with a number; or the
    same bytes, markers alone, over as many. `names` limits the scan to those names. Line ends are
    normalised (CRLF to LF) and the body stripped of surrounding blanks."""
    base = os.path.join(refs, "golden")
    seen, files, varies = {}, {}, set()      # name: [cells so far, a body, the body of its markers]
    try:
        oracles = sorted(os.listdir(base))
    except FileNotFoundError:
        return {}
    for oracle in oracles:
        od = os.path.join(base, oracle)
        if oracle.startswith(".") or not os.path.isdir(od):
            continue
        for fixture in sorted(os.listdir(od)):
            fd = os.path.join(od, fixture)
            if fixture.startswith(".") or not os.path.isdir(fd):
                continue
            if names is None:
                listed = [f for f in os.listdir(fd) if f.endswith(".csv")]
            else:
                have = set(os.listdir(fd))      # one listing: a question per name was most of the plan's time
                listed = [n + ".csv" for n in names if n not in varies and n + ".csv" in have]
            for f in listed:
                name = f[:-4]
                if name in varies:
                    continue
                with open(os.path.join(fd, f), "rb") as fh:
                    data = fh.read().replace(b"\r\n", b"\n")
                body = data.split(b"\n", 1)[-1].strip().decode(errors="replace")
                now = _constant_cells(body)
                at = seen.setdefault(name, [None, None, set()])
                n = files.setdefault(name, [0, 0])
                if all(c is None or c == "\n" for c in now):
                    at[2].add(body)
                    n[1] += 1
                    continue
                n[0] += 1
                if at[0] is None:
                    at[0], at[1] = now, body
                elif len(at[0]) != len(now) or any(a is not None and c is not None and a != c
                                                   for a, c in zip(at[0], now)):
                    varies.add(name)
                else:
                    at[0] = [c if a is None else a for a, c in zip(at[0], now)]
    out = {}
    for k, (cells_, body, marks) in sorted(seen.items()):
        if k in varies:
            continue
        if cells_ is not None:
            if files[k][0] >= CONSTANT_MIN:
                out[k] = (body.replace("\n", ";"), files[k][0])
        elif len(marks) == 1 and files[k][1] >= CONSTANT_MIN:
            out[k] = (next(iter(marks)).replace("\n", ";"), files[k][1])
    return out


# The list's outcome for a constant measure that takes no graph input: its cases are fixed (a
# generator's order, file texts to parse) and one fixture carries them, so its one reference is a
# known answer computed by every oracle, not a property; a candidate that returns it is correct.
# Its rows stay value-checked (scripts/golden_audit.py constant holds the outcome to that rule).
INPUT_INDEPENDENT = "input_independent"
CONSTANT_LIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "harness", "constant_references.tsv")


def listed(path):
    """The lines of a list of harness/ that says how rows are counted, without its comments. A missing file is an error:
    read as an empty list, it counted rows as agreed that rest on one source or on a trivial answer."""
    try:
        with open(path) as f:
            return [ln.rstrip("\n").split("\t") for ln in f if ln.strip() and not ln.startswith("#")]
    except FileNotFoundError:
        raise ReferenceError_(f"{path} is missing: it says how rows are counted, and the runner reads it beside runner/ "
                              "(runner/asset_files.txt)") from None


def input_independent(path=CONSTANT_LIST):
    """The names harness/constant_references.tsv marks input_independent."""
    return {r[0] for r in listed(path) if len(r) >= 3 and r[2] == INPUT_INDEPENDENT}


def classed_constant(refs, names=None, path=CONSTANT_LIST):
    """constant_references less the input-independent names: the golden names whose rows are no
    value check (match_constant in the verify lane, counted apart by corroboration and agreement). With them the
    entries whose reference is a trivial answer everywhere (trivial_references)."""
    skip = input_independent(path)
    out = {k: v for k, v in constant_references(refs, names).items() if k not in skip}
    for k, rule in trivial_references().items():
        if names is None or k in names:
            out.setdefault(k, (rule, 0))
    return out


TRIVIAL_LIST = os.path.join(os.path.dirname(CONSTANT_LIST), "trivial_references.tsv")
UNCHECKED = ("fixtures", "unsettled")


def trivial_references(path=TRIVIAL_LIST):
    """{golden name: the rule} of the entries whose reference is a trivial answer, such as the components, on every
    network that has one, where that says nothing about a candidate (scripts/trivial_references.py)."""
    return {r[0]: r[1] for r in listed(path)[1:] if r[2] in UNCHECKED}


ONE_SOURCE_LIST = os.path.join(os.path.dirname(CONSTANT_LIST), "one_source.tsv")


def one_source(path=ONE_SOURCE_LIST):
    """{(entry, fixture): the sources} of the cells whose value rests on one source, or on several of which no two
    agree (harness/one_source.tsv, written by scripts/corroboration.py from its rows); fixture "*": every cell of the
    entry, its sized ones too."""
    return {(r[0], g): r[2] for r in listed(path)[1:] for g in r[3].split(" ")}


def file_digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def oracle_version(refs, oracle):
    try:
        with open(os.path.join(refs, "golden", oracle, "VERSION")) as f:
            return f.read().strip()[:200]
    except OSError:
        return None


def independence(oracle):
    """A first classification until the manifest carries the field:
    the definition oracles evaluate the definition directly, every other
    oracle is a tool."""
    return "definition" if oracle == "definition" else "tool"


# --------------------------------------------------------------- modes

def _nanlast(v):
    """Sort key: numbers in order, then NaN, then NA (two non-numbers of one kind tie)."""
    if isinstance(v, tuple):
        return (1,) + tuple(_nanlast(x) for x in v) if any(x != x for x in v) else (0,) + v
    return ((2, 0.0) if cells.is_na(v) else (1, 0.0)) if v != v else (0, v)


def _turned(g, both):
    """A cycle begun where its numbers read least, of both ways round where `both`."""
    if len(g) < 2:
        return g
    ways = (g, g[::-1]) if both else (g,)
    return min((w[i:] + w[:i] for w in ways for i in range(len(w))), key=_nanlast)


def canonical(values, mode, directed=None):
    """The values in a form where equal answers compare equal (see the module doc). `directed`
    matters to `cycles` alone: on an undirected network (False) a cycle walked the other way round
    is the same cycle, on a directed one (True) it is another. Where it is not told (None, a
    reference file read without its network) no way round is taken for another, so a file of an
    undirected network has to hold each cycle from its least node towards the smaller of that
    node's two neighbours on it, the form this function gives with directed False."""
    values = list(values)
    if mode in ("values", "ge", "le"):
        return values
    if mode == "sorted":
        return sorted(values, key=_nanlast)
    if mode == "distribution":
        return sorted((v if isinstance(v, tuple) else (v,) for v in values), key=_nanlast)
    if mode == "partition":
        seen = {}
        out = []
        for v in values:
            if v != v:                               # NaN or NA: no label, kept as it is, so it
                out.append(v)                        # matches only the same non-number
            else:
                out.append(float(seen.setdefault(v, len(seen))))
        return out
    if mode in LISTS:
        groups = [v if isinstance(v, tuple) else (v,) for v in values]
        if mode == "sets":
            groups = [tuple(sorted(g, key=_nanlast)) for g in groups]
        elif mode == "edges":
            groups = [tuple(sorted(g[:2], key=_nanlast)) + g[2:] for g in groups]
        else:
            groups = [_turned(g, directed is False) for g in groups]
        return sorted(groups, key=_nanlast)
    raise ValueError(f"unknown comparison mode {mode!r}")


def flatten(values):
    """A flat list of floats. A plain vector (numbers and one-number groups)
    stays as it is; otherwise the header (-inf, number of groups) comes first and
    every element is written as its length followed by its numbers, so the shape
    of the groups is part of what is compared (module doc)."""
    values = list(values)
    plain = all(not isinstance(v, tuple) or len(v) == 1 for v in values)
    out = [] if plain else [-math.inf, float(len(values))]
    for v in values:
        if plain:
            out.append(float(v[0] if isinstance(v, tuple) else v))
        else:
            g = v if isinstance(v, tuple) else (v,)
            out.append(float(len(g)))
            out.extend(float(x) for x in g)
    return out


def is_flat_plain(values):
    return all(not isinstance(v, tuple) or len(v) == 1 for v in values)


def mode_values(values, mode, directed=None):
    """canonical + flatten: what a side hands to the judge."""
    return flatten(canonical(values, mode, directed))


def lists_of(flat):
    """flatten undone: the lists of a grouped vector as tuples, a plain vector as it is; None where
    a vector that begins as a grouped one does not end as one."""
    flat = list(flat)
    if len(flat) < 2 or flat[0] != -math.inf:
        return flat
    out, i = [], 2
    try:
        if not float(flat[1]).is_integer() or flat[1] < 0:
            return None
        for _ in range(int(flat[1])):
            k = int(flat[i])
            if k < 0 or k != flat[i] or i + 1 + k > len(flat):
                return None
            out.append(tuple(flat[i + 1:i + 1 + k]))
            i += 1 + k
    except (IndexError, ValueError, OverflowError):
        return None
    return out if i == len(flat) else None


OWN_FORM = ("partition", "sorted") + LISTS     # modes whose answer a candidate may number or order its own way


def received(values, mode, directed=None):
    """A candidate's flat vector as the comparison reads it: a partition's labels renumbered by first
    appearance (any numbering of the groups is the same answer), a sorted answer sorted, its lines
    whole, and the lists of a mode of LISTS in the order, each in the form, that the mode leaves
    free (`directed`: the network's, see canonical). So an adapter in any language sends its own
    labels in its own order. A grouped vector of a partition and every other mode are taken as
    they are sent; a vector already in the form is unchanged, and one that cannot be read as lists
    is left as it is, to differ."""
    if mode in LISTS or mode == "sorted":
        lines = lists_of(values)
        return values if lines is None else mode_values(lines, mode, directed)
    if mode not in OWN_FORM or (values and values[0] == -math.inf):
        return values
    return mode_values(values, mode)


def as_answer(result, mode):
    """A tool module's own result (a number, or a list of numbers and lists) as the flat vector of
    the comparison mode; None is no value (NA). A vector already flat (-inf first) stays."""
    if isinstance(result, dict):
        raise ValueError("the answer is a dict: return a list, for a node measure one value per node 0 .. n-1")
    if not hasattr(result, "__iter__"):
        result = [result]
    one = lambda v: cells.NA if v is None else float(v)
    vals = [tuple(one(x) for x in v) if hasattr(v, "__iter__") else one(v) for v in result]
    return vals if vals and vals[0] == -math.inf else mode_values(vals, mode)


def reference_block(values, spec):
    """The reference sample of a seed-sample golden: its first `seeds` lines (the entry's params),
    in file order. The lines after them are the screen blocks of harness/randomized.md, fresh
    draws that the references are screened on and no verdict is read from."""
    n = (spec.get("params") or {}).get("seeds")
    return values[:n] if isinstance(n, int) and n > 0 else values


def lines_of(values, lines):
    """The chosen lines of a golden file, in order, their values flattened into one list."""
    out = []
    for i in lines:
        v = values[i]
        out.extend(v if isinstance(v, tuple) else (v,))
    return out


def reference_key(oracle, fixture_sha, variant, file_sha, mode, lines, pin):
    return schema.digest_of(["ref", schema.SCHEMA_VERSION, oracle, fixture_sha, variant, file_sha, mode,
                             lines, pin])


def reference_record(*, key, oracle, version, pin, graph, variant, path_rel, file_sha, mode, lines, flat,
                     blob, run, host):
    """A record of lane `golden`: the values of one golden file as the entry's mode
    reads them, with the file's checksum and the pinned commit as provenance."""
    nums = [v for v in flat if v == v]
    summary = {"min": min(nums) if nums else None, "max": max(nums) if nums else None,
               "sum": float(sum(x for x in nums if not math.isinf(x))), "nan": len(flat) - len(nums)}
    for k in ("min", "max"):
        if isinstance(summary[k], float) and math.isinf(summary[k]):
            summary[k] = None
    return {
        "v": schema.SCHEMA_VERSION, "key": key, "lane": "golden", "status": "ok", "detail": "",
        "subject": {"tool": oracle, "version": version, "adapter_rev": pin[:16]},
        "graph": {"id": graph["id"], "sha256": graph["sha256"], "n": graph["n"], "m": graph["m"],
                  "loaded_n": None, "loaded_m": None, "loaded_proof": None},
        "measure": {"entry": variant, "fn": "golden-file",
                    "settings": {"mode": mode, "lines": lines}, "work": {}},
        "value": {"len": len(flat), "digest": schema.values_digest(flat), "summary": summary, "blob": blob},
        "ref": {"kind": "golden", "id": f"{path_rel}@{pin}", "independence": independence(oracle),
                "digest": file_sha},
        "timing": {"inner_s": [], "outer_s": [], "cpu_s": [], "fetch_s": None, "loops": 1, "noop_s": None},
        "memory": None, "host": host, "run": run,
    }
