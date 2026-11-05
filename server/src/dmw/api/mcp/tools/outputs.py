"""`run_checks`, `submit_annotations` and `submit_instance_data` (mcp-endpoint.md, Tools): a
step submits what it found, a structured output of steps (W-6). Proposing item edits is
`change_set_proposals.py`'s."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ToolResult,
    TypedTool,
)
from dmw.api.routes.content.change_sets.change_set_bodies import CheckRunBody
from dmw.kernel.checks import CheckStatus, ClaimKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads import (
    AnnotationDraft,
    AnnotationSet,
    EvidenceDraft,
    StatementDraft,
    ToolCallLine,
    check_call_line,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext


class RunChecksInput(McpToolSchema):
    change_set_id: str


class RunChecks(TypedTool[RunChecksInput]):
    name: ClassVar[str] = "run_checks"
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
        run = await change_sets.run_checks(change_set_id)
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


class EvidenceInput(McpToolSchema):
    document: str | None = None
    """Source document version; omitted: the selection's only document, else the subject."""
    segment_path: Annotated[str, Field(min_length=1, max_length=500)]
    quote: Annotated[str, Field(min_length=1, max_length=2000)]
    occurrence: Annotated[int, Field(ge=1)] = 1
    """Which occurrence of the quote inside the segment, counting from 1."""


class StatementInput(McpToolSchema):
    turtle: Annotated[str, Field(min_length=1, max_length=20_000)]
    """Turtle for this statement only. `entity:` is bound: name each individual you create
    `entity:<local name>`, never a blank node. Every subject is such an individual; every
    predicate and class is a term of the project's model."""
    evidence: Annotated[list[EvidenceInput], Field(min_length=1, max_length=10)]
    """The spans of the entry that say it: at least one, found by quote."""
    note: Annotated[str, Field(max_length=2000)] = ""
    claim: ClaimKind = ClaimKind.EXPLICIT
    """`explicit`: the passage states it. `unresolved`: the passage may say it, but is
    ambiguous. `interpretive`: it goes beyond the passage; it is shown, never accepted."""


class SubmitInstanceDataInput(McpToolSchema):
    statements: Annotated[list[StatementInput], Field(min_length=1)]
    prefixes: Annotated[str, Field(max_length=5000)] = ""
    """`@prefix` lines the statements share."""
    document: str | None = None
    """A document version; the Thread's subject when omitted."""


class SubmitInstanceDataOutput(McpToolSchema):
    """What was recorded, by count, and its `step_output` entry: never the data itself, so a
    large extraction's answer stays under the endpoint's result limit and never reaches the
    agent as an error after it was recorded."""

    accepted: int
    triples: int
    output_entry: int


class SubmitInstanceData(TypedTool[SubmitInstanceDataInput]):
    name: ClassVar[str] = "submit_instance_data"
    description: ClassVar[str] = (
        "Submit the step's instance data (an ABox), all at once: statements, each as Turtle "
        "with the quoted passages of the entry that say it. Individuals are `entity:<name>`; "
        "only terms of the project's model are used, and its shapes must pass. Invalid items "
        "are listed by index; nothing is recorded until all are valid."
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
    def input_model(self) -> type[SubmitInstanceDataInput]:
        return SubmitInstanceDataInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SubmitInstanceDataOutput

    @override
    async def run(self, context: ToolContext, arguments: SubmitInstanceDataInput) -> ToolResult:
        document = VersionRef.parse(arguments.document) if arguments.document else None
        if document is not None:
            await context.content.collection_versions.require_in_project(
                context.loaded.thread.project_id, document
            )
        output, entry = await context.threads.tool_support.submit_instance_data(
            context.active,
            [
                StatementDraft(
                    turtle=item.turtle,
                    evidence=tuple(
                        EvidenceDraft(
                            document=span.document,
                            segment_path=span.segment_path,
                            quote=span.quote,
                            occurrence=span.occurrence,
                        )
                        for span in item.evidence
                    ),
                    note=item.note,
                    claim=item.claim,
                )
                for item in arguments.statements
            ],
            prefixes=arguments.prefixes,
            document=document,
        )
        triples = sum(len(statement.triples) for statement in output.statements)
        return ToolResult(
            output=SubmitInstanceDataOutput(
                accepted=len(output.statements), triples=triples, output_entry=entry
            ),
            recorded_arguments={
                "count": len(arguments.statements),
                "document": arguments.document,
            },
            result_summary={
                "accepted": len(output.statements),
                "triples": triples,
                "output_entry": entry,
            },
            references_read=(*(output.documents or (output.document,)), output.model),
        )
