"""`propose_change_set` (mcp-endpoint.md, Tools): an agent proposes item edits as a change
set, or adds a commit to one its Thread opened, as a step's structured output (W-6). The
edits are the HTTP routes' own bodies; module B plans them, derivations included, and asks
this turn which kinds of item it may change (`KindAdmission`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Literal, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.client_schemas import union_branches_only
from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ToolResult,
    ToolTitle,
    TypedTool,
    fill_call_line,
)
from dmw.api.routes.content.change_sets.change_set_bodies import CheckRunBody
from dmw.api.routes.content.dependencies import pin_admission
from dmw.content.public.project import (
    CreateItemBody,
    DeriveItemBody,
    ItemEditBody,
    ListedTripleDiff,
    NothingToChange,
    PatchRdfItemBody,
    ProjectItemKind,
    RemoveItemBody,
    ReplaceItemBody,
)
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.reference_texts import GitObjectIdText
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext, ToolScope
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.services import KindAdmission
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


def _turn_admission(allowed: frozenset[str]) -> KindAdmission:
    """This turn's kinds, asked by module B about every item the edits write, a derivation's
    copies and replacements included."""

    async def admit(kinds: frozenset[ProjectItemKind]) -> None:
        refused = sorted(kind.value for kind in kinds if kind.value not in allowed)
        if refused:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "This turn may not change items of these kinds.",
                details={"item_kinds": ", ".join(refused), "allowed": ", ".join(sorted(allowed))},
            )

    return admit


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
    title: ClassVar[ToolTitle] = ToolTitle("Propose a change set", "Änderungssatz vorschlagen")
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
        admit_kinds = _turn_admission(
            frozenset(context.active.request.expected_output.allowed_item_kinds)
        )
        edits = [edit.to_edit() for edit in arguments.edits]
        change_sets = context.content.project_change_sets
        actor = context.principal.user_id
        # A Thread commits only to change sets it opened, each held to its own project.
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
                admit_kinds=admit_kinds,
                asked_for=project_id,
            )
        else:
            view = await change_sets.propose(
                project_id=project_id,
                title=arguments.title,
                description=arguments.description,
                client_key=arguments.client_key,
                edits=edits,
                actor=actor,
                origin=ChangeSetOrigin(
                    (
                        ThreadEntryRef(
                            context.loaded.thread.thread_id, context.active.turn.request_entry
                        ),
                    )
                ),
                admit_pins=admit_pins,
                admit_kinds=admit_kinds,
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
