"""Ratchet Ruff findings by function, without suppressing later growth.

Every allowance needs a recorded reason. --update only removes or lowers existing
ceilings; adding a reviewed exception requires editing the baseline.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / ".quality" / "complexity.json"
RULES = "C901,PLR0912,PLR0915,BLE001,ERA001"


class Ceiling(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    maximum: int = Field(ge=1)
    reason: str = Field(min_length=1)


class Finding(BaseModel):
    filename: str
    code: str
    message: str
    location: dict[str, int]


def _functions(tree: ast.AST, prefix: str = "") -> list[tuple[int, int, str]]:
    scopes: list[tuple[int, int, str]] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = f"{prefix}.{node.name}" if prefix else node.name
            if not isinstance(node, ast.ClassDef):
                scopes.append((node.lineno, node.end_lineno or node.lineno, name))
            scopes.extend(_functions(node, name))
        else:
            scopes.extend(_functions(node, prefix))
    return scopes


def finding_key(finding: Finding, root: Path) -> tuple[str, int]:
    path = Path(finding.filename)
    source = path.read_text(encoding="utf-8")
    row = finding.location["row"]
    owners = [
        scope for scope in _functions(ast.parse(source)) if scope[0] <= row <= scope[1]
    ]
    owner = (
        min(owners, key=lambda scope: scope[1] - scope[0])[2] if owners else "<module>"
    )
    key = f"{path.relative_to(root).as_posix()}:{owner}:{finding.code}"
    metric = re.search(r"\((\d+) > \d+\)", finding.message)
    if metric is not None:
        return key, int(metric[1])
    # Different catches/comments cannot spend an unrelated existing allowance.
    line = source.splitlines()[row - 1].strip()
    fingerprint = hashlib.sha256(line.encode()).hexdigest()[:16]
    return f"{key}:{fingerprint}", 1


def measure(root: Path = ROOT) -> dict[str, int]:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "src",
            "--ignore-noqa",
            "--select",
            RULES,
            "--output-format",
            "json",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    findings = TypeAdapter(list[Finding]).validate_json(result.stdout)
    measurements: Counter[str] = Counter()
    factory_metrics: dict[tuple[str, int], dict[str, int]] = {}
    for finding in findings:
        key, amount = finding_key(finding, root)
        if finding.code in {"C901", "PLR0915"}:
            factory = _router_factory_at(finding)
            if factory is not None:
                owner = (finding.filename, factory.lineno)
                if owner not in factory_metrics:
                    factory_metrics[owner] = _factory_body_metrics(factory, root)
                amount = factory_metrics[owner].get(finding.code, 0)
        if not amount:
            continue
        measurements[key] += amount
    return dict(sorted(measurements.items()))


def _router_factory_at(
    finding: Finding,
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """Identify a router's assembly function, never a registered endpoint."""
    tree = ast.parse(Path(finding.filename).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.lineno != finding.location["row"]:
            continue
        for statement in node.body:
            if (
                isinstance(statement, ast.Assign)
                and isinstance(statement.value, ast.Call)
                and isinstance(statement.value.func, ast.Name)
                and statement.value.func.id == "APIRouter"
                and any(
                    isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                    for item in node.body
                )
            ):
                return node
    return None


class _AssemblyBody(ast.NodeTransformer):
    """Remove separately checked callable bodies from the assembly metric."""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.Pass:
        return ast.copy_location(ast.Pass(), node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.Pass:
        return ast.copy_location(ast.Pass(), node)


def _factory_body_metrics(
    factory: ast.FunctionDef | ast.AsyncFunctionDef,
    root: Path,
) -> dict[str, int]:
    """Use Ruff's rules for actual assembly flow, excluding nested handler totals.

    The original source pass still checks every nested handler independently.
    Conditions, loops and effects in the factory itself remain in this pass.
    """
    assembly = deepcopy(factory)
    transform = _AssemblyBody()
    assembly.body = [transform.visit(statement) for statement in assembly.body]
    assembly.decorator_list = []
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--ignore-noqa",
            "--select",
            "C901,PLR0915",
            "--output-format",
            "json",
            "--stdin-filename",
            "router.py",
            "-",
        ],
        cwd=root,
        input=ast.unparse(assembly),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    findings = TypeAdapter(list[Finding]).validate_json(result.stdout)
    return {
        finding.code: int(match[1])
        for finding in findings
        if (match := re.search(r"\((\d+) > \d+\)", finding.message)) is not None
    }


def regressions(current: dict[str, int], baseline: dict[str, Ceiling]) -> list[str]:
    return [
        f"{key}: {amount} exceeds {baseline[key].maximum if key in baseline else 0}"
        for key, amount in current.items()
        if key not in baseline or amount > baseline[key].maximum
    ]


def reduced_baseline(
    current: dict[str, int], baseline: dict[str, Ceiling]
) -> dict[str, Ceiling]:
    errors = regressions(current, baseline)
    if errors:
        raise ValueError("Cannot add or raise ceilings:\n" + "\n".join(errors))
    return {
        key: ceiling.model_copy(update={"maximum": current[key]})
        for key, ceiling in baseline.items()
        if key in current
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--update", action="store_true", help="remove resolved/lower improved ceilings"
    )
    args = parser.parse_args()
    baseline = TypeAdapter(dict[str, Ceiling]).validate_json(
        BASELINE.read_text(encoding="utf-8")
    )
    current = measure()
    errors = regressions(current, baseline)
    if errors:
        print("\n".join(errors))
        return 1
    reduced = reduced_baseline(current, baseline)
    if args.update:
        BASELINE.write_text(
            json.dumps(
                {key: value.model_dump() for key, value in reduced.items()},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    elif reduced != baseline:
        print(
            "Resolved/improved ceilings must be removed: python scripts/check_complexity.py --update"
        )
        return 1
    print(
        f"Complexity ratchet passed; {len(current)} reviewed exception entries remain."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
