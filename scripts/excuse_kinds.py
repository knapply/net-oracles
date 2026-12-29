"""The kinds of excuse that scripts/excuses.py counts and scripts/build.py names on the method page (apart from the
count, so that the pages need no reader of the manifest)."""
from __future__ import annotations

from pathlib import Path

UNSHOWN = Path(__file__).resolve().parent.parent / "harness" / "declared_unshown.tsv"
KINDS = [
    ("value", "held to a value", "at least one side states the value, and an answer is compared with it"),
    ("bound", "only bounded", "the sides give a value no answer may pass, not the value"),
    ("tested", "a stated difference, in a form that is tested", "every side with an answer is declared to differ, "
     "and what it returns instead is held to a rule, a constant, a bound or a property"),
    ("untested", "a stated difference, in words alone", "as above, but no form is stated that could be tested "
     "(harness/declared_unchecked.tsv); which of them a rule judges is said below the table"),
    ("missing", "waiting for a reference output", "declared, and not yet produced by a run"),
    ("not_computed", "not computed", "an answer exists and no side gives it, for its size or time "
     "(runner/catalog/not_computed.tsv)"),
    ("outside", "outside the stated domain", "the formula can be evaluated, but the measure is not stated for such "
     "a network (runner/catalog/outside_domain.tsv)"),
    ("undefined", "undefined", "the measure has no single answer there"),
    ("elsewhere", "stated for other networks", "the entry is a case made for named networks, and this is not one"),
]
