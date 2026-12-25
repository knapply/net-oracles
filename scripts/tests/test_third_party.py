"""Every small network that is not made here has its origin, address, licence and transformation on record: in a
catalogue entry (its meta.json `catalogue` and `licence`), or in the table of THIRD_PARTY_DATA.md, which says
`not known` where no licence is known."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MADE = re.compile(r"synthetic$|drawn by hand: |G\(n=|random (?:multi|bipartite )graph")     # the `source` of a network generated here


def rows(text: str) -> dict[str, list[str]]:
    """{fixture: the other cells} of the table of classic networks."""
    out = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("| `") and len(cells) == 5:
            out.update({name: cells[1:] for name in re.findall(r"`([^`]+)`", cells[0])})
    return out


def undocumented(metas: dict[str, dict], text: str) -> list[str]:
    table = rows(text)
    return sorted(n for n, m in metas.items() if not MADE.match(m.get("source", ""))
                  and not (m.get("catalogue") and m.get("licence")) and not all(table.get(n, [""])))


class ThirdParty(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "THIRD_PARTY_DATA.md").read_text()
        self.metas = {p.parent.name: json.loads(p.read_text()) for p in (ROOT / "harness" / "fixtures").glob("*/meta.json")}
        self.metas.update({f"fixtures-extra/{p.name}": {} for p in (ROOT / "harness" / "fixtures-extra").iterdir() if p.is_dir()})

    def test_every_network_of_others_is_on_record(self):
        self.assertEqual(undocumented(self.metas, self.text), [])

    def test_plant_a_network_without_a_row_or_a_licence(self):
        self.assertEqual(undocumented({"new": {"source": "Someone (1950)"}}, self.text), ["new"])
        self.assertEqual(undocumented(self.metas, self.text.replace("| `karate` |", "| karate |")), ["karate"])
        self.assertEqual(undocumented({"x": {"source": "S"}}, "| `x` | a | b |  | d |"), ["x"])


if __name__ == "__main__":
    unittest.main()
