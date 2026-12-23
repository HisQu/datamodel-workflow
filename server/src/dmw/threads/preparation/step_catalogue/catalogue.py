"""The step catalogue: what steps may name, declared where it is implemented (W-12,
processes.md P-3, P-6).

Module B checks definitions against this through its `StepCatalogue` port and never
imports module C. Selector versions and their value renderings come from the renderers
in `rendering.py` and `selector_values.py`, compaction methods from `compaction.py`, the
DMW tools from `DMW_TOOLS`, which the MCP endpoint implements one by one (a test holds the
two lists together), and built-in tools from `BUILTIN_TOOLS`, which `builtin_tools.py`
runs.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import (
    AgentStepDefinition,
    BuiltinToolRef,
    CatalogueBuiltinTool,
    CatalogueSelectorVersion,
    CatalogueTool,
    ModelUse,
    SelectorKind,
    StepCatalogueListing,
    ToolInput,
    ToolInterface,
    ToolResource,
    ValueKind,
)
from dmw.threads.domain.path_corrections import CORRECT_RESULT_TOOL
from dmw.threads.preparation.compaction import COMPACTION_CATALOGUE, compaction_parameter_problems
from dmw.threads.preparation.step_catalogue import take_over_catalogue
from dmw.threads.preparation.step_catalogue.batch_catalogue import BATCH_DESCRIPTIONS, BATCH_TOOLS
from dmw.threads.preparation.step_catalogue.derived_records_catalogue import (
    DERIVED_RECORDS_DESCRIPTIONS,
    DERIVED_RECORDS_TOOLS,
)
from dmw.threads.preparation.step_catalogue.document_records_catalogue import (
    DOCUMENT_RECORDS_DESCRIPTIONS,
    DOCUMENT_RECORDS_TOOLS,
)
from dmw.threads.preparation.step_catalogue.import_merge_catalogue import (
    IMPORT_MERGE_DESCRIPTIONS,
    IMPORT_MERGE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import (
    CLEANUP_TOOLS,
    cleanup_interface,
)
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    ONTOLOGY_RELEASE_DESCRIPTIONS,
    ONTOLOGY_RELEASE_PERMISSIONS,
    ONTOLOGY_RELEASE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.ontology_slice_catalogue import (
    ONTOLOGY_SLICE_DESCRIPTIONS,
    ONTOLOGY_SLICE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.release_catalogue import (
    RELEASE_DESCRIPTIONS,
    RELEASE_PERMISSIONS,
    RELEASE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    UPSTREAM_IMPORT_DESCRIPTIONS,
    UPSTREAM_IMPORT_START_READERS,
    UPSTREAM_IMPORT_TOOLS,
)
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    UPSTREAM_PROPOSAL_DESCRIPTIONS,
    UPSTREAM_PROPOSAL_PERMISSIONS,
    UPSTREAM_PROPOSAL_TOOLS,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.threads.ports import RunPermission

CHECK_INSTANCE_DATA_TOOL: Final = "check_instance_data"
SUBMIT_INSTANCE_DATA_TOOL: Final = "submit_instance_data"
DRAFT_TOOLS: Final = frozenset({CHECK_INSTANCE_DATA_TOOL, SUBMIT_INSTANCE_DATA_TOOL})
"""The tools that read the turn's draft file (threads.md T-3b)."""

