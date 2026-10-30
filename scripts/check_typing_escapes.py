# ruff: noqa: S603, S607, T201, TID251
# Fixed git/node commands and CLI output; JSON transport must stay standard-library only.
"""Keep product code explicitly typed: no new typing escapes; the baseline only shrinks.

Johannes's typing contract and AGENTS.md's ratchet-baselines rule: each existing
(language, path, enclosing symbol, kind) has a count and a seam-specific reason.
Growth fails; reductions must be recorded with --tighten. Only tracked product
source is read. Python uses ast/tokenize; TypeScript uses the installed compiler
parser through typing_escapes_ts.mjs for as-unknown-as only; ESLint owns the other
TS kinds. Python cast/type-ignore remain here; explicit Any is SDK-only and this
kind goes once PK-5 puts the SDK under strict mypy. Quoted annotations are excluded with
other strings, as in the original quality inventory. Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

type Key = tuple[str, str, str, str]
IGNORE = re.compile(r"#\s*(?:type|pyright)\s*:\s*ignore\b", re.IGNORECASE)
SKIPPED = {"node_modules", ".venv", "dist", "hosted-sources", "__pycache__", "generated"}
# server/pyproject.toml:133-141 and justfile check-tool-* own Any elsewhere via strict mypy.
ANY_SCOPE = "connector/tool-sdk/python/"
MISSING_TYPESCRIPT = "needs the frontend's packages: run `npm --prefix frontend ci`"


def product(path: str) -> bool:
    """The quality inventory's product scope, excluding tests and verification tools."""
    parts, name = path.split("/"), path.rsplit("/", 1)[-1]
    if SKIPPED.intersection(parts) or {"test", "tests", "__tests__"}.intersection(parts):
        return False
    if (
        name.startswith("test_")
        or name.endswith(("_test.py", "Fixtures.ts"))
        or ".test." in name
        or ".spec." in name
        or name == "conftest.py"
    ):
        return False
    return path.startswith(
        (
            "server/src/",
            "server/seed/library/items/tools/",
            ANY_SCOPE,
            "connector/src/",
            "frontend/src/",
        )
    ) or (
        len(parts) > 2
        and parts[0] == "tools"
        and parts[1] not in {"nrese-check-ab", "ontology-slice-eval"}
    )


