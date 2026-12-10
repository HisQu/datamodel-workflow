"""An item as a more specific kind of another (processes.md P-19, Johannes 28 Oct: "like a
more specific kind of like a subclass … if subclass of is enough here then its fine"):
`kind_of` in every item format, the definition rule, the graph's statements (each item the
class of its versions, `rdfs:subClassOf` its general item), the contract a kind keeps
(PS-14) and the kinds the OWL 2 RL closure finds (PCQ-10). Fictional content and the seed
library's own Workflows."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest
import reasonable
from rdflib import OWL, RDF, Graph, URIRef

from dmw.content.process.bindings import BINDINGS_SCHEMA
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_files import kind_of_field
from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.graph.item_terms import version_class
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.translations import Translation
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflow_offers import ListedWorkflow
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.process.process_listing import workflow_hierarchy
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.fictional_definitions import LABELS, REVIEW_STEP, annotation_step
from tests.content.process.graph.process_shape_cases import (
    HEAD,
    IRIS,
    PROJECT,
    RDF_TYPE,
    findings_of,
    graph_of,
    library_versions,
    new_version,
    report_on,
    result_of,
    seed_versions,
)
from tests.content.process.graph.test_lifecycle_formats import (
    JSON_ARTIFACT,
    PROMPT,
    SKILL,
    TEXT_ARTIFACT,
    _round_trip,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.services.context import ContentContext
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.rdf import Quad

GENERAL: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("7" * 40))
SUBCLASS_OF: Final = "<http://www.w3.org/2000/01/rdf-schema#subClassOf>"
OWL_CLASS: Final = "<http://www.w3.org/2002/07/owl#Class>"


def _kind_of(content: ProcessContent, general: VersionRef | str) -> ProcessContent:
    if hasattr(content, "definition"):
        definition = content.definition.model_copy(update={"kind_of": str(general)})
        return content.model_copy(update={"definition": definition})
    return content.model_copy(update={"kind_of": str(general)})


def _seed(kind: ProjectItemKind) -> ProcessContent:
    return next(version.content for version in seed_versions() if version.kind is kind)


@pytest.mark.parametrize(
    "content",
    [
        PROMPT,
        TEXT_ARTIFACT,
        JSON_ARTIFACT,
        SKILL,
        LABELS,
        REVIEW_STEP,
        _seed(ProjectItemKind.TOOL),
        _seed(ProjectItemKind.WORKFLOW),
    ],
    ids=[
        "prompt",
        "text artifact",
        "json artifact",
        "skill",
        "label list",
        "step",
        "tool",
        "workflow",
    ],
)
def test_kind_of_is_stored_and_read_back_in_every_format(content: ProcessContent) -> None:
    specific = _kind_of(content, GENERAL)
    stored, read = _round_trip(specific)
    assert read == specific
    assert kind_of_field(read) == str(GENERAL)
    assert str(GENERAL).encode() in stored
    assert b"kind_of" not in _round_trip(content)[0], "unset, the file keeps its bytes"


def _problems(content: ProcessContent, item_id: ItemId, *known: ProcessItemVersion) -> list[str]:
    items = {
        version.reference: ResolvedItem(kind=version.kind, definition=version.content)
        for version in known
    }
    context = DefinitionContext(
        resolve=items.get,
        item_exists=lambda _kind, _item_id: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
    )
    return [
        problem.message
        for problem in definition_problems(content, "content", context, item_id=item_id)
        if problem.path.endswith(".kind_of")
    ]


def test_the_general_item_is_another_item_of_the_same_kind() -> None:
    general = new_version(PROMPT)
    own = ItemId.generate()
    assert _problems(_kind_of(PROMPT, general.reference), own, general) == []
    assert _problems(_kind_of(PROMPT, f"{own}@{'5' * 40}"), own) == [
        "An item is not a more specific kind of itself."
    ]
    labels = new_version(LABELS)
    assert _problems(_kind_of(PROMPT, labels.reference), own, labels) == [
        "The reference names a label_list, not a prompt."
    ]


def test_a_step_is_a_kind_of_a_step_of_its_own_step_kind() -> None:
    agent = new_version(annotation_step(f"{ItemId.generate()}@{'1' * 40}", str(ItemId.generate())))
    assert _problems(_kind_of(REVIEW_STEP, agent.reference), ItemId.generate(), agent) == [
        "The general step is a dmwp:AgentStepDefinition; a kind of it is one too, not a "
        "dmwp:HumanStepDefinition."
    ]


def test_each_item_is_the_class_of_its_versions_and_a_subclass_of_its_general_item() -> None:
    general = new_version(PROMPT)
    specific = new_version(_kind_of(PROMPT, general.reference))
    triples = {
        line.removesuffix(" .") for line in graph_of([general, specific]).decode().splitlines()
    }
    general_item = f"<{IRIS.item(general.reference.item_id).value}>"
    specific_item = f"<{IRIS.item(specific.reference.item_id).value}>"
    specific_version = f"<{IRIS.item_version(specific.reference).value}>"
    assert f"{specific_item} {SUBCLASS_OF} {general_item}" in triples
    assert f"{specific_version} {RDF_TYPE} {specific_item}" in triples
    assert f"{general_item} {RDF_TYPE} {OWL_CLASS}" in triples
    prompt = f"<{DMWP.term('Prompt').value}>"
    assert {line for line in triples if line.startswith(f"{general_item} {SUBCLASS_OF}")} == {
        f"{general_item} {SUBCLASS_OF} {prompt}"
    }, "a general item is below its kind's class only"
    assert f"{specific_item} {SUBCLASS_OF} {prompt}" in triples


class _ReversedGraphs:
    """The process graph cache, handing the writer's quads back in reverse order."""

    def version_quads(
        self, reference: VersionRef, compute: Callable[[], tuple[Quad, ...]]
    ) -> tuple[Quad, ...]:
        del reference
        return tuple(reversed(compute()))


