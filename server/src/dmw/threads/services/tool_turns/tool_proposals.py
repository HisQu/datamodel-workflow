"""Proposing a tool step's output as a change set (processes.md P-7, Q-43, Q-30).

When a proposing tool run completes, the server opens a change set: author the host,
origin the `step_output` entry of the proposed value (reviews.md R-8). The proposal goes
where its kind says (`OUTPUT_DESTINATIONS`):

- an `item` value is proposed as the item it holds, and content annotations as an
  artifact (`dmw-annotation-set/1`), in a change set of project content with one create
  or replace edit. A proposed artifact's `derived_from` is set to the versions the run
  read, so it is bound to the content version it was made from. A rerun whose item equals
  what `main` already holds proposes nothing.
- a `corpus_import` is proposed as an import into the Thread's corpus, in a change set of
  that corpus that a curator merges. The documents come from the file the connector
  uploaded; the change set records the workspace files the run read, the tool version and
  its environment, and is titled after those files and the number of documents, so two
  imports of one step tell apart in Reviews. An import that changes nothing proposes
  nothing.

A `change_set` output is no proposal: it is a staged revision of a change set the run was
given, and `revise` commits its edits there (G-C1).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import PureWindowsPath
from typing import TYPE_CHECKING, Final, final

from pydantic import TypeAdapter, ValidationError

from dmw.content.public.corpus import (
    CorpusImportProvenance,
    CorpusImportRequest,
    ImportedSourceFile,
    SourceVersionChange,
)
from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
    CorpusImportValue,
    CorpusProposalTarget,
    ItemValue,
    ValueKind,
)
from dmw.content.public.project import (
    ITEM_NAME_MAXIMUM_LENGTH,
    CreateItem,
    ItemContent,
    NothingToChange,
    ReplaceItem,
    StagedChangeSetValue,
    fitted_name,
)
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, SegmentRef, VersionRef
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import ProposalTarget, ProposeOutput
    from dmw.content.public.project import ItemEdit
    from dmw.content.public.services import PinAdmission
    from dmw.kernel.ids import CollectionId, ProjectId, TurnId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.domain.tool_turn_entries import (
        ToolInputFile,
        ToolRuntimeUsed,
        ToolTurnRequestedPayload,
    )
    from dmw.threads.ports import LibraryPinPermission
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads

_ITEM_CONTENT: Final = TypeAdapter[ItemContent](ItemContent)


def _proposal_key(run: ProposedRun, propose: ProposeOutput) -> str:
    """One proposal per turn and output: recording the turn's kept result again after a
    stop resumes the change set it opened (ADR-0026, option A)."""
    return f"tool-turn:{run.turn_id}:{propose.output}"


@dataclass(frozen=True, slots=True, kw_only=True)
class ProposedRun:
    """The completed run whose output is proposed."""

    project_id: ProjectId
    host: UserId
    turn_id: TurnId
    request: ToolTurnRequestedPayload
    runtime: ToolRuntimeUsed | None
    input_files: Mapping[str, ToolInputFile]


@final
class ToolProposals:
    __slots__ = ("_content", "_pins", "_uploads")

    def __init__(
        self, content: ContentModule, uploads: ToolUploads, pins: LibraryPinPermission | None
    ) -> None:
        """Without `pins`, a proposal that would pin a library is refused."""
        self._content = content
        self._uploads = uploads
        self._pins = pins

    async def propose(
        self,
        run: ProposedRun,
        *,
        propose: ProposeOutput,
        kind: ValueKind,
        value: JsonValue,
        origin: ThreadEntryRef,
    ) -> ChangeSetResult | None:
        """Open the change set, or `None` if it would change nothing."""
        target = propose.target
        if isinstance(target, CorpusProposalTarget):
            return await self._propose_corpus_import(run, propose, target, value, origin)
        return await self._propose_item(
            run, propose=propose, target=target, kind=kind, value=value, origin=origin
        )

    async def _propose_item(  # noqa: PLR0913 - the facts of one proposal
        self,
        run: ProposedRun,
        *,
        propose: ProposeOutput,
        target: ProposalTarget,
        kind: ValueKind,
        value: JsonValue,
        origin: ThreadEntryRef,
    ) -> ChangeSetResult | None:
        content = _proposed_content(propose, target, kind, value, _derivation_sources(run.request))
        if target.item == "new":
            edit: ItemEdit = CreateItem(content=content, item_id=None)
        else:
            item_id = await self._content.process_items.proposal_target(run.project_id, target.item)
            edit = ReplaceItem(item_id=item_id, content=content, based_on=None)
        view = await self._content.project_change_sets.propose(
            project_id=run.project_id,
            title=propose.title,
            edits=(edit,),
            actor=run.host,
            origin=ChangeSetOrigin(thread_entries=(origin,)),
            client_key=_proposal_key(run, propose),
            admit_pins=self._admission(run),
        )
        if isinstance(view, NothingToChange):
            return None
        return ChangeSetResult(
            output_kind="change_set",
            change_set_id=str(view.record.change_set_id),
            head=str(view.diff.head),
        )

    async def revise(self, run: ProposedRun, *, output: str, value: JsonValue) -> ChangeSetResult:
        """Commit a `change_set` output, a staged revision, on the change set it names: one
        the run was given from this Thread's log, at the head it was given, as one new
        revision by module B's edit path, which checks it again (G-C1, R1). Keyed by turn and
        output, so a recovery that finds its own commit makes none. No edits leave it."""
        try:
            staged = StagedChangeSetValue.model_validate(value)
        except ValidationError as error:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The output is no staged revision of a change set.",
                details={"output": output, "problems": str(error.error_count())},
                cause=error,
            ) from error
        if not _was_given(run.request, staged):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "A change set output revises a change set its step was given, at the head it "
                "was given.",
                details={"output": output, "change_set_id": staged.change_set_id},
            )
        change_sets = self._content.project_change_sets
        change_set_id = ChangeSetId.parse(staged.change_set_id)
        record, collection = await change_sets.project_change_set(change_set_id)
        if collection.project_id != run.project_id:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "A change set output revises a change set of the Thread's own project.",
                details={"output": output, "change_set_id": staged.change_set_id},
            )
        unchanged = ChangeSetResult(
            output_kind="change_set", change_set_id=staged.change_set_id, head=staged.head
        )
        if not staged.edits:
            return unchanged
        key = f"tool-turn:{run.turn_id}:{output}"
        keyed = record.last_keyed_commit
        if keyed is not None and keyed.client_key == key:
            # Committed before a stop; its checks may not have run (Sol S2).
            view = await change_sets.change_set_view(change_set_id)
            if view.diff.head == keyed.head and view.check_run is None:
                await change_sets.run_checks(change_set_id)
            return unchanged.model_copy(update={"head": str(keyed.head)})
        view = await change_sets.commit_item_edits(
            change_set_id,
            expected_head=GitObjectId.parse(staged.head),
            edits=[edit.to_edit() for edit in staged.edits],
            actor=run.host,
            client_key=key,
            admit_pins=self._admission(run),
        )
        return unchanged.model_copy(update={"head": str(view.diff.head)})

    def _admission(self, run: ProposedRun) -> PinAdmission:
        """The host's admission of the pins the output writes (JD-2): a tool acts with its
        host's rights, as an agent does."""
        pins = self._pins
        if pins is None:
            return NO_LIBRARY_PINS

        async def admit(libraries: frozenset[ProjectId]) -> None:
            await pins.require_pinnable(run.project_id, run.host, libraries)

        return admit

    async def _propose_corpus_import(
        self,
        run: ProposedRun,
        propose: ProposeOutput,
        target: CorpusProposalTarget,
        value: JsonValue,
        origin: ThreadEntryRef,
    ) -> ChangeSetResult | None:
        corpus_version = run.request.versions_used.corpus_version
        if corpus_version is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The Thread is bound to no corpus, so its import has nowhere to go.",
                details={"output": propose.output},
            )
        try:
            imported = CorpusImportValue.model_validate(value)
        except ValidationError as error:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The proposed output is not a corpus import.",
                details={"output": propose.output, "problems": str(error.error_count())},
                cause=error,
            ) from error
        content = await self._uploads.read(run.turn_id, propose.output, imported.documents.sha256)
        records = self._content.corpora.parse_json_lines_import(content)
        if len(records) != imported.document_count:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The uploaded documents are not as many as the result says.",
                details={"output": propose.output, "document_count": imported.document_count},
            )
        view = await self._content.corpus_change_sets.propose_import(
            corpus_id=CollectionVersionRef.parse(corpus_version).collection_id,
            request=CorpusImportRequest(
                records=records, mode=target.mode, segmentation=imported.segmentation
            ),
            title=_import_title(run.input_files, imported.document_count, propose.title),
            actor=run.host,
            origin=ChangeSetOrigin(thread_entries=(origin,)),
            provenance=replace(
                _import_provenance(run, imported, target),
                source_version=await self._source_version_change(
                    run, CollectionVersionRef.parse(corpus_version).collection_id
                ),
            ),
            client_key=_proposal_key(run, propose),
        )
        if view is None:
            return None
        return ChangeSetResult(
            output_kind="change_set",
            change_set_id=str(view.record.change_set_id),
            head=str(view.head),
            collection="corpus",
        )

    async def _source_version_change(
        self, run: ProposedRun, corpus_id: CollectionId
    ) -> SourceVersionChange | None:
        """The source commits behind an import, as the server knows them: the one the run
        read, and the last one merged into this corpus from the same source (M3-1)."""
        read = run.request.versions_used.source_version
        if read is None:
            return None
        version = CollectionVersionRef.parse(read)
        connection = await self._content.source_connections.connection_for(
            version.collection_id, corpus_id
        )
        old = None if connection is None else connection.full_baseline
        return SourceVersionChange(
            source_id=str(version.collection_id),
            old=None if old is None else str(old),
            new=str(version.commit),
        )