def python_escapes(path: Path) -> list[tuple[str, str]]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    nodes = list(ast.walk(tree))
    imported = {
        kind: {
            a.asname or a.name
            for n in nodes
            if isinstance(n, ast.ImportFrom) and n.module in {"typing", "typing_extensions"}
            for a in n.names
            if a.name == kind
        }
        for kind in (
            "Any",
            "cast",
            "TypeAlias",
            "TypeVar",
            "ParamSpec",
            "TypeVarTuple",
            "NewType",
            "TypeAliasType",
            "TypedDict",
            "NamedTuple",
        )
    }
    modules = {
        a.asname or a.name
        for n in nodes
        if isinstance(n, ast.Import)
        for a in n.names
        if a.name in {"typing", "typing_extensions"}
    }

    def refers(node: ast.AST, kind: str) -> bool:
        return (isinstance(node, ast.Name) and node.id in imported[kind]) or (
            isinstance(node, ast.Attribute)
            and node.attr == kind
            and isinstance(node.value, ast.Name)
            and node.value.id in modules
        )

    roots: list[ast.AST] = []
    for node in nodes:
        if isinstance(node, (ast.arg, ast.AnnAssign)) and node.annotation is not None:
            roots.append(node.annotation)
        if isinstance(node, ast.AnnAssign) and node.value and refers(node.annotation, "TypeAlias"):
            roots.append(node.value)
        if isinstance(node, (ast.TypeVar, ast.ParamSpec, ast.TypeVarTuple)):
            roots.extend(ast.iter_child_nodes(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            roots.append(node.returns)
        if isinstance(node, ast.TypeAlias):
            roots.append(node.value)
        if isinstance(node, ast.ClassDef):
            roots.extend(node.bases)
        if isinstance(node, ast.Assign) and isinstance(
            node.value, (ast.Name, ast.Attribute, ast.Subscript, ast.BinOp)
        ):
            roots.append(node.value)
        if isinstance(node, ast.Call) and node.args and refers(node.func, "cast"):
            roots.append(node.args[0])
        if isinstance(node, ast.Call) and any(
            refers(node.func, kind) for kind in imported if kind not in {"Any", "cast", "TypeAlias"}
        ):
            roots.extend(node.args[1:])
            roots.extend(k.value for k in node.keywords if k.arg in {"bound", "default", "value"})
    type_nodes = {id(n) for root in roots for n in ast.walk(root)}
    symbols: dict[int, str] = {}
    scopes: list[tuple[int, int, str]] = []

    def visit(node: ast.AST, symbol: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbol = f"{symbol}.{node.name}" if symbol != "<module>" else node.name
            start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
            scopes.append((start, node.end_lineno or node.lineno, symbol))
        symbols[id(node)] = symbol
        for child in ast.iter_child_nodes(node):
            visit(child, symbol)

    visit(tree, "<module>")
    hits = [(symbols[id(n)], "any") for n in nodes if id(n) in type_nodes and refers(n, "Any")]
    hits.extend(
        (symbols[id(n)], "cast")
        for n in nodes
        if isinstance(n, ast.Call) and refers(n.func, "cast")
    )
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT and IGNORE.search(token.string):
            symbol = next(
                (s for start, end, s in reversed(scopes) if start <= token.start[0] <= end),
                "<module>",
            )
            hits.append((symbol, "type-ignore"))
    return hits


def measure(root: Path) -> Counter[Key]:
    # Gate archive protocol; the fixture uses the writer's constant to check this seam.
    manifest = root / ".gate-tracked-files"
    listing = (
        manifest.read_text(encoding="utf-8")
        if manifest.is_file()
        else subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True
        ).stdout.decode("utf-8")
    )
    files = [p for p in listing.split("\0") if p and product(p)]
    counts: Counter[Key] = Counter()
    for path in files:
        if path.endswith(".py"):
            counts.update(
                ("python", path, symbol, kind)
                for symbol, kind in python_escapes(root / path)
                if kind != "any" or path.startswith(ANY_SCOPE)
            )
    ts_files = [
        p
        for p in files
        if p.startswith(("frontend/src/", "connector/src/"))
        and p.endswith((".ts", ".tsx", ".mts", ".cts"))
    ]
    if ts_files:
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("typing_escapes_ts.mjs")), str(root)],
            input=json.dumps(ts_files),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 2:
            raise SystemExit(MISSING_TYPESCRIPT)
        result.check_returncode()
        escapes: list[dict[str, str]] = json.loads(result.stdout)
        counts.update(("typescript", e["path"], e["symbol"], e["kind"]) for e in escapes)
    return counts


@dataclass(frozen=True)
class Baselined:
    count: int
    reason: str


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--tighten", action="store_true", help="lower/remove entries; never raise")
    args = parser.parse_args()
    path = args.root / "scripts/typing_escapes_baseline.toml"
    original = path.read_text(encoding="utf-8")
    baseline: dict[Key, Baselined] = {}
    for e in tomllib.loads(original).get("entries", []):
        key = (e["language"], e["path"], e["symbol"], e["kind"])
        if (
            key in baseline
            or not e["reason"].strip()
            or type(e["count"]) is not int
            or e["count"] < 1
        ):
            parser.error(f"invalid or duplicate baseline entry: {key}")
        baseline[key] = Baselined(e["count"], e["reason"])
    counts = measure(args.root)
    problems: list[str] = []
    for key in sorted(counts.keys() | baseline.keys()):
        actual, listed = counts[key], baseline.get(key)
        label = ":".join(key)
        if listed is None:
            problems.append(f"{label}: new escape ({actual})")
        elif actual > listed.count:
            problems.append(f"{label}: grew {listed.count} -> {actual}")
        elif actual < listed.count and not args.tighten:
            problems.append(f"{label}: {listed.count} -> {actual}; run with --tighten")
    if args.tighten and not problems:
        blocks = [line for line in original.splitlines() if line.startswith("#")]
        for key, listed in sorted(baseline.items()):
            if count := counts[key]:
                fields = zip(("language", "path", "symbol", "kind"), key, strict=True)
                blocks.append(
                    "\n[[entries]]\n"
                    + "\n".join(f"{k} = {json.dumps(v)}" for k, v in fields)
                    + f"\ncount = {count}\nreason = {json.dumps(listed.reason)}"
                )
        path.write_text("\n".join(blocks) + "\n", encoding="utf-8")
    print(f"Typing escapes: {counts.total()} escape(s)")
    for (language, file, symbol, kind), count in sorted(counts.items()):
        print(f"{count:>3} {language} {file} {symbol} {kind}")
    for problem in problems:
        print(problem, file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
