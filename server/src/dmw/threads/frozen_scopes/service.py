"""Frozen tool inputs and reads authorized by the assigned running turn: source scopes over
content, accepted instance data statement by statement (module D), derived records
(module B), and source versions."""

from __future__ import annotations

import asyncio
from contextlib import closing
from typing import TYPE_CHECKING, Final, Protocol

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.frozen_scopes.manifests import ManifestBuilder, open_manifest
from dmw.threads.frozen_scopes.models import (
    PAGE_UNITS,
    AcceptedDataScope,
    CorpusDocumentsScope,
    DerivedRecordsScope,
    FrozenScope,
    FrozenUnit,
    ReferenceVocabulariesScope,
    UnitPage,
    holds_corpus_documents,
    holds_records,
    holds_reference_vocabularies,
)
from dmw.threads.frozen_scopes.records import freeze_record_units, record_text
from dmw.threads.frozen_scopes.resolution import ScopeResolver, item_text, term_text
from dmw.threads.frozen_scopes.versions import (
    SOURCE_VERSION_FORMAT,
    FrozenSourceVersion,
    freeze_source_version,
)
from dmw.threads.frozen_scopes.vocabulary_parts import part_of, vocabulary_parts

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocumentsSelector
    from dmw.content.public.process import SourceScopeSelector
    from dmw.kernel.ids import ConnectorId, ProjectId, TurnId
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import AcceptedInstanceDataReads

FROZEN_SCOPE_SELECTORS: Final = frozenset(
    {
        "source_scope",
        "accepted_instance_data",
        "reference_vocabularies",
        "derived_records",
        "corpus_documents",
    }
)
"""The selectors whose value is a frozen scope (`source_read` pages its units)."""


class RunningTurnAccess(Protocol):
    """Why a turn may not read now, if it may not (`services.turns.turn_access`)."""

    async def refusal(self, turn_id: TurnId, *, sent_before: bool) -> DmwError | None: ...


