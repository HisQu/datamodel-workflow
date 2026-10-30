"""`propose_change_set`, `run_checks`, `submit_annotations` and `submit_instance_data`
(mcp-endpoint.md, Tools): the tools that change something, and so the structured outputs of
steps (W-6)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Literal, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.client_schemas import union_branches_only
from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ToolResult,
    TypedTool,
    fill_call_line,
)
from dmw.api.routes.content.change_sets.change_set_bodies import CheckRunBody
from dmw.api.routes.content.dependencies import pin_admission
from dmw.api.routes.content.project_content.project_bodies import (
    CreateItemBody,
    DeriveItemBody,
    ItemEditBody,
    PatchRdfItemBody,
    RemoveItemBody,
    ReplaceItemBody,
)
from dmw.content.public.project import ListedTripleDiff, NothingToChange, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.reference_texts import GitObjectIdText
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads import (
    AnnotationDraft,
    AnnotationSet,
    EvidenceDraft,
    InstanceDataSet,
    StatementDraft,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext, ToolScope
    from dmw.content.public.project import ChangeSetView
    from dmw.threads import ToolCallLine

_ITEM_KINDS: Final = frozenset(kind.value for kind in ProjectItemKind)


class ProposeInput(McpToolSchema):
    client_key: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: Annotated[str, Field(max_length=20_000)] = ""
    change_set_id: str | None = None
    """A change set this Thread opened, to add a commit to; with `expected_head`."""
    expected_head: GitObjectIdText | None = None
    """That change set's head commit ID, as its last proposal returned it."""
    edits: Annotated[list[ItemEditBody], Field(min_length=1)]
    """One per item; `operation` says which edit it is."""


class ProposedItem(McpToolSchema):
    kind: str
    item_id: str
    new_version: str | None
    added_triples: int | None
    removed_triples: int | None
    touched_terms: list[str]


class ProposeOutput(McpToolSchema):
    outcome: Literal["proposed", "nothing_to_change"]
    """`nothing_to_change`: every edit would store what the latest version holds, so no
    change set was proposed and nothing waits for a review."""
    change_set_id: str | None
    head: str | None
    items: list[ProposedItem]
    checks: CheckRunBody | None


def _kind_of(edit: ItemEditBody) -> str:
    match edit:
        case CreateItemBody() | ReplaceItemBody() | DeriveItemBody():
            return edit.content.kind
        case PatchRdfItemBody() | RemoveItemBody():
            return edit.kind.value


_DERIVATION_ALSO_WRITES: Final = frozenset(
    {ProjectItemKind.WORKFLOW.value, ProjectItemKind.ARTIFACT.value}
)
"""What a derivation within a Workflow may write besides its copy: the Workflows on the way
and the bindings artifact. A turn allowed only the copy's kind may not have them written."""


def _kinds_written(edit: ItemEditBody) -> frozenset[str]:
    if isinstance(edit, DeriveItemBody) and edit.within is not None:
        return frozenset({edit.content.kind}) | _DERIVATION_ALSO_WRITES
    return frozenset({_kind_of(edit)})


def _references_read(edit: ItemEditBody) -> tuple[str, ...]:
    match edit:
        case ReplaceItemBody() | PatchRdfItemBody() | RemoveItemBody() if edit.based_on is not None:
            return (f"{edit.item_id}@{edit.based_on}",)
        case DeriveItemBody():
            return (edit.source,) if edit.within is None else (edit.source, edit.within)
        case _:
            return ()


