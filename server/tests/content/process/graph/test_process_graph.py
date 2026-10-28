"""The process graph (process-governance.md PG-2): a pure, blank-node-free, deterministic
function of a content version's process items, and the vocabulary coverage test that ties
the exporter to `dmw-process.ttl` in both directions (PG-1)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.import_input import ImportMode
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA, ModuleKind
from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.definition_values import RoleItemSelector
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import (
    LibraryGraphInput,
    ProcessGraphInput,
    change_context,
    process_graph,
)
from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_NAMESPACE,
    PROCESS_VOCABULARY_VERSION,
)
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.selectors import ItemValueSelector
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import ChangeSetOutput, StepContent
from dmw.content.process.tool_steps import CorpusProposalTarget, ToolStepDefinition
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.seed.seed_files import seed_items

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.kernel.config import DmwSettings

IRIS: Final = InstanceIris("http://dmw.test/id")
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("a" * 40)
)
PROJECT: Final = ProjectId.generate()
CURATOR: Final = UserId.generate()
LIBRARY: Final = ProjectId.generate()
LIBRARY_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("b" * 40)
)
RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
_NAMESPACE_TERM: Final = re.compile(re.escape(f"<{PROCESS_NAMESPACE}") + r"([A-Za-z]+)>")


def _seed_versions() -> list[ProcessItemVersion]:
    return [
        item.version
        for item in seed_items()
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    ]


def _with_lifecycle(content: ProcessContent, lifecycle: ItemLifecycle) -> ProcessContent:
    if isinstance(content, StepContent):
        definition = content.definition.model_copy(update={"lifecycle": lifecycle})
        return content.model_copy(update={"definition": definition})
    return content.model_copy(update={"lifecycle": lifecycle})


def _fictional_versions() -> list[ProcessItemVersion]:
    """Seed items in every lifecycle state, and a step that may propose every item kind."""
    seed = _seed_versions()
    replacement = str(seed[0].reference.item_id)
    states = [
        ItemLifecycle(state=LifecycleState.DRAFT),
        ItemLifecycle(
            state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by=replacement
        ),
        ItemLifecycle(state=LifecycleState.RETIRED, reason="Fictional.", replaced_by="none"),
        ItemLifecycle(state=LifecycleState.WITHDRAWN, reason="Fictional: unsafe."),
    ]
    versions = [
        ProcessItemVersion(
            reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId(f"{index}" * 40)),
            content=_with_lifecycle(version.content, lifecycle),
        )
        for index, (version, lifecycle) in enumerate(zip(seed, states, strict=False), start=1)
    ]
    proposing = next(
        version
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(getattr(version.content.definition, "output", None), ChangeSetOutput)
    )
    assert isinstance(proposing.content, StepContent)
    output = ChangeSetOutput(
        kind="change_set", allowed_item_kinds=tuple(ProjectItemKind), required=True
    )
    every_kind = proposing.content.model_copy(
        update={"definition": proposing.content.definition.model_copy(update={"output": output})}
    )
    importing = next(
        version
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, ToolStepDefinition)
        and version.content.definition.propose is not None
    )
    assert isinstance(importing.content, StepContent)
    assert isinstance(importing.content.definition, ToolStepDefinition)
    propose = importing.content.definition.propose
    assert propose is not None
    corpus = CorpusProposalTarget(kind="corpus", corpus="bound", mode=ImportMode.UPSERT)
    corpus_import = importing.content.model_copy(
        update={
            "definition": importing.content.definition.model_copy(
                update={"propose": propose.model_copy(update={"target": corpus})}
            )
        }
    )
    passage = InputDeclaration(
        name="passage",
        accepts=(TypeRef(type=BaseType.SEGMENT.value, segment_type="paragraph"),),
        required=True,
        label="Passage",
        description="",
    )
    segment_typed = proposing.content.model_copy(
        update={
            "definition": proposing.content.definition.model_copy(
                update={"declared_inputs": (passage,)}
            )
        }
    )
    versions.extend(
        ProcessItemVersion(
            reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId(blob * 40)),
            content=content,
        )
        for blob, content in (
            ("8", every_kind),
            ("a", segment_typed),
            ("9", corpus_import),
            ("e", _derived(seed)),
            ("f", _annotation_set()),
        )
    )
    return versions


def _annotation_set() -> ArtifactContent:
    """A run's reviewed annotations, as the server proposes them (processes.md P-7)."""
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Annotations of fictional-1",
            "description": "The reviewed annotations of a fictional entry from its run.",
            "media_type": "application/json",
            "schema": ANNOTATION_SET_SCHEMA,
            "derived_from": [],
            "content": {"annotations": []},
        }
    )


