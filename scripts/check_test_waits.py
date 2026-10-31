"""Ratchet test waits: literals below 100 ms pass; other waits need a reasoned entry."""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from ratchet_baseline import Baseline, Key, compare


def python_waits(path: Path) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    aliases = {name: name for name in ("time", "asyncio", "anyio")}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases.update({item.asname or item.name: item.name for item in node.names})
        elif isinstance(node, ast.ImportFrom) and node.module in aliases:
            aliases.update({item.asname or item.name: f"{node.module}.{item.name}" for item in node.names})

    def visit(node: ast.AST, symbol: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbol = f"{symbol}.{node.name}" if symbol != "<module>" else node.name
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func).split(".")
            target = ".".join((aliases.get(name[0], name[0]), *name[1:]))
            if target in {"time.sleep", "asyncio.sleep", "anyio.sleep"}:
                delay = node.args[0] if node.args else next(
                    (item.value for item in node.keywords if item.arg in {"delay", "seconds"}), None
                )
                if not (
                    isinstance(delay, ast.Constant)
                    and isinstance(delay.value, (int, float))
                    and not isinstance(delay.value, bool)
                    and 0 <= delay.value < 0.1
                ):
                    hits.append((symbol, target))
        for child in ast.iter_child_nodes(node):
            visit(child, symbol)

    visit(tree, "<module>")
    return hits


def measure(root: Path) -> Counter[Key]:
    manifest = root / ".gate-tracked-files"
    listing = manifest.read_text(encoding="utf-8") if manifest.exists() else subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True, timeout=30
    ).stdout.decode("utf-8")
    files = [
        path for path in listing.split("\0") if path
        and ("tests" in Path(path).parts or "test" in Path(path).parts
             or Path(path).name.startswith("test_") or ".test." in path or ".spec." in path)
    ]
    counts: Counter[Key] = Counter()
    for path in files:
        if path.endswith(".py"):
            counts.update(("python", path, symbol, kind) for symbol, kind in python_waits(root / path))
    ts_files = [path for path in files if path.endswith((".ts", ".tsx", ".mts", ".cts"))]
    if ts_files:
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("test_waits_ts.mjs")), str(root)],
            input=json.dumps(ts_files), capture_output=True, text=True, check=True, timeout=30
        )
        counts.update(("typescript", hit["path"], hit["symbol"], "setTimeout")
                      for hit in json.loads(result.stdout))
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--tighten", action="store_true")
    args = parser.parse_args()
    baseline = Baseline(
        args.root / "scripts/test_waits_baseline.toml",
        "entries", ("language", "path", "symbol", "kind"), "count"
    )
    counts = measure(args.root)
    changes = compare(counts, baseline.entries, args.tighten)
    if args.tighten:
        baseline.write(counts)
    for change in changes:
        print(f"{':'.join(change.key)}: {change.before} -> {change.after}; "
              "new/growing waits need an entry; reductions need --tighten", file=sys.stderr)
    print(f"Test waits: {counts.total()} wait(s), {len(counts)} entry(s)")
    return int(bool(changes))


if __name__ == "__main__":
    sys.exit(main())
