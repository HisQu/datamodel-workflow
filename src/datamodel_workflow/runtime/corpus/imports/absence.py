"""Audited decisions about rows absent from one sealed installed-source scan."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound

from typing import Any, cast

from pymongo.errors import DuplicateKeyError, PyMongoError

from .review import ImportReviewer
from ....corpus.imports.commands import AbsenceDecisionCommand
from ....corpus.models import CorpusScope, SourceConflict, valid_request_id
from ..repository import CorpusRepository
from ....corpus.revision_encoding import corpus_identity_sha256, corpus_timestamp

Row = dict[str, Any]


class AbsenceDecisions:
    """Interpret one missing member without altering observed pages or source text."""

    def __init__(self, corpus: CorpusRepository, reviewer: ImportReviewer) -> None:
        self.corpus = corpus
        self.reviewer = reviewer
        self.manifests: Any = reviewer.manifests
        self.receipts: Any = reviewer.receipts
        self.sources: Any = reviewer.sources
        self.events: Any = corpus.heads.database["corpus_import_decisions"]

    @staticmethod
    def _receipt(event: Row) -> Row:
        decision = event["decision"]
        reviewed = decision["reviewed_document"]
        return {
            "decision": decision,
            "preview_sha256": event["preview_sha256"],
            "counts": event["counts"],
            "conflict_delta": event["conflict_delta"],
            "row": {
                "document_id": decision["document_id"],
                "revision": event["member_revision"],
                "current_revision": reviewed["revision"] if reviewed else None,
                "status": "kept_absent"
                if decision["action"] == "keep"
                else "excluded_absent",
                "row_locator": event["row_locator"],
                "absence_decision": decision,
            },
        }

    async def decide(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        decision: AbsenceDecisionCommand,
    ) -> Row:
        operation_id, document_id = decision.operation_id, decision.document_id
        action, reason = decision.action, decision.reason
        expected_preview_sha256 = decision.expected_preview_sha256
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        valid_request_id(
            reason, "decision reason", code="corpus.absence.reason", maximum=2000
        )
        if action not in {"keep", "exclude"}:
            raise InvalidRequest(
                "absence action must be keep or exclude", code="corpus.absence.action"
            )
        manifest = await self.reviewer.manifest(scope, owner_id, import_id)
        if (
            manifest.get("kind") != "generation"
            or "scan_config_sha256" not in manifest
            or manifest["source"]["kind"] != "installed_mongo"
        ):
            raise InvalidRequest(
                "absence decisions require a sealed installed-source scan",
                code="corpus.absence.scan_required",
            )
        event_id = corpus_identity_sha256((import_id, "absence_decision", operation_id))
        fingerprint = corpus_identity_sha256(
            (document_id, action, reason, expected_preview_sha256)
        )

        def replay(event: Row) -> Row:
            if (
                event.get("fingerprint") != fingerprint
                or event.get("project_id") != scope.project_id
                or event.get("corpus_id") != scope.corpus_id
                or event.get("owner_id") != owner_id
                or event.get("generation_id") != import_id
            ):
                raise InvalidRequest(
                    "absence operation ID reused with different decision",
                    code="corpus.absence.operation_reuse",
                )
            return self._receipt(event)

        existing = await self.events.find_one({"_id": event_id})
        if existing is not None:
            return replay(existing)
        reviewed_version, current = await self.corpus.current_many_with_version(
            scope,
            (document_id,),
        )
        reviewed = current.get(document_id)
        reviewed_document = reviewed.document.model_dump() if reviewed else None
        decided_at = corpus_timestamp().isoformat()

        async def commit(session: Any) -> Row:
            prior_event = await self.events.find_one({"_id": event_id}, session=session)
            if prior_event is not None:
                return replay(prior_event)
            fresh, active = await self._fenced_manifest(
                scope,
                owner_id,
                import_id,
                expected_preview_sha256,
                reviewed_version,
                session,
            )
            member = await self.corpus.generations.members.find_one(
                {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    "source_key": fresh["source_key"],
                    "generation_id": import_id,
                    "document_id": document_id,
                    "unverified_absence": True,
                },
                session=session,
            )
            if member is None:
                raise ResourceNotFound("unverified absent row not found in scan")
            prior = member.get("absence_decision")
            old_action = prior["action"] if prior else None
            revision = fresh.get("decision_revision", 0) + 1
            decision = {
                "document_id": document_id,
                "action": action,
                "actor_id": owner_id,
                "reason": reason,
                "decided_at": decided_at,
                "operation_id": operation_id,
                "decision_revision": revision,
                "reviewed_document": reviewed_document,
            }
            digest = corpus_identity_sha256((fresh.get("decision_digest"), decision))
            counts = {
                "unresolved_removal": fresh["unresolved_removals"]
                - (old_action is None),
                "kept_absent": fresh.get("kept_absent", 0)
                + (action == "keep")
                - (old_action == "keep"),
                "excluded_absent": fresh.get("excluded_absent", 0)
                + (action == "exclude")
                - (old_action == "exclude"),
            }
            next_preview = self.reviewer.generation_preview_sha256(
                {**fresh, "decision_digest": digest},
                active,
                reviewed_version,
            )
            event = {
                "_id": event_id,
                **self.reviewer.identity(scope, owner_id),
                "generation_id": import_id,
                "fingerprint": fingerprint,
                "decision": decision,
                "member_revision": member["revision"],
                "row_locator": member["row_locator"],
                "prior_digest": fresh.get("decision_digest"),
                "decision_digest": digest,
                "preview_sha256": next_preview,
                "counts": counts,
                "conflict_delta": (
                    -1
                    if prior and prior.get("reviewed_document") != reviewed_document
                    else 0
                ),
            }
            await self._write(fresh, member, event, session)
            return self._receipt(event)

        try:
            return cast(Row, await self.corpus.visibility.transaction(commit))
        except (DuplicateKeyError, PyMongoError, TimeoutError):
            event = await self.events.find_one({"_id": event_id})
            if event is not None:
                return replay(event)
            raise

    async def _fenced_manifest(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        expected_preview_sha256: str,
        reviewed_version: int,
        session: Any,
    ) -> tuple[Row, str | None]:
        fresh = await self.manifests.find_one(
            {
                "_id": import_id,
                **self.reviewer.identity(scope, owner_id),
                "kind": "generation",
            },
            session=session,
        )
        if fresh is None or fresh.get("activated_at"):
            raise SourceConflict("scan generation is already activated", None)
        if await self.receipts.find_one({"_id": import_id}, session=session):
            raise SourceConflict("scan generation is already activated", None)
        source_state = await self.sources.find_one(
            {
                "_id": fresh["source_key"],
            },
            session=session,
        )
        active = source_state["active_manifest_id"] if source_state else None
        version = await self.corpus.visibility.version(scope, session=session)
        if (
            version != reviewed_version
            or active != fresh["expected_source_manifest_id"]
            or self.reviewer.generation_preview_sha256(
                fresh,
                active,
                version,
            )
            != expected_preview_sha256
        ):
            raise SourceConflict("import preview is stale; review again", None)
        return fresh, active

    async def _write(
        self, manifest: Row, member: Row, event: Row, session: Any
    ) -> None:
        await self.events.insert_one(event, session=session)
        decision = event["decision"]
        member_filter: Row = {"_id": member["_id"]}
        prior = member.get("absence_decision")
        if prior is None:
            member_filter["absence_decision"] = {"$exists": False}
        else:
            member_filter["absence_decision.decision_revision"] = prior[
                "decision_revision"
            ]
        changed_member = await self.corpus.generations.members.update_one(
            member_filter,
            {
                "$set": {
                    "absence_decision": decision,
                    "disposition": "present"
                    if decision["action"] == "keep"
                    else "removed",
                }
            },
            session=session,
        )
        if changed_member.modified_count != 1:
            raise SourceConflict("absence decision changed; review again", None)
        manifest_filter: Row = {
            "_id": manifest["_id"],
            **{
                field: manifest[field]
                for field in ("project_id", "corpus_id", "owner_id")
            },
            "activated_at": {"$exists": False},
        }
        revision = decision["decision_revision"]
        manifest_filter["decision_revision"] = (
            {"$exists": False} if revision == 1 else revision - 1
        )
        changed_manifest = await self.manifests.update_one(
            manifest_filter,
            {
                "$set": {
                    "decision_revision": revision,
                    "decision_digest": event["decision_digest"],
                    "unresolved_removals": event["counts"]["unresolved_removal"],
                    "kept_absent": event["counts"]["kept_absent"],
                    "excluded_absent": event["counts"]["excluded_absent"],
                }
            },
            session=session,
        )
        if changed_manifest.modified_count != 1:
            raise SourceConflict("absence decision changed; review again", None)
