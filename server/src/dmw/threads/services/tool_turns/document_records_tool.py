"""Runs `builtin:import_document_records@1` (content D-7, D-18; built provisionally, the
orchestrator, 3 Dec): the uploaded document records file becomes the step's corpus import.

The server reads the one records file of the bound source version through module B, with the
corpus's new segmentation if the upload brings one beside it (`dmw-segmentation.json`), checks
it with B's own parser, the one every corpus import passes, and keeps it as the turn's output file,
as a connector's upload is kept. The step's `propose` then proposes it into the Thread's corpus
like any tool's corpus import (`ToolProposals`), for a curator to merge. It writes nothing
itself, so it is run again after a stop."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from dmw.content.public.corpus import SegmentationConfiguration
from dmw.content.public.git_host import (
    SEGMENTATION_FILE,
    records_file_of,
    require_import_kind,
    upload_kind,
)
from dmw.content.public.process import CorpusImportValue, UploadedFile, ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import ImportFileKind
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.frozen_scopes.versions import SOURCE_VERSION_FORMAT, FrozenSourceVersion
from dmw.threads.preparation.step_catalogue.document_records_catalogue import (
    IMPORT_OUTPUT,
    RECORDS_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads


@final
class DocumentRecordsTool:
    __slots__ = ("_content", "_uploads")

    def __init__(self, content: ContentModule, uploads: ToolUploads) -> None:
        self._content = content
        self._uploads = uploads

    async def run(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        frozen = _source_version(request)
        version = CollectionVersionRef.parse(frozen.source)
        reads = self._content.source_versions
        files = {file.path: file for file in (await reads.tree(version, frozen.paths)).selected()}
        require_import_kind(upload_kind(list(files)), ImportFileKind.DOCUMENT_RECORDS)
        corpora = self._content.corpora
        records_file = files[str(records_file_of(list(files)))]
        given = files.get(SEGMENTATION_FILE)
        limit = corpora.maximum_import_bytes
        if records_file.size + (0 if given is None else given.size) > limit:
            # Neither is read beyond the limit, as an import body over HTTP is not
            # (`request_body.py`): the segmentation comes with the import as a body's does.
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"The import exceeds the limit content.maximum_import_bytes = {limit}.",
                details={"setting": "content.maximum_import_bytes", "limit": limit},
            )
        body = await reads.blob(version, frozen.paths, records_file.object_id)
        records = corpora.parse_json_lines_import(body)
        if not records:
            raise DmwError(
                ErrorCode.CORPUS_IMPORT_INVALID,
                "The document records file holds no records.",
                details={"path": records_file.path},
            )
        segmentation = (
            None
            if given is None
            else _segmentation(await reads.blob(version, frozen.paths, given.object_id))
        )
        kept = await self._uploads.keep(turn.turn_id, IMPORT_OUTPUT, body)
        value: JsonValue = CorpusImportValue(
            documents=UploadedFile(sha256=kept.sha256, size_bytes=kept.size_bytes),
            document_count=len(records),
            segmentation=segmentation,
        ).model_dump(mode="json")
        return {
            IMPORT_OUTPUT: ToolValue(
                kind=ValueKind.CORPUS_IMPORT, value=value, digest=tool_value_digest(value)
            )
        }


def _segmentation(text: bytes) -> SegmentationConfiguration:
    """The corpus's new segmentation the upload brings; B checks its rules when it proposes."""
    try:
        return SegmentationConfiguration.model_validate_json(text)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.SEGMENTATION_CONFIGURATION_INVALID,
            f"{SEGMENTATION_FILE} is no segmentation configuration (dmw-segmentation/1).",
            details={"path": SEGMENTATION_FILE, "problems": error.error_count()},
            cause=error,
        ) from error


def _source_version(request: ToolTurnRequestedPayload) -> FrozenSourceVersion:
    given = request.run.inputs.get(RECORDS_INPUT)
    value = given.value if given is not None else None
    if not isinstance(value, dict) or value.get("format") != SOURCE_VERSION_FORMAT:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The step's documents input holds no source version.",
            details={"field": RECORDS_INPUT},
        )
    return FrozenSourceVersion.model_validate(value)
