"""The text-corpus seed (`server/seed/text-corpus`), offline: a folder of any text documents
goes into the corpus through a reviewed Python tool and a curator, cut by segmentation
rules that are a reviewed artifact, and a generic starter annotates it.

Every item parses as the kind its folder names; the definitions are canonical, pinned to
current versions and pass W-12's cross-item checks; the rules artifact is the converter's
defaults; the tool pins the converter version tools/text-corpus declares; its documents
are the files of the bound source version, staged for the run (content.md D-18), and go
into the Thread's corpus as a proposal; no item ID is another seed's.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.domain.segmentation import SegmentationConfiguration, SegmentSource
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.steps import HumanStepDefinition, StepContent, reads_source_version
from dmw.content.process.tool_steps import CorpusProposalTarget, ToolStepDefinition
from dmw.content.process.tools import ToolContent, ToolRuntime
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import WorkflowContent
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, layer_items
from tests.seed.seed_files import content_defaults, declared_item_id

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "text-corpus"
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
CONVERTER_DIRECTORY: Final = SEED_DIRECTORY.parents[2] / "tools" / "text-corpus"


def _definition(relative: str) -> object:
    return parse_definition((ITEMS_DIRECTORY / relative).read_bytes()).content


def test_definitions_are_canonical_pinned_and_the_rules_are_the_converters_defaults() -> None:
    completed = subprocess.run(  # noqa: S603 - the interpreter running the tests, a checked-in script
        [sys.executable, str(SEED_DIRECTORY / "repin.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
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
        for seed in ("processes", "annual-reports")
        for layer in ("items", "prepared", "upcoming")
        for path in (SEED_DIRECTORY.parent / seed / layer).rglob("*.*")
        if path.suffix in {".json", ".md", ".mjs", ".py", ".ttl"}
    }

    # Empty sets are disjoint from everything: a renamed seed folder must fail, not pass.
    assert ours
    assert others
    assert ours.isdisjoint(others)


def test_the_converter_tool_pins_the_converter_version_tools_text_corpus_declares() -> None:
    tool = _definition("tools/convert_text_documents.py")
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


def test_the_workflow_converts_the_bound_source_version_into_the_bound_corpus() -> None:
    # Spec: content.md D-18 (F4): tools get their files per run, pinned and recorded; the
    # upload is the choice, so no step asks for a folder on the host's PC.
    workflow = _definition("workflows/ingest-text-documents.json")
    convert = _definition("steps/convert-documents.json")
    check = _definition("steps/check-findings.json")
    tool = _definition("tools/convert_text_documents.py")

    assert isinstance(workflow, WorkflowContent)
    assert [step.key for step in workflow.steps] == ["convert_documents", "check_findings"]
    assert isinstance(convert, StepContent)
    assert reads_source_version(convert.definition)
    assert isinstance(convert.definition, ToolStepDefinition)
    assert convert.definition.input_slots == {}
    assert isinstance(tool, ToolContent)
    assert tool.inputs["documents"].accepts == (ValueKind.SOURCE_VERSION,)
    assert convert.definition.propose is not None
    target = convert.definition.propose.target
    assert isinstance(target, CorpusProposalTarget)
    assert target.corpus == "bound"
    assert isinstance(check, StepContent)
    assert isinstance(check.definition, HumanStepDefinition)
    assert set(check.definition.inputs) == {"findings", "import"}


def test_the_corpus_starts_empty_and_takes_its_segments_from_the_input() -> None:
    corpus = SEED_DIRECTORY / "corpus"
    segmentation = SegmentationConfiguration.model_validate_json(
        (corpus / "segmentation.json").read_bytes()
    )

    assert segmentation.source is SegmentSource.INPUT
    assert not (corpus / "documents.jsonl").exists()
