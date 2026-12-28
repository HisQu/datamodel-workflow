"""`run_checks`, `submit_annotations`, `check_instance_data` and `submit_instance_data`
(mcp-endpoint.md, Tools): a step submits what it found, a structured output of steps (W-6);
instance data from the step's draft file (threads.md T-3b). Proposing item edits is
`change_set_proposals.py`'s."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.routes.content.change_sets.change_set_bodies import CheckRunBody
from dmw.content.public.project import CheckStart, requested_run
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads import (
    AnnotationDraft,
    AnnotationSet,
    ToolCallLine,
    check_call_line,
)

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.threads import InstanceDataDraft


class RunChecksInput(McpToolSchema):
    change_set_id: str


class RunChecks(TypedTool[RunChecksInput]):
    name: ClassVar[str] = "run_checks"
    title: ClassVar[ToolTitle] = ToolTitle("Run the checks", "Prüfungen ausführen")
    description: ClassVar[str] = (
        "Check a change set of this project: SHACL, competency questions and consistency."
    )
    action: ClassVar[Action | None] = Action.PROPOSE_CHANGE
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Ran the checks → {status:status}",
        de="Prüfungen ausgeführt → {status:status}",
    )

    @property
    @override
    def input_model(self) -> type[RunChecksInput]:
        return RunChecksInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return CheckRunOutput

    @override
    def summarize(
        self, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
    ) -> ToolCallLine | None:
        counts, status = result_summary.get("counts"), result_summary.get("status")
        if not isinstance(counts, dict) or not isinstance(status, str) or status not in CheckStatus:
            return super().summarize(arguments, result_summary)
        phrase = check_call_line(
            CheckStatus(status),
            {key: count for key in CheckStatus if isinstance(count := counts.get(key), int)},
        )
        return (
            ToolCallLine(
                en=f"Ran the checks → {phrase.en}", de=f"Prüfungen ausgeführt → {phrase.de}"
            )
            if phrase is not None
            else None
        )

    @override
    async def run(self, context: ToolContext, arguments: RunChecksInput) -> ToolResult:
        change_set_id = ChangeSetId.parse(arguments.change_set_id)
        change_sets = context.content.project_change_sets
        view = await change_sets.change_set_view(change_set_id)
        if view.project_id != context.loaded.thread.project_id:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This project has no change set with this ID.",
                details={"resource_kind": "change_set"},
            )
        run = requested_run(await change_sets.run_checks(change_set_id, CheckStart.REQUESTED))
        body = CheckRunBody.of(run)
        return ToolResult(
            output=CheckRunOutput(check_run=body),
            recorded_arguments={"change_set_id": arguments.change_set_id},
            result_summary={
                "status": run.status.value,
                "counts": {
                    status.value: sum(result.status == status for result in run.results)
                    for status in CheckStatus
                },
            },
            references_read=(str(run.version),),
        )


class CheckRunOutput(McpToolSchema):
    check_run: CheckRunBody


class AnnotationInput(McpToolSchema):
    document: str | None = None
    """Source document version; omitted: the selection's only document, else the subject."""
    segment_path: Annotated[str, Field(min_length=1, max_length=500)]
    quote: Annotated[str, Field(min_length=1, max_length=2000)]
    occurrence: Annotated[int, Field(ge=1)] = 1
    """Which occurrence of the quote inside the segment, counting from 1."""
    label: Annotated[str, Field(min_length=1, max_length=63)]
    note: Annotated[str, Field(max_length=2000)] = ""


class SubmitAnnotationsInput(McpToolSchema):
    annotations: list[AnnotationInput]
    document: str | None = None
    """A document version; the Thread's subject when omitted."""


class RefusedAnnotation(McpToolSchema):
    index: int
    """The annotation's index in this submission."""
    reason: str


class SubmitAnnotationsOutput(McpToolSchema):
    accepted: int
    """How many of this submission's annotations were recorded."""
    annotations: AnnotationSet
    """Everything this turn recorded for the document, earlier submissions included."""
    refused: list[RefusedAnnotation]


class SubmitAnnotations(TypedTool[SubmitAnnotationsInput]):
    name: ClassVar[str] = "submit_annotations"
    title: ClassVar[ToolTitle] = ToolTitle("Submit annotations", "Annotationen einreichen")
    description: ClassVar[str] = (
        "Submit the step's annotations: each by segment path, quote, occurrence and label. "
        "Those that anchor are recorded; each refused one is listed by index with its reason. "
        "Submit only the corrected ones again: this turn's annotations are added to, and a "
        "span already recorded with the same label is replaced, not doubled."
    )
    action: ClassVar[Action | None] = None
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Submitted annotations → {accepted} accepted",
        de="Annotationen eingereicht → {accepted} angenommen",
    )

    @property
    @override
    def input_model(self) -> type[SubmitAnnotationsInput]:
        return SubmitAnnotationsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SubmitAnnotationsOutput

    @override
    async def run(self, context: ToolContext, arguments: SubmitAnnotationsInput) -> ToolResult:
        document = VersionRef.parse(arguments.document) if arguments.document else None
        if document is not None:
            # The agent named it: it must be this project's (security review M-3).
            await context.content.collection_versions.require_in_project(
                context.loaded.thread.project_id, document
            )
        recorded = await context.threads.tool_support.submit_annotations(
            context.active,
            [
                AnnotationDraft(
                    document=item.document,
                    segment_path=item.segment_path,
                    quote=item.quote,
                    occurrence=item.occurrence,
                    label=item.label,
                    note=item.note,
                )
                for item in arguments.annotations
            ],
            document=document,
        )
        output = recorded.output
        return ToolResult(
            output=SubmitAnnotationsOutput(
                accepted=recorded.added,
                annotations=output,
                refused=[RefusedAnnotation.model_validate(item) for item in recorded.refused],
            ),
            recorded_arguments={
                "count": len(arguments.annotations),
                "document": arguments.document,
            },
            result_summary={
                "accepted": recorded.added,
                "refused": len(recorded.refused),
                "output_entry": recorded.entry,
            },
            references_read=(*(output.documents or (output.document,)), output.label_list),
        )


