"""The process graph (process-governance.md PG-2): a pure, blank-node-free, deterministic
function of a content version's process items, and the vocabulary coverage test that ties
the exporter to `dmw-process.ttl` in both directions (PG-1). The writer states each node's
most specific DMW class; the rest follows by OWL 2 RL from the process ontology (VR-7)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.process_graph import ProcessGraphInput, unheld_pins
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.steps import StepContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import CompetencyQuestionCheck, InferenceMode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.pin_cases import pins_the_seed_lacks
from tests.content.process.graph.process_graph_inputs import (
    CONTENT_VERSION,
    DERIVED_TYPE,
    IRIS,
    LIBRARY,
    LIBRARY_VERSION,
    PROJECT,
    RDF_TYPE,
    checked,
    fictional_versions,
    graph_of,
    graph_with_library,
    seed_change_context,
    seed_resources,
    seed_versions,
    seed_workflow,
)

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings

_NAMESPACE_TERM: Final = re.compile(re.escape(f"<{PROCESS_NAMESPACE}") + r"([A-Za-z]+)>")

WRITTEN_OUTSIDE_THE_PROCESS_GRAPH: Final = {
    # The provenance of knowledge data states the route an agent turn ran with
    # (`data/knowledge/graphs/provenance.py`); no process item names one.
    "AgentRoute": "provenance",
    "ApiKeyRoute": "provenance",
    "runsWith": "provenance",
    # A run's and a merge's provenance (`run_provenance.py`, `merge_provenance.py`): the
    # definition a step run ran, and how each check of a merged head came out.
    "ranDefinition": "run provenance",
    "checkOutcome": "merge provenance",
    # Which version of each changed item the content version a merge made selects (audit
    # Q12); the process graph does not state selection yet.
    "selects": "merge provenance",
    "CheckPassed": "merge provenance",
    "CheckFailed": "merge provenance",
    "CheckCannotRun": "merge provenance",
    "CheckNotChecked": "merge provenance",
    # Curator review decisions and version coverage (`merge_provenance.py`, `packages.py`, C1).
    "Approval": "merge provenance",
    "Merge": "merge provenance",
    "Acceptance": "acceptance provenance",
    "coversVersion": "merge provenance",
    # The states of attached data, named by the content search's facets.
    "Accepted": "search facets",
    "Proposed": "search facets",
}

AWAITING_THE_WRITER: Final[dict[str, str]] = {
    # Declared for package graph-and-shapes, whose process graph writer states them next
    # (audit rows in the value); each leaves this list in the commit that writes it.
    "hasBindingInput": "audit F26 item 3 (proposal P11): `item_triples._wires` for a "
    "definition binding, read by `declaration_reader._sinks_below` instead of the IRI prefix",
}
"""Declared terms that instance data states, but not the process graph; `dmwp:abstract` is
for terms no instance data states directly."""


def test_bindings_name_the_library_workflows_a_project_runs() -> None:
    workflow = next(v for v in seed_versions() if v.kind is ProjectItemKind.WORKFLOW)
    text = graph_with_library().decode()
    named = IRIS.item(workflow.reference.item_id).value
    assert f"<{DMWP.term('bindsWorkflow').value}> <{named}> ." in text


def test_the_graph_of_the_seed_is_deterministic_and_has_no_blank_nodes() -> None:
    versions = seed_versions()
    first = graph_of(versions)
    shuffled = list(reversed(versions))
    assert graph_of(shuffled) == first
    assert b"_:" not in first
    assert first.endswith(b" .\n")


def test_a_workflow_is_a_plan_of_its_step_uses_with_pins_and_data_links() -> None:
    text = graph_of(seed_versions()).decode()
    workflow = next(v for v in seed_versions() if v.kind is ProjectItemKind.WORKFLOW)
    subject = IRIS.item_version(workflow.reference).value
    first_key = workflow.content.steps[0].key  # type: ignore[union-attr]
    step_use = f"<{subject}/steps/{first_key}>"
    assert f"{step_use} <http://purl.org/net/p-plan#isStepOfPlan> <{subject}> ." in text
    assert f"{step_use} <{DMWP.term('usesDefinition').value}> " in text
    assert f"{step_use} {RDF_TYPE} <{DMWP.term('WorkflowStep').value}> ." in text
    assert f"<{subject}> {RDF_TYPE} <{DMWP.term('Workflow').value}> ." in text
    # A data link's source names the step use that produces it (checks.md TA-5, PS-13).
    assert "/outputs/" in text
    assert f"<http://purl.org/net/p-plan#isOutputVarOf> <{subject}/steps/" in text


def test_a_derived_workflow_names_its_source_version_and_its_project_type() -> None:
    text = graph_of([*seed_versions(), *fictional_versions()]).decode()
    source = IRIS.item_version(seed_workflow(seed_versions()).reference).value
    derived = next(
        line.split(" ", 1)[0]
        for line in text.splitlines()
        if f"{RDF_TYPE} <{DERIVED_TYPE}>" in line
    )
    assert f"{derived} <http://www.w3.org/ns/prov#wasDerivedFrom> <{source}> ." in text
    assert f"{derived} {RDF_TYPE} <{DMWP.term('Workflow').value}> ." in text


def test_a_derived_step_names_its_exact_source_version() -> None:
    """Spec: FR-WF-7, ADR-0037 D7 (PK-12): a project's copy of a step states the exact version
    it was copied from, as a derived Workflow does."""
    source = next(v for v in seed_versions() if isinstance(v.content, StepContent))
    assert isinstance(source.content, StepContent)
    definition = source.content.definition.model_copy(
        update={"derived_from": (str(source.reference),)}
    )
    copy = ProcessItemVersion(
        reference=VersionRef(ItemId.generate(), GitObjectId("c" * 40)),
        content=source.content.model_copy(update={"definition": definition}),
    )
    text = graph_of([*seed_versions(), copy]).decode()
    derived, origin = IRIS.item_version(copy.reference), IRIS.item_version(source.reference)
    statement = f"<{derived.value}> <http://www.w3.org/ns/prov#wasDerivedFrom> <{origin.value}> ."
    assert statement in text


def test_the_graph_reads_no_version_that_only_lineage_names() -> None:
    """Spec: C1-01 item 4 (Sol r4 S7): the graph states where an item comes from out of the
    item itself, so it reads through the project's libraries only the versions a run reads;
    a version named only as a source, which a library may hold as a draft by then, is never
    read."""
    source = next(v for v in seed_versions() if isinstance(v.content, StepContent))
    assert isinstance(source.content, StepContent)
    elsewhere = VersionRef(ItemId.generate(), GitObjectId("e" * 40))
    definition = source.content.definition.model_copy(update={"derived_from": (str(elsewhere),)})
    copy = ProcessItemVersion(
        reference=VersionRef(ItemId.generate(), GitObjectId("c" * 40)),
        content=source.content.model_copy(update={"definition": definition}),
    )
    graph_input = ProcessGraphInput(
        content_version=CONTENT_VERSION,
        project_id=PROJECT,
        versions=(*seed_versions(), copy),
        types=core_types(),
    )

    assert elsewhere not in unheld_pins(graph_input)


def test_a_runs_reviewed_annotations_are_an_annotation_set() -> None:
    versions = [*seed_versions(), *fictional_versions()]
    text = graph_of(versions).decode()
    annotations = next(
        version
        for version in versions
        if isinstance(version.content, ArtifactContent)
        and version.content.schema_name == ANNOTATION_SET_SCHEMA
    )
    subject = IRIS.item_version(annotations.reference).value
    assert f"<{subject}> {RDF_TYPE} <{DMWP.term('AnnotationSet').value}> ." in text
    assert text.count(f"{RDF_TYPE} <{DMWP.term('AnnotationSet').value}> .") == 1


def test_every_written_term_is_declared_and_every_declared_term_is_written() -> None:
    graph = graph_with_library(pins_the_seed_lacks(), resources=seed_resources())
    context = seed_change_context()
    written = set(_NAMESPACE_TERM.findall((graph + context).decode()))
    assert written <= DMWP.declared, written - DMWP.declared
    # A data type is written where a port takes or gives it, which the seed need not do for
    # every base; `test_data_types.py` ties the bases to the vocabulary instead.
    data_types = {
        name for name in DMWP.declared if core_types().is_data_type(DMWP.term(name).value)
    }
    elsewhere = set(WRITTEN_OUTSIDE_THE_PROCESS_GRAPH)
    expected = (
        DMWP.declared
        - DMWP.abstract
        - DMWP.deprecated
        - set(DMWP.reserved)
        - data_types
        - elsewhere
        - set(AWAITING_THE_WRITER)
    )
    assert expected <= written, sorted(expected - written)
    assert not written & set(AWAITING_THE_WRITER), sorted(written & set(AWAITING_THE_WRITER))
    assert not written & DMWP.deprecated, sorted(written & DMWP.deprecated)
    assert not elsewhere & DMWP.abstract, sorted(elsewhere & DMWP.abstract)


def test_the_writer_states_each_nodes_most_specific_dmw_class_only() -> None:
    """VR-7, V15: no aligned standard class, and no class the process ontology puts above
    another of the same node; a reader derives those with OWL 2 RL. That every `dmwp:` term
    written is in the ontology is the coverage test's job (above)."""
    typed: dict[str, set[str]] = {}
    for line in (graph_with_library() + seed_change_context()).decode().splitlines():
        subject, predicate, object_ = line.removesuffix(" .").split(" ", 2)
        if predicate == RDF_TYPE:
            typed.setdefault(subject, set()).add(object_.strip("<>"))
    aligned = {
        ancestor
        for name in DMWP.declared
        for ancestor in core_types().classes_of(DMWP.term(name).value)
        if not ancestor.startswith(PROCESS_NAMESPACE)
    }
    assert aligned, "the process ontology puts DMW classes under standard ones"
    for subject, classes in typed.items():
        assert not classes & aligned, (subject, classes & aligned)
        for class_ in classes:
            above = core_types().classes_of(class_) - {class_}
            assert not above & classes, (subject, class_, above & classes)


