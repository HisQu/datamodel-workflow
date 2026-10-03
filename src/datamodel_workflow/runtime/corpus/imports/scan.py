"""Durable one-page steps for an observed installed-Mongo source scan."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

from datetime import datetime, timedelta
from typing import Any, cast
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ....corpus.imports.capture import capture_installed_mongo_page
from ....corpus.imports.config import MongoConnection
from ....corpus.imports.readers import MongoReadError, MongoReader
from ....corpus.imports.ports import ScanBlocked, ScanSelectionReader
from .service import ImportService
from ....corpus.models import (
    CorpusScope,
    SourceConflict,
    utc_timestamp,
    valid_request_id,
)
from ....corpus.revision_encoding import (
    corpus_identity_sha256,
    corpus_timestamp,
    import_source_key,
    import_operation_key,
)
from ....corpus.service import CorpusService
from ....runtime.corpus.repository import CorpusRepository

Row = dict[str, Any]


class ScanService:
    """Own cursor claims; pages and revisions remain in the existing import store."""

    def __init__(
        self,
        imports: ImportService,
        *,
        connections: tuple[MongoConnection, ...],
        reader: MongoReader,
        selection_reader: ScanSelectionReader | None = None,
    ) -> None:
        self.imports = imports
        self.connections = {
            connection.source_id: connection for connection in connections
        }
        self.reader = reader
        self.selection_reader = selection_reader

    @staticmethod
    def _selection_sha256(connection: MongoConnection) -> str:
        return corpus_identity_sha256(
            (connection.model_dump(mode="json", exclude={"label"}),)
        )

    async def _connection(self, row: Row) -> MongoConnection:
        connection_id = row["source"]["connection_id"]
        connection = (
            await self.selection_reader(
                CorpusScope(row["project_id"], row["corpus_id"]),
                row["owner_id"],
                connection_id,
            )
            if self.selection_reader is not None
            else self.connections.get(connection_id)
        )
        if (
            connection is None
            or self._selection_sha256(connection) != row["scan_config_sha256"]
        ):
            raise ScanBlocked("configuration_changed")
        return connection

    async def _page_access(self, row: Row) -> MongoConnection:
        connection = await self._connection(row)
        active = await self.imports.sources.find_one({"_id": row["source_key"]})
        if (active["active_manifest_id"] if active else None) != row[
            "expected_source_manifest_id"
        ]:
            raise ScanBlocked("source_changed")
        return connection

    @staticmethod
    def _summary(row: Row) -> Row:
        return {
            "scan_id": row["_id"],
            "project_id": row["project_id"],
            "corpus_id": row["corpus_id"],
            "owner_id": row["owner_id"],
            "operation_id": row["operation_id"],
            "created_at": utc_timestamp(row["created_at"]),
            "connection_id": row["source"]["connection_id"],
            "status": "sealed" if row["kind"] == "generation" else row["status"],
            "generation_import_id": row["_id"] if row["kind"] == "generation" else None,
            "page_count": row["page_count"],
            "next_after": row.get("after_id"),
            "terminal": row.get("terminal", False),
            "failure_kind": row.get("failure_kind"),
            "first_retrieved_at": row.get("first_retrieved_at"),
            "last_retrieved_at": row.get("last_retrieved_at"),
            "observed_scan": True,
        }

    async def _row(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        row = await self.imports.reviewer.manifest(scope, owner_id, scan_id)
        if "scan_config_sha256" not in row:
            raise ResourceNotFound("scan not found in owner/corpus scope")
        return row

    async def start(
        self,
        scope: CorpusScope,
        owner_id: str,
        operation_id: str,
        connection_id: str,
    ) -> Row:
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        connection = self.connections.get(connection_id)
        if connection is None:
            raise ResourceNotFound("installed source connection not found")
        source = {
            "kind": "installed_mongo",
            "connection_id": connection.source_id,
            "locator": f"{connection.database}.{connection.collection}",
        }
        source_key = import_source_key(scope, source)
        active = await self.imports.sources.find_one({"_id": source_key})
        identity = self.imports.reviewer.identity(scope, owner_id)
        scan_id = import_operation_key(scope, owner_id, operation_id)
        proposed = {
            "_id": scan_id,
            "kind": "scan",
            **identity,
            "operation_id": operation_id,
            "source": source,
            "source_key": source_key,
            "recipe": connection.recipe.model_dump(mode="json"),
            "recipe_sha256": corpus_identity_sha256(
                (connection.recipe.model_dump(mode="json"),)
            ),
            "scan_config_sha256": self._selection_sha256(connection),
            "expected_source_manifest_id": active["active_manifest_id"]
            if active
            else None,
            "rights": {},
            "status": "running",
            "page_count": 0,
            "after_id": None,
            "terminal": False,
            "created_at": corpus_timestamp(),
        }
        try:
            await self.imports.manifests.insert_one(proposed)
            return self._summary(proposed)
        except DuplicateKeyError:
            prior = await self._row(scope, owner_id, scan_id)
            if (
                prior["source"] != source
                or prior["scan_config_sha256"] != proposed["scan_config_sha256"]
            ):
                raise InvalidRequest(
                    "scan operation ID reused with different source selection",
                    code="corpus.scan.operation_reuse",
                ) from None
            return self._summary(prior)

    async def status(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        return self._summary(await self._row(scope, owner_id, scan_id))

    async def list_for(
        self,
        scope: CorpusScope,
        owner_id: str,
        *,
        after: str | None = None,
        limit: int = 50,
    ) -> Row:
        """Recover scan IDs after a lost start response without an unbounded list."""
        if not 1 <= limit <= 50:
            raise InvalidRequest(
                "scan list limit must be between 1 and 50",
                code="corpus.scan.page_limit",
            )
        if after is not None:
            valid_request_id(after, "scan cursor", code="corpus.scan.cursor")
        query: Row = {
            **self.imports.reviewer.identity(scope, owner_id),
            "scan_config_sha256": {"$exists": True},
        }
        if after is not None:
            query["_id"] = {"$gt": after}
        rows = (
            await self.imports.manifests.find(query)
            .sort("_id", 1)
            .limit(
                limit + 1,
            )
            .to_list(limit + 1)
        )
        return {
            "items": [self._summary(row) for row in rows[:limit]],
            "next_after": rows[limit - 1]["_id"] if len(rows) > limit else None,
        }

    async def ensure_indexes(self) -> None:
        await self.imports.ensure_indexes()
        await self.imports.manifests.create_index(
            [
                ("kind", 1),
                ("status", 1),
                ("terminal", 1),
                ("project_id", 1),
                ("corpus_id", 1),
                ("source.connection_id", 1),
                ("claim_until", 1),
                ("created_at", 1),
            ]
        )
        await self.imports.manifests.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("owner_id", 1),
                ("_id", 1),
            ]
        )

    async def resume(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        row = await self._row(scope, owner_id, scan_id)
        await self._continuation_connection(row)
        if row["kind"] != "scan" or row["status"] not in {"failed", "stopped"}:
            return self._summary(row)
        result = await self.imports.manifests.find_one_and_update(
            {
                "_id": scan_id,
                **self.imports.reviewer.identity(scope, owner_id),
                "kind": "scan",
                "status": row["status"],
                "claim_token": {"$exists": False},
            },
            {"$set": {"status": "running"}, "$unset": {"failure_kind": ""}},
            return_document=ReturnDocument.AFTER,
        )
        return self._summary(
            cast(Row, result or await self._row(scope, owner_id, scan_id))
        )

    async def _continuation_connection(self, row: Row) -> None:
        try:
            await self._connection(row)
        except ScanBlocked as error:
            if error.kind != "configuration_changed":
                raise
            raise SourceConflict(
                "installed source configuration changed", None
            ) from None

    async def stop(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        row = await self._row(scope, owner_id, scan_id)
        if row["kind"] != "scan" or row["status"] not in {"running", "failed"}:
            return self._summary(row)
        result = await self.imports.manifests.find_one_and_update(
            {
                "_id": scan_id,
                **self.imports.reviewer.identity(scope, owner_id),
                "kind": "scan",
                "status": {"$in": ["running", "failed"]},
            },
            {
                "$set": {"status": "stopped"},
                "$unset": {"claim_token": "", "claim_until": ""},
            },
            return_document=ReturnDocument.AFTER,
        )
        return self._summary(
            cast(Row, result or await self._row(scope, owner_id, scan_id))
        )

    async def claim_next(
        self,
        scope: CorpusScope,
        *,
        now: datetime,
        lease_seconds: int,
    ) -> Row | None:
        if lease_seconds <= 0:
            raise IntegrityViolation("scan lease must be positive")
        if not self.connections:
            return None
        claim_token = uuid4().hex
        row = await self.imports.manifests.find_one_and_update(
            {
                "kind": "scan",
                "status": "running",
                "terminal": False,
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source.connection_id": {"$in": list(self.connections)},
                "$or": [
                    {"claim_until": {"$exists": False}},
                    {"claim_until": {"$lte": now}},
                ],
            },
            {
                "$set": {
                    "claim_token": claim_token,
                    "claim_until": now + timedelta(seconds=lease_seconds),
                }
            },
            sort=[("created_at", 1)],
            return_document=ReturnDocument.AFTER,
        )
        return cast(Row | None, row)

    async def _fail(self, claim: Row, kind: str) -> Row:
        row = await self.imports.manifests.find_one_and_update(
            {
                "_id": claim["_id"],
                "claim_token": claim["claim_token"],
                "kind": "scan",
                "status": "running",
                "claim_until": {"$gt": corpus_timestamp()},
            },
            {
                "$set": {"status": "failed", "failure_kind": kind},
                "$unset": {"claim_token": "", "claim_until": ""},
            },
            return_document=ReturnDocument.AFTER,
        )
        if row is None:
            raise SourceConflict("scan claim changed", None)
        return self._summary(cast(Row, row))

    async def step(self, corpus: CorpusService[CorpusRepository], claim: Row) -> Row:
        """One deterministic page; a persisted ref always precedes cursor advance."""
        with stored_data_errors():
            scope = CorpusScope(claim["project_id"], claim["corpus_id"])
        if corpus.scope != scope:
            raise IntegrityViolation("scan claim belongs to a different corpus")
        row = await self._row(scope, claim["owner_id"], claim["_id"])
        if (
            row.get("claim_token") != claim.get("claim_token")
            or row["status"] != "running"
            or row["kind"] != "scan"
        ):
            raise SourceConflict("scan claim changed", None)
        try:
            connection = await self._page_access(row)
            ordinal = row["page_count"]
            observed = await self.imports.journal.observation(row, ordinal)
            page = await self._page_or_terminal(corpus, row, connection, observed)
            await self._page_access(row)
        except ScanBlocked as error:
            return await self._fail(row, error.kind)
        except MongoReadError as error:
            return await self._fail(row, error.kind)
        if page is None:
            terminal = await self.imports.journal.observation(row, ordinal)
            assert terminal is not None and "terminal_after_id" in terminal
            return await self._advance(
                row, after_id=row.get("after_id"), page_count=ordinal, terminal=terminal
            )
        terminal = None
        if page["next_after"] is None:
            await self.imports.journal.append_terminal(
                row, ordinal + 1, page["rows"][-1]["document_id"]
            )
            terminal = await self.imports.journal.observation(row, ordinal + 1)
        return await self._advance(
            row,
            after_id=page["next_after"],
            page_count=ordinal + 1,
            terminal=terminal,
            retrieved_at=page["retrieved_at"],
        )

    async def _page_or_terminal(
        self,
        corpus: CorpusService[CorpusRepository],
        row: Row,
        connection: MongoConnection,
        observed: Row | None,
    ) -> Row | None:
        ordinal = row["page_count"]
        if observed is not None and "terminal_after_id" in observed:
            if observed["terminal_after_id"] != row.get("after_id"):
                raise IntegrityViolation(
                    "terminal observation cursor differs from scan"
                )
            return None
        if observed is not None:
            page = await self.imports.reviewer.manifest(
                corpus.scope,
                row["owner_id"],
                observed["page_import_id"],
            )
            if page["fingerprint"] != observed["page_fingerprint"]:
                raise IntegrityViolation("scan page reference changed")
            return page
        with stored_data_errors():
            if row.get("after_id") is not None:
                valid_request_id(
                    row["after_id"],
                    "source page cursor",
                    code="corpus.import.page_cursor",
                )
        operation_id = corpus_identity_sha256(
            (row["_id"], ordinal, row.get("after_id"))
        )

        async def check_access() -> None:
            await self._page_access(row)

        preview = await capture_installed_mongo_page(
            corpus,
            self.imports,
            connection,
            owner_id=row["owner_id"],
            operation_id=operation_id,
            after_id=row.get("after_id"),
            reader=self.reader,
            check_access=check_access,
        )
        if preview is None:
            await self.imports.journal.append_terminal(
                row, ordinal, row.get("after_id")
            )
            return None
        page = await self.imports.reviewer.manifest(
            corpus.scope,
            row["owner_id"],
            preview["import_id"],
        )
        await self.imports.journal.append(row, ordinal, page)
        return page

    async def _advance(
        self,
        row: Row,
        *,
        after_id: str | None,
        page_count: int,
        terminal: Row | None,
        retrieved_at: datetime | None = None,
    ) -> Row:
        try:
            await self._page_access(row)
        except ScanBlocked as error:
            return await self._fail(row, error.kind)
        changes: Row = {
            "page_count": page_count,
            "after_id": after_id,
            "terminal": terminal is not None,
            "status": "terminal" if terminal else "running",
        }
        if retrieved_at is not None:
            changes["first_retrieved_at"] = row.get("first_retrieved_at", retrieved_at)
            changes["last_retrieved_at"] = retrieved_at
        if terminal is not None:
            changes["last_retrieved_at"] = terminal["observed_at"]
            changes["first_retrieved_at"] = row.get(
                "first_retrieved_at", terminal["observed_at"]
            )
        result = await self.imports.manifests.find_one_and_update(
            {
                "_id": row["_id"],
                "claim_token": row["claim_token"],
                "kind": "scan",
                "status": "running",
                "page_count": row["page_count"],
                "after_id": row.get("after_id"),
                "claim_until": {"$gt": corpus_timestamp()},
            },
            {"$set": changes, "$unset": {"claim_token": "", "claim_until": ""}},
            return_document=ReturnDocument.AFTER,
        )
        if result is None:
            raise SourceConflict("scan claim changed before cursor advance", None)
        return self._summary(cast(Row, result))

    async def seal(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        row = await self._row(scope, owner_id, scan_id)
        if row["kind"] != "generation":
            await self._continuation_connection(row)
        if row["kind"] == "scan" and (
            row["status"] != "terminal" or row.get("claim_token") is not None
        ):
            raise SourceConflict("scan has not observed a terminal source page", None)
        return await self.imports.seal_scan(scope, owner_id, scan_id)
