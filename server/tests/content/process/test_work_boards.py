"""A project's work board of modelling issues (J-XD1 A, J-XD4 A): the issue payload, the one
status rule, the board declaration, the board in the process ontology, and the board read
that groups a project's own issues by status. All items are fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pydantic import JsonValue, ValidationError

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.work_items.boards import WorkBoard
from dmw.content.process.work_items.modelling_issues import (
    MODELLING_ISSUE_SCHEMA,
    ModellingIssue,
    ModellingIssueStatus,
    modelling_issue_status,
)
from dmw.content.public.process import ArtifactContent, ArtifactMediaType
from dmw.content.public.project import CreateItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import RDF_TYPE, SCHEMA, XSD_INTEGER
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.process.graph.process_graph_inputs import IRIS, fictional_board
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

THREAD = ThreadId.parse("01a24e00-0000-7000-8000-00000000a0a1")
"""Fixed, so the parametrised tests have the same IDs in every worker."""
STATEMENT = f"{THREAD}#4/r1/statements/3"
IMPORT = f"{ItemId.generate()}@{'a' * 40}"


def _issue(**fields: JsonValue) -> dict[str, JsonValue]:
    return {"problem": "No class for holding a fictional office.", **fields}


def test_an_issue_is_open_until_resolved_with_a_reason_and_evidence() -> None:
    found = ModellingIssue.model_validate(
        _issue(occurrences=[{"statement": STATEMENT, "quote": "invented office"}])
    )
    resolved = ModellingIssue.model_validate(
        _issue(resolution={"reason": "Modelled as a state class.", "evidence": [IMPORT]})
    )

    assert modelling_issue_status(found) is ModellingIssueStatus.OPEN
    assert modelling_issue_status(resolved) is ModellingIssueStatus.RESOLVED
    with pytest.raises(ValidationError):
        ModellingIssue.model_validate(_issue(resolution={"reason": "Done.", "evidence": []}))
    with pytest.raises(ValidationError):
        ModellingIssue.model_validate(_issue(resolution={"reason": "Done.", "evidence": ["x"]}))
    with pytest.raises(ValidationError):
        ModellingIssue.model_validate(_issue(resolution={"reason": " \t ", "evidence": [IMPORT]}))


@pytest.mark.parametrize(
    "statement",
    [3, f"{THREAD}#4", f"{THREAD}#4/statements/0", "statement 3"],
)
def test_an_occurrence_names_its_statement_by_dmws_statement_reference(
    statement: JsonValue,
) -> None:
    with pytest.raises(ValidationError):
        ModellingIssue.model_validate(_issue(occurrences=[{"statement": statement}]))


def test_a_statement_is_one_occurrence_once() -> None:
    with pytest.raises(ValidationError):
        ModellingIssue.model_validate(
            _issue(occurrences=[{"statement": STATEMENT}, {"statement": STATEMENT}])
        )


def test_an_artifact_of_the_issue_schema_must_hold_an_issue() -> None:
    with pytest.raises(ValidationError):
        _artifact("Broken", MODELLING_ISSUE_SCHEMA, {"occurrences": []})


@pytest.mark.parametrize(
    "content",
    [
        {"item_schema": "markdown", "columns": [{"status": "open", "name": "Open"}]},
        {"item_schema": MODELLING_ISSUE_SCHEMA, "columns": [{"status": "doing", "name": "Doing"}]},
        {
            "item_schema": MODELLING_ISSUE_SCHEMA,
            "columns": [{"status": "open", "name": "Open"}, {"status": "open", "name": "Again"}],
        },
        {"item_schema": MODELLING_ISSUE_SCHEMA, "columns": []},
    ],
)
def test_a_board_has_a_column_per_status_of_a_known_work_item_schema(
    content: dict[str, JsonValue],
) -> None:
    with pytest.raises(ValidationError):
        WorkBoard.model_validate(content)


def test_a_board_version_is_a_work_board_with_its_ordered_columns() -> None:
    version = ProcessItemVersion(
        reference=VersionRef(ItemId.generate(), GitObjectId("c" * 40)), content=fictional_board()
    )
    triples = {
        (quad.subject, quad.predicate, quad.object) for quad in item_version_quads(version, IRIS)
    }
    board = IRIS.item_version(version.reference)
    resolved = board.child("columns", "resolved")

    assert (board, RDF_TYPE, DMWP.term("WorkBoard")) in triples
    assert (board, DMWP.term("itemSchema"), Literal(MODELLING_ISSUE_SCHEMA)) in triples
    assert (board, DMWP.term("hasColumn"), resolved) in triples
    assert (resolved, RDF_TYPE, DMWP.term("BoardColumn")) in triples
    assert (resolved, DMWP.term("statusKey"), Literal("resolved")) in triples
    assert (resolved, SCHEMA["position"], Literal("2", XSD_INTEGER)) in triples


@pytest.mark.asyncio
async def test_the_board_shows_the_projects_issues_in_the_column_of_their_status_at_one_version(
    content_module: ContentModule,
) -> None:
    open_issue = _artifact("Office as a state", MODELLING_ISSUE_SCHEMA, _issue())
    resolved_issue = _artifact(
        "Benefice kinds",
        MODELLING_ISSUE_SCHEMA,
        _issue(resolution={"reason": "Modelled.", "evidence": [IMPORT]}),
    )
    board = fictional_board()
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add a fictional board",
        edits=[
            CreateItem(board),
            CreateItem(open_issue),
            CreateItem(resolved_issue),
            CreateItem(_artifact("Guide", "markdown", "Not an issue.")),
        ],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    (board_version,) = (item.new for item in view.diff.items if item.name == board.name)
    assert board_version is not None
    board_item = board_version.item_id

    read, declaration, columns = await content_module.process_discovery.work_board(
        version, board_item
    )

    assert read == board_version, "the read names the board version its columns come from"
    assert declaration.item_schema == MODELLING_ISSUE_SCHEMA
    assert [(shown.column.status, [card.name for card in shown.cards]) for shown in columns] == [
        ("open", ["Office as a state"]),
        ("resolved", ["Benefice kinds"]),
    ]
    with pytest.raises(DmwError) as missing:
        await content_module.process_discovery.work_board(version, ItemId.generate())
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND


def _artifact(name: str, schema: str, content: JsonValue) -> ArtifactContent:
    return ArtifactContent(
        kind="artifact",
        name=name,
        media_type=ArtifactMediaType.MARKDOWN if schema == "markdown" else ArtifactMediaType.JSON,
        schema=schema,
        derived_from=(),
        content=content,
    )
