"""Recoverable linked-thread creation shared by modelling continuations and exceptions."""

from __future__ import annotations

from .repository import AuditItem

from datamodel_workflow.core.errors import IntegrityViolation

from .context_models import CarryContext
from .item_bodies import CarryForwardBody

from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from .records import ContinuationPointer, ThreadItemRecord, ThreadRecord
from .repository import ThreadRevisionConflict
from .repository import ThreadConflict
from .service import ThreadService


def _carry_context(
    target: ThreadRecord, carried: ThreadItemRecord | None
) -> CarryContext:
    """Read recorded carry context, or its reserved pre-completion value."""
    if carried is not None and carried.type != "carry_forward":
        raise IntegrityViolation("linked thread carry item has an unexpected type")
    saved = carried.body.context if carried is not None else target.continuation_pending
    if saved is None:
        raise ThreadConflict("linked thread audit is incomplete", target)
    return saved


async def fork_thread(
    service: ThreadService,
    source: ThreadRecord,
    scope: ThreadScope,
    *,
    source_revision: int,
    new_thread_id: str,
    request: ThreadCreate | None,
    context: CarryContext | None,
    exception_identity: dict[str, object] | None = None,
) -> ThreadRecord:
    """Create a dormant target, reserve its link item, then expose it for input."""
    repository = service.repository
    carry_id = f"{new_thread_id}:carry"
    origin = {"thread_id": source.thread_id, "revision": source_revision}

    async def existing_context() -> tuple[
        ThreadRecord | None, CarryContext | None, bool
    ]:
        if (
            await repository.threads.find_one(repository._scope(new_thread_id, scope))
            is None
        ):
            return None, None, False
        await repository.recover_item(new_thread_id, scope)
        target = await repository.get(new_thread_id, scope)
        if target.continuation_source != ContinuationPointer(
            thread_id=source.thread_id, revision=source_revision
        ):
            raise ThreadConflict("new thread ID belongs to another source", target)
        carried = await repository.item_for(target, carry_id)
        saved = _carry_context(target, carried)
        if exception_identity is not None and any(
            saved.extraction_exception is None
            or saved.extraction_exception.model_dump(mode="json").get(key) != value
            for key, value in exception_identity.items()
        ):
            raise ThreadConflict("new thread ID belongs to another exception", target)
        return target, saved, carried is not None

    async def completed(target: ThreadRecord) -> ThreadRecord:
        if target.continuation_pending is not None:
            await repository.threads.update_one(
                repository._scope(new_thread_id, scope),
                {"$unset": {"continuation_pending": ""}},
            )
        return await repository.get(new_thread_id, scope)

    target, saved, carried = await existing_context()
    if carried:
        assert target is not None
        return await completed(target)
    if target is None:
        if source.revision != source_revision:
            raise ThreadRevisionConflict("stale thread revision", source)
        if source.status in {"queued", "running"}:
            raise ThreadConflict("finish the current attempt before continuing", source)
        if request is None or context is None:
            raise IntegrityViolation("linked thread context is missing")
        await repository.create(
            request,
            continuation=(source.thread_id, source_revision, context),
        )
        # Another request may have won insertion. Validate its exact saved identity.
        target, saved, carried = await existing_context()
        assert target is not None
        if carried:
            return await completed(target)
    assert target is not None and saved is not None
    try:
        await repository.record_item(
            new_thread_id,
            scope,
            item=AuditItem(
                item_id=carry_id,
                kind="carry_forward",
                body=CarryForwardBody(
                    source_thread_id=source.thread_id,
                    source_revision=source_revision,
                    context=saved,
                ).model_dump(mode="json"),
            ),
            expected_revision=target.revision,
            changes={"status": "needs_input"},
            required={"status": "queued", "continuation_source": origin},
        )
    except ThreadConflict:
        # A concurrent identical request can reserve the same item first.
        target, _, carried = await existing_context()
        if not carried:
            raise
    assert target is not None
    return await completed(target)
