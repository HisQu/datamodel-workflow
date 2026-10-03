"""Mock native backend contract; no real store, client CAS, or provider calls."""

import json
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pymongo.errors import DuplicateKeyError
from pydantic import TypeAdapter

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.release import (
    AcceptedExtraction,
    AcceptedExtractionRef,
)
from datamodel_workflow.export.models import ExportCommand, PromotionReceipt
from datamodel_workflow.export.promotion import PromotionSnapshot
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.export_journal import ExportRepository
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetSnapshot,
    dataset_manifest_sha256,
)
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport,
    ExpectedAnswer,
)
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from tests.support.extraction import extraction_source, rdf_input
from tests.support.extraction_release import release_fixture, extraction_proposal


def record():
    release = release_fixture(reviewed=True)
    contract = release.candidate.contract
    cq = replace(
        contract.cqs[0],
        scope="corpus",
        expected=ExpectedAnswer("corpus-review", ask=True),
    )
    content = json.dumps(
        {"schema_version": 1, "module_id": "core", "cqs": [asdict(cq)]}
    ).encode()
    old = contract.cq_catalogues["core"]
    from datamodel_workflow.datamodel.validation.models import ContentInput
    from datamodel_workflow.datamodel.validation.identity import digest
    from datamodel_workflow.datamodel.snapshots.models import git_blob_sha

    catalogue = ContentInput(old.path, content, digest(content))
    manifest = json.loads(contract.manifest_json)
    for module in manifest["modules"]:
        for artifact in module["artifacts"]:
            if artifact["role"] == "cqs":
                artifact["source"]["sha256"] = catalogue.sha256
                artifact["source"]["blob_sha"] = git_blob_sha(content)
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest))
    contract = replace(
        contract,
        cqs=(cq,),
        cq_catalogues={"core": catalogue},
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
        policy=replace(contract.policy, scope="corpus", require_reviewed=True),
        current_sample_expectations={"people": cq.expected},
    )
    source = extraction_source()
    abox = rdf_input("accepted.ttl", extraction_proposal(source)["abox"].encode())
    return AcceptedExtraction(
        release,
        source.document,
        1,
        datetime(2026, 9, 30, tzinfo=UTC),
        "accepted-op",
        abox,
        rdf_input("provenance.nt", b""),
        "4" * 64,
        "5" * 64,
        "internal-r1",
        contract,
    )


def command(accepted, operation="export-op"):
    return ExportCommand(
        project_id="test",
        owner_id="alice",
        operation_id=operation,
        destination_id="native-store",
        mode="live_promotion",
        expected_target_revision="target-r1",
        selection=AcceptedExtractionRef(
            project_id="test",
            branch="main",
            source=accepted.source,
            accepted_revision=1,
            release_sha256=accepted.release.release_sha256,
        ),
    )


def journal():
    rows = {}
    collection = MagicMock()

    async def insert(row):
        if row["_id"] in rows:
            raise DuplicateKeyError("duplicate")
        rows[row["_id"]] = deepcopy(row)

    async def find(selector):
        row = rows.get(selector["_id"])
        return (
            deepcopy(row)
            if row and all(row.get(k) == v for k, v in selector.items())
            else None
        )

    async def update(selector, change):
        row = rows.get(selector["_id"])
        if not row:
            return SimpleNamespace(matched_count=0)
        for key, value in selector.items():
            if key == "progress.completed_graphs":
                if len(row["progress"]["completed_graphs"]) != value["$size"]:
                    return SimpleNamespace(matched_count=0)
            elif row.get(key) != value:
                return SimpleNamespace(matched_count=0)
        for key, value in change.get("$addToSet", {}).items():
            target = row["progress"][key.removeprefix("progress.")]
            if value not in target:
                target.append(value)
        for key, value in change.get("$set", {}).items():
            if key.startswith("progress."):
                row["progress"][key.removeprefix("progress.")] = value
            else:
                row[key] = value
        return SimpleNamespace(matched_count=1)

    collection.insert_one = AsyncMock(side_effect=insert)
    collection.find_one = AsyncMock(side_effect=find)
    collection.update_one = AsyncMock(side_effect=update)
    return ExportRepository({"export_operations": collection}), rows


class Native:
    conditional_atomic_promotion = True
    build_id = "mock-native-v1"

    def __init__(self):
        self.revision = "target-r1"
        self.snapshots = {}
        self.receipts = {}
        self.requests = []
        self.lost = False
        self.mutation = None
        self.preparation_mutation = None

    async def prepare(self, identity):
        key = identity.operation_id
        if key in self.snapshots:
            reply = self.snapshots[key]
            if reply.identity != identity:
                raise InvalidRequest(
                    "operation input changed", code="export.operation.input_conflict"
                )
            return reply
        reply = PromotionSnapshot(
            identity,
            DatasetSnapshot(self.revision, dataset_manifest_sha256(()), ()),
            True,
        )
        if self.preparation_mutation:
            reply = self.preparation_mutation(reply)
        self.snapshots[key] = reply
        return reply

    async def promote(self, request):
        # This mocked backend owns the atomic contract; there is no production CAS implementation.
        key = request.identity.operation_id
        self.requests.append(request)
        if key in self.receipts:
            receipt = self.receipts[key]
            if receipt.request_sha256 != request.request_sha256:
                raise InvalidRequest(
                    "operation request changed", code="export.operation.input_conflict"
                )
            return receipt
        if self.revision != request.identity.expected_revision:
            raise InvalidRequest(
                "target changed", code="export.promotion.revision_conflict"
            )
        self.revision = "target-r2"
        receipt = PromotionReceipt(
            identity=request.identity,
            request_sha256=request.request_sha256,
            target_manifest_sha256=request.target.manifest_sha256,
            dataset_sha256=request.checked.composition.dataset_sha256,
            check_sha256=request.checked.check_sha256,
            export_manifest_sha256=request.package.manifest_sha256,
            promoted_revision=self.revision,
            complete=True,
        )
        if self.mutation:
            receipt = self.mutation(receipt)
        self.receipts[key] = receipt
        if self.lost:
            self.lost = False
            raise TimeoutError("lost successful native response")
        return receipt


