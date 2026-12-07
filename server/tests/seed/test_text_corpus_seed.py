"""The text-corpus seed (`server/seed/text-corpus`), offline: a folder of any text documents
goes into the corpus through the DMW library's "Ingest text documents", a reviewed Python
tool and a curator, cut by segmentation rules that are the project's own reviewed artifact,
and a generic starter annotates it.

Every item parses as the kind its folder names; the definitions are canonical, pinned to
current versions and pass W-12's cross-item checks; the rules artifact is the converter's
defaults; the seed pins the library and binds every role the Workflow reads to its own
items (PG-5, F16); the tool pins the converter version tools/text-corpus declares; its
documents are the files of the bound source version, staged for the run (content.md D-18),
and go into the Thread's corpus as a proposal; no item ID is another seed's.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.tools import ToolContent, ToolRuntime
from dmw.content.process.value_kinds import ValueKind
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, layer_items
from tests.seed.seed_files import content_defaults, declared_item_id

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "text-corpus"
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
LIBRARY_ITEMS: Final = SEED_DIRECTORY.parent / "library" / "items"
CONVERTER_DIRECTORY: Final = SEED_DIRECTORY.parents[2] / "tools" / "text-corpus"


def _definition(relative: str, layer: Path = ITEMS_DIRECTORY) -> object:
    return parse_definition((layer / relative).read_bytes()).content


def _library_definition(relative: str) -> object:
    return _definition(relative, LIBRARY_ITEMS)


def test_the_segmentation_rules_are_the_converters_defaults() -> None:
    artifact = _definition("artifacts/segmentation-rules.json")
    assert isinstance(artifact, ArtifactContent)
    assert artifact.schema_name == "dmw-text-segmentation/1"
    defaults = CONVERTER_DIRECTORY / "dmw_text_corpus" / "default_rules.json"
    assert artifact.content == json.loads(defaults.read_text(encoding="utf-8"))


def test_definitions_pass_the_cross_item_checks() -> None:
    items = layer_items(ITEMS_DIRECTORY)
    contents = definitions_of(items)
    edited = [
        EditedDefinition(edit_index=index, item_id=reference.item_id, content=content)
        for index, (reference, content) in enumerate(contents.items())
    ]
    existing = {(item.kind, item.version.reference.item_id) for item in items}

    def resolve(reference: VersionRef) -> ResolvedItem | None:
        content = contents.get(reference)
        return None if content is None else ResolvedItem(kind=content.item_kind, definition=content)

    require_valid_definitions(
        edited,
        DefinitionContext(
            resolve=resolve,
            item_exists=lambda kind, item_id: (kind, item_id) in existing,
            catalogue=ThreadsStepCatalogue(),
            maximum_workflow_depth=content_defaults()["maximum_workflow_depth"],
        ),
    )


def test_no_item_id_is_another_seeds() -> None:
    ours = {declared_item_id(path.read_bytes()) for path in ITEMS_DIRECTORY.rglob("*.*")}
    others = {
        declared_item_id(path.read_bytes())
        for seed in ("library", "processes", "annual-reports")
        for layer in ("items", "prepared", "upcoming")
        for path in (SEED_DIRECTORY.parent / seed / layer).rglob("*.*")
        if path.suffix in {".json", ".md", ".mjs", ".py", ".ttl"}
    }

    # Empty sets are disjoint from everything: a renamed seed folder must fail, not pass.
    assert ours
    assert others
    assert ours.isdisjoint(others)


def test_the_converter_tool_pins_the_converter_version_tools_text_corpus_declares() -> None:
    tool = _library_definition("tools/convert-text-documents.py")
    project = tomllib.loads((CONVERTER_DIRECTORY / "pyproject.toml").read_text(encoding="utf-8"))

    assert isinstance(tool, ToolContent)
    assert tool.runtime is ToolRuntime.PYTHON
    environment = tool.python_environment()
    assert environment is not None
    assert f"dmw-text-corpus=={project['project']['version']}" in environment.dependencies
    for dependency in project["project"]["dependencies"]:
        assert dependency in environment.dependencies
    assert tool.interface().outputs == {
        "corpus": ValueKind.CORPUS_IMPORT,
        "findings": ValueKind.TEXT,
    }
