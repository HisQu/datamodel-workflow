"""Canonical thread filters and private, deterministic pagination identities."""

import base64
from typing import Literal

from pydantic import Field, ValidationError, TypeAdapter, field_validator
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.projects.user_preferences import UserWorkspacePreferencesPolicy
from datamodel_workflow.threads.pipeline import RecipeThread

ThreadSort = Literal["date", "name", "manual"]
ThreadStatusFilter = Literal[
    "needs_attention",
    "needs_input",
    "needs_review",
    "queued",
    "running",
    "failed",
    "completed",
    "accepted",
    "rejected",
    "changes_requested",
    "cancelled",
    "draft",
    "invalid",
    "paused",
    "complete",
    "discarded",
]


def parse_thread_status(value: object) -> ThreadStatusFilter | None:
    if value is None:
        return None
    try:
        selected: ThreadStatusFilter = TypeAdapter(ThreadStatusFilter).validate_python(
            value
        )
        return selected
    except ValidationError:
        raise InvalidRequest(
            "Select a supported thread status", code="thread.query_status"
        ) from None


def selected_thread_statuses(
    status: ThreadStatusFilter | None,
) -> tuple[ThreadStatusFilter, ...]:
    """Expand inbox groups into the same public statuses used by individual filters."""
    if status is None:
        return ()
    return ("needs_review", "needs_input") if status == "needs_attention" else (status,)


def thread_name(thread: RecipeThread) -> str:
    if not thread.items:
        return thread.recipe_id
    body = thread.items[0].body.model_dump(mode="json")
    context = body.get("context")
    initial = (
        body.get("intent")
        or (context.get("intent") if isinstance(context, dict) else None)
        or body.get("reason")
        or thread.recipe_id
    )
    return str(initial).split("\n", 1)[0]


class ThreadListQuery(FrozenModel):
    branch: str | None = None
    recipe_id: str | None = None
    result_type: str | None = None
    document_id: str | None = None
    status: ThreadStatusFilter | None = None
    search: str | None = None
    sort: ThreadSort = "date"
    manual_order: tuple[str, ...] = ()
    limit: int = Field(default=50, ge=1)

    @field_validator("status", mode="before")
    @classmethod
    def known_status(cls, value: object) -> ThreadStatusFilter | None:
        return parse_thread_status(value)

    def identity(self, scope: ThreadScope) -> str:
        return json_sha256(
            {
                **scope.model_dump(mode="json"),
                **self.model_dump(mode="json", exclude={"limit"}),
            }
        )

    def require_bounds(self, policy: UserWorkspacePreferencesPolicy) -> None:
        if (
            self.limit > policy.max_page_size
            or len(self.manual_order) > policy.max_thread_references
        ):
            raise InvalidRequest(
                "Thread query exceeds the installed limit", code="thread.query_limit"
            )
        if self.search is not None and len(self.search) > policy.max_search_characters:
            raise InvalidRequest("Thread search is too long", code="thread.query_limit")
        values = (
            self.branch,
            self.recipe_id,
            self.result_type,
            self.document_id,
            self.status,
        )
        if any(
            value is not None and len(value) > policy.max_reference_characters
            for value in values
        ):
            raise InvalidRequest(
                "Thread selection is too long", code="thread.query_limit"
            )


class ThreadPageCursor(FrozenModel):
    query_sha256: str
    thread_id: str
    name: str
    updated_at: str
    manual_rank: int

    def encode(self) -> str:
        return (
            base64.urlsafe_b64encode(self.model_dump_json().encode())
            .decode()
            .rstrip("=")
        )

    @classmethod
    def decode(
        cls, value: str, query: ThreadListQuery, scope: ThreadScope
    ) -> "ThreadPageCursor":
        try:
            cursor = cls.model_validate_json(
                base64.b64decode(
                    value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
                )
            )
        except (ValueError, ValidationError):
            raise InvalidRequest(
                "Thread cursor is invalid", code="thread.cursor_invalid"
            ) from None
        if cursor.query_sha256 != query.identity(scope):
            raise InvalidRequest(
                "Thread cursor belongs to another selection",
                code="thread.cursor_selection",
            )
        return cursor


class ThreadInboxEntry(FrozenModel):
    thread: RecipeThread
    name: str
    result_types: tuple[str, ...]
    read_revision: int = Field(ge=0)
    unread: bool


class ThreadInboxPage(FrozenModel):
    entries: tuple[ThreadInboxEntry, ...]
    next_cursor: str | None = None
