"""Run native import contracts and ratchet the remaining sibling cycles."""

from __future__ import annotations

import argparse
import configparser
import json
import subprocess
import sys
import tomllib
import tempfile
from pathlib import Path

import grimp

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "tests/tooling/import_cycles.json"


def sibling_projection(graph: grimp.ImportGraph, ancestor: str) -> grimp.ImportGraph:
    """Collapse descendant imports onto their direct sibling owners."""
    projection = grimp.ImportGraph()
    for child in graph.find_children(ancestor):
        projection.add_module(child)
    prefix = ancestor + "."
    for importer in graph.modules:
        if not importer.startswith(prefix):
            continue
        source = prefix + importer[len(prefix) :].split(".")[0]
        for imported in graph.find_modules_directly_imported_by(importer):
            if imported.startswith(prefix):
                target = prefix + imported[len(prefix) :].split(".")[0]
                if source != target:
                    projection.add_import(importer=source, imported=target)
    return projection


def cyclic_sibling_edges(projection: grimp.ImportGraph, ancestor: str) -> set[str]:
    """Keep projected edges whose reverse path closes a cycle."""
    return {
        f"{ancestor}: {source} -> {target}"
        for source in projection.modules
        for target in projection.find_modules_directly_imported_by(source)
        if projection.find_shortest_chain(target, source) is not None
    }


def cycle_dependencies(graph: grimp.ImportGraph, root: str) -> set[str]:
    """Record cyclic sibling dependencies before native exceptions remove edges."""
    cycles: set[str] = set()
    for ancestor in sorted(graph.modules):
        if ancestor != root and not ancestor.startswith(root + "."):
            continue
        projection = sibling_projection(graph, ancestor)
        cycles.update(cyclic_sibling_edges(projection, ancestor))
    return cycles


def native_policy(project: str, graph: grimp.ImportGraph) -> configparser.ConfigParser:
    """Give native contracts every current owner except the composition layer."""
    policy = tomllib.loads(project)["tool"]["importlinter"]
    contracts = policy.pop("contracts")
    layers = next(contract for contract in contracts if contract["id"] == "layers")
    root = layers["containers"][0]
    composition_layer = next(
        layer for layer in layers["layers"] if "runtime" in layer.split(" : ")
    )
    composition = {root + "." + name.strip() for name in composition_layer.split(":")}
    roots = graph.find_children(root)
    for contract in contracts:
        if contract["id"] in {"runtime-adapters", "settings-boundary"}:
            contract["source_modules"] = sorted(
                module
                for module in graph.modules
                if (module == root or module.startswith(root + "."))
                and not any(
                    module == owner or module.startswith(owner + ".")
                    for owner in composition
                )
            )
            if contract["id"] == "settings-boundary":
                # These five entry points already loaded deployment settings before
                # grouping settings under runtime. New owners receive no permission.
                entry_points = {
                    root + "." + name
                    for name in (
                        "api",
                        "app",
                        "auth",
                        "http_transport.request_logging",
                        "worker",
                    )
                }
                contract["source_modules"] = sorted(
                    set(contract["source_modules"]) - entry_points
                )
            forbidden = contract["forbidden_modules"]
            contract["forbidden_modules"] = sorted(
                module
                for module in graph.modules
                if any(
                    module == owner or module.startswith(owner + ".")
                    for owner in forbidden
                )
            )
            contract["as_packages"] = False
        elif contract["id"] == "root-initializer":
            contract["source_modules"] = [root]
            contract["forbidden_modules"] = sorted(
                module for module in graph.modules if module.startswith(root + ".")
            )
        elif contract["id"] == "core-isolation":
            contract["source_modules"] = sorted(roots & {root + ".core"})
            contract["forbidden_modules"] = sorted(roots - {root + ".core"})
    config = configparser.ConfigParser(interpolation=None)
    for section, values in [("importlinter", policy)] + [
        ("importlinter:contract:" + contract["id"], contract) for contract in contracts
    ]:
        config[section] = {
            key: "\n".join(value) if isinstance(value, list) else str(value)
            for key, value in values.items()
            if key != "id"
        }
    return config


def differences(current: set[str], baseline: set[str]) -> list[str]:
    return [
        *(f"New cycle dependency: {edge}" for edge in sorted(current - baseline)),
        *(
            f"Remove resolved cycle baseline: {edge}"
            for edge in sorted(baseline - current)
        ),
    ]


def ignored_imports(project: str) -> set[str]:
    contracts = tomllib.loads(project)["tool"]["importlinter"]["contracts"]
    return {
        f"{contract['id']}: {edge}"
        for contract in contracts
        for edge in contract.get("ignore_imports", [])
    }


def git_file(base: str, path: str) -> str | None:
    result = subprocess.run(
        ["git", "show", f"{base}:{path}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        # Only initial introduction can lack this tracked policy file.
        exists = subprocess.run(
            ["git", "cat-file", "-e", f"{base}^{{commit}}"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if exists.returncode:
            raise ValueError(f"Architecture comparison base is not a commit: {base}")
        return None
    return result.stdout


def ratchet(base: str, cycles: set[str], ignores: set[str]) -> list[str]:
    previous = git_file(base, BASELINE)
    if previous is None:
        return []
    old_cycles = set(json.loads(previous))
    old_project = git_file(base, "pyproject.toml")
    assert old_project is not None
    return [
        *(f"Cycle baseline added: {edge}" for edge in sorted(cycles - old_cycles)),
        *(
            f"Import exception added: {edge}"
            for edge in sorted(ignores - ignored_imports(old_project))
        ),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base", default="HEAD", help="Git commit whose exceptions may only shrink"
    )
    args = parser.parse_args()
    baseline = set(json.loads((ROOT / BASELINE).read_text(encoding="utf-8")))
    graph = grimp.build_graph(
        "datamodel_workflow",
        include_external_packages=True,
        exclude_type_checking_imports=False,
        cache_dir=None,
    )
    current = cycle_dependencies(graph, "datamodel_workflow")
    errors = differences(current, baseline)
    errors += ratchet(
        args.base, baseline, ignored_imports((ROOT / "pyproject.toml").read_text())
    )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        f"Architecture transition baseline: {len(current)} cyclic sibling dependencies remain."
    )
    with tempfile.TemporaryDirectory(prefix="dmw-import-policy-") as directory:
        config_path = Path(directory) / "imports.ini"
        with config_path.open("w", encoding="utf-8") as stream:
            native_policy((ROOT / "pyproject.toml").read_text(), graph).write(stream)
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "from importlinter.cli import lint_imports_command; lint_imports_command()",
                "--config",
                str(config_path),
                "--no-cache",
                "--no-logo",
            ],
            cwd=ROOT,
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
