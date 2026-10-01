"""Test setup is shared through support modules, not other test modules."""

import ast
from pathlib import Path


def test_tests_do_not_import_other_test_modules() -> None:
    tests_root = Path(__file__).resolve().parents[1]
    violations = []
    for path in tests_root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = (
                    alias.name
                    for alias in node.names
                    if alias.name.startswith("tests.")
                )
            elif isinstance(node, ast.ImportFrom) and (
                node.level
                or node.module == "tests"
                or (node.module or "").startswith("tests.")
            ):
                modules = (f"{node.module or ''}.{alias.name}" for alias in node.names)
            else:
                continue
            for module in modules:
                parts = module.split(".")
                if any(
                    part.startswith("test_") or part.endswith("_test") for part in parts
                ):
                    violations.append(f"{path.relative_to(tests_root)}: {module}")
    assert not violations, "Test-to-test imports:\n" + "\n".join(violations)
