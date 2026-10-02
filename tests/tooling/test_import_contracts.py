"""Architecture policy checks include new modules, imports and hidden cycles."""

from __future__ import annotations

import json
import io
import os
import subprocess
import sys
from pathlib import Path

import grimp
import pytest

from scripts.check_import_contracts import (
    cycle_dependencies,
    differences,
    native_policy,
    ratchet,
)


def graph_with_edges(edges: list[tuple[str, str]]) -> grimp.ImportGraph:
    graph = grimp.ImportGraph()
    graph.add_module("sample")
    for source, target in edges:
        graph.add_module(source)
        graph.add_module(target)
        graph.add_import(importer=source, imported=target)
    return graph


def native_check(
    tmp_path: Path, files: dict[str, str], contract: str
) -> subprocess.CompletedProcess[str]:
    package = tmp_path / "sample"
    package.mkdir()
    (package / "__init__.py").write_text(files.get("__init__", ""))
    for name, body in files.items():
        destination = package / f"{name}.py"
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.parent != package:
            (destination.parent / "__init__.py").touch()
        destination.write_text(body)
    projected = contract.startswith("[importlinter]")
    config = tmp_path / ("imports.ini" if projected else "pyproject.toml")
    config.write_text(
        contract
        if projected
        else '[tool.importlinter]\nroot_package = "sample"\n' + contract
    )
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from importlinter.cli import lint_imports_command; lint_imports_command()",
            "--config",
            str(config),
            "--no-cache",
            "--no-logo",
        ],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )


LAYERS = """
[[tool.importlinter.contracts]]
name = "All modules follow layers"
type = "layers"
containers = ["sample"]
layers = ["high", "low"]
exhaustive = true
unmatched_ignore_imports_alerting = "error"
"""


@pytest.mark.parametrize("body,allowed", [("import sample.low", True), ("", True)])
def test_downward_imports_pass(tmp_path: Path, body: str, allowed: bool) -> None:
    result = native_check(tmp_path, {"high": body, "low": ""}, LAYERS)
    assert (result.returncode == 0) is allowed, result.stdout


@pytest.mark.parametrize(
    "body",
    [
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import sample.high\n",
        "def local_reader():\n    import sample.high\n",
    ],
)
def test_upward_local_type_checking_import_fails(tmp_path: Path, body: str) -> None:
    result = native_check(
        tmp_path,
        {
            "high": "",
            "low": body,
        },
        LAYERS,
    )
    assert result.returncode == 1
    assert "BROKEN" in result.stdout


def test_new_unclassified_module_fails(tmp_path: Path) -> None:
    result = native_check(tmp_path, {"high": "", "low": "", "new": ""}, LAYERS)
    assert result.returncode == 1
    assert "exhaustive" in result.stdout


def test_removed_ignore_must_be_deleted(tmp_path: Path) -> None:
    result = native_check(
        tmp_path,
        {"high": "", "low": ""},
        LAYERS + 'ignore_imports = ["sample.low -> sample.high"]\n',
    )
    assert result.returncode == 1
    assert "No matches for ignored import" in result.stdout


def test_ignored_existing_edge_cannot_hide_new_cycle(tmp_path: Path) -> None:
    old = graph_with_edges([("sample.a", "sample.b"), ("sample.b", "sample.a")])
    current = graph_with_edges(
        [
            ("sample.a", "sample.b"),
            ("sample.b", "sample.a"),
            ("sample.a", "sample.c"),
            ("sample.c", "sample.b"),
        ]
    )
    contract = """
[[tool.importlinter.contracts]]
name = "Existing cycle cut"
type = "acyclic_siblings"
ancestors = ["sample"]
ignore_imports = ["sample.b -> sample.a"]
unmatched_ignore_imports_alerting = "error"
"""
    result = native_check(
        tmp_path,
        {
            "a": "import sample.b\nimport sample.c",
            "b": "import sample.a",
            "c": "import sample.b",
        },
        contract,
    )
    assert result.returncode == 0, result.stdout
    assert differences(
        cycle_dependencies(current, "sample"), cycle_dependencies(old, "sample")
    )


