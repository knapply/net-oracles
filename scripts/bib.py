"""The bibliography (data/references.bib): read it, refuse a broken one, and print an entry as a person would read it.

parse(text)     the entries, each a dictionary of its fields
faults(text)    what is wrong with the file: a brace that does not close, an entry inside another one, a key twice, a
                field written twice, an entry without author (or editor), title or year, an accent that is not decoded
tex(s)          a field as text: accents, dashes, no braces
named(text)     the papers a text names as "Author year"
"""
from __future__ import annotations

import re
import unicodedata

MARK = {"`": "\u0300", "'": "\u0301", "^": "\u0302", "~": "\u0303", "=": "\u0304", "u": "\u0306", ".": "\u0307",
        '"': "\u0308", "r": "\u030a", "H": "\u030b", "v": "\u030c", "c": "\u0327", "k": "\u0328", "d": "\u0323", "b": "\u0331"}
LETTER = {"oe": "œ", "OE": "Œ", "ae": "æ", "AE": "Æ", "aa": "å", "AA": "Å", "o": "ø", "O": "Ø", "l": "ł", "L": "Ł", "ss": "ß", "i": "ı", "j": "ȷ"}
MATH = {r"\Delta": "Δ", r"\infty": "∞", r"\alpha": "α", r"\lambda": "λ"}


def _accent(m) -> str:
    base = m.group(2) or m.group(3)
    base = {"\\i": "i", "\\j": "j"}.get(base, base)
    return unicodedata.normalize("NFC", base[0] + MARK[m.group(1)] + base[1:])


def _math(m) -> str:
    s = m.group(1)
    for a, b in MATH.items(): s = s.replace(a, b)
    return re.sub(r"\^\{([^{}]*)\}", r"^(\1)", s)


def tex(s: str) -> str:
    s = re.sub(r"\\url\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\$([^$]*)\$", _math, s)
    s = re.sub(r"""\\([`'^"~=.])\s*(?:\{(\\?[A-Za-z])\}|(\\?[A-Za-z]))""", _accent, s)
    s = re.sub(r"\\([uvHrckdb])(?:\s*\{(\\?[A-Za-z])\}|\s+(\\?[A-Za-z]))", _accent, s)
    s = re.sub(r"\\(%s)(?![A-Za-z])\s?" % "|".join(sorted(LETTER, key=len, reverse=True)), lambda m: LETTER[m.group(1)], s)
    s = re.sub(r"\\([&%$#_])", r"\1", s).replace("---", "—").replace("--", "–")
    return s.replace("{", "").replace("}", "").replace("~", " ").strip()


def _entries(text: str):
    """(type, key, body, how it ends) of every entry; an entry ends where its braces close or, broken, at the next '@'."""
    for m in re.finditer(r"^@(\w+)\{([^,\s]+),", text, re.M):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            c = text[i]
            if c == "\\": i += 1
            elif c == "{": depth += 1
            elif c == "}": depth -= 1
            elif c == "@" and text[i - 1] == "\n": break
            i += 1
        yield m.group(1).lower(), m.group(2), text[m.end():i - 1 if not depth else i], not depth


def _fields(body: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while m := re.compile(r"[\s,]*(\w+)\s*=\s*").match(body, i):
        i = m.end()
        if i < len(body) and body[i] in '{"':
            close, depth, j = "}" if body[i] == "{" else '"', 0, i + 1
            while j < len(body) and (depth or body[j] != close):
                if body[j] == "\\": j += 1
                elif body[j] == "{": depth += 1
                elif body[j] == "}": depth -= 1
                j += 1
            out.append((m.group(1).lower(), body[i + 1:j])); i = j + 1
        else:
            j = re.compile(r"[^,\n]*").match(body, i).end()
            out.append((m.group(1).lower(), body[i:j].strip())); i = j
    return out


def parse(text: str) -> dict:
    return {k: {"type": t, **dict(_fields(b))} for t, k, b, _ in _entries(text)}


def faults(text: str) -> list[str]:
    errs, seen = [], set()
    for kind, key, body, closed in _entries(text):
        if not closed: errs.append("references.bib: %s: the entry does not close (a brace is missing)" % key)
        if key in seen: errs.append("references.bib: %s: the key is used twice" % key)
        seen.add(key)
        fields = _fields(body)
        names = [f for f, _ in fields]
        for f in sorted({f for f in names if names.count(f) > 1}): errs.append("references.bib: %s: field %s twice" % (key, f))
        have = dict(fields)
        paper = kind not in ("misc", "software", "manual", "online")   # a package or a help page may have neither
        if paper and not (have.get("author") or have.get("editor")): errs.append("references.bib: %s: no author" % key)
        for f in ("title", "year") if paper else ("title",):
            if not have.get(f): errs.append("references.bib: %s: no %s" % (key, f))
        for f, v in fields:
            if f in ("doi", "url", "howpublished", "note"): continue
            if re.search(r"[\\$]", tex(v)): errs.append("references.bib: %s: %s is not decoded: %s" % (key, f, tex(v)))
    if text.count("\n@") + text.startswith("@") != sum(1 for _ in _entries(text)): errs.append("references.bib: an entry has no key")
    return errs


def short(name: str) -> str:
    """'Ford, Jr., Lester R.' and 'Ford, Lester R.' as 'Ford, L.R., Jr.' and 'Ford, L.R.'."""
    parts = [p.strip() for p in name.split(",")]
    if len(parts) == 1: return name
    first, jr = parts[-1], parts[1] if len(parts) > 2 else ""
    if m := re.search(r"\s+(Jr\.?|Sr\.?|II|III)$", first): first, jr = first[:m.start()], m.group(1)
    init = "".join(w[0] + "." for w in re.split(r"[\s.-]+", first) if w)
    return parts[0] + ", " + init + (", " + jr if jr else "")


def fold(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^a-z ]", "", s.replace("ø", "o").replace("ł", "l").replace("ı", "i").replace("ß", "ss").replace("-", " ").lower())


_NAME = r"(?:(?:[Dd]e|[Dd]el|[Vv]an|[Vv]on|[Dd]er|[Dd]i|[Ll]a) )*[A-Z][^\W\d_]*[a-z][\w'’-]*"
_NAMED = re.compile(r"(%s(?:(?:, | and |, and | & )%s)*(?: et al\.?)?),? \(?((?:18|19|20)\d\d)\b" % (_NAME, _NAME))


def named(text: str) -> list[tuple[str, str]]:
    """(authors as written, year) of every paper the text names."""
    return [(m.group(1), m.group(2)) for m in _NAMED.finditer(text)]


def find(entries: dict) -> "callable":
    """A function (authors as written, year) -> keys of the entries whose authors include every name written."""
    index = [(k, str(e.get("year", "")), [fold(tex(a.split(",")[0] if "," in a else a.split()[-1])).split() for a in re.split(r"\s+and\s+", e.get("author", "")) if a])
             for k, e in entries.items()]

    def keys(authors: str, year: str) -> list[str]:
        names = [fold(n).split()[-1] for n in re.split(r", and |, | and | & ", re.sub(r" et al\.?$", "", authors)) if fold(n)]
        return [k for k, y, who in index if y == year and who and names and names[0] in who[0] and all(any(n in w for w in who) for n in names)]
    return keys
