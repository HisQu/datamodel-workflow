"""What the API answers about a change set and its review, as far as seeding reads it."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ApiRead(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class KeyedCommit(ApiRead):
    """A change set's last write with a retry key, who gave it, and the head that write left."""

    client_key: str
    head: str
    author: str | None = None
    """The account that gave the key; `None` on a write kept before the author was."""


class _HistoryEntryRead(ApiRead):
    event: str


class ChangeSetSummary(ApiRead):
    change_set_id: str
    title: str
    state: str
    last_keyed_commit: KeyedCommit | None = None
    history: tuple[_HistoryEntryRead, ...] = ()

    @property
    def events(self) -> tuple[str, ...]:
        """Its state transitions so far, in order."""
        return tuple(entry.event for entry in self.history)


class ItemChange(ApiRead):
    kind: str
    item_id: str
    new: str | None


class ChangeSetHead(ApiRead):
    change_set: ChangeSetSummary
    head: str
    items: list[ItemChange]


class _OpenFindingsRead(ApiRead):
    check_run_missing: bool
    failing_check_ids: list[str]
    not_runnable_check_ids: list[str]
    conflict_check_missing: bool
    conflict_finding_count: int
    needs_acknowledgement: bool


class _ReviewSummaryRead(ApiRead):
    caller_can_merge: bool


class ReviewState(ApiRead):
    review: ChangeSetHead
    summary: _ReviewSummaryRead
    open_findings: _OpenFindingsRead
