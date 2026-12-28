"""Whether a script reads a manifest entry only by the names of its keys, seen in its source.

An input record (run_oracles.py inputs_of) leaves out the keys of an entry that say in words why a value differs or
how the judge takes a difference (run_oracles.JUDGED_KEYS), so that a sentence put right makes no value stale. That is
right only for a script that cannot read them. `reads_whole` follows the entries from where the manifest is loaded
through the script and its helpers, call by call, and gives the first place where one goes somewhere this module cannot
follow: walked over key by key, unpacked, written as text, handed to a function of another module, asked by a key that
is not a literal. Such a script keeps the whole entry among its inputs. Unknown means whole.
scripts/unread_keys.py is the other half: it runs the script with other text under the keys left out.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

LOADS = {"load_area": "M", "load_manifest": "M", "manifest_of": "M", "_read_manifest_file": "M", "load_manifest_by_area": "A"}
INNER = {"A": "M", "M": "S", "O": "B"}          # areas > entries > one entry (S) > its tools (O) > one tool's block (B)
KEYS_ONLY = {"list", "sorted", "set", "len", "bool", "isinstance", "tuple", "frozenset", "iter", "enumerate"}


class Whole(Exception):
    """An entry leaves what can be followed."""


class _Module:
    def __init__(self, path: Path):
        self.path = path
        self.tree = ast.parse(path.read_text())
        self.names: dict[str, str] = {}         # what the module's global names hold


class _Follow:
    """The levels (A, M, S, O, B) of names, parameters and results, to a fixed point over all sources."""

    def __init__(self, paths: list[Path]):
        self.modules = [_Module(p) for p in paths]
        self.functions: dict[str, list] = {}
        for m in self.modules:
            for f in ast.walk(m.tree):
                if isinstance(f, (ast.FunctionDef, ast.Lambda)):
                    f.names, f.returns_, f.module = {}, None, m
                if isinstance(f, ast.FunctionDef):
                    self.functions.setdefault(f.name, []).append(f)
        for f in self.functions.get("cell", []):        # unit.py's loop asks cell(variant, spec, fixture)
            if len(f.args.args) >= 2:
                f.names[f.args.args[1].arg] = "S"

    def run(self) -> None:
        while True:
            self.changed = False
            for m in self.modules:
                self.at, self.scopes, self.fn = m, [m.names], None
                self.block(m.tree.body)
            if not self.changed:
                return

    def called(self, f) -> list:
        """The functions of these sources a call can mean: those of the module it names, else those of its own module,
        else every one of that name."""
        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
        found = self.functions.get(name, [])
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            of = [x for x in found if x.module.path.stem == f.value.id]
        else:
            of = [x for x in found if x.module is self.at]
        return of or found

    def whole(self, node, why: str):
        raise Whole(f"{self.at.path.name}:{getattr(node, 'lineno', 0)}: {why}")

    def hold(self, table: dict, name: str, level: str | None, node) -> None:
        if level is None or table.get(name) == level:
            return
        if name in table:
            self.whole(node, f"`{name}` holds two kinds of thing")
        table[name] = level
        self.changed = True

    # -- statements
    def block(self, body) -> None:
        for s in body:
            self.statement(s)

    def statement(self, s) -> None:
        if isinstance(s, ast.FunctionDef):
            for d in [*s.args.defaults, *[k for k in s.args.kw_defaults if k], *s.decorator_list]:
                self.plain(d)
            keep, self.fn = self.fn, s
            self.scopes.append(s.names)
            self.block(s.body)
            self.scopes.pop()
            self.fn = keep
        elif isinstance(s, ast.ClassDef):
            self.block(s.body)
        elif isinstance(s, ast.Return):
            level = self.level(s.value) if s.value else None
            if level and self.fn is None:
                self.whole(s, "returned from no function")
            if level and self.fn.returns_ != level:
                if self.fn.returns_ or level.startswith("items"):
                    self.whole(s, "a result of two kinds")
                self.fn.returns_, self.changed = level, True
        elif isinstance(s, (ast.Assign, ast.AnnAssign)):
            level = self.level(s.value) if s.value else None
            for t in s.targets if isinstance(s, ast.Assign) else [s.target]:
                self.store(t, level, s)
        elif isinstance(s, ast.For):
            self.over(s.target, s.iter)
            self.block(s.body)
            self.block(s.orelse)
        else:
            for child in ast.iter_child_nodes(s):
                self.child(child)

    def child(self, node) -> None:
        if isinstance(node, ast.stmt):
            self.statement(node)
        elif isinstance(node, ast.expr):
            self.level(node) if isinstance(node, ast.Name) else self.plain(node)
        else:
            for c in ast.iter_child_nodes(node):
                self.child(c)

    def store(self, target, level, node) -> None:
        if isinstance(target, ast.Name):
            self.hold(self.scopes[-1], target.id, level, node)
        elif level is None:
            for c in ast.walk(target):
                if isinstance(c, ast.Subscript):
                    self.plain(c.slice)
        elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and level in ("S", "M"):
            self.hold(self.scopes[-1], target.value.id, "M" if level == "S" else "A", node)
        else:
            self.whole(node, "an entry is stored where it is not followed")

    def over(self, target, it) -> None:
        """A `for` over `it`: over the pairs or the values of a table of entries, or over its keys."""
        level = self.level(it)
        if level is None or level in ("A", "M", "O"):     # their keys: names of areas, entries, tools
            return
        kind, _, inner = level.partition(" ")
        if kind == "values":
            self.store(target, inner, it)
        elif kind == "items" and isinstance(target, ast.Tuple) and len(target.elts) == 2:
            self.store(target.elts[1], inner, it)
        else:
            self.whole(it, "an entry is walked over")

    # -- expressions
    def plain(self, node) -> None:
        level = self.level(node)
        if level:
            self.whole(node, "an entry is used whole")

    def lookup(self, name: str) -> str | None:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def key(self, level: str, key, node) -> str | None:
        if level in INNER:
            self.plain(key)
            return INNER[level]
        if level not in ("S", "B"):
            self.whole(node, "pairs asked by a key")
        if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
            self.whole(node, "asked by a key that is not a literal")
        return "O" if level == "S" and key.value == "oracles" else None

    def level(self, node) -> str | None:
        if isinstance(node, ast.Name):
            return self.lookup(node.id)
        if isinstance(node, ast.Subscript):
            of = self.level(node.value)
            if of:
                return self.key(of, node.slice, node)
            self.plain(node.slice)
            return None
        if isinstance(node, (ast.BoolOp, ast.IfExp)):
            if isinstance(node, ast.IfExp):
                self.test(node.test)
                values = [node.body, node.orelse]
            else:
                values = node.values
            found = {self.level(v) for v in values} - {None}
            if len(found) > 1:
                self.whole(node, "one of two kinds")
            return found.pop() if found else None
        if isinstance(node, ast.Compare):
            self.test(node)
            return None
        if isinstance(node, ast.UnaryOp):
            self.level(node.operand)
            return None
        if isinstance(node, ast.Call):
            return self.call(node)
        if isinstance(node, ast.Lambda):
            self.scopes.append(node.names)
            self.plain(node.body)
            self.scopes.pop()
            return None
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            self.scopes.append(getattr(node, "names", None) or {})
            node.names = self.scopes[-1]
            for g in node.generators:
                self.over(g.target, g.iter)
                for c in g.ifs:
                    self.test(c)
            out = None
            if isinstance(node, ast.DictComp):
                self.plain(node.key)
                out = {None: None, "S": "M", "B": "O", "M": "A"}.get(self.level(node.value), "?")
                if out == "?":
                    self.whole(node, "entries gathered")
            else:
                self.plain(node.elt)
            self.scopes.pop()
            return out
        for c in ast.iter_child_nodes(node):
            if isinstance(c, ast.expr):
                self.plain(c)
            else:
                self.child(c)
        return None

    def test(self, node) -> None:
        """A condition: that an entry is there, or holds a key of this name."""
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op, right = node.ops[0], node.comparators[0]
            if isinstance(op, (ast.Is, ast.IsNot)):
                self.level(node.left)
                self.level(right)
                return
            if isinstance(op, (ast.In, ast.NotIn)):
                self.plain(node.left)
                level = self.level(right)
                if level in ("S", "B"):
                    self.key(level, node.left, node)
                elif level and level not in INNER:
                    self.whole(node, "looked for among entries")
                return
            self.plain(node.left)
            self.plain(right)
            return
        if isinstance(node, ast.Compare):
            for c in (node.left, *node.comparators):
                self.plain(c)
            return
        self.level(node)

    def call(self, node) -> str | None:
        f = node.func
        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
        if isinstance(f, ast.Attribute):
            of = self.level(f.value)
            if of:
                if name in ("get", "pop") and node.args:
                    for a in node.args[1:]:
                        self.level(a)
                    return self.key(of, node.args[0], node)
                if of in INNER and name in ("items", "values"):
                    return f"{name} {INNER[of]}"
                if of in INNER and name == "keys":
                    return None
                if of in ("A", "M") and name == "update" and len(node.args) == 1 and self.level(node.args[0]) == of:
                    return None
                self.whole(node, f"an entry's .{name}")
        elif not isinstance(f, ast.Name):
            self.plain(f)
        if name in LOADS:
            for a in node.args:
                self.plain(a)
            self.arguments(node)
            return LOADS[name]
        args = [*node.args, *[k.value for k in node.keywords]]
        levels = [self.level(a.value if isinstance(a, ast.Starred) else a) for a in args]
        if not any(levels):
            return self.result(f)
        if name == "update" and isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and levels == ["M"]:
            self.hold(self.scopes[-1], f.value.id, "M", node)
            return None
        if isinstance(f, ast.Name) and name in KEYS_ONLY and name not in self.functions:
            if all(x is None or x in INNER for x in levels) or name in ("bool", "isinstance"):
                return None
            if name == "sorted" and len(node.args) == 1 and levels[0]:
                for k in node.keywords:
                    if k.arg == "key":
                        self.whole(node, "entries sorted by a function")
                return levels[0]
        if name not in self.functions:
            self.whole(node, f"an entry is handed to {name or 'a function'} of another module")
        self.arguments(node)
        return self.result(f)

    def result(self, f) -> str | None:
        found = {x.returns_ for x in self.called(f)} - {None}
        return found.pop() if found else None

    def arguments(self, node) -> None:
        for fn in self.called(node.func):
            params = [a.arg for a in [*fn.args.posonlyargs, *fn.args.args]]
            if params[:1] == ["self"]:
                params = params[1:]
            for i, a in enumerate(node.args):
                level = self.level(a.value if isinstance(a, ast.Starred) else a)
                if not level:
                    continue
                if isinstance(a, ast.Starred) or i >= len(params) or level.startswith(("items", "values")):
                    self.whole(node, "an entry is handed on in a way that is not followed")
                self.hold(fn.names, params[i], level, node)
            for k in node.keywords:
                level = self.level(k.value)
                if level and k.arg is None:
                    self.whole(node, "an entry is unpacked into arguments")
                if level:
                    self.hold(fn.names, k.arg, level, node)


# R: the names that hold the manifest, an entry or a tool's block, and what may be done with them.
R_WORD = r"(?<![A-Za-z0-9._$\"'])"
R_BOUND = re.compile(R_WORD + r"([A-Za-z.][A-Za-z0-9._]*)\s*<-\s*(?:[A-Za-z.][A-Za-z0-9._]*\$oracles\s*(?:\[\[[^]\n]*\]\]|\$[A-Za-z0-9._]+)[ \t]*(?=[\n;}]|$)|manifest\s*\[\[[^]\n]*\]\][ \t]*(?=[\n;}]|$))")
R_CALLED = re.compile(r"([A-Za-z.][A-Za-z0-9._]*)\s*<-\s*function\s*\(([^)]*)\)")


def _r_code(text: str) -> str:
    """The text without comments (a # inside a string stays)."""
    return "\n".join(re.match(r"(?:[^#\"']|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')*", ln).group(0) for ln in text.splitlines())


def _r_held(codes) -> set[str]:
    """The names that hold an entry or a tool's block: given by the loop, taken from the manifest, or a copy of one."""
    held = {"spec", "ospec"} | {m.group(1) for c in codes for m in R_BOUND.finditer(c)}
    copy = R_WORD + r"([A-Za-z.][A-Za-z0-9._]*)\s*<-\s*(?:" + "|".join(map(re.escape, sorted(held))) + r")[ \t]*(?=[\n;}]|$)"
    return held | {m.group(1) for c in codes for m in re.finditer(copy, c)}


def _r_whole(paths: list[Path]) -> str | None:
    codes = {p: _r_code(p.read_text()) for p in paths}
    functions = {m.group(1) for c in codes.values() for m in R_CALLED.finditer(c)} | {"compute"}
    held = _r_held(codes.values())
    for p, c in codes.items():
        for m in re.finditer(R_WORD + r"manifest(?![A-Za-z0-9._])", c):
            if not (re.match(r"\s*(\[\[|<-|\[grepl\()", c[m.end():]) or re.search(r"names\($", c[:m.start()])):
                return f"{p.name}:{c.count(chr(10), 0, m.start()) + 1}: `manifest` is used whole"
        for m in re.finditer(R_WORD + r"(" + "|".join(map(re.escape, sorted(held))) + r")(?![A-Za-z0-9._])", c):
            if not _r_may(c, m.start(), m.end(), functions, m.group(1)):
                line = c.count("\n", 0, m.start()) + 1
                return f"{p.name}:{line}: `{m.group(1)}` is used whole"
    return None


def _r_may(c: str, a: int, b: int, functions: set[str], name: str) -> bool:
    after, before = c[b:b + 60], c[:a]
    if re.match(r"\s*<-", after) or re.match(r"\s*=[^=]", after) and not re.match(r"\s*=\s*spec", after):
        return True                                     # bound here (what it is bound to is another occurrence)
    if re.match(r"\$oracles\b", after):
        return bool(re.match(r"\$oracles\s*(\$|\[\[)", after)) or before.rstrip().endswith("names(")
    if re.match(r"\$[A-Za-z]", after):
        return True
    if re.search(r"<-[ \t]*$", before) and re.match(r"[ \t]*([\n;}]|$)", after):
        return True                                     # copied, and the copy followed
    depth, i = 0, a - 1                                 # the call whose argument it is
    while i >= 0:
        if c[i] in ")]}":
            depth += 1
        elif c[i] in "([{":
            if depth == 0:
                break
            depth -= 1
        i -= 1
    if i < 0 or c[i] != "(":
        return False
    callee = re.search(r"([A-Za-z.][A-Za-z0-9._]*|\"[a-z]+\"[^()]*\))\s*$", c[:i])
    called = callee.group(1) if callee else ""
    alone = re.match(r"\s*[,)]", after) and re.search(r"[,(]\s*$", before)
    return bool(alone) and (called in functions or called in ("function", "is.null")
                            or bool(re.search(r"get\(\"applies\", envir = env\)\s*$", c[:i])))


def names(path: Path, keys: tuple[str, ...]) -> set[str]:
    """Those of `keys` that a source names where a program could ask for them, comments and docstrings aside."""
    text = path.read_text(errors="replace")
    if path.suffix == ".py":
        return {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and n.value in keys}
    if path.suffix == ".R":
        code = _r_code(text)
        held = "|".join(map(re.escape, sorted(_r_held([code]))))
        asked = set(re.findall(r"[\"'`$]([A-Za-z_]+)\b", code))
        # R's `$` also takes the beginning of a name: `o$undefined` gives `undefined_reason` where no other key fits
        begun = {x for x in re.findall(rf"(?:\b(?:{held})|\]\])\$([A-Za-z_]+)", code)}
        return {k for k in keys if k in asked or any(k.startswith(x) for x in begun)}
    return {k for k in keys if re.search(rf"\b{k}\b", text)}


def reads_whole(paths: list[Path]) -> str | None:
    """Where a script (its file and those of its helpers) lets an entry out of sight, or None."""
    if any(p.suffix == ".R" for p in paths):
        return _r_whole([p for p in paths if p.suffix == ".R"])
    for p in paths:         # a manifest file opened here and not by common.py is not followed at all
        if p.suffix == ".py" and p.name != "common.py" and re.search(r"^\s*(import|from) yaml\b|\bMANIFEST_DIR\b|\bmanifest_files\b|[\"']manifest[\"'/]", p.read_text(), re.M):
            return f"{p.name}: opens manifest files itself"
    try:
        _Follow([p for p in paths if p.suffix == ".py"]).run()
    except Whole as at:
        return str(at)
    return None