def test_a_listed_workflow_names_its_general_workflow_not_its_kind_class() -> None:
    # Spec: P-19 and F22: an item is stated below both its general item and its kind's
    # class; the Workflow listing names the general Workflow, whichever statement comes first.
    general = new_version(_seed(ProjectItemKind.WORKFLOW))
    specific = new_version(_kind_of(general.content, general.reference))
    context = SimpleNamespace(instance_iris=IRIS, process_graphs=_ReversedGraphs())
    listed = [
        (ListedWorkflow(reference=version.reference, name="Workflow"), version.content)
        for version in (general, specific)
        if isinstance(version.content, WorkflowContent)
    ]

    hierarchy = workflow_hierarchy(cast("ContentContext", context), listed)

    assert [item.reference for item in hierarchy[specific.reference.item_id]] == [general.reference]
    assert general.reference.item_id not in hierarchy


def test_a_version_known_only_as_a_member_of_its_item_is_of_the_items_kind() -> None:
    # Spec: ADR-0038 and audit F22: each item is a subclass of its kind's class, so a version
    # stated only as a member of its item has that kind under the OWL 2 RL closure.
    version = new_version(PROMPT)
    asserted = Graph().parse(data=DMWP.turtle, format="turtle")
    asserted.parse(data=graph_of([version]).decode(), format="nt")
    member = URIRef("https://dmw.example.org/fictional/members/1")
    asserted.add((member, RDF.type, URIRef(IRIS.item(version.reference.item_id).value)))
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(asserted)
    closure = set(reasoner.reason())
    for kind in ("Prompt", "ItemVersion"):
        assert (member, RDF.type, URIRef(DMWP.term(kind).value)) in closure, kind


def _disjoint_classes_of(graph: bytes, version: VersionRef) -> set[tuple[str, str]]:
    """The pairs of disjoint classes the OWL 2 RL closure gives one version."""
    asserted = Graph().parse(data=DMWP.turtle, format="turtle")
    asserted.parse(data=graph.decode(), format="nt")
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(asserted)
    node = URIRef(IRIS.item_version(version).value)
    classes = {
        found
        for subject, predicate, found in reasoner.reason()
        if subject == node and predicate == RDF.type
    }
    return {
        (str(first), str(second))
        for first, second in asserted.subject_objects(OWL.disjointWith)
        if first in classes and second in classes
    }


