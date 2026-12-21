"""Which view shows a value of a type (ADR-0032 D8, owned by module B since 21 Dec 2026): its
own, else its nearest ancestor's, else its base's; ties by an explicit preference, else the
base's view, never the registry's order. Lineages come from the real core type model and a
fictional module. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.presentations import (
    EditView,
    InspectView,
    PickView,
    Presentation,
    PresentationOperation,
    PresentationVia,
    resolve_presentation,
    type_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.input_types import presentations_of, route_pick
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax

if TYPE_CHECKING:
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
""".encode()
INSPECT: Final = PresentationOperation.INSPECT
DOCUMENT: Final = BaseType.DOCUMENT.value
# Two incomparable ancestors with a view of their own, and the base's.
TIED_REGISTRY: Final = (
    Presentation(f"{EX}SignedDocument", INSPECT, InspectView.ITEM),
    Presentation(f"{EX}AnnualReport", INSPECT, InspectView.ITEM),
    Presentation(DOCUMENT, INSPECT, InspectView.THREAD_BINDING),
)


def _types() -> TypeModel:
    parsed = OxigraphRdfSyntax().parse_turtle(_MODULE, maximum_triples=100)
    return core_types().extended(parsed.triples)


def test_a_subtype_is_shown_with_its_nearest_ancestor_view() -> None:
    resolved = resolve_presentation(_types().lineage(f"{EX}AnnualReport"), INSPECT)
    assert resolved is not None
    # Document, not CorpusEntry further up, which has the same view.
    assert resolved.presentation.target == DOCUMENT
    assert resolved.presentation.view is InspectView.THREAD_BINDING
    assert resolved.via is PresentationVia.BASE


def test_a_scalar_subtype_is_entered_in_its_nearest_ancestor_field() -> None:
    resolved = resolve_presentation(_types().lineage(f"{EX}FiscalYear"), PresentationOperation.EDIT)
    assert resolved is not None
    # xsd:integer, not xsd:decimal, which it also extends.
    assert resolved.presentation.view is EditView.INTEGER


def test_a_type_own_view_comes_before_any_ancestor() -> None:
    own = Presentation(f"{EX}AnnualReport", INSPECT, InspectView.ITEM)
    registry = (Presentation(DOCUMENT, INSPECT, InspectView.THREAD_BINDING), own)
    resolved = resolve_presentation(_types().lineage(f"{EX}AnnualReport"), INSPECT, registry)
    assert resolved is not None
    assert (resolved.presentation, resolved.via, resolved.tied) == (own, PresentationVia.OWN, ())


def test_tied_ancestors_take_the_base_view_never_the_registry_order() -> None:
    lineage = _types().lineage(f"{EX}AuditedReport")
    for registry in (TIED_REGISTRY, tuple(reversed(TIED_REGISTRY))):
        resolved = resolve_presentation(lineage, INSPECT, registry)
        assert resolved is not None
        assert resolved.presentation.target == DOCUMENT
        assert resolved.via is PresentationVia.BASE
        assert resolved.tied == (f"{EX}AnnualReport", f"{EX}SignedDocument")


def test_an_explicit_preference_settles_a_tie() -> None:
    preferences = {f"{EX}AuditedReport": f"{EX}SignedDocument"}
    resolved = resolve_presentation(
        _types().lineage(f"{EX}AuditedReport"), INSPECT, TIED_REGISTRY, preferences
    )
    assert resolved is not None
    assert resolved.presentation.target == f"{EX}SignedDocument"
    assert resolved.via is PresentationVia.ANCESTOR


def test_no_view_where_neither_the_type_an_ancestor_nor_its_base_has_one() -> None:
    types = _types()
    assert resolve_presentation(types.lineage(f"{EX}Unknown"), PresentationOperation.EDIT) is None
    assert (
        resolve_presentation(types.lineage(f"{EX}AnnualReport"), PresentationOperation.EDIT) is None
    )


def test_each_plain_value_gets_the_control_it_needs() -> None:
    """AR-05: yes or no is a checkbox, a number and a whole number number fields, text a text
    field; plain values are XML Schema datatypes (V2)."""
    types = core_types()
    controls = {
        base: type_presentation(types.lineage(base.value)).edit
        for base in (BaseType.BOOLEAN, BaseType.DECIMAL, BaseType.INTEGER, BaseType.STRING)
    }
    assert {
        base: None if found is None else found.presentation.view for base, found in controls.items()
    } == {
        BaseType.BOOLEAN: EditView.CHECKBOX,
        BaseType.DECIMAL: EditView.NUMBER,
        BaseType.INTEGER: EditView.INTEGER,
        BaseType.STRING: EditView.TEXT,
    }


def test_what_is_picked_where() -> None:
    types = core_types()
    route = route_pick()
    result = type_presentation(types.lineage(BaseType.RECORDED_RESULT.value)).pick
    label_list = type_presentation(types.lineage(DMWP.term("LabelList").value))
    assert route is not None
    assert route.presentation.view is PickView.LLM_ROUTE
    assert result is not None
    assert result.presentation.view is PickView.RESULT
    # An item of a kind is picked in the library through ItemVersion, and its card shows the item.
    assert label_list.pick is not None
    assert label_list.pick.presentation.view is PickView.LIBRARY
    assert label_list.pick.via is PresentationVia.BASE
    assert label_list.inspect is not None
    assert label_list.inspect.via is PresentationVia.OWN


def test_an_item_is_shown_as_an_item_and_a_document_as_its_thread_binding() -> None:
    """The web app's tests feed these rows as module B serves them (`presentationFixtures.ts`)."""
    types = core_types()
    item = type_presentation(types.lineage(DMWP.term("ItemVersion").value))
    document = type_presentation(types.lineage(DOCUMENT))
    assert item.inspect is not None
    assert (item.inspect.presentation.view, item.inspect.via) == (
        InspectView.ITEM,
        PresentationVia.OWN,
    )
    assert document.inspect is not None
    assert (document.inspect.presentation.view, document.inspect.via) == (
        InspectView.THREAD_BINDING,
        PresentationVia.OWN,
    )


def test_an_input_says_how_each_accepted_type_is_shown_in_order() -> None:
    declaration = InputDeclaration(
        name="report",
        accepts=(TypeRef(type=f"{EX}AnnualReport"), TypeRef(type=f"{EX}FiscalYear")),
        required=True,
        label="Report",
        description="",
    )
    report, year = presentations_of(declaration, _types())
    assert (report.type, year.type) == (f"{EX}AnnualReport", f"{EX}FiscalYear")
    assert report.inspect is not None
    assert report.inspect.presentation.target == DOCUMENT
    assert year.edit is not None
    assert year.edit.presentation.view is EditView.INTEGER
