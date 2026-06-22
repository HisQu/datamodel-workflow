from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "select-local-instance.py"
SPEC = importlib.util.spec_from_file_location("select_local_instance", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_discovers_legacy_env_instance_with_ontology_version(tmp_path: Path) -> None:
    current = tmp_path / "MEPHISTO"
    project = current / "datamodel-workflow"
    legacy = tmp_path / "legacy"
    (project / ".git").mkdir(parents=True)
    (legacy / "Ontology-Development").mkdir(parents=True)
    (project / ".env").write_text(
        f'LOCAL_ONTOLOGY_PATH="{legacy}/Ontology-Development/reasoned.ttl"\n'
        'LOCAL_ONTOLOGY_VERSION="2.3"\n',
        encoding="utf-8",
    )

    instances, registry = MODULE.discover_instances(project)

    assert instances[legacy.resolve()] == "2.3"
    assert current.resolve() in instances
    assert registry == project / ".git" / MODULE.REGISTRY_NAME


def test_unrelated_env_does_not_assign_version_to_workspace(tmp_path: Path) -> None:
    current = tmp_path / "MEPHISTO"
    project = current / "datamodel-workflow"
    other = tmp_path / "other"
    (project / ".git").mkdir(parents=True)
    (current / "Ontology-Development").mkdir()
    (other / "Ontology-Development").mkdir(parents=True)
    (project / ".env").write_text(
        f'LOCAL_ONTOLOGY_PATH="{other}/Ontology-Development/reasoned.ttl"\n'
        'LOCAL_ONTOLOGY_VERSION="3.0"\n',
        encoding="utf-8",
    )

    instances, _ = MODULE.discover_instances(project)

    assert instances[current.resolve()] == ""
    assert instances[other.resolve()] == "3.0"


def test_registry_round_trip(tmp_path: Path) -> None:
    registry = tmp_path / "instances.json"
    workspace = tmp_path / "instance"
    workspace.mkdir()

    MODULE.save_registry(registry, {workspace: "2.1"})

    assert MODULE.load_registry(registry) == {workspace.resolve(): "2.1"}


def test_normalizes_version_prefix() -> None:
    assert MODULE.normalize_version("v2.4") == "2.4"
    assert MODULE.normalize_version("2.4") == "2.4"
