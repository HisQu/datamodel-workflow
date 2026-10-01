"""Exact reviewed extraction records and prospective corpus-head publication.

The existing acceptance journal owns recovery. A dataset head in accepted_results
is the single visibility marker for its immutable, checked member operations.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from pydantic import Field, TypeAdapter
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)
from ...extraction.release import (
    AcceptedExtraction,
    AcceptedExtractionRef,
    release_reference,
    require_current_provenance_mapping,
)
from ...rdf import RdfInput, verify_file, parse_rdf, canonical_rdf_input
from ...provenance import RecordedEvent, emit_recorded_event, entity, person
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from ...validation.datasets import (
    DatasetChange,
    DatasetCheck,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    dataset_manifest_sha256,
    member_fingerprint,
)
from datamodel_workflow.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    ValidationInput,
    DatasetCheckReport,
    applicable_cqs,
)
from ...validation.identity import report_identity
from datamodel_workflow.threads.models import AcceptCommand
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from ..repository import MongoDocument, ThreadConflict, check_document_budget

if TYPE_CHECKING:
    from .service import AcceptanceService
    from ..extraction import ReviewedExtraction

_CONTRACT = TypeAdapter(ValidationInput)


class ExtractionAcceptCommand(AcceptCommand):
    release_sha256: TextSha256
    expected_dataset_revision: int = Field(strict=True, ge=0)
    dataset_review_revision: ReferenceId
    corpus_expectations: dict[str, ExpectedAnswer] = Field(default_factory=dict)


class ExtractionPreviewCommand(ThreadScope):
    thread_id: ReferenceId
    draft_item_id: ReferenceId
    draft_revision: int = Field(strict=True, ge=1)
    document: DocumentRef
    release_sha256: TextSha256
    expected_dataset_revision: int = Field(strict=True, ge=0)
    corpus_expectations: dict[str, ExpectedAnswer] | None = None


@dataclass(frozen=True)
class ProspectiveExtraction:
    reviewed: ReviewedExtraction
    scope: AcceptedScope
    entries: list[MongoDocument]
    member: DatasetMember
    sources: tuple[DocumentRef, ...]
    contract: ValidationInput
    checked: DatasetCheck
    dataset_key: str


def _dataset_key(
    scope: ThreadScope, document: DocumentRef, release_sha256: str, branch: str
) -> str:
    return json_sha256(
        {
            "kind": "extraction_dataset",
            "project_id": scope.project_id,
            "branch": branch,
            "corpus_id": document.corpus_id,
            "release_sha256": release_sha256,
        }
    )


async def _members(
    service: AcceptanceService, entries: list[MongoDocument], *, scope: AcceptedScope
) -> tuple[DatasetMember, ...]:
    limit = service.dataset_limits.max_members
    if len(entries) > limit:
        raise InvalidRequest(
            f"Extraction dataset exceeds its {limit}-member budget.",
            code="extraction.acceptance.dataset_limit",
        )
    rows = (
        await service.operations.find(
            {
                "_id": {"$in": [entry["operation_id"] for entry in entries]},
                "state": "complete",
                "scope.task": "extraction",
                "scope.project_id": scope.project_id,
                "scope.branch": scope.branch,
                "scope.snapshot_sha256": scope.snapshot_sha256,
            },
            {"record.member": 1, "record.content.abox": 1},
        )
        .limit(limit)
        .to_list(limit)
    )
    by_id = {row["_id"]: row for row in rows}
    members = []
    for entry in entries:
        row = by_id.get(entry["operation_id"])
        if row is None or row["record"].get("member") != entry:
            raise IntegrityViolation(
                "Dataset member differs from its immutable accepted operation."
            )
        record = row["record"]
        abox = record["content"]["abox"]
        if utf8_sha256(abox) != entry["rdf_sha256"]:
            raise IntegrityViolation(
                "Accepted dataset member RDF differs from its manifest."
            )
        with stored_data_errors():
            source = DocumentRef.model_validate(entry["source"])
        members.append(
            DatasetMember(
                entry["member_id"],
                entry["revision"],
                source,
                RdfInput("accepted-record.ttl", abox.encode(), utf8_sha256(abox)),
            )
        )
    return tuple(members)


async def _head_operation(
    service: AcceptanceService, head: MongoDocument | None
) -> MongoDocument | None:
    current = (head or {}).get("current")
    if current is None:
        if (head or {}).get("revision", 0) != 0:
            raise IntegrityViolation("Dataset head lost its accepted operation.")
        return None
    assert head is not None
    prior: MongoDocument | None = await service.operations.find_one(
        {"_id": current["operation_id"], "state": "complete"}
    )
    if prior is None:
        raise IntegrityViolation(
            "Dataset head refers to a missing or incomplete accepted operation."
        )
    record = prior["record"]
    dataset = record["dataset"]
    if (
        record.get("record_sha256")
        != json_sha256(
            {key: value for key, value in record.items() if key != "record_sha256"}
        )
        or dataset["key"] != head["_id"]
        or dataset["revision"] != current["revision"]
        or dataset["manifest_sha256"] != current["manifest_sha256"]
        or dataset["check_sha256"] != current["check_sha256"]
    ):
        raise IntegrityViolation(
            "Dataset head differs from its frozen accepted operation."
        )
    return prior


@dataclass(frozen=True)
class ExtractionDatasetState:
    accepted_revision: int
    dataset_revision: int
    pending_operation: bool
    questions: tuple[CompetencyQuestion, ...]


async def extraction_dataset_state(
    service: AcceptanceService,
    scope: ThreadScope,
    document: DocumentRef,
    release_sha256: str,
    branch: str,
) -> ExtractionDatasetState:
    if service.check_sources is None:
        raise InvalidRequest(
            "Current source authorization is required for extraction acceptance.",
            code="extraction.acceptance.authorization_required",
        )
    from ..extraction_releases import ExtractionReleases
    from .projection import slot_key, visible_record

    release = await ExtractionReleases(service.database).get(
        scope, release_sha256, branch=branch
    )
    key = _dataset_key(scope, document, release_sha256, branch)
    head = await service.slots.find_one({"_id": key})
    pending = bool((head or {}).get("pending_operation_id"))
    visible_head = head
    if pending and head is not None:
        previous = head.get("previous")
        visible_head = {
            "_id": key,
            "current": previous,
            "revision": previous["revision"] if previous else 0,
        }
    prior = await _head_operation(service, visible_head)
    entries = prior["record"]["dataset"]["members"] if prior else []
    accepted_scope = AcceptedScope(
        project_id=scope.project_id,
        branch=branch,
        task="extraction",
        snapshot_sha256=release_sha256,
        document=document,
    )
    if len(entries) > service.dataset_limits.max_members:
        raise InvalidRequest(
            "Extraction dataset exceeds its member budget.",
            code="extraction.acceptance.dataset_limit",
        )
    with stored_data_errors():
        sources = tuple(
            DocumentRef.model_validate(entry["source"]) for entry in entries
        )
    await service.check_sources(service.repository, scope, (*sources, document))
    slot = await service.slots.find_one(
        {"_id": slot_key(accepted_scope.model_dump(mode="json"))}
    )
    current = visible_record(slot)
    if current is not None and not await extraction_visible(service, current):
        current = None
    contract = replace(
        release.candidate.contract,
        policy=replace(release.candidate.contract.policy, scope="corpus"),
    )
    return ExtractionDatasetState(
        (current or {}).get("revision", 0),
        (visible_head or {}).get("revision", 0),
        pending or bool((slot or {}).get("pending_operation_id")),
        applicable_cqs(contract),
    )


async def prospective_extraction(
    service: AcceptanceService,
    command: ExtractionAcceptCommand | ExtractionPreviewCommand,
) -> ProspectiveExtraction:
    if service.check_sources is None:
        raise InvalidRequest(
            "Current source authorization is required for extraction acceptance.",
            code="extraction.acceptance.authorization_required",
        )
    from ..extraction import load_reviewed_extraction

    reviewed = await load_reviewed_extraction(
        service.repository,
        command.thread_id,
        command,
        draft_item_id=command.draft_item_id,
        draft_revision=command.draft_revision,
        check_sources=service.check_sources,
        bounded_executor=service.bounded_executor,
    )
    from ..extraction_releases import ExtractionReleases

    release = await ExtractionReleases(service.database).get(
        command, command.release_sha256, branch=reviewed.thread.branch
    )
    require_current_provenance_mapping(release)
    prepared = reviewed.prepared
    if (
        prepared.source.document != command.document
        or prepared.release != release_reference(release)
    ):
        raise InvalidRequest(
            "Extraction acceptance requires this source and exact reviewed release.",
            code="extraction.acceptance.release_mismatch",
        )
    key = _dataset_key(
        command, command.document, command.release_sha256, reviewed.thread.branch
    )
    head = await service.slots.find_one({"_id": key})
    if (head or {}).get("revision", 0) != command.expected_dataset_revision or (
        head or {}
    ).get("pending_operation_id"):
        raise ThreadConflict(
            "Dataset changed; review the new prospective corpus before accepting."
        )
    prior = await _head_operation(service, head)
    entries = prior["record"]["dataset"]["members"] if prior else []
    accepted_scope = AcceptedScope(
        project_id=command.project_id,
        branch=reviewed.thread.branch,
        task="extraction",
        snapshot_sha256=command.release_sha256,
        document=command.document,
    )
    members = await _members(service, entries, scope=accepted_scope)
    member_id = json_sha256(
        (command.project_id, command.document.corpus_id, command.document.document_id)
    )
    old = next((item for item in members if item.member_id == member_id), None)
    proposal = reviewed.output.proposal
    assert proposal is not None
    member = DatasetMember(
        member_id,
        prepared.input_sha256,
        command.document,
        RdfInput(
            "accepted-record.ttl", proposal.abox.encode(), utf8_sha256(proposal.abox)
        ),
    )
    change = DatasetChange(
        "replace" if old else "add",
        member_id,
        member_fingerprint(old) if old else None,
        member,
    )
    prospective = (
        *(item.source for item in members if item.member_id != member_id),
        command.document,
    )
    await service.check_sources(service.repository, command, prospective)
    contract = replace(
        release.candidate.contract,
        policy=replace(
            release.candidate.contract.policy,
            scope="corpus",
            require_reviewed=command.corpus_expectations is not None,
        ),
        current_sample_expectations=dict(command.corpus_expectations or {}),
    )
    checked = await asyncio.to_thread(
        check_dataset,
        contract,
        DatasetSnapshot(
            str(command.expected_dataset_revision),
            dataset_manifest_sha256(members),
            members,
        ),
        (change,),
        project_id=command.project_id,
        corpus_id=command.document.corpus_id,
        limits=service.dataset_limits,
        bounded_executor=service.bounded_executor,
    )
    return ProspectiveExtraction(
        reviewed, accepted_scope, entries, member, prospective, contract, checked, key
    )


async def extraction_record(
    service: AcceptanceService,
    command: ExtractionAcceptCommand,
) -> tuple[MongoDocument, MongoDocument]:
    prospective = await prospective_extraction(service, command)
    reviewed, checked, contract = (
        prospective.reviewed,
        prospective.checked,
        prospective.contract,
    )
    entries, member, key = (
        prospective.entries,
        prospective.member,
        prospective.dataset_key,
    )
    member_id = member.member_id
    proposal = reviewed.output.proposal
    assert proposal is not None
    if checked.report.blocking:
        raise InvalidRequest(
            "The reviewed prospective corpus does not pass its required checks.",
            code="extraction.acceptance.checks_failed",
        )
    from ..event_provenance import load_thread_draft_events, thread_draft_events_input

    events = await load_thread_draft_events(
        service.repository,
        command,
        command.thread_id,
        command.draft_item_id,
        command.draft_revision,
    )
    provenance = thread_draft_events_input(events)
    accepted_at = datetime.now(UTC)
    graph = parse_rdf(provenance, contract.policy.max_triples)
    accepted_entity = entity(
        graph,
        command.project_id,
        "accepted-extraction",
        (
            command.operation_id,
            command.expected_accepted_revision + 1,
            command.release_sha256,
        ),
    )
    dataset_entity = entity(
        graph,
        command.project_id,
        "accepted-dataset",
        (
            checked.composition.manifest_sha256,
            checked.check_sha256,
            command.dataset_review_revision,
        ),
    )
    emit_recorded_event(
        graph,
        RecordedEvent(
            kind="acceptance",
            project_id=command.project_id,
            identity=(command.thread_id, command.operation_id),
            output=accepted_entity,
            inputs=(
                dataset_entity,
                entity(
                    graph,
                    command.project_id,
                    "draft",
                    (
                        reviewed.draft.thread_id,
                        reviewed.draft.item_id,
                        reviewed.draft.body.revision,
                        json_sha256(
                            reviewed.draft.body.content.model_dump(
                                mode="json", exclude_unset=True
                            )
                        ),
                    ),
                ),
            ),
            actor=person(graph, command.project_id, command.owner_id),
            created_at=accepted_at,
            value="Explicit reviewed extraction acceptance.",
        ),
    )
    provenance = canonical_rdf_input("@acceptance/provenance.nt", graph, format="nt")
    member_entry = {
        "member_id": member_id,
        "revision": member.revision,
        "source": command.document.model_dump(mode="json"),
        "operation_id": command.operation_id,
        "rdf_sha256": member.rdf.sha256,
    }
    entries = sorted(
        [entry for entry in entries if entry["member_id"] != member_id]
        + [member_entry],
        key=lambda entry: entry["member_id"],
    )
    dataset = {
        "key": key,
        "expected_revision": command.expected_dataset_revision,
        "revision": command.expected_dataset_revision + 1,
        "members": entries,
        "composition_limits": asdict(service.dataset_limits),
        "manifest_sha256": checked.composition.manifest_sha256,
        "check_sha256": checked.check_sha256,
        "dataset_sha256": checked.composition.dataset_sha256,
        "review_revision": command.dataset_review_revision,
        "contract": _CONTRACT.dump_python(
            replace(contract, abox=checked.composition.abox), mode="json"
        ),
        "report": TypeAdapter(DatasetCheckReport).dump_python(
            checked.report, mode="json"
        ),
        "report_sha256": checked.report.report_sha256,
    }
    record = {
        "accepted_at": accepted_at.isoformat(),
        "content": {"summary": proposal.summary, "abox": proposal.abox},
        "provenance": {
            "thread_id": command.thread_id,
            "attempt_id": reviewed.draft.body.attempt_id,
            "draft_item_id": command.draft_item_id,
            "draft_revision": command.draft_revision,
            "operation_id": command.operation_id,
            "owner_id": command.owner_id,
            "review_item_id": reviewed.review.item_id,
            "release_sha256": command.release_sha256,
            "output_sha256": json_sha256(
                reviewed.draft.body.content.model_dump(mode="json", exclude_unset=True)
            ),
            "evidence_documents": [
                value.model_dump(mode="json") for value in prospective.sources
            ],
        },
        "member": member_entry,
        "dataset": dataset,
        "rdf_provenance": TypeAdapter(RdfInput).dump_python(provenance, mode="json"),
    }
    record["record_sha256"] = json_sha256(record)
    check_document_budget(record, label="accepted extraction revision")
    return prospective.scope.model_dump(mode="json"), record


async def check_extraction_sources(
    service: AcceptanceService,
    operation: MongoDocument,
    command: ThreadScope,
) -> None:
    if service.check_sources is None:
        raise InvalidRequest(
            "Current source authorization is required for extraction acceptance.",
            code="extraction.acceptance.authorization_required",
        )
    with stored_data_errors():
        refs = tuple(
            DocumentRef.model_validate(item["source"])
            for item in operation["record"]["dataset"]["members"]
        )
    await service.check_sources(service.repository, command, refs)


async def reserve_dataset(service: AcceptanceService, operation: MongoDocument) -> None:
    dataset = operation["record"]["dataset"]
    key, operation_id = dataset["key"], operation["_id"]
    head = await service.slots.find_one({"_id": key})
    if head and head.get("pending_operation_id") == operation_id:
        return
    if head and not head.get("pending_operation_id"):
        prior = await _head_operation(service, head)
        if prior is not None:
            # Pin the permanent historical marker before another head can replace it.
            await service.operations.update_one(
                {"_id": prior["_id"], "state": "complete"},
                {"$set": {"dataset_published": True}},
            )
    replacement = {
        "revision": dataset["revision"],
        "current": {
            "revision": dataset["revision"],
            "manifest_sha256": dataset["manifest_sha256"],
            "check_sha256": dataset["check_sha256"],
            "operation_id": operation_id,
        },
        "previous": (head or {}).get("current"),
        "pending_operation_id": operation_id,
        "published": False,
    }
    if head is None:
        if dataset["expected_revision"] != 0:
            raise ThreadConflict("Dataset revision changed before acceptance.")
        try:
            await service.slots.insert_one({"_id": key, **replacement})
            return
        except DuplicateKeyError:
            pass
    else:
        changed = await service.slots.update_one(
            {
                "_id": key,
                "revision": dataset["expected_revision"],
                "pending_operation_id": None,
            },
            {"$set": replacement},
        )
        if changed.matched_count:
            return
    raise ThreadConflict(
        "Dataset changed; the prospective corpus requires a new review."
    )


async def abandon_dataset(service: AcceptanceService, operation: MongoDocument) -> None:
    dataset = operation["record"]["dataset"]
    head = await service.slots.find_one(
        {"_id": dataset["key"], "pending_operation_id": operation["_id"]}
    )
    if head is not None and not head.get("published"):
        await service.slots.update_one(
            {"_id": dataset["key"], "pending_operation_id": operation["_id"]},
            {
                "$set": {
                    "current": head.get("previous"),
                    "previous": None,
                    "revision": dataset["expected_revision"],
                    "pending_operation_id": None,
                    "published": True,
                }
            },
        )


async def finish_dataset(
    service: AcceptanceService,
    operation: MongoDocument,
    command: AcceptCommand,
) -> None:
    dataset = operation["record"]["dataset"]
    head = await service.slots.find_one({"_id": dataset["key"]})
    if head and head.get("pending_operation_id") == command.operation_id:
        await check_extraction_sources(service, operation, command)
        await service.slots.update_one(
            {"_id": dataset["key"], "pending_operation_id": command.operation_id},
            {
                "$set": {
                    "published": True,
                    "pending_operation_id": None,
                    "previous": None,
                }
            },
        )
    if head and head.get("current", {}).get("operation_id") == command.operation_id:
        await service.operations.update_one(
            {"_id": command.operation_id, "state": "complete"},
            {"$set": {"dataset_published": True}},
        )


async def extraction_visible(
    service: AcceptanceService, record: MongoDocument | None
) -> bool:
    if record is None:
        return False
    operation_id = record["provenance"]["operation_id"]
    operation = await service.operations.find_one(
        {"_id": operation_id, "state": "complete"},
        {"dataset_published": 1, "record.dataset.key": 1},
    )
    if operation is None:
        return False
    if operation.get("dataset_published"):
        return True
    head = await service.slots.find_one({"_id": operation["record"]["dataset"]["key"]})
    return bool(
        head
        and head.get("published")
        and head.get("current", {}).get("operation_id") == operation_id
    )


async def load_accepted_extraction(
    service: AcceptanceService,
    scope: ThreadScope,
    reference: AcceptedExtractionRef,
) -> AcceptedExtraction:
    if (
        reference.project_id != scope.project_id
        or reference.source.project_id != scope.project_id
    ):
        raise ResourceNotFound("Accepted extraction not found in this project.")
    operation = await service.operations.find_one(
        {
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
            "state": "complete",
            "scope.task": "extraction",
            "scope.branch": reference.branch,
            "scope.document": reference.source.model_dump(mode="json"),
            "scope.snapshot_sha256": reference.release_sha256,
            "result.accepted_revision": reference.accepted_revision,
        }
    )
    if operation is None:
        raise ResourceNotFound("Exact accepted extraction revision not found.")
    record = operation["record"]
    if record.get("record_sha256") != json_sha256(
        {key: value for key, value in record.items() if key != "record_sha256"}
    ):
        raise IntegrityViolation(
            "Accepted extraction bytes differ from their frozen identity."
        )
    if not await extraction_visible(service, record):
        raise ResourceNotFound(
            "Accepted extraction is not visible in the checked dataset."
        )
    await check_extraction_sources(service, operation, scope)
    from ..extraction_releases import ExtractionReleases

    release = await ExtractionReleases(service.database).get(
        scope, reference.release_sha256, branch=reference.branch
    )
    with stored_data_errors():
        contract = _CONTRACT.validate_json(json.dumps(record["dataset"]["contract"]))
        provenance = TypeAdapter(RdfInput).validate_json(
            json.dumps(record["rdf_provenance"])
        )
    abox = RdfInput(
        "accepted-record.ttl",
        record["content"]["abox"].encode(),
        utf8_sha256(record["content"]["abox"]),
    )
    verify_file(abox)
    verify_file(provenance)
    with stored_data_errors():
        checked = TypeAdapter(DatasetCheckReport).validate_json(
            json.dumps(record["dataset"]["report"])
        )
    expected_report, _hashes = report_identity(contract, checked.tool_versions)
    dataset = record["dataset"]
    if (
        checked.blocking
        or checked.report_sha256 != expected_report
        or checked.report_sha256 != dataset["report_sha256"]
        or dataset["check_sha256"]
        != json_sha256((dataset["dataset_sha256"], checked.report_sha256))
    ):
        raise IntegrityViolation(
            "Accepted extraction differs from its frozen prospective dataset check."
        )
    return AcceptedExtraction(
        release,
        reference.source,
        reference.accepted_revision,
        datetime.fromisoformat(record["accepted_at"]),
        operation["_id"],
        abox,
        provenance,
        record["dataset"]["manifest_sha256"],
        record["dataset"]["check_sha256"],
        str(record["dataset"]["revision"]),
        contract,
    )
