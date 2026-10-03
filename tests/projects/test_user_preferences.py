"""Pure workspace constraints and selection-bound cursors."""

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.projects.administration import ProjectConflict
from datamodel_workflow.projects.user_preferences import (
    UserWorkspacePreferences,
    UserWorkspacePreferencesPolicy,
    UserWorkspaceRevision,
    WorkspaceAggregate,
    WorkspaceOperation,
    WorkspacePane,
    WorkspaceSave,
    ThreadPin,
)
from datamodel_workflow.threads.thread_queries import ThreadListQuery, ThreadPageCursor


def test_pane_pins_and_private_thread_facts_are_explicit_and_bounded():
    preferences = UserWorkspacePreferences(
        thread_order=("t1",),
        read_revisions={"t2": 2},
        left=WorkspacePane(view="thread", pin=ThreadPin(thread_id="t3")),
    )
    assert preferences.referenced_threads() == ("t1", "t2", "t3")
    with pytest.raises(ValidationError, match="pane's view"):
        WorkspacePane(view="document", pin=ThreadPin(thread_id="t1"))
    with pytest.raises(ValidationError, match="pane must be open"):
        UserWorkspacePreferences(left=None, right=None)
    with pytest.raises(InvalidRequest) as failure:
        preferences.model_copy(update={"thread_order": ("t1", "t2")}).require_bounds(
            UserWorkspacePreferencesPolicy(max_thread_references=1)
        )
    assert failure.value.code == "preferences.limit"


def test_workspace_replay_returns_original_revision_and_rejects_changed_payload():
    scope = ThreadScope(project_id="p", owner_id="u")
    command = WorkspaceSave(
        expected_revision=0,
        operation_id="order",
        preferences=UserWorkspacePreferences(thread_order=("t1",)),
    )
    saved = UserWorkspaceRevision(
        **scope.model_dump(), revision=1, preferences=command.preferences
    )
    newer = saved.model_copy(
        update={"revision": 2, "preferences": UserWorkspacePreferences()}
    )
    aggregate = WorkspaceAggregate(
        current=newer,
        operations=(
            WorkspaceOperation(
                operation_id=command.operation_id,
                request_sha256=json_sha256(command.model_dump(mode="json")),
                saved=saved,
            ),
        ),
    )
    assert aggregate.replay(command) == saved
    with pytest.raises(ProjectConflict) as conflict:
        aggregate.replay(
            command.model_copy(update={"preferences": UserWorkspacePreferences()})
        )
    assert conflict.value.code == "preferences.operation_conflict"
    assert aggregate.current == newer


def test_cursor_is_bound_to_owner_selection_and_manual_order():
    scope = ThreadScope(project_id="p", owner_id="u")
    query = ThreadListQuery(sort="manual", manual_order=("t1", "t2"))
    cursor = ThreadPageCursor(
        query_sha256=query.identity(scope),
        thread_id="t1",
        name="a",
        updated_at="2026-10-03T00:00:00Z",
        manual_rank=0,
    )
    assert ThreadPageCursor.decode(cursor.encode(), query, scope) == cursor
    for selection, owner in (
        (query.model_copy(update={"manual_order": ("t2", "t1")}), scope),
        (query, scope.model_copy(update={"owner_id": "other"})),
    ):
        with pytest.raises(InvalidRequest) as conflict:
            ThreadPageCursor.decode(cursor.encode(), selection, owner)
        assert conflict.value.code == "thread.cursor_selection"