def _bindings(general: VersionRef | None = None) -> ProcessContent:
    content = JSON_ARTIFACT.model_copy(update={"schema_name": BINDINGS_SCHEMA})
    return content if general is None else _kind_of(content, general)


def test_an_artifact_version_of_another_schema_stays_consistent_as_a_pin() -> None:
    # Spec: F22, Q03: an item bounds its versions only by the class all of them are. An
    # artifact now holding bindings may have held a plain file, which a skill still pins;
    # that version is a curated file, not bindings (review R3-1).
    item = ItemId.generate()
    current = new_version(_bindings(), item_id=item)
    older = VersionRef(item_id=item, version=GitObjectId("8" * 40))
    graph = process_graph(
        ProcessGraphInput(
            content_version=HEAD,
            project_id=PROJECT,
            versions=(current,),
            types=core_types(),
            pinned_items={older: JSON_ARTIFACT},
        ),
        IRIS,
    )

    assert _disjoint_classes_of(graph, older) == set()
    assert _disjoint_classes_of(graph, current.reference) == set()


def test_bindings_may_be_a_kind_of_a_curated_file_and_stay_consistent() -> None:
    # Spec: P-19, Q03: a kind of an artifact is an artifact of any schema (review R3-1).
    general = new_version(JSON_ARTIFACT)
    specific = new_version(_bindings(general.reference))

    assert _disjoint_classes_of(graph_of([general, specific]), specific.reference) == set()


def test_a_workflow_of_a_purpose_is_typed_with_its_purpose_class() -> None:
    workflow = _seed(ProjectItemKind.WORKFLOW)
    assert isinstance(workflow, WorkflowContent)
    edit = workflow.model_copy(update={"purpose": WorkflowPurpose.EDIT_ITEM})
    assert version_class(edit) == DMWP.term("EditItemWorkflow")
    assert version_class(workflow.model_copy(update={"purpose": None})) == DMWP.term("Workflow")


def _exporting_workflow() -> ProcessItemVersion:
    return next(
        version
        for version in library_versions()
        if isinstance(version.content, WorkflowContent) and version.content.exports
    )


@pytest.mark.asyncio
async def test_ps14_a_kind_keeps_the_general_items_outputs(settings: DmwSettings) -> None:
    general = _exporting_workflow()
    assert isinstance(general.content, WorkflowContent)
    keeping = new_version(_kind_of(general.content, general.reference))
    dropped = min(general.content.exports)
    narrower = new_version(
        _kind_of(
            general.content.model_copy(
                update={
                    "exports": {
                        name: export
                        for name, export in general.content.exports.items()
                        if name != dropped
                    }
                }
            ),
            general.reference,
        )
    )
    library = library_versions()
    report = await report_on(settings, graph_of([*library, keeping, narrower]), [narrower])
    assert findings_of(report, "PS-14", keeping) == []
    assert findings_of(report, "PS-14", narrower) == ["violation"]
    messages = [
        finding.message
        for finding in result_of(report, "shapes").findings
        if finding.message.startswith("PS-14:")
    ]
    assert any(dropped in message for message in messages)


@pytest.mark.asyncio
async def test_ps14_no_two_items_are_kinds_of_each_other(settings: DmwSettings) -> None:
    # Two edits, each valid when saved: A becomes a kind of B's first version, then B a kind
    # of A's first version. The current versions make each a kind of the other.
    first_a, first_b = new_version(PROMPT), new_version(PROMPT)
    a = new_version(_kind_of(PROMPT, first_b.reference), first_a.reference.item_id)
    b = new_version(_kind_of(PROMPT, first_a.reference), first_b.reference.item_id)
    report = await report_on(settings, graph_of([a, b]), [b])
    assert findings_of(report, "PS-14", b) == ["violation"]
    assert findings_of(report, "PS-14", a) == ["warning"]