class Sink:
    configuration_sha256 = "6" * 64

    def __init__(self, native):
        self.promotion = native

    def close(self):
        pass

    async def replace(self, graph):
        pytest.fail("native promotion must never use client graph writes")

    async def check_cq(self, *args):
        pytest.fail(
            "shared checker checks the exact frozen target before native promotion"
        )


def service(accepted, native):
    repository, rows = journal()

    async def load(scope, selection):
        assert scope.owner_id == "alice" and scope.project_id == "test"
        assert selection == command(accepted).selection
        return accepted

    result = ExportService(
        repository,
        load_accepted=load,
        destination=lambda _id, _scope: Sink(native),
        bounded_executor=run_bounded,
    )
    return result, rows


@pytest.mark.asyncio
async def test_native_promotion_preserves_exact_report_and_reconciles_lost_success():
    accepted, native = record(), Native()
    export, rows = service(accepted, native)
    native.lost = True
    with pytest.raises(TimeoutError):
        await export.export(command(accepted))
    assert (
        native.revision == "target-r2"
        and rows["export-op"]["progress"]["state"] == "pending"
    )
    progress = await export.retry(
        "export-op", ThreadScope(project_id="test", owner_id="alice")
    )
    assert progress.state == "complete" and progress.promotion.complete
    assert native.requests[0] == native.requests[1]
    report = TypeAdapter(DatasetCheckReport).validate_python(
        rows["export-op"]["promotion_check_report"]
    )
    assert not report.blocking and report.cqs[0].comparison.status == "passed"
    assert report.report_sha256 == native.requests[-1].checked.report.report_sha256
    assert progress.promotion.check_sha256 == native.requests[-1].checked.check_sha256


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    [
        "identity",
        "request_sha256",
        "target_manifest_sha256",
        "dataset_sha256",
        "check_sha256",
        "export_manifest_sha256",
        "complete",
        "promoted_revision",
    ],
)
async def test_incomplete_or_substituted_native_reply_never_confirms_export(field):
    accepted, native = record(), Native()
    export, rows = service(accepted, native)

    def corrupt(receipt):
        value = False if field == "complete" else "0" * 64
        if field == "identity":
            value = receipt.identity.model_copy(
                update={"store_build_id": "different-build"}
            )
        if field == "promoted_revision":
            value = receipt.identity.expected_revision
        return receipt.model_copy(update={field: value})

    native.mutation = corrupt
    with pytest.raises(IntegrityViolation):
        await export.export(command(accepted))
    assert rows["export-op"]["progress"]["completed_graphs"] == []
    assert "promotion_check_report" not in rows["export-op"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        "unsupported",
        "missing_revision",
        "snapshot_identity",
        "snapshot_incomplete",
        "stale",
        "invalid_target",
        "missing_outcome",
    ],
)
async def test_unsupported_stale_or_unchecked_target_cannot_promote(failure):
    accepted, native = record(), Native()
    cmd = command(accepted)
    if failure == "unsupported":
        native.conditional_atomic_promotion = False
    elif failure == "missing_revision":
        cmd = cmd.model_copy(update={"expected_target_revision": None})
    elif failure == "snapshot_identity":
        native.preparation_mutation = lambda r: replace(
            r, identity=r.identity.model_copy(update={"owner_id": "mallory"})
        )
    elif failure == "snapshot_incomplete":
        native.preparation_mutation = lambda r: replace(r, complete=False)
    elif failure == "stale":
        original = native.prepare

        async def mutate(identity):
            reply = await original(identity)
            native.revision = "target-changed"
            return reply

        native.prepare = mutate
    elif failure == "invalid_target":
        accepted = replace(
            accepted,
            abox=rdf_input(
                "bad.ttl",
                b'<https://example.test/a> <https://example.test/notDeclared> "value" .',
            ),
        )
    elif failure == "missing_outcome":
        accepted = replace(
            accepted,
            validation_contract=replace(
                accepted.validation_contract, current_sample_expectations={}
            ),
        )
    export, rows = service(accepted, native)
    with pytest.raises((InvalidRequest, IntegrityViolation)):
        await export.export(cmd)
    assert not rows or rows["export-op"]["progress"]["state"] == "pending"
    assert not native.receipts


@pytest.mark.asyncio
async def test_midcheck_permission_or_source_revocation_stops_native_write():
    accepted, native = record(), Native()
    export, rows = service(accepted, native)
    authority = True

    async def authorize(scope):
        if not authority:
            raise InvalidRequest("permission revoked", code="permission.denied")

    original = native.prepare

    async def revoke(identity):
        nonlocal authority
        reply = await original(identity)
        authority = False
        return reply

    native.prepare = revoke
    export.authorize_write = authorize
    with pytest.raises(InvalidRequest):
        await export.export(command(accepted))
    assert not native.requests and rows["export-op"]["progress"]["state"] == "pending"


@pytest.mark.asyncio
async def test_live_mode_never_falls_back_to_graph_store_writes():
    accepted, native = record(), Native()
    export, _rows = service(accepted, native)
    sink = Sink(native)
    del sink.promotion
    export.destination = lambda _id, _scope: sink
    with pytest.raises(InvalidRequest) as failure:
        await export.export(command(accepted))
    assert failure.value.code == "export.mode.live_promotion_unavailable"
    assert not native.requests
