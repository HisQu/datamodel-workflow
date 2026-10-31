"""Open data types (ADR-0032 D1, D6, D7; built provisionally, awaiting acceptance): types are
classes of the process vocabulary and of a project's pinned ontology modules over the base
types the runtime holds; Workflows and steps are data; what fits follows subclassing and
cardinality. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import (
    REPRESENTATIONS,
    BaseType,
    parameter_base,
    stored_type,
)
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import fills, gives, value_fits
from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
from dmw.content.process.graph.declaration_triples import declaration_statements
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.value_kinds import ValueKind, tool_value_kinds
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri as SyntaxIri
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import SCHEMA


def test_omitted_type_facets_are_optional_in_generated_clients() -> None:
    """Spec: SHACL follow-up: an omitted TypeRef facet stays optional in its generated type;
    default metadata would make openapi-typescript require it despite the wire omission."""
    reference = TypeRef.of_base(BaseType.STRING)
    assert reference.model_dump(mode="json") == {"type": BaseType.STRING.value}
    schema = TypeRef.model_json_schema(mode="serialization")
    assert schema["required"] == ["type"]
    assert "default" not in schema["properties"]["many"]
    assert "default" not in schema["properties"]["holds"]


if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel

EX: Final = "https://example.org/fictional/process#"
_PROJECT_MODULE: Final = f"""
@prefix dmwp: <{PROCESS_NAMESPACE}> .
@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:AnnualReport a owl:Class ; rdfs:subClassOf dmwp:Document .
ex:ReviewWorkflow a owl:Class ; rdfs:subClassOf dmwp:Workflow .
ex:StrictReview a owl:Class ; rdfs:subClassOf ex:ReviewWorkflow .
ex:EntityMention a owl:Class ; rdfs:subClassOf dmwp:Annotation .
ex:Muddle a owl:Class ; rdfs:subClassOf xsd:string , xsd:decimal .
ex:Person a owl:Class .
dmwp:Document a owl:Class ; rdfs:subClassOf ex:Person .
""".encode()


def _project_types() -> TypeModel:
    parsed = OxigraphRdfSyntax().parse_turtle(_PROJECT_MODULE, maximum_triples=100)
    return core_types().extended(parsed.triples)


def _input(*accepts: TypeRef) -> InputDeclaration:
    return InputDeclaration(
        name="taken", accepts=accepts, required=True, label="Taken", description=""
    )


def test_the_base_types_are_the_vocabularys_and_each_is_held() -> None:
    parsed = OxigraphRdfSyntax().parse_turtle(DMWP.turtle, maximum_triples=5000)
    declared = {
        triple.subject.value
        for triple in parsed.triples
        if triple.predicate.value == "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
        and triple.object == SyntaxIri(f"{PROCESS_NAMESPACE}BaseType")
        and isinstance(triple.subject, SyntaxIri)
    }
    assert declared | set(DMWP.literal_types) == {base.value for base in BaseType}
    assert set(REPRESENTATIONS) == set(BaseType)
    for base in BaseType:
        assert core_types().is_data_type(base.value)
        assert core_types().base_of(base.value) is base


def test_every_stored_short_name_and_parameter_type_means_a_type() -> None:
    assert {kind: stored_type(kind).base for kind in ValueKind}  # total
    assert stored_type(ValueKind.ANNOTATIONS).many
    assert parameter_base("enum") is BaseType.STRING


def test_a_project_defines_types_by_subclassing_and_extends_no_core_term() -> None:
    types = _project_types()
    assert types.is_data_type(f"{EX}AnnualReport")
    assert types.base_of(f"{EX}AnnualReport") is BaseType.DOCUMENT
    assert not types.is_data_type(f"{EX}Person")
    assert not types.is_a(BaseType.DOCUMENT.value, f"{EX}Person")

    report = GivenType(types=(f"{EX}AnnualReport",))
    document = GivenType(types=(BaseType.DOCUMENT.value,))
    assert fills(report, TypeRef.of_base(BaseType.DOCUMENT), types)
    assert not fills(document, TypeRef(type=f"{EX}AnnualReport"), types)


def test_a_workflow_is_data_and_fills_an_input_of_its_project_type() -> None:
    types = _project_types()
    review = TypeRef(type=f"{EX}ReviewWorkflow")
    strict = GivenType(types=(item_class(ProjectItemKind.WORKFLOW), f"{EX}StrictReview"))
    plain = GivenType(types=(item_class(ProjectItemKind.WORKFLOW),))
    assert fills(strict, review, types)
    assert not fills(plain, review, types)
    assert types.is_a(item_class(ProjectItemKind.WORKFLOW), BaseType.ITEM_VERSION.value)

    tool_step = GivenType(types=(f"{PROCESS_NAMESPACE}ToolStepDefinition",))
    assert fills(tool_step, TypeRef(type=item_class(ProjectItemKind.STEP)), types)
    assert not fills(tool_step, TypeRef(type=f"{PROCESS_NAMESPACE}AgentStepDefinition"), types)


def test_one_value_fills_many_but_many_never_fill_one() -> None:
    types = core_types()
    one = GivenType(types=(BaseType.DOCUMENT.value,))
    several = one.model_copy(update={"many": True})
    assert fills(one, TypeRef.of_base(BaseType.CORPUS_ENTRY, many=True), types)
    assert fills(several, TypeRef.of_base(BaseType.CORPUS_ENTRY, many=True), types)
    assert not fills(several, TypeRef.of_base(BaseType.DOCUMENT), types)

    numbers = _input(TypeRef.of_base(BaseType.INTEGER, many=True))
    assert value_fits(numbers, [1, 2, 3], types)
    assert not value_fits(numbers, 4, types)  # the step receives the list
    assert not value_fits(numbers, [1, "two"], types)


def test_a_change_set_that_may_hold_workflows_gives_a_review_workflow_as_a_proposal() -> None:
    types = _project_types()
    held = TypeRef(type=BaseType.CHANGE_SET.value, holds=(item_class(ProjectItemKind.WORKFLOW),))
    proposal = OutputDeclaration(name="result", produces=(held,))
    assert gives((proposal,), TypeRef(type=f"{EX}ReviewWorkflow"), types)
    assert not gives((proposal,), TypeRef(type=item_class(ProjectItemKind.PROMPT)), types)
    assert not fills(GivenType.of(held), TypeRef(type=f"{EX}ReviewWorkflow"), types)


def test_values_are_held_by_their_base_and_a_type_of_two_bases_holds_none() -> None:
    types = _project_types()
    mention = _input(TypeRef(type=f"{EX}EntityMention", many=True))
    assert value_fits(mention, [{"start": 0, "end": 4}], types)
    assert not value_fits(mention, ["not an annotation"], types)
    assert types.base_of(f"{EX}Muddle") is None
    assert not value_fits(_input(TypeRef(type=f"{EX}Muddle")), "text", types)
    review = _input(TypeRef(type=f"{EX}ReviewWorkflow"))
    plain_workflow: JsonValue = {"ref": None, "kind": "workflow", "content": {}}
    assert not value_fits(review, plain_workflow, types)
    assert not value_fits(review, f"{'0' * 8}-0000-7000-8000-{'0' * 12}@{'a' * 40}", types)
    workflow = _input(TypeRef(type=item_class(ProjectItemKind.WORKFLOW)))
    assert value_fits(workflow, plain_workflow, types)
    prompt: JsonValue = {"ref": None, "kind": "prompt", "content": {}}
    assert not value_fits(workflow, prompt, types)


def test_a_recorded_result_is_taken_by_its_key_and_never_as_free_text() -> None:
    """Spec: A8: "Accept the knowledge data" takes a recorded result by its key, a carried
    revision included; text that names no result doesn't fill the input. A start gives it as
    a reference; no tool makes or takes one."""
    result = _input(TypeRef.of_base(BaseType.RECORDED_RESULT))
    entry = f"{'0' * 8}-0000-7000-8000-{'0' * 12}#11"
    assert value_fits(result, entry, core_types())
    assert value_fits(result, f"{entry}/r2", core_types())
    for free_text in ("Konrad's regest, please", f"{entry}/r0", ""):
        assert not value_fits(result, free_text, core_types())
    assert ValueKind.RESULT not in tool_value_kinds()


def test_only_a_data_type_with_one_base_fills_or_is_filled() -> None:
    types = _project_types()
    for unusable in (f"{EX}Person", f"{EX}Muddle", "https://example.org/unknown#Thing"):
        assert not fills(GivenType(types=(unusable,)), TypeRef(type=unusable), types)
    assert not fills(GivenType(types=(f"{EX}Muddle",)), TypeRef.of_base(BaseType.STRING), types)


def test_a_port_names_its_types_and_its_cardinality_in_the_vocabulary() -> None:
    subject = Iri("https://example.org/fictional/step")
    declaration = _input(TypeRef.of_base(BaseType.CORPUS_ENTRY, many=True))
    statements = set(declaration_statements(subject, (declaration,), ()))
    port = subject.child("inputs", "taken")
    alternative = port.child("types", "1")  # each type alternative has its own cardinality
    assert (port, DMWP.term("typeAlternative"), alternative) in statements
    assert (alternative, DMWP.term("valueType"), Iri(BaseType.CORPUS_ENTRY.value)) in statements
    true = Literal("true", Iri("http://www.w3.org/2001/XMLSchema#boolean"))
    assert (alternative, SCHEMA["multipleValues"], true) in statements