DERIVED_TYPE: Final = "https://example.invalid/fictional#ExtractionWorkflow"


def _derived(seed: list[ProcessItemVersion]) -> WorkflowContent:
    """A seed Workflow derived from another seed Workflow's version, typed with a project
    term (processes.md P-18)."""
    source = _seed_workflow(seed)
    assert isinstance(source.content, WorkflowContent)
    return source.content.model_copy(
        update={"derived_from": (str(source.reference),), "types": (DERIVED_TYPE,)}
    )


def _seed_workflow(seed: list[ProcessItemVersion]) -> ProcessItemVersion:
    return next(version for version in seed if version.kind is ProjectItemKind.WORKFLOW)


def _bindings(
    module: ModuleKind, *, roles: dict[str, str], pins: bool, workflows: tuple[str, ...] = ()
) -> ProcessItemVersion:
    content = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Binds the fictional roles of the library's items.",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": {
                "module": module.value,
                "libraries": {str(LIBRARY): str(LIBRARY_VERSION)} if pins else {},
                "roles": dict(roles),
                "workflows": list(workflows),
            },
        }
    )
    return ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40)),
        content=content,
    )


def _library() -> LibraryGraphInput:
    """A fictional library: a step that reads the guideline by role, and its bindings."""
    step = next(
        version
        for version in _seed_versions()
        if isinstance(version.content, StepContent)
        and any(
            isinstance(source, SelectorSource) and isinstance(source.selector, ItemValueSelector)
            for source in getattr(version.content.definition, "placeholders", {}).values()
        )
    )
    assert isinstance(step.content, StepContent)
    placeholders = {
        name: (
            source.model_copy(
                update={
                    "selector": source.selector.model_copy(
                        update={"item": RoleItemSelector(role="guideline")}
                    )
                }
            )
            if isinstance(source, SelectorSource) and isinstance(source.selector, ItemValueSelector)
            else source
        )
        for name, source in step.content.definition.placeholders.items()  # type: ignore[union-attr]
    }
    by_role = step.content.model_copy(
        update={
            "definition": step.content.definition.model_copy(update={"placeholders": placeholders})
        }
    )
    return LibraryGraphInput(
        project_id=LIBRARY,
        content_version=LIBRARY_VERSION,
        versions=(
            ProcessItemVersion(
                reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40)),
                content=by_role,
            ),
            _bindings(ModuleKind.LIBRARY, roles={}, pins=False),
        ),
    )


def _graph(
    versions: list[ProcessItemVersion], libraries: tuple[LibraryGraphInput, ...] = ()
) -> bytes:
    return process_graph(
        ProcessGraphInput(
            content_version=CONTENT_VERSION,
            project_id=PROJECT,
            versions=tuple(versions),
            curators={kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS},
            libraries=libraries,
        ),
        IRIS,
    )


def _with_library() -> bytes:
    """The seed, fictional versions, and a project's bindings pinning a library."""
    seed = _seed_versions()
    guideline = next(version for version in seed if version.kind is ProjectItemKind.ARTIFACT)
    workflow = next(version for version in seed if version.kind is ProjectItemKind.WORKFLOW)
    bindings = _bindings(
        ModuleKind.PROJECT,
        roles={"guideline": str(guideline.reference.item_id)},
        pins=True,
        workflows=(str(workflow.reference.item_id),),
    )
    return _graph([*seed, *_fictional_versions(), bindings], (_library(),))


def test_bindings_name_the_library_workflows_a_project_runs() -> None:
    workflow = next(v for v in _seed_versions() if v.kind is ProjectItemKind.WORKFLOW)
    text = _with_library().decode()
    named = IRIS.item(workflow.reference.item_id).value
    assert f"<{DMWP.term('runsWorkflow').value}> <{named}> ." in text


