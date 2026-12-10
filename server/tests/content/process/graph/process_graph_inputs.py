"""Inputs for the process graph tests: the seed's process items, fictional versions in
every lifecycle state, a fictional library with bindings, and a change context, written
by the real writer and checked by the real check engine."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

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
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.selectors import (
    ItemValueSelector,
)
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.step_responses import (
    ChoiceResponse,
    ReviewOutputResponse,
)
from dmw.content.process.steps import (
    AgentStepDefinition,
    ChangeSetOutput,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import BuiltinToolRef, CorpusProposalTarget, ToolStepDefinition
from dmw.content.process.work_items.boards import WORK_BOARD_SCHEMA
from dmw.content.process.work_items.modelling_issues import MODELLING_ISSUE_SCHEMA
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckRequest, RdfGraphSource
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.process.graph.abstract_step_graph_inputs import abstract_step_versions
from tests.content.process.graph.value_graph_inputs import (
    embedding_tool,
    every_response,
    every_selector,
    every_work_area,
)
from tests.seed.seed_files import seed_items

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.definition_files import ProcessContent
    from dmw.kernel.checks import CheckReport, CompetencyQuestionCheck, ShapesCheck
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


def seed_versions() -> list[ProcessItemVersion]:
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


def _not_yet_proven(seed: list[ProcessItemVersion]) -> ProcessContent:
    """A Workflow marked not yet proven (WI-2.7; O4, built provisionally): its Runs stop before
    agent steps by default."""
    workflow = next(
        version.content for version in seed if isinstance(version.content, WorkflowContent)
    )
    return workflow.model_copy(update={"proven": False})


def fictional_versions() -> list[ProcessItemVersion]:
    """Seed items in every lifecycle state, a step that may propose every item kind, a corpus
    import of each mode, a person step of each response kind, a tool step reading each kind
    of selector, an embedding tool, a Workflow of each work area (P-20), one declaring an
    outcome of each kind of condition (W-22), and one not yet proven (O4)."""
    seed = seed_versions()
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
    corpus_imports = [
        importing.content.model_copy(
            update={
                "definition": importing.content.definition.model_copy(
                    update={
                        "propose": propose.model_copy(
                            update={
                                "target": CorpusProposalTarget(
                                    kind="corpus", corpus="bound", mode=mode
                                )
                            }
                        )
                    }
                )
            }
        )
        for mode in ImportMode
    ]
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
    fictional: list[tuple[str, ProcessContent]] = [
        ("8", every_kind),
        ("8", _instructed(proposing.content)),
        ("a", segment_typed),
        *(("9", corpus_import) for corpus_import in corpus_imports),
        ("c", every_selector(importing.content)),
        ("c", embedding_tool(seed)),
        ("e", _derived(seed)),
        ("f", _annotation_set()),
        ("f", fictional_board()),
        *(("6", person_step) for person_step in every_response(seed)),
        *(("7", themed) for themed in every_work_area(seed)),
        ("b", _not_yet_proven(seed)),
    ]
    versions.extend(
        ProcessItemVersion(
            reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId(blob * 40)),
            content=content,
        )
        for blob, content in fictional
    )
    versions.extend(_talk(seed))
    versions.extend(abstract_step_versions(seed))
    versions.append(_declared_outcome(seed, versions))
    return versions


def _instructed(agent: StepContent) -> StepContent:
    """An agent step with its own agent instructions (WD-1+3 VA-05): here its task prompt's
    version, which the graph writes as given; B's rules, not the graph, refuse placeholders."""
    assert isinstance(agent.definition, AgentStepDefinition)
    instructions = agent.definition.prompt
    return agent.model_copy(
        update={
            "definition": agent.definition.model_copy(update={"agent_instructions": instructions})
        }
    )


def _talk(seed: list[ProcessItemVersion]) -> list[ProcessItemVersion]:
    """A talk step, and a seed review step that offers it (F105)."""
    prompt = next(version for version in seed if version.kind is ProjectItemKind.PROMPT)
    talk = ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40)),
        content=StepContent(
            kind="step",
            definition=TalkStepDefinition(
                kind="talk",
                name="Talk with the agent",
                description="Fictional.",
                prompt=str(prompt.reference),
            ),
        ),
    )
    review = next(
        version
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, HumanStepDefinition)
        and isinstance(version.content.definition.response, ReviewOutputResponse)
    )
    assert isinstance(review.content, StepContent)
    assert isinstance(review.content.definition, HumanStepDefinition)
    response = review.content.definition.response.model_copy(update={"talk": str(talk.reference)})
    offering = review.content.model_copy(
        update={"definition": review.content.definition.model_copy(update={"response": response})}
    )
    return [
        talk,
        ProcessItemVersion(
            reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40)),
            content=offering,
        ),
    ]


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


