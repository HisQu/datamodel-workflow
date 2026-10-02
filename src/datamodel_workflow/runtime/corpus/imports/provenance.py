"""Resolve a committed import activation from its recorded Mongo receipt."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    stored_data_errors,
)
from ....corpus.models import CorpusScope
from ....corpus.imports.corpus_import_review import build_generation_preview_sha256
from ....corpus.provenance import ActivationReceipt
from .service import ImportService


async def load_import_activation(
    imports: ImportService,
    scope: CorpusScope,
    owner_id: str,
    import_id: str,
) -> ActivationReceipt:
    """A staged preview has no activation authority; only its committed receipt does."""
    manifest = await imports.reviewer.manifest(scope, owner_id, import_id)
    if manifest.get("kind") != "generation":
        raise ResourceNotFound("activated generation not found")
    raw = await imports.receipts.find_one(
        {
            "_id": import_id,
            **imports.reviewer.identity(scope, owner_id),
        }
    )
    if raw is None:
        raise ResourceNotFound("activation receipt not found")
    with stored_data_errors():
        receipt = ActivationReceipt.model_validate(raw)
        review = receipt.review
        identity = (scope.project_id, scope.corpus_id, owner_id, import_id)
        if (
            (
                receipt.project_id,
                receipt.corpus_id,
                receipt.owner_id,
                receipt.generation_id,
            )
            != identity
            or (review.project_id, review.corpus_id, review.owner_id, review.import_id)
            != identity
            or receipt.source_key != manifest["source_key"]
            or receipt.page_digest != manifest["page_digest"]
            or review.source_sha256 != manifest["source_sha256"]
            or review.recipe_sha256 != manifest["recipe_sha256"]
            or receipt.preview_sha256 != review.preview_sha256
            or receipt.visibility_version != review.visibility_version + 1
            or receipt.preview_sha256
            != build_generation_preview_sha256(
                manifest,
                manifest["expected_source_manifest_id"],
                review.visibility_version,
            )
        ):
            raise IntegrityViolation(
                "activation receipt differs from its recorded generation review"
            )
        return receipt
