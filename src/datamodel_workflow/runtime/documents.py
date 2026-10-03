"""Read neutral documents through existing revision and acceptance authorities."""

import json
from typing import Any

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.corpus.documents import (
    DocumentSource,
    document_identity,
    document_key,
)
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.pipeline.document_results import (
    AcceptanceAuthority,
    AcceptedDocumentResult,
    AcceptedProvenance,
    DocumentResults,
    DocumentView,
    require_acceptance,
)
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.steps.models import StepResult
from .corpus.repository import CorpusRepository
from .inputs import CurrentCorpusAccess
from .pipeline_results import PipelineResults
from .project_settings import require_project_permission


class Documents:
    def __init__(
        self,
        corpus: CorpusService[CorpusRepository],
        access: CurrentCorpusAccess,
        results: PipelineResults,
    ) -> None:
        self.corpus, self.access, self.results = corpus, access, results
        self.database = results.store.database

    async def source(
        self, corpus_id: str, document_id: str, revision: str | None, scope: ThreadScope
    ) -> DocumentSource:
        if (scope.project_id, corpus_id) != (
            self.corpus.scope.project_id,
            self.corpus.scope.corpus_id,
        ):
            raise ResourceNotFound("Source document does not exist")
        await self.access.require_read(scope.owner_id, scope.project_id, corpus_id)
        await require_project_permission(
            self.access.settings, self.database, scope.owner_id, Permission.CORPUS_READ
        )
        # The opaque identity preserves the literal adapter ID, including slashes.
        await self.corpus.current(document_id)
        (
            selected,
            current,
            original,
            activated,
        ) = await self.corpus.repository.source_view(
            self.corpus.scope, document_id, revision
        )
        if not activated:
            raise ResourceNotFound("Source revision does not exist")
        await self.access.require_readonly_sources(scope.owner_id, (selected.document,))
        return DocumentSource(
            document_key=document_key(corpus_id, document_id),
            revision=selected,
            current=current.document,
            original=original,
        )

    async def read(
        self,
        corpus_id: str,
        document_id: str,
        scope: ThreadScope,
        *,
        revision: str | None = None,
        branch: str = "main",
    ) -> DocumentView:
        source = await self.source(corpus_id, document_id, revision, scope)
        return DocumentView(
            source=source,
            results=await self.layers(source, scope, revision=revision, branch=branch),
        )

    async def list_results(
        self,
        key: str,
        scope: ThreadScope,
        *,
        result_type: str | None = None,
        revision: str | None = None,
        branch: str = "main",
        after: str | None = None,
        limit: int = 50,
    ) -> DocumentResults:
        corpus_id, document_id = document_identity(key)
        source = await self.source(corpus_id, document_id, revision, scope)
        return await self.layers(
            source,
            scope,
            result_type=result_type,
            revision=revision,
            branch=branch,
            after=after,
            limit=limit,
        )

    async def layers(
        self,
        source: DocumentSource,
        scope: ThreadScope,
        *,
        result_type: str | None = None,
        revision: str | None = None,
        branch: str = "main",
        after: str | None = None,
        limit: int = 50,
    ) -> DocumentResults:
        if result_type is not None:
            self.results.registry.codec(result_type)
        reference = source.revision.document
        selected: dict[str, object] = {
            "project_id": reference.project_id,
            "corpus_id": reference.corpus_id,
            "document_id": reference.document_id,
        }
        if revision is not None:
            selected.update(reference.model_dump(mode="json"))
        query: dict[str, object] = {
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
            "branch": branch,
            "documents": {"$elemMatch": selected},
        }
        if result_type is not None:
            query["result_type"] = result_type
        if after is not None:
            query["_id"] = {"$gt": after}
        collection = (
            "acceptance_operations" if revision is not None else "accepted_results"
        )
        rows = (
            await self.database[collection]
            .find(query)
            .sort("_id", 1)
            .limit(limit + 1)
            .to_list(limit + 1)
        )
        items = tuple(
            [
                await self.layer(row, reference, scope, historical=revision is not None)
                for row in rows[:limit]
            ]
        )
        return DocumentResults(
            document_key=source.document_key,
            selected=reference,
            items=items,
            next_after=str(rows[limit - 1]["_id"]) if len(rows) > limit else None,
        )

    async def layer(
        self,
        row: dict[str, Any],
        selected: DocumentRef,
        scope: ThreadScope,
        *,
        historical: bool,
    ) -> AcceptedDocumentResult:
        authority = acceptance_authority(row)
        key = json_sha256(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "operation_id": authority.receipt.operation_id,
            }
        )
        journal = await self.database["acceptance_operations"].find_one({"_id": key})
        if journal is None:
            raise IntegrityViolation(
                "Accepted result has no immutable acceptance operation"
            )
        if historical:
            if row["_id"] != key:
                raise IntegrityViolation("Acceptance operation identity differs")
            current = await self.database["accepted_results"].find_one(
                {"_id": row["accepted_id"]}
            )
        else:
            if journal["accepted_id"] != row["_id"]:
                raise IntegrityViolation("Acceptance operation names another slot")
            current = row
        result = await self.result(authority, scope)
        require_acceptance(
            authority,
            acceptance_authority(journal),
            result.result,
        )
        await self.access.require_readonly_sources(scope.owner_id, authority.documents)
        return AcceptedDocumentResult(
            result_type=authority.result_type,
            result=result.result,
            documents=authority.documents,
            snapshot_sha256=authority.snapshot_sha256,
            branch=authority.branch,
            accepted_revision=authority.revision,
            receipt=authority.receipt,
            current_acceptance=current is not None
            and acceptance_authority(current) == authority,
            matches_selected_revision=selected in authority.documents,
            provenance=AcceptedProvenance(
                producer=authority.reference.origin,
                acceptance_thread_id=authority.thread_id,
                acceptance_run_id=authority.run_id,
                lineage_path="/api/results/lineage" if result.scope == scope else None,
            ),
        )

    async def result(
        self, authority: AcceptanceAuthority, scope: ThreadScope
    ) -> StoredResult:
        if (authority.project_id, authority.owner_id) != (
            scope.project_id,
            scope.owner_id,
        ):
            raise CorpusReadAccessDenied(
                "Accepted result is outside the owner/project scope"
            )
        payload = await self.results.store.blobs.get_blob(authority.payload_sha256)
        if payload is None:
            raise IntegrityViolation("Accepted result payload is missing")
        result = StepResult.model_validate_json(payload)
        self.results.registry.codec(authority.result_type).decode(result)
        stored = await self.results.lookup(
            authority.reference, scope, check_sources=self.results.readonly_sources
        )
        if stored.result != result:
            raise IntegrityViolation(
                "Accepted payload differs from its recorded producer"
            )
        return stored


def acceptance_authority(row: dict[str, Any]) -> AcceptanceAuthority:
    return AcceptanceAuthority.model_validate_json(
        json.dumps({name: row[name] for name in AcceptanceAuthority.model_fields})
    )