_IN_THE_CLOSURE: Final = {
    "workflow": "?node a dmwp:Workflow , dmwp:ItemVersion , p-plan:Plan , wfdesc:Workflow",
    "step": "?node a dmwp:AgentStepDefinition , dmwp:StepDefinition , dmwp:ItemVersion",
    "workflow step": "?node a dmwp:WorkflowStep , p-plan:Step",
    "parameter": "?node a dmwp:Parameter , p-plan:Variable , wfdesc:Parameter",
}
"""Classes the writer leaves out, each with a node the closure must give them to."""


@pytest.mark.asyncio
async def test_the_owl_2_rl_closure_gives_the_classes_the_writer_leaves_out(
    settings: DmwSettings,
) -> None:
    prefixes = (
        f"PREFIX dmwp: <{PROCESS_NAMESPACE}>\n"
        "PREFIX p-plan: <http://purl.org/net/p-plan#>\n"
        "PREFIX wfdesc: <http://purl.org/wf4ever/wfdesc#>\n"
    )
    questions = tuple(
        CompetencyQuestionCheck(
            check_id=name,
            title=name,
            query=f"{prefixes}SELECT ?node WHERE {{ {pattern} }}",
            expected=None,
            inference=InferenceMode.OWL_2_RL,
        )
        for name, pattern in _IN_THE_CLOSURE.items()
    )
    report = await checked(settings, competency_question_checks=questions)
    counts = {result.check_id: result.solution_count for result in report.results}
    assert all(counts[name] for name in _IN_THE_CLOSURE), counts


def test_a_project_depends_on_its_library_whose_items_bind_roles() -> None:
    text = graph_with_library().decode()
    library = IRIS.project(LIBRARY).value
    project = IRIS.project(PROJECT).value
    assert f"<{library}> {RDF_TYPE} <{DMWP.term('Library').value}> ." in text
    assert f"<{project}> {RDF_TYPE} <{DMWP.term('Project').value}> ." in text
    depends_on = DMWP.term("dependsOn").value
    assert (
        f"<{project}> <{depends_on}> <{IRIS.collection_version(LIBRARY_VERSION).value}> ." in text
    )
    role = f"<{IRIS.base.value}/roles/guideline>"
    assert f"<{DMWP.term('bindsRole').value}> {role} ." in text
    assert f"{role} {RDF_TYPE} <{DMWP.term('Role').value}> ." in text