@pytest.mark.asyncio
async def test_ps6_a_general_item_is_used_by_its_kinds(settings: DmwSettings) -> None:
    general = new_version(PROMPT)
    specific = new_version(_kind_of(PROMPT, general.reference))
    report = await report_on(settings, graph_of([general, specific]))
    assert findings_of(report, "PS-6", general) == []
    assert findings_of(report, "PS-6", specific) != []


@pytest.mark.asyncio
async def test_pcq10_finds_every_kind_of_an_item_through_the_closure(
    settings: DmwSettings,
) -> None:
    general = new_version(PROMPT)
    specific = new_version(_kind_of(PROMPT, general.reference))
    narrowest = new_version(_kind_of(PROMPT, specific.reference))
    report = await report_on(
        settings, graph_of([general, specific, narrowest]), questions=("pcq-10",)
    )
    assert result_of(report, "pcq-10").solution_count == 3, "and narrowest under general"


def test_a_workflow_states_what_it_is_for_as_its_dcat_theme() -> None:
    """P-20 (F123): a theme is a work area of the process ontology, stated with dcat:theme."""
    workflow = _seed(ProjectItemKind.WORKFLOW)
    assert isinstance(workflow, WorkflowContent)
    themed = new_version(workflow.model_copy(update={"theme": WorkArea.CORPUS}))
    triples = {line.removesuffix(" .") for line in graph_of([themed]).decode().splitlines()}
    version = f"<{IRIS.item_version(themed.reference).value}>"
    corpus = DMWP.term("CorpusWork").value
    assert f"{version} <http://www.w3.org/ns/dcat#theme> <{corpus}>" in triples


def test_a_translated_workflow_states_its_name_and_description_with_their_language() -> None:
    """P-21 (F123): a translation is a language-tagged schema:name and schema:description."""
    workflow = _seed(ProjectItemKind.WORKFLOW)
    assert isinstance(workflow, WorkflowContent)
    german = Translation(name="Fiktiv gewinnen", description="Gewinnt Fiktives.")
    translated = new_version(workflow.model_copy(update={"translations": {"de": german}}))
    triples = {line.removesuffix(" .") for line in graph_of([translated]).decode().splitlines()}
    version = f"<{IRIS.item_version(translated.reference).value}>"
    assert f'{version} <https://schema.org/name> "Fiktiv gewinnen"@de' in triples
    assert f'{version} <https://schema.org/description> "Gewinnt Fiktives."@de' in triples


def test_every_shipped_workflow_names_the_work_area_it_serves() -> None:
    """F123: every Workflow list groups the DMW basis by work area, so each Workflow the
    library ships names the one it serves."""
    themes = {
        version.content.name: version.content.theme
        for version in library_versions()
        if isinstance(version.content, WorkflowContent)
    }
    assert themes, "the library ships Workflows"
    assert {name for name, theme in themes.items() if theme is None} == set()


def test_every_shipped_workflow_has_its_german_name() -> None:
    """F123: the DMW library's Workflows are named in German too (P-21)."""
    untranslated = {
        version.content.name
        for version in library_versions()
        if isinstance(version.content, WorkflowContent)
        and "de" not in (version.content.translations or {})
    }
    assert untranslated == set()


def test_every_input_a_shipped_workflow_declares_has_its_german_label() -> None:
    """The product lead, 31 Oct (I1): every input's label shows in the person's language. A
    step input's German label stands in only for a Workflow input that took the step's label
    unchanged, so a library Workflow labels each input it declares in German itself (3 Nov:
    "Example pool" showed in English on a German start form)."""
    unlabelled = {
        f"{version.content.name}: {declared.name}"
        for version in library_versions()
        if isinstance(version.content, WorkflowContent)
        and (german := (version.content.translations or {}).get("de")) is not None
        for declared in version.content.declared_inputs or ()
        if declared.name not in (german.input_labels or {})
    }
    assert unlabelled == set()