class SourceInputs:
    def __init__(  # noqa: PLR0913 - collaborators, then the rest by keyword
        self,
        content: ContentModule,
        storage: ThreadsStorage,
        *,
        access: RunningTurnAccess,
        directory: Path,
        maximum_units: int = 200_000,
        knowledge: AcceptedInstanceDataReads | None = None,
    ) -> None:
        self._content = content
        self._storage = storage
        self._access = access
        self._directory = directory.resolve()
        self._maximum_units = maximum_units
        self._knowledge = knowledge

    @property
    def manifest_directory(self) -> Path:
        """Where frozen scopes' manifests are kept, one SQLite file per scope digest."""
        return self._directory

    async def freeze(self, selector: SourceScopeSelector, bindings: ThreadBindings) -> FrozenScope:
        manifest = ManifestBuilder(self._directory, self._maximum_units)
        try:
            table = await ScopeResolver(self._content, bindings, manifest).resolve(selector.scope)
            scope = selector.scope.model_dump(mode="json", by_alias=True)
            return await _published(manifest, table, scope, bindings)
        finally:
            manifest.close()

    async def freeze_documents(
        self, selector: CorpusDocumentsSelector, bindings: ThreadBindings
    ) -> FrozenScope:
        """The bound corpus version as its document files (`corpus_documents@1`, F162): one
        `corpus_document` unit each, listed from the version's tree, without those holding a
        record of `without_records` (one records query), their stored files read in batches of
        a few MiB from one opened repository and named by their SHA-256 in a worker thread. No
        document is opened on its own, and no more than about two batches are held, however
        large the corpus."""
        if bindings.corpus_version is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID, "The corpus documents need a bound corpus version."
            )
        version = CollectionVersionRef.parse(bindings.corpus_version)
        corpora = self._content.corpora
        documents = sorted(await corpora.document_references(version), key=str)
        if selector.without_records is not None:
            missing = await corpora.derived_records.without_records(
                version.collection_id, selector.without_records, documents
            )
            documents = [document for document in documents if document in missing]
        manifest = ManifestBuilder(self._directory, self._maximum_units)
        try:
            table = manifest.table()
            async for files in corpora.document_files(version, documents):
                # Cancelled, the worker still finishes before `close` removes the manifest.
                adding = asyncio.to_thread(_add_document_files, manifest, table, files)
                await finish_despite_cancellation(adding)
            scope = CorpusDocumentsScope(
                without_records=selector.without_records, segments=selector.segments
            )
            return await _published(manifest, table, scope.model_dump(mode="json"), bindings)
        finally:
            manifest.close()

    async def frozen_units(self, scope: FrozenScope) -> tuple[FrozenUnit, ...]:
        """Every unit of a frozen scope, in its order."""
        return await asyncio.to_thread(self._page, scope, 0, scope.unit_count)

    async def unit_texts(self, scope: FrozenScope, units: Sequence[FrozenUnit]) -> list[str]:
        """The texts of `units` of one frozen scope, in their order: a whole corpus's document
        files read together from one opened repository, any other unit as `unit_text` gives
        it. The caller checks each against its unit's `text_sha256`."""
        if holds_corpus_documents(scope.scope) and scope.corpus_version is not None:
            version = CollectionVersionRef.parse(scope.corpus_version)
            references = [VersionRef.parse(unit.unit) for unit in units]
            files = self._content.corpora.document_files(version, references)
            return [data.decode("utf-8") async for batch in files for _, data in batch]
        return [await self.unit_text(scope, unit) for unit in units]

    async def freeze_accepted(
        self, project_id: ProjectId, document: VersionRef | None, bindings: ThreadBindings
    ) -> tuple[FrozenScope, tuple[str, ...]]:
        """Module D's accepted instance data of the project, or of one document version,
        frozen as one `statement` unit each (K-9), whose bodies D gives again at read time;
        and the results read. However large it grows, it goes by reference."""
        if self._knowledge is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Knowledge data reads are unavailable.")
        accepted = await self._knowledge.accepted_instance_data(project_id, document)
        manifest = ManifestBuilder(self._directory, self._maximum_units)
        try:
            table = manifest.table()
            for statement in accepted.statements:
                manifest.add(table, statement.reference, "statement", statement.n_triples)
            scope = AcceptedDataScope(document=None if document is None else str(document))
            frozen = await _published(manifest, table, scope.model_dump(mode="json"), bindings)
        finally:
            manifest.close()
        return frozen, accepted.results

    async def freeze_vocabularies(
        self, bindings: ThreadBindings
    ) -> tuple[FrozenScope, tuple[str, ...]]:
        """The reference vocabularies bound at the Thread's content version, frozen as
        ordered `item` parts each (`vocabulary_parts`), whose Turtle module B gives again at
        read time; and the artifact versions read."""
        version = CollectionVersionRef.parse(bindings.content_version)
        vocabularies = await self._content.reference_vocabularies.texts(version)
        manifest = ManifestBuilder(self._directory, self._maximum_units)
        try:
            table = manifest.table()
            for vocabulary in vocabularies:
                for part in vocabulary_parts(str(vocabulary.reference), vocabulary.turtle):
                    manifest.add(table, part.unit, "item", part.text)
            scope = ReferenceVocabulariesScope().model_dump(mode="json")
            frozen = await _published(manifest, table, scope, bindings)
        finally:
            manifest.close()
        return frozen, tuple(str(vocabulary.reference) for vocabulary in vocabularies)

    async def unit_references(self, value: JsonValue) -> tuple[str, ...]:
        """The references a rendered input names, in its order: an `item_refs` entry's
        `ref`, a `text_units` unit's `unit`, or each unit of a frozen scope."""
        if isinstance(value, list):
            references: list[str] = []
            for entry in value:
                named = (entry.get("ref") or entry.get("unit")) if isinstance(entry, dict) else None
                if isinstance(named, str):
                    references.append(named)
            return tuple(references)
        if isinstance(value, dict) and value.get("format") == "dmw-source-scope/1":
            scope = FrozenScope.model_validate(value)
            return tuple(
                unit.unit
                for unit in await asyncio.to_thread(self._page, scope, 0, scope.unit_count)
            )
        return ()

    async def freeze_records(
        self,
        record_kind: str,
        items: Sequence[str],
        subject: VersionRef | None,
        bindings: ThreadBindings,
    ) -> tuple[FrozenScope, tuple[str, ...]]:
        """The records of `record_kind` the subject's document and `items` read, from the
        complete set of the bound corpus version, frozen as one `record` unit per document
        (`derived_records@1`); and the versions read."""
        if bindings.corpus_version is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID, "Derived records need a bound corpus version."
            )
        corpus_version = CollectionVersionRef.parse(bindings.corpus_version)
        manifest = ManifestBuilder(self._directory, self._maximum_units)
        try:
            table = manifest.table()
            scope = await freeze_record_units(
                self._content,
                manifest,
                table,
                record_kind=record_kind,
                corpus_version=corpus_version,
                items=items,
                subject=subject,
            )
            frozen = await _published(manifest, table, scope.model_dump(mode="json"), bindings)
        finally:
            manifest.close()
        return frozen, (bindings.corpus_version, *dict.fromkeys(items))

    async def freeze_version(
        self, version: CollectionVersionRef, paths: Sequence[str]
    ) -> FrozenSourceVersion:
        return await freeze_source_version(self._content, version, paths)

    async def allowed_input(
        self, turn_id: TurnId, connector_id: ConnectorId, input_name: str
    ) -> FrozenScope | FrozenSourceVersion:
        """The frozen source scope or version this connector's running tool turn reads as
        `input_name` (`tool_runs/2`'s file sets); `RESOURCE_NOT_FOUND` for anything else."""
        request, value = await self._running_input(turn_id, connector_id, input_name)
        if isinstance(value, dict) and value.get("format") == SOURCE_VERSION_FORMAT:
            return _checked_version(request, value, input_name)
        return _checked_scope(request, value, input_name)

    async def _running_input(
        self, turn_id: TurnId, connector_id: ConnectorId, input_name: str
    ) -> tuple[ToolTurnRequestedPayload, JsonValue]:
        turn = await self._storage.turns.find(turn_id)
        stored = (
            await self._storage.entries.find(turn.thread_id, turn.request_entry)
            if turn is not None
            else None
        )
        request = stored.entry().payload if stored is not None else None
        if (
            turn is None
            or turn.state not in {TurnState.DISPATCHED, TurnState.RUNNING}
            or turn.connector_id != connector_id
            or not isinstance(request, ToolTurnRequestedPayload)
            or input_name not in request.run.inputs
        ):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No running tool turn of this connector reads that input.",
            )
        # The token was issued at the send; whether the turn may still read is asked now.
        refusal = await self._access.refusal(turn_id, sent_before=True)
        if refusal is not None:
            raise refusal
        return request, request.run.inputs[input_name].value

    async def page(self, scope: FrozenScope, *, offset: int, limit: int) -> UnitPage:
        if offset < 0 or not 1 <= limit <= PAGE_UNITS or offset > scope.unit_count:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Source pages require offset >= 0 and limit between 1 and {PAGE_UNITS}.",
            )
        units = await asyncio.to_thread(self._page, scope, offset, limit)
        end = offset + len(units)
        return UnitPage(
            scope_digest=scope.scope_digest,
            unit_count=scope.unit_count,
            offset=offset,
            next_offset=end if end < scope.unit_count else None,
            units=units,
        )

    def _page(self, scope: FrozenScope, offset: int, limit: int) -> tuple[FrozenUnit, ...]:
        with closing(open_manifest(self._directory, scope.scope_digest)) as connection:
            return tuple(
                FrozenUnit.model_validate(dict(row))
                for row in connection.execute(
                    "SELECT * FROM units ORDER BY unit LIMIT ? OFFSET ?", (limit, offset)
                )
            )

    async def unit_text(self, scope: FrozenScope, unit: FrozenUnit) -> str:  # noqa: PLR0911 - one case per unit kind
        """A frozen unit's text as its module gives it again now; the caller checks it against
        the unit's `text_sha256`."""
        match unit.kind:
            case "document":
                return (
                    await self._content.corpora.open_document(VersionRef.parse(unit.unit))
                ).document.text
            case "segment":
                return (await self._content.corpora.open_segment(SegmentRef.parse(unit.unit))).text
            case "item" if holds_reference_vocabularies(scope.scope):
                reference, index = part_of(unit.unit)
                turtle = await self._content.reference_vocabularies.text_of(
                    CollectionVersionRef.parse(scope.content_version), VersionRef.parse(reference)
                )
                parts = vocabulary_parts(reference, turtle)
                if index >= len(parts):
                    raise DmwError(
                        ErrorCode.STORED_CONTENT_INVALID,
                        "Source text no longer matches the frozen manifest.",
                    )
                return parts[index].text
            case "item":
                return await item_text(self._content, VersionRef.parse(unit.unit))
            case "term":
                return await term_text(
                    self._content, CollectionVersionRef.parse(scope.content_version), unit.unit
                )
            case "statement":
                return await self._statement_text(scope, unit)
            case "corpus_document":
                if not holds_corpus_documents(scope.scope):
                    raise DmwError(
                        ErrorCode.STORED_CONTENT_INVALID, "A document file outside a whole corpus."
                    )
                return (await self.unit_texts(scope, (unit,)))[0]
            case "record":
                if not holds_records(scope.scope):
                    raise DmwError(
                        ErrorCode.STORED_CONTENT_INVALID, "A record unit outside frozen records."
                    )
                return await record_text(
                    self._content, DerivedRecordsScope.model_validate(scope.scope), unit.unit
                )

    async def _statement_text(self, scope: FrozenScope, unit: FrozenUnit) -> str:
        """A statement of a frozen accepted dataset, as module D gives it again."""
        if self._knowledge is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Knowledge data reads are unavailable.")
        document = AcceptedDataScope.model_validate(scope.scope).document
        return await self._knowledge.accepted_statement(
            unit.unit, None if document is None else VersionRef.parse(document)
        )