def _import_title(
    input_files: Mapping[str, ToolInputFile], document_count: int, step_title: str
) -> str:
    """`Import: <the source files' names> (<n> documents)`, or the step's own title before
    the count when the run read no workspace file."""
    names = ", ".join(PureWindowsPath(file.path).name for _, file in sorted(input_files.items()))
    count = f"({document_count} document{'' if document_count == 1 else 's'})"
    source = f"Import: {names}" if names else step_title
    return f"{fitted_name(source, ITEM_NAME_MAXIMUM_LENGTH - len(count) - 1)} {count}"


def _import_provenance(
    run: ProposedRun, imported: CorpusImportValue, target: CorpusProposalTarget
) -> CorpusImportProvenance:
    runtime = run.runtime
    return CorpusImportProvenance(
        tool=run.request.run.tool,
        runtime="unknown" if runtime is None else f"{runtime.runtime} {runtime.version}",
        environment_digest=None if runtime is None else runtime.environment_digest,
        source_files=tuple(
            ImportedSourceFile(
                input=name, path=file.path, sha256=file.sha256, size_bytes=file.size_bytes
            )
            for name, file in sorted(run.input_files.items())
        ),
        import_sha256=imported.documents.sha256,
        mode=target.mode,
    )


def _proposed_content(
    propose: ProposeOutput,
    target: ProposalTarget,
    kind: ValueKind,
    value: JsonValue,
    sources: tuple[str, ...],
) -> ItemContent:
    try:
        if kind is ValueKind.ANNOTATIONS:
            return ArtifactContent(
                kind="artifact",
                name=target.name,
                media_type=ArtifactMediaType.JSON,
                schema=ANNOTATION_SET_SCHEMA,
                derived_from=sources,
                content=value,
            )
    except ValidationError as error:
        raise _not_an_item(propose.output, error) from error
    content = item_output_content(propose.output, value)
    if content.item_kind is not target.kind:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            f"The proposed output holds a {content.item_kind.value}, not a {target.kind.value}.",
            details={"output": propose.output},
        )
    if isinstance(content, ArtifactContent):
        return content.model_copy(update={"derived_from": sources, "name": target.name})
    return content


