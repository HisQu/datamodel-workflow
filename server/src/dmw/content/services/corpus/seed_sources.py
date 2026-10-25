"""Checked source evidence on normal corpus proposals and merges (ADR-0027 provisional).

Seed loading uploads bounded batches first. This final proposal verifies the complete
payload against the current corpus, and records one provenance-bearing merge. A failed
or interrupted batch never establishes a source baseline. Derivation remains a claim.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from dmw.content.corpus.import_input import ImportMode
from dmw.content.corpus.import_planning import CorpusImportRequest
from dmw.content.corpus.seed_source import SeedSource, SourceFact, payload_chunks
from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetState
from dmw.content.domain.corpus_imports import CorpusImportProvenance, SourceVersionChange
from dmw.content.git_host.connection_records import SourceBaseline
from dmw.content.git_host.mirror import read_host_state
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.context import in_worker_thread
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import CollectionVersionRef


def repository_identity(remote: str) -> str:
    return remote.rstrip("/").removesuffix(".git")


class SeedSourceService:
    def __init__(
        self,
        context: ContentContext,
        corpora: CorpusService,
        changes: CorpusChangeSetService,
        items: ProjectContentService,
        hosting: GitRepositoryHost,
    ) -> None:
        self._context, self._corpora, self._changes = context, corpora, changes
        self._items, self._hosting = items, hosting

    async def record(
        self,
        corpus_id: CollectionId,
        *,
        source: SeedSource,
        payload: bytes,
        expected: GitObjectId,
        actor: UserId,
    ) -> CollectionVersionRef:
        if sha256_digest(payload) != source.payload_sha256:
            raise DmwError(ErrorCode.INVALID_VALUE, "Seed corpus payload digest differs.")
        keys = await self._verified_keys(corpus_id, payload, expected)
        if source.selection != "all" and (not source.selection or keys != set(source.selection)):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "Seed corpus selection differs from its records."
            )
        tool = VersionRef.parse(source.converter)
        if (
            await self._items.open_item(tool)
        ).kind is not ProjectItemKind.TOOL or not await self._items.item_version_is_merged(tool):
            raise DmwError(ErrorCode.INVALID_VALUE, "Seed converter is not a merged tool version.")
        content = await self._items.item_file(tool)
        header = f"blob {len(content)}\0".encode()
        if hashlib.sha1(header + content, usedforsecurity=False).hexdigest() != str(tool.version):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "Seed converter differs from its pinned version."
            )
        overview = await self._corpora.corpus_overview(corpus_id)
        if overview.latest_version.commit != expected:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "Corpus moved before seed provenance was recorded.",
            )
        if source.selection == "all" and (
            await self._corpora.list_documents(overview.latest_version, offset=0, limit=1)
        ).total_document_count != len(keys):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "All-record seed does not cover the current corpus."
            )
        segmentation = canonical_json_bytes(overview.segmentation.model_dump(mode="json"))
        if sha256_digest(segmentation) != source.segmentation_sha256:
            raise DmwError(ErrorCode.INVALID_VALUE, "Seed segmentation digest differs.")
        source = source.model_copy(
            update={
                "verification": (
                    *(
                        f.model_copy(update={"by": "preparer"})
                        for f in source.verification
                        if f.by != "server"
                    ),
                    SourceFact(
                        by="server",
                        fact="converter",
                        status="verified",
                        note=(
                            "Stored tool item and Git blob checked; "
                            "package implementation is a claim."
                        ),
                    ),
                    SourceFact(
                        by="server",
                        fact="selection",
                        status="verified",
                        note=(
                            "Full payload digest and exact keys checked, "
                            "including metadata and segments."
                        ),
                    ),
                    SourceFact(
                        by="server",
                        fact="segmentation",
                        status="verified",
                        note="Canonical corpus segmentation SHA-256 checked.",
                    ),
                    SourceFact(
                        by="server",
                        fact="repository",
                        status="unverified",
                        note="Seed repository claim; matched to the hosted mirror on connection.",
                    ),
                    SourceFact(
                        by="server",
                        fact="commit",
                        status="unverified",
                        note="Seed commit claim; existence checked on hosted connection.",
                    ),
                    SourceFact(
                        by="server",
                        fact="derivation",
                        status="unverified",
                        note=(
                            "Conversion was not rerun on the server; "
                            "historical execution is unverified."
                        ),
                    ),
                )
            }
        )
        current = await self._current(corpus_id)
        if current is not None and current.seed == source:
            return overview.latest_version
        provenance = CorpusImportProvenance(
            tool=source.converter,
            runtime="seed import",
            environment_digest=None,
            source_files=(),
            import_sha256=source.payload_sha256,
            mode=ImportMode.REPLACE_ALL if source.selection == "all" else ImportMode.UPSERT,
            source_version=SourceVersionChange(None, None, source.commit, seed=source),
        )
        proposal = await self._changes.propose_import(
            corpus_id=corpus_id,
            request=CorpusImportRequest(records=(), mode=ImportMode.UPSERT, segmentation=None),
            title=f"Seed source {source.repository}@{source.commit[:12]}",
            actor=actor,
            origin=ChangeSetOrigin(()),
            provenance=provenance,
            record_unchanged=True,
        )
        if proposal is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "Seed provenance proposal was not recorded.")
        if proposal.record.base_commit != expected:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "Corpus moved while seed provenance was prepared.",
            )
        await self._changes.merge(
            proposal.record.change_set_id,
            reviewed_head=proposal.head,
            actor=actor,
            reason="Record the checked seed selection and its explicit unverified claims.",
        )
        return await self._corpora.latest_version(corpus_id)

    async def _verified_keys(
        self, corpus_id: CollectionId, payload: bytes, expected: GitObjectId
    ) -> set[str]:
        keys: set[str] = set()
        for chunk in payload_chunks(payload, self._context.import_limits):
            records = self._corpora.parse_json_lines_import(chunk)
            chunk_keys = {record.key for record in records}
            if keys & chunk_keys:
                raise DmwError(ErrorCode.INVALID_VALUE, "Seed corpus has duplicate selected keys.")
            if not await self._corpora.imported_records_match(
                corpus_id, records=records, expected=expected
            ):
                raise DmwError(
                    ErrorCode.INVALID_VALUE, "Seed payload differs from the imported corpus."
                )
            keys.update(chunk_keys)
        return keys

    async def _current(self, corpus_id: CollectionId) -> SourceVersionChange | None:
        version = await self._corpora.latest_version(corpus_id)
        for record in await self._context.records.change_sets.list_for_collection(
            corpus_id, ChangeSetState.MERGED, 100000
        ):
            if (
                record.merge is not None
                and record.merge.merge_commit == version.commit
                and record.corpus_import is not None
            ):
                return record.corpus_import.source_version
        return None

    async def baseline(
        self, source_id: CollectionId, corpus_id: CollectionId
    ) -> SourceBaseline | None:
        provenance = await self._current(corpus_id)
        if provenance is None or provenance.seed is None:
            return None
        seed = provenance.seed
        if not any(
            f.fact == "commit" and f.by == "preparer" and f.status == "verified"
            for f in seed.verification
        ):
            return None
        if any(
            f.fact == "commit" and f.by == "preparer" and f.status == "unverified"
            for f in seed.verification
        ):
            return None
        state = await in_worker_thread(
            lambda: read_host_state(self._hosting.directory_of(source_id))
        )
        if state.mirror_in is None or repository_identity(
            state.mirror_in.remote
        ) != repository_identity(seed.repository):
            return None
        commit = GitObjectId.parse(provenance.new)
        exists = await in_worker_thread(
            lambda: self._hosting.provider.open(source_id).commit_summary(commit)
        )
        if exists is None or seed.commit != provenance.new:
            return None
        return SourceBaseline(commit, None if seed.selection == "all" else seed.selection)