async def _published(
    manifest: ManifestBuilder, table: str, scope: JsonValue, bindings: ThreadBindings
) -> FrozenScope:
    """The manifest's units, published under their digest at the Thread's bindings."""
    versions: JsonValue = {
        "content_version": bindings.content_version,
        "corpus_version": bindings.corpus_version,
        "rendering_version": 1,
    }
    digest, count = await asyncio.to_thread(manifest.publish, table, versions)
    return FrozenScope(
        scope=scope,
        scope_digest=digest,
        unit_count=count,
        content_version=bindings.content_version,
        corpus_version=bindings.corpus_version,
    )


def _add_document_files(
    manifest: ManifestBuilder, table: str, files: Sequence[tuple[VersionRef, bytes]]
) -> None:
    """A batch of a corpus's document files into the manifest, named by their SHA-256; runs
    in a thread, so hashing a corpus never holds up the server's other requests."""
    for reference, data in files:
        manifest.add(table, str(reference), "corpus_document", data.decode("utf-8"))


def _checked_version(
    request: ToolTurnRequestedPayload, value: JsonValue, input_name: str
) -> FrozenSourceVersion:
    """`value` as the source version this turn froze for `input_name` at its bindings."""
    if not isinstance(value, dict) or value.get("format") != SOURCE_VERSION_FORMAT:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This input is not a source version.")
    frozen = FrozenSourceVersion.model_validate(value)
    provenance = next(
        (use for use in request.versions_used.inputs if use.input == input_name), None
    )
    if (
        provenance is None
        or provenance.selector_kind != "source_version"
        or request.versions_used.source_version != frozen.source
    ):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This turn did not freeze that source version at its bindings.",
        )
    return frozen


def _checked_scope(
    request: ToolTurnRequestedPayload, value: JsonValue, input_name: str
) -> FrozenScope:
    """`value` as the source scope this turn froze for `input_name` at its bindings."""
    if not isinstance(value, dict) or value.get("format") != "dmw-source-scope/1":
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This input is not a frozen source scope.")
    scope = FrozenScope.model_validate(value)
    provenance = next(
        (use for use in request.versions_used.inputs if use.input == input_name), None
    )
    if (
        provenance is None
        or provenance.source != "selector"
        or provenance.selector_kind not in FROZEN_SCOPE_SELECTORS
        or scope.content_version != request.versions_used.content_version
        or scope.corpus_version != request.versions_used.corpus_version
    ):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This turn did not freeze that source scope at its bindings.",
        )
    return scope
