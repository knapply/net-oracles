"""No module under runner/ except config.py may read the process environment."""
import ast
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = {"environ", "environb", "getenv", "getenvb", "putenv", "unsetenv"}


def offenders(root=ROOT):
    bad = []
    for base, _, files in os.walk(root):
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(base, f)
            if os.path.relpath(path, root) == "config.py":
                continue
            with open(path) as fh:
                tree = ast.parse(fh.read(), path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr in NAMES:
                    bad.append(f"{path}:{node.lineno}: .{node.attr}")
                elif isinstance(node, ast.Name) and node.id in NAMES:
                    bad.append(f"{path}:{node.lineno}: {node.id}")
                elif isinstance(node, ast.ImportFrom) and node.module == "os" and \
                        any(a.name in NAMES for a in node.names):
                    bad.append(f"{path}:{node.lineno}: from os import ...")
    return bad


class EnvironTests(unittest.TestCase):
    def test_only_config_reads_the_environment(self):
        self.assertEqual(offenders(), [])

    def test_the_scan_catches_a_read(self):
        import tempfile
        d = tempfile.mkdtemp()
        for i, src in enumerate(("import os\nx = os.environ['A']\n", "import os\nx = os.getenv('A')\n",
                                 "from os import environ\n")):
            with open(os.path.join(d, f"m{i}.py"), "w") as f:
                f.write(src)
        self.assertEqual(len(offenders(d)), 3)

    def test_allowlist(self):
        from runner import config
        config.env("PATH")
        with self.assertRaises(KeyError):
            config.env("SECRET_TOKEN")


if __name__ == "__main__":
    unittest.main()