def fictional_board() -> ArtifactContent:
    """A project's work board of modelling issues, open and resolved (J-XD4)."""
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional modelling issues",
            "media_type": "application/json",
            "schema": WORK_BOARD_SCHEMA,
            "derived_from": [],
            "content": {
                "item_schema": MODELLING_ISSUE_SCHEMA,
                "columns": [
                    {"status": "open", "name": "Open"},
                    {"status": "resolved", "name": "Resolved"},
                ],
            },
        }
    )


DERIVED_TYPE: Final = "https://example.invalid/fictional#ExtractionWorkflow"


def _derived(seed: list[ProcessItemVersion]) -> WorkflowContent:
    """A seed Workflow derived from another seed Workflow's version, typed with a project
    term (processes.md P-18)."""
    source = seed_workflow(seed)
    assert isinstance(source.content, WorkflowContent)
    return source.content.model_copy(
        update={"derived_from": (str(source.reference),), "types": (DERIVED_TYPE,)}
    )


def _declared_outcome(
    seed: list[ProcessItemVersion], fictional: list[ProcessItemVersion]
) -> ProcessItemVersion:
    """A Workflow declaring an outcome condition of each kind (W-22), each on a step that gives
    what it tests: the seed's check step's report, a fictional agent step's proposed change set
    and a fictional person step's choice, as the definition checks require."""

    def step_where(versions: list[ProcessItemVersion], test: Callable[[object], bool]) -> str:
        return str(
            next(
                version.reference
                for version in versions
                if isinstance(version.content, StepContent) and test(version.content.definition)
            )
        )

    def checks(definition: object) -> bool:
        return isinstance(definition, ToolStepDefinition) and definition.tool_reference == (
            BuiltinToolRef(name="run_checks", version=1)
        )

    def proposes(definition: object) -> bool:
        return isinstance(definition, AgentStepDefinition) and isinstance(
            definition.output, ChangeSetOutput
        )

    def asks(definition: object) -> bool:
        return isinstance(definition, HumanStepDefinition) and isinstance(
            definition.response, ChoiceResponse
        )

    uses = (("check", step_where(seed, checks)), ("propose", step_where(fictional, proposes)))
    content = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Promise a fictional outcome",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": key,
                    "step": step,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
                for key, step in (*uses, ("ask", step_where(fictional, asks)))
            ],
            "exports": {"result": {"from_step": "propose", "part": "result"}},
            "outcome_conditions": [
                {"kind": "check_passes", "step": "check", "part": "report"},
                {"kind": "change_set_merged", "step": "propose", "part": "result"},
                {"kind": "choice_made", "step": "ask", "choice": "keep"},
            ],
            "derived_from": None,
        }
    )
    return ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40)),
        content=content,
    )


def seed_workflow(seed: list[ProcessItemVersion]) -> ProcessItemVersion:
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


def fictional_library() -> LibraryGraphInput:
    """A fictional library: a step that reads the guideline by role, and its bindings."""
    step = next(
        version
        for version in seed_versions()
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


def graph_of(
    versions: list[ProcessItemVersion], libraries: tuple[LibraryGraphInput, ...] = ()
) -> bytes:
    return process_graph(
        ProcessGraphInput(
            content_version=CONTENT_VERSION,
            project_id=PROJECT,
            versions=tuple(versions),
            types=core_types(),
            curators={kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS},
            libraries=libraries,
            builtin_tools=ThreadsStepCatalogue().listing().builtin_tools,
        ),
        IRIS,
    )


def graph_with_library(extra: tuple[ProcessItemVersion, ...] = ()) -> bytes:
    """The seed, fictional versions, and a project's bindings pinning a library."""
    seed = seed_versions()
    guideline = next(version for version in seed if version.kind is ProjectItemKind.ARTIFACT)
    workflow = next(version for version in seed if version.kind is ProjectItemKind.WORKFLOW)
    bindings = _bindings(
        ModuleKind.PROJECT,
        roles={"guideline": str(guideline.reference.item_id)},
        pins=True,
        workflows=(str(workflow.reference.item_id),),
    )
    return graph_of([*seed, *fictional_versions(), bindings, *extra], (fictional_library(),))


async def checked(
    settings: DmwSettings,
    *,
    shapes_checks: tuple[ShapesCheck, ...] = (),
    competency_question_checks: tuple[CompetencyQuestionCheck, ...] = (),
    extra: tuple[ProcessItemVersion, ...] = (),
) -> CheckReport:
    """Checks on the seed's graph with a library and a change context."""
    vocabulary = RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        return await engine.run_checks(
            CheckRequest(
                model=(vocabulary,),
                data=(
                    RdfGraphSource(name="process graph", turtle=graph_with_library(extra)),
                    RdfGraphSource(name="change context", turtle=seed_change_context()),
                ),
                shapes_checks=shapes_checks,
                competency_question_checks=competency_question_checks,
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()


def seed_change_context() -> bytes:
    """A change set at the content version that replaces an older version of the first seed
    item (VR-5)."""
    first = seed_versions()[0].reference
    previous = VersionRef(item_id=first.item_id, version=GitObjectId("5" * 40))
    return change_context({first: previous}, CONTENT_VERSION, IRIS)
