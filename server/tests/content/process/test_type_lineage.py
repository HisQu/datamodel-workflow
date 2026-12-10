"""A data type's lineage and an item's classes (ADR-0032 D7, D8; built provisionally,
awaiting acceptance): the web app picks a view by the lineage B gives from the pinned
closure, which never widens what an input accepts; an item version fills an input of a
project subtype by its own `types`, read from the version. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA
from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import (
    fills,
    value_fits,
)
from dmw.content.process.declarations.input_types import (
    held_item_kinds,
    item_kinds_of,
    lineages_of,
)
from dmw.content.process.declarations.item_references import (
    listed_references,
    picked_reference,
)
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel

EX: Final = "https://example.org/fictional/reports#"
_MODULE: Final = f"""
@prefix dmwp: <{PROCESS_NAMESPACE}> .
@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:AnnualReport a owl:Class ; rdfs:subClassOf dmwp:Document .
ex:SignedDocument a owl:Class ; rdfs:subClassOf dmwp:Document .
ex:AuditedReport a owl:Class ; rdfs:subClassOf ex:AnnualReport , ex:SignedDocument .
ex:FiscalYear a owl:Class ; rdfs:subClassOf xsd:integer .
ex:ReviewWorkflow a owl:Class ; rdfs:subClassOf dmwp:Workflow .
""".encode()
_VERSION: Final = f"{'0' * 8}-0000-7000-8000-{'0' * 12}@{'a' * 40}"


def _types() -> TypeModel:
    parsed = OxigraphRdfSyntax().parse_turtle(_MODULE, maximum_triples=100)
    return core_types().extended(parsed.triples)


def _input(reference: TypeRef) -> InputDeclaration:
    return InputDeclaration(
        name="taken", accepts=(reference,), required=True, label="Taken", description=""
    )


def test_a_subtype_lineage_reaches_its_parent_view_without_widening_the_input() -> None:
    types = _types()
    (lineage,) = lineages_of(_input(TypeRef(type=f"{EX}AnnualReport")), types)
    order = [found.iri for found in lineage.classes]
    assert order[0] == f"{EX}AnnualReport"
    assert order.index(BaseType.DOCUMENT.value) < order.index(f"{PROCESS_NAMESPACE}Data")
    assert lineage.base is BaseType.DOCUMENT
    # The Document view may show it; a plain document still does not fill the input.
    document = GivenType(types=(BaseType.DOCUMENT.value,))
    assert not fills(document, TypeRef(type=f"{EX}AnnualReport"), types)
    assert fills(GivenType(types=(f"{EX}AnnualReport",)), TypeRef.of_base(BaseType.DOCUMENT), types)


def test_a_lineage_keeps_incomparable_ancestors_apart() -> None:
    types = _types()
    lineage = types.lineage(f"{EX}AuditedReport")
    extends = {found.iri: found.extends for found in lineage.classes}
    annual, signed = f"{EX}AnnualReport", f"{EX}SignedDocument"
    assert annual not in extends[signed]
    assert signed not in extends[annual]
    assert {annual, signed, BaseType.DOCUMENT.value} <= extends[f"{EX}AuditedReport"]
    assert lineage.base is BaseType.DOCUMENT


def test_a_scalar_subtype_falls_back_to_its_base_and_its_values_are_checked_there() -> None:
    types = _types()
    year = _input(TypeRef(type=f"{EX}FiscalYear"))
    (lineage,) = lineages_of(year, types)
    assert lineage.base is BaseType.INTEGER
    assert value_fits(year, 2025, types)
    assert not value_fits(year, "2025", types)
    assert types.lineage("https://example.org/unknown#Thing").classes == ()


def _workflow(*claimed: str) -> JsonValue:
    content = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Fictional review",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "read",
                    "role": "main",
                    "step": _VERSION,
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
            **({"types": list(claimed)} if claimed else {}),
        }
    )
    return {
        "ref": _VERSION,
        "kind": "workflow",
        "content": content.model_dump(mode="json", by_alias=True),
    }


def test_an_item_fills_a_project_subtype_by_the_types_of_its_version() -> None:
    types = _types()
    review = _input(TypeRef(type=f"{EX}ReviewWorkflow"))
    assert value_fits(review, _workflow(f"{EX}ReviewWorkflow"), types)
    assert not value_fits(review, _workflow(), types)
    assert value_fits(
        _input(TypeRef(type=item_class(ProjectItemKind.WORKFLOW))), _workflow(), types
    )


def test_a_value_that_names_a_version_is_read_by_the_server_not_taken_as_given() -> None:
    types = _types()
    review = _input(TypeRef(type=f"{EX}ReviewWorkflow"))
    claimed = picked_reference(review, _workflow(f"{EX}ReviewWorkflow"), types)
    assert str(claimed) == _VERSION
    unnamed: JsonValue = {"ref": None, "kind": "workflow", "content": {}}
    assert picked_reference(review, unnamed, types) is None


def test_an_item_input_offers_the_kinds_that_may_fill_it() -> None:
    types = _types()
    review = _input(TypeRef(type=f"{EX}ReviewWorkflow"))
    assert item_kinds_of(review, types) == (ProjectItemKind.WORKFLOW,)
    any_item = _input(TypeRef.of_base(BaseType.ITEM_VERSION))
    assert ProjectItemKind.PROMPT in item_kinds_of(any_item, types)
    assert item_kinds_of(_input(TypeRef(type=f"{EX}AnnualReport")), types) == ()


def test_items_in_a_list_are_read_by_the_server_and_an_unread_one_claims_no_type() -> None:
    types = _types()
    reviews = _input(TypeRef(type=f"{EX}ReviewWorkflow", many=True))
    claimed = _workflow(f"{EX}ReviewWorkflow")
    listed = listed_references(reviews, [claimed, _VERSION, "not a reference"], types)
    assert listed is not None
    assert [None if found is None else str(found) for found in listed] == [_VERSION, _VERSION, None]
    assert listed_references(_input(TypeRef(type=f"{EX}ReviewWorkflow")), [claimed], types) is None
    # A value with no version is not one the server read: its claimed types do not count.
    unread = {**claimed, "ref": None}  # type: ignore[dict-item]
    assert not value_fits(_input(TypeRef(type=f"{EX}ReviewWorkflow")), unread, types)


def test_a_list_of_text_stays_text_where_the_input_also_takes_text() -> None:
    types = _types()
    either = InputDeclaration(
        name="taken",
        accepts=(
            TypeRef(type=f"{EX}ReviewWorkflow", many=True),
            TypeRef.of_base(BaseType.STRING, many=True),
        ),
        required=True,
        label="Taken",
        description="",
    )
    assert listed_references(either, [_VERSION, "plain text"], types) == (None, None)


def _artifact(schema: str) -> JsonValue:
    content = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional",
            "media_type": "application/json",
            "schema": schema,
            "content": {},
            "derived_from": [],
        }
    )
    return {
        "ref": _VERSION,
        "kind": "artifact",
        "content": content.model_dump(mode="json", by_alias=True),
    }


def test_an_artifact_version_fills_an_input_by_the_kind_its_schema_makes_it() -> None:
    # Spec: Q03: a version of bindings is a dmwp:Bindings and no curated file, as the process
    # graph types it; a plain JSON file is a curated file (review R3-2).
    types = core_types()
    bindings = _input(TypeRef(type=DMWP.term("Bindings").value))
    curated_file = _input(TypeRef(type=item_class(ProjectItemKind.ARTIFACT)))

    assert value_fits(bindings, _artifact(BINDINGS_SCHEMA), types)
    assert not value_fits(curated_file, _artifact(BINDINGS_SCHEMA), types)
    assert value_fits(curated_file, _artifact("json"), types)
    assert not value_fits(bindings, _artifact("json"), types)


def test_every_kind_stored_as_an_artifact_is_offered_and_held_as_one() -> None:
    # Spec: Q03, G-C1: a picker for any of the four kinds offers artifacts, and a change set
    # that holds one holds artifacts (review R3-2).
    types = core_types()
    for name in ("CuratedFile", "Bindings", "AnnotationSet", "WorkBoard"):
        kind = DMWP.term(name).value
        holding = _input(TypeRef(type=BaseType.CHANGE_SET.value, holds=(kind,)))
        assert item_kinds_of(_input(TypeRef(type=kind)), types) == (ProjectItemKind.ARTIFACT,)
        assert held_item_kinds(holding, types) == frozenset({ProjectItemKind.ARTIFACT})
