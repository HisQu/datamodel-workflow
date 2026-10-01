"""Resolve a completed publication into the existing extraction preparation contract."""

from __future__ import annotations

from .prompt_repository import read_pinned_prompt
from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
import json
from dataclasses import replace
from typing import Any

from ..application_settings import ApplicationSettings
from ..corpus.mapping import MappingRecipe
from ..datamodel_snapshots.models import PinnedSource, SourceRequest
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ..extraction.candidate import (
    ExtractionContract,
    prepare_candidate,
    prepare_mapping_candidate,
)
from ..extraction.release import PublicationRelease, verify_publication_sources
from ..generation.modelling_output import selected_proposals
from ..generation.prompts import selected_prompt_source
from ..publishing.core import PublicationCandidate, check_candidate
from ..threads.publication import (
    PublicationReviews,
    PublicationTarget,
    build_publication_candidate,
)
from ..rdf import RdfInput
from ..threads.extraction_releases import ReleasePreparation
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.modelling_drafts import load_saved_modelling_draft, processing_prepared
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from ..validation.identity import digest
from ..validation.models import ExpectedAnswer
from ..validation.review import ReviewedCQ, reviewed_answers
from .snapshots import get_snapshot_source


async def _configured_source(request: SourceRequest | None, label: str) -> PinnedSource:
    if request is None or request.ref_type != "commit":
        raise InvalidRequest(
            f"Configure an exact Git commit for the {label}",
            code="extraction.publication.source_not_pinned",
        )
    source: PinnedSource = await asyncio.to_thread(
        get_snapshot_source().read_pinned_file,
        request.repository,
        request.ref_name,
        request.path,
    )
    return source


async def prepare_published_extraction(
    settings: ApplicationSettings,
    service: ThreadService,
    scope: ThreadScope,
    operation_id: str,
    branch: str,
    *,
    check_frozen_sources: CheckFrozenSources,
) -> ReleasePreparation:
    """Read one completed journal and exact SHA; published fixture answers remain fixtures."""
    if scope.project_id != settings.project.project_id:
        raise InvalidRequest(
            "Publication belongs to another configured project",
            code="extraction.publication.project_mismatch",
        )
    config = settings.workflow.extraction
    if config is None:
        raise InvalidRequest(
            "Configure extraction before preparing a published pilot",
            code="extraction.publication.not_configured",
        )
    database = service.repository.threads.database
    operation = await database["publication_operations"].find_one(
        {
            "_id": operation_id,
            "owner": scope.owner_id,
            "project": scope.project_id,
            "branch": branch,
            "tag_created": True,
            "latest_updated": True,
        }
    )
    if operation is None or not operation.get("commit"):
        raise InvalidRequest(
            "Select an exact completed publication operation",
            code="extraction.publication.operation_incomplete",
        )
    recorded = await database["publication_preparations"].find_one(
        {
            "_id": operation["acknowledgement"],
            "candidate_sha256": operation["candidate"],
            "owner_id": scope.owner_id,
            "project_id": scope.project_id,
            "thread_id": operation["thread"],
        }
    )
    if recorded is None:
        raise IntegrityViolation("Publication has no exact reviewed preparation")
    publication_candidate = await _reviewed_publication_candidate(
        service,
        scope,
        operation,
        recorded,
        branch,
        check_frozen_sources,
    )
    publication = await _read_publication(
        operation_id, operation, publication_candidate
    )
    contract = replace(
        publication_candidate.validation,
        policy=config.policy,
        abox=RdfInput("@extraction/empty-abox.nt", b"", digest(b""), "nt"),
        current_sample_expectations={},
    )
    recipe_source = None
    candidate: ExtractionContract
    if config.mapping_recipe_source is not None:
        recipe_source = await _configured_source(
            config.mapping_recipe_source, "mapping recipe"
        )
        candidate = prepare_mapping_candidate(
            contract,
            MappingRecipe.model_validate_json(recipe_source.content).sha256,
            recipe_source=recipe_source,
        )
    else:
        if config.prompt_source is None:
            raise InvalidRequest(
                "Configure an extraction prompt or deterministic recipe",
                code="extraction.publication.recipe_missing",
            )
        prompt = await _configured_source(config.prompt_source, "extraction prompt")
        candidate = prepare_candidate(
            reader=read_pinned_prompt,
            prompt_source=selected_prompt_source(config.prompt_source),
            prompt_text=prompt.content.decode("utf-8"),
            contract=contract,
            model_draft=ModellingDraftRef(
                model_thread_id=operation["thread"],
                draft_item_id=operation["draft"],
                draft_revision=int(operation["draft_revision"]),
            ),
        )
    await asyncio.to_thread(verify_publication_sources, candidate, publication)
    policy = await _configured_source(
        config.acceptance_policy_source, "reviewed acceptance policy"
    )
    mapping = await _configured_source(
        config.provenance_mapping_source, "reviewed provenance contract"
    )
    return ReleasePreparation(candidate, publication, policy, mapping, recipe_source)


