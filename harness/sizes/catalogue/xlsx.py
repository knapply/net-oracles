"""A minimal, deterministic reader of the cell values of an .xlsx workbook (Office Open XML
spreadsheet), standard library only: shared strings, inline strings, numbers, booleans.
Formulas are read as their cached values; styles and dates are not interpreted (a date is the
number Excel stores)."""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}


def _text(el) -> str:
    return "".join(t.text or "" for t in el.iter(f"{{{NS['m']}}}t"))


def sheets(data: bytes) -> list[str]:
    """Sheet names in workbook order."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.find("m:sheets", NS)]


def col_index(ref: str) -> int:
    """0-based column of a cell reference such as 'AB12'."""
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read(data: bytes, sheet: str) -> list[list]:
    """The rows of a sheet as lists of values (str, int, float, bool or None), padded with None
    to the widest row. A number written without a decimal point or exponent is an int, any other a float."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = None
        for s in wb.find("m:sheets", NS):
            if s.get("name") == sheet:
                rid = s.get(f"{{{NS['r']}}}id")
                for r in rels:
                    if r.get("Id") == rid:
                        target = r.get("Target")
        if target is None:
            raise KeyError(f"no sheet {sheet!r}")
        target = target.lstrip("/")
        path = target if target.startswith("xl/") else "xl/" + target
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [_text(si) for si in ss.findall("m:si", NS)]
        root = ET.fromstring(z.read(path))
    rows: dict[int, dict[int, object]] = {}
    for row in root.iter(f"{{{NS['m']}}}row"):
        r = int(row.get("r")) - 1
        cells = rows.setdefault(r, {})
        for c in row.findall("m:c", NS):
            t = c.get("t", "n")
            v = c.find("m:v", NS)
            if t == "s":
                val = shared[int(v.text)] if v is not None else None
            elif t == "inlineStr":
                is_ = c.find("m:is", NS)
                val = _text(is_) if is_ is not None else None
            elif t == "str":
                val = v.text if v is not None else None
            elif t == "b":
                val = (v.text == "1") if v is not None else None
            elif t == "e":
                val = None
            else:
                if v is None or v.text is None:
                    val = None
                elif re.fullmatch(r"-?[0-9]+", v.text):
                    val = int(v.text)
                else:
                    val = float(v.text)
            cells[col_index(c.get("r"))] = val
    if not rows:
        return []
    width = max((max(c) + 1 for c in rows.values() if c), default=0)
    out = []
    for r in range(max(rows) + 1):
        cells = rows.get(r, {})
        out.append([cells.get(i) for i in range(width)])
    return out
