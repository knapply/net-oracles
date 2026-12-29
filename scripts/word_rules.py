"""What scripts/build.py says on the method page of the rules of runner/words.py: which kind of rule each side has, and why one has none
(apart from the page, so that the program that writes it uses no judgement)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
from runner import words  # noqa: E402

WIDE = words.WIDE
WHY_NONE = words.NO_RULE


def kind(entry: str, side: str, window: bool = False) -> str:
    """worked out, refused, or empty: no rule; `window`: of a value that only a declared distance holds."""
    return words.judged(entry, side, table=words.WITHIN) if window else words.judged(entry, side)