DMW_TOOLS: Final[Mapping[str, CatalogueTool]] = MappingProxyType(
    {
        tool.name: tool
        for tool in (
            CatalogueTool("read_source_text", submits=None, resource=ToolResource.CORPUS),
            CatalogueTool("search_corpus", submits=None, resource=ToolResource.CORPUS),
            CatalogueTool("describe_corpus", submits=None, resource=ToolResource.CORPUS),
            CatalogueTool("search_ontology_terms", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("read_ontology_slice", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("select_ontology_slice", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("read_term_cards", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("find_term_usage", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("list_ontology_modules", submits=None, resource=ToolResource.MODEL),
            CatalogueTool("read_competency_questions", submits=None, resource=ToolResource.MODEL),
            CatalogueTool(
                "search_reference_vocabularies",
                submits=None,
                resource=ToolResource.REFERENCE_VOCABULARIES,
            ),
            CatalogueTool(
                "read_reference_concept", submits=None, resource=ToolResource.REFERENCE_VOCABULARIES
            ),
            CatalogueTool(
                "search_dmw_vocabulary", submits=None, resource=ToolResource.PROCESS_ITEMS
            ),
            CatalogueTool("read_dmw_term", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("read_data_type", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("search_threads", submits=None, resource=ToolResource.THREAD_HISTORY),
            CatalogueTool(
                "read_thread_entries", submits=None, resource=ToolResource.THREAD_HISTORY
            ),
            CatalogueTool("search_memories", submits=None, resource=ToolResource.THREAD_HISTORY),
            CatalogueTool("read_memories", submits=None, resource=ToolResource.THREAD_HISTORY),
            CatalogueTool(
                "save_memory", submits=None, resource=ToolResource.THREAD_HISTORY, writes=True
            ),
            CatalogueTool("list_skills", submits=None, resource=ToolResource.SKILLS),
            CatalogueTool("read_skill", submits=None, resource=ToolResource.SKILLS),
            CatalogueTool("read_skill_file", submits=None, resource=ToolResource.SKILLS),
            CatalogueTool("list_process_items", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("find_process_items", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("item_usages", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("read_process_graph", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("read_process_item", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool("validate_definition", submits=None, resource=ToolResource.PROCESS_ITEMS),
            CatalogueTool(
                "run_tool", submits=None, resource=ToolResource.PROCESS_ITEMS, writes=True
            ),
            CatalogueTool(
                "propose_change_set",
                submits=ValueKind.CHANGE_SET,
                resource=ToolResource.CHANGE_SETS,
                writes=True,
            ),
            CatalogueTool(
                "run_checks", submits=None, resource=ToolResource.CHANGE_SETS, writes=True
            ),
            CatalogueTool("read_change_set", submits=None, resource=ToolResource.CHANGE_SETS),
            CatalogueTool(
                "resubmit_change_set",
                submits=None,
                resource=ToolResource.CHANGE_SETS,
                writes=True,
            ),
            CatalogueTool(
                "submit_annotations",
                submits=ValueKind.ANNOTATIONS,
                resource=ToolResource.STEP_OUTPUT,
                writes=True,
            ),
            CatalogueTool(
                CHECK_INSTANCE_DATA_TOOL, submits=None, resource=ToolResource.STEP_OUTPUT
            ),
            CatalogueTool(
                SUBMIT_INSTANCE_DATA_TOOL,
                submits=ValueKind.INSTANCE_DATA,
                resource=ToolResource.STEP_OUTPUT,
                writes=True,
            ),
            CatalogueTool(
                CORRECT_RESULT_TOOL,
                submits=None,
                resource=ToolResource.STEP_OUTPUT,
                writes=True,
            ),
            CatalogueTool(
                "propose_term_candidates",
                submits=None,
                resource=ToolResource.CHANGE_SETS,
                writes=True,
            ),
            # The rest of a result too large for one answer (mcp-endpoint.md, Results in
            # parts): what its own tool read, so every turn reaches it.
            CatalogueTool("read_result_part", submits=None, resource=ToolResource.THREAD_HISTORY),
        )
    }
)
"""The MCP endpoint's tools (mcp-endpoint.md, Tools; processes.md, Provided interface)."""

SKILL_TOOLS: Final = tuple(
    name for name, tool in DMW_TOOLS.items() if tool.resource is ToolResource.SKILLS
)
"""Always on for a step with skills (processes.md P-10, delivery 2); each call is still
checked against the turn's skills."""


MEMORY_READS: Final = ("search_memories", "read_memories")
"""The person's own memories, read (memory.md MEM-3): the memory setting gives them, as the
reply tools' default while memories are on (`dmw.threads.memories.MEMORY_REPLY_TOOLS`)."""

READ_REACH: Final = tuple(
    name
    for name, tool in DMW_TOOLS.items()
    if not tool.writes
    and tool.resource not in {ToolResource.SKILLS, ToolResource.STEP_OUTPUT}
    and name not in MEMORY_READS
)
"""What every agent turn of a Run may read, whatever its step names (threads.md T-3a): every
DMW tool that does not write, but a turn's own skills (P-10), personal memories (MEM-3),
which their own settings give, and the check of a step's own draft, which comes with its
submission. Each call is still checked against the host's rights."""

SKILL_READS: Final = frozenset(
    name for name, tool in DMW_TOOLS.items() if tool.resource is ToolResource.SKILLS
)
"""The MCP reads of a turn's skills (P-10 item 2), for a host without a Run's box. A host
with one has the skills as files there (threads.md T-3c), so it is offered no second way."""


def step_dmw_tools(step: AgentStepDefinition) -> list[str]:
    """The DMW tools a turn of `step` names: its own, the skill tools if it uses skills, and
    the draft's check beside `submit_instance_data` (threads.md T-3b): what a step submits
    from its draft file, it can check first. The Run's reads come on top
    (`turn_policy.with_read_reach`)."""
    tools = dict.fromkeys(step.tools.dmw)
    if SUBMIT_INSTANCE_DATA_TOOL in tools:
        tools[CHECK_INSTANCE_DATA_TOOL] = None
    if step.skills:
        tools.update(dict.fromkeys(SKILL_TOOLS))
    return list(tools)


def with_draft_tools(names: Sequence[str], *, has_draft: bool) -> list[str]:
    """The DMW tools a turn is offered, in its tool list and its note alike: a turn without
    a draft file is offered no tool that reads one, whatever its step or the Thread's reply
    tools name (#272)."""
    return list(names) if has_draft else [name for name in names if name not in DRAFT_TOOLS]


SELECTORS: Final[Mapping[tuple[SelectorKind, int], CatalogueSelectorVersion]] = MappingProxyType(
    {
        (entry.kind, entry.version): entry
        for entry in (
            CatalogueSelectorVersion(
                SelectorKind.SUBJECT_TEXT, 1, ValueKind.TEXT_UNITS, renders_text=True
            ),
            CatalogueSelectorVersion(SelectorKind.SUBJECT_TEXT, 2, None, renders_text=True),
            CatalogueSelectorVersion(SelectorKind.LABEL_LIST, 1, ValueKind.ITEM, renders_text=True),
            CatalogueSelectorVersion(SelectorKind.ONTOLOGY_TERMS, 1, None, renders_text=True),
            CatalogueSelectorVersion(
                SelectorKind.ONTOLOGY_TERMS, 2, ValueKind.TERM_CARDS, renders_text=True
            ),
            CatalogueSelectorVersion(
                SelectorKind.ONTOLOGY_TERMS, 3, ValueKind.TERM_CARDS, renders_text=True
            ),
            CatalogueSelectorVersion(
                SelectorKind.COMPETENCY_QUESTIONS, 1, ValueKind.TEXT_UNITS, renders_text=True
            ),
            CatalogueSelectorVersion(SelectorKind.ITEM, 1, ValueKind.ITEM, renders_text=True),
            CatalogueSelectorVersion(
                SelectorKind.FEW_SHOT_EXAMPLES, 1, ValueKind.TEXT_UNITS, renders_text=True
            ),
            CatalogueSelectorVersion(
                SelectorKind.SOURCE_SCOPE, 1, ValueKind.TEXT_UNITS, renders_text=False
            ),
            CatalogueSelectorVersion(
                SelectorKind.SOURCE_VERSION, 1, ValueKind.SOURCE_VERSION, renders_text=False
            ),
            CatalogueSelectorVersion(SelectorKind.EARLIER_RESULTS, 1, None, renders_text=True),
            CatalogueSelectorVersion(
                SelectorKind.ACCEPTED_INSTANCE_DATA, 1, ValueKind.TEXT_UNITS, renders_text=False
            ),
            CatalogueSelectorVersion(
                SelectorKind.ACCEPTED_INSTANCE_DATA, 2, ValueKind.TEXT_UNITS, renders_text=False
            ),
            CatalogueSelectorVersion(
                SelectorKind.REFERENCE_VOCABULARIES, 1, ValueKind.TEXT_UNITS, renders_text=False
            ),
            CatalogueSelectorVersion(
                SelectorKind.DERIVED_RECORDS, 1, ValueKind.TEXT_UNITS, renders_text=False
            ),
            CatalogueSelectorVersion(
                SelectorKind.CORPUS_DOCUMENTS, 1, ValueKind.TEXT_UNITS, renders_text=False
            ),
        )
    }
)
"""Selector versions, their tool-input values and whether they render prompt text."""

RUN_CHECKS: Final = BuiltinToolRef(name="run_checks", version=1)
CHECKED_CHANGE_SET_INPUT: Final = "change_set"
CHECKED_INSTANCE_DATA_INPUT: Final = "instance_data"
CHECK_REPORT_OUTPUT: Final = "report"
CHECK_ANNOTATIONS: Final = BuiltinToolRef(name="check_annotations", version=1)
CHECKED_ANNOTATIONS_INPUT: Final = "annotations"
SAVE_ANNOTATIONS: Final = BuiltinToolRef(name="save_annotations", version=1)
SAVED_ANNOTATIONS_INPUT: Final = "annotations"
SAVED_CHANGE_SET: Final = "change_set"
"""The input it may be given and the output it gives: the change set holding the set."""
MERGE_CHANGE_SET: Final = BuiltinToolRef(name="merge_change_set", version=1)
MERGED_CHANGE_SET_INPUT: Final = "change_set"
MERGE_OUTPUT: Final = "merged"

BUILTIN_TOOLS: Final[Mapping[BuiltinToolRef, ToolInterface]] = MappingProxyType(
    {
        RUN_CHECKS: ToolInterface(
            inputs=MappingProxyType(
                {
                    CHECKED_CHANGE_SET_INPUT: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=False,
                        description=(
                            "The change set whose head is checked; without one, the merged "
                            "model version the Thread is bound to, as a release is checked."
                        ),
                    ),
                    CHECKED_INSTANCE_DATA_INPUT: ToolInput(
                        accepts=(ValueKind.INSTANCE_DATA,),
                        required=False,
                        description=(
                            "Instance data checked instead, at its own data model version, as "
                            "its acceptance checks it: the terms, the reasoning, then the shapes."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({CHECK_REPORT_OUTPUT: ValueKind.CHECK_REPORT}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
        CHECK_ANNOTATIONS: ToolInterface(
            inputs=MappingProxyType(
                {
                    CHECKED_ANNOTATIONS_INPUT: ToolInput(
                        accepts=(ValueKind.ANNOTATIONS,),
                        required=True,
                        description=(
                            "The annotation set to check, at the document and label list "
                            "versions it names."
                        ),
                    )
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({CHECK_REPORT_OUTPUT: ValueKind.CHECK_REPORT}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
        SAVE_ANNOTATIONS: ToolInterface(
            inputs=MappingProxyType(
                {
                    SAVED_ANNOTATIONS_INPUT: ToolInput(
                        accepts=(ValueKind.ANNOTATIONS,),
                        required=True,
                        description="The reviewed annotation set to save.",
                    ),
                    SAVED_CHANGE_SET: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=False,
                        description=(
                            "The change set to save it in, at the head given; without one, "
                            "the change set this step opened in this Run, or a new one."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({SAVED_CHANGE_SET: ValueKind.CHANGE_SET}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
        MERGE_CHANGE_SET: ToolInterface(
            inputs=MappingProxyType(
                {
                    MERGED_CHANGE_SET_INPUT: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=True,
                        description=(
                            "A curator's merge answer of a review step: the change set at the "
                            "head they asked to merge."
                        ),
                    )
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({MERGE_OUTPUT: ValueKind.TEXT}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
        **BATCH_TOOLS,
        **{reference: cleanup_interface(tool) for reference, tool in CLEANUP_TOOLS.items()},
        **RELEASE_TOOLS,
        **ONTOLOGY_RELEASE_TOOLS,
        **ONTOLOGY_SLICE_TOOLS,
        **DERIVED_RECORDS_TOOLS,
        **UPSTREAM_IMPORT_TOOLS,
        **take_over_catalogue.TAKE_OVER_TOOLS,
        **UPSTREAM_PROPOSAL_TOOLS,
        **DOCUMENT_RECORDS_TOOLS,
        **IMPORT_MERGE_TOOLS,
    }
)
"""Built-in tools (P-3): SHACL, competency questions, consistency and unsatisfiable
classes over a change-set head or the bound model version, through D's check contract, or
instance data's checks before its acceptance (E3); the spans and labels of an annotation set
(workflow-design-proposal.md 0.4), and its saving into a change set (G2); the merge of a
change set; an import of pinned upstream modules (E3) and a reviewed change proposed back to
them (M6); the four stateless steps of the memory cleanup (memory.md MEM-6); the release and
its publication (ADR-0026 slice 3b); and an ontology module's publication (V14)."""

BUILTIN_TOOL_DESCRIPTIONS: Final[Mapping[BuiltinToolRef, str]] = MappingProxyType(
    {
        RUN_CHECKS: "Run the project's checks (shapes, competency questions, consistency and "
        "unsatisfiable classes) on a change set's head, or without one on the bound model "
        "version, and report the results. Given instance data instead, check it as its "
        "acceptance does: the terms, the reasoning, then the shapes.",
        CHECK_ANNOTATIONS: "Check an annotation set with the checks every submission passes: "
        "each quote at its offsets in its source, each label in its label list, no span "
        "marked twice with one label. Overlapping spans pass.",
        SAVE_ANNOTATIONS: "Save a reviewed annotation set as its artifact in a change set: the "
        "one given, the one this step opened in this Run, or a new one. A rerun replaces "
        "the set it saved before, or leaves it when nothing changed.",
        MERGE_CHANGE_SET: "Merge the change set a curator asked to merge in the review step "
        "before it, as that curator, after module B checks the merge rules again (ADR-0026-D2).",
        **BATCH_DESCRIPTIONS,
        **{reference: tool.description for reference, tool in CLEANUP_TOOLS.items()},
        **RELEASE_DESCRIPTIONS,
        **ONTOLOGY_RELEASE_DESCRIPTIONS,
        **ONTOLOGY_SLICE_DESCRIPTIONS,
        **DERIVED_RECORDS_DESCRIPTIONS,
        **UPSTREAM_IMPORT_DESCRIPTIONS,
        **take_over_catalogue.TAKE_OVER_DESCRIPTIONS,
        **UPSTREAM_PROPOSAL_DESCRIPTIONS,
        **DOCUMENT_RECORDS_DESCRIPTIONS,
        **IMPORT_MERGE_DESCRIPTIONS,
    }
)


BUILTIN_TOOL_PERMISSIONS: Final[Mapping[BuiltinToolRef, RunPermission]] = MappingProxyType(
    {**RELEASE_PERMISSIONS, **ONTOLOGY_RELEASE_PERMISSIONS, **UPSTREAM_PROPOSAL_PERMISSIONS}
)
"""The built-in tools whose effect runs under a project permission of the person who confirmed
it, checked again when it runs (`release_effects`, `ontology_release_effects`); a Run of a
Workflow with one needs it of whoever starts the Run or answers its steps (`RunPermission`)."""


BUILTIN_START_READERS: Final[Mapping[tuple[BuiltinToolRef, str], Callable[[str], object]]] = (
    MappingProxyType({**UPSTREAM_IMPORT_START_READERS})
)
"""The built-in tools' inputs, by tool and input name, whose text values a reader of the
owning module checks when a Run starts (`start_values.read_builtin_inputs`); its refusal
stops the start before anything is written."""


@final
class ThreadsStepCatalogue:
    """`StepCatalogue` of module C."""

    __slots__ = ()

    def tool(self, name: str) -> CatalogueTool | None:
        return DMW_TOOLS.get(name)

    def selector_versions(self, kind: SelectorKind) -> frozenset[int]:
        return frozenset(version for selector_kind, version in SELECTORS if selector_kind is kind)

    def selector_value_kind(self, kind: SelectorKind, version: int) -> ValueKind | None:
        selector = SELECTORS.get((kind, version))
        return selector.value_kind if selector is not None else None

    def selector_renders_text(self, kind: SelectorKind, version: int) -> bool:
        selector = SELECTORS.get((kind, version))
        return selector is not None and selector.renders_text

    def builtin_tool(self, reference: BuiltinToolRef) -> ToolInterface | None:
        return BUILTIN_TOOLS.get(reference)

    def compaction_parameter_problems(
        self,
        method: str,
        version: int,
        parameters: Mapping[str, JsonValue],
        placeholder_names: frozenset[str],
    ) -> Sequence[str] | None:
        return compaction_parameter_problems(method, version, parameters, placeholder_names)

    def listing(self) -> StepCatalogueListing:
        return StepCatalogueListing(
            dmw_tools=tuple(DMW_TOOLS.values()),
            selector_versions=tuple(SELECTORS.values()),
            compaction_methods=COMPACTION_CATALOGUE,
            builtin_tools=tuple(
                CatalogueBuiltinTool(
                    reference=reference,
                    description=BUILTIN_TOOL_DESCRIPTIONS[reference],
                    interface=interface,
                )
                for reference, interface in BUILTIN_TOOLS.items()
            ),
        )
