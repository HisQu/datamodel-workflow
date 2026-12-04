"""The scratch port is isolated, rejects remote operations and preserves base terms."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from pydantic import ValidationError

from dmw.data.knowledge.companion_admissions.models import CompanionCapture, payload_digest
from dmw.data.knowledge.companion_admissions.translation import classify, map_edit
from dmw.data.knowledge.store.oxigraph_store import OxigraphKnowledgeStore
from dmw.data.knowledge.store.ports import ScratchUpdateResult
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import OWL, RDF_TYPE, RDFS, XSD_NON_NEGATIVE_INTEGER
from tests.data.knowledge.companion_admissions.support import capture

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


@pytest_asyncio.fixture
async def store() -> AsyncIterator[OxigraphKnowledgeStore]:
    store = OxigraphKnowledgeStore(None)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@pytest.mark.asyncio
async def test_diff_preserves_the_original_typed_literal_without_false_changes(
    store: OxigraphKnowledgeStore,
) -> None:
    marker = Iri("urn:fictional:marker")
    base = Quad(
        Iri("urn:s"), Iri("urn:p"), Literal("07", XSD_NON_NEGATIVE_INTEGER), Iri("urn:original")
    )
    unchanged = await store.scratch_update(
        [base],
        marker,
        ('INSERT DATA { GRAPH <urn:fictional:marker> { <urn:new> <urn:p> "value" . } }',),
    )
    assert unchanged.deletions == ()
    assert len(unchanged.additions) == 1
    assert not unchanged.another_graph_changed
    deleted = await store.scratch_update(
        [base],
        marker,
        (
            f"DELETE DATA {{ GRAPH <{marker.value}> {{ <urn:s> <urn:p> "
            f'"07"^^<{XSD_NON_NEGATIVE_INTEGER.value}> . }} }}',
        ),
    )
    assert deleted.deletions == (Quad(base.subject, base.predicate, base.object, marker),)
    assert not deleted.additions


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["LOAD", "CLEAR", "DROP", "ADD", "MOVE", "COPY"])
async def test_graph_management_is_refused_even_when_silent(
    store: OxigraphKnowledgeStore, operation: str
) -> None:
    with pytest.raises(DmwError) as refused:
        await store.scratch_update(
            [], Iri("urn:marker"), (f"{operation} SILENT GRAPH <urn:marker>",)
        )
    assert refused.value.code is ErrorCode.COMPANION_EDIT_UNSUPPORTED
    assert refused.value.details["reason"] == "unsupported_operation"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "update",
    [
        "\\u004cOAD <https://fictional.invalid/never-fetch>",
        "INSERT { GRAPH <urn:marker> { <urn:s> <urn:p> ?o } } "
        "WHERE { service <https://fictional.invalid/never-fetch> { ?s ?p ?o } }",
        "INSERT DATA { } # x\r; LOAD <https://fictional.invalid/never-fetch>",
    ],
    ids=["escaped LOAD", "SERVICE in WHERE", "LOAD after a comment ended by CR"],
)
async def test_remote_operations_are_refused_through_the_one_guard(
    store: OxigraphKnowledgeStore, update: str
) -> None:
    with pytest.raises(DmwError) as refused:
        await store.scratch_update([], Iri("urn:marker"), (update,))
    assert refused.value.details["reason"] == "unsupported_operation"


@pytest.mark.asyncio
async def test_keywords_inside_literals_iris_comments_and_prefixed_names_are_data(
    store: OxigraphKnowledgeStore,
) -> None:
    result = await store.scratch_update(
        [],
        Iri("urn:marker"),
        (
            """PREFIX ex: <urn:fictional:>
    # LOAD <https://fictional.invalid/never-fetch>
    INSERT DATA { GRAPH <urn:marker> { <urn:SERVICE> ex:LOAD "LOAD SERVICE COPY" . } }""",
        ),
    )
    assert len(result.additions) == 1
    assert not result.another_graph_changed


@pytest.mark.asyncio
async def test_outside_graph_and_blank_flags_survive_later_updates(
    store: OxigraphKnowledgeStore,
) -> None:
    result = await store.scratch_update(
        [],
        Iri("urn:marker"),
        (
            "INSERT DATA { GRAPH <urn:other> { <urn:s> <urn:p> [] . } }",
            "DELETE WHERE { GRAPH <urn:other> { ?s ?p ?o } }",
        ),
    )
    assert result.another_graph_changed
    assert result.blank_node_appeared
    assert not result.additions


def test_capture_has_exact_schema_strict_fields_and_canonical_digest() -> None:
    edit = capture("urn:fictional:marker", "INSERT DATA {}")
    assert CompanionCapture.model_validate_json(edit.model_dump_json()) == edit
    assert edit.model_dump(mode="json")["schema"] == "dmw-companion-capture/1"
    assert payload_digest(
        CompanionCapture.model_validate_json(edit.model_dump_json(indent=2))
    ) == payload_digest(edit)
    fields = edit.model_dump(mode="json")
    fields["unknown"] = "rejected"
    with pytest.raises(ValidationError):
        CompanionCapture.model_validate_json(compact_json_text(fields))


def test_triple_held_in_two_results_is_ambiguous() -> None:
    """Exercise mapping directly: new releases already forbid two revisions per lineage."""
    first = Quad(Iri("urn:s"), Iri("urn:p"), Literal("value"), Iri("urn:result:one"))
    second = Quad(first.subject, first.predicate, first.object, Iri("urn:result:two"))
    deleted = Quad(first.subject, first.predicate, first.object, Iri("urn:marker"))
    diff = ScratchUpdateResult(
        additions=(), deletions=(deleted,), another_graph_changed=False, blank_node_appeared=False
    )
    with pytest.raises(DmwError) as refused:
        map_edit(
            diff,
            "instance_correction",
            [first, second],
            [],
            {first.graph: "one", second.graph: "two"},
        )
    assert refused.value.code is ErrorCode.COMPANION_EDIT_UNSUPPORTED
    assert refused.value.details["reason"] == "ambiguous_target"


@pytest.mark.parametrize(
    ("predicate", "value"),
    [
        (RDFS["domain"], Iri("urn:Class")),
        (RDFS["range"], Iri("urn:Class")),
        (RDFS["subClassOf"], Iri("urn:Class")),
        (RDFS["subPropertyOf"], Iri("urn:property")),
        (OWL["sameAs"], Iri("urn:another")),
        (RDF_TYPE, OWL["Class"]),
        (RDF_TYPE, OWL["ObjectProperty"]),
    ],
)
def test_modelling_classification_does_not_require_a_preexisting_declaration(
    predicate: Iri,
    value: Iri,
) -> None:
    diff = ScratchUpdateResult(
        additions=(Quad(Iri("urn:subject"), predicate, value, Iri("urn:marker")),),
        deletions=(),
        another_graph_changed=False,
        blank_node_appeared=False,
    )
    assert classify(diff, []) == "modelling"
