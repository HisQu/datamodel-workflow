"""Spec: process-governance.md, "Reference scope" (M-3, JD-2), and content.md, `reads_for`: what a
value names by version for a tool step, an item or a document, is opened if the Run's project
holds it; anything else gets the one refusal and nothing of it is opened. content.md D-19: the
ontology slice says how many of its similar examples use a term, each hit counted.
Real services over real repositories, records in memory; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal
from unittest.mock import Mock

import pytest
import pytest_asyncio

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import DerivedRecordsSelector, DocumentVersion
from dmw.content.public.process import FewShotExamplesSelector, ValueKind
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.services.project.project_content import ProjectContentService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, TurnId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.tool_turn_entries import ToolInputUse
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.preparation.selector_values import RenderedValue, SelectorValueReader
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.ontology_slice_tool import ontology_slice_outputs
from tests.content.corpus.test_derived_records import KIND, _register
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.content.project.library_shelf import (
    SHELF,
    Shelf,
    drafted_change,
    example,
    library_shelf,
    shelf_examples,
    watch_opened,
)
from tests.content.project.test_item_reads import _miss, _refusal
from tests.content.project.test_project_reads import _holding
from tests.threads.tool_turn_log import built_in_tool_request

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio

MODEL: Final = f"""@prefix ex: <{SHELF}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Petition a owl:Class ; rdfs:label "petition"@en .
ex:Lantern a owl:Class ; rdfs:label "lantern"@en .
"""


@pytest_asyncio.fixture
async def shelf(content_module: ContentModule) -> Shelf:
    return await library_shelf(content_module)


async def test_a_name_that_may_be_an_item_or_a_document_opens_what_the_project_holds(
    shelf: Shelf, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads = shelf.content.reads_for(shelf.project)
    other = await _holding(shelf.content)
    opened = watch_opened(monkeypatch)

    for outside in (*shelf.outside(), VersionRef.parse(other.document)):
        assert await _refusal(reads.item_or_document(outside)) == _miss(outside)
    assert opened == []
    for held in (shelf.own, shelf.document):
        never = VersionRef(held.item_id, GitObjectId("e" * 40))
        assert await _refusal(reads.item_or_document(never)) == _miss(never)

    assert (await reads.item_or_document(shelf.pinned)).reference == shelf.pinned
    document = await reads.item_or_document(shelf.document)
    assert isinstance(document, DocumentVersion)
    assert document.reference == shelf.document


async def test_a_library_that_cannot_be_read_stays_unavailable_for_such_a_name(
    shelf: Shelf, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unreadable(_service: ProjectContentService, _reference: VersionRef) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional outage.", details={})

    monkeypatch.setattr(ProjectContentService, "open_item", unreadable)
    reading = shelf.content.reads_for(shelf.project).item_or_document(shelf.own)
    assert (await _refusal(reading))[0] is ErrorCode.DEPENDENCY_UNAVAILABLE


async def _slice(
    shelf: Shelf, version: CollectionVersionRef, kind: ValueKind, name: str, value: JsonValue
) -> str:
    """The slice the step selects at `version` from its one input `name`."""
    request = built_in_tool_request(TurnId.generate(), step_key="slice", based_on_entry=4)
    given = ToolValue(kind=kind, value=value, digest=tool_value_digest(value))
    run = request.run.model_copy(update={"inputs": {name: given}})
    used = request.versions_used.model_copy(update={"content_version": str(version)})
    request = request.model_copy(update={"run": run, "versions_used": used})
    outputs = await ontology_slice_outputs(shelf.content, request, project_id=shelf.project)
    return str(outputs["slice"].value)


async def test_the_slice_reads_the_label_list_of_its_annotations_as_the_projects(
    shelf: Shelf, monkeypatch: pytest.MonkeyPatch
) -> None:
    lanterns = LABELS.labels[0].model_copy(update={"ontology_terms": (f"{SHELF}Lantern",)})
    labels = LABELS.model_copy(update={"name": "Lanterns", "labels": (lanterns,)})
    model = OntologyModuleContent(kind="ontology_module", name="Shelf terms", turtle=MODEL)
    listed = [
        VersionRef.parse(
            new_reference(
                await merged(shelf.content, project, [CreateItem(labels), CreateItem(model)]),
                ProjectItemKind.LABEL_LIST,
                labels.name,
            )
        )
        for project in (shelf.project, ProjectId.generate())
    ]
    version = await shelf.content.project_content.latest_version(shelf.project)
    opened = watch_opened(monkeypatch)

    async def sliced(label_list: VersionRef) -> str:
        marks: JsonValue = [{"quote": "Fabelmann", "label": lanterns.key}]
        value: JsonValue = {"label_list": str(label_list), "annotations": marks}
        return await _slice(shelf, version, ValueKind.ANNOTATIONS, "annotations", value)

    own, theirs = listed
    assert await _refusal(sliced(theirs)) == _miss(theirs)
    assert opened == []
    assert f"{SHELF}Lantern" in await sliced(own)


async def test_the_slice_reads_the_examples_the_project_holds_and_counts_every_hit(
    shelf: Shelf, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = shelf.content
    (pinned, own), draft = await shelf_examples(shelf)
    model = OntologyModuleContent(kind="ontology_module", name="Shelf terms", turtle=MODEL)
    await merged(content, shelf.project, [CreateItem(model)])
    version = await content.project_content.latest_version(shelf.project)
    opened = watch_opened(monkeypatch)

    async def sliced(*hits: VersionRef) -> str:
        value: JsonValue = [{"ref": str(each), "score": 0.5} for each in hits]
        return await _slice(shelf, version, ValueKind.ITEM_REFS, "examples", value)

    never = VersionRef(own.item_id, GitObjectId("e" * 40))
    for outside in (draft, shelf.foreign, never):
        assert await _refusal(sliced(outside)) == _miss(outside)
        assert await _refusal(sliced(own, outside)) == _miss(outside), "named second"
    assert set(opened) <= {own, never}

    opened.clear()
    text = await sliced(own, pinned, own)

    assert "used by 2 of 3 similar examples" in text
    assert "used by 1 of 3 similar examples" in text
    assert opened == [own, pinned]


async def test_records_ask_for_what_was_named_not_for_what_the_steps_selector_gave(
    shelf: Shelf, tmp_path: Path
) -> None:
    """Spec: process-governance.md, "Reference scope": a reference inside a reviewed definition
    resolves as a run resolves it, here by the pin only the Run's version has moved."""
    content, kind = shelf.content, ProjectItemKind.FEW_SHOT_EXAMPLE
    made = await merged(content, shelf.library, [CreateItem(example("Later", "Petition"))])
    later = VersionRef.parse(new_reference(made, kind, "Later"))
    newest = await content.project_content.latest_version(shelf.library)
    pins = bindings_artifact(ModuleKind.PROJECT, libraries={str(shelf.library): str(newest)})
    moved = await drafted_change(content, shelf.project, [ReplaceItem(shelf.bindings, pins)])
    corpus = await _register(content, shelf.project)
    bindings = ThreadBindings(
        content_version=f"{shelf.run.collection_id}@{moved.diff.head}",
        corpus_version=str(corpus),
        subject=None,
    )
    sources = SourceInputs(content, Mock(), access=Mock(), directory=tmp_path)
    values = SelectorValueReader(content, sources)
    chosen: JsonValue = {"source": "items", "items": [{"version": str(later)}]}
    examples = FewShotExamplesSelector.model_validate(
        {
            "kind": "few_shot_examples",
            "version": 1,
            "examples": chosen,
            "maximum_examples": 1,
            "include_notes": False,
        }
    )
    records = DerivedRecordsSelector(
        kind="derived_records", version=1, record_kind=KIND, documents_of="candidates"
    )
    given = await values.render(examples, bindings, None, project_id=shelf.project)

    async def read(source: Literal["selector", "input"]) -> RenderedValue:
        use = ToolInputUse(
            input="candidates",
            source=source,
            selector_kind=examples.kind if source == "selector" else None,
            selector_version=None,
            references_read=given.references_read,
            input_entry=None,
        )
        return await values.records(
            records, bindings, None, given.value, use, project_id=shelf.project
        )

    assert (await read("selector")).references_read == (str(corpus), str(later))
    assert await _refusal(read("input")) == _miss(later), "the same value, typed or from a tool"
