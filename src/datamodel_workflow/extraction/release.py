"""Immutable reviewed extraction authority and exact accepted export inputs."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel.snapshots.models import (
    PinnedSource,
    SnapshotManifest,
    git_blob_sha,
)
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from ..rdf import graphs
from ..provenance.recorded_events import (
    PROVENANCE_NAMESPACE,
    PROVENANCE_SERIALIZER_SHA256,
)
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    ValidationInput,
    applicable_cqs,
)
from .candidate import ExtractionContract, verify_candidate


class ReleaseModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class AcceptancePolicy(ReleaseModel):
    """Acceptance uses reviewed contracts and checks, with automation per run.

    ``reviewed_only`` describes the authority of the model, shapes and expected
    answers. It does not require a separate manual decision for every valid
    extraction; the recipe/run checkbox controls automatic acceptance.
    """

    version: Literal[1] = 1
    mode: Literal["reviewed_only"]
    review_revision: str = Field(min_length=1, max_length=200)
    validation_scope: Literal["corpus"]


class ProvenanceMapping(ReleaseModel):
    version: Literal[1] = 1
    revision: str = Field(min_length=1, max_length=200)
    serializer: Literal["dmw-symbolic-provenance-v2"]
    serializer_sha256: TextSha256
    term_roles: dict[str, str]


class ScientificReview(ReleaseModel):
    decision: Literal["approved"]
    reviewer_id: ReferenceId
    rationale: str = Field(min_length=1, max_length=16000)
    review_revision: ReferenceId


class PilotMemberEvidence(ReleaseModel):
    source: DocumentRef
    thread_id: ReferenceId
    attempt_id: ReferenceId
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    review_item_id: ReferenceId
    run_input_sha256: TextSha256
    output_sha256: TextSha256


class PublicationRelease(ReleaseModel):
    operation_id: ReferenceId
    repository: str
    tag: str
    commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    receipt: PinnedSource


class ExtractionAuthority(ReleaseModel):
    """Exact published model and execution inputs, before any release decision."""

    version: Literal[1] = 1
    project_id: ReferenceId
    owner_id: ReferenceId
    branch: ReferenceId
    candidate: ExtractionContract
    publication: PublicationRelease
    policy_source: PinnedSource
    mapping_source: PinnedSource
    recipe_source: PinnedSource | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @property
    def policy(self) -> AcceptancePolicy:
        return AcceptancePolicy.model_validate_json(self.policy_source.content)

    @property
    def mapping(self) -> ProvenanceMapping:
        return ProvenanceMapping.model_validate_json(self.mapping_source.content)


class PublishedCandidate(ExtractionAuthority):
    """Reusable published authority that cannot authorize dataset acceptance."""


def verify_published_candidate(candidate: PublishedCandidate) -> None:
    verify_authority(candidate)
    if (
        candidate.candidate.model_origin is None
        or candidate.candidate.execution_policy is None
        or candidate.recipe_source is None
    ):
        raise InvalidRequest(
            "Published candidate needs its exact model, recipe and execution policy",
            code="pipeline.candidate_authority",
        )


class ExtractionRelease(ExtractionAuthority):
    pilot_id: ReferenceId
    pilot_members: tuple[PilotMemberEvidence, ...] = Field(min_length=1)
    review: ScientificReview
    approved_at: datetime
    release_sha256: TextSha256


AUTHORITY_KINDS = ("release", "candidate")


def decode_authority(payload: object) -> ExtractionAuthority:
    """Decode and verify either recorded authority through one pure boundary."""
    value: ExtractionRelease | PublishedCandidate = TypeAdapter(
        ExtractionRelease | PublishedCandidate
    ).validate_json(json.dumps(payload))
    if isinstance(value, ExtractionRelease):
        verify_release(value)
    else:
        verify_published_candidate(value)
    return value


def release_identity(release: ExtractionRelease) -> str:
    return json_sha256(release.model_dump(mode="json", exclude={"release_sha256"}))


class ExtractionReleaseRef(ReleaseModel):
    release_sha256: TextSha256
    candidate_sha256: TextSha256
    publication_commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    policy_sha256: TextSha256
    mapping_sha256: TextSha256
    recipe_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


def release_reference(release: ExtractionRelease) -> ExtractionReleaseRef:
    """Project a reference after the authoritative release loader has verified bytes."""
    return ExtractionReleaseRef(
        release_sha256=release.release_sha256,
        candidate_sha256=release.candidate.candidate_sha256,
        publication_commit_sha=release.publication.commit_sha,
        policy_sha256=digest(release.policy_source.content),
        mapping_sha256=digest(release.mapping_source.content),
        recipe_sha256=(
            digest(release.recipe_source.content)
            if release.recipe_source is not None
            else None
        ),
    )


class UnsupportedProvenanceMapping(InvalidRequest):
    """A different mapping cannot authorize execution with the installed serializer."""


def require_current_provenance_mapping(release: ExtractionAuthority) -> None:
    """Fresh execution/acceptance requires the current symbolic authority."""
    with stored_data_errors():
        serializer_sha256 = release.mapping.serializer_sha256
    if serializer_sha256 != PROVENANCE_SERIALIZER_SHA256:
        raise UnsupportedProvenanceMapping(
            "Republish with the current provenance mapping and prepare a new extraction run.",
            code="extraction.release.provenance_mapping_unsupported",
        )


def verify_release(release: ExtractionRelease) -> None:
    """Verify recorded facts without consulting current settings or mutable Git refs."""
    verify_authority(release)
    if release.release_sha256 != release_identity(release):
        raise IntegrityViolation(
            "Extraction release differs from its immutable identity."
        )
    if release.review.reviewer_id != release.owner_id:
        raise InvalidRequest(
            "Extraction release needs the owning reviewer's explicit decision.",
            code="extraction.release.owner_review_required",
        )
    if release.approved_at.tzinfo is None:
        raise InvalidRequest(
            "Extraction release approval needs a recorded timezone.",
            code="extraction.release.review_timezone_required",
        )
    if len({member.source for member in release.pilot_members}) != len(
        release.pilot_members
    ):
        raise InvalidRequest(
            "Extraction release pilot has duplicate sources.",
            code="extraction.release.pilot_sources_duplicate",
        )
    if any(
        member.source.project_id != release.project_id
        for member in release.pilot_members
    ):
        raise InvalidRequest(
            "Extraction release pilot belongs to another project.",
            code="extraction.release.pilot_project_mismatch",
        )


def verify_authority(release: ExtractionAuthority) -> None:
    """Verify the same pinned publication, policy and recipe for either authority."""
    verify_candidate(release.candidate)
    with stored_data_errors():
        policy, mapping = release.policy, release.mapping
    if not policy.review_revision.strip() or not mapping.revision.strip():
        raise InvalidRequest(
            "Release policy and provenance mapping need exact review revisions.",
            code="extraction.release.review_revisions_required",
        )
    contract = release.candidate.contract
    if mapping.serializer_sha256 != json_sha256(
        {
            "version": mapping.serializer,
            "namespace": PROVENANCE_NAMESPACE,
            "term_roles": mapping.term_roles,
        }
    ):
        raise IntegrityViolation(
            "Frozen provenance contract differs from its pinned serializer identity."
        )
    with stored_data_errors():
        terms = set().union(
            *(
                graphs.declared_terms(
                    graphs.parse_rdf(module, contract.policy.max_triples)
                )
                for module in contract.modules
            )
        )
    if graphs.external_references(mapping.term_roles.values(), terms):
        raise InvalidRequest(
            "Provenance mapping references terms absent from the pinned closure.",
            code="extraction.release.provenance_terms_unpinned",
        )
    verify_publication_sources(release.candidate, release.publication)
    _verify_recipe(release)
    for source in (
        release.policy_source,
        release.mapping_source,
        release.publication.receipt,
        *((release.recipe_source,) if release.recipe_source is not None else ()),
    ):
        if (
            source.expected_blob_sha is not None
            and git_blob_sha(source.content) != source.expected_blob_sha
        ):
            raise IntegrityViolation(
                "Pinned release configuration differs from its Git blob identity."
            )


def _verify_recipe(release: ExtractionAuthority) -> None:
    source = release.recipe_source
    candidate = release.candidate
    if (
        source != candidate.recipe_source
        or (digest(source.content) if source else None) != candidate.recipe_sha256
    ):
        raise IntegrityViolation(
            "Released recipe differs from its frozen candidate source"
        )


def verify_publication_sources(
    candidate: ExtractionContract, publication: PublicationRelease
) -> None:
    """Compare source bytes; a precommit tree identity is not the final commit SHA."""
    receipt = publication.receipt
    if (
        receipt.repository != publication.repository
        or receipt.commit_sha != publication.commit_sha
        or receipt.path != "publication/receipt.json"
    ):
        raise IntegrityViolation(
            "Publication receipt is not pinned to the selected release commit."
        )
    try:
        value = json.loads(receipt.content)
    except (ValueError, UnicodeError):
        raise IntegrityViolation("Publication receipt is malformed.") from None
    if not isinstance(value, dict) or not isinstance(value.get("file_hashes"), dict):
        raise IntegrityViolation("Publication receipt lacks exact source identities.")
    checks = value.get("checks", {})
    if not isinstance(checks, dict) or any(
        checks.get(name) != "passed"
        for name in (
            "syntax",
            "vocabulary",
            "shape_syntax",
            "shacl",
            "catalogue",
        )
    ):
        raise InvalidRequest(
            "Published model did not pass its required shared checks.",
            code="extraction.release.publication_checks_failed",
        )
    contract = candidate.contract
    cq_checks = checks.get("cqs", {})
    if not isinstance(cq_checks, dict) or any(
        not isinstance(cq_checks.get(cq.cq_id), dict)
        or cq_checks[cq.cq_id].get("execution") != "passed"
        or cq_checks[cq.cq_id].get("comparison") != "passed"
        for cq in applicable_cqs(contract)
    ):
        raise InvalidRequest(
            "Publication lacks reviewed checks for its applicable fixture questions.",
            code="extraction.release.fixture_checks_missing",
        )
    regressions = checks.get("regressions", {})
    if not isinstance(regressions, dict) or any(
        not isinstance(item, dict)
        or item.get("shacl") != "passed"
        or not isinstance(item.get("cqs"), dict)
        or any(
            not isinstance(cq, dict)
            or cq.get("execution") != "passed"
            or cq.get("comparison") != "passed"
            for cq in item["cqs"].values()
        )
        for item in regressions.values()
    ):
        raise InvalidRequest(
            "Publication contains an incomplete accepted-fixture check.",
            code="extraction.release.fixture_check_incomplete",
        )
    if contract.manifest_json is None:
        raise IntegrityViolation(
            "Released extraction has no pinned dependency manifest."
        )
    with stored_data_errors():
        manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
    pinned = dict(manifest.ontology_source_hashes)
    pinned.update(
        (artifact.source.path, artifact.source.sha256)
        for module in manifest.modules
        for artifact in module.artifacts
    )
    sources = [*contract.modules, *contract.candidate_shape_modules]
    if not sources or not contract.candidate_shape_modules:
        raise InvalidRequest(
            "Released extraction requires individually pinned shape sources.",
            code="extraction.release.shape_sources_required",
        )
    for source in sources:
        with stored_data_errors():
            graphs.verify_file(source)
        _verify_source(
            source.path,
            source.content,
            value["file_hashes"],
            pinned,
            contract.candidate_owned_paths,
        )
    for catalogue in contract.cq_catalogues.values():
        with stored_data_errors():
            graphs.verify_file(catalogue)
        _verify_source(
            catalogue.path,
            catalogue.content,
            value["file_hashes"],
            pinned,
            contract.candidate_owned_paths,
        )


def _verify_source(
    path: str,
    content: bytes,
    published: Mapping[str, str],
    pinned: Mapping[str, str],
    owned: tuple[str, ...],
) -> None:
    if path in owned or path in published:
        if published.get(path) != digest(content):
            raise InvalidRequest(
                "Extraction candidate source differs from the reviewed published model.",
                code="extraction.release.published_source_mismatch",
            )
    elif pinned.get(path) != digest(content):
        raise IntegrityViolation(
            "Read-only dependency differs from its exact manifest pin."
        )


@dataclass(frozen=True)
class AcceptedExtraction:
    """Only the accepted store loader supplies this exact export contract."""

    release: ExtractionRelease
    source: DocumentRef
    accepted_revision: int
    accepted_at: datetime
    operation_id: str
    abox: graphs.RdfInput
    provenance: graphs.RdfInput
    dataset_manifest_sha256: str
    dataset_check_sha256: str
    dataset_revision: str
    validation_contract: ValidationInput


class AcceptedExtractionRef(ReleaseModel):
    project_id: ReferenceId
    branch: ReferenceId
    source: DocumentRef
    accepted_revision: int = Field(ge=1)
    release_sha256: TextSha256


def dataset_slot_key(
    scope: ThreadScope, branch: str, release_sha256: str, corpus_id: str
) -> str:
    identity = dict(
        scope.model_dump(),
        branch=branch,
        release_sha256=release_sha256,
        corpus_id=corpus_id,
        record_type="dataset",
    )
    return json_sha256(identity)
