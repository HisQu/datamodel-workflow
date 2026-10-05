"""Pure workspace constraints and selection-bound cursors."""

import json

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.projects.administration import ProjectConflict
from datamodel_workflow.projects.user_preferences import (
    DocumentPin,
    OntologyPin,
    PipelinePin,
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


def saved_reference(thread_id="producer", *, stage_id="annotate"):
    return ArtifactRef(
        producer_id=stage_id,
        kind="annotations",
        sha256="a" * 64,
        origin=SavedArtifactOrigin(
            thread_id=thread_id,
            attempt_id="historical-run",
            item_id="checkpoint-1",
            stage_id=stage_id,
            sha256="a" * 64,
        ),
    )


def test_exact_pins_roundtrip_and_legacy_pins_remain_readable():
    legacy = UserWorkspacePreferences.model_validate(
        {
            "left": {
                "view": "document",
                "pin": {"view": "document", "document_id": "literal/id"},
            },
            "right": {
                "view": "thread",
                "pin": {"view": "thread", "thread_id": "legacy"},
            },
        }
    )
    assert legacy.left.pin.corpus_id is None
    assert legacy.right.pin.result_reference is None
    assert PipelinePin(recipe_id="annotation").run_id is None
    exact = UserWorkspacePreferences(
        left=WorkspacePane(
            view="document",
            pin=DocumentPin(
                corpus_id="fictional-notebook",
                document_id="literal/id",
                source_revision="v1",
            ),
        ),
        right=WorkspacePane(
            view="thread", pin=ThreadPin(result_reference=saved_reference())
        ),
    )
    assert (
        UserWorkspacePreferences.model_validate_json(exact.model_dump_json()) == exact
    )
    assert exact.referenced_threads() == ("producer",)
    historical = exact.model_copy(
        update={
            "left": WorkspacePane(
                view="pipeline",
                pin=PipelinePin(
                    recipe_id="annotation",
                    thread_id="consumer",
                    run_id="historical-run",
                ),
            ),
            "right": WorkspacePane(
                view="thread",
                pin=ThreadPin(thread_id="consumer", result_reference=saved_reference()),
            ),
        }
    )
    assert (
        UserWorkspacePreferences.model_validate_json(historical.model_dump_json())
        == historical
    )
    assert historical.referenced_threads() == ("consumer", "producer")
    release = ThreadPin(
        result_reference=ArtifactRef(
            producer_id="release", kind="release", sha256="b" * 64
        )
    )
    assert (
        UserWorkspacePreferences(
            left=WorkspacePane(view="thread", pin=release)
        ).referenced_threads()
        == ()
    )
    with pytest.raises(ValidationError, match="thread or exact result"):
        ThreadPin()


def test_ontology_candidate_pin_preserves_exact_provenance_and_existing_baseline():
    baseline = OntologyPin(release_sha256="b" * 64, term_iri="urn:term")
    assert "result_reference" not in baseline.model_dump(mode="json")
    reference = saved_reference().model_copy(update={"kind": "model"})
    preferences = UserWorkspacePreferences(
        left=WorkspacePane(
            view="ontology",
            pin=OntologyPin(
                result_reference=reference, release_sha256="b" * 64, term_iri="urn:term"
            ),
        )
    )
    assert (
        UserWorkspacePreferences.model_validate_json(preferences.model_dump_json())
        == preferences
    )
    assert preferences.left.pin.result_reference.origin.attempt_id == "historical-run"
    assert preferences.referenced_threads() == ("producer",)
    with pytest.raises(ValidationError, match="exact model result"):
        OntologyPin(result_reference=saved_reference())
    oversized = saved_reference(stage_id="x" * 501).model_copy(update={"kind": "model"})
    with pytest.raises(InvalidRequest) as failure:
        UserWorkspacePreferences(
            left=WorkspacePane(
                view="ontology", pin=OntologyPin(result_reference=oversized)
            )
        ).require_bounds(UserWorkspacePreferencesPolicy())
    assert failure.value.code == "preferences.reference"


@pytest.mark.parametrize("historical", [True, False])
def test_pipeline_seed_pin_roundtrips_without_a_recipe_or_invented_thread(historical):
    reference = (
        saved_reference()
        if historical
        else ArtifactRef(producer_id="release", kind="release", sha256="b" * 64)
    )
    preferences = UserWorkspacePreferences(
        left=WorkspacePane(view="pipeline", pin=PipelinePin(result_reference=reference))
    )
    preferences.require_bounds(UserWorkspacePreferencesPolicy())
    assert "recipe_id" not in preferences.left.pin.model_dump(mode="json")
    assert (
        UserWorkspacePreferences.model_validate_json(preferences.model_dump_json())
        == preferences
    )
    assert preferences.referenced_threads() == (("producer",) if historical else ())
    with_consumer = preferences.model_copy(
        update={
            "left": WorkspacePane(
                view="pipeline",
                pin=PipelinePin(thread_id="consumer", result_reference=reference),
            )
        }
    )
    assert with_consumer.referenced_threads() == (
        ("consumer", "producer") if historical else ("consumer",)
    )


def test_pipeline_seed_reference_and_target_obey_existing_preference_constraints():
    with pytest.raises(ValidationError, match="recipe, thread or exact result"):
        PipelinePin()
    for recipe_id in ("", "  "):
        with pytest.raises(ValidationError):
            PipelinePin(recipe_id=recipe_id)
    with pytest.raises(ValidationError, match="requires its thread"):
        PipelinePin(recipe_id="annotation", run_id="historical-run")
    assert PipelinePin(thread_id="consumer", run_id="historical-run").recipe_id is None
    with pytest.raises(InvalidRequest) as failure:
        UserWorkspacePreferences(
            left=WorkspacePane(
                view="pipeline",
                pin=PipelinePin(result_reference=saved_reference(stage_id="x" * 501)),
            )
        ).require_bounds(UserWorkspacePreferencesPolicy())
    assert failure.value.code == "preferences.reference"


def test_nested_exact_pin_references_obey_the_installed_bounds():
    preferences = UserWorkspacePreferences(
        left=WorkspacePane(
            view="thread",
            pin=ThreadPin(
                thread_id="consumer",
                result_reference=saved_reference(stage_id="a" * 65),
            ),
        )
    )
    with pytest.raises(InvalidRequest) as failure:
        preferences.require_bounds(
            UserWorkspacePreferencesPolicy(max_reference_characters=64)
        )
    assert failure.value.code == "preferences.reference"
    with pytest.raises(InvalidRequest) as failure:
        preferences.require_bounds(
            UserWorkspacePreferencesPolicy(max_thread_references=1)
        )
    assert failure.value.code == "preferences.limit"


def test_legacy_operation_hash_still_replays_when_new_pin_fields_are_absent():
    scope = ThreadScope(project_id="p", owner_id="u")
    for pin in (
        {"view": "document", "document_id": "literal/id", "source_revision": "v1"},
        {"view": "pipeline", "recipe_id": "annotation", "thread_id": "thread"},
        {"view": "thread", "thread_id": "thread"},
        {
            "view": "ontology",
            "branch": None,
            "release_sha256": "b" * 64,
            "term_iri": "urn:term",
        },
    ):
        preferences = UserWorkspacePreferences.model_validate(
            {"left": {"view": pin["view"], "pin": pin}}
        )
        historical_payload = preferences.model_dump(mode="json")
        historical_payload["left"]["pin"] = pin
        old_request = {
            "expected_revision": 0,
            "operation_id": "legacy",
            "preferences": historical_payload,
        }
        command = WorkspaceSave.model_validate_json(json.dumps(old_request))
        saved = UserWorkspaceRevision(
            **scope.model_dump(), revision=1, preferences=preferences
        )
        aggregate = WorkspaceAggregate(
            current=saved,
            operations=(
                WorkspaceOperation(
                    operation_id="legacy",
                    request_sha256=json_sha256(old_request),
                    saved=saved,
                ),
            ),
        )
        assert command.model_dump(mode="json") == old_request
        assert aggregate.replay(command) == saved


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
