"""The cells of a reference file: one encoding of numbers and of the values that are not numbers.

A reference (golden) file is a `value` header and one line per row; a line holds one cell, or
several cells separated by single spaces (a group), or nothing (an empty group). Reference format 2
(harness/golden/FORMAT) spells every cell as one of

    a finite decimal number    -1, 0.5, 3.0000000000000004, 1e-300 (Python's repr at 17 digits)
    nan                        NaN: the measure's formula has no number here (0 / 0, a variance
                               of zero), and the manifest entry says that NaN is the answer
    inf, -inf                  an infinity (a distance to a node that cannot be reached)
    NA                         no value: the measure has none for this element or this input
                               (a precondition fails: not a DAG, no cycle, an eigenvector that is
                               not unique, a size the oracle refuses)

and nothing else. Every non-number is out of band: no number spells it, so a genuine -1 or -999 is
never read as a marker and a marker never as a number. Which of the four tokens a reference of an
entry may hold is declared by the entry (`non_numbers` in harness/manifest/); a token it does not
declare is refused (scripts/golden_audit.py nonnumbers, runner/verify.py).

In memory a cell is a float: NaN, plus or minus infinity, or NA, which is a quiet NaN whose low word
is 1954 (0x7FF80000000007A2; R's own NA_real_ carries the same payload, so R_IsNA recognises it).
NA is a NaN, so it never equals a number, and it is told from a plain NaN by its bits (`kind`).
A JSON text cannot carry a NaN's payload: the canonical text of a value vector (runner/schema.py)
spells NA as `null`, and an adapter sends no value as `null` in an inline vector or as these bits
in a side file (runner/adapters/host.py).

Reference format 1 (a directory without golden/FORMAT: the packs up to 2026.12.5) spelt NaN and
infinity as in-band numbers chosen per area (-999, -1000, -1001, -1, -1e9, -2e9, an empty line) beside `nan`,
`NaN`, `NA` (read as NaN), `inf` and `Inf`; it is read as it always was (`parse_text(text, 1)`),
so a cell of it is a number or a plain NaN or an infinity, never NA.
"""
import math
import os
import re
import struct

FORMAT = 2                          # the reference format this tree writes
FORMAT_FILE = "FORMAT"              # golden/FORMAT holds the number; absent: format 1

NA_BITS = 0x7FF80000000007A2
NA = struct.unpack("<d", struct.pack("<Q", NA_BITS))[0]
NAN = float("nan")
INF = math.inf

TOKENS = {"nan": NAN, "inf": math.inf, "-inf": -math.inf, "NA": NA}
KINDS = ("nan", "inf", "-inf", "NA")            # the non-numbers, in the order the docs give them
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")

# The in-band markers of format 1 that are never a genuine value of any committed reference:
# scripts/golden_audit.py nonnumbers fails a format-2 reference that holds one, unless
# harness/inband_markers.tsv lists the (oracle, entry) as not migrated yet.
LEGACY_MARKERS = (-999.0, -1000.0, -1001.0, -1e9, -2e9)


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def is_na(x):
    """True for the NA cell (no value); False for every number, NaN and infinity."""
    return isinstance(x, float) and x != x and bits(x) == NA_BITS


def kind(x):
    """'num', 'nan', 'NA', 'inf' or '-inf'."""
    if x != x:
        return "NA" if is_na(x) else "nan"
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return "num"


def same_kind(a, b):
    """Two non-numbers match only when they are the same token: NaN only NaN, NA only NA."""
    return kind(a) == kind(b)


class CellError(ValueError):
    pass


def parse_cell(tok, fmt=FORMAT):
    """A float from one cell. Format 2 takes a finite decimal number or one of the four tokens and
    refuses anything else (`NaN`, `Inf`, `1e999`, `infinity`, `-nan`); format 1 reads as it always
    did (`NA` as NaN, anything float() takes)."""
    if fmt == 1:
        return NAN if tok == "NA" else float(tok)
    if tok in TOKENS:
        return TOKENS[tok]
    if not NUMBER.fullmatch(tok):
        raise CellError(f"not a cell of reference format {fmt}: {tok[:40]!r}")
    x = float(tok)
    if not math.isfinite(x):
        raise CellError(f"a number that is not finite: {tok[:40]!r} (write inf or -inf)")
    return x


def format_cell(x):
    """The text of one cell (format 2): the four tokens, else the number at 17 significant digits."""
    x = float(x)
    if x != x:
        return "NA" if is_na(x) else "nan"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:.17g}"


def format_line(v):
    """One line of a reference file: a cell, or a group's cells separated by spaces."""
    if isinstance(v, (list, tuple)):
        return " ".join(format_cell(x) for x in v)
    return format_cell(v)


def parse_line(line, fmt=FORMAT):
    """A float, a tuple of floats for a line holding several cells, () for an empty line."""
    parts = line.split()
    if not parts:
        return ()
    if len(parts) == 1:
        return parse_cell(parts[0], fmt)
    return tuple(parse_cell(x, fmt) for x in parts)


def parse_text(text, fmt=FORMAT):
    """The rows of a reference file's text (the first line is the header)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [parse_line(line, fmt) for line in lines[1:]]


def format_of(golden_dir):
    """The reference format of a golden/ directory: the number in golden/FORMAT, 1 without it."""
    try:
        with open(os.path.join(golden_dir, FORMAT_FILE)) as f:
            text = f.read().strip()
    except FileNotFoundError:
        return 1
    if text not in ("1", "2"):
        raise CellError(f"{golden_dir}/{FORMAT_FILE}: unknown reference format {text[:20]!r}")
    return int(text)


def write_format(golden_dir, fmt=FORMAT):
    """Mark a golden/ directory with its reference format."""
    with open(os.path.join(golden_dir, FORMAT_FILE), "w") as f:
        f.write(f"{fmt}\n")


def golden_dir_of(path):
    """golden/ of a golden file path golden/<oracle>/<fixture>/<entry>.csv."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path))))


def tokens_in(values):
    """The set of non-number kinds among the cells of rows (numbers, tuples)."""
    out = set()
    for v in values:
        for x in (v if isinstance(v, tuple) else (v,)):
            k = kind(x)
            if k != "num":
                out.add(k)
    return out


def to_json(x):
    """A cell as JSON takes it: NA as None (`null`); every other float as it is."""
    return None if is_na(x) else x


def from_json(x):
    """A cell of a JSON vector: `null` is NA."""
    return NA if x is None else x