def test_recursive_sibling_cycle_is_detected() -> None:
    graph = graph_with_edges(
        [("sample.sub.a", "sample.sub.b"), ("sample.sub.b", "sample.sub.a")]
    )
    graph.add_module("sample.sub")
    assert len(cycle_dependencies(graph, "sample")) == 2


def test_acyclic_contract_rejects_new_cycle(tmp_path: Path) -> None:
    result = native_check(
        tmp_path,
        {"a": "import sample.b", "b": "import sample.a"},
        '[[tool.importlinter.contracts]]\nname="No cycles"\n'
        'type="acyclic_siblings"\nancestors=["sample"]\n',
    )
    assert result.returncode == 1
    assert "BROKEN" in result.stdout


def test_peer_capabilities_can_depend_on_each_other(tmp_path: Path) -> None:
    result = native_check(
        tmp_path,
        {"high": "", "rdf": "", "validation": "import sample.rdf"},
        LAYERS.replace('["high", "low"]', '["high", "rdf : validation"]'),
    )
    assert result.returncode == 0, result.stdout


def test_resolved_cycle_requires_baseline_removal() -> None:
    assert differences(set(), {"old"}) == ["Remove resolved cycle baseline: old"]


def test_git_baseline_cannot_grow(monkeypatch: pytest.MonkeyPatch) -> None:
    project = (
        '[tool.importlinter]\ncontracts = [{id="layers", ignore_imports=["a -> b"]}]'
    )
    monkeypatch.setattr(
        "scripts.check_import_contracts.git_file",
        lambda _base, path: json.dumps(["old"]) if path.endswith("json") else project,
    )
    assert ratchet("base", {"old"}, {"layers: a -> b"}) == []
    assert (
        len(ratchet("base", {"old", "new"}, {"layers: a -> b", "layers: c -> d"})) == 2
    )


OWNER_POLICY = """
[tool.importlinter]
root_package = "sample"
include_external_packages = true
exclude_type_checking_imports = false
[[tool.importlinter.contracts]]
id = "layers"
name = "Exhaustive owners"
type = "layers"
containers = ["sample"]
layers = ["transport", "runtime : settings", "new : core"]
exhaustive = true
[[tool.importlinter.contracts]]
id = "runtime-adapters"
name = "Only runtime owns adapters"
type = "forbidden"
source_modules = []
forbidden_modules = ["gta", "pymongo", "requests", "sample.settings"]
allow_indirect_imports = true
[[tool.importlinter.contracts]]
id = "core-isolation"
name = "Core imports no project owners"
type = "forbidden"
source_modules = []
forbidden_modules = []
allow_indirect_imports = true
"""


@pytest.mark.parametrize("owner", ["new", "new/child", "core", "core/child", "runtime"])
@pytest.mark.parametrize("target", ["gta", "pymongo", "requests", "sample.settings"])
def test_classified_owners_cannot_bypass_adapter_policy(
    tmp_path: Path, owner: str, target: str
) -> None:
    files = {"transport": "", "runtime": "", "settings": "", "new": "", "core": ""}
    if "/" in owner:
        del files[owner.split("/")[0]]
    files[owner] = (
        f"from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import {target}"
    )
    graph = graph_with_edges([])
    graph.add_module(target)
    for name in files:
        module = "sample."
        for part in name.split("/"):
            module += part
            graph.add_module(module)
            module += "."
    stream = io.StringIO()
    native_policy(OWNER_POLICY, graph).write(stream)
    result = native_check(tmp_path, files, stream.getvalue())
    assert result.returncode == (0 if owner == "runtime" else 1), result.stdout