async def _reviewed_publication_candidate(
    service: ThreadService,
    scope: ThreadScope,
    operation: dict[str, Any],
    recorded: dict[str, Any],
    branch: str,
    check_frozen_sources: CheckFrozenSources,
) -> PublicationCandidate:
    draft_ref = ModellingDraftRef(
        model_thread_id=operation["thread"],
        draft_item_id=operation["draft"],
        draft_revision=int(operation["draft_revision"]),
    )
    saved = await load_saved_modelling_draft(
        service.repository,
        scope,
        draft_ref,
        branch,
        check_frozen_sources=check_frozen_sources,
    )
    prepared = processing_prepared(saved)
    selected = selected_proposals(prepared, saved.output)
    if selected.model_stage is None or selected.model_stage.candidate is None:
        raise IntegrityViolation("Publication needs its exact model source files")
    request = recorded["request"]
    fixtures: dict[str, dict[str, ExpectedAnswer]] = {}
    for row in request.get("reviewed_fixture_cqs", []):
        value = ReviewedCQ.model_validate(
            {key: value for key, value in row.items() if key != "fixture_id"}
        )
        fixture = fixtures.setdefault(row["fixture_id"], {})
        if value.question_id in fixture:
            raise IntegrityViolation(
                "Publication has duplicate fixture review identities"
            )
        fixture.update(reviewed_answers([value]))
    return await asyncio.to_thread(
        build_publication_candidate,
        prepared=prepared,
        output=saved.output,
        durable=selected.model_stage.candidate,
        target=PublicationTarget(
            repository=operation["repository"], expected_head=operation["head"]
        ),
        branch=branch,
        draft=draft_ref,
        scope=scope,
        reviews=PublicationReviews(
            reviewed_cqs=reviewed_answers(
                [ReviewedCQ.model_validate(row) for row in request["reviewed_cqs"]]
            ),
            reviewed_current_cqs=reviewed_answers(
                [
                    ReviewedCQ.model_validate(row)
                    for row in request.get("current_sample_cqs", [])
                ]
            ),
            reviewed_fixtures=fixtures,
            shapes_review_revision=request["shapes_review_revision"],
        ),
    )


async def _read_publication(
    operation_id: str,
    operation: dict[str, Any],
    publication_candidate: PublicationCandidate,
) -> PublicationRelease:
    evidence = await asyncio.to_thread(
        check_candidate, publication_candidate, bounded_executor=run_bounded
    )
    source = get_snapshot_source()
    ref = await asyncio.to_thread(
        source.resolve_ref, operation["repository"], "tag", operation["tag"]
    )
    if ref.commit_sha != operation["commit"]:
        raise IntegrityViolation(
            "Publication tag differs from its recorded exact commit"
        )
    receipt = await asyncio.to_thread(
        source.read_pinned_file,
        operation["repository"],
        operation["commit"],
        "publication/receipt.json",
    )
    recorded_receipt = json.loads(receipt.content)
    if (
        recorded_receipt.get("candidate_sha256") != operation["candidate"]
        or recorded_receipt.get("file_hashes") != evidence.file_hashes
    ):
        raise IntegrityViolation(
            "Publication receipt differs from its acknowledged source and output bytes"
        )
    for path in publication_candidate.validation.candidate_owned_paths:
        published = await asyncio.to_thread(
            source.read_pinned_file, operation["repository"], operation["commit"], path
        )
        if published.content != publication_candidate.source_files[path]:
            raise IntegrityViolation(
                "Owned published bytes differ from the acknowledged source tree"
            )
    return PublicationRelease(
        operation_id=operation_id,
        repository=operation["repository"],
        tag=operation["tag"],
        commit_sha=operation["commit"],
        receipt=receipt,
    )