class InstanceDataDraftInput(McpToolSchema):
    document: str | None = None
    """A document version; the Thread's subject when omitted."""


_DRAFT_FORMAT: Final = (
    "The draft is the file this turn names, one JSON object per line: a statement is "
    '{"turtle": "...", "evidence": [{"segment_path": "...", "quote": "...", "occurrence": 1}], '
    '"note": "", "claim": "explicit"}; one optional {"prefixes": "@prefix x: <...> ."} line '
    "gives the prefixes the statements share. Turtle names each individual `entity:<name>` "
    "and uses only terms of the project's model; each quote is the entry's exact text. "
    "`claim` is `explicit` (the passage states it), `unresolved` (it may, but is ambiguous) "
    "or `interpretive` (shown, never accepted)."
)


class CheckedLine(McpToolSchema):
    line: int | None
    """The draft's line, counting from 1; `null` for the draft as a whole."""
    reason: str


class CheckInstanceDataOutput(McpToolSchema):
    problems: list[CheckedLine]
    """Empty: `submit_instance_data` records the draft as it is now."""
    coverage: dict[str, JsonValue]
    """Statements, triples, individuals and individuals per class."""
    draft_sha256: str


class CheckInstanceData(TypedTool[InstanceDataDraftInput]):
    name: ClassVar[str] = "check_instance_data"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Check the drafted instance data", "Entwurf der Instanzdaten prüfen"
    )
    description: ClassVar[str] = (
        "Check the step's instance-data draft exactly as `submit_instance_data` will: every "
        "line read, every quote found in the entry, the model's terms and shapes. Records "
        "nothing. Returns the problems by line and what the draft covers. " + _DRAFT_FORMAT
    )
    action: ClassVar[Action | None] = None
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Checked the draft → {problems:problem|problems}",
        de="Entwurf geprüft → {problems:Problem|Probleme}",
    )

    @property
    @override
    def input_model(self) -> type[InstanceDataDraftInput]:
        return InstanceDataDraftInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return CheckInstanceDataOutput

    @override
    async def run(self, context: ToolContext, arguments: InstanceDataDraftInput) -> ToolResult:
        document = await _document(context, arguments.document)
        support = context.threads.tool_support.instance_data
        draft = await support.read(context.active)
        checked = await support.check(context.active, draft, document=document)
        return ToolResult(
            output=CheckInstanceDataOutput(
                problems=[CheckedLine.model_validate(item) for item in checked.problems],
                coverage=checked.coverage,
                draft_sha256=draft.sha256,
            ),
            recorded_arguments={"document": arguments.document, **_draft_identity(draft)},
            result_summary={"problems": len(checked.problems), "coverage": checked.coverage},
            references_read=(),
        )


class SubmitInstanceDataOutput(McpToolSchema):
    """What was recorded, by count, and its `step_output` entry: never the data itself, so a
    large extraction's answer stays under the endpoint's result limit and never reaches the
    agent as an error after it was recorded."""

    accepted: int
    triples: int
    output_entry: int


class SubmitInstanceData(TypedTool[InstanceDataDraftInput]):
    name: ClassVar[str] = "submit_instance_data"
    title: ClassVar[ToolTitle] = ToolTitle("Submit instance data", "Instanzdaten einreichen")
    description: ClassVar[str] = (
        "Submit the step's instance-data draft (an ABox) once `check_instance_data` finds no "
        "problem. The same check runs again; nothing is recorded until every line passes, "
        "and each problem is listed by line. " + _DRAFT_FORMAT
    )
    action: ClassVar[Action | None] = None
    call_line: ClassVar[CallLine | None] = CallLine(
        en=(
            "Submitted instance data → {accepted:statement|statements} accepted, "
            "{triples:triple|triples}"
        ),
        de="Instanzdaten eingereicht → {accepted:Aussage|Aussagen} angenommen, {triples} Tripel",
    )

    @property
    @override
    def input_model(self) -> type[InstanceDataDraftInput]:
        return InstanceDataDraftInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SubmitInstanceDataOutput

    @override
    async def run(self, context: ToolContext, arguments: InstanceDataDraftInput) -> ToolResult:
        document = await _document(context, arguments.document)
        support = context.threads.tool_support.instance_data
        draft = await support.read(context.active)
        output, entry = await support.submit(context.active, draft, document=document)
        triples = sum(len(statement.triples) for statement in output.statements)
        return ToolResult(
            output=SubmitInstanceDataOutput(
                accepted=len(output.statements), triples=triples, output_entry=entry
            ),
            recorded_arguments={"document": arguments.document, **_draft_identity(draft)},
            result_summary={
                "accepted": len(output.statements),
                "triples": triples,
                "output_entry": entry,
            },
            references_read=(*(output.documents or (output.document,)), output.model),
        )


async def _document(context: ToolContext, document: str | None) -> VersionRef | None:
    """The document the agent named, which must be this project's (security review M-3)."""
    if document is None:
        return None
    reference = VersionRef.parse(document)
    await context.content.collection_versions.require_in_project(
        context.loaded.thread.project_id, reference
    )
    return reference


def _draft_identity(draft: InstanceDataDraft) -> dict[str, JsonValue]:
    """What the call records of the draft: its digest and size, never its text."""
    return {
        "draft_sha256": draft.sha256,
        "draft_size_bytes": draft.size_bytes,
        "statements": len(draft.statements),
    }
