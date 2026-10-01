"""Immutable release decisions backed by exact publication and reviewed pilot audits."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

import json
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from ..datamodel_snapshots.models import PinnedSource
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)
from ..extraction.candidate import ExtractionContract, MappingCandidate
from ..extraction.release import (
    ExtractionRelease,
    PilotMemberEvidence,
    PublicationRelease,
    ScientificReview,
    release_identity,
    verify_release,
    require_current_provenance_mapping,
)
from ..corpus.mapping import MappingRecipe
from ..validation.identity import digest
from .extraction import load_reviewed_extraction
from datamodel_workflow.core.scopes import ThreadScope
from .pilots import ExtractionPilots
from .prepared import CheckFrozenSources
from .repository import ThreadConflict, ThreadRepository, check_document_budget


@dataclass(frozen=True)
class ReleasePreparation:
    """Server-resolved bytes; request hashes select these facts but do not approve them."""

    candidate: ExtractionContract
    publication: PublicationRelease
    policy_source: PinnedSource
    mapping_source: PinnedSource
    recipe_source: PinnedSource | None = None


@dataclass(frozen=True)
class ReleaseSelection:
    """Exact pilot evidence and prepared candidate/policy/mapping chosen for review."""

    pilot_thread_id: str
    pilot_id: str
    candidate_sha256: str
    policy_sha256: str
    mapping_sha256: str


class ExtractionReleases:
    def __init__(self, database: Any) -> None:
        self.database = database
        self.collection: Any = database["extraction_releases"]

    async def get(
        self,
        scope: ThreadScope,
        release_sha256: str,
        *,
        branch: str | None = None,
    ) -> ExtractionRelease:
        query: dict[str, Any] = {
            "release_sha256": release_sha256,
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }
        if branch is not None:
            query["branch"] = branch
        row = await self.collection.find_one(query)
        if row is None:
            raise ResourceNotFound(
                "Extraction release not found in this owner/project/branch scope"
            )
        with stored_data_errors():
            release = ExtractionRelease.model_validate_json(row["envelope"])
            await asyncio.to_thread(verify_release, release)
        if (
            release.release_sha256 != release_sha256
            or release.project_id != scope.project_id
            or release.owner_id != scope.owner_id
            or (branch is not None and release.branch != branch)
        ):
            raise IntegrityViolation(
                "Extraction release index differs from its frozen envelope"
            )
        return release

    async def approved_operation(
        self,
        scope: ThreadScope,
        operation_id: str,
        *,
        publication_operation_id: str,
        branch: str,
        selection: ReleaseSelection,
        review: ScientificReview,
    ) -> ExtractionRelease | None:
        """Replay a persisted human decision without resolving today's preparation settings."""
        pilot_thread_id, pilot_id = selection.pilot_thread_id, selection.pilot_id
        candidate_sha256, policy_sha256, mapping_sha256 = (
            selection.candidate_sha256,
            selection.policy_sha256,
            selection.mapping_sha256,
        )
        row = await self.collection.find_one({"_id": operation_id})
        if row is None:
            return None
        release = await self.get(scope, row["release_sha256"], branch=branch)
        if (
            release.publication.operation_id != publication_operation_id
            or release.pilot_id != pilot_id
            or row.get("pilot_thread_id") != pilot_thread_id
            or release.candidate.candidate_sha256 != candidate_sha256
            or digest(release.policy_source.content) != policy_sha256
            or digest(release.mapping_source.content) != mapping_sha256
            or release.review != review
        ):
            raise ThreadConflict(
                "Release approval operation belongs to another decision"
            )
        return release

    async def approve(
        self,
        scope: ThreadScope,
        *,
        operation_id: str,
        branch: str,
        preparation: ReleasePreparation,
        selection: ReleaseSelection,
        review: ScientificReview,
        check_sources: CheckFrozenSources,
        bounded_executor: BoundedExecutor,
    ) -> ExtractionRelease:
        """Approve only loaded current evidence; duplicate decisions replay one envelope."""
        pilot_thread_id, pilot_id = selection.pilot_thread_id, selection.pilot_id
        candidate_sha256, policy_sha256, mapping_sha256 = (
            selection.candidate_sha256,
            selection.policy_sha256,
            selection.mapping_sha256,
        )
        request = {
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
            "branch": branch,
            "publication": preparation.publication.model_dump(mode="json"),
            "pilot_thread_id": pilot_thread_id,
            "pilot_id": pilot_id,
            "candidate_sha256": candidate_sha256,
            "policy_sha256": policy_sha256,
            "mapping_sha256": mapping_sha256,
            "review": review.model_dump(mode="json"),
            "recipe_sha256": (
                json_sha256(preparation.recipe_source.model_dump(mode="json"))
                if preparation.recipe_source
                else None
            ),
        }
        request_sha256 = json_sha256(request)
        existing = await self.collection.find_one({"_id": operation_id})
        if existing is not None:
            if existing["request_sha256"] != request_sha256:
                raise ThreadConflict(
                    "Release approval operation belongs to another decision"
                )
            return await self.get(scope, existing["release_sha256"], branch=branch)
        if (
            candidate_sha256 != preparation.candidate.candidate_sha256
            or policy_sha256 != digest(preparation.policy_source.content)
            or mapping_sha256 != digest(preparation.mapping_source.content)
        ):
            raise ThreadConflict(
                "Release preparation changed; review its exact bytes again"
            )
        await self._publication(scope, branch, preparation.publication)
        self._recipe(preparation)
        members = await self._pilot_members(
            scope,
            branch,
            pilot_thread_id,
            pilot_id,
            candidate_sha256,
            check_sources,
            bounded_executor=bounded_executor,
        )
        release = ExtractionRelease(
            project_id=scope.project_id,
            owner_id=scope.owner_id,
            branch=branch,
            candidate=preparation.candidate,
            publication=preparation.publication,
            policy_source=preparation.policy_source,
            mapping_source=preparation.mapping_source,
            recipe_source=preparation.recipe_source,
            pilot_id=pilot_id,
            pilot_members=members,
            review=review,
            approved_at=datetime.now(UTC),
            release_sha256="0" * 64,
        )
        release = release.model_copy(
            update={"release_sha256": release_identity(release)}
        )
        await asyncio.to_thread(verify_release, release)
        require_current_provenance_mapping(release)
        row = {
            "_id": operation_id,
            "request_sha256": request_sha256,
            "release_sha256": release.release_sha256,
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
            "branch": branch,
            "envelope": release.model_dump_json(),
            "pilot_thread_id": pilot_thread_id,
        }
        check_document_budget(row, label="extraction release")
        await self.collection.create_index("release_sha256", unique=True)
        try:
            await self.collection.insert_one(row)
        except DuplicateKeyError:
            collided = await self.collection.find_one({"_id": operation_id})
            if collided is None or collided.get("request_sha256") != request_sha256:
                raise ThreadConflict(
                    "Release approval identity belongs to another decision"
                ) from None
            return await self.get(scope, collided["release_sha256"], branch=branch)
        return release

    @staticmethod
    def _recipe(preparation: ReleasePreparation) -> None:
        if isinstance(preparation.candidate, MappingCandidate):
            if (
                preparation.recipe_source is None
                or MappingRecipe.model_validate_json(
                    preparation.recipe_source.content
                ).sha256
                != preparation.candidate.recipe_sha256
            ):
                raise InvalidRequest(
                    "Release mapping recipe differs from its prepared candidate",
                    code="extraction.release.mapping_recipe_mismatch",
                )
        elif preparation.recipe_source is not None:
            raise InvalidRequest(
                "Provider extraction cannot substitute a deterministic recipe",
                code="extraction.release.mapping_recipe_forbidden",
            )

    async def _pilot_members(
        self,
        scope: ThreadScope,
        branch: str,
        pilot_thread_id: str,
        pilot_id: str,
        candidate_sha256: str,
        check_sources: CheckFrozenSources,
        *,
        bounded_executor: BoundedExecutor,
    ) -> tuple[PilotMemberEvidence, ...]:
        repository = ThreadRepository(self.database)
        pilot = await ExtractionPilots(self.database).get(
            pilot_thread_id, pilot_id, scope
        )
        if pilot["candidate_sha256"] != candidate_sha256:
            raise InvalidRequest(
                "Pilot belongs to another extraction candidate",
                code="extraction.release.pilot_candidate_mismatch",
            )
        members = []
        for member in pilot["members"]:
            if not all(
                key in member
                for key in ("thread_id", "draft_item_id", "draft_revision")
            ):
                raise InvalidRequest(
                    "Every pilot member needs a completed reviewed extraction",
                    code="extraction.release.pilot_review_required",
                )
            loaded = await load_reviewed_extraction(
                repository,
                member["thread_id"],
                scope,
                draft_item_id=member["draft_item_id"],
                draft_revision=member["draft_revision"],
                check_sources=check_sources,
                bounded_executor=bounded_executor,
            )
            if (
                loaded.thread.branch != branch
                or loaded.prepared.candidate.candidate_sha256 != candidate_sha256
                or loaded.prepared.source.document.model_dump(mode="json")
                != member["source"]
            ):
                raise IntegrityViolation(
                    "Pilot result differs from its registered source and candidate"
                )
            members.append(
                PilotMemberEvidence(
                    source=loaded.prepared.source.document,
                    thread_id=loaded.thread.thread_id,
                    attempt_id=loaded.draft.body.attempt_id,
                    draft_item_id=loaded.draft.item_id,
                    draft_revision=member["draft_revision"],
                    review_item_id=loaded.review.item_id,
                    run_input_sha256=loaded.prepared.input_sha256,
                    output_sha256=json_sha256(loaded.output.model_dump(mode="json")),
                )
            )
        return tuple(members)

    async def _publication(
        self,
        scope: ThreadScope,
        branch: str,
        publication: PublicationRelease,
    ) -> None:
        operation = await self.database["publication_operations"].find_one(
            {
                "_id": publication.operation_id,
                "owner": scope.owner_id,
                "project": scope.project_id,
                "branch": branch,
                "repository": publication.repository,
                "tag": publication.tag,
                "commit": publication.commit_sha,
                "tag_created": True,
                "latest_updated": True,
            }
        )
        if operation is None:
            raise InvalidRequest(
                "Release needs an exact completed publication operation",
                code="extraction.release.publication_incomplete",
            )
        receipt = json.loads(publication.receipt.content)
        if receipt.get("candidate_sha256") != operation.get("candidate"):
            raise IntegrityViolation(
                "Published receipt differs from the completed reviewed operation"
            )
        prepared = await self.database["publication_preparations"].find_one(
            {
                "_id": operation["acknowledgement"],
                "candidate_sha256": operation["candidate"],
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "thread_id": operation["thread"],
            }
        )
        if prepared is None:
            raise IntegrityViolation(
                "Publication lacks its exact human acknowledgement audit"
            )
