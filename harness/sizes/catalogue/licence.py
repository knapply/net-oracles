"""Licence evidence: the quote recorded in an entry must occur in the page fetched from its
evidence URL (the `catalogue-evidence` workflow stores the page and its sha256).

A page is compared as text: HTML scripts and styles removed, tags replaced by spaces,
entities decoded, whitespace collapsed. The quote is compared the same way (whitespace
collapsed), and also against the raw page with whitespace collapsed, so a quote from a JSON or
plain-text page matches as written."""
from __future__ import annotations

import html
import re


def page_text(data: bytes) -> str:
    s = data.decode("utf-8", "replace")
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def quote_found(page: bytes, quote: str) -> bool:
    q = _squash(quote)
    if not q:
        return False
    raw = _squash(page.decode("utf-8", "replace"))
    text = page_text(page)
    # a quote may span a link: "under [CC BY 4.0](...)" in Markdown or "under <a>Creative</a>" in HTML
    return q in raw or q in text or q.replace(" .", ".") in text.replace(" .", ".")