class ProposeChangeSet(TypedTool[ProposeInput]):
    name: ClassVar[str] = "propose_change_set"
    description: ClassVar[str] = (
        "Propose item edits as a change set (or add a commit to one this Thread opened). "
        "Each edit names the version it was based on; a newer version fails the call. "
        "Edits that would store what the latest version holds propose nothing: "
        "`outcome` is then `nothing_to_change`."
    )
    action: ClassVar[Action | None] = Action.PROPOSE_CHANGE
    omitted_shape: ClassVar[str] = (
        "Its fields are left out to fit this schema: read_process_item shows an item of this "
        "kind as `content` takes it, and validate_definition checks a draft before you propose it."
    )
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Proposed change set "{title}" → {items:item|items}',
        de="Änderungssatz „{title}“ vorgeschlagen → {items:Element|Elemente}",
    )
    unchanged_line: ClassVar[CallLine] = CallLine(
        en='Change set "{title}" → nothing to change, none proposed',
        de="Änderungssatz „{title}“ → nichts zu ändern, keiner vorgeschlagen",
    )

    @override
    def summarize(
        self, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
    ) -> ToolCallLine | None:
        if result_summary.get("outcome") == "nothing_to_change":
            return fill_call_line(self.unchanged_line, arguments, result_summary)
        return super().summarize(arguments, result_summary)

    @property
    @override
    def input_model(self) -> type[ProposeInput]:
        return ProposeInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ProposeOutput

    @override
    def input_schema(self, scope: ToolScope) -> dict[str, JsonValue]:
        """Item content only of the kinds the session may change, which `run` enforces; every
        kind when its steps name none."""
        schema = self.input_model.model_json_schema()
        if not scope.item_kinds:
            return schema
        return union_branches_only(schema, discriminating=_ITEM_KINDS, kept=scope.item_kinds)

    @override
    async def run(self, context: ToolContext, arguments: ProposeInput) -> ToolResult:
        allowed = set(context.active.request.expected_output.allowed_item_kinds)
        refused = sorted(set().union(*map(_kinds_written, arguments.edits)) - allowed)
        if refused:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "This turn may not change items of these kinds.",
                details={"item_kinds": ", ".join(refused), "allowed": ", ".join(sorted(allowed))},
            )
        edits = [edit.to_edit() for edit in arguments.edits]
        change_sets = context.content.project_change_sets
        actor = context.principal.user_id
        # A Thread commits only to change sets it opened, so in its own project.
        project_id = context.loaded.thread.project_id
        admit_pins = pin_admission(context.pins, context.principal, project_id)
        if arguments.change_set_id is not None:
            if arguments.client_key is not None:
                raise DmwError(ErrorCode.INVALID_VALUE, "A client key opens a proposal only.")
            opened = await context.threads.tool_support.change_set_opened_here(
                context.loaded.thread.thread_id, arguments.change_set_id
            )
            if arguments.expected_head is None or not opened:
                raise DmwError(
                    ErrorCode.TOOL_NOT_ALLOWED,
                    "Add commits only to a change set this Thread opened, naming its head.",
                    details={"change_set_id": arguments.change_set_id},
                )
            view: ChangeSetView | NothingToChange = await change_sets.commit_item_edits(
                ChangeSetId.parse(arguments.change_set_id),
                expected_head=GitObjectId.parse(arguments.expected_head),
                edits=edits,
                actor=actor,
                admit_pins=admit_pins,
            )
        else:
            view = await change_sets.propose(
                project_id=project_id,
                title=arguments.title,
                description=arguments.description,
                client_key=arguments.client_key,
                edits=edits,
                actor=actor,
                admit_pins=admit_pins,
            )
        output = _nothing_to_change() if isinstance(view, NothingToChange) else _proposed(view)
        if (
            output.change_set_id is not None
            and output.head is not None
            and context.active.request.expected_output.kind.value == "change_set"
        ):
            await context.threads.tool_support.record_change_set(
                context.active, output.change_set_id, output.head
            )
        return ToolResult(
            output=output,
            recorded_arguments={
                "title": arguments.title,
                "client_key": arguments.client_key,
                "change_set_id": arguments.change_set_id,
                "expected_head": arguments.expected_head,
                "edits": [_recorded_edit(edit) for edit in arguments.edits],
            },
            result_summary={
                "outcome": output.outcome,
                "change_set_id": output.change_set_id,
                "head": output.head,
                "items": len(output.items),
            },
            references_read=tuple(
                reference for edit in arguments.edits for reference in _references_read(edit)
            ),
        )


def _recorded_edit(edit: ItemEditBody) -> dict[str, JsonValue]:
    """What the Thread records of one edit: its kind and target, not its content."""
    recorded: dict[str, JsonValue] = {"kind": _kind_of(edit), "operation": edit.operation}
    match edit:
        case DeriveItemBody():
            recorded |= {"item_id": edit.item_id, "source": edit.source, "within": edit.within}
        case CreateItemBody():
            recorded |= {"item_id": edit.item_id, "based_on": None}
        case _:
            recorded |= {"item_id": edit.item_id, "based_on": edit.based_on}
    return recorded


def _proposed(view: ChangeSetView) -> ProposeOutput:
    items = [
        ProposedItem(
            kind=diff.kind.value,
            item_id=str(diff.item_id),
            new_version=str(diff.new) if diff.new is not None else None,
            added_triples=(
                diff.content.added_count if isinstance(diff.content, ListedTripleDiff) else None
            ),
            removed_triples=(
                diff.content.removed_count if isinstance(diff.content, ListedTripleDiff) else None
            ),
            touched_terms=(
                list(diff.content.touched_terms)
                if isinstance(diff.content, ListedTripleDiff)
                else []
            ),
        )
        for diff in view.diff.items
    ]
    return ProposeOutput(
        outcome="proposed",
        change_set_id=str(view.record.change_set_id),
        head=str(view.diff.head),
        items=items,
        checks=CheckRunBody.of(view.check_run) if view.check_run is not None else None,
    )


def _nothing_to_change() -> ProposeOutput:
    return ProposeOutput(
        outcome="nothing_to_change", change_set_id=None, head=None, items=[], checks=None
    )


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
            result_summary={"status": run.status.value},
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


class SubmitAnnotationsOutput(McpToolSchema):
    accepted: int
    annotations: AnnotationSet


class SubmitAnnotations(TypedTool[SubmitAnnotationsInput]):
    name: ClassVar[str] = "submit_annotations"
    description: ClassVar[str] = (
        "Submit the step's annotations, all at once: each by segment path, quote, occurrence "
        "and label. Invalid items are listed by index; nothing is recorded until all are valid."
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
        output, entry = await context.threads.tool_support.submit_annotations(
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
        return ToolResult(
            output=SubmitAnnotationsOutput(accepted=len(output.annotations), annotations=output),
            recorded_arguments={
                "count": len(arguments.annotations),
                "document": arguments.document,
            },
            result_summary={"accepted": len(output.annotations), "output_entry": entry},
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


class SubmitInstanceDataInput(McpToolSchema):
    statements: Annotated[list[StatementInput], Field(min_length=1)]
    prefixes: Annotated[str, Field(max_length=5000)] = ""
    """`@prefix` lines the statements share."""
    document: str | None = None
    """A document version; the Thread's subject when omitted."""


class SubmitInstanceDataOutput(McpToolSchema):
    accepted: int
    triples: int
    instance_data: InstanceDataSet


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
                )
                for item in arguments.statements
            ],
            prefixes=arguments.prefixes,
            document=document,
        )
        triples = sum(len(statement.triples) for statement in output.statements)
        return ToolResult(
            output=SubmitInstanceDataOutput(
                accepted=len(output.statements), triples=triples, instance_data=output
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