def test_core_cannot_import_new_project_owner(tmp_path: Path) -> None:
    files = {
        "transport": "",
        "runtime": "",
        "settings": "",
        "new": "",
        "core": "import sample.new",
    }
    graph = graph_with_edges([("sample.core", "sample.new")])
    for name in files:
        graph.add_module("sample." + name)
    stream = io.StringIO()
    native_policy(OWNER_POLICY, graph).write(stream)
    result = native_check(tmp_path, files, stream.getvalue())
    assert result.returncode == 1
    assert "Core imports no project owners BROKEN" in result.stdout


@pytest.mark.parametrize("target", ["gta", "pymongo", "requests", "sample.settings"])
def test_root_initializer_cannot_import_adapters(tmp_path: Path, target: str) -> None:
    files = {
        "transport": "",
        "runtime": "",
        "settings": "",
        "new": "",
        "core": "",
        "__init__": f"import {target}",
    }
    graph = graph_with_edges([("sample", target)])
    for name in files:
        if name != "__init__":
            graph.add_module("sample." + name)
    stream = io.StringIO()
    native_policy(OWNER_POLICY, graph).write(stream)
    result = native_check(tmp_path, files, stream.getvalue())
    assert result.returncode == 1, result.stdout


def test_root_initializer_cannot_reexport_runtime(tmp_path: Path) -> None:
    files = {
        "transport": "",
        "runtime": "",
        "settings": "",
        "new": "",
        "core": "",
        "__init__": "import sample.runtime",
    }
    graph = graph_with_edges([("sample", "sample.runtime")])
    for name in files:
        if name != "__init__":
            graph.add_module("sample." + name)
    contract = (
        OWNER_POLICY
        + """
[[tool.importlinter.contracts]]
id = "root-initializer"
name = "Root remains light"
type = "forbidden"
source_modules = []
forbidden_modules = []
as_packages = false
allow_indirect_imports = true
"""
    )
    stream = io.StringIO()
    native_policy(contract, graph).write(stream)
    result = native_check(tmp_path, files, stream.getvalue())
    assert result.returncode == 1
    assert "Root remains light BROKEN" in result.stdout


@pytest.mark.parametrize(
    "owner",
    [
        "api",
        "app",
        "auth",
        "http_transport.request_logging",
        "worker",
        "cli",
        "routes",
        "new",
        "runtime",
    ],
)
@pytest.mark.parametrize(
    "settings_module", ["application", "deployment", "bootstrap", "sandbox"]
)
def test_settings_owner_policy_preserves_only_existing_entry_points(
    tmp_path: Path, owner: str, settings_module: str
) -> None:
    policy = (
        OWNER_POLICY.replace(
            'layers = ["transport", "runtime : settings", "new : core"]',
            'layers = ["api : app : auth : http_transport : worker : cli : routes : transport", "runtime : settings", "new : core"]',
        )
        + '\n[[tool.importlinter.contracts]]\nid = "settings-boundary"\nname = "Settings owners"\ntype = "forbidden"\nsource_modules = []\nforbidden_modules = ["sample.settings"]\nallow_indirect_imports = true\n'
    )
    # External adapter ownership remains a separate contract.
    policy = policy.replace(', "sample.settings"', "")
    files = {
        name.replace(".", "/"): ""
        for name in (
            "api",
            "app",
            "auth",
            "http_transport.request_logging",
            "worker",
            "cli",
            "routes",
            "transport",
            "runtime",
            "new",
            "core",
        )
    }
    files["settings/" + settings_module] = ""
    target = "sample.settings." + settings_module
    files[owner.replace(".", "/")] = (
        f"from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import {target}"
    )
    graph = graph_with_edges([("sample." + owner, target)])
    graph.add_module("sample.settings")
    for name in files:
        graph.add_module("sample." + name.replace("/", "."))
    stream = io.StringIO()
    native_policy(policy, graph).write(stream)
    result = native_check(tmp_path, files, stream.getvalue())
    allowed = {
        "api",
        "app",
        "auth",
        "http_transport.request_logging",
        "worker",
        "runtime",
    }
    assert result.returncode == (0 if owner in allowed else 1), result.stdout
