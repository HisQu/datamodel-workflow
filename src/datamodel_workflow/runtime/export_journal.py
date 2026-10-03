"""Owner-scoped Mongo export journal; accepted records remain the authority."""

import json
from datetime import UTC, datetime
from typing import Any

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)
from datamodel_workflow.core.scopes import ThreadScope
from ..export.models import (
    ExportCommand,
    ExportPackage,
    ExportProgress,
    PromotionReceipt,
)


class ExportRepository:
    def __init__(self, database: Any) -> None:
        self.attempts: Any = database["export_operations"]

    async def ensure_indexes(self) -> None:
        await self.attempts.create_index(
            [("project_id", 1), ("owner_id", 1), ("created_at", 1)]
        )

    async def prepare(
        self,
        command: ExportCommand,
        package: ExportPackage,
        *,
        destination_sha256: str,
    ) -> ExportProgress:
        fingerprint = json_sha256((command.model_dump(mode="json"), destination_sha256))
        row = {
            "_id": command.operation_id,
            "project_id": command.project_id,
            "owner_id": command.owner_id,
            "command": command.model_dump(mode="json"),
            "fingerprint": fingerprint,
            "manifest_sha256": package.manifest_sha256,
            "manifest": package.manifest.decode("utf-8"),
            "created_at": datetime.now(UTC),
            "progress": ExportProgress(
                operation_id=command.operation_id,
                destination_id=command.destination_id,
                manifest_sha256=package.manifest_sha256,
                state="pending",
                destination_sha256=destination_sha256,
                completed_graphs=(),
                graph_count=len(package.graphs),
            ).model_dump(mode="json"),
        }
        try:
            await self.attempts.insert_one(row)
        except DuplicateKeyError:
            existing = await self.attempts.find_one({"_id": command.operation_id})
            if (
                existing is None
                or existing.get("fingerprint") != fingerprint
                or existing.get("manifest_sha256") != package.manifest_sha256
            ):
                raise InvalidRequest(
                    "export operation ID was already used for different inputs",
                    code="export.operation.input_conflict",
                ) from None
            row = existing
        with stored_data_errors():
            return ExportProgress.model_validate_json(json.dumps(row["progress"]))

    def _scope(self, operation_id: str, scope: ThreadScope) -> dict[str, str]:
        return {
            "_id": operation_id,
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }

    async def command(self, operation_id: str, scope: ThreadScope) -> ExportCommand:
        row = await self.attempts.find_one(self._scope(operation_id, scope))
        if row is None:
            raise ResourceNotFound("export operation not found in owner/project scope")
        with stored_data_errors():
            return ExportCommand.model_validate_json(json.dumps(row["command"]))

    async def progress(self, operation_id: str, scope: ThreadScope) -> ExportProgress:
        row = await self.attempts.find_one(self._scope(operation_id, scope))
        if row is None:
            raise ResourceNotFound("export operation not found in owner/project scope")
        with stored_data_errors():
            return ExportProgress.model_validate_json(json.dumps(row["progress"]))

    async def graph_completed(
        self, operation_id: str, scope: ThreadScope, graph_iri: str
    ) -> None:
        result = await self.attempts.update_one(
            self._scope(operation_id, scope),
            {"$addToSet": {"progress.completed_graphs": graph_iri}},
        )
        if result.matched_count != 1:
            raise ResourceNotFound("export operation not found in owner/project scope")

    async def complete(
        self,
        operation_id: str,
        scope: ThreadScope,
        *,
        graph_count: int,
        cq_results: tuple[dict[str, object], ...],
    ) -> ExportProgress:
        result = await self.attempts.update_one(
            {
                **self._scope(operation_id, scope),
                "progress.completed_graphs": {"$size": graph_count},
            },
            {
                "$set": {
                    "progress.state": "complete",
                    "progress.cq_results": list(cq_results),
                    "completed_at": datetime.now(UTC),
                }
            },
        )
        if result.matched_count != 1:
            raise IntegrityViolation(
                "export cannot complete before every graph replacement"
            )
        return await self.progress(operation_id, scope)

    async def record_cqs(
        self,
        operation_id: str,
        scope: ThreadScope,
        results: tuple[dict[str, object], ...],
    ) -> None:
        result = await self.attempts.update_one(
            self._scope(operation_id, scope),
            {"$set": {"progress.cq_results": list(results)}},
        )
        if result.matched_count != 1:
            raise ResourceNotFound("export operation not found in owner/project scope")

    async def record_promotion(
        self,
        operation_id: str,
        scope: ThreadScope,
        receipt: PromotionReceipt,
        report_json: str,
    ) -> None:
        result = await self.attempts.update_one(
            self._scope(operation_id, scope),
            {
                "$set": {
                    "progress.promotion": receipt.model_dump(mode="json"),
                    "promotion_check_report": json.loads(report_json),
                }
            },
        )
        if result.matched_count != 1:
            raise ResourceNotFound("export operation not found in owner/project scope")