def test_the_graph_of_the_seed_is_deterministic_and_has_no_blank_nodes() -> None:
    versions = _seed_versions()
    first = _graph(versions)
    shuffled = list(reversed(versions))
    assert _graph(shuffled) == first
    assert b"_:" not in first
    assert first.endswith(b" .\n")


def test_a_workflow_is_a_plan_of_its_step_uses_with_pins_and_data_links() -> None:
    text = _graph(_seed_versions()).decode()
    workflow = next(v for v in _seed_versions() if v.kind is ProjectItemKind.WORKFLOW)
    subject = IRIS.item_version(workflow.reference).value
    first_key = workflow.content.steps[0].key  # type: ignore[union-attr]
    step_use = f"<{subject}/steps/{first_key}>"
    assert f"{step_use} <http://purl.org/net/p-plan#isStepOfPlan> <{subject}> ." in text
    assert f"{step_use} <{DMWP.term('runs').value}> " in text
    assert f"<{subject}> {RDF_TYPE} <http://purl.org/wf4ever/wfdesc#Workflow> ." in text
    # A data link's source names the step use that produces it (checks.md TA-5, PS-13).
    assert "/outputs/" in text
    assert f"<http://purl.org/net/p-plan#isOutputVarOf> <{subject}/steps/" in text


def test_a_derived_workflow_names_its_source_version_and_its_project_type() -> None:
    text = _graph([*_seed_versions(), *_fictional_versions()]).decode()
    source = IRIS.item_version(_seed_workflow(_seed_versions()).reference).value
    derived = next(
        line.split(" ", 1)[0]
        for line in text.splitlines()
        if f"{RDF_TYPE} <{DERIVED_TYPE}>" in line
    )
    assert f"{derived} <{DMWP.term('derivedFrom').value}> <{source}> ." in text
    assert f"{derived} <http://www.w3.org/ns/prov#wasDerivedFrom> <{source}> ." in text
    assert f"{derived} {RDF_TYPE} <{DMWP.term('Workflow').value}> ." in text


def test_a_runs_reviewed_annotations_are_an_annotation_set() -> None:
    versions = [*_seed_versions(), *_fictional_versions()]
    text = _graph(versions).decode()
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
    graph = _with_library()
    context = change_context(
        [version.reference for version in _seed_versions()[:1]], CONTENT_VERSION, IRIS
    )
    written = set(_NAMESPACE_TERM.findall((graph + context).decode()))
    assert written <= DMWP.declared, written - DMWP.declared
    # A data type is written where a port takes or gives it, which the seed need not do for
    # every base; `test_data_types.py` ties the bases to the vocabulary instead.
    data_types = {
        name for name in DMWP.declared if core_types().is_data_type(DMWP.term(name).value)
    }
    expected = DMWP.declared - DMWP.abstract - set(DMWP.reserved) - data_types
    assert expected <= written, sorted(expected - written)


def test_every_node_states_the_classes_the_vocabulary_puts_its_class_under() -> None:
    """PG-1: a consumer needs no reasoner, and the alignments live only in the file."""
    typed: dict[str, set[str]] = {}
    for line in _with_library().decode().splitlines():
        subject, predicate, object_ = line.removesuffix(" .").split(" ", 2)
        if predicate == RDF_TYPE:
            typed.setdefault(subject, set()).add(object_.strip("<>"))
    for subject, classes in typed.items():
        for class_ in classes:
            assert core_types().classes_of(class_) <= classes, (subject, class_)
    parameter = DMWP.term("Parameter").value
    assert any(
        parameter in classes
        and {
            "http://purl.org/net/p-plan#Variable",
            "https://bioschemas.org/terms/FormalParameter",
        }
        <= classes
        for classes in typed.values()
    )


@pytest.mark.asyncio
async def test_the_graph_conforms_to_the_vocabulary_shapes(settings: DmwSettings) -> None:
    graph = _with_library()
    vocabulary = RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(vocabulary,),
                data=(RdfGraphSource(name="process graph", turtle=graph),),
                shapes_checks=(
                    ShapesCheck(PROCESS_VOCABULARY_VERSION, vocabulary, InferenceMode.NONE),
                ),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    assert result.status is CheckStatus.PASSED, [finding.message for finding in result.findings]


def test_a_project_depends_on_its_library_whose_items_bind_roles() -> None:
    text = _with_library().decode()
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