def item_output_content(output: str, value: JsonValue) -> ItemContent:
    """The item an `item` output holds; `OUTPUT_INVALID` if it holds no valid item."""
    try:
        return _ITEM_CONTENT.validate_python(ItemValue.model_validate(value).content)
    except ValidationError as error:
        raise _not_an_item(output, error) from error


def _not_an_item(output: str, error: ValidationError) -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The output is not a valid item.",
        details={"output": output, "problems": str(error.error_count())},
        cause=error,
    )


def _was_given(request: ToolTurnRequestedPayload, staged: StagedChangeSetValue) -> bool:
    """Whether a `change_set` input of the run holds this change set of project content at
    this head, bound to an entry of the Thread's log."""
    from_log = {use.input for use in request.versions_used.inputs if use.input_entry is not None}
    for name, given in request.run.inputs.items():
        value = given.value
        if (
            given.kind is ValueKind.CHANGE_SET
            and name in from_log
            and isinstance(value, dict)
            and value.get("collection", "project_content") == "project_content"
            and value.get("change_set_id") == staged.change_set_id
            and value.get("head") == staged.head
        ):
            return True
    return False


def _derivation_sources(request: ToolTurnRequestedPayload) -> tuple[str, ...]:
    """The content version and every item version or segment the run read."""
    sources = [request.versions_used.content_version]
    for use in request.versions_used.inputs:
        for reference in use.references_read:
            for parse in (VersionRef.parse, CollectionVersionRef.parse, SegmentRef.parse):
                try:
                    parse(reference)
                except DmwError:
                    continue
                sources.append(reference)
                break
    return tuple(dict.fromkeys(sources))
