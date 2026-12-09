"""The catalogue package stays separable: it imports only the standard library, PyYAML,
networkx and itself, and names no host other than in sources.yaml's `mirror:` line."""
import ast
import re
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
ALLOWED = {"yaml", "networkx", "catalogue"}
# the parity test compares the vendored structure_tags with the harness's own; it is the only
# place the package touches harness code, and only in a test
PARITY = {("test_tags.py", "common")}


class Boundary(unittest.TestCase):
    def test_imports(self):
        std = set(sys.stdlib_module_names)
        for p in sorted(PKG.rglob("*.py")):
            for node in ast.walk(ast.parse(p.read_text(), str(p))):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module]
                else:
                    continue
                for n in names:
                    top = n.split(".")[0]
                    ok = top in std or top in ALLOWED or (p.name, top) in PARITY
                    self.assertTrue(ok, f"{p.name} imports {n}")

    def test_no_mirror_host_in_package(self):
        mirror = re.search(r"^mirror:\s*(\S+)", (PKG.parent / "sources.yaml").read_text(), re.M).group(1)
        host = mirror.split("/releases/")[0]
        for p in sorted(PKG.rglob("*")):
            if p.is_file() and p.suffix in {".py", ".yaml", ".json"}:
                self.assertNotIn(host, p.read_text(errors="replace"), p.name)


if __name__ == "__main__":
    unittest.main()
